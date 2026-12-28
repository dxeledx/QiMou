"""仅使用所选窗口的客户区像素。截图模板和棋盘证据都不记录桌面绝对坐标。"""
import base64
import io
import math

import numpy as np
from PIL import Image

PATCH = (40, 20)


def url(image, quality=90):
    out = io.BytesIO()
    image.save(out, "JPEG", quality=quality)
    return "data:image/jpeg;base64," + base64.b64encode(out.getvalue()).decode("ascii")


def inside(x, y):
    return .01 < x < .99 and .025 < y < .99


def patch(image, x, y, w, h):
    a, b = image.size
    box = (round((x-w/2)*a), round((y-h/2)*b), round((x+w/2)*a), round((y+h/2)*b))
    if box[0] < 0 or box[1] < 0 or box[2] > a or box[3] > b:
        return None
    if box[2] - box[0] < 12 or box[3] - box[1] < 8:
        return None
    return image.crop(box)


def mark(image, data):
    a, b = image.size
    w, h = data.get("w", 0), data.get("h", 0)
    if not (w and h):
        w, h = .27*min(a, b)/a, .135*min(a, b)/b
    x, y = data["x"], data["y"]
    part = patch(image, x, y, w, h)
    if part is None or not inside(x, y) or not (.01 < w < .9 and .005 < h < .8):
        raise ValueError("请框选窗口内的按钮文字或图标")
    pixels = np.asarray(part.resize(PATCH))
    if pixels.std(axis=(0, 1)).max() < 16:
        raise ValueError("此处特征太少，请选择有文字或图案的区域")
    return dict(x=x, y=y, w=w, h=h, aspect=a/b, thumb=url(part.resize((120, 60))),
                patch=base64.b64encode(pixels.tobytes()).decode("ascii"))


def decode_button(step):
    x, y, w, h = (float(step[k]) for k in ("x", "y", "w", "h"))
    px, py = float(step.get("clickX", x)), float(step.get("clickY", y))
    if not (inside(x, y) and inside(px, py) and .01 < w < .9 and .005 < h < .8
            and .1 < step["aspect"] < 6 and len(step["patch"]) == 3200):
        raise ValueError("请重新录制有效的续盘按钮")
    ref = np.frombuffer(base64.b64decode(step["patch"], validate=True), dtype=np.uint8)
    ref = ref.reshape(PATCH[1], PATCH[0], 3).astype(np.int16)
    if ref.std(axis=(0, 1)).max() < 16:
        raise ValueError("续盘模板缺少有效特征")
    return (x, y, w, h, px, py, step["aspect"], ref)


def locate(image, button):
    x, y, w, h, px, py, aspect, ref = button
    if abs(image.width/image.height/aspect - 1) > .032:
        return None
    # 先比对原位置，再搜索小范围的布局漂移。不跨屏找相似图案。
    def match(dx, dy):
        if not inside(px+dx, py+dy):
            return False
        crop = patch(image, x+dx, y+dy, w, h)
        if crop is None:
            return False
        delta = np.abs(np.asarray(crop.resize(PATCH)) - ref)
        return delta.mean() < 14 and (delta > 50).mean() < .07

    if match(0, 0):
        return px, py
    hits = []
    for dx in (-2, -1, 0, 1, 2):
        for dy in (-2, -1, 0, 1, 2):
            u, v = dx*min(.013, w/20), dy*min(.012, h/12)
            if (dx or dy) and match(u, v):
                hits.append((px+u, py+v))
    if not hits or np.ptp(hits, axis=0).max() > .02:
        return None
    return tuple(map(float, np.mean(hits, axis=0)))


def tiles(image, frame):
    """把棋盘归一到每格 20 像素，缩放后仍以交点为基准比较选中状态。"""
    if not frame or frame.get("covered") or frame.get("error") or not frame.get("grid"):
        return None
    ox, oy, width, height = frame["source"]
    if image.size != (width, height):
        return None
    x, y, w, h = frame["grid"]
    dx, dy = w/8, h/9
    wood = frame.get("jj") or {}
    if wood.get("solid", 0) >= 5 and wood.get("fit"):
        x, y, dx, dy = wood["fit"]
    if not (dx >= 8 and dy >= 8 and math.isfinite(x + y + dx + dy)):
        return None
    bounds = (ox+x-dx/2, oy+y-dy/2, ox+x+8.5*dx, oy+y+9.5*dy)
    grid = np.array(bounds) / [width, height, width, height]
    if grid.min() < -.04 or grid.max() > 1.04:
        return None
    pixels = np.asarray(image.transform((180, 200), Image.Transform.EXTENT, bounds,
                                        resample=Image.Resampling.BILINEAR), dtype=np.int16)
    return grid, pixels.reshape(10, 20, 9, 20, 3).transpose(0, 2, 1, 3, 4).reshape(90, 20, 20, 3)


_y, _x = np.ogrid[-19:21:2, -19:21:2]
_radius = _x**2 + _y**2
_core = _radius < 144
_ring = (_radius >= 144) & (_radius <= 400)


def aligned(before, after):
    return before is not None and after is not None and np.abs(before[0]-after[0]).max() <= .018


def changes(before, after):
    if not aligned(before, after):
        return None
    return np.abs(after[1]-before[1]).sum(axis=-1) >= 122


def disturbed(before, after, origin, dest):
    delta = changes(before, after)
    if delta is None:
        return True
    delta[origin] = False
    core, ring = delta[:, _core].sum(1), delta[:, _ring].sum(1)
    return core[dest] > 58 or ((core > 42) | (ring > 65)).sum() >= 4


def selected(before, after, origin, frame):
    delta = changes(before, after)
    if delta is None or frame.get("covered") or frame.get("error"):
        return False
    core, ring = delta[:, _core].sum(1), delta[:, _ring].sum(1)
    sectors = (delta[origin] & _ring).reshape(2, 10, 2, 10).sum(axis=(1, 3))
    halo = ring[origin] >= 24 and core[origin] <= 27 and (sectors >= 5).sum() >= 3
    rows = (frame.get("jj") or {}).get("squares") or frame.get("woodCheck") or []
    raised = [i for i, r in enumerate(rows) if r and len(r) >= 7 and r[6]]
    if raised and raised != [origin]:
        return False
    if not halo and not (raised and core[origin]+ring[origin] >= 36):
        return False
    core[origin] = ring[origin] = 0
    return bool(core.max() <= 35 and ring.max() <= 46 and ((core + ring) > 24).sum() <= 3)


def unchanged(before, after, origin, dest, frame):
    """重试整手比补落点严格。90 格都要与投递前一致，容忍少量视频压缩噪声。"""
    delta = changes(before, after)
    if delta is None or frame.get("covered") or frame.get("error") or frame.get("cached"):
        return False
    for rows in ((frame.get("jj") or {}).get("squares"), frame.get("woodCheck")):
        if any(r and len(r) > 6 and r[6] for r in rows or []):
            return False
    change = delta.sum(axis=(1, 2))
    return bool(change[origin] <= 4 and change[dest] <= 4 and change.max() <= 9 and change.sum() <= 105)
