"""Competitor scan on YouTube (incl. Shorts) via yt-dlp - free, no API key. Prints a compact table only.

    python tools/research/competitors.py "jeff the killer" "slender man origin" [--n 15] [--shorts] [--details 5]
    python tools/research/competitors.py --channel @SomeHorrorChannel [--n 20]      # a competitor's recent shorts

--shorts   : only videos under 4 min (YouTube's short filter)
--details K: also fetch upload date + likes for the top K by views (slower, ~2 s each)
Results are cached for 24 h in research/cache/ (re-running the same query costs nothing).
Per query it prints: total views of top results, median, how many >1M, and top rows (views | len | channel | title).
TikTok: tools/research/tiktok_scan.py (channels + single videos via yt-dlp).
"""
import os, sys, json, subprocess, argparse, statistics, hashlib, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "capcut"))
from common import p, load_json, save_json

YTDLP = p(".venv", "Scripts", "yt-dlp.exe") if os.name == "nt" else "yt-dlp"
SHORT_FILTER = "EgIYAQ%253D%253D"  # 'Under 4 minutes'


def run(url, n, flat=True):
    key = hashlib.sha1(f"{url}|{n}|{flat}".encode()).hexdigest()[:16]
    cache = p("research", "cache", key + ".json")
    c = load_json(cache)
    if c and time.time() - c["t"] < 86400:
        return c["rows"]
    args = [YTDLP, url, "--print", "%(view_count)s\t%(duration)s\t%(channel)s\t%(title)s\t%(id)s\t%(upload_date)s\t%(like_count)s",
            "--playlist-end", str(n), "--no-warnings", "--ignore-errors"]
    if flat:
        args.insert(2, "--flat-playlist")
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")   # Windows pipes default to cp1252
    out = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env).stdout
    rows = []
    for line in out.splitlines():
        f = line.split("\t")
        if len(f) < 7:
            continue
        num = lambda x: int(float(x)) if x not in ("NA", "None", "") else None
        rows.append({"views": num(f[0]), "dur": num(f[1]), "channel": f[2], "title": f[3], "id": f[4],
                     "date": None if f[5] in ("NA", "") else f[5], "likes": num(f[6])})
    if any(r["views"] for r in rows):   # don't cache empty/blocked results
        save_json(cache, {"t": time.time(), "rows": rows}, compact=True)
    return rows


def fmt(n):
    if n is None:
        return "?"
    return f"{n/1e6:.1f}M" if n >= 1e6 else f"{n/1e3:.0f}K" if n >= 1e3 else str(n)


def show(label, rows, details):
    v = [r["views"] for r in rows if r["views"]]
    print(f"\n## {label}  (n={len(rows)}, total {fmt(sum(v))}, median {fmt(int(statistics.median(v)) if v else 0)}, "
          f">1M: {sum(x >= 1e6 for x in v)})")
    rows = sorted(rows, key=lambda r: r["views"] or 0, reverse=True)
    for i, r in enumerate(rows):
        extra = ""
        if i < details:
            d = run(f"https://www.youtube.com/watch?v={r['id']}", 1, flat=False)
            if d:
                r.update(date=d[0]["date"], likes=d[0]["likes"])
                extra = f" | {r['date']} | {fmt(r['likes'])} likes"
        print(f"{fmt(r['views']):>6} | {(r['dur'] or 0)//60}:{(r['dur'] or 0)%60:02d} | {r['channel'][:22]} | {r['title'][:70]}{extra}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("queries", nargs="*")
    ap.add_argument("--n", type=int, default=15)
    ap.add_argument("--shorts", action="store_true")
    ap.add_argument("--details", type=int, default=0)
    ap.add_argument("--channel", action="append", default=[])
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    for q in a.queries:
        url = "https://www.youtube.com/results?search_query=" + q.replace(" ", "+")
        if a.shorts:
            url += "&sp=" + SHORT_FILTER
        show(f"search: {q}{' (shorts)' if a.shorts else ''}", run(url, a.n), a.details)
    for ch in a.channel:
        h = ch if ch.startswith("http") else f"https://www.youtube.com/{ch}/shorts"
        show(f"channel: {ch}", run(h, a.n), a.details)


if __name__ == "__main__":
    main()
