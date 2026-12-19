"""Cut a person (or object) out of a photo -> PNG with a transparent background, for the desk item kind "cutout".

    .venv-media/Scripts/python tools/media/cutout.py <in.jpg> <out.png> [--crop x0,y0,x1,y1]
Local model (IS-Net, library/models/isnet-general-use.onnx, from the rembg project). Only background removal: the person is never changed.
Adults only; never a minor, never a body.
"""
import argparse
from pathlib import Path
import cv2
import numpy as np
import onnxruntime as ort
from PIL import Image
ROOT = Path(__file__).resolve().parents[2]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src"); ap.add_argument("out"); ap.add_argument("--crop")
    a = ap.parse_args()
    im = np.asarray(Image.open(a.src).convert("RGB"))
    if a.crop:
        h, w = im.shape[:2]
        x0, y0, x1, y1 = map(float, a.crop.split(","))
        im = im[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)]
    h, w = im.shape[:2]
    s = ort.InferenceSession(str(ROOT / "library" / "models" / "isnet-general-use.onnx"), providers=["CPUExecutionProvider"])
    x = cv2.resize(im, (1024, 1024), interpolation=cv2.INTER_AREA).astype(np.float32) / 255 - 0.5
    m = s.run(None, {s.get_inputs()[0].name: x.transpose(2, 0, 1)[None]})[0][0, 0]
    m = (m - m.min()) / (m.max() - m.min() + 1e-6)
    k = max(1, 1400 // max(h, w))                            # small photos: enlarge for a clean edge
    W, H = w * k, h * k
    m = cv2.resize(m, (W, H), interpolation=cv2.INTER_CUBIC)
    m = np.clip((m - 0.35) / 0.4, 0, 1)
    n, lab, st, _ = cv2.connectedComponentsWithStats((m > 0.5).astype(np.uint8))      # keep the main subject only
    if n > 2:
        m = m * cv2.dilate((lab == 1 + np.argmax(st[1:, 4])).astype(np.uint8), np.ones((9, 9)))
    r = max(W, H) // 28                                      # scissor cut: close gaps, fill holes, smooth the outline
    b = cv2.copyMakeBorder((m > 0.5).astype(np.uint8), r * 2, r * 2, r * 2, r * 2, cv2.BORDER_REPLICATE)
    b = cv2.morphologyEx(b, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1)))
    cs, _ = cv2.findContours(b, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    b = cv2.drawContours(np.zeros_like(b), [max(cs, key=cv2.contourArea)], -1, 1, -1).astype(np.float32)
    b = cv2.GaussianBlur(b, (0, 0), r * 0.45)
    m = np.clip((b - 0.5) * r * 0.5 + 0.5, 0, 1)[r * 2:-r * 2, r * 2:-r * 2]
    rgb = cv2.resize(im, (W, H), interpolation=cv2.INTER_CUBIC)
    Image.fromarray(np.dstack([rgb, (np.clip(m, 0, 1) * 255).astype(np.uint8)])).save(a.out)
    print(f"-> {a.out} {W}x{H}, subject covers {100 * (m > .5).mean():.0f}% of the photo")


if __name__ == "__main__":
    main()
