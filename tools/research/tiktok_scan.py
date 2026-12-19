"""TikTok competitor scan via yt-dlp (free, no API key). Prints compact tables only; caches 12 h in research/cache/.

    python tools/research/tiktok_scan.py --channels @pamem.archive @reddy.le8 [--n 30]
        recent videos per channel: views | views/day | age | len | title;  + per-channel median and
        a TOPIC table (character/arena names found in titles, summed over all channels -> what pulls views)
    python tools/research/tiktok_scan.py --videos <url> <url> ... [--transcript] [--frames DIR]
        per video: views, likes%, saves%, shares%, len, words/sec, hook (first 2 sentences);
        --transcript prints the full auto-caption text; --frames DIR writes <id>.sheet.jpg (1 frame / 6 s)
        and counts hard cuts (needs bin/ffmpeg; downloads the lowest-quality mp4 to DIR).
    --topics a,b,c   extra topic words to count in titles (default = the flow's topic_words)
    --json FILE      also save rows as JSON (for the ideas file)
Defaults (channels list, topic words) come from config/flows/<--flow, default crime>.json.
"""
import os, sys, re, json, time, hashlib, subprocess, argparse, statistics, datetime
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "capcut"))
from common import p, load_json, save_json

YTDLP = p(".venv", "Scripts", "yt-dlp.exe") if os.name == "nt" else "yt-dlp"
FF = p("bin", "ffmpeg.exe") if os.name == "nt" else "ffmpeg"
ENV = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
FLOW_NAME = next((sys.argv[i + 1] for i, x in enumerate(sys.argv[:-1]) if x == "--flow"), "crime")
FLOW = load_json(p("config", "flows", FLOW_NAME + ".json")) or {}
TOPICS = FLOW.get("topic_words") or []
NOW = time.time()


def _cache(key, fn, ttl=43200):
    f = p("research", "crime", "cache", "tt_" + hashlib.sha1(key.encode()).hexdigest()[:16] + ".json")
    c = load_json(f)
    if c and NOW - c["t"] < ttl:
        return c["v"]
    v = fn()
    os.makedirs(os.path.dirname(f), exist_ok=True)
    save_json(f, {"t": NOW, "v": v})
    return v


def _num(x):
    try:
        return int(float(x))
    except (TypeError, ValueError):
        return 0


def fmt(n):
    return f"{n/1e6:.1f}M" if n >= 1e6 else f"{n/1e3:.0f}K" if n >= 1e3 else str(n)


def channel(handle, n):
    h = handle if handle.startswith("@") else "@" + handle
    def go():
        r = subprocess.run([YTDLP, "--flat-playlist", "--playlist-end", str(n), "--no-warnings", "--ignore-errors",
                            "--print", "%(view_count)s\t%(duration)s\t%(timestamp)s\t%(id)s\t%(title)s",
                            f"https://www.tiktok.com/{h}"], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", env=ENV, timeout=240)
        rows = []
        for line in r.stdout.splitlines():
            f = line.split("\t", 4)
            if len(f) == 5:
                rows.append(dict(views=_num(f[0]), dur=_num(f[1]), ts=_num(f[2]), id=f[3], title=f[4], ch=h))
        if not rows:
            print(f"  ! {h}: no rows ({(r.stderr or '').strip()[-160:]})")
        return rows
    return _cache(f"ch|{h}|{n}", go)


def video(url, want_frames=None):
    def go():
        d = os.path.join(p("research", "cache"), "tt_vid")
        os.makedirs(d, exist_ok=True)
        subprocess.run([YTDLP, "--skip-download", "--write-info-json", "--write-auto-subs", "--write-subs",
                        "--sub-langs", "en.*,eng.*", "--no-warnings", "-o", os.path.join(d, "%(id)s.%(ext)s"), url],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", env=ENV, timeout=240)
        vid = re.search(r"/video/(\d+)", url)
        vid = vid.group(1) if vid else ""
        info = load_json(os.path.join(d, vid + ".info.json")) or {}
        text = ""
        for fn in os.listdir(d):
            if fn.startswith(vid) and fn.endswith(".vtt"):
                out = []
                for l in open(os.path.join(d, fn), encoding="utf-8", errors="replace"):
                    l = l.strip()
                    if l and "-->" not in l and not l.startswith("WEBVTT") and not l.isdigit() and (not out or out[-1] != l):
                        out.append(l)
                text = " ".join(out)
                break
        return dict(id=vid, url=url, ch="@" + (info.get("uploader") or "?"), title=(info.get("title") or "")[:120],
                    views=_num(info.get("view_count")), likes=_num(info.get("like_count")),
                    comments=_num(info.get("comment_count")), shares=_num(info.get("repost_count")),
                    saves=_num(info.get("save_count")), dur=_num(info.get("duration")), ts=_num(info.get("timestamp")),
                    sound=info.get("track") or "", text=text)
    v = _cache(f"vid|{url}", go)
    if want_frames:
        os.makedirs(want_frames, exist_ok=True)
        mp4 = os.path.join(want_frames, v["id"] + ".mp4")
        if not os.path.exists(mp4):
            subprocess.run([YTDLP, "-f", "worst[ext=mp4]/worst", "-q", "--no-warnings", "-o", mp4, url], env=ENV)
        if os.path.exists(mp4):
            r = subprocess.run([FF, "-hide_banner", "-i", mp4, "-vf", "select='gt(scene,0.3)',showinfo", "-an", "-f", "null", "-"],
                               capture_output=True, text=True, encoding="utf-8", errors="replace")
            v["cuts"] = r.stderr.count("pts_time")
            subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-y", "-i", mp4, "-vf",
                            "fps=1/6,scale=180:-1,tile=8x4", "-frames:v", "1",
                            os.path.join(want_frames, v["id"] + ".sheet.jpg")])
    return v


def age_days(ts):
    return max(0.1, (NOW - ts) / 86400) if ts else 0


def main():
    for s in (sys.stdout, sys.stderr):  # Windows console is cp1252; titles carry emoji
        try: s.reconfigure(encoding="utf-8", errors="replace")
        except Exception: pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--channels", nargs="*")
    ap.add_argument("--videos", nargs="*")
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--transcript", action="store_true")
    ap.add_argument("--frames")
    ap.add_argument("--topics")
    ap.add_argument("--flow", default="crime", help="config/flows/<flow>.json supplies default channels + topic words")
    ap.add_argument("--json")
    a = ap.parse_args()
    topics = [t.strip() for t in (a.topics.split(",") if a.topics else []) if t.strip()] + TOPICS
    chans = a.channels if a.channels is not None else ([] if a.videos else FLOW.get("competitors_tiktok", []))
    dump = {"channels": [], "videos": []}

    allrows = []
    for h in chans:
        rows = channel(h, a.n)
        allrows += rows
        if not rows:
            continue
        med = statistics.median(r["views"] for r in rows)
        print(f"\n== {h}  {len(rows)} videos  median {fmt(med)}  max {fmt(max(r['views'] for r in rows))}")
        for r in sorted(rows, key=lambda r: -r["views"])[:12]:
            ad = age_days(r["ts"])
            print(f"  {fmt(r['views']):>6} | {fmt(int(r['views']/ad)) if ad else '?':>6}/d | {ad:4.1f}d | {r['dur']:>3}s | {r['title'][:70]}")
        dump["channels"] += rows

    if allrows and topics:
        print("\n== TOPICS in titles (all scanned channels)  topic | videos | total | median | best")
        stats = []
        for t in topics:
            hit = [r["views"] for r in allrows if re.search(r"\b" + re.escape(t) + r"\b", r["title"], re.I)]
            if hit:
                stats.append((t, len(hit), sum(hit), statistics.median(hit), max(hit)))
        nth = [r["views"] for r in allrows if re.search(r"\b\d{1,2}(st|nd|rd|th)\b", r["title"], re.I)]
        if nth:   # numbered Games ('What happened in the 31st Hunger Games?') = its own format
            stats.append(("<Nth> Games (any)", len(nth), sum(nth), statistics.median(nth), max(nth)))
        for t, c, s, m, b in sorted(stats, key=lambda x: -x[3]):
            print(f"  {t:<22} {c:>3} | {fmt(s):>6} | {fmt(int(m)):>6} | {fmt(b):>6}")
        un = [r for r in allrows if not any(re.search(r"\b" + re.escape(t) + r"\b", r["title"], re.I) for t in topics)]
        if un:
            print("  (titles with no topic word, top 5 by views - read them for new names):")
            for r in sorted(un, key=lambda r: -r["views"])[:5]:
                print(f"    {fmt(r['views']):>6} {r['ch']} | {r['title'][:80]}")

    for url in a.videos or []:
        v = video(url, a.frames)
        dump["videos"].append(v)
        w = len(v["text"].split())
        vv = max(1, v["views"])
        sent = re.split(r"(?<=[.!?])\s+", v["text"])
        print(f"\n== {v['ch']} {fmt(v['views'])} views | {age_days(v['ts']):.1f}d | {v['dur']}s | likes {100*v['likes']/vv:.1f}% "
              f"saves {100*v['saves']/vv:.2f}% shares {100*v['shares']/vv:.2f}% comments {100*v['comments']/vv:.3f}% | "
              f"{w} words {w/max(1, v['dur']):.2f} w/s" + (f" | cuts {v['cuts']} (1/{v['dur']/max(1, v['cuts']):.1f}s)" if "cuts" in v else ""))
        print(f"   title: {v['title']}")
        print(f"   hook : {' '.join(sent[:2])[:300]}")
        print(f"   end  : {' '.join(sent[-2:])[:300]}")
        if a.transcript:
            print(f"   text : {v['text']}")
    if a.json:
        save_json(a.json, dump)


if __name__ == "__main__":
    main()
