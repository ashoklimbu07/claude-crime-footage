"""Learn CapCut's draft format and your effect library from your own drafts.

Run again whenever CapCut updates or you use new effects/animations/transitions/fonts:
    python tools/capcut/harvest.py

Writes:
  library/capcut/prototypes.json  - one real example of each object the builder needs (newest CapCut version wins)
  library/capcut/effects.json     - every animation / transition / effect / font you've used, by name
  library/capcut/effects_index.md - short human/agent-readable name list (read THIS, not effects.json)
"""
import os, sys, glob, json, collections
sys.path.insert(0, os.path.dirname(__file__))
from common import draft_roots, p, save_json

SEG_KINDS = ("photo", "video", "audio", "text")


def ver(d):
    try:
        return tuple(int(x) for x in d.get("new_version", "0").split("."))
    except Exception:
        return (0,)


def main():
    drafts = []
    for r in draft_roots():
        for f in glob.glob(os.path.join(r, "*", "draft_content.json")):
            try:
                with open(f, encoding="utf-8") as fh:
                    drafts.append((f, json.load(fh)))
            except Exception:
                pass
    drafts.sort(key=lambda x: ver(x[1]), reverse=True)  # newest format first
    print(f"scanned {len(drafts)} drafts; newest format {drafts[0][1].get('new_version') if drafts else '-'}")

    protos = {"source_version": drafts[0][1].get("new_version") if drafts else None,
              "segments": {}, "materials": {}, "extras": {}, "track": None, "transition": None}
    lib = collections.defaultdict(dict)   # category -> name -> object
    uses = collections.Counter()

    for f, d in drafts:
        idx = {}
        for k, v in d.get("materials", {}).items():
            if isinstance(v, list):
                for o in v:
                    if isinstance(o, dict) and "id" in o:
                        idx[o["id"]] = (k, o)
        for t in d.get("tracks", []):
            if protos["track"] is None:
                protos["track"] = {k: v for k, v in t.items() if k != "segments"}
            for s in t.get("segments", []):
                k, m = idx.get(s.get("material_id"), (None, None))
                if not m:
                    continue
                kind = m.get("type") if k == "videos" else {"audios": "audio", "texts": "text"}.get(k)
                if kind == "text" and m.get("type") != "text":
                    kind = None
                if kind in SEG_KINDS and kind not in protos["segments"]:
                    seg = json.loads(json.dumps(s))
                    seg["common_keyframes"] = []
                    protos["segments"][kind] = seg
                    protos["materials"][kind] = m
                for r in s.get("extra_material_refs", []):
                    ek, eo = idx.get(r, (None, None))
                    if ek and ek not in protos["extras"] and ek not in ("material_animations", "transitions"):
                        protos["extras"][ek] = eo
                    if ek == "material_animations" and "material_animations" not in protos["extras"]:
                        protos["extras"]["material_animations"] = dict(eo, animations=[])
        m = d.get("materials", {})
        for a in m.get("material_animations", []):
            for an in a.get("animations", []):
                cat = f"anim_{'text' if an.get('material_type') == 'sticker' else an.get('material_type')}_{an.get('type')}"
                lib[cat].setdefault(an["name"], an); uses[(cat, an["name"])] += 1
        for tr in m.get("transitions", []):
            if protos["transition"] is None:
                protos["transition"] = tr
            lib["transition"].setdefault(tr["name"], tr); uses[("transition", tr["name"])] += 1
        for e in m.get("video_effects", []):
            lib["video_effect"].setdefault(e.get("name", e.get("effect_id")), e); uses[("video_effect", e.get("name"))] += 1
        for e in m.get("effects", []):
            if e.get("type") == "filter":
                lib["filter"].setdefault(e.get("name"), e); uses[("filter", e.get("name"))] += 1
        for t in m.get("texts", []):
            for fnt in t.get("fonts") or []:
                lib["font"].setdefault(fnt.get("title"), fnt); uses[("font", fnt.get("title"))] += 1

    # mark whether CapCut still has each effect downloaded locally (offline-safe to use)
    out = {}
    for cat, items in lib.items():
        out[cat] = {}
        for name, o in sorted(items.items(), key=lambda kv: -uses[(cat, kv[0])]):
            o = dict(o)
            o["_uses"] = uses[(cat, name)]
            # cache layout: Cache/effect/<resource_id>/<hash>; the id folder existing is enough
            path = o.get("path") or ""
            o["_cached"] = bool(path) and (os.path.exists(path) or os.path.isdir(os.path.dirname(path)))
            out[cat][name] = o

    save_json(p("library", "capcut", "prototypes.json"), protos)
    save_json(p("library", "capcut", "effects.json"), out)
    lines = ["# CapCut effects you can use by name (auto-generated by harvest.py)",
             "Use these exact names in plan.json. `*` = downloaded locally (safest).", ""]
    for cat, items in sorted(out.items()):
        names = [f"{n}{'*' if o['_cached'] else ''}" for n, o in items.items()][:60]
        lines.append(f"**{cat}** ({len(items)}): " + ", ".join(names))
        lines.append("")
    with open(p("library", "capcut", "effects_index.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    print("prototypes:", sorted(protos["segments"]), "| extras:", len(protos["extras"]))
    print("library:", {k: len(v) for k, v in out.items()})


if __name__ == "__main__":
    main()
