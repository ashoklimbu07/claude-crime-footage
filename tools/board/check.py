"""Check an edit file against the voice and the house rules, without rendering (2 s).

    .venv-media/Scripts/python tools/board/check.py <slug>      exit 0 = PASS
Finds: phrases not spoken / spoken twice, unknown items or marks, missing media or sounds, long static stretches,
clips that overlap, too many sounds, text on screen too short to read, items never looked at.
"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from timing import ROOT, Times, load_edit, norm, real_lines, voscript  # noqa: E402


def check(slug):
    bad, warn = [], []
    e, T = load_edit(slug), Times(slug)
    flow = json.loads((ROOT / "config" / "flows" / "crime.json").read_text(encoding="utf-8"))
    items, src, rl = e["ITEMS"], voscript.source(slug), real_lines(slug)

    def t(x, where):
        try:
            return T(x)
        except SystemExit as err:
            bad.append(f"{where}: {err}")
            return None
    for k, it in items.items():
        if "on" in it:
            t(it["on"], f"ITEMS {k}")
        if it.get("video") and "at" in it["video"]:
            t(it["video"]["at"], f"ITEMS {k} video")
        for on, _ in it.get("states", []):
            t(on, f"ITEMS {k} state")
    for i, m in enumerate(e.get("MARKS", [])):
        a = t(m["on"], f"MARKS[{i}] {m['kind']}")
        if m["item"] not in items:
            bad.append(f"MARKS[{i}]: no item '{m['item']}'")
        elif a is not None and "on" in items[m["item"]] and a < T(items[m["item"]]["on"]):
            bad.append(f"MARKS[{i}] drawn before its item '{m['item']}' is on the desk")
    for i, p in enumerate(e.get("PINS", [])):
        t(p.get("on", 0), f"PINS[{i}]")
    for i, s in enumerate(e.get("STRINGS", [])):
        t(s["on"], f"STRINGS[{i}]")
    cams, seen = [], set()
    for i, c in enumerate(e["CAMERA"]):
        a = t(c["on"], f"CAMERA[{i}]")
        if "item" in c and c["item"] not in items:
            bad.append(f"CAMERA[{i}]: no item '{c['item']}'")
            continue
        seen |= set(c.get("hero", [])) | {c.get("item")}
        if a is not None:
            if "item" in c and "on" in items[c["item"]] and a + c.get("dur", 1.2) < T(items[c["item"]]["on"]):
                bad.append(f"CAMERA[{i}] arrives at '{c['item']}' before it lands on the desk")
            if cams and a <= cams[-1]:
                bad.append(f"CAMERA[{i}] is out of time order")
            cams.append(a)
    spans = []
    for i, c in enumerate(e.get("CLIPS", [])):
        a, b = t(c["on"], f"CLIPS[{i}] on"), t(c["until"], f"CLIPS[{i}] until")
        seen.add(c.get("item"))
        if a is None or b is None:
            continue
        if b - a < 0.8:
            bad.append(f"CLIPS[{i}] lasts only {b - a:.1f}s")
        if b - a > 8:
            warn.append(f"CLIPS[{i}] runs {b - a:.1f}s without a change")
        if src and c["src"] == src["video"] and b - a > flow["source"]["max_clip_s"]:
            bad.append(f"CLIPS[{i}] shows {b - a:.1f}s of the source video in one go, max {flow['source']['max_clip_s']}s")
        if not c.get("credit"):
            bad.append(f"CLIPS[{i}] has no credit")
        spans.append((a, b, i))
    for r in rl:
        if not any(c.get("real") == r["n"] for c in e.get("CLIPS", [])):
            warn.append(f"REAL line {r['n']} ({r['speaker']}, {r['start']:.1f}s) has no CLIPS real={r['n']}: right for a 911 call over the desk, wrong for a face we can show")
    spans.sort()
    for (a, b, i), (c, d, j) in zip(spans, spans[1:]):
        if c < b - 0.02:
            bad.append(f"CLIPS[{i}] and CLIPS[{j}] overlap")
    end = t(e.get("END", "END +1.2"), "END")
    if end is not None and end < T.end - 0.05:
        bad.append(f"END is {end:.1f}s but the voice runs to {T.end:.1f}s")
    ev = sorted(cams + [x for s in spans for x in s[:2]] + ([end] if end else []))
    hold = flow["look"]["max_board_hold_s"]
    for a, b in zip(ev, ev[1:]):
        if b - a > hold and not any(s[0] - 0.1 <= a and b <= s[1] + 0.1 for s in spans):
            warn.append(f"same framing {a:.1f}-{b:.1f}s ({b - a:.1f}s): add a move")
    for k in items:
        if k not in seen:
            warn.append(f"item '{k}' is never the hero")
    styles = json.loads((ROOT / "config" / "styles.json").read_text(encoding="utf-8"))
    for i, x in enumerate(e.get("TEXTS", [])):
        a, b = t(x["on"], f"TEXTS[{i}] on"), t(x["until"], f"TEXTS[{i}] until")
        if x["style"] not in styles:
            bad.append(f"TEXTS[{i}]: unknown style {x['style']}")
        if a is not None and b is not None and b - a < max(0.8, 0.28 * len(x["text"].split())):
            bad.append(f"TEXTS[{i}] '{x['text']}' shows only {b - a:.1f}s")
    spoken = " ".join(T.n)
    for h in e.get("HL", []):
        if " ".join(norm(w) for w in h.split()) not in spoken:
            warn.append(f"HL '{h}' is not spoken")
    use = {}
    for i, s in enumerate(e.get("SFX", [])):
        t(s["on"], f"SFX[{i}]")
        use[s["file"]] = use.get(s["file"], 0) + 1
        if not (ROOT / "library" / "sfx" / s["file"]).exists():
            bad.append(f"SFX[{i}]: no file library/sfx/{s['file']}")
    if len(e.get("SFX", [])) > flow["sound"]["max_sfx"]:
        bad.append(f"{len(e['SFX'])} sounds, max {flow['sound']['max_sfx']}")
    for f, n in use.items():
        if n > flow["sound"]["max_repeat"]:
            bad.append(f"{f} used {n}x, max {flow['sound']['max_repeat']}")
    if e.get("MUSIC") and not (ROOT / "library" / "sfx" / e["MUSIC"]["file"]).exists():
        bad.append("MUSIC file missing")
    return bad, warn


if __name__ == "__main__":
    b, w = check(sys.argv[1])
    print("\n".join([f"FAIL {x}" for x in b] + [f"WARN {x}" for x in w]) or "clean")
    print("PASS" if not b else f"{len(b)} FAIL")
    sys.exit(bool(b))
