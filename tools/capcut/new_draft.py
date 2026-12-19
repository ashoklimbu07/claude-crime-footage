"""Create a new, empty CapCut draft that shows up in CapCut's draft list (CapCut must be closed).

    python tools/capcut/new_draft.py <name> [--ratio 9:16|16:9|1:1] [--from <template-draft>] [--root <drafts-folder>]

How: copies the timeline skeleton of an existing draft (default: most recently edited one), empties every track,
material and keyframe, gives it fresh ids, writes it to <root>/<name>/ and registers it in CapCut's index
(root_meta_info.json, backed up to backups/capcut-index/ first). Nothing of the template is changed.
"""
import os, sys, json, time, shutil, argparse
sys.path.insert(0, os.path.dirname(__file__))
from common import p, load_json, draft_roots, find_draft, new_id, capcut_running, now_stamp, expand

INDEX = expand("%LOCALAPPDATA%/CapCut/User Data/Projects/com.lveditor.draft/root_meta_info.json")
SIZES = {"9:16": (1080, 1920), "16:9": (1920, 1080), "1:1": (1080, 1080), "4:5": (1080, 1350)}


def dump(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))


def empty(x):
    """Lists -> [], dicts of lists -> dict of []."""
    if isinstance(x, list):
        return []
    if isinstance(x, dict):
        return {k: empty(v) if isinstance(v, (list, dict)) else v for k, v in x.items()}
    return x


def newest_draft(root):
    ds = [os.path.join(root, d) for d in os.listdir(root) if os.path.isfile(os.path.join(root, d, "draft_content.json"))]
    return max(ds, key=lambda d: os.path.getmtime(os.path.join(d, "draft_content.json")))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("--ratio", default="9:16", choices=list(SIZES))
    ap.add_argument("--from", dest="tpl")
    ap.add_argument("--root")
    a = ap.parse_args()
    if capcut_running():
        raise SystemExit("Close CapCut first (it rewrites its draft list on exit).")
    root = os.path.normpath(a.root) if a.root else draft_roots()[0]
    dst = os.path.join(root, a.name)
    if os.path.exists(dst):
        raise SystemExit(f"Already exists: {dst}")
    tpl = find_draft(a.tpl) if a.tpl else newest_draft(root)
    content = load_json(os.path.join(tpl, "draft_content.json"))
    meta = load_json(os.path.join(tpl, "draft_meta_info.json"))

    tid, did = new_id(), new_id()
    now_us = int(time.time() * 1e6)
    W, H = SIZES[a.ratio]
    fwd = dst.replace("\\", "/")
    rootf = root.replace("\\", "/")

    c = {k: (empty(v) if k in ("tracks", "materials", "keyframes", "keyframe_graph_list", "relationships") else v)
         for k, v in content.items()}
    c.update(id=tid, name="", duration=0, create_time=0, update_time=0, path="", static_cover_image_path="")
    c["canvas_config"] = dict(content.get("canvas_config") or {}, ratio=a.ratio, width=W, height=H)

    m = dict(meta)
    m.update(draft_id=did, draft_name=a.name, draft_fold_path=fwd, draft_root_path=rootf, draft_cover="",
             draft_materials=[{"type": t, "value": []} for t in (0, 1, 2, 3, 6, 7, 8)],
             draft_materials_copied_info=[], draft_segment_extra_info=[], draft_timeline_materials_size_=0,
             tm_draft_create=now_us, tm_draft_modified=now_us, tm_duration=0, tm_draft_removed=0,
             draft_removable_storage_device=os.path.splitdrive(dst)[0])

    proj = {"config": {"color_space": -1, "hdr_vivid": False, "mixed_track_mode_on": False,
                       "render_index_track_mode_on": False, "use_float_render": False},
            "create_time": now_us, "id": new_id(), "main_timeline_id": tid,
            "timelines": [{"create_time": now_us, "id": tid, "is_marked_delete": False, "name": "Timeline 01",
                           "update_time": now_us}], "update_time": now_us, "version": 0}

    # write the draft folder
    for f in (os.path.join(dst, "draft_content.json"), os.path.join(dst, "Timelines", tid, "draft_content.json")):
        dump(f, c)
    dump(os.path.join(dst, "draft_meta_info.json"), m)
    dump(os.path.join(dst, "Timelines", "project.json"), proj)
    dump(os.path.join(dst, "draft_biz_config.json"), {"timeline_settings": {tid: {"linkage_enabled": False}}})
    dump(os.path.join(dst, "draft_virtual_store.json"), {"draft_materials": [], "draft_virtual_store": []})
    for f in ("draft_agency_config.json",):
        if os.path.exists(os.path.join(tpl, f)):
            shutil.copy2(os.path.join(tpl, f), os.path.join(dst, f))
    s = int(time.time())
    with open(os.path.join(dst, "draft_settings"), "w", encoding="utf-8") as fh:
        fh.write(f"[General]\ndraft_create_time={s}\ndraft_last_edit_time={s}\nreal_edit_seconds=0\n"
                 f"real_edit_keys=0\ncloud_last_modify_platform=windows\n")

    # register in CapCut's draft list
    if os.path.exists(INDEX):
        bdir = p("backups", "capcut-index")
        os.makedirs(bdir, exist_ok=True)
        shutil.copy2(INDEX, os.path.join(bdir, f"root_meta_info-{now_stamp()}.json"))
        idx = load_json(INDEX)
        store = idx.setdefault("all_draft_store", [])
        entry = dict(store[0]) if store else {}
        entry.update({k: m[k] for k in m if k in entry or not store})
        entry.update(draft_cover=fwd + "\\draft_cover.jpg", draft_json_file=fwd + "\\draft_content.json",
                     draft_timeline_materials_size=0, streaming_edit_draft_ready=True)
        store.insert(0, entry)
        idx["draft_ids"] = int(idx.get("draft_ids", 0)) + 1
        dump(INDEX, idx)
        reg = "registered in CapCut's draft list"
    else:
        reg = "CapCut index not found - CapCut should pick the folder up on next start"
    print(f"created '{a.name}' {W}x{H} at {dst} (skeleton from {os.path.basename(tpl)}); {reg}")


if __name__ == "__main__":
    main()
