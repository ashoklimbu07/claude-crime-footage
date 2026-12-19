"""Edit file loader + spoken-phrase times (shared by the desk renderer, the checker and the CapCut builder).

Edit file = scripts/<slug>.edit.py (see agent/FORMAT.md). A time is seconds, or a phrase of the voiceover:
  "every single frame"     the moment the phrase starts        "frame>"        the moment it ends
  "fence +0.4" / "-0.2"    shifted                             "her car #2"    the 2nd time it is said
"""
import hashlib, json, re, runpy
from pathlib import Path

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


def load_edit(slug):
    f = ROOT / "scripts" / f"{slug}.edit.py"
    if not f.exists():
        raise SystemExit(f"missing scripts/{slug}.edit.py")
    e = {k: v for k, v in runpy.run_path(str(f)).items() if k.isupper()}
    media = ROOT / "projects" / slug / "raw-assets" / "media"
    for d in list(e.get("ITEMS", {}).values()) + e.get("CLIPS", []) + [p for c in e.get("CLIPS", []) for p in c.get("panels", [])]:
        if d.get("src"):
            d["src"] = str(media / d["src"])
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
