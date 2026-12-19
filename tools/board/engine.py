"""Desk engine: a perspective camera over a lit investigation desk (2.5D). Used by tools/board/render.py.

World: x right, y down on the desk, z up to the camera (units ~ px at 1080 wide when camera w = 1080).
Camera = look-at point (x, y), w (desk width visible), pitch (tilt back, deg), roll (deg).
Items are textured quads with a lift z and real soft shadows; blur and dim per item come from its focus weight.
"""
import math
import cv2
import numpy as np

cv2.setNumThreads(1)
W, H = 1080, 1920
FOCAL = 1.75 * W
LIGHT_DIR = (0.55, 0.85)          # shadow direction on the desk


def smooth(x):
    x = min(1.0, max(0.0, x))
    return x * x * x * (x * (6 * x - 15) + 10)


def out_cubic(x):
    x = min(1.0, max(0.0, x))
    return 1 - (1 - x) ** 3


def lerp(a, b, s):
    return a + (b - a) * s


class Cam:
    def __init__(self, x, y, w, pitch=0.0, roll=0.0):
        self.x, self.y, self.w, self.pitch, self.roll = x, y, w, pitch, roll
        p, r = math.radians(pitch), math.radians(roll)
        D = FOCAL * w / W
        self.C = np.array([x, y + D * math.sin(p), D * math.cos(p)])
        F = np.array([0, -math.sin(p), -math.cos(p)])
        R = np.array([1.0, 0, 0])
        Dn = np.array([0, math.cos(p), -math.sin(p)])
        c, s = math.cos(r), math.sin(r)
        self.M = np.stack([c * R + s * Dn, -s * R + c * Dn, F])
        self.scale = W / w            # px per unit at the look point

    def project(self, pts):
        q = (np.asarray(pts, np.float64) - self.C) @ self.M.T
        z = np.maximum(q[:, 2], 1.0)
        return np.stack([W / 2 + FOCAL * q[:, 0] / z, H / 2 + FOCAL * q[:, 1] / z], 1)

    def unproject(self, uv):
        uv = np.asarray(uv, np.float64)
        d = np.stack([(uv[:, 0] - W / 2) / FOCAL, (uv[:, 1] - H / 2) / FOCAL, np.ones(len(uv))], 1) @ self.M
        t = -self.C[2] / np.minimum(d[:, 2], -1e-3)
        return self.C[None, :2] + d[:, :2] * t[:, None]


def pyramid(rgba):
    """RGBA uint8 -> list of premultiplied float-ready uint8 mip levels."""
    a = rgba[..., 3:4].astype(np.float32) / 255
    pm = np.dstack([(rgba[..., :3] * a).astype(np.uint8), rgba[..., 3]])
    out = [pm]
    while min(out[-1].shape[:2]) > 24 and len(out) < 8:
        out.append(cv2.pyrDown(out[-1]))
    return out


def quad(cx, cy, w, h, rot, z):
    r = math.radians(rot)
    c, s = math.cos(r), math.sin(r)
    pts = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]
    return np.array([[cx + c * x - s * y, cy + s * x + c * y, z] for x, y in pts])


def local(item, u, v):
    """Item-normalised (u, v) -> world x, y."""
    r = math.radians(item["rot"])
    x, y = (u - 0.5) * item["w"], (v - 0.5) * item["h"]
    return item["x"] + math.cos(r) * x - math.sin(r) * y, item["y"] + math.sin(r) * x + math.cos(r) * y


def _roi(q, margin=3):
    if not np.isfinite(q).all():
        return None
    x0, y0 = np.floor(q.min(0)).astype(int) - margin
    x1, y1 = np.ceil(q.max(0)).astype(int) + margin
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    return None if x1 - x0 < 2 or y1 - y0 < 2 else (x0, y0, x1, y1)


def warp(levels, q, blur=0.0):
    """Warp a mip pyramid onto screen quad q. blur = extra mip levels (continuous). Returns (roi, premult float32 rgba)."""
    roi = _roi(q)
    if roi is None:
        return None
    side = max(np.linalg.norm(q[1] - q[0]), np.linalg.norm(q[2] - q[3]), 1.0)
    lv = max(0.0, math.log2(max(levels[0].shape[1] / side, 1e-3)) - 0.35)
    # blur is asked in screen terms: a magnified texture needs deeper levels to look soft
    lv = min(len(levels) - 1.0, max(lv, 0) + blur)
    i, f = int(lv), lv - int(lv)
    x0, y0, x1, y1 = roi
    res = None
    for k, wt in ((i, 1 - f), (min(i + 1, len(levels) - 1), f)):
        if wt < 0.02:
            continue
        t = levels[k]
        h, w = t.shape[:2]
        src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
        M = cv2.getPerspectiveTransform(src, (q - (x0, y0)).astype(np.float32))
        im = cv2.warpPerspective(t, M, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR if lv > 0.05 else cv2.INTER_CUBIC,
                                 borderMode=cv2.BORDER_CONSTANT, borderValue=0).astype(np.float32)
        if im.ndim == 2:
            im = im[..., None]
        res = im * wt if res is None else res + im * wt
    return roi, res


def over(dst, hit, gain=1.0, opacity=1.0):
    if hit is None:
        return
    (x0, y0, x1, y1), im = hit
    if opacity < 1:
        im = im * opacity
    d = dst[y0:y1, x0:x1]
    d *= 1 - im[..., 3:4] / 255
    d += im[..., :3] * gain


def multiply(dst, hit, color, strength=1.0):
    if hit is None:
        return
    (x0, y0, x1, y1), im = hit
    m = im[..., -1:] / 255 * strength
    dst[y0:y1, x0:x1] *= 1 - m * (1 - np.float32(color) / 255)


_SH = None


def shadow_tex():
    global _SH
    if _SH is None:
        a = np.zeros((256, 256), np.float32)
        a[56:200, 56:200] = 255
        soft = cv2.GaussianBlur(a, (0, 0), 20)
        hard = cv2.GaussianBlur(a, (0, 0), 6)
        _SH = [np.dstack([np.zeros((256, 256, 3), np.uint8), x.astype(np.uint8)]) for x in (soft, hard)]
    return _SH


def draw_shadow(dst, cam, it, z, opacity):
    soft, hard = shadow_tex()
    k = 256 / 144
    lift = 10 + z
    for tex, off, op in ((hard, 0.25, 0.55 * math.exp(-z / 60)), (soft, 0.9, 0.62 * math.exp(-z / 420))):
        g = 1 + (0.02 if tex is hard else 0.05)
        q3 = quad(it["x"] + LIGHT_DIR[0] * lift * off, it["y"] + LIGHT_DIR[1] * lift * off,
                  it["w"] * k * g, it["h"] * k * g, it["rot"], 0.5)
        q = cam.project(q3)
        roi = _roi(q)
        if roi is None or op * opacity < 0.02:
            continue
        x0, y0, x1, y1 = roi
        M = cv2.getPerspectiveTransform(np.float32([[0, 0], [256, 0], [256, 256], [0, 256]]), (q - (x0, y0)).astype(np.float32))
        m = cv2.warpPerspective(tex[..., 3], M, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR).astype(np.float32)[..., None]
        dst[y0:y1, x0:x1] *= 1 - m / 255 * op * opacity


def light_map(cam, lx, ly, radius, amb=0.2, flat=0.0):
    gx, gy = np.meshgrid(np.linspace(0, W, 19), np.linspace(0, H, 33))
    wp = cam.unproject(np.stack([gx.ravel(), gy.ravel()], 1))
    r = np.hypot(wp[:, 0] - lx, wp[:, 1] - ly) / radius
    L = amb + (1.12 - amb) * np.exp(-(r ** 2.2))
    L = L * (1 - flat) + flat
    return cv2.resize(L.reshape(33, 19).astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)[..., None]


def draw_string(dst, cam, a, b, prog, z=34, color=(196, 24, 22), width=5.0, sag=0.06):
    """Red evidence string from world point a to b (prog 0..1), with its shadow on the desk."""
    n = 40
    s = np.linspace(0, prog, max(2, int(n * prog) + 1))
    L = math.hypot(b[0] - a[0], b[1] - a[1])
    bow = np.sin(s * math.pi) * L * sag
    xs, ys = a[0] + (b[0] - a[0]) * s, a[1] + (b[1] - a[1]) * s + bow
    th = max(1, int(round(width * cam.scale)))
    for zz, off, col, op, w in ((1, 12, (0, 0, 0), 0.45, th + 2), (z, 0, color, 1.0, th), (z, -0.8, (238, 92, 80), 0.6, max(1, th // 3))):
        p = cam.project(np.stack([xs + off * 0.6, ys + off, np.full_like(xs, zz)], 1))
        if not np.isfinite(p).all():
            return
        roi = _roi(p, 12)
        if roi is None:
            return
        x0, y0, x1, y1 = roi
        m = np.zeros((y1 - y0, x1 - x0), np.uint8)
        cv2.polylines(m, [np.round((np.clip(p, -4000, 6000) - (x0, y0)) * 8).astype(np.int32)], False, 255, w, cv2.LINE_AA, 3)
        if col == (0, 0, 0):
            m = cv2.GaussianBlur(m, (0, 0), 3)
        a_ = m.astype(np.float32)[..., None] / 255 * op
        d = dst[y0:y1, x0:x1]
        d *= 1 - a_
        d += a_ * np.float32(col)


_PIN = {}


def pin_tex(color):
    if color not in _PIN:
        s = 160
        yy, xx = np.mgrid[0:s, 0:s].astype(np.float32)
        r = np.hypot(xx - 80, yy - 80)
        a = np.clip((62 - r) / 1.6, 0, 1)
        hl = np.exp(-(((xx - 60) ** 2 + (yy - 56) ** 2) / 260))
        sh = np.clip(1.12 - r / 95 - (xx + yy - 160) / 420, 0.3, 1.25)
        rgb = np.float32(color)[None, None] * sh[..., None] + 190 * hl[..., None]
        _PIN[color] = pyramid(np.dstack([np.clip(rgb, 0, 255), a * 255]).astype(np.uint8))
    return _PIN[color]


def draw_pin(dst, cam, x, y, z=40, size=46, color=(214, 30, 26), opacity=1.0):
    it = dict(x=x, y=y, w=size * 0.8, h=size * 0.8, rot=0)
    draw_shadow(dst, cam, it, z * 0.6, opacity)
    over(dst, warp(pin_tex(color), cam.project(quad(x, y, size, size, 0, z))), 1.0, opacity)


_VIG = _VIG3 = None


def post(img, rng_frame, flat=0.0):
    """Bloom, soft contrast, vignette, film grain. img float32 RGB 0..255."""
    global _VIG, _VIG3
    if _VIG is None:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        r = np.hypot((xx - W / 2) / (W * 0.72), (yy - H / 2) / (H * 0.66))
        _VIG = (1 - 0.62 * np.clip(r - 0.35, 0, 1) ** 1.6)[..., None]
        _VIG3 = np.repeat(_VIG, 3, 2).astype(np.float32)
    small = cv2.resize(img, (W // 8, H // 8), interpolation=cv2.INTER_AREA)
    glow = cv2.GaussianBlur(np.clip(small - 140, 0, None), (0, 0), 7)
    x = cv2.scaleAdd(cv2.resize(glow, (W, H), interpolation=cv2.INTER_LINEAR), 0.32, np.ascontiguousarray(img, np.float32))
    x = np.clip(x, 0, 1.15 * 255, out=x)
    x = cv2.addWeighted(x, 1.10, cv2.multiply(x, x), -0.10 / 255, -0.012 * 255)      # gentle lift of contrast
    x = cv2.transform(x, _GRADE)                             # slightly desaturated, a little warm
    v = _VIG3 if not flat else _VIG3 * (1 - flat) + flat
    x = cv2.multiply(x, v)
    return cv2.convertScaleAbs(np.clip(cv2.add(x, grain(rng_frame)), 0, 255, out=x))


_L = np.float32([0.3, 0.59, 0.11])
_GRADE = (np.eye(3, dtype=np.float32) * 0.86 + 0.14 * np.stack([_L] * 3)) * np.float32([1.02, 1.0, 0.955])[:, None]
_GR = {}


def grain(n):
    """Film grain: 8 fields, flipped and shifted per frame, so it never repeats visibly."""
    if n % 8 not in _GR:
        g = np.random.default_rng(n % 8).normal(0, 1, (H // 2 + 64, W // 2 + 64)).astype(np.float32) * 0.020 * 255
        _GR[n % 8] = cv2.cvtColor(cv2.resize(g, (W + 128, H + 128), interpolation=cv2.INTER_LINEAR), cv2.COLOR_GRAY2BGR)
    dx, dy = (n * 37) % 128, (n * 59) % 128
    return np.ascontiguousarray(_GR[n % 8][dy:dy + H, dx:dx + W])


def set_scale(k):
    """Draw at 1/k size (fast camera moves are motion-blurred anyway)."""
    global W, H, FOCAL
    W, H = 1080 // k, 1920 // k
    FOCAL = 1.75 * W
