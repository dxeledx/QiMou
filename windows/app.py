"""Local WebView2 host for QiMou."""
import base64
from collections import deque
import io
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import threading
import time

from PIL import Image, ImageGrab, ImageOps
import webview
import win32clipboard
import win32con
import win32gui

import capture
import desk_services
import phone
import evidence
from profiles import Profile
from samples import HOME, Samples
from vision import Detector, VENDOR, has_board_evidence

PAGE = (VENDOR / "www/index.html").as_uri()


def background(fn, *args):
    threading.Thread(target=fn, args=args, daemon=True).start()


class Engine:
    """每条分析通道独立持有进程和时钟。副引擎的终值永远不会授权窗口点击。"""
    def __init__(self, emit, moves):
        self.emit = emit
        self.moves = moves
        self.proc = self.profile = None
        self.lock = threading.RLock()
        self.timer = None
        self.task = self.role = self.arm = self.budget = None
        self.started = self.minimum = self.gate = self.end = 0
        self.attempt = 0
        self.options = {}
        self.inflight = False
        self.stop_sent = False

    def cancel_timer(self):
        if self.timer:
            self.timer.cancel()
            self.timer = None

    def stop(self):
        with self.lock:
            self.cancel_timer()
            self.moves.invalidate_search()
            self.task = self.role = self.arm = None
            self.inflight = False
            proc, self.proc = self.proc, None
        if proc and proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=3)

    def start(self, model, variant, session):
        self.stop()
        self.options.clear()
        self.profile = Profile(model, variant, session)
        binary = VENDOR / self.profile.binary
        self.proc = subprocess.Popen([str(binary)], cwd=binary.parent,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            encoding="utf8", errors="replace", creationflags=subprocess.CREATE_NO_WINDOW)
        background(self.read, self.proc, self.profile)

    def packet(self, **values):
        if self.task:
            values.update(task=self.task, attempt=self.attempt)
        return dict(id=self.profile.session, **values)

    def read(self, proc, profile):
        with proc.stdout, proc.stdin:
            for line in proc.stdout:
                with self.lock:
                    if self.proc is not proc:
                        return
                    line = profile.response(line.strip())
                    if not line or line.startswith(("option name Debug Log File ", "option name EvalFile ")):
                        continue
                    option = re.fullmatch(r"option name (.+?) type (spin|check) default \S+(?: min (-?\d+) max (-?\d+))?", line)
                    if option:
                        self.options[option[1]] = option.groups()[1:]
                    if line.startswith("bestmove "):
                        self.inflight = False
                        self.cancel_timer()
                    self.moves.result(line)
                    packet = self.packet(text=line)
                self.emit("onStudioEngine", packet)
        with self.lock:
            if self.proc is not proc:
                return
            self.cancel_timer()
            self.moves.invalidate_search()
        self.emit("onStudioEngine", dict(id=profile.session, exited=True))

    def configure(self, cmd):
        option = re.fullmatch(r"setoption name (.+?) value (true|false|-?\d{1,10})", cmd)
        if option:
            name, value = option.groups()
            limits = {"Threads": 64, "Hash": 2048, "MultiPV": 16}
            if name in limits and value.isdecimal() and 1 <= int(value) <= limits[name]:
                return
            if name in {"Move Overhead", "Slow Mover", "Skill Level", "Contempt", "Draw Value",
                        "DrawScore", "MultiPVMargin", "UCI_ShowWDL"} and name in self.options:
                kind, low, high = self.options[name]
                if kind == "check" and value in ("true", "false"):
                    return
                if kind == "spin" and low and high and int(low) <= int(value) <= int(high):
                    return
        raise ValueError("无效引擎设置")

    def timed_stop(self, timer):
        with self.lock:
            if self.timer is not timer or not self.inflight or self.stop_sent:
                return
            try:
                self.send("stop", finish=True)
                packet = self.packet(timedStop=True)
            except (OSError, ValueError):
                packet = self.packet(exited=True)
        self.emit("onStudioEngine", packet)

    def timing(self, data):
        # 计时始于 go 已写入引擎管道。早返续算和引擎重连沿用同一手的预算。
        now = time.monotonic()
        self.task, self.role, self.attempt = data["task"], data["role"], data["attempt"]
        self.arm = self.moves.key if self.role in ("move", "forecast") else None
        budget = data.get("budget", self.task)
        if self.budget != budget or self.attempt == 1:
            self.budget, self.started = budget, now
            limit = max(0, min(120000, data["limitMs"]))/1000
            self.end = now + limit if limit else 0
            self.minimum = now + max(0, min(30000, data["minMs"]))/1000
            self.gate = max(self.minimum, self.end if data.get("exact") else 0)
        if self.end:
            floor = .1 if data.get("recover") else 0
            timer = threading.Timer(max(floor, self.end-now), lambda: self.timed_stop(timer))
            timer.daemon = True
            self.timer = timer
            timer.start()
        return dict(timed=True, elapsedMs=round((now-self.started)*1000))

    def send(self, cmd, finish=False, timing=None, now=False):
        if (len(cmd)>65536 or re.search(r"[\r\n\0]", cmd)
                or not re.match(r"^(uci|ucinewgame|isready|quit|go|stop|position|setoption|ponderhit|banmoves)( |$)", cmd)):
            raise ValueError("无效引擎指令")
        with self.lock:
            if not self.proc or self.proc.poll() is not None:
                raise ValueError("引擎已停止")
            if cmd.split()[0] == "setoption":
                self.configure(cmd)
            wire = self.profile.command(cmd)
            if not wire:
                return
            if cmd.split()[0] in ("position", "stop", "ucinewgame", "quit", "go"):
                self.cancel_timer()
            if cmd == "stop":
                if now:
                    self.gate = self.minimum
                if not finish:
                    self.moves.command(cmd)
                if self.stop_sent or not self.inflight:
                    return
                self.stop_sent = True
            else:
                self.moves.command(cmd)
                if cmd.startswith("go "):
                    self.stop_sent = False
                    self.inflight = True
            self.proc.stdin.write(wire+"\n")
            self.proc.stdin.flush()
            if timing and cmd.startswith("go "):
                return self.timing(timing)

    def promote(self, op, data):
        with self.lock:
            m = self.moves
            if not (self.proc and self.proc.poll() is None and m.key and not m.held and
                    self.task == data.get("task") and self.moves.fen == data.get("fen")
                    and m.fen and m.fen.split()[1:2] == [m.side] and m.posted != m.fen):
                return dict(ready=False)
            if op == "promoteSearch":
                if self.profile.session != data.get("session") or self.role != "forecast" or self.arm != m.key:
                    return dict(ready=False)
            elif self.role != "read" or m.key != data.get("key") or m.best != data.get("move") or m.searching:
                return dict(ready=False)
            self.arm, self.role = m.key, "move"
            self.gate = self.minimum = time.monotonic()+max(0, min(30000,data.get("minMs",0)))/1000
            return dict(ready=True)

    def valid(self, data):
        return self.profile and (self.profile.session == "classic" or
            (self.task == data.get("task") and self.role == "move" and self.arm == self.moves.key
             and time.monotonic() >= self.gate))

    def request(self, op, data):
        if op == "start":
            self.start(data["model"], data["variant"], data["session"])
            return True
        if not self.profile or data.get("session") != self.profile.session:
            if op == "stop":
                return True
            raise ValueError("引擎会话已切换")
        if op == "stop":
            self.stop()
        else:
            return self.send(data["text"], finish=data.get("finish", False),
                             timing=data.get("timing"), now=data.get("now",False)) or True
        return True



class Host:
    def __init__(self):
        self.closed = threading.Event()
        self.wake = threading.Event()
        self.moves = capture.Moves(self.emit)
        self.devices = phone.Devices()
        self.engine = Engine(self.engine_event, self.moves)
        # 分析对比和双局赛各有独立进程、凭据和消息队列，不持有主窗口授权。
        self.engines = [self.engine]
        for lane in (1, 2):
            def emit(_, packet, seat=lane):
                self.emit("onLabPacket", {"lane":seat, "packet":packet})
            self.engines.append(Engine(emit, capture.Moves(emit)))
        self.library = desk_services.Library(HOME)
        self.cloud = desk_services.Cloud()
        self.power_state = None
        self.samples = Samples()
        self.choices = {}
        self.scanner = None
        self.skin, self.hz = 0, 3
        self.source_id = self.sequence = 0
        self.scan_lock = threading.Lock()
        self.version = 0
        self.recent = deque(maxlen=4)
        self.change()

    def emit(self, name, data):
        if not self.closed.is_set():
            self.window.run_js(f"window.{name}?.({json.dumps(data, ensure_ascii=False)})")

    def engine_event(self, name, packet):
        if packet["id"] == "classic":
            if packet.get("exited"):
                self.emit("onPikaExit", 1)
            elif packet.get("text"):
                self.emit("onPikaLine", packet["text"])
        else:
            self.emit(name, packet)

    def control_status(self):
        return dict(post=self.moves.ready, accessibility=self.moves.ready, version="3.4.1",
                    path=str(VENDOR), connected=bool(self.target))

    def change(self, target=None, image=None, label=""):
        self.version += 1
        self.source_id += 1
        self.moves.reset_all()
        self.target, self.latest = target, image
        self.paused, self.rect = False, ()
        self.recent.clear()
        if hasattr(self, "window"):
            state = "live" if target else "image" if image else "off"
            self.emit("onScanStatus", dict(state=state, label=label, session=self.source_id,
                      message="正在识别…" if state != "off" else ""))
            self.wake.set()

    def scan(self, image, rect):
        with self.scan_lock:
            if not self.scanner:
                self.scanner = Detector()
            if self.skin == 3:
                return self.scanner.layout(image, rect)
            return self.scanner.scan(image, rect, self.skin)

    def loop(self):
        previous = None
        burst_until = 0
        lost = None
        while not self.closed.is_set():
            # Sample more often during moves to catch short-lived reveals.
            interval = .06 if time.monotonic() < burst_until else 1 / self.hz
            if not self.wake.wait(interval if self.target and not self.paused else None):
                if not self.target:
                    continue
            self.wake.clear()
            version, target, rect = self.version, self.target, self.rect
            if self.paused or self.closed.is_set() or not (target or self.latest):
                continue
            try:
                started = time.monotonic()
                image = capture.grab(target) if target else self.latest
                if version != self.version:
                    continue
                self.latest = image
                frame = self.scan(image, rect)
                if version != self.version or self.paused:
                    continue
                if target and has_board_evidence(frame):
                    if frame.get("jj", {}).get("solid", 0) >= 5:
                        signature = tuple((s[0], s[6]) for s in frame["jj"]["squares"])
                        now = time.monotonic()
                        if signature != previous and now >= burst_until + .4:
                            burst_until = now + 1.25
                        previous = signature
                    ox, oy = frame["source"][:2]
                    x, y, w, h = frame["grid"]
                    crop = image.crop((ox, oy, min(image.width, ox+round(x+1.09*w)),
                                       min(image.height, oy+round(y+1.08*h))))
                    frame["sampleID"] = secrets.token_hex(10)
                    self.recent.append((frame, crop))
                lost = None
                if target:
                    self.moves.observe(target, frame, image, started)
                    if self.moves.series.clear_on(image, started):
                        frame["seriesClear"] = True
                if version != self.version or self.paused:
                    continue
                self.sequence += 1
                frame.update(session=self.source_id, sequence=self.sequence,
                             age=round((time.monotonic()-started)*1000))
                self.emit("onScanBoxes", frame)
            except Exception as error:
                if version == self.version and lost != version:
                    lost = version
                    # 原窗口最小化或短暂无图时保留开关；原进程或句柄失效则撤销授权。
                    if target and not capture.same_window(target):
                        self.change()
                    self.emit("onScanStatus", dict(state="warning", session=self.source_id, message=str(error)))

    def rounds(self, op, data):
        series = self.moves.series
        if op == "seriesStop":
            if not data.get("key") or series.key == data["key"]:
                series.reset()
            return True
        if op == "seriesForget":
            series.reference = series.shot = None
            return True
        target = self.target
        if not target or data.get("session") != self.source_id:
            raise ValueError("窗口已切换，请重新选择")
        if op == "seriesShot":
            image = capture.grab(target)
            if data["session"] != self.source_id:
                raise ValueError("窗口已切换")
            series.shot, series.reference = image, secrets.token_hex(16)
            return dict(image=evidence.url(image), key=series.reference)
        if op in ("seriesMark", "seriesPreview"):
            shot = series.shot
            if not shot or series.reference != data["key"]:
                raise ValueError("请重新截图")
            if op == "seriesMark":
                return evidence.mark(shot, data)
            result = []
            for step in data["steps"][:6]:
                pos = evidence.locate(shot, evidence.decode_button(step))
                result.append(dict(found=True, x=pos[0], y=pos[1]) if pos else dict(found=False))
            return result
        if self.paused or not self.moves.ready:
            raise ValueError("请恢复跟随并检查 Ctrl+Alt+. 急停键")
        if op == "seriesArm":
            capture.size(target)
            device = self.devices.bind(data)
            if target != self.target or data["session"] != self.source_id:
                raise ValueError("原窗口已切换")
            return series.arm(target, data, capture.method(data.get("method", "window")), device)
        series.verify(target, data)
        if op == "seriesNext":
            return series.advance()
        if op == "seriesCheck":
            if series.route == "ax" and win32gui.GetForegroundWindow() != target[0]:
                series.pending = None
                return dict(state="front")
            try:
                return series.check(target, data, capture.grab, self.moves, capture.click)
            except (ValueError, win32gui.error, OSError):
                series.verify(self.target, data)
                series.pending = None
                return dict(state="suspended")
        raise ValueError("未知续盘操作")

    def close(self):
        self.closed.set()
        self.moves.reset_all()
        self.wake.set()
        self.cloud.cancel()
        for engine in self.engines:
            engine.stop()

    def request(self, op, data):
        if self.closed.is_set():
            raise ValueError("程序已退出")
        if op.startswith("series"):
            return self.rounds(op, data)
        if op == "changeInput":
            return self.moves.change_input(self.target, data, self.devices.bind(data))
        if op == "returnToSource":
            if not self.target or self.source_id != data.get("session"):
                raise ValueError("原窗口已切换")
            capture.size(self.target)
            win32gui.SetForegroundWindow(self.target[0])
            return True
        if op in ("start", "stop", "send"):
            lane = data.get("lane", 0)
            if lane not in (0, 1, 2):
                raise ValueError("无效分析通道")
            if lane and data.get("text", "").startswith("go ") and data.get("timing",{}).get("role") not in ("compare", "league"):
                raise ValueError("副引擎只可用于对比和双局赛")
            return self.engines[lane].request(op, data)
        if op in ("promoteSearch", "claimSearch"):
            if not self.target or self.paused:
                return dict(ready=False)
            return self.engine.promote(op, data)
        if op == "pendingPlay":
            if data.get("enabled") and not self.moves.ready:
                raise ValueError("请检查 Ctrl+Alt+. 急停快捷键")
            return True
        if op == "thermal":
            return desk_services.power()
        if op == "readMove":
            if data.get("text"):
                background(desk_services.speak, data["text"])
            return True
        if op == "androidDevices":
            return self.devices.list()
        if op == "bookPick":
            paths = self.window.create_file_dialog(webview.FileDialog.OPEN, allow_multiple=False,
                          file_types=("只读棋库 (*.db;*.db3;*.sqlite;*.sqlite3;*.xqb)",))
            return self.library.add(Path(paths[0])) if paths else False
        if op == "bookLookup":
            return self.library.lookup(data)
        if op == "cloudLookup":
            return self.cloud.lookup(data)
        if op == "cloudCancel":
            self.cloud.cancel()
            return True
        if op in ("controlState", "controlRequest"):
            return self.control_status()
        if op == "previewMove":
            if (self.moves.key or self.moves.series.key or data["session"] != self.source_id or
                    not self.target or self.paused or self.moves.best != data["move"] or self.moves.fen != data["fen"]):
                raise ValueError("棋盘已变化，请重新分析")
            target = self.target
            image = capture.grab(target)
            frame = self.scan(image, self.rect)
            if frame.get("error") or self.target != target or data["session"] != self.source_id:
                raise ValueError("等待棋盘稳定")
            pair = capture.points(frame, data["grid"], data["move"], data["flipped"])
            marks = [[x/image.width,y/image.height] for x,y in pair]
            return dict(frame=frame, image=evidence.url(image), marks=marks, mapped=True,
                        visible=win32gui.GetForegroundWindow()==target[0], access=self.control_status())
        if op == "paste":
            win32clipboard.OpenClipboard(self.window.native.Handle.ToInt64())
            try:
                return (win32clipboard.GetClipboardData(win32con.CF_UNICODETEXT)
                        if win32clipboard.IsClipboardFormatAvailable(win32con.CF_UNICODETEXT) else "")
            finally:
                win32clipboard.CloseClipboard()
        if op == "url":
            import webbrowser
            if re.fullmatch(r"https://[^\s]+",data.get("url","")):
                return webbrowser.open(data["url"])
            return False
        if op == "copy":
            win32clipboard.OpenClipboard(self.window.native.Handle.ToInt64())
            try:
                win32clipboard.EmptyClipboard()
                win32clipboard.SetClipboardText(data["text"], win32con.CF_UNICODETEXT)
            finally:
                win32clipboard.CloseClipboard()
        elif op == "save":
            path = self.window.create_file_dialog(webview.FileDialog.SAVE,
                        save_filename=Path(data.get("name") or "jieqi.txt").name)
            if not path:
                return ""
            path = Path(path if isinstance(path, str) else path[0])
            if data.get("binary") or data.get("png"):
                path.write_bytes(base64.b64decode(data["text"].split(",")[-1], validate=True))
            else:
                path.write_text(data["text"], encoding="utf8", newline="")
            return str(path)
        elif op == "reader":
            self.hz = min(20, max(1, float(data["hz"])))
            if self.skin != data["skin"]:
                self.moves.reset_all()
                self.version += 1
                self.skin = data["skin"]
                self.wake.set()
        elif op == "compact":
            # Resize and set TopMost on the WinForms UI thread.
            from System import Action
            from System.Drawing import Size
            form = self.window.native

            def resize():
                if data["value"]:
                    self.previous_bounds = form.Bounds
                    self.previous_min = form.MinimumSize
                    form.MinimumSize = Size(340, 480)
                    form.TopMost = True
                    self.window.resize(420, 640)
                elif hasattr(self, "previous_bounds"):
                    form.TopMost = False
                    form.MinimumSize = self.previous_min
                    form.Bounds = self.previous_bounds
            form.BeginInvoke(Action(resize))
        elif op == "pick":
            self.moves.reset_all()
            self.choices = capture.targets()
            return [dict(id=key, title=win32gui.GetWindowText(value[0]))
                    for key, value in self.choices.items()]
        elif op == "follow":
            target = self.choices.pop(data["id"])
            capture.size(target)
            self.change(target=target, label=win32gui.GetWindowText(target[0]))
        elif op in ("photo", "clip"):
            if op == "photo":
                paths = self.window.create_file_dialog(webview.FileDialog.OPEN,
                            file_types=("图片 (*.jpg;*.jpeg;*.png;*.bmp;*.webp)",))
                if not paths:
                    return False
                with Image.open(paths[0]) as source:
                    image = ImageOps.exif_transpose(source).convert("RGB")
                label = Path(paths[0]).name
            else:
                image = ImageGrab.grabclipboard()
                if not isinstance(image, Image.Image):
                    raise ValueError("剪贴板中没有图片")
                image, label = image.convert("RGB"), "剪贴板"
            self.change(image=image, label=label)
        elif op == "end":
            self.change()
        elif op in ("pause", "region", "retry"):
            if op == "retry" and data.get("stalled") and (
                    self.paused or not self.target or not self.moves.key or data.get("session") != self.source_id):
                return False
            if op != "retry":
                if (op == "pause" and data.get("temporary") and self.moves.key
                        and data.get("session") == self.source_id):
                    self.moves.hold()
                    self.moves.series.reset()
                else:
                    self.moves.reset_all()
                self.version += 1
                self.paused = op == "pause" and data["value"]
                if op == "region":
                    rect = data["rect"]
                    if rect and (len(rect) != 4 or not all(0 <= v <= 1 for v in rect)
                                 or min(rect[2:]) <= 0 or max(rect[0]+rect[2], rect[1]+rect[3]) > 1.001):
                        raise ValueError("无效棋盘范围")
                    self.rect = rect
            self.wake.set()
        elif op == "preview":
            if not self.latest:
                raise ValueError("尚无画面")
            out = io.BytesIO()
            self.latest.save(out, "JPEG", quality=90)
            return "data:image/jpeg;base64," + base64.b64encode(out.getvalue()).decode()
        elif op == "samples":
            with self.samples.lock:
                return self.samples.status(data.get("enabled"))
        elif op in ("showArchive", "showSamples"):
            os.startfile(self.samples.archive if op == "showArchive" else self.samples.current)
        elif op == "sample":
            for frame, crop in list(self.recent):
                if self.target and not self.paused and data["id"] == frame["sampleID"]:
                    saved = self.samples.save(data, frame, crop)
                    with self.samples.lock:
                        status = self.samples.status()
                    self.emit("onSampleStatus", status)
                    return saved
            return False
        elif op == "arm":
            if self.paused:
                raise ValueError("跟随已暂停")
            if data.get("sourceSession", self.source_id) != self.source_id:
                raise ValueError("原窗口已切换")
            device = self.devices.bind(data)
            if data.get("sourceSession", self.source_id) != self.source_id or self.paused:
                raise ValueError("连线状态已经改变")
            return self.moves.arm(self.target, data["side"], data.get("method", "window"), device)
        elif op == "disarm":
            self.moves.reset()
        elif op in ("holdMove", "resumeMove"):
            return self.moves.round(self.target, data, op == "resumeMove")
        elif op == "recheck":
            target, epoch = self.target, self.moves.epoch
            self.moves.verify_key(target, data)
            if self.moves.posted and self.moves.posted == data["fen"]:
                return dict(sent=True)
            if not self.moves.available(target):
                self.moves.blocked = True
                return dict(retry=True, waiting=True, block="window", reason="等待目标窗口恢复")
            if self.engine.task == data.get("task") and time.monotonic() < self.engine.gate:
                return dict(retry=True, waiting=True, reason="等待步时结束")
            if not self.engine.valid(data) or self.moves.held or self.moves.fen != data["fen"] or self.moves.best != data["move"]:
                return dict(retry=True, rebind=True, reason="引擎着法已过期")
            try:
                self.moves.check(target, data)
                started = time.monotonic()
                device = self.moves.phone
                image = device.image() if device else capture.grab(target)
                frame = self.scan(image, () if device else self.rect)
                self.moves.check(self.target, data)
            except (ValueError, win32gui.error):
                self.moves.verify_key(self.target, data)
                return dict(retry=True, reason="等待原窗口恢复")
            if epoch != self.moves.epoch or frame.get("error"):
                return dict(retry=True, reason="等待清晰的新棋盘")
            ticket = secrets.token_hex(16)
            self.moves.proof = (ticket, started, frame, epoch, evidence.tiles(image, frame))
            return dict(frame=frame, ticket=ticket)
        elif op == "play":
            if not self.engine.valid(data):
                return dict(defer="等待本手引擎结果")
            return self.moves.play(self.target, data)
        elif op in ("reviewHand", "landHand", "closeHand"):
            if op != "closeHand" and (self.paused or not self.engine.valid(data)):
                return dict(retired=True)
            return self.moves.recover(op, self.target, data, lambda image: self.scan(image, self.rect))
        else:
            raise ValueError("未知操作")
        return True


def main(test=None):
    capture.user.SetProcessDpiAwarenessContext(-4)
    webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = False
    # 只配置本进程创建的 WebView2，避免失焦、被遮挡时走棋回读和续盘定时器被一起降频。
    flags = " --disable-background-timer-throttling --disable-backgrounding-occluded-windows --disable-renderer-backgrounding"
    env = "WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"
    os.environ[env] = os.environ.get(env, "") + flags
    host = Host()
    dpi = capture.user.GetDpiForSystem() / 96
    width = min(1320, int(capture.user.GetSystemMetrics(0)/dpi)-40)
    height = min(920, int(capture.user.GetSystemMetrics(1)/dpi)-80)
    window = host.window = webview.create_window("棋眸 · QiMou", PAGE,
                            width=width, height=height, min_size=(min(width, 960), min(height, 680)))
    window.expose(host.request)

    def restrict(sender, args):
        if str(args.Uri) != PAGE:
            args.Cancel = True

    def configure():
        window.native.webview.NavigationStarting += restrict

    window.events.before_show += configure
    window.events.closed += host.close
    page_loaded = threading.Event()
    window.events.loaded += page_loaded.set

    def power_state():
        while not host.closed.wait(10):
            value = desk_services.power()
            if value != host.power_state and page_loaded.is_set():
                host.power_state = value
                host.emit("onThermal", value)
    background(power_state)
    background(host.loop)
    background(host.moves.hotkey, host.closed)
    # WebView2 首次创建用户资料有时晚于测试线程启动。等到实际加载事件后再访问 DOM。
    def when_loaded():
        if not page_loaded.wait(60):
            window.destroy()
            raise RuntimeError("WebView2 页面加载超时")
        test(host)
    webview.start(when_loaded if test else None, gui="edgechromium",
                  private_mode=False, storage_path=str(HOME / "WebView2"))


if __name__ == "__main__":
    main()
