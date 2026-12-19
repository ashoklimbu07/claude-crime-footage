"""Compact, token-cheap summary of a CapCut draft. NEVER read draft_content.json directly - use this.

    python tools/capcut/inspect_draft.py <draft-name>            # one line per clip
    python tools/capcut/inspect_draft.py <draft-name> --list     # list all drafts (newest first)
    python tools/capcut/inspect_draft.py <draft-name> --diff     # what you changed in CapCut vs our last build
    python tools/capcut/inspect_draft.py --latest                # the user's LAST finished edit (newest draft) = the style to copy
    rows show time, scale, pos, opacity (op=), volume, keyframes, transition name + length, animations.
    Filters are HIDDEN (user grades by hand, 2026-12-15); --filters shows them.
"""
import os, sys, re, json, glob, argparse
sys.path.insert(0, os.path.dirname(__file__))
from common import find_draft, timeline_files, load_json, draft_roots, p, US


def summarize(d, filters=False):
    idx = {}
    for k, v in d["materials"].items():
        if isinstance(v, list):
            for o in v:
                if isinstance(o, dict) and "id" in o:
                    idx[o["id"]] = (k, o)
    rows = []
    for ti, t in enumerate(d["tracks"]):
        for s in t["segments"]:
            k, m = idx.get(s["material_id"], ("?", {}))
            tt = s["target_timerange"]
            if k == "texts":
                try:
                    label = "'" + json.loads(m["content"])["text"][:40] + "'"
                except Exception:
                    label = "text"
            else:
                label = os.path.basename(m.get("path", "") or m.get("name", "")) or m.get("name", k)
            extras = []
            for r in s.get("extra_material_refs", []):
                ek, eo = idx.get(r, (None, {}))
                if ek == "transitions":
                    extras.append(f"→{eo.get('name')}" + (f" {eo['duration']/US:.2f}s" if eo.get("duration") else ""))
                elif ek == "material_animations":
                    extras += [f"{a['type']}:{a['name']}" for a in eo.get("animations", [])]
                elif ek == "effects" and filters:
                    extras.append(f"filter:{eo.get('name')}")
            kfs = sorted({k["property_type"].replace("KFType", "") for k in s.get("common_keyframes") or []})
            c = s.get("clip") or {}
            pos = c.get("transform", {})
            rows.append(f"T{ti}.{t['type'][:5]} {tt['start']/US:6.2f}+{tt['duration']/US:5.2f}s {label}"
                        + (f" sc={c.get('scale',{}).get('x',1):.2f}" if c else "")
                        + (f" pos=({pos.get('x',0):.2f},{pos.get('y',0):.2f})" if pos and (pos.get('x') or pos.get('y')) else "")
                        + (f" op={c.get('alpha'):.2f}" if c and c.get("alpha", 1) < 0.995 else "")
                        + (f" vol={s.get('volume'):.2f}" if t["type"] in ("audio",) else "")
                        + (f" kf={','.join(kfs)}" if kfs else "")
                        + (f" [{' '.join(extras)}]" if extras else ""))
    head = (f"{d.get('canvas_config',{}).get('width')}x{d.get('canvas_config',{}).get('height')} "
            f"@{d.get('fps')} | {d.get('duration',0)/US:.2f}s | {len(d['tracks'])} tracks | CapCut fmt {d.get('new_version')}")
    return head, rows


_ROW = re.compile(r"^(T\d+\.\w+)\s+([\d.]+)\+\s*([\d.]+)s (.*)$")


def diff_rows(old, new, tol=0.05):
    """(removed, added) rows, ignoring time shifts <= tol s (CapCut snaps clips to whole frames on open)."""
    def parse(r):
        m = _ROW.match(r)
        return (m.group(1), m.group(4), float(m.group(2)), float(m.group(3))) if m else (r, "", 0.0, 0.0)
    left = [parse(r) for r in new]
    used, removed = set(), []
    for r in old:
        a = parse(r)
        hit = next((i for i, b in enumerate(left) if i not in used and b[:2] == a[:2]
                    and abs(b[2] - a[2]) <= tol and abs(b[3] - a[3]) <= tol), None)
        if hit is None:
            removed.append(r)
        else:
            used.add(hit)
    return removed, [r for i, r in enumerate(new) if i not in used]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("draft", nargs="?")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--diff", action="store_true")
    ap.add_argument("--latest", action="store_true", help="inspect the newest draft (the user's last finished edit)")
    ap.add_argument("--filters", action="store_true", help="also show filters (hidden by default)")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    items = []
    for r in draft_roots():
        for f in glob.glob(os.path.join(r, "*", "draft_content.json")):
            items.append((os.path.getmtime(f), os.path.basename(os.path.dirname(f))))
    if a.latest and items:
        a.draft = max(items)[1]
        print(f"latest draft (user's last edit): {a.draft}")
    if a.list or not a.draft:
        for _, n in sorted(items, reverse=True)[:30]:
            print(n)
        return
    dd = find_draft(a.draft)
    head, rows = summarize(load_json(timeline_files(dd)[0]), a.filters)
    if a.diff:
        name = os.path.basename(dd)   # last build lives next to the plan: projects/<slug>/work/capcut/ (or old layout)
        cands = [p("projects", name, "work", "capcut", "last_built.json"), p("projects", name, "last_built.json")]
        cands += glob.glob(p("projects", "*", "work", "capcut", "last_built.json"))
        state = None
        for c in cands:
            st = load_json(c) if os.path.exists(c) else None
            if st and (c in cands[:2] or name.lower() in c.lower()):
                state = st
                break
        if not state:
            sys.exit("no last_built.json yet - build first")
        _, old = summarize(state, a.filters)
        gone, added = diff_rows(old, rows)
        if not gone and not added:
            print("no edits (frame-snap shifts <= 0.05 s ignored)")
        print("REMOVED/CHANGED by you:"); [print("  -", r) for r in gone]
        print("ADDED/CHANGED by you:"); [print("  +", r) for r in added]
        return
    print(head)
    for r in rows:
        print(r)


if __name__ == "__main__":
    main()
