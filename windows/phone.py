"""只在用户选择安卓触控后使用本机已有的 adb 和已授权设备。"""
import io
import re
import shutil
import subprocess

from PIL import Image


def run(*args, timeout=4):
    exe = shutil.which("adb.exe")
    if not exe:
        raise ValueError("请先安装 Android 平台工具，并将 adb.exe 加入 PATH")
    try:
        proc = subprocess.run([exe, *args], capture_output=True, timeout=timeout,
                              check=True, creationflags=subprocess.CREATE_NO_WINDOW)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError("手机连接中断或触控未确认") from exc
    return proc.stdout


class Devices:
    def __init__(self):
        self.permitted = set()

    def list(self):
        choices = []
        for line in run("devices", "-l", timeout=7).decode("utf8", "replace").splitlines():
            fields = line.split()
            if len(fields) < 2 or fields[1] != "device" or not re.fullmatch(r"[\w.:-]{1,160}", fields[0]):
                continue
            model = next((item[6:] for item in fields[2:] if item.startswith("model:")), "Android")
            choices.append(dict(serial=fields[0], model=model))
        self.permitted = {item["serial"] for item in choices}
        return choices

    def bind(self, data):
        if data.get("method") != "adb":
            return None
        serial = data.get("serial")
        if serial not in self.permitted:
            raise ValueError("请先检测并选择已授权的手机")
        return Device(serial)


class Device:
    def __init__(self, serial):
        self.serial = serial
        self.focus = self.foreground()

    def foreground(self):
        raw = run("-s", self.serial, "shell", "dumpsys", "window", "windows")
        match = re.search(rb"mCurrentFocus=Window\{([^}\r\n]+)\}", raw)
        if not match or b"/" not in match[1]:
            raise ValueError("无法确定手机前台窗口")
        return match[1]

    def check(self):
        if self.foreground() != self.focus:
            raise ValueError("手机前台窗口已改变，操作已取消")

    def image(self):
        self.check()
        raw = run("-s", self.serial, "exec-out", "screencap", "-p")
        if not raw.startswith(b"\x89PNG") or len(raw) > 24*1024**2:
            raise ValueError("手机画面不可用")
        with Image.open(io.BytesIO(raw)) as im:
            if min(im.size) < 200 or max(im.size) > 5400:
                raise ValueError("手机画面尺寸异常")
            return im.convert("RGB")

    def tap(self, point, size, verify):
        if not all(0 < i < d for i,d in zip(point, size)):
            raise ValueError("手机触点无效")
        self.check()
        verify()
        run("-s", self.serial, "shell", "input", "tap", *map(str, point), timeout=2)
