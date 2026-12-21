"""TikTok results -> numbers the agents can use. Used by crime-analyst; pipeline.py reads the feedback through it.

    PY=.venv-media/Scripts/python
    $PY tools/insights/insights.py pending                        screenshots nobody has analyzed yet
    $PY tools/insights/insights.py file <slug> <img> [..]         move loose screenshots into insights/<slug>/
    $PY tools/insights/insights.py record <slug> --at "2026-12-20 12:51" --img a.jpg b.jpg [--curve b.jpg] [--box x0,y0,x1,y1] key=value ..
                                                                  save one reading (same --at again = replace it). --img = file names inside insights/<slug>/
    $PY tools/insights/insights.py report <slug>                  where people left: second, spoken line, shot
    $PY tools/insights/insights.py compare                        all videos side by side, with the noise
    $PY tools/insights/insights.py check                          is insights/FEEDBACK.md valid?

Keys: posted="2026-12-19 13:50" length=84.33 views likes comments shares saves followers avg_watch(s) full(%) play_time(h:mm:ss) stopped_at(s)
      + anything else the screens show as src_<name>=% (traffic) or aud_<name>=% (viewers).
The retention line is measured from the pixels of the screenshot (--curve), never guessed. --box = the area of the chart, only if it is not found.
"""
import json, math, re, sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INS = ROOT / "insights"
FB = INS / "FEEDBACK.md"
IMG = {".jpg", ".jpeg", ".png", ".webp"}
KEYS = {"posted", "length", "views", "likes", "comments", "shares", "saves", "followers", "avg_watch", "full", "play_time", "stopped_at"}
ROLES = ("research", "script", "editor", "user")
STRENGTH = ("TEST", "LIKELY", "PROVEN")
MAX_ACTIVE = 4
FMT = "%Y-%m-%d %H:%M"


def rd(p):
    return p.read_text(encoding="utf-8") if p.exists() else ""


def load(slug):
    f = INS / slug / "data.json"
    return json.loads(rd(f)) if f.exists() else {"slug": slug, "snapshots": []}


def videos():
    return [json.loads(rd(f)) for f in sorted(INS.glob("*/data.json"))]


def pending():
    """Screenshots under insights/ that no data.json names."""
    if not INS.exists():
        return []
    done = {(d["slug"], n) for d in videos() for s in d["snapshots"] for n in s["img"]}
    return [f for f in sorted(INS.rglob("*")) if f.is_file() and f.suffix.lower() in IMG and (f.parent.name, f.name) not in done]


# ---------------------------------------------------------------- the feedback table (one row = one thing to do)
def feedback():
    """Active rows of FEEDBACK.md: id, who, since, strength, do, why, measure."""
    m = re.search(r"^## Active[^\n]*\n(.*?)(?=^## |\Z)", rd(FB), re.S | re.M)
    rows = []
    for l in (m[1] if m else "").splitlines():
        c = [x.strip() for x in l.strip().strip("|").split("|")]
        if l.startswith("|") and re.fullmatch(r"F\d+", c[0]):
            rows.append(dict(zip(("id", "who", "since", "strength", "do", "why", "measure"), c + [""] * (7 - len(c)))))
    return rows


def due(who, before=None):
    """Feedback a video must answer. before = when its script was approved: later feedback is for the next video."""
    return [r for r in feedback() if r["who"] == who and (not before or r["since"] <= before)]


def unanswered(who, text, before=None):
    """Every due row needs 'F1 done: ...' or 'F1 skipped: <reason>' in the text."""
    return [f"insights/FEEDBACK.md {r['id']} not answered: write '{r['id']} done: <how>' or '{r['id']} skipped: <why>' ({r['do'][:70]}...)"
            for r in due(who, before) if not re.search(rf"\b{r['id']} (done|skipped): *\S.{{4}}", text)]


def check():
    if not FB.exists():
        return ["no insights/FEEDBACK.md"]
    rows, bad = feedback(), []
    txt = rd(FB)
    raw = re.findall(r"^\| *(F\d+) *\|", txt, re.M)
    bad += [f"{i}: the number is used twice" for i in sorted({i for i in raw if raw.count(i) > 1})]
    if len(rows) > MAX_ACTIVE:
        bad.append(f"{len(rows)} active rows, max {MAX_ACTIVE}: with more changes at once nobody knows which one worked")
    for r in rows:
        if r["who"] not in ROLES:
            bad.append(f"{r['id']}: who = {' | '.join(ROLES)}")
        if r["strength"] not in STRENGTH:
            bad.append(f"{r['id']}: strength = {' | '.join(STRENGTH)}")
        try:
            datetime.strptime(r["since"], FMT)
        except ValueError:
            bad.append(f"{r['id']}: since = YYYY-MM-DD HH:MM")
        for k in ("do", "why", "measure"):
            if len(r[k]) < 10:
                bad.append(f"{r['id']}: '{k}' is empty")
        if not re.search(r"\d", r["why"]):
            bad.append(f"{r['id']}: 'why' needs the number it comes from")
        n = len({s for s in re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)+", r["why"]) if (INS / s / "data.json").exists()})
        need = {"TEST": 1, "LIKELY": 2, "PROVEN": 3}.get(r["strength"], 1)
        if n < need:
            bad.append(f"{r['id']}: {r['strength']} needs {need} measured video(s) named by slug in 'why', found {n}")
    for k in ("## Biggest leak", "## Active", "## Keep", "## Closed"):
        if k not in txt:
            bad.append(f"missing '{k}'")
    if len(txt.split()) > 700:
        bad.append(f"{len(txt.split())} words, max 700: every agent reads this file")
    return bad


# ---------------------------------------------------------------- retention line from pixels
def curve(img, length, box=None):
    """[[second, percent], ...] read from TikTok's 'Retention rate' chart."""
    import cv2
    import numpy as np
    a = cv2.imdecode(np.fromfile(str(img), np.uint8), cv2.IMREAD_COLOR)
    if a is None:
        sys.exit(f"cannot read {img}")
    x0, y0 = 0, 0
    if box:
        x0, y0, x1, y1 = box
        a = a[y0:y1, x0:x1]
    a = a.astype(int)
    H, W = a.shape[:2]
    b, r = a[..., 0], a[..., 2]
    blue = b - r                                                       # the fill under the line is much paler than the line
    line = ((blue > 45) & (b > 110)).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(cv2.dilate(line, np.ones((3, 3), np.uint8)), connectivity=8)
    best = None
    for i in range(1, n):
        x, y, w, h, _ = st[i]
        m = (lab == i) & (line > 0)
        if w < .5 * W or h < .02 * H or m.sum() > .25 * w * h:       # a chart line is wide and thin; bars and buttons are solid
            continue
        left = np.where(m[:, x:x + 5].any(1))[0]
        if len(left) and left.min() <= y + 4 and (best is None or w > best[1]):     # it starts at its highest point: 100 %
            best = (m, w, x, y)
    if best is None:
        sys.exit("no retention line found: crop it with --box x0,y0,x1,y1 (pixels of the screenshot), or use a sharper screenshot")
    m = best[0]
    cols = np.where(m.any(0))[0]
    xa, xb = cols.min(), cols.max()
    top = np.where(m.any(1))[0].min() + .5
    g = a.mean(2)
    back = np.median(g[int(top):, xa:xb])
    tail = [np.where(m[:, x])[0] for x in range(int(xb - .3 * (xb - xa)), xb + 1)]
    last = np.median([y.mean() for y in tail if len(y)])               # median: the slider knob may cover the end of the line
    base = next((y for y in range(int(last) + 1, min(H, int(last) + int(.2 * H)))
                 if (abs(g[y, xa:xb] - back) > 20).mean() > .85), None)
    if base is None:
        sys.exit("found the line but not the 0 % axis under it: use a screenshot that shows the whole chart")
    zero = base + .5
    pts = []
    for x in range(xa, xb + 1):
        ys = np.where(m[:, x])[0]
        if not len(ys):
            continue
        if x > xa + 3 and ys.max() - ys.min() > .13 * (zero - top):   # the slider knob sits on the line here
            continue
        w = np.where(blue[ys, x] >= .6 * blue[ys, x].max(), blue[ys, x], 0)
        pts.append([(x - xa) / (xb - xa) * length, (zero - (ys * w).sum() / w.sum()) / (zero - top) * 100])
    pts[0] = [0.0, 100.0]
    t, p = np.array(pts).T
    ts = np.unique(np.concatenate([np.arange(0, min(10, length), .25), np.arange(10, length, .5), [length]]))
    return [[round(float(s), 2), round(float(min(100, v)), 1)] for s, v in zip(ts, np.interp(ts, t, p))]


def at(c, t):
    for (t0, p0), (t1, p1) in zip(c, c[1:]):
        if t <= t1:
            return p0 + (p1 - p0) * (t - t0) / ((t1 - t0) or 1)
    return c[-1][1]


def area(c):
    return sum((p0 + p1) / 2 * (t1 - t0) for (t0, p0), (t1, p1) in zip(c, c[1:])) / 100


def noise(p, n):
    """95 % margin in points: a smaller difference between two videos means nothing."""
    q = min(max(p / 100, 0), 1)
    return 196 * math.sqrt(q * (1 - q) / n) if n else 99


# ---------------------------------------------------------------- commands
def file_(slug, imgs):
    d = INS / slug
    d.mkdir(parents=True, exist_ok=True)
    for i in imgs:
        src = Path(i) if Path(i).is_absolute() else next((q for q in (ROOT / i, INS / i) if q.exists()), ROOT / i)
        if not src.exists():
            sys.exit(f"no such file: {i}")
        dst, k = d / src.name, 2
        if src.resolve() == dst.resolve():
            continue
        while dst.exists():
            dst, k = d / f"{src.stem}_{k}{src.suffix}", k + 1
        src.rename(dst)
        print(f"{src.name} -> insights/{slug}/{dst.name}")


def num(k, v):
    if k == "posted":
        datetime.strptime(v, FMT)
        return v
    if k == "play_time" and ":" in v:
        s = 0
        for x in v.split(":"):
            s = s * 60 + int(re.sub(r"\D", "", x) or 0)
        return s
    v = v.replace(",", "").replace("%", "").rstrip("s")
    mul = {"K": 1e3, "M": 1e6}.get(v[-1:].upper(), 1)
    x = float(v[:-1] if mul > 1 else v) * mul
    return int(x) if x == int(x) else x


def record(slug, a):
    when = img = crv = box = None
    img, kv, i = [], {}, 0
    while i < len(a):
        if a[i] == "--at":
            when, i = a[i + 1], i + 2
        elif a[i] == "--curve":
            crv, i = a[i + 1], i + 2
        elif a[i] == "--box":
            box, i = [int(x) for x in a[i + 1].split(",")], i + 2
        elif a[i] == "--img":
            i += 1
            while i < len(a) and not a[i].startswith("--") and "=" not in a[i]:
                img.append(Path(a[i]).name)
                i += 1
        elif "=" in a[i]:
            k, v = a[i].split("=", 1)
            if k not in KEYS and not k.startswith(("src_", "aud_")):
                sys.exit(f"unknown key '{k}'. Known: {', '.join(sorted(KEYS))}, src_*, aud_*")
            try:
                kv[k] = num(k, v)
            except ValueError:
                sys.exit(f"cannot read {k}={v}")
            i += 1
        else:
            sys.exit(f"what is '{a[i]}'?")
    if not when or not img:
        sys.exit("needs --at \"YYYY-MM-DD HH:MM\" (time of the screenshot) and --img <files>")
    datetime.strptime(when, FMT)
    for f in img + ([crv] if crv else []):
        if not (INS / slug / Path(f).name).exists():
            sys.exit(f"insights/{slug}/{Path(f).name} does not exist: move it there first (`file {slug} <img>`)")
    d = load(slug)
    for k in ("posted", "length"):
        if k in kv:
            d[k] = kv.pop(k)
    if crv and not d.get("length"):
        sys.exit("the curve needs length=<seconds>")
    s = {"at": when, "img": img, "m": kv}
    if d.get("posted"):
        s["hours"] = round((datetime.strptime(when, FMT) - datetime.strptime(d["posted"], FMT)).total_seconds() / 3600, 1)
        if s["hours"] < 0:
            sys.exit("the screenshot is older than the post: check --at and posted=")
    if crv:
        s["curve"] = curve(INS / slug / Path(crv).name, d["length"], box)
    warn = []
    if s.get("curve") and kv.get("avg_watch"):                        # two independent numbers: the area under the line = the average watch time
        e = area(s["curve"])
        ok = abs(e - kv["avg_watch"]) <= max(1.5, .15 * kv["avg_watch"])
        print(f"curve check: area {e:.1f}s vs average watch time {kv['avg_watch']}s -> {'OK' if ok else 'MISMATCH'}")
        if not ok:
            warn.append("the curve does not fit the average watch time: wrong length, wrong screenshot, or read it with --box")
    if kv.get("play_time") and kv.get("views") and kv.get("avg_watch"):
        e = kv["play_time"] / kv["views"]
        if abs(e - kv["avg_watch"]) > .25 * kv["avg_watch"]:
            warn.append(f"play time / views = {e:.1f}s but the average is {kv['avg_watch']}s: did you misread a number?")
    d["snapshots"] = sorted([x for x in d["snapshots"] if x["at"] != when] + [s], key=lambda x: x["at"])
    pts = ",\n   ".join(json.dumps(x) for x in d["snapshots"])
    head = json.dumps({k: v for k, v in d.items() if k != "snapshots"}, ensure_ascii=False)[:-1]
    (INS / slug / "data.json").write_text(f'{head},\n "snapshots": [\n   {pts}\n ]}}\n', encoding="utf-8")
    print(f"saved insights/{slug}/data.json ({len(d['snapshots'])} reading(s))")
    print("\n".join(f"  WARN {w}" for w in warn))


def latest(d, key=None):
    """Newest reading; with key: the newest one that has it."""
    for s in reversed(d["snapshots"]):
        if key is None or key in s or key in s["m"]:
            return s
    return None


def rates(s):
    v = s["m"].get("views") or 0
    return " · ".join(f"{k} {s['m'][k]} ({100 * s['m'][k] / v:.1f}%)" for k in ("likes", "comments", "shares", "saves", "followers") if k in s["m"] and v)


def report(slug):
    d = load(slug)
    if not d["snapshots"]:
        sys.exit(f"no reading for {slug}: `record` first")
    L = d.get("length") or 0
    print(f"# {slug} | posted {d.get('posted', '?')} | {L}s")
    for s in d["snapshots"]:
        m = s["m"]
        print(f"{s['at']} ({s.get('hours', '?')} h after posting): {m.get('views', '?')} views · watched {m.get('avg_watch', '?')}s on average · full video {m.get('full', '?')}% · {rates(s)}")
        ex = {k: v for k, v in m.items() if k.startswith(("src_", "aud_"))}
        if ex:
            print("   " + " · ".join(f"{k[4:]} {v}%" for k, v in ex.items()))
    s = latest(d, "curve")
    if not s:
        return print("no retention curve yet: ask the user for the 'Retention rate' screenshot")
    c, n = s["curve"], s["m"].get("views") or 0
    half = next((t for t, p in c if p <= 50), None)
    print(f"\n## Retention ({s['at']}, {n} views, noise about ±{noise(50, n):.0f} points at 50%, ±{noise(10, n):.0f} at 10%)")
    print("still watching: " + " · ".join(f"{t}s {at(c, t):.0f}%" for t in (1, 2, 3, 5, 8, 10, 15, 20, 30, 45, 60) if t < L) + f" · end {c[-1][1]:.0f}%")
    print(f"half of the viewers are gone at {half}s" if half else "more than half stay to the end")
    lost = 100 - c[-1][1]
    print("share of everyone who left: " + " · ".join(f"{a}-{b}s {100 * (at(c, a) - at(c, b)) / lost:.0f}%" for a, b in ((0, 3), (3, 10), (10, 20), (20, L)) if b <= L))
    print(f"of those still there at 10s, {100 * c[-1][1] / at(c, 10):.0f}% reach the end")

    wf, sf = ROOT / "projects" / slug / "work" / "words.json", ROOT / "projects" / slug / "work" / "shots.json"
    if not wf.exists():
        return print("\n(no projects/<slug>/work/words.json: the curve cannot be put next to the script)")
    ws = json.loads(rd(wf))
    sh = json.loads(rd(sf)) if sf.exists() else {"shots": [], "total": ws[-1]["e"]}
    plan = ROOT / "projects" / slug / "output" / f"{slug}.mp4"
    if plan.exists():
        import cv2
        v = cv2.VideoCapture(str(plan))
        k = v.get(cv2.CAP_PROP_FRAME_COUNT) / (v.get(cv2.CAP_PROP_FPS) or 30)
        if abs(k - L) > .7:
            print(f"\nWARN the posted video is {L}s, our preview {k:.1f}s: the user cut it, so the times below can be off")

    def shot(t):
        x = next((x for x in sh["shots"] if x["start"] <= t < x["start"] + x["dur"]), None)
        return Path(x["file"]).stem if x else "-"
    lines = {}
    for w in ws:
        lines.setdefault(w["line"], []).append(w)
    ls = [(v[0]["s"], " ".join(x["w"] for x in v)) for v in lines.values()]
    ls = [(0.0 if i == 0 else a, (ls[i + 1][0] if i + 1 < len(ls) else L), t) for i, (a, t) in enumerate(ls)]
    print("\n## First 10 seconds (leaving = % of the people still there who go in that second)")
    for t in range(0, min(10, int(L))):
        said = " ".join(w["w"] for w in ws if t <= w["s"] < t + 1)
        print(f"{t:>2}-{t + 1}s  {at(c, t):4.0f} -> {at(c, t + 1):3.0f}%  leaving {100 * (1 - at(c, t + 1) / at(c, t)):4.0f}%  {shot(t + .5):14} \"{said}\"")
    print("\n## Line by line (leaving/s = the fair number: compare it with the lines around it; * = clearly worse than the next lines; smaller drops are pixel noise)")
    rate = [100 * (1 - (at(c, b) / at(c, a)) ** (1 / max(b - a, .1))) for a, b, _ in ls]
    for i, (a, b, t) in enumerate(ls):
        nx = rate[i + 1:i + 5]
        star = "*" if a >= 3 and nx and at(c, a) - at(c, b) >= 1.8 and rate[i] > 1.6 * sum(nx) / len(nx) else " "
        print(f"{a:5.1f}s {at(c, a):4.0f}% leaving/s {rate[i]:4.1f}%{star} {shot((a + b) / 2):14} {t}")


def compare():
    vs = [(d, latest(d)) for d in videos() if d["snapshots"]]
    if not vs:
        sys.exit("no readings yet")
    print("| video | posted | hours | views | 3s | 10s | 30s | end | avg s | avg % | full % | like % | comment % | share % | save % |")
    print("|" + "---|" * 15)
    for d, s in sorted(vs, key=lambda x: x[0].get("posted", "")):
        c, m = (latest(d, "curve") or {}).get("curve"), s["m"]
        v, L = m.get("views") or 0, d.get("length") or 0
        r = [f"{at(c, t):.0f} ±{noise(at(c, t), v):.0f}" if c and t <= L else "-" for t in (3, 10, 30, L)]
        pc = [f"{100 * m[k] / v:.1f}" if v and k in m else "-" for k in ("likes", "comments", "shares", "saves")]
        av = m.get("avg_watch")
        print(f"| {d['slug']} | {d.get('posted', '?')[:10]} | {s.get('hours', '?')} | {v} | {' | '.join(r)} | {av or '-'} | {f'{100 * av / L:.0f}' if av and L else '-'} | {m.get('full', '-')} | {' | '.join(pc)} |")
    print("± = noise at 95 %. Two videos differ only if the gap is bigger than both ± together. Compare readings of a similar age (hours).")


def main():
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    cmd, rest = a[0], a[1:]
    if cmd == "pending":
        p = pending()
        print("\n".join(str(f.relative_to(ROOT)).replace("\\", "/") for f in p) or "nothing new")
    elif cmd == "compare":
        compare()
    elif cmd == "check":
        bad = check()
        print("\n".join(["FAIL"] + [f"  - {b}" for b in bad]) if bad else f"PASS ({len(feedback())} active)")
        sys.exit(bool(bad))
    elif cmd in ("file", "record", "report") and rest:
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", rest[0]):
            sys.exit(f"'{rest[0]}' is not a slug (like jennifer-kesse)")
        {"file": lambda: file_(rest[0], rest[1:]), "record": lambda: record(rest[0], rest[1:]), "report": lambda: report(rest[0])}[cmd]()
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
