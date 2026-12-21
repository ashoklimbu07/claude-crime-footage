"""Desk props: every item kind -> an RGBA texture (uint8). One function per kind; args = the item dict of the edit file.

print   src, crop [x0,y0,x1,y1] 0..1, border, grade (bw|cold|none)        a glossy photo print (video=True: live footage)
doc     src, crop                                                          a real document page (png/jpg of the real thing)
map     src, crop, tone (aerial|paper)                                     a folded paper map
card    lines [[text, size, color?], ...]                                  a typed index card
phone   states [[on, [line, ...]], ...]                                    a 2006 phone, its screen changes on the word
chart   low, high, mark [[feet_in, label], ...]                            a police height chart with a faceless figure
cutout  src (png made by tools/media/cutout.py), rim                       a person cut out of a photo, white scissor rim (lift it: z=45)
paper                                                                       a blank sheet (for sketch marks)
Rule: only text that is in the script's facts. No filler text, stamps, tape or fake headlines.
"""
import math
from functools import lru_cache
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

F = "C:/Windows/Fonts/"
RNG = np.random.default_rng(7)


def font(name, px):
    return ImageFont.truetype(F + name, int(px))


def noise(h, w, scale, seed=0, amp=1.0):
    r = np.random.default_rng(seed)
    n = r.normal(0, 1, (max(2, h // scale + 2), max(2, w // scale + 2))).astype(np.float32)
    return cv2.resize(n, (w, h), interpolation=cv2.INTER_CUBIC) * amp


def paper_base(w, h, color=(236, 229, 212), seed=1, rough=5.0):
    img = np.ones((h, w, 3), np.float32) * np.float32(color)
    img += noise(h, w, 90, seed, rough)[..., None] + noise(h, w, 7, seed + 1, rough * 0.45)[..., None] \
        + noise(h, w, 1, seed + 2, rough * 0.35)[..., None]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    e = np.minimum(np.minimum(xx, w - xx), np.minimum(yy, h - yy))
    img *= (1 - 0.14 * np.exp(-e / (0.035 * max(w, h))))[..., None]
    return np.clip(img, 0, 255)


def pad(rgb, a=None, m=3):
    h, w = rgb.shape[:2]
    out = np.zeros((h + 2 * m, w + 2 * m, 4), np.uint8)
    out[m:m + h, m:m + w, :3] = np.clip(rgb, 0, 255)
    out[m:m + h, m:m + w, 3] = 255 if a is None else a
    return out


def load(src, crop=None):
    im = np.asarray(Image.open(src).convert("RGB")).astype(np.float32)
    return cropped(im, crop)


def cropped(im, crop):
    if crop:
        h, w = im.shape[:2]
        x0, y0, x1, y1 = crop
        im = im[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)]
    return im


def grade(im, g):
    im = im.astype(np.float32)
    if g in (None, "none"):
        return im
    lum = (im @ np.float32([0.3, 0.59, 0.11]))[..., None]
    if g == "bw":
        x = lum / 255
        x = np.clip((x - 0.5) * 1.18 + 0.48, 0, 1)
        return x * np.float32([250, 247, 238])
    if g == "cold":                                          # desaturated evidence photo
        return np.clip((lum * 0.55 + im * 0.45 - 128) * 1.06 + 122, 0, 255) * np.float32([0.97, 1.0, 1.0])
    raise SystemExit(f"unknown grade {g}")


def print_tex(it, frame=None, px=900):
    im = cropped(frame, it.get("crop")) if frame is not None else load(it["src"], it.get("crop"))
    im = grade(im, it.get("grade", "none"))
    ih = int(px * im.shape[0] / im.shape[1])
    im = cv2.resize(im, (px, ih), interpolation=cv2.INTER_AREA if im.shape[1] > px else cv2.INTER_CUBIC)
    b = int(px * it.get("border", 0.035))
    out = np.ones((ih + 2 * b, px + 2 * b, 3), np.float32) * np.float32([238, 235, 226])
    out[b:b + ih, b:b + px] = im
    h, w = out.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    sheen = np.exp(-(((xx / w + yy / h * 0.7) - 0.42) ** 2) / 0.012)       # soft gloss streak
    out += sheen[..., None] * 9
    return pad(out)


def size_of(it):
    """World h for a given w, from the texture's aspect."""
    return it["w"] * it["_tex_h"] / it["_tex_w"]


def doc_tex(it):
    im = load(it["src"], it.get("crop"))
    if im.shape[1] > 1800:
        im = cv2.resize(im, (1800, int(1800 * im.shape[0] / im.shape[1])), interpolation=cv2.INTER_AREA)
    base = paper_base(im.shape[1], im.shape[0], (247, 243, 232), 11, 3.0)
    return pad(base * (im / 255))


def map_tex(it):
    im = load(it["src"], it.get("crop"))
    h, w = im.shape[:2]
    lum = (im @ np.float32([0.3, 0.59, 0.11]))[..., None]
    if it.get("tone", "aerial") == "aerial":
        im = np.clip(((lum * 0.72 + im * 0.28) - 118) * 1.35 + 108, 0, 255) * np.float32([0.98, 1.0, 0.97])
    else:
        im = np.clip(((lum * 0.6 + im * 0.4) - 205) * 1.9 + 205, 0, 255) / 255 * np.float32([228, 216, 188])
    b = int(w * 0.018)
    img = cv2.copyMakeBorder(im, b, b, b, b, cv2.BORDER_CONSTANT, value=(232, 226, 210)).astype(np.float32)
    h, w = img.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    for f in (1 / 3, 2 / 3):                                 # fold creases: a light and a dark side
        for d in ((xx - w * f), (yy - h * 0.5) if f < 0.5 else None):
            if d is None:
                continue
            img += (np.exp(-(d / 3) ** 2) * 26 - np.exp(-((d - 9) / 8) ** 2) * 18 + np.tanh(d / 160) * np.exp(-np.abs(d) / 160) * 7)[..., None]
    return pad(img)


def card_tex(it):
    w, h = it.get("px", (900, 520))
    img = Image.fromarray(paper_base(w, h, (233, 224, 200), 21).astype(np.uint8))
    d = ImageDraw.Draw(img)
    rows = [(str(t), s, c[0] if c else "#1B1814") for t, s, *c in it["lines"]]
    gap = 22
    tot = sum(s for _, s, _ in rows) + gap * (len(rows) - 1)
    y = (h - tot) / 2
    for t, s, c in rows:
        f = font(it.get("font", "courbd.ttf"), s)
        while d.textlength(t, font=f) > w * 0.88:
            s -= 3
            f = font(it.get("font", "courbd.ttf"), s)
        d.text((w / 2, y + s / 2), t, font=f, fill=c, anchor="mm")
        y += s + gap
    return pad(np.asarray(img).astype(np.float32))


def phone_tex(it, lines):
    w, h = 560, 1080
    S = 2
    im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    R = lambda box, r, **k: d.rounded_rectangle([v * S for v in box], r * S, **k)
    R((4, 4, w - 4, h - 4), 92, fill=(34, 36, 40))
    R((16, 16, w - 16, h - 16), 82, fill=(62, 65, 71))
    R((26, 26, w - 26, h - 26), 74, fill=(44, 46, 51))
    R((232, 62, 328, 72), 5, fill=(16, 16, 18))
    R((58, 104, w - 58, 534), 22, fill=(10, 11, 13))
    R((74, 120, w - 74, 518), 8, fill=(168, 196, 206))
    d.rectangle([74 * S, 120 * S, (w - 74) * S, 168 * S], fill=(58, 92, 112))
    d.text((92 * S, 144 * S), "Voice call", font=font("seguisb.ttf", 26 * S), fill=(230, 240, 244), anchor="lm")
    y = 250
    for i, t in enumerate(lines):
        s = 74 if i == 0 else 42
        f = font("seguibl.ttf" if i == 0 else "seguisb.ttf", s * S)
        while d.textlength(t, font=f) > (w - 180) * S:
            s -= 2
            f = font("seguibl.ttf" if i == 0 else "seguisb.ttf", s * S)
        d.text((w / 2 * S, y * S), t, font=f, fill=(18, 30, 38), anchor="mm")
        y += 92 if i == 0 else 62
    R((216, 568, 344, 640), 34, fill=(70, 74, 82))
    R((240, 584, 320, 624), 20, fill=(92, 97, 106))
    R((62, 580, 190, 628), 24, fill=(46, 96, 62))
    R((370, 580, 498, 628), 24, fill=(142, 42, 38))
    for r in range(4):
        for c in range(3):
            x, yy = 66 + c * 148, 668 + r * 92
            R((x, yy, x + 132, yy + 70), 24, fill=(66, 69, 76))
            d.text(((x + 66) * S, (yy + 35) * S), "123456789*0#"[r * 3 + c], font=font("seguisb.ttf", 34 * S), fill=(212, 216, 222), anchor="mm")
    im = np.asarray(im.resize((w, h), Image.LANCZOS)).copy()
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    sh = 1.10 - 0.22 * (xx / w * 0.5 + yy / h)
    im[..., :3] = np.clip(im[..., :3] * sh[..., None], 0, 255)
    return im


def chart_tex(it):
    """Height chart. 5'0" .. 6'0"; figure is a faceless silhouette as tall as the middle of the range."""
    w, h = 900, 1200
    img = Image.fromarray(paper_base(w, h, (226, 222, 210), 31).astype(np.uint8))
    d = ImageDraw.Draw(img)
    top, bot, lo, hi = 120, 1120, 58, 71                    # inches shown
    y = lambda inch: bot - (inch - lo) / (hi - lo) * (bot - top)
    for inch in range(lo, hi + 1):
        big = inch in (60, 63, 65, 67, 70)
        d.line([(150, y(inch)), (w - 60, y(inch))], fill=(96, 90, 80) if big else (172, 166, 152), width=5 if big else 2)
    for inch in (60, 63, 65, 67, 70):
        d.text((134, y(inch)), f"{inch // 12}'{inch % 12}\"", font=font("bahnschrift.ttf", 54), fill=(30, 27, 22), anchor="rm")
    head = y((it["low"] + it["high"]) / 2)
    cx, r = 520, 92                                          # only head + shoulders fit this zoomed scale
    S = 3
    m = Image.new("L", (w * S, h * S), 0)
    g = ImageDraw.Draw(m)
    g.ellipse([(cx - r * 0.82) * S, head * S, (cx + r * 0.82) * S, (head + r * 2.15) * S], fill=255)
    g.rectangle([(cx - 44) * S, (head + r * 1.8) * S, (cx + 44) * S, (head + r * 2.9) * S], fill=255)
    g.rounded_rectangle([(cx - 235) * S, (head + r * 2.55) * S, (cx + 235) * S, (h + 300) * S], 120 * S, fill=255)
    m = m.resize((w, h), Image.LANCZOS)
    img.paste(Image.new("RGB", (w, h), (36, 33, 30)), (0, 0), m.point(lambda v: int(v * 0.93)))
    d = ImageDraw.Draw(img)
    d.text((cx, head + r * 1.12), "?", font=font("seguibl.ttf", 120), fill=(226, 222, 210), anchor="mm")
    return pad(np.asarray(img).astype(np.float32))


def cutout_tex(it):
    im = np.asarray(Image.open(it["src"]).convert("RGBA")).astype(np.float32)
    k = 1000 / max(im.shape[:2])
    im = cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
    r = int(it.get("rim", 12))
    im = cv2.copyMakeBorder(im, r * 2, 0, r * 2, r * 2, cv2.BORDER_CONSTANT, value=(0, 0, 0, 0))
    a = np.clip(im[..., 3:4] / 255, 0, 1)
    rim = cv2.dilate(a[..., 0], cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1)))
    rim = cv2.GaussianBlur(rim, (0, 0), 1.2)
    rgb = grade(im[..., :3], it.get("grade", "cold")) * a + np.float32([240, 237, 228]) * (1 - a)
    return np.dstack([np.clip(rgb, 0, 255), rim * 255]).astype(np.uint8)


def paper_tex(it):
    w, h = it.get("px", (1100, 800))
    return pad(paper_base(w, h, it.get("color", (235, 230, 216)), 41))


def _finish(v, tint, floor, n):
    rgb = np.clip(v, 0.05, 1.3)[..., None] * np.float32(tint) + np.float32(floor)
    return np.dstack([np.clip(rgb, 0, 255), np.full((n, n), 255)]).astype(np.uint8)


def oxblood_tex(size=2600, seed=21):
    """Dark oxblood felt board (user pick 2026-12-22)."""
    n, r = size, np.random.default_rng(seed)
    fib = cv2.GaussianBlur(r.normal(0, 1, (n, n)).astype(np.float32), (0, 0), .8)
    return _finish(0.55 + 0.08 * noise(n, n, 220, seed) + 0.10 * fib + 0.04 * noise(n, n, 18, seed + 3), (92, 22, 24), (10, 4, 4), n)


def slate_tex(size=2600, seed=11):
    """Charcoal slate evidence table with a faint red cast and fine scratches."""
    n, r = size, np.random.default_rng(seed)
    v = 0.5 + 0.10 * noise(n, n, 300, seed) + 0.06 * noise(n, n, 40, seed + 1) + 0.05 * r.normal(0, 1, (n, n)).astype(np.float32)
    sc = np.zeros((n, n), np.float32)
    for _ in range(260):
        x, y = r.integers(0, n, 2)
        a, L = r.uniform(-.4, .4), r.integers(40, 260)
        cv2.line(sc, (int(x), int(y)), (int(x + L * np.cos(a)), int(y + L * np.sin(a))), float(r.uniform(.05, .14)), 1)
    return _finish(v + cv2.GaussianBlur(sc, (0, 0), .7), (62, 50, 52), (10, 7, 8), n)


def steel_tex(size=2600, seed=31):
    """Brushed black steel table in panels."""
    n, r = size, np.random.default_rng(seed)
    v = 0.5 + 0.07 * cv2.blur(r.normal(0, 1, (n, n)).astype(np.float32), (121, 1)) * 4 + 0.08 * noise(n, n, 500, seed) + 0.03 * noise(n, n, 60, seed + 1)
    gap = np.abs(np.mgrid[0:n, 0:n][0] % 650 - 2)
    return _finish(v * (1 - 0.6 * np.exp(-(gap / 2.5) ** 2)), (58, 60, 64), (8, 8, 9), n)


def cork_tex(size=2600, seed=41):
    """Dark smoked cork pinboard: crumbs of cork in a deep red-brown."""
    n, r = size, np.random.default_rng(seed)
    crumbs = cv2.GaussianBlur(r.normal(0, 1, (n, n)).astype(np.float32), (0, 0), 2.2)
    dots = (r.random((n, n)) > .985).astype(np.float32)
    v = 0.52 + 0.20 * crumbs + 0.07 * noise(n, n, 260, seed) - 0.25 * cv2.GaussianBlur(dots, (0, 0), 1.5)
    return _finish(v, (78, 44, 30), (9, 5, 4), n)


BOARDS = {"oxblood": oxblood_tex, "slate": slate_tex, "steel": steel_tex, "cork": cork_tex, "walnut": None}   # walnut = desk_tex (old brown)


def board_tex(name="walnut"):
    if name not in BOARDS:
        raise SystemExit(f"BOARD '{name}' unknown: one of {', '.join(BOARDS)}")
    return (BOARDS[name] or desk_tex)()


def desk_tex(size=2600, seed=3):
    """Dark walnut planks."""
    n = size
    grain = noise(n, n, 3, seed)                              # stretched along x
    base = cv2.resize(np.random.default_rng(seed).normal(0, 1, (n, 12)).astype(np.float32), (n, n), interpolation=cv2.INTER_CUBIC)
    wav = noise(n, n, 260, seed + 1) * 34
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    ring = np.sin((yy + wav * 2.2 + noise(n, n, 700, seed + 2) * 90) / 9.0)
    v = 0.5 + 0.15 * cv2.GaussianBlur(base, (0, 0), 1.2) + 0.09 * ring + 0.05 * cv2.blur(grain, (41, 1)) * 3
    plank = 430
    k = (yy // plank).astype(int)
    tone = np.random.default_rng(seed + 5).uniform(0.82, 1.14, k.max() + 1)[k].astype(np.float32)
    gap = np.abs(yy % plank - 1.5)
    v = v * tone * (1 - 0.75 * np.exp(-(gap / 3.2) ** 2))
    v = np.clip(v, 0.05, 1.2)[..., None]
    rgb = v * np.float32([104, 68, 44]) + np.float32([8, 6, 5])
    return np.dstack([np.clip(rgb, 0, 255), np.full((n, n), 255)]).astype(np.uint8)


# ------------------------------------------------------------------ marks drawn on an item (marker, highlighter, route)
def _catmull(pts, n=14):
    p = np.asarray(pts, np.float32)
    if len(p) < 3:
        return np.linspace(p[0], p[-1], 24)
    q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    t = np.linspace(0, 1, n, endpoint=False)[:, None]
    for i in range(1, len(q) - 2):
        a, b, c, d = q[i - 1], q[i], q[i + 1], q[i + 2]
        out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    return np.vstack(out + [p[-1:]])


def _cut(p, s):
    """First fraction s (by length) of a polyline."""
    seg = np.hypot(*np.diff(p, axis=0).T)
    c = np.concatenate([[0], np.cumsum(seg)])
    L = c[-1] * s
    i = int(np.searchsorted(c, L))
    if i >= len(p):
        return p
    if i == 0:
        return p[:1]
    f = (L - c[i - 1]) / max(seg[i - 1], 1e-6)
    return np.vstack([p[:i], p[i - 1] + (p[i] - p[i - 1]) * f])


def _poly(m, p, th, val=255):
    if len(p) >= 2:
        cv2.polylines(m, [np.round(p * 16).astype(np.int32)], False, int(val), max(1, int(th)), cv2.LINE_AA, 4)


def mark_mask(mk, w, h, s):
    """Alpha mask (uint8 h x w) of a mark at progress s. Coordinates in the mark are 0..1 of the item."""
    m = np.zeros((h, w), np.uint8)
    if s <= 0:
        return m
    k, D = mk["kind"], np.float32([w, h])
    th = mk.get("width", 0.011) * w
    if k == "circle":
        (u, v), (ru, rv) = mk["at"], mk["r"]
        a = np.linspace(-2.2, -2.2 + 2 * math.pi * 1.13, 90)
        wob = 1 + 0.035 * np.sin(a * 2.3 + 1) + np.linspace(0.0, 0.07, 90)
        p = np.stack([u * w + np.cos(a) * ru * w * wob, v * h + np.sin(a) * rv * h * wob], 1)
        _poly(m, _cut(p.astype(np.float32), s), th)
    elif k == "highlight":
        rows = mk.get("rows") or [mk["box"]]
        for i, (x0, y0, x1, y1) in enumerate(rows):
            f = min(1, max(0, s * len(rows) - i))
            if f > 0:
                xe = x0 + (x1 - x0) * f
                jig = 0.12 * (y1 - y0)
                cv2.fillPoly(m, [np.round(np.float32([[x0, y0 + jig], [xe, y0], [xe + 0.004, y1 - jig], [x0 - 0.004, y1]]) * D * 16).astype(np.int32)], 235, cv2.LINE_AA, 4)
    elif k == "line":
        _poly(m, _cut(_catmull(mk["pts"]) * D, s), th)
    elif k == "route":                                       # dashed
        p = _cut(_catmull(mk["pts"]) * D, s)
        seg = np.hypot(*np.diff(p, axis=0).T) if len(p) > 1 else np.array([0.0])
        c = np.concatenate([[0], np.cumsum(seg)])
        on, off = th * 3.2, th * 2.2
        q = np.arange(0, c[-1], on + off)
        for a in q:
            xs = np.linspace(a, min(a + on, c[-1]), 8)
            _poly(m, np.stack([np.interp(xs, c, p[:, 0]), np.interp(xs, c, p[:, 1])], 1).astype(np.float32), th)
    elif k == "paws":
        p = _catmull(mk["pts"], 40) * D
        seg = np.hypot(*np.diff(p, axis=0).T)
        c = np.concatenate([[0], np.cumsum(seg)])
        R = mk.get("size", 0.016) * w
        n = int(c[-1] / (R * 4.2))
        for i in range(int(n * s + 1e-6)):
            a = (i + 0.5) / n * c[-1]
            x, y = np.interp(a, c, p[:, 0]), np.interp(a, c, p[:, 1])
            x2, y2 = np.interp(a + 4, c, p[:, 0]), np.interp(a + 4, c, p[:, 1])
            dx, dy = (x2 - x), (y2 - y)
            L = math.hypot(dx, dy) or 1
            dx, dy = dx / L, dy / L
            side = R * 0.95 * (1 if i % 2 else -1)
            x, y = x - dy * side, y + dx * side
            cv2.ellipse(m, ((x, y), (R * 1.25, R * 1.05), math.degrees(math.atan2(dy, dx)) + 90), 255, -1, cv2.LINE_AA)
            for t in (-0.95, -0.35, 0.35, 0.95):
                f, l = 1.12 - 0.35 * abs(t), t * 0.82
                cv2.circle(m, (int((x + dx * R * f - dy * R * l) * 16), int((y + dy * R * f + dx * R * l) * 16)), int(R * 0.27 * 16), 255, -1, cv2.LINE_AA, 4)
    elif k == "sketch":                                      # groups of strokes drawn one after another
        st = [_catmull(q, 10) * D for q in mk["strokes"]]
        ln = np.array([np.hypot(*np.diff(q, axis=0).T).sum() for q in st])
        acc = np.concatenate([[0], np.cumsum(ln)])
        L = acc[-1] * s
        for i, q in enumerate(st):
            f = (L - acc[i]) / max(ln[i], 1e-6)
            if f > 0:
                _poly(m, _cut(q, min(1, f)), th)
    elif k == "text":                                        # handwriting, revealed left to right
        u, v = mk["at"]
        im = Image.new("L", (w, h), 0)
        ImageDraw.Draw(im).text((u * w, v * h), mk["text"], font=font(mk.get("font", "segoeprb.ttf"), mk.get("size", 0.06) * w),
                                fill=255, anchor=mk.get("anchor", "mm"))
        m = np.asarray(im).copy()
        xs = np.nonzero(m.any(0))[0]
        if len(xs):
            m[:, int(xs[0] + (xs[-1] - xs[0] + 2) * s):] = 0
    else:
        raise SystemExit(f"unknown mark kind {k}")
    return m


@lru_cache(None)
def _hex(c):
    return tuple(int(c.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))


def hex_rgb(c):
    return _hex(c)
