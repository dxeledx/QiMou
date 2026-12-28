"""棋库、朗读和电源状态。独立于窗口输入与引擎管道。"""
import base64
import ctypes
import http.client
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import threading
import time
from urllib.parse import urlencode, urlsplit
from contextlib import closing


def read_book(path, query=None):
    path = Path(path)
    if not path.is_file() or path.is_symlink():
        raise ValueError("原库已移动，请重新选择")
    # 只读连接、固定的表及字段白名单，不执行库中的视图或用户提交的 SQL。
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=.12)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 1048576)
        until = time.monotonic() + (.55 if query else 1.8)
        db.set_progress_handler(lambda: time.monotonic() >= until, 2500)
        tables = {row[1].lower() for row in db.execute("PRAGMA table_list")
                  if row[0] == "main" and row[2] == "table"}
        table = next((t for t in ("book", "openings", "moves", "opening_book") if t in tables), None)
        if not table:
            raise ValueError("未找到公开格式的棋库表")
        fields = {r[1].lower(): r[2].upper() for r in db.execute(f'PRAGMA table_info("{table}")')}

        def column(names, fallback=None):
            return next((f'"{name}"' for name in names.split() if name in fields), fallback)

        blob = fields.get("key") == "BLOB"
        pos = column("key" if blob else "fen position board key")
        move = column("move uci uci_move iccs")
        if not pos or not move:
            raise ValueError("棋库缺少局面或着法字段")
        if blob:
            if "information" not in tables:
                raise ValueError("缺少 XQB 版本")
            meta = dict(db.execute("SELECT name,value FROM information WHERE name IN ('type','version') LIMIT 2"))
            if meta.get("type") != "xiangqi" or str(meta.get("version")) != "1":
                raise ValueError("仅支持 XQB 1 普通象棋库")
        result = {"format": "XQB 1" if blob else "SQLite", "rows": []}
        if not query or (blob and query["variant"] != "xiangqi"):
            return result
        terms = query["terms"]
        if not isinstance(terms, list) or not 1 <= len(terms) <= 12 or not all(
                isinstance(x, str) and len(x) <= 540 for x in terms):
            raise ValueError("局面索引无效")
        if blob:
            key = base64.b64decode(query["key"], validate=True)
            if not 12 <= len(key) <= 28:
                raise ValueError("XQB 索引无效")
            terms = [key]
        cols = [move, column("priority score weight", "1"), column("title memo comment note", "''"),
                column("win wins won", "0"), column("draw draws", "0"), column("lost loss losses", "0")]
        valid = column("valid allowed enabled", "1")
        sql = f'SELECT {",".join(cols)} FROM "{table}" WHERE {valid} AND {pos} IN ({",".join("?" for _ in terms)}) LIMIT 256'
        for m, score, memo, won, draw, lost in db.execute(sql, terms):
            try:
                result["rows"].append(dict(move=int(m) if blob else str(m)[:24], score=int(score or 0),
                                           memo=str(memo or "")[:512], won=int(won or 0), draw=int(draw or 0),
                                           lost=int(lost or 0)))
            except (TypeError, ValueError, OverflowError):
                continue
        return result


class Library:
    def __init__(self, home):
        self.registry = Path(home) / "external-books.json"
        self.lock = threading.Lock()

    def refs(self):
        if not self.registry.exists():
            return {}
        return json.loads(self.registry.read_text("utf-8"))

    def add(self, path):
        info = read_book(path)
        with self.lock:
            refs = self.refs()
            key = secrets.token_hex(16)
            refs[key] = str(Path(path).resolve())
            self.registry.parent.mkdir(exist_ok=True, parents=True)
            tmp = self.registry.with_suffix(".tmp")
            tmp.write_text(json.dumps(refs), encoding="utf-8")
            os.replace(tmp, self.registry)
        return dict(ref=key, name=Path(path).name, format=info["format"])

    def lookup(self, data):
        with self.lock:
            path = self.refs().get(data["ref"])
        if not path:
            raise ValueError("未找到本地棋库，请重新选择")
        return read_book(path, data)


class Cloud:
    def __init__(self):
        self.lock = threading.Lock()
        self.active = None

    def cancel(self):
        with self.lock:
            if self.active:
                self.active.close()
                self.active = None

    def lookup(self, data):
        variant, board, service = data["variant"], data["board"], data["service"]
        if not re.fullmatch(r"[-a-zA-Z0-9/ ]{1,340}", board) or data["metric"] not in ("dtm", "dtc"):
            raise ValueError("云库参数无效")
        if service == "http" and not data.get("manual"):
            raise ValueError("明文接口仅允许手动查询")
        if service != "custom" and (variant != "xiangqi" or "x" in board.lower()):
            raise ValueError("公共云库仅支持普通象棋")
        if service not in ("custom", "http", "https") or variant not in ("xiangqi", "jieqi"):
            raise ValueError("不支持的云库配置")
        endpoint = data["url"] if service == "custom" else service + "://www.chessdb.cn/chessdb.php"
        parts = urlsplit(endpoint)
        if (not parts.hostname or parts.username is not None or parts.password or parts.query or parts.fragment
                or parts.scheme != ("http" if service == "http" else "https") or len(endpoint) > 450):
            raise ValueError("地址不得包含账号、密码或查询参数")
        params = dict(action="queryall", learn=0, board=board, egtbmetric=data["metric"])
        if service == "custom":
            params["variant"] = variant
        # 不携带浏览器 Cookie，不跟随重定向，不自动降级到 HTTP。
        client = http.client.HTTPConnection if service == "http" else http.client.HTTPSConnection
        conn = client(parts.hostname, parts.port, timeout=max(.5, min(12, data["ms"]/1000)))
        with self.lock:
            if self.active:
                self.active.close()
            self.active = conn
        try:
            conn.request("GET", (parts.path or "/") + "?" + urlencode(params))
            response = conn.getresponse()
            if response.status != 200:
                raise ValueError(f"云库未返回有效结果（{response.status}）")
            raw = response.read(262145)
            if len(raw) > 262144:
                raise ValueError("云库响应过大")
            return raw.decode("utf-8")
        finally:
            conn.close()
            with self.lock:
                if self.active is conn:
                    self.active = None


def speak(text):
    import pythoncom
    from win32com.client import Dispatch
    if not isinstance(text, str) or not 0 < len(text) <= 48:
        return
    pythoncom.CoInitialize()
    try:
        # SVSFIsNotXML，禁止把文本解释为语音标记或文件引用。
        Dispatch("SAPI.SpVoice").Speak(text, 16)
    finally:
        pythoncom.CoUninitialize()


def power():
    status = (ctypes.c_ubyte*12)()
    if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(status)) and status[3] == 1:
        return "serious"
    return "normal"
