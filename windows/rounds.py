"""续盘只识别用户录制的按钮。候选不占用走棋锁，最终重取一帧再投递。"""
import secrets
import time

import evidence


class Rounds:
    def __init__(self):
        self.reset()

    def reset(self):
        self.reference = self.shot = self.key = self.target = self.pending = None
        self.phone = None
        self.steps = []
        self.used = set()
        self.count = self.after = self.clicked_at = 0
        self.last = None
        self.awaiting = False

    def arm(self, target, data, route, phone=None):
        steps = data["steps"]
        if not isinstance(steps, list) or not 1 <= len(steps) <= 6:
            raise ValueError("请先设置 1 至 6 个续盘目标")
        templates = [evidence.decode_button(s) for s in steps]
        self.reset()
        self.phone = phone
        self.steps, self.target, self.route = templates, target, route
        self.limit = max(0, min(50, int(data["limit"])))
        self.delay = max(.35, min(3., float(data["delay"])/1000))
        self.any_order = bool(data["any"])
        self.key = secrets.token_hex(16)
        return self.key

    def verify(self, target, data):
        if not self.key or self.target != target or data.get("key") != self.key:
            raise ValueError("原窗口的续盘授权已结束")

    def advance(self):
        if self.used:
            self.count += 1
        if self.limit and self.count >= self.limit:
            self.reset()
            return False
        self.used.clear()
        self.after = time.monotonic()+1.2
        self.pending = self.last = None
        self.awaiting = False
        self.key = secrets.token_hex(16)
        return self.key

    def clear_on(self, image, stamp):
        # 同题重开时棋子完全相同，必须确认点击后的结算按钮已经消失。
        key, button = self.key, self.last
        return bool(key and self.awaiting and button and stamp > self.clicked_at+.55
                    and not evidence.locate(image, button) and self.key == key)

    def find(self, image):
        for i, button in enumerate(self.steps):
            if i in self.used:
                continue
            hit = evidence.locate(image, button)
            if hit:
                return i, hit
            if not self.any_order:
                break
        return None

    def check(self, target, data, grab, moves, click):
        self.verify(target, data)
        now = time.monotonic()
        if self.awaiting or (self.used and now-self.clicked_at > 30):
            self.awaiting = True
            return dict(state="done")
        if now < self.after or moves.input_lock.locked():
            return dict(state="idle")
        # 第一张图来自一次独立的窗口采集。仅同一按钮、同一位置且跨过最短间隔才能进入执行阶段。
        generation, route = moves.serial, self.route
        image = grab(target)
        match = self.find(image)
        self.verify(target, data)
        if generation != moves.serial or route != self.route or time.monotonic()-now > .85:
            return dict(state="waiting")
        if not match:
            self.pending = None
            return dict(state="waiting")
        i, pos = match
        vote = self.pending
        if not vote or vote[0] != i or now-vote[1] > 2.5 or not near(vote[2], pos):
            self.pending = (i, now, pos)
            return dict(state="confirming", button=i+1)
        if now-vote[1] < .32:
            return dict(state="confirming", button=i+1)
        if not moves.input_lock.acquire(False):
            return dict(state="idle")
        try:
            self.verify(target, data)
            if generation != moves.serial or route != self.route or self.pending is not vote:
                return dict(state="waiting")
            button = self.steps[i]
            recent = grab(target)
            hit = evidence.locate(recent, button)
            self.verify(target, data)
            self.pending = None
            if not hit or not near(pos, hit) or recent.size != image.size or time.monotonic()-now > .95:
                return dict(state="waiting")
            # 仍在显示同一个旧按钮时，不允许重叠的另一个模板再次点击。
            if self.last:
                old = evidence.locate(recent, self.last)
                if old and near(old, hit, .025):
                    return dict(state="waiting")
            point = tuple(round(a*b) for a, b in zip(hit, recent.size))
            if route == "adb":
                # 同一按钮必须同时出现在投屏和对应手机。触控结果不明时不自动重发。
                device = self.phone
                original = device.image()
                found = evidence.locate(original, button)
                if not found or not near(found, hit, .06) or time.monotonic()-now > 2.4:
                    return dict(state="suspended")
                point = tuple(round(x*d) for x,d in zip(found,original.size))
                try:
                    device.tap(point, original.size, lambda: self.verify(target,data))
                except ValueError:
                    self.awaiting = True
                    raise
            else:
                click(target, route, point, recent.size, lambda: self.verify(target, data))
            self.verify(target, data)
            if moves.key:
                moves.hold()
            self.clicked_at = time.monotonic()
            self.after = self.clicked_at + self.delay
            self.used.add(i)
            self.last = button
            self.awaiting = len(self.used) == len(self.steps)
            return dict(state="clicked", button=i+1, count=len(self.used), done=self.awaiting,
                        final=bool(self.awaiting and self.limit and self.count+1 >= self.limit))
        finally:
            moves.input_lock.release()


def near(a, b, epsilon=.012):
    return max(abs(a[0]-b[0]), abs(a[1]-b[1])) < epsilon
