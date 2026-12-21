"""Footage tool: get real material into a project, with its source on record. Nothing enters a video without a media.json row.

    PY=.venv-media/Scripts/python
    $PY tools/media/media.py add <slug> <url|file> --as name.ext --what "..." --credit "..." --risk low|medium|high [--people "A; B"] [--note ".."] [--minors blurred]
         image/pdf link or local file -> copied; video page (YouTube, police site ...) -> silent video; --from 12 --to 30 = only those seconds
         --audio = the sound only (real 911 / court audio from an official release, never news)
    $PY tools/media/media.py look <slug> clip.mp4 [--n 24] [--from s --to s]   contact sheet with timecodes -> work/look_<clip>.jpg
    $PY tools/media/media.py frame <slug> clip.mp4 52.1 --as car.png           one frame as a print (inherits the clip's source)
    $PY tools/media/media.py map <slug> <lat> <lon> --km 2.5 --as map.jpg [--topo]    USGS map/aerial (public domain, USA only)
    $PY tools/media/media.py sheet <slug>      every item on one labelled sheet -> work/media_sheet.jpg
    $PY tools/media/media.py check <slug>      the gate: files, sources, credits, risk, adults
"""
import argparse, json, math, shutil, subprocess, sys, urllib.parse, urllib.request
from pathlib import Path
import cv2
import numpy as np
from PIL import Image
ROOT = Path(__file__).resolve().parents[2]
FF, FP = str(ROOT / "bin" / "ffmpeg.exe"), str(ROOT / "bin" / "ffprobe.exe")
YT = str(ROOT / ".venv" / "Scripts" / "yt-dlp.exe")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
VID, IMG, AUD = {".mp4", ".mov", ".webm", ".mkv"}, {".jpg", ".jpeg", ".png", ".webp"}, {".wav", ".mp3", ".m4a"}
RISK = ("low", "medium", "high")


def mdir(slug):
    d = ROOT / "projects" / slug / "raw-assets" / "media"
    d.mkdir(parents=True, exist_ok=True)
    (ROOT / "projects" / slug / "work").mkdir(exist_ok=True)
    return d


def load(slug):
    f = mdir(slug) / "media.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else []


def put(slug, row):
    rows = [r for r in load(slug) if r["file"] != row["file"]] + [row]
    (mdir(slug) / "media.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"+ {row['file']} | {row['kind']} {row.get('size', '')} {row.get('seconds', '')} | risk {row['risk']} | {row['what']}")


def probe(p):
    o = subprocess.run([FP, "-v", "error", "-show_entries", "stream=width,height:format=duration", "-of", "json", str(p)], capture_output=True, text=True)
    d = json.loads(o.stdout or "{}")
    s = next((s for s in d.get("streams", []) if s.get("width")), {})
    return s.get("width"), s.get("height"), float(d.get("format", {}).get("duration") or 0)


def describe(p):
    x = p.suffix.lower()
    if x in VID:
        w, h, s = probe(p)
        return dict(kind="video", size=f"{w}x{h}", seconds=round(s, 1))
    if x in IMG:
        return dict(kind="image", size="{}x{}".format(*Image.open(p).size))
    if x in AUD:
        return dict(kind="audio", seconds=round(probe(p)[2], 1))
    return dict(kind=x[1:])


def add(a):
    out = mdir(a.slug) / a.name
    x = out.suffix.lower()
    if Path(a.src).exists():
        if Path(a.src).resolve() != out.resolve():
            shutil.copy(a.src, out)
        if not a.url:
            sys.exit("a local file needs --url (where it came from)")
    elif x in VID | AUD and Path(urllib.parse.urlparse(a.src).path).suffix.lower() not in VID | AUD:
        cmd = [YT, "-q", "--no-warnings", "--no-playlist", "--force-overwrites", "-o", str(out), "--ffmpeg-location", str(ROOT / "bin")]
        cmd += ["-x", "--audio-format", x[1:], "-o", str(out.with_suffix(".%(ext)s"))] if a.audio else ["-f", "bv*[ext=mp4][height<=1080]/bv*/b"]
        if a.t0 is not None or a.t1 is not None:
            cmd += ["--download-sections", f"*{a.t0 or 0}-{a.t1 or 'inf'}", "--force-keyframes-at-cuts"]
        if subprocess.run(cmd + [a.src]).returncode or not out.exists():
            sys.exit("download failed - open the page for another copy, or note the link in the report")
    else:
        with urllib.request.urlopen(urllib.request.Request(a.src, headers=UA), timeout=60) as r:
            out.write_bytes(r.read())
    if x in IMG:
        try:
            Image.open(out).verify()
        except Exception:
            out.unlink()
            sys.exit("not an image (a web page or a block page came back)")
    put(a.slug, dict(file=a.name, **describe(out), what=a.what, source=a.url or a.src, credit=a.credit, risk=a.risk, people=a.people, note=a.note,
                     **({"minors": a.minors} if a.minors else {})))


def look(a):
    src = mdir(a.slug) / a.src
    _, _, dur = probe(src)
    t0, t1 = a.t0 or 0, min(a.t1 or dur, dur)
    ts = [t0 + (t1 - t0) * (i + .5) / a.n for i in range(a.n)]
    tiles = []
    for t in ts:
        b = subprocess.run([FF, "-v", "error", "-ss", f"{t:.2f}", "-i", str(src), "-frames:v", "1", "-vf", "scale=300:-2", "-f", "image2pipe", "-c:v", "png", "-"],
                           capture_output=True).stdout
        im = cv2.imdecode(np.frombuffer(b, np.uint8), 1) if b else None
        if im is not None:
            tiles.append((f"{t:.1f}s", im))
    grid(tiles, ROOT / "projects" / a.slug / "work" / f"look_{Path(a.src).stem}.jpg", 6)


def grid(tiles, out, cols):
    h = max(t[1].shape[0] for t in tiles)
    w = tiles[0][1].shape[1]
    sh = np.full((math.ceil(len(tiles) / cols) * (h + 22), cols * w, 3), 16, np.uint8)
    for i, (n, im) in enumerate(tiles):
        r, c = divmod(i, cols)
        sh[r * (h + 22) + 22:r * (h + 22) + 22 + im.shape[0], c * w:c * w + w] = im
        cv2.putText(sh, n, (c * w + 5, r * (h + 22) + 16), cv2.FONT_HERSHEY_SIMPLEX, .46, (24, 197, 245), 1, cv2.LINE_AA)
    cv2.imwrite(str(out), sh, [cv2.IMWRITE_JPEG_QUALITY, 86])
    print("->", out.relative_to(ROOT))


def frame(a):
    par = next((r for r in load(a.slug) if r["file"] == a.src), None) or sys.exit(f"{a.src} is not in media.json")
    out = mdir(a.slug) / a.name
    subprocess.run([FF, "-v", "error", "-y", "-ss", str(a.t), "-i", str(mdir(a.slug) / a.src), "-frames:v", "1", str(out)], check=True)
    put(a.slug, dict(par, file=a.name, **describe(out), seconds=None, what=a.what or f"{par['what']} (frame at {a.t}s)", note=f"frame {a.t}s of {a.src}"))


def usgs(a):
    R = 6378137.0
    x, y = math.radians(a.lon) * R, math.log(math.tan(math.pi / 4 + math.radians(a.lat) / 2)) * R
    hw = a.km * 500 / math.cos(math.radians(a.lat))
    q = dict(bbox=f"{x - hw},{y - hw * .75},{x + hw},{y + hw * .75}", bboxSR=3857, imageSR=3857, size="2000,1500", format="jpg", f="image")
    u = f"https://basemap.nationalmap.gov/arcgis/rest/services/{'USGSTopo' if a.topo else 'USGSImageryOnly'}/MapServer/export?" + urllib.parse.urlencode(q)
    out = mdir(a.slug) / a.name
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=90) as r:
        out.write_bytes(r.read())
    put(a.slug, dict(file=a.name, **describe(out), what=a.what or f"map {a.lat},{a.lon}, {a.km} km wide", source=u, credit="USGS The National Map", risk="low",
                     people="", note=f"left/right edge = {hw:.0f} m (web mercator) from the centre"))


def sheet(a):
    tiles = []
    for r in load(a.slug):
        p = mdir(a.slug) / r["file"]
        if r["kind"] == "image":
            im = cv2.cvtColor(np.asarray(Image.open(p).convert("RGB")), cv2.COLOR_RGB2BGR)
        elif r["kind"] == "video":
            b = subprocess.run([FF, "-v", "error", "-ss", str(r["seconds"] * .4), "-i", str(p), "-frames:v", "1", "-f", "image2pipe", "-c:v", "png", "-"], capture_output=True).stdout
            im = cv2.imdecode(np.frombuffer(b, np.uint8), 1)
        else:
            continue
        k = min(300 / im.shape[1], 300 / im.shape[0])
        im = cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
        c = np.full((300, 300, 3), 16, np.uint8)
        c[:im.shape[0], :im.shape[1]] = im[:300, :300]
        tiles.append((f"{r['file'][:20]} [{r['risk']}]", c))
    grid(tiles, ROOT / "projects" / a.slug / "work" / "media_sheet.jpg", 6)


def check(slug):
    flow = json.loads((ROOT / "config" / "flows" / "crime.json").read_text(encoding="utf-8"))["footage"]
    rows, bad, warn = load(slug), [], []
    for r in rows:
        n = r["file"]
        if not (mdir(slug) / n).exists():
            bad.append(f"{n}: file missing")
        if not str(r.get("source", "")).startswith("http") and r.get("source") != "own animation":
            bad.append(f"{n}: no source URL")
        if not r.get("credit"):
            bad.append(f"{n}: no credit")
        if r.get("risk") not in RISK:
            bad.append(f"{n}: risk must be low|medium|high")
        about = f"{r.get('what', '')} {r.get('people', '')}".lower()
        if any(w in about for w in ("body of", "corpse", "autopsy")):
            bad.append(f"{n}: looks like a body - not allowed on screen")
        if any(w in about for w in ("minor", "child", "toddler", "infant", "daughter", "little girl", "little boy")) and r.get("minors") != "blurred":
            bad.append(f"{n}: a minor is only allowed with the face blurred: look at it, then `--minors blurred` (source.py blur makes one)")
        if r.get("size") and r["kind"] in ("image", "video") and min(map(int, r["size"].split("x"))) < 240:
            warn.append(f"{n}: only {r['size']} - use it small (a print), never full screen")
        if r.get("risk") == "high":
            warn.append(f"{n}: HIGH risk ({r['credit']}) - last resort, under 3 s, or replace it")
    used = [r for r in rows if r["file"].split(".")[-1] != "pdf" and "map" not in r["what"][:4] and r["source"] != "own animation"]
    own = (ROOT / "projects" / slug / "source" / "source.json").exists()      # the user's source video carries the edit: only the gaps are searched
    need = flow["min_real_items_with_source" if own else "min_real_items"]
    if len(used) < need:
        bad.append(f"only {len(used)} real items, need {need}")
    if not own and not any(r["kind"] == "video" for r in rows):
        warn.append("no video at all: the story must then hang on one striking photo")
    disk = {p.name for p in mdir(slug).iterdir()} - {"media.json"} - {r["file"] for r in rows}
    bad += [f"{n}: on disk but not in media.json (add its source or delete it)" for n in sorted(disk)]
    return bad, warn


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)

    def cmd(n, *pos):
        p = sp.add_parser(n)
        p.add_argument("slug")
        for x in pos:
            p.add_argument(x, type=float if x in ("t", "lat", "lon") else str)
        return p
    for n, pos in (("add", ("src",)), ("look", ("src",)), ("frame", ("src", "t")), ("map", ("lat", "lon")), ("sheet", ()), ("check", ())):
        p = cmd(n, *pos)
        if n in ("add", "frame", "map"):
            p.add_argument("--as", dest="name", required=True)
            p.add_argument("--what", default="", required=n == "add")
        if n in ("add", "look"):
            p.add_argument("--from", dest="t0", type=float)
            p.add_argument("--to", dest="t1", type=float)
        if n == "add":
            p.add_argument("--url"); p.add_argument("--credit", required=True); p.add_argument("--risk", choices=RISK, required=True)
            p.add_argument("--people", default=""); p.add_argument("--note", default=""); p.add_argument("--audio", action="store_true")
            p.add_argument("--minors", choices=["blurred"])
        if n == "look":
            p.add_argument("--n", type=int, default=24)
        if n == "map":
            p.add_argument("--km", type=float, default=2.5); p.add_argument("--topo", action="store_true")
    a = ap.parse_args()
    if a.cmd == "check":
        b, w = check(a.slug)
        print("\n".join([f"FAIL {x}" for x in b] + [f"WARN {x}" for x in w]) or "clean")
        print("PASS" if not b else f"{len(b)} FAIL")
        sys.exit(bool(b))
    dict(add=add, look=look, frame=frame, map=usgs, sheet=sheet)[a.cmd](a)


if __name__ == "__main__":
    main()
