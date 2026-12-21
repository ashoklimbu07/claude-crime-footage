"""Case-file hook frame: the real clip as a rounded 1:1 card with a yellow frame, lying on the video's board.
The title (typewriter, red line on yellow tape), the tag under the card and the credit inside it are CapCut texts
(make_draft.py, `hook_texts`), so the user can edit them; `background(..., texts=True)` draws them in for mockups only.
Used by render.py for CLIPS with frame="casefile" (the hook only)."""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageChops, ImageFont

W, H = 1080, 1920
SIZE, X, Y, R = 1000, 40, 430, 48                    # the card: 40 px side margins, rounded corners; tag stays above the 400 px bottom zone
YEL, RED, INK = (245, 197, 24), (227, 33, 28), (21, 18, 14)
TYPE = "C:/Windows/Fonts/courbd.ttf"
SANS = "C:/Windows/Fonts/seguibl.ttf"
CREDIT = "C:/Windows/Fonts/seguisb.ttf"


def _fit(lines, maxw=980, maxs=120):
    d = ImageDraw.Draw(Image.new("L", (1, 1)))
    s = maxs
    while s > 40:
        f = ImageFont.truetype(TYPE, s)
        if max(d.textlength(t, font=f) for t in lines) <= maxw:
            return f
        s -= 4
    return ImageFont.truetype(TYPE, 40)


def layout(title):
    """Where the CapCut texts go (px on 1080x1920): title line centres + font px, tag centre, credit left edge + centre."""
    px = min(_fit(title["lines"], maxw=900).size, 96)
    n = len(title["lines"])
    last = Y - 30 - px * 0.6                                 # centre of the last line: its tape box ends ~25 px above the card
    return dict(title_px=px, lines=[last - (n - 1 - i) * px * 1.35 for i in range(n)],
                tag_px=38, tag=Y + SIZE + 50, credit_left=X + 30, credit=Y + 42)


def background(title, tag="", credit="", board=None, texts=False):
    """RGB uint8 (H, W, 3): everything but the moving picture. title = {"lines": [..], "red": "<line on the tape>"}.
    board = the video's desk texture (RGBA, level 0): the card lies on the same board as the rest of the video, under a lamp."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    t = np.clip(np.hypot((xx - W / 2) / W, (yy - H * .5) / H) * 1.6, 0, 1)[..., None]
    if board is None:
        g = Image.fromarray((np.float32((60, 6, 8)) * (1 - t) + np.float32((10, 6, 6)) * t).astype(np.uint8))
    else:
        b = np.asarray(board)
        oy, ox = (b.shape[0] - H) // 2, (b.shape[1] - W) // 2
        tex = b[oy:oy + H, ox:ox + W, :3].astype(np.float32)
        lamp = 1.6 - 1.15 * t                                # lit in the middle, dark edges
        g = Image.fromarray(np.clip(tex * lamp, 0, 255).astype(np.uint8))
    glow = Image.new("RGB", (W, H))
    ImageDraw.Draw(glow).rounded_rectangle([X - 10, Y - 10, X + SIZE + 10, Y + SIZE + 10], R + 10, fill=YEL)
    g = ImageChops.screen(g, Image.eval(glow.filter(ImageFilter.GaussianBlur(40)), lambda v: int(v * .7)))
    sh = Image.new("L", (W, H))
    ImageDraw.Draw(sh).rounded_rectangle([X, Y + 25, X + SIZE, Y + SIZE + 25], R, fill=200)
    g.paste((0, 0, 0), (0, 0), sh.filter(ImageFilter.GaussianBlur(30)))
    d = ImageDraw.Draw(g)
    d.rounded_rectangle([X - 6, Y - 6, X + SIZE + 6, Y + SIZE + 6], R + 6, fill=YEL)
    lines = title["lines"] if texts else []
    f = _fit(lines or title["lines"])
    lh = int(f.getmetrics()[0] * 1.02)
    y0 = Y - 30 - len(lines) * lh
    for i, line in enumerate(lines):
        tw, y = d.textlength(line, font=f), y0 + i * lh
        tape = line == title.get("red")
        if tape:
            bb = f.getbbox(line)
            d.rectangle([(W - tw) / 2 - 26, y + bb[1] - 14, (W + tw) / 2 + 26, y + bb[3] + 14], fill=YEL)
        d.text(((W - tw) / 2, y), line, font=f, fill=INK if tape else (255, 255, 255))
    if tag and texts:
        ft = ImageFont.truetype(SANS, 38)
        tw = d.textlength(tag, font=ft)
        bx, by = (W - tw) / 2, Y + SIZE + 40
        d.rounded_rectangle([bx - 24, by - 8, bx + tw + 24, by + 56], 28, fill=YEL)
        d.text((bx, by), tag, font=ft, fill=INK)
    return np.asarray(g), credit


def mask():
    m = Image.new("L", (SIZE, SIZE))
    ImageDraw.Draw(m).rounded_rectangle([0, 0, SIZE - 1, SIZE - 1], R, fill=255)
    return (np.asarray(m, np.float32) / 255)[..., None]


def credit_layer(text):
    """(alpha (SIZE, SIZE, 1), rgb (SIZE, SIZE, 3)) of the small credit, top left inside the card."""
    if not text:
        return None
    im = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((30, 24), text, font=ImageFont.truetype(CREDIT, 30), fill=(216, 216, 216, 255), stroke_width=3, stroke_fill=(0, 0, 0, 255))
    a = np.asarray(im, np.float32)
    return a[..., 3:] / 255, a[..., :3]
