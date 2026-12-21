"""Edit file loader + spoken-phrase times (shared by the desk renderer, the checker and the CapCut builder).

Edit file = scripts/<slug>.edit.py (see agent/FORMAT.md). A time is seconds, or a phrase of the voiceover:
  "every single frame"     the moment the phrase starts        "frame>"        the moment it ends
  "fence +0.4" / "-0.2"    shifted                             "her car #2"    the 2nd time it is said
"""
import hashlib, json, re, runpy, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "voice"))
import voscript   # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


def norm(w):
    return re.sub(r"[^a-z0-9]", "", w.lower())


class Times:
    def __init__(self, slug):
        f = ROOT / "projects" / slug / "work" / "words.json"
        if not f.exists():
            raise SystemExit(f"missing {f.relative_to(ROOT)} - run tools/voice/words.py {slug}")
        self.words = json.loads(f.read_text(encoding="utf-8"))
        self.n = [norm(w["w"]) for w in self.words]
        self.end = self.words[-1]["e"]

    def __call__(self, x):
        if isinstance(x, (int, float)):
            return float(x)
        s, shift, nth = x.strip(), 0.0, 0
        m = re.search(r"\s([+-]\d*\.?\d+)$", s)
        if m:
            shift, s = float(m[1]), s[:m.start()].strip()
        m = re.search(r"\s#(\d+)$", s)
        if m:
            nth, s = int(m[1]), s[:m.start()].strip()
        if s == "END":
            return self.end + shift
        at_end = s.endswith(">")
        t = [norm(w) for w in s.rstrip(">").split() if norm(w)]
        hits = [i for i in range(len(self.n) - len(t) + 1) if self.n[i:i + len(t)] == t]
        if len(hits) < max(1, nth):
            raise SystemExit(f"phrase not spoken: '{x}'")
        if len(hits) > 1 and not nth:                        # 2026-12-19: "to>" ended a video at 22 s instead of 82 s
            raise SystemExit(f"phrase '{x}' is spoken {len(hits)} times - add words or ' #n'")
        i = hits[max(1, nth) - 1]
        return (self.words[i + len(t) - 1]["e"] if at_end else self.words[i]["s"]) + shift


def real_lines(slug):
    """The REAL lines as they sit in the finished voice: [{n, in, out, file, text, speaker, start, end}]"""
    f = ROOT / "projects" / slug / "work" / "voice_lines.json"
    return [dict(x["real"], **{k: x[k] for k in ("text", "speaker", "start", "end")}) for x in json.loads(f.read_text(encoding="utf-8")) if x.get("real")] if f.exists() else []


def expand_source(slug, e):
    """CLIPS real=n -> picture of the n-th REAL line, in sync with its voice (pad=[before, after] seconds more picture). src="SOURCE" -> the source video."""
    src, rl = voscript.source(slug), real_lines(slug)
    rows = ROOT / "projects" / slug / "raw-assets" / "media" / "media.json"
    for i, c in enumerate(e.get("CLIPS", [])):
        if "real" in c:
            r = next((r for r in rl if r["n"] == c["real"]), None)
            if not r or not src:
                raise SystemExit(f"CLIPS[{i}]: there is no REAL line {c['real']} (the voice has {len(rl)})")
            a, b = c.get("pad", (0, 0))
            t0 = 0.0
            if c.get("src", "SOURCE") != "SOURCE":           # a blurred copy starts at its own second of the source
                row = next((x for x in json.loads(rows.read_text(encoding="utf-8")) if x["file"] == c["src"]), {})
                if "from" not in row:
                    raise SystemExit(f"CLIPS[{i}]: {c['src']} is not a piece of the source video (source.py blur), so it can't be in sync")
                t0 = row["from"]
            c.update({"src": c.get("src", "SOURCE"), "on": r["start"] - a, "until": r["end"] + b, "in": r["in"] - a - t0, "speed": 1.0})
            if c["in"] < -0.01:
                raise SystemExit(f"CLIPS[{i}]: {c['src']} starts too late for REAL line {c['real']}")
        if src and (c.get("src") == "SOURCE" or "real" in c):
            c.setdefault("credit", src["credit"])


def load_edit(slug):
    f = ROOT / "scripts" / f"{slug}.edit.py"
    if not f.exists():
        raise SystemExit(f"missing scripts/{slug}.edit.py")
    e = {k: v for k, v in runpy.run_path(str(f)).items() if k.isupper()}
    media = ROOT / "projects" / slug / "raw-assets" / "media"
    expand_source(slug, e)
    for d in list(e.get("ITEMS", {}).values()) + e.get("CLIPS", []) + [p for c in e.get("CLIPS", []) for p in c.get("panels", [])]:
        if d.get("src") == "SOURCE":
            s = voscript.source(slug)
            if not s:
                raise SystemExit("src=\"SOURCE\" but there is no source video: tools/media/source.py init")
            if d.get("kind") and not d.get("video"):
                raise SystemExit("an item with src=\"SOURCE\" needs video={..}; for a still use source.py frame")
            d["src"] = s["video"]
        elif d.get("src"):
            d["src"] = str(media / d["src"])
        if d.get("src"):
            if not Path(d["src"]).exists():
                raise SystemExit(f"missing media: {d['src']}")
    return e


def visual_hash(slug, render=False):
    """Fingerprint of everything you SEE (sounds and highlight words are free to change after the user's OK).
    render=True: only what is baked into the rendered shots (texts are added later by the CapCut builder)."""
    e = load_edit(slug)
    keep = {k: e.get(k) for k in ("ITEMS", "MARKS", "PINS", "STRINGS", "CAMERA", "CLIPS", "END") + (() if render else ("TEXTS", "TITLE", "END_CARD"))}
    own = ROOT / "scripts" / f"{slug}_scenes.py"
    return hashlib.sha1((json.dumps(keep, sort_keys=True, default=str) + (own.read_text(encoding="utf-8") if own.exists() else "")).encode()).hexdigest()[:12]
