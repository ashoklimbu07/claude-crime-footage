"""The ONE long source video the user hands over (projects/<slug>/source/: video + .srt). The edit is built on short pieces of it.

    PY=.venv-media/Scripts/python
    $PY tools/media/source.py init <slug> --url <page> --credit "Beauregard Parish Sheriff's Office"     finds the video + .srt -> source.json + work/source_transcript.md
    $PY tools/media/source.py comments <slug>                 the top comments of that page -> work/source_comments.md (about 1 min)
    $PY tools/media/source.py look <slug> [--from 10:50 --to 11:20 --n 24]    contact sheet with timecodes -> work/look_source.jpg
    $PY tools/media/source.py words <slug> 11:00 11:12        exact time of every spoken word there: use these for the REAL lines
    $PY tools/media/source.py frame <slug> 11:55 --as gun.png --what "..."      one still as a print (with its media.json row)
    $PY tools/media/source.py blur <slug> 3:18 3:22 --as walk.mp4 --what "..." --box "3:18:.30,.40,.08,.20; 3:22:.42,.40,.08,.20"
         covers a face the video left open. box = time:left,top,width,height (0..1 of the frame), it glides between the times. ';' between points, '|' between faces
    $PY tools/media/source.py check <slug>
Times: 11:03.2 or seconds. In the edit file: src="SOURCE" (silent picture) or real=1 (the 1st REAL line of the script, picture and voice in sync).
"""
import argparse, json, re, subprocess, sys
from pathlib import Path
import cv2
import numpy as np
sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1] / "voice")]
import media   # noqa: E402
from media import FF, ROOT, VID, YT, probe   # noqa: E402
from voscript import clock, cues, sec, source   # noqa: E402


def need(slug):
    return source(slug) or sys.exit(f"no projects/{slug}/source/source.json: run source.py init")


def work(slug):
    d = ROOT / "projects" / slug / "work"
    d.mkdir(parents=True, exist_ok=True)
    return d


def init(a):
    d = ROOT / "projects" / a.slug / "source"
    vids = sorted([p for p in d.glob("*") if p.suffix.lower() in VID], key=lambda p: -p.stat().st_size) if d.exists() else []
    srts = sorted(d.glob("*.srt")) if d.exists() else []
    if not vids or not srts:
        sys.exit(f"put the video and its .srt in projects/{a.slug}/source/ (found {len(vids)} video, {len(srts)} srt)")
    w, h, dur = probe(vids[0])
    (d / "source.json").write_text(json.dumps(dict(video=vids[0].name, srt=srts[0].name, url=a.url, credit=a.credit, size=f"{w}x{h}", seconds=round(dur, 1)),
                                              indent=1, ensure_ascii=False), encoding="utf-8")
    out, t0, buf = [], None, []
    for s, _, x in cues(srts[0]):                            # one line per ~8 s: small enough to read whole
        if t0 is None or s - t0 > 8:
            if buf:
                out.append(f"[{clock(t0)}] {' '.join(buf)}")
            t0, buf = s, []
        buf.append(x)
    out.append(f"[{clock(t0)}] {' '.join(buf)}" if buf else "")
    (work(a.slug) / "source_transcript.md").write_text("\n".join(out), encoding="utf-8")
    print(f"source: {vids[0].name} {w}x{h} {clock(dur)} | {len(out)} transcript lines -> work/source_transcript.md")
    report(a.slug)


def comments(a):
    s, d = need(a.slug), ROOT / "projects" / a.slug / "source"
    subprocess.run([YT, "-q", "--no-warnings", "--skip-download", "--write-info-json", "--write-comments", "--extractor-args",
                    "youtube:max_comments=600,300,300,20;comment_sort=top", "-o", str(d / "page.%(ext)s"), s["url"]])
    f = d / "page.info.json"
    if not f.exists():
        sys.exit("no comments came back: go on without them and say so")
    j = json.loads(f.read_text(encoding="utf-8"))
    cs = sorted(j.get("comments") or [], key=lambda c: -(c.get("like_count") or 0))
    row = lambda c: f"- {c.get('like_count') or 0} | " + re.sub(r"\s+", " ", c["text"])[:260]
    top = [c for c in cs if c.get("parent") == "root"][:80]
    ask = [c for c in cs if c not in top and "?" in c["text"]][:40]
    (work(a.slug) / "source_comments.md").write_text(
        f"# {j.get('title')} | {j.get('channel')} | {j.get('view_count')} views | {len(cs)} comments read (likes | text). Opinions of viewers, never a fact source.\n"
        "## Most liked\n" + "\n".join(map(row, top)) + "\n## Questions people ask\n" + "\n".join(map(row, ask)) + "\n", encoding="utf-8")
    print(f"{len(cs)} comments -> work/source_comments.md")


def look(a):
    s = need(a.slug)
    t0, t1 = sec(a.t0 or 0), min(sec(a.t1 or s["seconds"]), s["seconds"])
    tiles = []
    for i in range(a.n):
        t = t0 + (t1 - t0) * (i + .5) / a.n
        b = subprocess.run([FF, "-v", "error", "-ss", f"{t:.2f}", "-i", s["video"], "-frames:v", "1", "-vf", "scale=300:-2", "-f", "image2pipe", "-c:v", "png", "-"],
                           capture_output=True).stdout
        if b:
            tiles.append((clock(t), cv2.imdecode(np.frombuffer(b, np.uint8), 1)))
    media.grid(tiles, work(a.slug) / "look_source.jpg", 6)


def spoken(a):
    from faster_whisper import WhisperModel
    s, t0, t1 = need(a.slug), sec(a.a), sec(a.b)
    if not 0 < t1 - t0 <= 90:
        sys.exit("max 90 s at a time")
    b = subprocess.run([FF, "-v", "error", "-ss", f"{t0:.3f}", "-t", f"{t1 - t0:.3f}", "-i", s["video"], "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                       capture_output=True, check=True).stdout
    segs, _ = WhisperModel("small.en", device="cpu", compute_type="int8").transcribe(np.frombuffer(b, np.float32), word_timestamps=True, language="en",
                                                                                    condition_on_previous_text=False)
    for g in segs:
        print(" ".join(f"{w.word.strip()}@{clock(t0 + w.start)}" for w in g.words) + f"  | ends {clock(t0 + g.end)}")


def frame(a):
    s, out = need(a.slug), media.mdir(a.slug) / a.name
    subprocess.run([FF, "-v", "error", "-y", "-ss", f"{sec(a.a):.3f}", "-i", s["video"], "-frames:v", "1", str(out)], check=True)
    media.put(a.slug, dict(file=a.name, **media.describe(out), what=a.what, source=s["url"], credit=s["credit"], risk="medium", people=a.people,
                           note=f"frame {a.a} of the source video", **({"minors": a.minors} if a.minors else {})))


def boxes(spec):
    """'t:x,y,w,h; t:x,y,w,h | ...' -> one [(t, [x, y, w, h]), ..] per face"""
    out = []
    for face in spec.split("|"):
        pts = []
        for p in filter(str.strip, face.split(";")):
            t, b = p.strip().rsplit(":", 1)
            v = [float(x) for x in b.split(",")]
            if len(v) != 4:
                sys.exit(f"box needs time:left,top,width,height - got '{p.strip()}'")
            pts.append((sec(t), v))
        out.append(sorted(pts))
    return out


def blur(a):
    s, out, t0, t1 = need(a.slug), media.mdir(a.slug) / a.name, sec(a.a), sec(a.b)
    w, h = map(int, s["size"].split("x"))
    faces, n = boxes(a.box), round((t1 - t0) * 30)
    if n < 1:
        sys.exit("the end must be after the start")
    dec = subprocess.Popen([FF, "-v", "error", "-ss", f"{t0:.3f}", "-t", f"{t1 - t0 + .2:.3f}", "-i", s["video"], "-vf", f"fps=30,scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                           stdout=subprocess.PIPE)
    enc = subprocess.Popen([FF, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}", "-r", "30", "-i", "-", "-c:v", "libx264", "-crf", "15",
                            "-preset", "fast", "-pix_fmt", "yuv420p", str(out)], stdin=subprocess.PIPE)
    for k in range(n):
        b = dec.stdout.read(w * h * 3)
        if len(b) < w * h * 3:
            break
        im = np.frombuffer(b, np.uint8).reshape(h, w, 3).copy()
        for pts in faces:
            ts = [p[0] for p in pts]
            x, y, bw, bh = [float(np.interp(t0 + k / 30, ts, [p[1][i] for p in pts])) for i in range(4)]
            x0, y0, x1, y1 = max(0, int(x * w)), max(0, int(y * h)), min(w, int((x + bw) * w)), min(h, int((y + bh) * h))
            if x1 - x0 < 4 or y1 - y0 < 4:
                continue
            r = im[y0:y1, x0:x1]                             # real pixels are thrown away (6 blocks across), then smoothed
            m = cv2.resize(cv2.resize(r, (6, max(2, round(6 * (y1 - y0) / (x1 - x0)))), interpolation=cv2.INTER_AREA), (x1 - x0, y1 - y0), interpolation=cv2.INTER_CUBIC)
            im[y0:y1, x0:x1] = m
        enc.stdin.write(im.tobytes())
    dec.stdout.close()
    dec.kill()
    enc.stdin.close()
    if enc.wait():
        sys.exit("ffmpeg failed")
    media.put(a.slug, dict(file=a.name, **media.describe(out), what=a.what, source=s["url"], credit=s["credit"], risk="medium", people=a.people,
                           note=f"source video {a.a}-{a.b}, faces blurred by us", minors="blurred", **{"from": t0}))


def check(slug):
    s, bad, warn = source(slug), [], []
    if not s:
        return [f"no projects/{slug}/source/source.json: put the video + .srt there and run source.py init"], []
    for k in ("video", "srt"):
        if not Path(s[k]).exists():
            bad.append(f"source {k} is missing: {Path(s[k]).name}")
    if not str(s.get("url", "")).startswith("http") or not s.get("credit"):
        bad.append("source.json needs url and credit")
    if bad:
        return bad, warn
    if min(map(int, s["size"].split("x"))) < 1080:
        warn.append(f"the source is only {s['size']}: ask the user for 1080p or better (we crop it to 9:16)")
    c = cues(s["srt"])
    if not c or c[-1][1] > s["seconds"] + 5 or c[-1][1] < s["seconds"] * .5:
        warn.append(f"the .srt ends at {clock(c[-1][1]) if c else '0:00'}, the video at {clock(s['seconds'])}: is it the right .srt?")
    return bad, warn


def report(slug):
    b, w = check(slug)
    print("\n".join([f"FAIL {x}" for x in b] + [f"WARN {x}" for x in w] + ["PASS" if not b else f"{len(b)} FAIL"]))
    return bool(b)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = {n: sp.add_parser(n) for n in ("init", "comments", "look", "words", "frame", "blur", "check")}
    for n, q in p.items():
        q.add_argument("slug")
        if n in ("words", "frame", "blur"):
            q.add_argument("a")
        if n in ("words", "blur"):
            q.add_argument("b")
        if n in ("frame", "blur"):
            q.add_argument("--as", dest="name", required=True)
            q.add_argument("--what", required=True)
            q.add_argument("--people", default="")
    p["init"].add_argument("--url", required=True)
    p["init"].add_argument("--credit", required=True)
    p["look"].add_argument("--from", dest="t0")
    p["look"].add_argument("--to", dest="t1")
    p["look"].add_argument("--n", type=int, default=48)
    p["frame"].add_argument("--minors", choices=["blurred"])
    p["blur"].add_argument("--box", required=True)
    a = ap.parse_args()
    if a.cmd == "check":
        sys.exit(report(a.slug))
    dict(init=init, comments=comments, look=look, words=spoken, frame=frame, blur=blur)[a.cmd](a)


if __name__ == "__main__":
    main()
