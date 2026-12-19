"""Animated scenes (for what no camera saw and the desk kit can't show). The scene becomes a 9:16 clip the editor uses like footage.

    PY=.venv-media/Scripts/python
    $PY tools/board/scene.py <slug> --sheet          6 frames per scene -> work/scenes_sheet.jpg (look at this before rendering)
    $PY tools/board/scene.py <slug> [name ...]       render -> raw-assets/media/scene_<name>.mp4 + media.json row

scripts/<slug>_scenes.py:   SCENES = {"trace": (trace, 4.0, "what it shows")}     def trace(t, p): ... return c.out()
   t = seconds, p = 0..1 of the scene. 1080x1920, 30 fps. Helpers below (Canvas). Colours: PAPER lines, YELLOW evidence, RED danger.
Rules: faceless silhouettes only, no violence, no real person drawn, nothing that could pass for real CCTV, only facts from the script.
"""
import argparse, math, runpy, subprocess, sys
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "media")]
from engine import H, W, post, smooth   # noqa: E402
from timing import ROOT   # noqa: E402
PAPER, YELLOW, RED, DIM, INK = (232, 226, 210), (245, 197, 24), (227, 33, 28), (96, 92, 84), (15, 14, 13)
FPS = 30


def prog(t, start, dur):
    """Eased 0..1 of a move that starts at `start` and takes `dur` seconds."""
    return smooth((t - start) / dur)


class Canvas:
    def __init__(self, bg=INK):
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        r = np.hypot((xx - W / 2) / W, (yy - H * .45) / H)
        self.a = np.float32(bg)[None, None] * (1.9 - 1.5 * np.clip(r * 1.5, 0, 1))[..., None]

    def _put(self, m, color, op=1.0, glow=0.0):
        if glow:
            s = cv2.GaussianBlur(cv2.resize(m, (W // 4, H // 4), interpolation=cv2.INTER_AREA), (0, 0), 7)
            self.a += cv2.resize(s, (W, H))[..., None] / 255 * np.float32(color) * glow * op
        k = m.astype(np.float32)[..., None] / 255 * op
        self.a = self.a * (1 - k) + np.float32(color) * k

    def line(self, pts, color=PAPER, width=6, p=1.0, glow=.6, op=1.0):
        """Polyline drawn on up to p (0..1 of its length)."""
        q = np.float32(pts)
        d = np.hypot(*np.diff(q, axis=0).T)
        left, out = d.sum() * p, [q[0]]
        for a, b, l in zip(q, q[1:], d):
            if left <= 0:
                break
            out.append(a + (b - a) * min(1, left / max(l, 1e-6)))
            left -= l
        m = np.zeros((H, W), np.uint8)
        if len(out) > 1:
            cv2.polylines(m, [np.round(np.float32(out) * 16).astype(np.int32)], False, 255, width, cv2.LINE_AA, 4)
            self._put(m, color, op, glow)
        return tuple(out[-1])

    def circle(self, x, y, r, color=PAPER, width=-1, op=1.0, glow=.6):
        m = np.zeros((H, W), np.uint8)
        cv2.circle(m, (int(x * 16), int(y * 16)), int(max(r, 0) * 16), 255, width, cv2.LINE_AA, 4)
        self._put(m, color, op, glow)

    def poly(self, pts, color=PAPER, op=1.0, glow=0.0):
        m = np.zeros((H, W), np.uint8)
        cv2.fillPoly(m, [np.round(np.float32(pts) * 16).astype(np.int32)], 255, cv2.LINE_AA, 4)
        self._put(m, color, op, glow)

    def text(self, x, y, s, size=80, color=PAPER, op=1.0, font="ariblk.ttf", anchor="mm"):
        im = Image.new("L", (W, H))
        ImageDraw.Draw(im).text((x, y), s, font=ImageFont.truetype(f"C:/Windows/Fonts/{font}", int(size)), fill=255, anchor=anchor)
        self._put(np.asarray(im), color, op)

    def person(self, x, y, h, color=(40, 38, 36), step=None, op=1.0, rim=PAPER):
        """Faceless standing / walking silhouette; (x, y) = feet, h = height, step = seconds of walking or None."""
        s = 0 if step is None else math.sin(step * 2 * math.pi * 1.05)
        m = np.zeros((H, W), np.uint8)
        P = lambda a, b: (int((x + a * h) * 16), int((y - b * h) * 16))
        w = lambda k: max(2, int(k * h))
        for k in (s, -s):
            hip, knee, foot = (0, .50), (k * .09, .27), (k * .17, .015 + max(0, -k) * .04)
            cv2.line(m, P(*hip), P(*knee), 255, w(.095), cv2.LINE_AA, 4)
            cv2.line(m, P(*knee), P(*foot), 255, w(.07), cv2.LINE_AA, 4)
            cv2.line(m, P(0, .78), P(-k * .10, .60), 255, w(.06), cv2.LINE_AA, 4)
            cv2.line(m, P(-k * .10, .60), P(-k * .13, .45), 255, w(.05), cv2.LINE_AA, 4)
        cv2.ellipse(m, P(0, .66), (w(.095) * 16, w(.18) * 16), 0, 0, 360, 255, -1, cv2.LINE_AA, 4)
        cv2.line(m, P(0, .80), P(0, .88), 255, w(.05), cv2.LINE_AA, 4)
        cv2.ellipse(m, P(0, .925), (w(.056) * 16, w(.072) * 16), 0, 0, 360, 255, -1, cv2.LINE_AA, 4)
        if rim:
            self._put(cv2.dilate(m, np.ones((5, 5), np.uint8)), rim, .5 * op)
        self._put(m, color, op)

    def out(self):
        return self.a


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slug"); ap.add_argument("names", nargs="*"); ap.add_argument("--sheet", action="store_true")
    a = ap.parse_args()
    f = ROOT / "scripts" / f"{a.slug}_scenes.py"
    S = runpy.run_path(str(f))["SCENES"]
    import media
    if a.sheet:
        tiles = []
        for n, (fn, d, *_) in S.items():
            for k in range(6):
                t = d * (k + .5) / 6
                tiles.append((f"{n} {t:.1f}s", cv2.resize(post(fn(t, t / d), k), (270, 480), interpolation=cv2.INTER_AREA)[..., ::-1]))
        return media.grid(tiles, ROOT / "projects" / a.slug / "work" / "scenes_sheet.jpg", 6)
    for n in a.names or S:
        fn, d, what, *cr = S[n]                              # optional 4th: (credit, source URL) when it is made of real imagery
        out = media.mdir(a.slug) / f"scene_{n}.mp4"
        p = subprocess.Popen([media.FF, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264",
                              "-crf", "15", "-pix_fmt", "yuv420p", str(out)], stdin=subprocess.PIPE)
        for k in range(round(d * FPS)):
            p.stdin.write(post(fn(k / FPS, k / FPS / d), k).tobytes())
        p.stdin.close()
        if p.wait():
            sys.exit("ffmpeg failed")
        media.put(a.slug, dict(file=out.name, **media.describe(out), what=what, source=cr[0][1] if cr else "own animation", credit=cr[0][0] if cr else "Reconstruction", risk="low", people="", note=f.name))


if __name__ == "__main__":
    main()
