"""Search data + checker for the TikTok post description (caption-tiktok-crime). Free, stdlib only, no API key.

    python tools/research/caption.py suggest "jennifer kesse" "orlando missing woman"   what people type (TikTok, YouTube, Google)
    python tools/research/caption.py tags jenniferkesse coldcase truecrime              total views + videos per hashtag
    python tools/research/caption.py check <slug>       checks scripts/<slug>.caption.txt against scripts/<slug>.md
The TikTok endpoints are unofficial: "no data" = carry on with the other sources, never invent a number.
"""
import json, os, re, sys, urllib.parse, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "capcut"))
from common import p

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
MAX_TAGS, MAX_CHARS, MIN_CHARS, NAME_WITHIN = 5, 400, 120, 80   # TikTok's limit; ours; ours; feed shows only the start
HYPE = r"shocking|horrific|horrifying|chilling|terrifying|insane|you won'?t believe|wait for it|must[- ]see|follow for|like and"
TAG = r"#(\w+)"


def get(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=15) as r:
            return json.loads(r.read().decode("utf-8", "replace"))
    except Exception:
        return None


def suggest(phrases):
    for ph in phrases:
        q = urllib.parse.quote(ph)
        tt = get(f"https://www.tiktok.com/api/search/general/preview/?aid=1988&keyword={q}") or {}
        g = "https://suggestqueries.google.com/complete/search?client=firefox&hl=en&gl=us&q=" + q
        rows = {"TikTok": [s.get("content", "") for s in tt.get("sug_list") or []],
                "YouTube": (get(g + "&ds=yt") or [0, []])[1], "Google": (get(g) or [0, []])[1]}
        print(f"## {ph}")
        for k, v in rows.items():
            print(f"{k:8}", " | ".join(v[:10]) or "no data")


def tags(names):
    out = []
    for n in names:
        n = n.lstrip("#").lower()
        d = get("https://www.tiktok.com/api/challenge/detail/?aid=1988&challengeName=" + urllib.parse.quote(n)) or {}
        s = (d.get("challengeInfo") or {}).get("statsV2") or {}
        out.append((int(s.get("viewCount") or 0), int(s.get("videoCount") or 0), n))
    for views, videos, n in sorted(out, reverse=True):
        print(f"#{n:24} {views:>16,} views {videos:>11,} videos" if views else f"#{n:24} no data")


def check(slug):
    src, cap = p("scripts", slug + ".md"), p("scripts", slug + ".caption.txt")
    for f in (src, cap):
        if not os.path.exists(f):
            sys.exit(f"FAIL missing {os.path.relpath(f, p())}")
    script = re.sub(r"https?://\S+", "", open(src, encoding="utf-8-sig").read())
    text = open(cap, encoding="utf-8-sig").read().strip()
    found, body = re.findall(TAG, text), re.sub(TAG, "", text).strip()
    fails = []
    if len(found) != MAX_TAGS:
        fails.append(f"{len(found)} hashtags, need exactly {MAX_TAGS}")
    if len({t.lower() for t in found}) != len(found):
        fails.append("a hashtag is used twice")
    if re.search(r"#\w+\s+[^#\s]", text):
        fails.append("hashtags must be the last line, after all the text")
    if not MIN_CHARS <= len(text) <= MAX_CHARS:
        fails.append(f"{len(text)} characters, need {MIN_CHARS}-{MAX_CHARS}")
    if re.search(r"https?://|www\.", text):
        fails.append("links do not work in a caption: remove")
    if re.search(r"[—–]", text):
        fails.append("long dash: use a full stop or comma")
    if re.search(HYPE, body, re.I):
        fails.append(f"hype or begging words: {re.search(HYPE, body, re.I).group(0)!r}")
    low = script.lower()
    for n in sorted(set(re.findall(r"\d[\d,.]*\d|\d", re.sub(r"\bpart \d\b", "", body, flags=re.I)))):
        if not re.search(rf"(?<!\d){re.escape(n)}(?!\d)", script):
            fails.append(f"number not in the script file: {n}")
    opener = r"\b(?:In|On|At|The|A|An|But|And|Then|When|Who|Why|How|What|Where|After|Before|Police|Part|Detective|Her|His|Their) (?=[A-Z])"
    names = set(re.findall(r"\b[A-Z][a-z]+(?: [A-Z][a-z]+)+", re.sub(opener, "", body)))
    for n in sorted(names):
        if n.lower() not in low:
            fails.append(f"name not in the script file: {n!r} (only people and places the script names)")
    if names and not any(n.lower() in body[:NAME_WITHIN].lower() for n in names if n.lower() in low):
        fails.append(f"no full name or place in the first {NAME_WITHIN} characters")
    print("\n".join("FAIL " + f for f in fails) or f"PASS {len(text)} characters, {len(found)} hashtags")
    sys.exit(bool(fails))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    cmds = {"suggest": suggest, "tags": tags, "check": lambda a: check(a[0])}
    if len(sys.argv) < 3 or sys.argv[1] not in cmds:
        sys.exit(__doc__)
    cmds[sys.argv[1]](sys.argv[2:])
