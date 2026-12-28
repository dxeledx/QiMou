"""Capture a single Win32 client area and address clicks only to its own controls."""
import ctypes as ct
import os
import re
import secrets
import time
import threading
from ctypes import wintypes

from PIL import Image
import win32api
import win32con
import win32gui as gui
import win32process
import win32ui

import evidence
from rounds import Rounds

user = ct.windll.user32
user.SetProcessDpiAwarenessContext.argtypes = [ct.c_void_p]
user.PrintWindow.argtypes = [wintypes.HWND, wintypes.HDC, wintypes.UINT]


def identity(hwnd):
    return win32process.GetWindowThreadProcessId(hwnd), gui.GetClassName(hwnd)


def same_window(target):
    try:
        return gui.IsWindow(target[0]) and identity(target[0]) == target[1]
    except gui.error:
        return False


def targets():
    choices = {}

    def add(hwnd, _):
        if gui.IsWindowVisible(hwnd) and not gui.IsIconic(hwnd) and gui.GetWindowText(hwnd):
            owner = identity(hwnd)
            if owner[0][1] != os.getpid() and owner[1] not in ("Progman", "WorkerW", "Shell_TrayWnd"):
                choices[secrets.token_hex(12)] = (hwnd, owner)

    gui.EnumWindows(add, None)
    return choices


def size(target):
    hwnd, owner = target
    if (not gui.IsWindow(hwnd) or identity(hwnd) != owner or gui.IsIconic(hwnd)
            or not gui.IsWindowVisible(hwnd)):
        raise ValueError("窗口已关闭或最小化，请还原或重新选择")
    w, h = gui.GetClientRect(hwnd)[2:]
    if min(w, h) < 100 or w*h > 33000000:
        raise ValueError("请调整窗口尺寸")
    return w, h


def grab(target):
    w, h = size(target)
    if user.IsHungAppWindow(wintypes.HWND(target[0])):
        raise ValueError("目标窗口暂时没有响应")
    hwnd = target[0]
    source = win32ui.CreateDCFromHandle(gui.CreateDC("DISPLAY", None, None))
    dest = source.CreateCompatibleDC()
    bitmap = win32ui.CreateBitmap()
    try:
        bitmap.CreateCompatibleBitmap(source, w, h)
        dest.SelectObject(bitmap)
        # PW_CLIENTONLY | PW_RENDERFULLCONTENT. Never fall back to a desktop grab.
        if not user.PrintWindow(hwnd, dest.GetSafeHdc(), 3) or size(target) != (w, h):
            raise ValueError("窗口无法采集或尺寸有变")
        return Image.frombytes("RGB", (w, h), bitmap.GetBitmapBits(True), "raw", "BGRX")
    finally:
        dest.DeleteDC()
        source.DeleteDC()
        if bitmap.GetHandle():
            gui.DeleteObject(bitmap.GetHandle())


def points(frame, grid, move, flipped):
    x, y, dx, dy = grid
    gx, gy, gw, gh = frame["grid"]
    ox, oy, w, h = frame["source"]
    if not (dx >= 8 and dy >= 8 and abs(x-gx) <= .46*dx and abs(y-gy) <= .46*dy
            and abs(x+8*dx-gx-gw) <= .53*dx and abs(y+9*dy-gy-gh) <= .53*dy
            and 0 <= x+ox < x+ox+8*dx < w and 0 <= y+oy < y+oy+9*dy < h):
        raise ValueError("复核网格不一致")
    pair = []
    for i in (0, 2):
        c, r = ord(move[i])-97, 9-int(move[i+1])
        if flipped:
            c, r = 8-c, 9-r
        # 普通象棋四角模型提供每个交点的透视坐标。只有与复核网格一致才允许使用。
        u, v = x+c*dx, y+r*dy
        if len(frame.get("points", ())) == 90:
            px, py = frame["points"][r*9+c]
            if not (abs(px-u) <= .36*dx and abs(py-v) <= .36*dy):
                raise ValueError("棋盘角度变化过大，等待稳定")
            u, v = px, py
        pair.append((round(ox+u), round(oy+v)))
    return pair


# 只在所选顶层窗口的子树内命中。桌面 WindowFromPoint 会在遮挡时命中正在工作的其他应用。
_child = user.ChildWindowFromPointEx
_child.restype = wintypes.HWND
_child.argtypes = [wintypes.HWND, wintypes.POINT, wintypes.UINT]


def method(value):
    if value not in ("window", "direct", "mouse", "ax", "adb"):
        raise ValueError("不支持的点击方式")
    return value


def locate(target, route, point, extent):
    if size(target) != tuple(extent):
        raise ValueError("窗口大小已变化")
    hwnd = child = target[0]
    screen = gui.ClientToScreen(hwnd, point)
    if route in ("mouse", "ax"):
        if gui.GetForegroundWindow() != hwnd:
            raise ValueError("等待原窗口回到前台")
        child = gui.WindowFromPoint(screen)
        if not child or (child != hwnd and not gui.IsChild(hwnd, child)):
            raise ValueError("目标被遮挡")
    elif route == "window":
        # 每层重新换算客户区坐标。忽略不可见、禁用、透明控件，跨进程子窗口不投递。
        for _ in range(16):
            pos = gui.ScreenToClient(child, screen)
            hit = _child(child, wintypes.POINT(*pos), 1 | 2 | 4)
            if not hit or hit == child:
                break
            if not gui.IsChild(hwnd, hit) or identity(hit)[0][1] != target[1][0][1]:
                raise ValueError("目标子窗口已改变")
            child = hit
        else:
            raise ValueError("窗口层级异常")
    elif route != "direct":
        raise ValueError("点击方式已失效")
    if route == "ax" and (child == hwnd or gui.GetClassName(child).lower() != "button" or not gui.IsWindowEnabled(child)):
        raise ValueError("需要独立的系统按钮，请改用后台点击")
    if child != hwnd and identity(child)[0][1] != target[1][0][1]:
        raise ValueError("目标不属于原进程")
    x, y = gui.ScreenToClient(child, screen)
    w, h = gui.GetClientRect(child)[2:]
    if not (0 <= x < min(w, 32768) and 0 <= y < min(h, 32768)):
        raise ValueError("点击位置超出窗口")
    return child, win32api.MAKELONG(x, y)


def desktop_route(target, route):
    # 后台时不做全屏命中，也不把目标抢到前台。独立控件方式仍严格限于 Button。
    if route == "mouse" and gui.GetForegroundWindow() != target[0]:
        return "window"
    return route


def click(target, route, point, extent, verify, original=None, dwell=.042):
    route = desktop_route(target, route)
    child, pos = locate(target, route, point, extent)
    if original and original != (child, pos):
        raise ValueError("目标位置发生变化")
    verify()
    if route == "ax":
        gui.PostMessage(child, win32con.BM_CLICK, 0, 0)
        return
    gui.PostMessage(child, win32con.WM_MOUSEMOVE, 0, pos)
    verify()
    gui.PostMessage(child, win32con.WM_LBUTTONDOWN, 1, pos)
    try:
        time.sleep(dwell)
    finally:
        # 即使用户刚刚急停，之前发出的按下仍要配对松开，不把松开发给其他控件。
        try:
            gui.PostMessage(child, win32con.WM_LBUTTONUP, 0, pos)
        except gui.error:
            pass


class Moves:
    def __init__(self, emit):
        self.emit = emit
        self.ready = False
        self.input_lock = threading.Lock()
        self.series = Rounds()
        self.epoch = self.serial = self.sequence = 0
        self.reset()
        self.fen = self.best = None
        self.searching = False

    def reset(self):
        self.epoch += 1
        self.key = self.proof = self.target = self.posted = self.hand = None
        self.held = self.blocked = False
        self.blocked_points = None
        self.route = "window"
        self.phone = None

    def reset_all(self):
        self.reset()
        self.series.reset()

    def invalidate_search(self):
        self.epoch += 1
        self.proof = self.fen = self.best = None
        self.searching = False

    def verify_key(self, target, data):
        if not (self.ready and target and target == self.target and self.key and self.key == data.get("key")):
            raise ValueError("原窗口授权已结束")

    def hold(self):
        self.held = True
        self.hand = None
        self.invalidate_search()

    def available(self, target):
        try:
            size(target)
            return self.route != "ax" or gui.GetForegroundWindow() == target[0]
        except (ValueError, gui.error):
            return False

    def round(self, target, data, resume):
        self.verify_key(target, data)
        if not resume:
            self.hold()
            return True
        if data.get("side") not in ("red", "black"):
            raise ValueError("无法确定原窗口下方的颜色")
        if self.input_lock.locked() or not self.available(target):
            self.blocked = True
            return dict(waiting=True)
        self.verify_key(target, data)
        if data.get("newGame") or (self.held and self.posted and data.get("recheckedFen") == self.posted):
            self.posted = self.hand = None
            self.invalidate_search()
        self.side = "w" if data["side"] == "red" else "b"
        self.held = self.blocked = False
        return dict(ready=True)

    def hotkey(self, closed):
        if not user.RegisterHotKey(None, 1, 0x4003, 0xBE):
            return
        self.ready = True
        msg = wintypes.MSG()
        try:
            while not closed.wait(.025):
                if user.PeekMessageW(ct.byref(msg), None, 0x312, 0x312, 1):
                    self.reset_all()
                    self.emit("onMoveDisabled", "已紧急停止")
                    self.emit("onSeriesOff", "已紧急停止")
        finally:
            self.ready = False
            user.UnregisterHotKey(None, 1)

    def command(self, line):
        if line.startswith("position "):
            self.fen = line[13:] if line.startswith("position fen ") else None
        if line.split()[0] in ("position", "stop", "ucinewgame", "quit", "go"):
            self.searching = line.startswith("go ")
            self.best = self.proof = None

    def result(self, line):
        if line.startswith("bestmove ") and self.searching:
            self.best = line.split()[1]
            self.searching = False

    def arm(self, target, side, route="window", phone=None):
        if not target or not self.ready or side not in ("red", "black"):
            raise ValueError("请检查所选窗口和 Ctrl+Alt+. 快捷键是否可用")
        size(target)
        self.reset()
        self.route = method(route)
        self.phone = phone
        self.side = "w" if side == "red" else "b"
        self.target = target
        self.key = secrets.token_hex(16)
        return self.key

    def change_input(self, target, data, phone=None):
        route = method(data["method"])
        if not self.input_lock.acquire(False):
            return dict(busy=True)
        try:
            if data.get("channel") == "series":
                self.series.verify(target, data)
                self.series.pending = None
                self.series.route = route
                self.series.phone = phone
            elif data.get("channel") == "move":
                self.verify_key(target, data)
                self.epoch += 1
                self.proof = self.hand = None
                self.route = route
                self.phone = phone
                self.blocked_points = None
                self.blocked = False
            else:
                raise ValueError("未知操作")
            return dict(ready=True)
        finally:
            self.input_lock.release()

    def check(self, target, data):
        self.verify_key(target, data)
        if not (not self.held and self.fen and self.fen == data["fen"]
                and self.fen.split()[1:2] == [self.side] and self.best == data["move"]
                and re.fullmatch("[a-i][0-9][a-i][0-9]", self.best)):
            raise ValueError("当前引擎着法已过期")
        if not self.available(target):
            self.blocked = True
            raise ValueError("等待原窗口恢复")

    def play(self, target, data):
        # 急停不等待锁。落子前再次检查授权、棋盘、请求时效和窗口归属。
        self.verify_key(target, data)
        with self.input_lock:
            self.verify_key(target, data)
            if self.posted and data["fen"] == self.posted:
                return dict(sent=True)
            if self.series.pending and time.monotonic()-self.series.pending[1] < 2.5:
                return dict(defer="等待结算按钮消失")
            try:
                return self._send_pair(target, data)
            except (ValueError, gui.error, OSError) as exc:
                self.verify_key(target, data)
                if data["fen"] == self.posted:
                    return dict(partial="等待落点", phase="source", hand=(self.hand or {}).get("id", ""))
                return dict(defer=str(exc), block="window" if self.blocked else "frame")

    def _send_pair(self, target, data):
        self.check(target, data)
        proof, self.proof = self.proof, None
        if not proof or proof[0] != data["ticket"] or time.monotonic()-proof[1] > (2.4 if self.phone else .9) or proof[3] != self.epoch:
            raise ValueError("复核已过期")
        frame, route = proof[2], desktop_route(target, self.route)
        extent = tuple(frame["source"][2:])
        pair = points(frame, data["grid"], data["move"], data["flipped"])
        if route == "adb":
            device = self.phone
            if not device:
                raise ValueError("请先绑定安卓设备")
            def safe():
                self.check(target, data)
                if self.epoch != proof[3] or time.monotonic()-proof[1] > 3.5:
                    raise ValueError("手机画面已过期")
            self.serial += 1
            device.tap(pair[0], extent, safe)
            self.posted = data["fen"]
            time.sleep(min(550, max(160, int(data.get("gap",210))))/1000)
            device.tap(pair[1], extent, safe)
            return dict(phase="pair")
        try:
            controls = [locate(target, route, p, extent) for p in pair]
        except (ValueError, gui.error):
            if route in ("mouse", "ax"):
                self.blocked_points = (pair, extent)
                self.blocked = True
            raise
        if (controls[0][0] != controls[1][0]) != (route == "ax") or pair[0] == pair[1]:
            raise ValueError("棋盘不在同一控件内")

        def valid():
            self.check(target, data)
            if proof[3] != self.epoch:
                raise ValueError("棋盘或引擎已变化")

        def index(i):
            n = (9-int(data["move"][i+1]))*9+ord(data["move"][i])-97
            return 89-n if data["flipped"] else n

        hand = dict(id=secrets.token_hex(16), start=time.monotonic(), origin=index(0), dest=index(2),
                    flipped=data["flipped"], move=self.best, fen=self.fen, epoch=self.epoch,
                    baseline=proof[4] if len(proof)>4 else None, checks=0, votes=0,
                    source=True, observed=False, permit=None, done=False, task=data.get("task"),
                    audit=False, extent=extent, controls=controls, route=route, origin_frame=frame)
        self.serial += 1
        click(target, route, pair[0], extent, valid, controls[0])
        # 调用完成时急停或换窗可能已撤销原凭据，不能覆盖新局的手次。
        self.verify_key(target, data)
        self.posted, self.hand = data["fen"], hand
        time.sleep(min(550, max(160, int(data.get("gap", 210)))) / 1000)
        valid()
        if hand["baseline"] is not None:
            current = evidence.tiles(grab(target), frame)
            if evidence.disturbed(hand["baseline"], current, hand["origin"], hand["dest"]):
                raise ValueError("选子后棋盘已变化")
        if time.monotonic()-hand["start"] > 1.25:
            raise ValueError("等待棋盘恢复")
        click(target, route, pair[1], extent, valid, controls[1])
        hand.update(source=False, paired=time.monotonic(),
                    audit=route in ("window","direct","mouse") and hand["baseline"] is not None)
        return dict(phase="pair", hand=hand["id"], inspect=hand["audit"])

    def observe(self, target, frame, image, stamp):
        if not self.key or self.target != target:
            return
        if self.blocked and not self.input_lock.locked() and self.available(target):
            if self.blocked_points and desktop_route(target, self.route) in ("mouse", "ax"):
                pair, extent = self.blocked_points
                if image.size == extent:
                    try:
                        for p in pair:
                            locate(target, self.route, p, extent)
                    except (ValueError, gui.error):
                        return
                self.blocked_points = None
            self.blocked = False
            self.emit("onMoveReady", dict(key=self.key))
        h = self.hand
        if (h and not h["source"] and not h["observed"] and not h["done"] and
                h["paired"]+.60 < stamp < h["start"]+19.5 and self.epoch == h["epoch"]
                and evidence.selected(h["baseline"], evidence.tiles(image, frame), h["origin"], frame)):
            h["observed"] = True
            frame["selectedHand"] = h["id"]

    def owns(self, h, data):
        return (h is not None and h is self.hand and self.key and self.key == data.get("key")
                and h["id"] == data.get("hand") and h["fen"] == data.get("fen")
                and h["move"] == data.get("move") and h.get("task") == data.get("task"))

    def recover(self, op, target, data, scan):
        h = self.hand
        if op == "closeHand":
            if self.owns(h, data):
                self.hand = None
            return True
        if not self.input_lock.acquire(False):
            return dict(waiting=True)
        try:
            def valid():
                if (not self.owns(h, data) or h["done"] or self.epoch != h["epoch"] or
                        not (h["source"] or h["observed"] or h["audit"]) or time.monotonic()-h["start"] > 22
                        or self.series.pending and time.monotonic()-self.series.pending[1] < 2.5):
                    raise ValueError("本手不可补点")
                self.check(target, data)

            valid()
            start = time.monotonic()
            if op == "reviewHand":
                if h["checks"] >= 9:
                    return dict(retired=True)
                h["checks"] += 1
                h["permit"] = None
                image = grab(target)
                frame = scan(image)
                valid()
                sample = evidence.tiles(image, frame)
                # 新帧先独立定位。仅当几何一致，才沿原栅格采样，排除网格抖动造成的假变化。
                if (image.size == h["extent"] and evidence.aligned(h["baseline"], sample)):
                    sample = evidence.tiles(image, h["origin_frame"])
                fresh = time.monotonic()-start < .85 and image.size == h["extent"]
                yes = fresh and evidence.selected(h["baseline"], sample, h["origin"], frame)
                if yes:
                    h["observed"] = True
                # 只有整手投递后仍保持原状才允许慢速重试。看到过选中信号就只可能补终点。
                repeat = (fresh and h["audit"] and not h["observed"] and not h["source"]
                          and start-h["paired"] >= 1.2 and
                          evidence.unchanged(h["baseline"], sample, h["origin"], h["dest"], frame))
                if (not (yes or repeat) or h.get("repeat") != repeat or
                        h.get("size") != image.size or start-h.get("stamp", 0) > 2.2):
                    h.update(votes=0, first=start)
                h["votes"] += int(yes or repeat)
                self.sequence += 1
                h.update(frame=frame, size=image.size, stamp=start, seq=self.sequence, seen=sample, repeat=repeat)
                if ((repeat and h["votes"] >= 3 and start-h["first"] >= .68 and start-h["paired"] >= 2.05)
                        or (yes and h["votes"] >= 2 and start-h["first"] >= .16)):
                    h["permit"] = secrets.token_hex(16)
                return dict(frame=frame, selected=bool(yes), unchanged=repeat,
                            sequence=h["seq"], permit=h["permit"] or "")
            if (not h["permit"] or data.get("permit") != h["permit"] or data.get("sequence") != h["seq"]
                    or bool(data.get("repeatPair")) != h["repeat"] or start-h["stamp"] > .9):
                return dict(landed=False)
            frame = h["frame"]
            image = grab(target)
            latest = evidence.tiles(image, h["origin_frame"])
            repeat = h["repeat"]
            ok = (not h["observed"] and evidence.unchanged(h["baseline"], latest, h["origin"], h["dest"], frame)
                  if repeat else evidence.selected(h["baseline"], latest, h["origin"], frame))
            if (not ok or image.size != h["size"] or time.monotonic()-h["stamp"] > .95 or
                    evidence.disturbed(h["seen"], latest, h["origin"], h["dest"])):
                h.update(permit=None, votes=0)
                return dict(landed=False)
            pair = points(frame, data["grid"], h["move"], h["flipped"])
            route = desktop_route(target, h["route"])
            hits = [locate(target, route, point, h["size"]) for point in pair]
            if (any(hit[0] != old[0] for hit, old in zip(hits, h["controls"])) or
                    (repeat and h["observed"])):
                return dict(retired=True)
            # 在第一次投递前销毁凭据。即使落点阶段异常也不允许重复选子。
            valid()
            h.update(permit=None, checks=9)
            self.serial += 1
            if repeat:
                click(target, route, pair[0], h["size"], valid, hits[0], dwell=.078)
                time.sleep(.31)
                valid()
                current = evidence.tiles(grab(target), h["origin_frame"])
                if time.monotonic()-start > 1.1 or evidence.disturbed(h["baseline"], current, h["origin"], h["dest"]):
                    h["done"] = True
                    return dict(retired=True)
            click(target, route, pair[1], h["size"], valid, hits[1])
            h["done"] = True
            return dict(landed=True, retired=True)
        except (ValueError, gui.error, OSError):
            if h:
                h.update(permit=None, votes=0)
            return dict(waiting=True)
        finally:
            self.input_lock.release()
