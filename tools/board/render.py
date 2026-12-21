"""Investigation-desk renderer: edit file -> desk shots (mp4) + full-screen real clips, all timed to the voice.

    PY=.venv-media/Scripts/python
    $PY tools/board/render.py <slug> --sheet            storyboard: one frame per camera move -> work/board_sheet.jpg
    $PY tools/board/render.py <slug> --still 12.5 [..]  single frames (seconds) -> work/stills/
    $PY tools/board/render.py <slug>                    full render -> work/shots/NN_*.mp4 + work/shots.json
    options: --resume (after a stop: keep the finished shots; only if the edit file did not change them)   --workers 5   --only 2,3 (shot numbers)   --layout (desk seen from above -> work/layout.jpg)

The camera never cuts inside a desk shot. A CLIP starts exactly on the framing the camera reached, so the push into the
print turns into the full-screen real footage. Format of the edit file: agent/FORMAT.md.
"""
import argparse, hashlib, json, math, os, subprocess, sys, time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import cv2
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine as E   # noqa: E402
import props as P    # noqa: E402
from timing import ROOT, Times, load_edit, visual_hash   # noqa: E402

FPS = 30
FF = str(ROOT / "bin" / "ffmpeg.exe")
FP = str(ROOT / "bin" / "ffprobe.exe")


def src_size(src):
    o = subprocess.run([FP, "-v", "error", "-select_streams", "v", "-show_entries", "stream=width,height", "-of", "csv=p=0", src],
                       capture_output=True, text=True).stdout.strip().split(",")
    return int(o[0]), int(o[1])


def decode_cmd(src, t0, dur, fps, w, h, vf=""):
    return [FF, "-v", "error", "-ss", f"{t0:.3f}", "-t", f"{dur:.3f}", "-i", src, "-vf",
            f"{vf}fps={fps},scale={w}:{h}:flags=lanczos", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]


def decode(src, t0, dur, fps, w, h, vf=""):
    b = subprocess.run(decode_cmd(src, t0, dur, fps, w, h, vf), capture_output=True, check=True).stdout
    return np.frombuffer(b, np.uint8).reshape(-1, h, w, 3)


class Scene:
    def __init__(self, slug):
        self.slug = slug
        self.work = ROOT / "projects" / slug / "work"
        e = load_edit(slug)
        self.board = e.get("BOARD", "walnut")
        T = self.T = Times(slug)
        self.total = T(e.get("END", "END +1.2"))
        self.items, self.order = {}, []
        for i, (k, it) in enumerate(e["ITEMS"].items()):
            it = {"rot": 0.0, "z": 6 + i * 1.5, **it}
            it["id"] = k
            it["t"] = T(it["on"]) if "on" in it else -9.0
            self.build(it)
            it.setdefault("h", P.size_of(it))
            self.items[k] = it
            self.order.append(k)
        for k in self.order:                                 # positions may be relative to another item: "near": (id, dx, dy)
            it = self.items[k]
            if "near" in it:
                o, dx, dy = it["near"]
                it["x"], it["y"] = self.items[o]["x"] + dx, self.items[o]["y"] + dy
        self.marks = [dict(m, t=T(m["on"]), dur=m.get("dur", 0.6)) for m in e.get("MARKS", [])]
        for m in self.marks:
            m["_c"] = {}
        self.strings = [dict(s, t=T(s["on"]), dur=s.get("dur", 0.7)) for s in e.get("STRINGS", [])]
        self.pins = [dict(p, t=T(p["on"]) if "on" in p else -9.0) for p in e.get("PINS", [])]
        self.clips = sorted([dict(c, t0=self.frame(T(c["on"])), t1=self.frame(T(c["until"]))) for c in e.get("CLIPS", [])],
                            key=lambda c: c["t0"])
        for c in self.clips:                                 # "sync" = carry on from the frame the print is showing
            if c.get("in") == "sync":
                v = self.items[c["item"]]["video"]
                c["in"] = v["in"] + min(max(0.0, c["t0"] - (T(v["at"]) if "at" in v else 0.0)), v["dur"] - 0.1 if v.get("hold") else 1e9)
        cams = []
        for c in e["CAMERA"]:
            c = dict(c)
            c["t"] = T(c["on"]) - c.get("lead", 0.12) if c.get("on", 0) != 0 else 0.0
            cams.append(self.target(c))
        for c in self.clips:
            if c.get("item"):                                # push that ends exactly on the clip's framing
                push = c.get("push", 1.1)
                cams.append(self.clip_target(c, c["t0"] - push, push))
        self.cams = sorted(cams, key=lambda c: c["t"])
        self.desk = self.desk_cached()
        self.desk_size = 5200

    @staticmethod
    def frame(t):
        return round(t * FPS) / FPS

    def desk_cached(self):
        """Desk texture pyramid, memory-mapped: all workers share one copy."""
        d = ROOT / "library" / "cache"
        pre = "desk_" if self.board == "walnut" else f"desk_{self.board}_"      # BOARD in the edit file: walnut (old brown) | oxblood | slate | steel | cork
        if not (d / f"{pre}0.npy").exists():
            d.mkdir(parents=True, exist_ok=True)
            for i, lv in reversed(list(enumerate(E.pyramid(P.board_tex(self.board))))):     # level 0 last = the pyramid is complete
                tmp = d / f"{pre}{i}.{os.getpid()}.npy"
                np.save(tmp, lv)
                os.replace(tmp, d / f"{pre}{i}.npy")
        return [np.load(f, mmap_mode="r") for f in sorted(d.glob(f"{pre}?.npy"))]

    # ---- item textures
    def build(self, it):
        k = it["kind"]
        if k == "print" and it.get("video"):
            v = it["video"]                                  # {"in": s, "dur": s}: loops while on the desk
            sw, sh = src_size(it["src"])
            w = 960
            it["_fps"] = v.get("fps", 10)
            it["_frames"] = decode(it["src"], v["in"], v["dur"], it["_fps"], w, int(w * sh / sw))
            it["_cache"] = {}
            tex = P.print_tex(it, it["_frames"][0])
        elif k == "phone":
            it["_states"] = [(self.T(on), E.pyramid(P.phone_tex(it, ln))) for on, ln in it["states"]]
            tex = P.phone_tex(it, it["states"][0][1])
        else:
            tex = {"print": P.print_tex, "doc": P.doc_tex, "map": P.map_tex, "card": P.card_tex, "chart": P.chart_tex,
                   "paper": P.paper_tex, "cutout": P.cutout_tex}[k](it)
        it["_tex_h"], it["_tex_w"] = tex.shape[:2]
        it["_pyr"] = E.pyramid(tex)

    def pyr(self, it, t):
        if "_frames" in it:
            f = it["_frames"]
            t0 = self.T(it["video"]["at"]) if "at" in it["video"] else 0.0
            i = int(max(0, t - t0) * it["_fps"])
            i = min(i, len(f) - 1) if it["video"].get("hold") else i % len(f)
            if i not in it["_cache"]:
                if len(it["_cache"]) > 4:
                    it["_cache"].clear()
                it["_cache"][i] = E.pyramid(P.print_tex(it, f[i]))
            return it["_cache"][i]
        if "_states" in it:
            cur = it["_states"][0][1]
            for ts, p in it["_states"]:
                if t >= ts:
                    cur = p
            return cur
        return it["_pyr"]

    # ---- camera
    def target(self, c):
        if "item" in c:
            it = self.items[c["item"]]
            x, y = E.local(it, *c.get("at", (0.5, 0.5)))
            w = c.get("w") or it["w"] / c.get("fit", 0.8)
        else:
            x, y = c["xy"]
            w = c["w"]
        hero = c.get("hero", [c["item"]] if "item" in c else self.order)
        return dict(t=c["t"], dur=c.get("dur", 1.2), x=x, y=y + c.get("dy", 0.0) * w, w=w, pitch=c.get("pitch", 16.0),
                    roll=c.get("roll", 0.0), hero=set(hero), push=c.get("push", 0.012), pan=c.get("pan", (0.0, 0.0)),
                    lock=0.0, focus=c.get("focus", 1.0), name=c.get("name") or c.get("item") or "wide", arc=c.get("arc", 1.0))

    def region(self, c):
        """Clip region in source coords [x0, y0, x1, y1] with a 9:16 pixel aspect."""
        sw, sh = src_size(c["src"])
        y0, y1 = c.get("y", (0.0, 1.0))
        wpx = (y1 - y0) * sh * 9 / 16
        cx = c.get("x", 0.5) * sw
        x0 = min(max(0, cx - wpx / 2), sw - wpx)
        return x0 / sw, y0, (x0 + wpx) / sw, y1

    def clip_target(self, c, t, dur):
        it = self.items[c["item"]]
        rx0, ry0, rx1, ry1 = self.region(c)
        ix0, iy0, ix1, iy1 = it.get("crop", (0, 0, 1, 1))
        tw, th = it["_tex_w"], it["_tex_h"]
        b = int(900 * it.get("border", 0.035)) + 3
        u = lambda x: (b + (x - ix0) / (ix1 - ix0) * (tw - 2 * b)) / tw
        v = lambda y: (b + (y - iy0) / (iy1 - iy0) * (th - 2 * b)) / th
        x, y = E.local(it, (u(rx0) + u(rx1)) / 2, (v(ry0) + v(ry1)) / 2)
        z = it["z"]
        w = (u(rx1) - u(rx0)) * it["w"]
        w = w / (1 - z / (E.FOCAL * w / E.W + z))             # the print lies z above the desk
        return dict(t=t, dur=dur, x=x, y=y, w=w, pitch=0.0, roll=it["rot"], hero={c["item"]}, push=0.0, pan=(0, 0), lock=1.0,
                    focus=1.0, name=f"into {c['item']}", arc=0.4)

    def cam_at(self, t):
        st = None
        for c in self.cams:
            if c["t"] > t and st is not None:
                break
            el = max(0.0, t - c["t"])
            drift = 1 - math.exp(-el / 6.0)
            cur = dict(x=c["x"] + c["pan"][0] * c["w"] * el, y=c["y"] + c["pan"][1] * c["w"] * el,
                       lw=math.log(c["w"]) - c["push"] * 6.0 * drift, pitch=c["pitch"], roll=c["roll"], lock=c["lock"],
                       focus=c["focus"], hero={k: 1.0 for k in c["hero"]})
            if st is None:
                st = cur
                continue
            s = E.smooth(el / c["dur"])
            dist = math.hypot(cur["x"] - st["x"], cur["y"] - st["y"]) / math.exp((cur["lw"] + st["lw"]) / 2)
            bump = c["arc"] * 0.30 * min(1.6, max(0.0, dist - 0.35)) * math.sin(math.pi * s) ** 2
            hero = {k: E.lerp(st["hero"].get(k, 0.0), cur["hero"].get(k, 0.0), s) for k in set(st["hero"]) | set(cur["hero"])}
            st = {k: E.lerp(st[k], cur[k], s) for k in ("x", "y", "lw", "pitch", "roll", "lock", "focus")}
            st["lw"] += bump
            st["hero"] = hero
        return st

    def camera(self, t):
        s = self.cam_at(t)
        w, k = math.exp(s["lw"]), 1 - s["lock"]
        hx = math.sin(t * 1.31 + 0.4) * 0.6 + math.sin(t * 2.87 + 1.9) * 0.28 + math.sin(t * 5.3) * 0.07
        hy = math.sin(t * 1.07 + 2.2) * 0.6 + math.sin(t * 2.41 + 0.3) * 0.3 + math.sin(t * 4.7 + 1) * 0.07
        return E.Cam(s["x"] + hx * w * 0.0055 * k, s["y"] + hy * w * 0.0060 * k, w,
                     s["pitch"], s["roll"] + math.sin(t * 0.83) * 0.28 * k), s

    # ---- one frame
    def state(self, it, t):
        """Drop-in animation: (item dict at t, lift z, opacity) or None before it lands."""
        a = t - it["t"]
        if a < 0:
            return None
        d = it.get("drop", 0.5)
        if it["t"] < 0 or a >= d:
            return it, it["z"], 1.0
        s = E.out_cubic(a / d)
        return (dict(it, rot=it["rot"] + (1 - s) * it.get("spin", 7.0), y=it["y"] + (1 - s) * 60), it["z"] + (1 - s) * 300,
                min(1.0, a / 0.12))

    def draw(self, t):
        cam, st = self.camera(t)
        img = np.zeros((E.H, E.W, 3), np.float32)
        foc = st["focus"]
        tight = min(1.0, max(0.0, (1500 - cam.w) / 1100))
        S = self.desk_size
        E.over(img, E.warp(self.desk, cam.project(E.quad(0, 0, S * 1.6, S * 1.6, 0, 0)), 0.4 + 1.3 * tight * foc), 1.18)
        for k in self.order:
            it0 = self.items[k]
            r = self.state(it0, t)
            if r is None:
                continue
            it, z, op = r
            q = cam.project(E.quad(it["x"], it["y"], it["w"], it["h"], it["rot"], z))
            if q[:, 0].max() < -80 or q[:, 0].min() > E.W + 80 or q[:, 1].max() < -80 or q[:, 1].min() > E.H + 80:
                continue
            hw = st["hero"].get(k, 0.0)
            away = (1 - hw) * foc
            gain = 1 - 0.50 * away
            blur = 1.5 * away
            if it["kind"] == "cutout":
                for off, bl, st_ in ((0.35, 1.6, 0.6), (1.1, 3.2, 0.5)):
                    qs = cam.project(E.quad(it["x"] + E.LIGHT_DIR[0] * z * off, it["y"] + E.LIGHT_DIR[1] * z * off, it["w"], it["h"], it["rot"], 1))
                    E.multiply(img, E.warp(self.pyr(it0, t), qs, bl), (0, 0, 0), st_ * op)
            else:
                E.draw_shadow(img, cam, it, z, op)
            E.over(img, E.warp(self.pyr(it0, t), q, blur), gain, op)
            for m in self.marks:
                if m["item"] != k or t < m["t"] or ("until" in m and t > self.T(m["until"])):
                    continue
                s = min(1.0, (t - m["t"]) / m["dur"])
                s = s if m["kind"] in ("paws", "text", "sketch", "route") else E.smooth(s * 0.5 + 0.5) * 2 - 1
                key = round(s, 3)
                if key not in m["_c"]:
                    if len(m["_c"]) > 3:
                        m["_c"].clear()
                    tw = int(min(1500, it0["_tex_w"] * 1.0))
                    mask = P.mark_mask(m, tw, int(tw * it0["h"] / it0["w"]), s)
                    lv = [mask]
                    while min(lv[-1].shape) > 24 and len(lv) < 7:
                        lv.append(cv2.pyrDown(lv[-1]))
                    m["_c"][key] = lv
                hit = E.warp(m["_c"][key], q, blur)
                if hit is None:
                    continue
                col = P.hex_rgb(m.get("color", "#E3211C"))
                if m["kind"] in ("highlight",) or m.get("ink"):
                    E.multiply(img, hit, col, m.get("strength", 1.0))
                else:
                    if m["kind"] == "text":                  # handwriting on a photo: dark halo so it reads on a phone
                        halo = E.warp(m["_c"][key], q, 2.6)
                        for _ in range(2):
                            E.multiply(img, (halo[0], np.minimum(halo[1] * 2.2, 255)), (0, 0, 0), 0.85)
                    (x0, y0, x1, y1), a = hit
                    a = a / 255 * 0.93
                    d = img[y0:y1, x0:x1]
                    d *= 1 - a
                    d += a * np.float32(col) * gain
        for s in self.strings:
            if t >= s["t"]:
                a, b = [E.local(self.items[i], *uv) for i, uv in (s["a"], s["b"])]
                E.draw_string(img, cam, a, b, E.smooth((t - s["t"]) / s["dur"]))
                E.draw_pin(img, cam, *a)
                if t >= s["t"] + s["dur"] * 0.9:
                    E.draw_pin(img, cam, *b)
        for p in self.pins:
            a = t - p["t"]
            if a >= 0:
                x, y = E.local(self.items[p["item"]], *p["at"])
                s = E.out_cubic(a / 0.28) if p["t"] > 0 else 1
                E.draw_pin(img, cam, x, y, 40 + (1 - s) * 260, p.get("size", 46), P.hex_rgb(p.get("color", "#D61E1A")), min(1, a / 0.08))
        img *= E.light_map(cam, st["x"], st["y"], math.exp(st["lw"]) * 1.08, 0.24, st["lock"] * 0.96)
        return img

    def render(self, t, n=None):
        """Frame with motion blur: sub-frames only while the picture really moves."""
        n = int(round(t * FPS)) if n is None else n
        c0, _ = self.camera(t)
        c1, _ = self.camera(t + 0.5 / FPS)
        pts = np.array([[c0.x - c0.w * 0.3, c0.y - c0.w * 0.5, 0], [c0.x + c0.w * 0.3, c0.y + c0.w * 0.5, 0]])
        mv = float(np.abs(c0.project(pts) - c1.project(pts)).max())
        k = 1 if mv < 4 else min(6, 2 + int(mv / 9))
        half = mv > 22                                       # fast move: the blur hides it, 4x less work
        if half:
            E.set_scale(2)
        img = self.draw(t)
        for i in range(1, k):
            img += self.draw(t + i * 0.55 / FPS / k)
        if half:
            E.set_scale(1)
            img = cv2.resize(img, (E.W, E.H), interpolation=cv2.INTER_CUBIC)
        return E.post(img / k, n)

    # ---- shots
    def shots(self):
        out, t = [], 0.0
        for c in self.clips:
            if c["t0"] > t + 1e-6:
                out.append(dict(type="desk", start=t, end=c["t0"]))
            out.append(dict(type="clip", start=c["t0"], end=c["t1"], clip=c))
            t = c["t1"]
        end = self.frame(self.total)
        if end > t + 1e-6:
            out.append(dict(type="desk", start=t, end=end))
        return out


def encoder(path):
    return subprocess.Popen([FF, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{E.W}x{E.H}", "-r", str(FPS),
                             "-i", "-", "-c:v", "libx264", "-preset", "fast", "-crf", "17", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                             "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", str(path)], stdin=subprocess.PIPE)


_S = None


def _init(slug):
    global _S
    _S = Scene(slug)


def _chunk(a):
    n0, n1, path = a
    tmp = path.with_name("tmp_" + path.name)
    p = encoder(tmp)
    for n in range(n0, n1):
        p.stdin.write(_S.render(n / FPS, n).tobytes())
    p.stdin.close()
    if p.wait():
        raise RuntimeError(f"ffmpeg failed on {path}")
    os.replace(tmp, path)
    return n1 - n0


SEAM = 8


def clip_frames(S, c, n, start=0.0):
    """Frames of a full-screen clip. "panels" = 2-3 real clips running at once, stacked (near full frame = sharp); else one 9:16 crop."""
    if c.get("frame") == "casefile":
        yield from casefile_frames(S, c, n, start)
        return
    ps = c.get("panels") or [c]
    hs = [(E.H - SEAM * (len(ps) - 1)) // len(ps)] * len(ps)
    hs[-1] = E.H - SEAM * (len(ps) - 1) - sum(hs[:-1])
    run = []
    for p, h in zip(ps, hs):
        sw, sh = src_size(p["src"])
        y0, y1 = p.get("y", (0.0, 1.0))
        ch = (y1 - y0) * sh
        cw = min(ch * E.W / h, sw)
        ch = cw * h / E.W
        x0 = min(max(0, p.get("x", 0.5) * sw - cw / 2), sw - cw)
        if cw < E.W * 0.62:
            print(f"WARN soft picture: {Path(p['src']).name} crop is only {cw:.0f}px wide for a {E.W}px screen", flush=True)
        g = p.get("grade") or (S.items[c["item"]].get("grade", "none") if c.get("item") else "none")
        if Path(p["src"]).suffix.lower() in (".png", ".jpg", ".jpeg"):
            im = np.asarray(P.Image.open(p["src"]).convert("RGB"))[int(y0 * sh):int(y0 * sh + ch), int(x0):int(x0 + cw)]
            im = P.grade(cv2.resize(im, (E.W, h), interpolation=cv2.INTER_AREA if cw > E.W else cv2.INTER_CUBIC), g)
            run.append((None, im, p, h, g))
            continue
        sp = p.get("speed", 1.0)
        q = subprocess.Popen(decode_cmd(p["src"], p["in"] + start * sp, n / FPS * sp + 0.4, FPS / sp, E.W, h,
                                        f"crop={int(cw) // 2 * 2}:{int(ch) // 2 * 2}:{int(x0)}:{int(y0 * sh)},"), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        run.append([q, None, p, h, g])
    total = round((c["t1"] - c["t0"]) * FPS)
    for k in range(n):
        out = np.full((E.H, E.W, 3), 6, np.float32)
        y = 0
        for r in run:
            q, im, p, h, g = r
            if q is not None:                                # streamed: a whole clip in RAM made the PC swap
                b = q.stdout.read(E.W * h * 3)
                if len(b) == E.W * h * 3:
                    r[1] = im = P.grade(np.frombuffer(b, np.uint8).reshape(h, E.W, 3), g)
            z = p.get("zoom")                                # [from, to]: slow push for a still photo
            if z:
                s = z[0] + (z[1] - z[0]) * (k + start * FPS) / max(1, total)
                M = np.float32([[s, 0, E.W / 2 * (1 - s)], [0, s, h / 2 * (1 - s)]])
                im = cv2.warpAffine(np.asarray(im, np.float32), M, (E.W, h), flags=cv2.INTER_LINEAR)
            out[y:y + h] = im
            y += h + SEAM
        yield out * p.get("gain", 1.07)
    for r in run:
        if r[0] is not None:
            r[0].stdout.close()
            r[0].kill()


def casefile_frames(S, c, n, start=0.0):
    """Hook look (frame="casefile"): a 1:1 crop of the clip (rows y, centre x: the burned captions stay out) as a rounded card
    on the case-file background, title in typewriter type above it, tag under it, credit inside the card (tools/board/hookframe.py)."""
    import hookframe as HF
    e = load_edit(S.slug)
    bg, _ = HF.background(e["TITLE"], c.get("tag", ""), board=S.desk[0])
    bg = bg.astype(np.float32)
    m = HF.mask()
    cr = None                                            # credit = a CapCut text (make_draft hook_texts), editable
    sw, sh = src_size(c["src"])
    y0, y1 = c.get("y", (0.0, 1.0))
    side = min((y1 - y0) * sh, sw)
    x0 = min(max(0, c.get("x", 0.5) * sw - side / 2), sw - side)
    if side < HF.SIZE * 0.62:
        print(f"WARN soft picture: {Path(c['src']).name} square crop is only {side:.0f}px for a {HF.SIZE}px card", flush=True)
    g = c.get("grade", "none")
    sp = c.get("speed", 1.0)
    q = subprocess.Popen(decode_cmd(c["src"], c["in"] + start * sp, n / FPS * sp + 0.4, FPS / sp, HF.SIZE, HF.SIZE,
                                    f"crop={int(side) // 2 * 2}:{int(side) // 2 * 2}:{int(x0)}:{int(y0 * sh)},"), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    im = np.zeros((HF.SIZE, HF.SIZE, 3), np.float32)
    try:
        for k in range(n):
            b = q.stdout.read(HF.SIZE * HF.SIZE * 3)
            if len(b) == HF.SIZE * HF.SIZE * 3:
                im = np.asarray(P.grade(np.frombuffer(b, np.uint8).reshape(HF.SIZE, HF.SIZE, 3), g), np.float32) * c.get("gain", 1.07)
            card = np.clip(im, 0, 255)
            if cr:
                card = card * (1 - cr[0]) + cr[1] * cr[0]
            out = bg.copy()
            win = out[HF.Y:HF.Y + HF.SIZE, HF.X:HF.X + HF.SIZE]
            out[HF.Y:HF.Y + HF.SIZE, HF.X:HF.X + HF.SIZE] = win * (1 - m) + card * m
            yield out
    finally:
        q.stdout.close()
        q.kill()


def _clip(a):
    i, path = a
    c = _S.clips[i]
    n = int(round((c["t1"] - c["t0"]) * FPS))
    tmp = path.with_name("tmp_" + path.name)
    p = encoder(tmp)
    f0 = int(round(c["t0"] * FPS))
    for k, im in enumerate(clip_frames(_S, c, n)):
        p.stdin.write(E.post(im, f0 + k, 0.35).tobytes())
    p.stdin.close()
    if p.wait():
        raise RuntimeError(f"ffmpeg failed on {path}")
    os.replace(tmp, path)
    return n


def sheet(S, times, names, out, cols=8, w=216):
    h = w * 16 // 9
    rows = math.ceil(len(times) / cols)
    sh = np.zeros((rows * (h + 24), cols * w, 3), np.uint8)
    for i, (t, nm) in enumerate(zip(times, names)):
        clip = next((c for c in S.clips if c["t0"] <= t < c["t1"]), None)
        if clip:
            im = E.post(next(clip_frames(S, clip, 1, t - clip["t0"])), i, 0.35)
        else:
            im = S.render(t)
        r, c = divmod(i, cols)
        y = r * (h + 24)
        sh[y + 24:y + 24 + h, c * w:(c + 1) * w] = cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA)
        cv2.putText(sh, f"{i + 1} {t:.1f}s {nm}"[:27], (c * w + 4, y + 17), cv2.FONT_HERSHEY_SIMPLEX, 0.43, (245, 197, 24), 1, cv2.LINE_AA)
    cv2.imwrite(str(out), sh[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 88])
    print("sheet ->", out.relative_to(ROOT), f"({len(times)} frames)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("--sheet", action="store_true")
    ap.add_argument("--layout", action="store_true")
    ap.add_argument("--still", nargs="+", type=float)
    ap.add_argument("--workers", type=int, default=5)
    ap.add_argument("--only")
    ap.add_argument("--resume", action="store_true")
    a = ap.parse_args()
    t0, sha = time.time(), visual_hash(a.slug, render=True)
    S = Scene(a.slug)
    if a.layout:
        xs = [it["x"] for it in S.items.values()]
        ys = [it["y"] for it in S.items.values()]
        S.cams = [dict(t=0, dur=1, x=(min(xs) + max(xs)) / 2, y=(min(ys) + max(ys)) / 2, w=max(max(xs) - min(xs) + 1100, (max(ys) - min(ys) + 1100) * 9 / 16),
                       pitch=0, roll=0, hero=set(S.order), push=0, pan=(0, 0), lock=0.8, focus=0, name="", arc=0)]
        cv2.imwrite(str(S.work / "layout.jpg"), S.render(S.total - 0.1)[..., ::-1])
        return print("-> work/layout.jpg")
    if a.still:
        (S.work / "stills").mkdir(exist_ok=True)
        for t in a.still:
            f = S.work / "stills" / f"t{t:06.2f}.png"
            cv2.imwrite(str(f), S.render(t)[..., ::-1])
            print("->", f.relative_to(ROOT))
        return
    if a.sheet:
        nxt = [c["t"] for c in S.cams[1:]] + [S.total]       # just before the next move = the settled framing
        ev = [(max(c["t"], min(n - 0.03, S.total - 0.05)), c["name"]) for c, n in zip(S.cams, nxt) if not c["name"].startswith("into ")]
        cut = lambda t, t0: next((k["t0"] - .03 for k in S.clips if k["t0"] <= t < k["t1"] and k["t0"] > t0 + .3), t)
        ev = [(cut(x, c["t"]), n) for (x, n), c in zip(ev, [c for c in S.cams if not c["name"].startswith("into ")])]
        ev = [x for x in ev if not any(c["t0"] <= x[0] < c["t1"] for c in S.clips)]
        ev += [(c["t0"] + (c["t1"] - c["t0"]) * f, "CLIP " + c.get("name", str(c.get("item", "")))) for c in S.clips for f in (.05, .85)]
        ev.sort()
        return sheet(S, [x for x, _ in ev], [n for _, n in ev], S.work / "board_sheet.jpg")
    out = S.work / "shots"
    out.mkdir(exist_ok=True)
    shots = S.shots()
    only = {int(x) for x in a.only.split(",")} if a.only else None
    jobs, rows = [], []
    for i, s in enumerate(shots):
        name = f"{i + 1:02d}_{s['type']}" + (f"_{s['clip'].get('name') or s['clip'].get('item', 'full')}" if s["type"] == "clip" else "") + ".mp4"
        n0, n1 = int(round(s["start"] * FPS)), int(round(s["end"] * FPS))
        rows.append(dict(file=f"shots/{name}", type=s["type"], start=n0 / FPS, dur=(n1 - n0) / FPS,
                         transition=s.get("clip", {}).get("transition"), n=i + 1))
        if (only and i + 1 not in only) or (a.resume and (out / name).exists()):
            continue
        if s["type"] == "clip":
            jobs.append(("clip", S.clips.index(s["clip"]), out / name))
        else:
            step = 60
            parts = [(x, min(x + step, n1), out / f"_p{i:02d}_{x:05d}.mp4") for x in range(n0, n1, step)]
            jobs.append(("desk", parts, out / name))
    with ProcessPoolExecutor(a.workers, initializer=_init, initargs=(a.slug,)) as ex:
        fut = []
        for kind, d, path in jobs:
            todo = [] if kind == "clip" else [x for x in d if not (a.resume and x[2].exists())]
            fut.append((kind, d, path, [ex.submit(_clip, (d, path))] if kind == "clip" else [ex.submit(_chunk, x) for x in todo]))
        for kind, d, path, fs in fut:
            for f in fs:
                f.result()
            if kind == "desk":
                lst = path.with_suffix(".txt")
                lst.write_text("".join(f"file '{x[2].name}'\n" for x in d))
                subprocess.run([FF, "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(path)], check=True)
                lst.unlink()
                for x in d:
                    x[2].unlink()
            print(f"{path.name} done ({time.time() - t0:.0f}s)", flush=True)
    (S.work / "shots.json").write_text(json.dumps(dict(sha=sha, total=rows[-1]["start"] + rows[-1]["dur"], shots=rows), indent=1))
    desk = sum(r["dur"] for r in rows if r["type"] == "desk")
    print(f"{len(rows)} shots, {rows[-1]['start'] + rows[-1]['dur']:.1f}s (desk {desk:.0f}s, full-screen real {rows[-1]['start'] + rows[-1]['dur'] - desk:.0f}s), "
          f"rendered in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
