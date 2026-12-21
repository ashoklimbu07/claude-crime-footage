"""Write a plan.json into an existing CapCut draft (timeline is regenerated from the plan).

    python tools/capcut/build.py <draft-name> [--plan projects/<draft>/plan.json] [--force] [--dry]

Safety: CapCut must be closed. Every write first backs up the draft's JSON to
projects/<draft>/backups/<timestamp>/. If the draft was edited in CapCut since our last build,
it refuses unless --force (so your manual edits are never silently overwritten).

Plan format: see agent/PLAN_FORMAT.md. Times are seconds; paths are relative to the plan file.
"""
import os, sys, json, copy, shutil, argparse, hashlib
sys.path.insert(0, os.path.dirname(__file__))
from common import (p, load_json, save_json, settings, find_draft, timeline_files, new_id, sec, US,
                    probe, now_stamp, capcut_running)

PHOTO_EXT = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".tif", ".tiff"}
EXTRAS = {
    "video": ["speeds", "placeholder_infos", "canvases", "sound_channel_mappings", "material_colors", "vocal_separations"],
    "audio": ["speeds", "placeholder_infos", "beats", "sound_channel_mappings", "vocal_separations"],
    "text": [],
}
MOTIONS = ["zoom_in", "pan_right", "zoom_out", "pan_left", "pan_up", "zoom_in", "pan_down"]


class Builder:
    def __init__(self, draft_dir, plan, plan_dir):
        self.cfg = settings()
        self.protos = load_json(p("library", "capcut", "prototypes.json"))
        self.lib = load_json(p("library", "capcut", "effects.json"), {})
        self.styles = load_json(p("config", "styles.json"), {})
        if not self.protos:
            raise SystemExit("Run tools/capcut/harvest.py first.")
        self.draft_dir, self.plan, self.plan_dir = draft_dir, plan, plan_dir
        self.d = load_json(timeline_files(draft_dir)[0])
        canvas = {**self.cfg["video"], **plan.get("canvas", {})}
        if plan.get("mode") == "merge" and not plan.get("canvas"):   # keep the user's draft size (e.g. 9:16)
            cc = self.d.get("canvas_config") or {}
            if cc.get("width"):
                canvas.update(width=cc["width"], height=cc["height"], fps=self.d.get("fps", 30))
        self.W, self.H, self.fps = canvas["width"], canvas["height"], canvas.get("fps", 30)
        self.warn = []
        self.motion_i = 0

    # ---------- helpers ----------
    def extra(self, key, **over):
        proto = self.protos["extras"].get(key)
        if proto is None:
            return None
        o = copy.deepcopy(proto)
        o.update(over)
        o["id"] = new_id()
        self.d["materials"].setdefault(key, []).append(o)
        return o["id"]

    def effect(self, cat, name):
        item = self.lib.get(cat, {}).get(name)
        if not item:
            self.warn.append(f"unknown {cat} '{name}' (see library/capcut/effects_index.md) - skipped")
            return None
        o = {k: v for k, v in item.items() if not k.startswith("_")}
        return copy.deepcopy(o)

    def anims(self, kind, seg_dur, spec):
        """kind: 'text' or 'video'. spec: dict with anim_in/anim_out/anim_loop (+ _dur)."""
        out = []
        for t in ("in", "out", "loop"):
            name = spec.get(f"anim_{t}")
            if not name:
                continue
            a = self.effect(f"anim_{kind}_{t}", name)
            if not a:
                continue
            dur = sec(spec.get(f"anim_{t}_dur", 0.5)) if t != "loop" else seg_dur
            dur = min(dur, seg_dur // 2 if t != "loop" else seg_dur)
            a["duration"] = dur
            a["start"] = 0 if t != "out" else seg_dur - dur
            out.append(a)
        if not out:
            return None
        return self.extra("material_animations", animations=out)

    def kf(self, prop, pairs):
        return {"id": new_id(), "material_id": "", "property_type": prop, "keyframe_list": [
            {"id": new_id(), "curveType": "Line", "time_offset": t, "left_control": {"x": 0.0, "y": 0.0},
             "right_control": {"x": 0.0, "y": 0.0}, "values": [float(v)], "string_value": "", "graphID": ""}
            for t, v in pairs]}

    KF_PROPS = {"scale": ("KFTypeScaleX", "KFTypeScaleY"), "x": ("KFTypePositionX",), "y": ("KFTypePositionY",),
                "alpha": ("KFTypeAlpha",), "rotation": ("KFTypeRotation",)}

    def kf_set(self, spec, dur):
        out = []
        for key, pairs in spec.items():
            pts = [(min(dur, sec(t)), v) for t, v in pairs]
            for prop in self.KF_PROPS.get(key, ()):
                out.append(self.kf(prop, pts))
        return out

    def motion(self, clip, base_scale, dur):
        m = clip.get("motion", self.cfg["defaults"]["photo_motion"])
        if m in (None, "none", False):
            return [], base_scale, 0, 0
        k = float(clip.get("strength", self.cfg["defaults"]["motion_strength"]))
        if m == "auto":
            m = MOTIONS[self.motion_i % len(MOTIONS)]
            self.motion_i += 1
        s0 = s1 = 1.0
        x0 = x1 = y0 = y1 = 0.0
        if isinstance(m, dict) and m.get("points"):
            # points: [[t_sec, scale_mult, x, y], ...]  (x,y absolute positions)
            pts = m["points"]
            frames = [self.kf("KFTypeScaleX", [(min(dur, sec(q[0])), base_scale * q[1]) for q in pts]),
                      self.kf("KFTypeScaleY", [(min(dur, sec(q[0])), base_scale * q[1]) for q in pts]),
                      self.kf("KFTypePositionX", [(min(dur, sec(q[0])), q[2]) for q in pts]),
                      self.kf("KFTypePositionY", [(min(dur, sec(q[0])), q[3]) for q in pts])]
            return frames, base_scale * pts[0][1], pts[0][2], pts[0][3]
        if isinstance(m, dict):
            s0, s1 = m.get("scale", [1, 1]); x0, x1 = m.get("x", [0, 0]); y0, y1 = m.get("y", [0, 0])
        elif m == "zoom_in":
            s0, s1 = 1.0, 1.0 + k
        elif m == "zoom_out":
            s0, s1 = 1.0 + k, 1.0
        elif m.startswith("pan_"):
            s0 = s1 = 1.0 + k * 1.5
            d = k / 2
            x0, x1, y0, y1 = {"pan_left": (d, -d, 0, 0), "pan_right": (-d, d, 0, 0),
                              "pan_up": (0, 0, -d, d), "pan_down": (0, 0, d, -d)}[m]
        else:
            self.warn.append(f"unknown motion '{m}'")
        frames = [self.kf("KFTypeScaleX", [(0, base_scale * s0), (dur, base_scale * s1)]),
                  self.kf("KFTypeScaleY", [(0, base_scale * s0), (dur, base_scale * s1)])]
        if x0 or x1:
            frames.append(self.kf("KFTypePositionX", [(0, x0), (dur, x1)]))
        if y0 or y1:
            frames.append(self.kf("KFTypePositionY", [(0, y0), (dur, y1)]))
        return frames, base_scale * s0, x0, y0

    def src(self, clip):
        path = clip["src"]
        if not os.path.isabs(path):
            path = os.path.join(self.plan_dir, path)
        path = os.path.abspath(path)
        if not os.path.exists(path):
            raise SystemExit(f"missing media: {path}")
        return path.replace("\\", "/")

    # ---------- segments ----------
    def video_seg(self, clip, start, track_idx, overlay, render_index):
        path = self.src(clip)
        is_photo = os.path.splitext(path)[1].lower() in PHOTO_EXT
        if is_photo:
            from PIL import Image
            with Image.open(path) as im:
                w, h = im.size
            mdur, has_audio = 10800000000, False
            dur = sec(clip.get("dur", 3))
        else:
            fd, w, h, has_audio = probe(path)
            mdur = sec(fd)
            dur = sec(clip["dur"]) if "dur" in clip else mdur - sec(clip.get("in", 0))
        kind = "photo" if is_photo else "video"
        mat = copy.deepcopy(self.protos["materials"][kind])
        mat.update(id=new_id(), type=kind, path=path, material_name=os.path.basename(path), duration=mdur,
                   width=w, height=h, has_audio=has_audio, category_name="local", category_id="",
                   material_id="", material_url="", local_material_id=new_id().lower(), media_path="")
        for k in ("aigc_type",):
            if k in mat:
                mat[k] = "none"
        self.d["materials"].setdefault("videos", []).append(mat)

        seg = copy.deepcopy(self.protos["segments"]["photo" if "photo" in self.protos["segments"] else "video"])
        # contain-fit is CapCut's scale 1.0; 'cover' fills the frame
        fit = clip.get("fit", self.cfg["defaults"]["fit"] if not overlay else "contain")
        rw, rh = self.W / w, self.H / h
        base = max(rw, rh) / min(rw, rh) if fit == "cover" else 1.0
        base *= float(clip.get("scale", 1.0))
        frames, s0, x0, y0 = self.motion(clip, base, dur) if is_photo or clip.get("motion") else ([], base, 0, 0)
        pos = clip.get("pos", [0, 0])
        if not frames or not (x0 or y0):
            x0, y0 = pos
        seg.update(id=new_id(), material_id=mat["id"],
                   source_timerange={"start": sec(clip.get("in", 0)), "duration": dur},
                   target_timerange={"start": start, "duration": dur},
                   volume=float(clip.get("volume", 0.0 if is_photo else 1.0)),
                   last_nonzero_volume=1.0, common_keyframes=frames, keyframe_refs=[],
                   render_index=render_index, track_render_index=track_idx, visible=True, speed=1.0)
        seg["clip"]["scale"] = {"x": s0, "y": s0}
        seg["clip"]["transform"] = {"x": float(x0), "y": float(y0)}
        seg["clip"]["alpha"] = float(clip.get("alpha", 1.0))
        if clip.get("flip"):
            seg["clip"].setdefault("flip", {})["horizontal"] = True
        refs = [r for r in (self.extra(k) for k in EXTRAS["video"]) if r]
        a = self.anims("video", dur, clip)
        if a:
            refs.append(a)
        if clip.get("filter") and not getattr(self, "skip_filter", False):
            f = self.effect("filter", clip["filter"])
            if f:
                f["id"] = new_id()
                f["value"] = float(clip.get("filter_strength", 1.0))
                self.d["materials"].setdefault("effects", []).append(f)
                refs.append(f["id"])
        seg["extra_material_refs"] = refs
        return seg

    def audio_seg(self, clip, start, track_idx):
        path = self.src(clip)
        fd, _, _, _ = probe(path)
        dur = sec(clip["dur"]) if "dur" in clip else sec(fd) - sec(clip.get("in", 0))
        mat = copy.deepcopy(self.protos["materials"]["audio"])
        mat.update(id=new_id(), path=path, name=os.path.basename(path), duration=sec(fd), category_name="local",
                   music_id=new_id().lower(), local_material_id=new_id().lower(), wave_points=[], check_flag=1)
        self.d["materials"].setdefault("audios", []).append(mat)
        seg = copy.deepcopy(self.protos["segments"]["audio"])
        seg.update(id=new_id(), material_id=mat["id"], source_timerange={"start": sec(clip.get("in", 0)), "duration": dur},
                   target_timerange={"start": start, "duration": dur}, volume=float(clip.get("volume", 1.0)),
                   last_nonzero_volume=float(clip.get("volume", 1.0)) or 1.0, common_keyframes=[],
                   track_render_index=track_idx, render_index=0)
        refs = [r for r in (self.extra(k) for k in EXTRAS["audio"]) if r]
        if clip.get("fade_in") or clip.get("fade_out"):
            fade = {"id": new_id(), "fade_in_duration": sec(clip.get("fade_in", 0)),
                    "fade_out_duration": sec(clip.get("fade_out", 0)), "fade_type": 0, "type": "audio_fade"}
            self.d["materials"].setdefault("audio_fades", []).append(fade)
            refs.append(fade["id"])
        seg["extra_material_refs"] = refs
        return seg

    def text_seg(self, clip, start, track_idx, render_index):
        st = {**self.styles.get(self.cfg["defaults"]["text_style"], {}), **self.styles.get(clip.get("style", ""), {}),
              **{k: v for k, v in clip.items() if k not in ("text", "start", "dur", "style", "highlight")}}
        text = clip["text"]
        dur = sec(clip.get("dur", 2))
        hexrgb = lambda h: [int(h.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        u16 = lambda s_: len(s_.encode("utf-16-le")) // 2
        font = self.effect("font", st["font"]) if st.get("font") and not st.get("font_file") else None
        font_file = st.get("font_file")

        def mkstyle(color, a, b):
            s_ = {"fill": {"content": {"render_type": "solid", "solid": {"color": hexrgb(color)}}},
                  "size": st["size"], "bold": bool(st.get("bold")), "useLetterColor": True,
                  "range": [u16(text[:a]), u16(text[:b])]}
            if st.get("stroke"):
                s_["strokes"] = [{"content": {"render_type": "solid", "solid": {"color": hexrgb(st["stroke"])}},
                                  "width": st.get("stroke_width", 0.06), "mode": 0}]
            if font_file:
                s_["font"] = {"path": font_file, "id": ""}
            elif font:
                s_["font"] = {"path": font["path"], "id": font["resource_id"]}
            return s_

        # highlighted phrases (e.g. red keyword) -> separate colour ranges
        spans, low = [], text.lower()
        for ph in clip.get("highlight") or []:
            i = low.find(ph.lower())
            if i >= 0:
                spans.append((i, i + len(ph)))
        styles, pos = [], 0
        for a, b in sorted(spans):
            if a < pos:
                continue
            if a > pos:
                styles.append(mkstyle(st["color"], pos, a))
            styles.append(mkstyle(st.get("highlight_color", "#FF2D2D"), a, b))
            pos = b
        if pos < len(text):
            styles.append(mkstyle(st["color"], pos, len(text)))
        mat = copy.deepcopy(self.protos["materials"]["text"])
        mat.update(id=new_id(), content=json.dumps({"text": text, "styles": styles}, ensure_ascii=False),
                   text_color=st["color"], font_size=float(st["size"]), border_color=st.get("stroke", ""),
                   border_width=st.get("stroke_width", 0.0), words={"start_time": [], "end_time": [], "text": []},
                   current_words={"start_time": [], "end_time": [], "text": []}, alignment=1, base_content="",
                   recognize_text="", name="")
        if font:
            font = dict(font, id=new_id())
            mat.update(fonts=[font], font_path=font["path"], font_resource_id=font["resource_id"], font_title=font.get("title", ""))
        else:
            mat.update(fonts=[], font_path=font_file or "", font_resource_id="", font_id="", font_title="none", font_name="")
        if st.get("bg"):                                     # text on a box (hook tape / tag)
            bw, bh = st.get("bg_pad", (0.14, 0.14))
            mat.update(background_color=st["bg"], background_alpha=1.0, background_style=1, background_round_radius=float(st.get("bg_radius", 0)),
                       background_width=bw, background_height=bh)
        self.d["materials"].setdefault("texts", []).append(mat)
        seg = copy.deepcopy(self.protos["segments"]["text"])
        seg.update(id=new_id(), material_id=mat["id"], source_timerange=None,
                   target_timerange={"start": start, "duration": dur}, common_keyframes=[], keyframe_refs=[],
                   render_index=render_index, track_render_index=track_idx)
        seg["clip"]["scale"] = {"x": float(st.get("scale", 1.0)), "y": float(st.get("scale", 1.0))}
        seg["clip"]["transform"] = {"x": float(st.get("x", 0)), "y": float(st.get("y", 0))}
        if clip.get("kf"):      # smooth keyframed motion: {"scale"|"x"|"y"|"alpha"|"rotation": [[t_sec, value], ...]}
            seg["common_keyframes"] = self.kf_set(clip["kf"], dur)
            first = {k: v[0][1] for k, v in clip["kf"].items() if v}
            if "scale" in first:
                seg["clip"]["scale"] = {"x": float(first["scale"]), "y": float(first["scale"])}
            if "x" in first or "y" in first:
                seg["clip"]["transform"] = {"x": float(first.get("x", st.get("x", 0))),
                                            "y": float(first.get("y", st.get("y", 0)))}
            if "alpha" in first:
                seg["clip"]["alpha"] = float(first["alpha"])
            if "rotation" in first:
                seg["clip"]["rotation"] = float(first["rotation"])
        if clip.get("kf"):      # keyframes drive the motion; style fades would fight them (clip may still ask)
            st = {**st, "anim_in": clip.get("anim_in"), "anim_out": clip.get("anim_out"), "anim_loop": clip.get("anim_loop")}
        a = self.anims("text", dur, st)
        seg["extra_material_refs"] = [a] if a else []
        return seg

    def enhance_existing(self, tracks):
        """Add a gentle zoom to the user's own still-image clips that have no keyframes (merge mode)."""
        mats = {m["id"]: m for m in self.d["materials"].get("videos", [])}
        n = 0
        for t in tracks:
            if t["type"] != "video":
                continue
            for s in t["segments"]:
                m = mats.get(s["material_id"], {})
                if m.get("type") != "photo" or s.get("common_keyframes"):
                    continue
                base = (s.get("clip") or {}).get("scale", {}).get("x", 1.0)
                frames, s0, _, _ = self.motion({"motion": "auto"}, base, s["target_timerange"]["duration"])
                s["common_keyframes"] = frames
                n += 1
        return n

    # ---------- main ----------
    def build(self, prev_ai=None):
        d = self.d
        prev_ai = prev_ai or {}
        merge = self.plan.get("mode") == "merge"
        if merge:   # keep the user's tracks; remove only what we generated last time
            ai_t, ai_m = set(prev_ai.get("tracks", [])), set(prev_ai.get("materials", []))
            kept = [t for t in d["tracks"] if t["id"] not in ai_t and not t.get("name", "").startswith("ai_")
                    and t["segments"]]          # empty tracks carry nothing; dropping them keeps our bg the main track
            # the user laid a filter track by hand -> never stack our per-clip filter on top of it
            self.skip_filter = any(t.get("type") == "filter" for t in kept)
            if self.skip_filter:
                self.warn.append("draft has your own filter track - per-clip filter from the plan skipped")
            for k, v in d["materials"].items():
                if isinstance(v, list):
                    v[:] = [o for o in v if not (isinstance(o, dict) and o.get("id") in ai_m)]
        else:       # fresh timeline
            kept = []
            for k, v in d["materials"].items():
                if isinstance(v, list):
                    v.clear()
        before = {o.get("id") for v in d["materials"].values() if isinstance(v, list) for o in v if isinstance(o, dict)}
        ris = [s.get("render_index", 0) for t in kept for s in t["segments"]]
        overlay_ri = max([r for r in ris if 11000 <= r < 14000] + [10999]) + 1
        text_ri = max([r for r in ris if r >= 14000] + [13999]) + 1
        order = {"video": 0, "text": 1, "audio": 2}
        tracks = sorted(self.plan["tracks"], key=lambda t: order.get(t["type"], 3))
        n_video = sum(t["type"] == "video" and bool(t["segments"]) for t in kept)
        new_tracks, summary = [], []
        for ti, t in enumerate(tracks):
            tr = copy.deepcopy(self.protos["track"])
            overlay = t["type"] == "video" and n_video > 0
            tr.update(id=new_id(), type=t["type"], name=t.get("name", ""), is_default_name=not t.get("name"),
                      flag=2 if overlay else 0, attribute=0, segments=[])
            cursor = 0
            prev = None
            for c in t["clips"]:
                start = sec(c["start"]) if "start" in c else cursor
                if t["type"] == "video" and c.get("fx") and not c.get("src"):
                    sys.path.insert(0, p("tools", "fx"))
                    from render_fx import render_cached
                    spec = dict(c["fx"], dur=c.get("dur", c["fx"].get("dur", 2.5)), width=self.W, height=self.H, fps=self.fps)
                    c = dict(c, src=render_cached(spec, os.path.join(self.plan_dir, "fx")), motion=c.get("motion", "none"),
                             fit="contain", dur=spec["dur"])
                    print(f"  fx {c['fx']['type']} -> {os.path.basename(c['src'])}")
                if t["type"] == "video":
                    ri = 0 if not overlay else overlay_ri
                    overlay_ri += 1 if overlay else 0
                    seg = self.video_seg(c, start, ti, overlay, ri)
                elif t["type"] == "audio":
                    seg = self.audio_seg(c, start, ti)
                elif t["type"] == "text":
                    seg = self.text_seg(c, start, ti, text_ri); text_ri += 1
                else:
                    self.warn.append(f"track type {t['type']} not supported yet"); continue
                if prev is not None and t["type"] == "video":            # rounding gap of a few us: make the clips touch, or the transition is lost
                    ptr = prev["target_timerange"]
                    if 0 < abs(start - ptr["start"] - ptr["duration"]) <= 2000:
                        ptr["duration"] = start - ptr["start"]
                # transition belongs to the clip BEFORE the cut
                if prev is not None and c.get("transition", t.get("transition")) and prev["target_timerange"]["start"] + prev["target_timerange"]["duration"] == start:
                    name = c.get("transition", t.get("transition"))
                    tr_obj = self.effect("transition", name)
                    if tr_obj:
                        tr_obj["id"] = new_id()
                        tr_obj["duration"] = sec(c.get("transition_dur", t.get("transition_dur", self.cfg["defaults"]["transition_dur"])))
                        d["materials"].setdefault("transitions", []).append(tr_obj)
                        prev["extra_material_refs"].append(tr_obj["id"])
                tr["segments"].append(seg)
                prev = seg
                cursor = start + seg["target_timerange"]["duration"]
            if t["type"] == "video":
                n_video += 1
            new_tracks.append(tr)
            summary.append(f"{t['type']}:{t.get('name','')} x{len(tr['segments'])}")
        if merge and self.plan.get("hide_user_text"):
            n = 0
            for t in kept:
                if t["type"] == "text":
                    for s_ in t["segments"]:
                        s_["visible"] = False; n += 1
            if n:
                summary.append(f"hid {n} of your text clips")
        if merge and self.plan.get("enhance_existing"):
            n = self.enhance_existing(kept)
            if n:
                summary.append(f"zoom added to {n} of your stills")
        cat = lambda t: 0 if t["type"] == "video" else 2 if t["type"] == "audio" else 1
        final = sorted([(cat(t), 0, i, t) for i, t in enumerate(kept)] + [(cat(t), 1, i, t) for i, t in enumerate(new_tracks)],
                       key=lambda x: x[:3])
        d["tracks"] = [x[3] for x in final]
        for i, t in enumerate(d["tracks"]):
            for s_ in t["segments"]:
                s_["track_render_index"] = i
        end = max([s_["target_timerange"]["start"] + s_["target_timerange"]["duration"]
                   for t in d["tracks"] for s_ in t["segments"]] + [0])
        d["duration"] = end
        if not merge or self.plan.get("canvas"):
            d["canvas_config"].update(width=self.W, height=self.H, ratio=self.plan.get("canvas", {}).get("ratio", "original"))
            d["fps"] = float(self.fps)
        after = {o.get("id") for v in d["materials"].values() if isinstance(v, list) for o in v if isinstance(o, dict)}
        self.ai = {"tracks": [t["id"] for t in new_tracks], "materials": sorted(after - before)}
        if merge:
            summary.insert(0, f"kept {len(kept)} of your tracks")
        return summary, end


def digest(path):
    with open(path, "rb") as f:
        return hashlib.sha1(f.read()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("draft")
    ap.add_argument("--plan")
    ap.add_argument("--force", action="store_true", help="overwrite even if edited in CapCut since last build")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    cfg = settings()
    draft_dir = find_draft(a.draft)
    name = os.path.basename(draft_dir)
    plan_path = a.plan or os.path.join(p("projects", name), "plan.json")
    proj = os.path.dirname(os.path.abspath(plan_path))      # state + backups live next to the plan
    plan = load_json(plan_path) or sys.exit(f"no plan at {plan_path}")
    if cfg["capcut"].get("refuse_if_running", True) and capcut_running() and not a.dry:
        sys.exit("CapCut is running. Close it fully (also from the tray) and re-run - it overwrites drafts on exit.")
    files = timeline_files(draft_dir)
    state_path = os.path.join(proj, f".build_state.{name}.json")      # one per draft: a second draft of the same video is not "edited"
    state = load_json(state_path, {})
    merge = plan.get("mode") == "merge"
    if not merge and state.get("digest") and state["digest"] != digest(files[0]) and not a.force:
        sys.exit("Draft was changed in CapCut since the last build. Re-run with --force to overwrite "
                 "(a backup is taken), or run tools/capcut/inspect_draft.py to see your edits first.")
    if merge and state.get("ai_summary") and not a.force:
        from inspect_draft import summarize, diff_rows
        cur = load_json(files[0])
        ids = set(state["ai"]["tracks"])
        cur["tracks"] = [t for t in cur["tracks"] if t["id"] in ids]
        if any(diff_rows(state["ai_summary"], summarize(cur)[1])):   # ignores CapCut frame snapping
            sys.exit("You edited the agent-made tracks in CapCut since the last build. Run inspect_draft.py --diff, "
                     "fold the edits into the plan, then re-run with --force. (Your own tracks are always kept.)")
    b = Builder(draft_dir, plan, os.path.dirname(os.path.abspath(plan_path)))
    summary, end = b.build(state.get("ai"))
    print(f"draft '{name}': {end / US:.2f}s | " + " | ".join(summary))
    for w in b.warn:
        print("WARN", w)
    if a.dry:
        return
    bdir = os.path.join(proj, "backups", now_stamp())
    os.makedirs(bdir, exist_ok=True)
    for i, f in enumerate(files):
        shutil.copy2(f, os.path.join(bdir, f"{i}_{os.path.basename(f)}"))
    meta = os.path.join(draft_dir, "draft_meta_info.json")
    if os.path.exists(meta):
        shutil.copy2(meta, bdir)
    b.d["update_time"] = int(__import__("time").time() * US)
    for f in files:
        save_json(f, b.d, compact=True)
        if os.path.exists(f + ".bak"):
            save_json(f + ".bak", b.d, compact=True)
    m = load_json(meta)
    if m:
        m["tm_duration"] = end
        save_json(meta, m, compact=True)
    save_json(os.path.join(proj, "last_built.json"), b.d, compact=True)  # for inspect_draft --diff
    from inspect_draft import summarize
    only_ai = dict(b.d, tracks=[t for t in b.d["tracks"] if t["id"] in set(b.ai["tracks"])])
    save_json(state_path, {"digest": digest(files[0]), "built": now_stamp(), "plan": os.path.relpath(plan_path, proj),
                           "ai": b.ai, "ai_summary": summarize(only_ai)[1]})
    print(f"written {len(files)} timeline file(s); backup: {os.path.relpath(bdir, p())}")


if __name__ == "__main__":
    main()
