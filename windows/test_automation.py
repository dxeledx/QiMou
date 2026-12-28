"""Windows 后台投递与续盘回归。真实消息只发给本测试自行创建的窗口。"""
import threading
import time
import unittest
import uuid
from unittest.mock import patch

from PIL import Image, ImageDraw
import win32api
import win32con
import win32gui as gui

import capture
import evidence


FRAME = dict(source=[0, 0, 450, 500], grid=[25, 25, 400, 450])
GRID = [25, 25, 50, 50]


def board(highlight=-1):
    im = Image.new("RGB", (450, 500), (240, 206, 148))
    d = ImageDraw.Draw(im)
    for i in range(90):
        x, y = 25+50*(i % 9), 25+50*(i//9)
        d.ellipse((x-17, y-17, x+17, y+17), outline="brown", width=2)
        if i == highlight:
            d.ellipse((x-23, y-23, x+23, y+23), outline="blue", width=5)
    return im


def dialog():
    im = Image.new("RGB", (450, 500), "#192237")
    d = ImageDraw.Draw(im)
    d.rectangle((166, 221, 284, 279), fill="#eba905")
    d.polygon([(193, 230), (193, 270), (227, 250)], fill="#132621")
    d.rectangle((240, 231, 248, 269), fill="#132621")
    return im


class InputTests(unittest.TestCase):
    def test_timing_and_scope(self):
        self.assertTrue(evidence.selected(evidence.tiles(board(), FRAME),
                                         evidence.tiles(board(81), FRAME), 81, FRAME))
        for wrong in (board(), board(82), dialog()):
            self.assertFalse(evidence.selected(evidence.tiles(board(), FRAME),
                                              evidence.tiles(wrong, FRAME), 81, FRAME))
        marker = evidence.mark(dialog(), dict(x=.5, y=.5))
        tag = evidence.decode_button(marker)
        self.assertEqual(evidence.locate(dialog(), tag), (.5, .5))
        self.assertIsNone(evidence.locate(board(), tag))
        with self.assertRaises(ValueError):
            evidence.mark(Image.new("RGB", (400, 400)), dict(x=.5, y=.5))

    def test_rounds(self):
        moves = capture.Moves(lambda *_: None)
        series = moves.series
        marker = evidence.mark(dialog(), dict(x=.5, y=.5))
        target = (102, "test")
        calls = []
        data = dict(key=series.arm(target, dict(steps=[marker], limit=2, delay=400, any=True), "window"))
        clock = [100.]

        def probe(frame):
            return series.check(target, data, lambda _: frame, moves, lambda *args: calls.append(args[1:3]))

        with patch("rounds.time.monotonic", side_effect=lambda: clock[0]):
            self.assertEqual(probe(dialog())["state"], "confirming")
            self.assertEqual(probe(dialog())["state"], "confirming")
            self.assertEqual(probe(board())["state"], "waiting")
            with moves.input_lock:
                self.assertEqual(probe(dialog())["state"], "idle")
            for n in range(2):
                clock[0] += 2
                self.assertEqual(probe(dialog())["state"], "confirming")
                clock[0] += .55
                self.assertTrue(probe(dialog())["done"])
                clock[0] += 1
                self.assertEqual(probe(dialog())["state"], "done")
                self.assertTrue(series.clear_on(board(), clock[0]))
                old = data["key"]
                data["key"] = series.advance()
                self.assertEqual(bool(data["key"]), n == 0)
                self.assertRaises(ValueError, series.verify, target, dict(key=old))
            self.assertEqual(calls, [("window", (225, 250))]*2)

    def test_lost_destination(self):
        moves = capture.Moves(lambda *_: None)
        moves.ready = True
        target = (200, "test")
        events = []
        with patch.object(capture, "size", return_value=(450, 500)), \
                patch.object(capture, "locate", side_effect=lambda t, r, p, sz: (1, p)), \
                patch.object(capture, "click", side_effect=lambda *args: events.append(args[2])), \
                patch.object(capture, "grab", return_value=board(81)):
            key = moves.arm(target, "red")
            moves.command("position fen start w - - 0 1")
            moves.command("go movetime 300")
            moves.result("bestmove a0i9")
            moves.proof = ("p", time.monotonic(), FRAME, moves.epoch, evidence.tiles(board(), FRAME))
            data = dict(key=key, fen=moves.fen, move=moves.best, grid=GRID, flipped=False, ticket="p")
            hand = moves.play(target, data)
            self.assertEqual(hand["phase"], "pair")
            data.update(hand=hand["hand"])
            frame = dict(FRAME)
            moves.observe(target, frame, board(81), moves.hand["paired"]+.9)
            self.assertEqual(frame["selectedHand"], hand["hand"])
            check = lambda op: moves.recover(op, target, data, lambda _: FRAME)
            self.assertFalse(check("reviewHand")["permit"])
            time.sleep(.2)
            result = check("reviewHand")
            self.assertTrue(result["permit"])
            data.update(sequence=result["sequence"], permit=result["permit"])
            self.assertTrue(check("landHand")["landed"])
            self.assertFalse(check("landHand").get("landed"))
            self.assertEqual(events, [(25, 475), (425, 25), (425, 25)])
            moves.reset_all()
            self.assertFalse(check("landHand").get("landed"))

    def test_occluded_native_window(self):
        # 另一张测试窗体完全盖住棋盘。消息按客户区递归查找，不能选择覆盖层。
        events = []
        ready, stop = threading.Event(), threading.Event()
        handles = []

        def run():
            name = "QiMouFixture" + uuid.uuid4().hex

            def receive(hwnd, msg, wp, lp):
                if msg in (win32con.WM_LBUTTONDOWN, win32con.WM_LBUTTONUP):
                    events.append((hwnd, msg, lp & 65535, lp >> 16))
                    return 0
                return gui.DefWindowProc(hwnd, msg, wp, lp)

            cls = gui.WNDCLASS()
            cls.hInstance, cls.lpszClassName, cls.lpfnWndProc = win32api.GetModuleHandle(None), name, receive
            gui.RegisterClass(cls)
            try:
                def create(parent, x, y):
                    hwnd = gui.CreateWindowEx(0x08000000, name, "QiMou test",
                        win32con.WS_VISIBLE | (win32con.WS_CHILD if parent else win32con.WS_POPUP),
                        x, y, 450, 500, parent, 0, cls.hInstance, None)
                    handles.append(hwnd)
                    return hwnd
                root = create(0, 50, 50)
                create(create(root, 12, 16), 2, 3)
                cover = create(0, 50, 50)
                gui.SetWindowPos(cover, win32con.HWND_TOP, 50, 50, 450, 500, win32con.SWP_NOACTIVATE)
                ready.set()
                while not stop.wait(.005):
                    gui.PumpWaitingMessages()
            finally:
                for hwnd in reversed(handles):
                    gui.DestroyWindow(hwnd)
                gui.UnregisterClass(name, cls.hInstance)

        thread = threading.Thread(target=run, daemon=True)
        thread.start()
        try:
            self.assertTrue(ready.wait(4))
            root, child, leaf, cover = handles
            target = root, capture.identity(root)
            cursor = win32api.GetCursorPos()
            front = gui.GetForegroundWindow()
            self.assertNotEqual(front, root)
            for route in ("window", "direct"):
                capture.click(target, route, (111, 123), (450, 500), lambda: None)
            for _ in range(50):
                if len(events) == 4:
                    break
                time.sleep(.02)
            self.assertEqual([(e[0],e[2],e[3]) for e in events], [(leaf,97,104)]*2+[(root,111,123)]*2)
            self.assertEqual(gui.GetForegroundWindow(), front)
            self.assertEqual(win32api.GetCursorPos(), cursor)
            self.assertRaises(ValueError, capture.locate, target, "mouse", (111,123), (450,500))
            print("Win32: nested child, direct root and no cursor/focus changes OK")
            # 保留真实的失焦子窗口和前景遮盖层。只替换棋盘像素输入，核对每个实际收到的按下和松开。
            def received(count):
                for _ in range(80):
                    if len(events) >= count:
                        break
                    time.sleep(.012)
                self.assertEqual(len(events), count)
                self.assertEqual(gui.GetForegroundWindow(), front)
                self.assertEqual(win32api.GetCursorPos(), cursor)
                self.assertTrue(all(e[0] == leaf for e in events))
                self.assertEqual([e[1] for e in events],
                                [win32con.WM_LBUTTONDOWN,win32con.WM_LBUTTONUP]*(count//2))

            def replay(ctl, req, image):
                def scan(_):
                    return dict(FRAME)
                with patch.object(capture, "grab", return_value=image):
                    return ctl.recover("reviewHand", target, req, scan)

            for method in ("window","mouse"):
                events.clear()
                ctl = capture.Moves(lambda *_: None)
                ctl.ready = True
                key = ctl.arm(target, "red", method)
                ctl.command("position fen start w - - 0 1")
                ctl.command("go movetime 300")
                ctl.result("bestmove a0i9")
                original = board()
                ctl.proof = ("p",time.monotonic(),FRAME,ctl.epoch,evidence.tiles(original,FRAME))
                req = dict(key=key,fen=ctl.fen,move=ctl.best,grid=GRID,flipped=False,ticket="p",task="real")
                with patch.object(capture,"grab",return_value=original):
                    sent = ctl.play(target,req)
                self.assertTrue(sent["inspect"])
                received(4)
                req.update(hand=sent["hand"])
                time.sleep(1.28)
                # 模拟首轮取到的全是遮挡帧。超过旧的 12 秒时限后，仍只允许原手接受新证据。
                for _ in range(5):
                    self.assertFalse(replay(ctl,req,board(80))["permit"])
                ctl.hand["start"] -= 12
                ctl.hand["paired"] -= 12
                self.assertEqual(len(events),4)
                for i in range(3):
                    if i:
                        time.sleep(.45)
                    proof = replay(ctl,req,original)
                    self.assertTrue(proof["unchanged"])
                    self.assertEqual(bool(proof["permit"]),i == 2)
                req.update(permit=proof["permit"],sequence=proof["sequence"],repeatPair=True)
                with patch.object(capture,"grab",return_value=original):
                    self.assertTrue(ctl.recover("landHand",target,req,None)["landed"])
                    self.assertFalse(ctl.recover("landHand",target,req,None).get("landed"))
                received(8)
                print("Late receipt: five rejected reads, one retry, no duplicate",method,flush=True)
                self.assertEqual([(x,y) for _,_,x,y in events],[(11,456)]*2+[(411,6)]*2+[(11,456)]*2+[(411,6)]*2)
                series=ctl.series
                marker=evidence.mark(dialog(),dict(x=.5,y=.5))
                ticket=dict(key=series.arm(target,dict(steps=[marker],limit=2,delay=400,any=True),method))
                def poll():
                    return series.check(target,ticket,lambda _:dialog(),ctl,capture.click)
                self.assertEqual(poll()["state"],"confirming")
                time.sleep(.41)
                self.assertEqual(poll()["state"],"clicked")
                self.assertEqual(poll()["state"],"done")
                received(10)
                self.assertEqual(events[-1][2:],(211,231))
                ctl.reset_all()
                print("Occluded window: verified move, bounded retry and next match",method,flush=True)
        finally:
            stop.set()
            thread.join(3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
