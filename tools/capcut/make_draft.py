"""Rendered shots + voice + texts + sounds -> plan.json -> preview mp4 + CapCut draft (9:16, 1080x1920, TikTok safe zones).

    PY=.venv-media/Scripts/python
    $PY tools/capcut/make_draft.py <slug> --preview            plan + output/<slug>.mp4 (no CapCut needed)
    $PY tools/capcut/make_draft.py <slug> --draft "<name>"     plan + CapCut draft (CapCut closed; made if it doesn't exist)
    --force : overwrite agent tracks the user changed (only on the user's word)

Everything comes from the edit file (TITLE, TEXTS, HL, SFX, MUSIC, AUDIO, END_CARD) + work/shots.json + work/words.json.
Tracks: ai_video (desk shots and real clips, cut by cut) · ai_title · ai_captions · ai_text · ai_credit · ai_voice · ai_real (real voices of the source video) · ai_music · ai_sfx*
The user's own tracks are never touched.
"""
import argparse, json, math, os, subprocess, sys, time
from pathlib import Path
import cv2
import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFont
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "board")]
from common import capcut_running, draft_roots, load_json, timeline_files, find_draft   # noqa: E402
from timing import ROOT, Times, load_edit, norm, real_lines   # noqa: E402

FF = str(ROOT / "bin" / "ffmpeg.exe")
FLOW = load_json(str(ROOT / "config" / "flows" / "crime.json"))
STYLES = load_json(str(ROOT / "config" / "styles.json"))
W, H, FPS, SR = 1080, 1920, 30, 48000


def decode(path, sr=SR):
    b = subprocess.run([FF, "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", str(sr), "-"], capture_output=True, check=True).stdout
    return np.frombuffer(b, np.float32)


def db(x):
    return 10 ** (x / 20)


# ------------------------------------------------------------------ captions
def captions(T, e, end):
    C = FLOW["look"]["captions"]
    hl = set()
    for h in e.get("HL", []):
        t = [norm(w) for w in h.split()]
        for i in range(len(T.n) - len(t) + 1):
            if T.n[i:i + len(t)] == t:
                hl |= set(range(i, i + len(t)))
    groups, cur = [], []
    for i, w in enumerate(T.words):
        if cur:
            p = T.words[cur[-1]]
            length = sum(len(T.words[j]["w"]) + 1 for j in cur) + len(w["w"])
            if (w["line"] != p["line"] or len(cur) >= C["max_words"] or length > C["max_chars"] or p["w"][-1] in ",.?!" or w["s"] - p["e"] > 0.35):
                groups.append(cur)
                cur = []
        cur.append(i)
    groups.append(cur)
    # a one-letter/one-word orphan inside a sentence joins the next group when it fits
    out = []
    for g in groups:
        if out and len(out[-1]) == 1 and T.words[out[-1][0]]["line"] == T.words[g[0]]["line"] and T.words[out[-1][0]]["w"][-1] not in ",.?!" \
                and len(T.words[out[-1][0]]["w"]) <= 4:
            out[-1] = out[-1] + g
        else:
            out.append(g)
    clips = []
    for k, g in enumerate(out):
        s = T.words[g[0]]["s"]
        nxt = T.words[out[k + 1][0]]["s"] if k + 1 < len(out) else end
        f = min(nxt, T.words[g[-1]]["e"] + 0.30)
        text = " ".join(T.words[i]["w"] for i in g).strip().rstrip(",.").upper()
        run, runs = [], []
        for i in g + [None]:
            if i in hl and i is not None:
                run.append(T.words[i]["w"].rstrip(",.").upper() if i == g[-1] else T.words[i]["w"].upper())
            elif run:
                runs.append(" ".join(run))
                run = []
        clips.append(dict(text=text, style="caption", start=round(max(0, s - 0.03), 3), dur=round(max(0.2, f - s), 3), highlight=runs))
    for a, b in zip(clips, clips[1:]):
        a["dur"] = round(min(a["dur"], b["start"] - a["start"]), 3)
    return clips


# ------------------------------------------------------------------ text geometry (preview + safe zone check)
def layout(c):
    st = {**STYLES[c["style"]], **{k: c[k] for k in ("x", "y", "size") if k in c}}
    px = int(st["size"] * 6.0)                              # CapCut size -> px on a 1920-high frame (approx.)
    f = ImageFont.truetype(st["font_file"], px)
    rows = c["text"].split("\n")
    wid = [f.getlength(r) for r in rows]
    lh = px * 1.2
    cx, cy = W / 2 + st["x"] * W / 2, H / 2 - st["y"] * H / 2
    return st, f, px, rows, wid, lh, (cx - max(wid) / 2, cy - lh * len(rows) / 2, cx + max(wid) / 2, cy + lh * len(rows) / 2)


def draw_text(c):
    st, f, px, rows, wid, lh, box = layout(c)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    sw = max(2, int(px * st.get("stroke_width", 0.06) * 0.9)) if st.get("stroke") else 0
    if st.get("bg"):                                         # text on a box (hook tape / tag): same box CapCut draws
        bw, bh = st.get("bg_pad", (0.14, 0.14))
        d.rounded_rectangle([box[0] - bw * px * 1.6, box[1] - bh * px * 0.4, box[2] + bw * px * 1.6, box[3] + bh * px * 0.4],
                            int(st.get("bg_radius", 0) * px), fill=st["bg"])
    y = box[1] + lh / 2
    for r, w in zip(rows, wid):
        x, low, col = (box[0] + box[2]) / 2 - w / 2, r.lower(), [st["color"]] * len(r)
        for h in c.get("highlight") or []:
            i = low.find(h.lower())
            if i >= 0:
                col[i:i + len(h)] = [st.get("highlight_color", "#F5C518")] * len(h)
        d.text((x, y), r, font=f, fill=st["color"], anchor="lm", stroke_width=sw, stroke_fill=st.get("stroke") or None)
        i = 0
        while i < len(r):
            j = i
            while j < len(r) and col[j] == col[i]:
                j += 1
            if col[i] != st["color"]:
                d.text((x + f.getlength(r[:i]), y), r[i:j], font=f, fill=col[i], anchor="lm")
            i = j
        y += lh
    return im


def hook_texts(e, T):
    """Case-file hook card (CLIPS frame="casefile"): title lines, tag and credit as CapCut texts the user can edit.
    Positions come from tools/board/hookframe.py, so they sit exactly around the rendered card."""
    cards = sorted([c for c in e.get("CLIPS", []) if c.get("frame")], key=lambda c: T(c["on"]))
    if not cards:
        return []
    sys.path.insert(0, str(ROOT / "tools" / "board"))
    import hookframe as HF
    L, title = HF.layout(e["TITLE"]), e["TITLE"]
    a, b = round(T(cards[0]["on"]), 3), round(T(cards[-1]["until"]), 3)
    cy = lambda px: round((H / 2 - px) / (H / 2), 4)
    out = []
    for line, y in zip(title["lines"], L["lines"]):
        out.append(dict(text=line, style="hook_tape" if line == title.get("red") else "hook_title", start=a, dur=round(b - a, 3),
                        size=round(L["title_px"] / 6, 2), y=cy(y)))
    if cards[0].get("tag"):
        out.append(dict(text=cards[0]["tag"], style="hook_tag", start=a, dur=round(b - a, 3), y=cy(L["tag"])))
    f = ImageFont.truetype(STYLES["credit"]["font_file"], int(STYLES["credit"]["size"] * 6))
    for c in cards:                                          # credit inside the card, top left
        if c.get("credit"):
            ca, cb = round(T(c["on"]), 3), round(T(c["until"]), 3)
            if out and out[-1]["style"] == "credit" and out[-1]["text"] == c["credit"] and abs(out[-1]["start"] + out[-1]["dur"] - ca) < .1:
                out[-1]["dur"] = round(cb - out[-1]["start"], 3)
                continue
            out.append(dict(text=c["credit"], style="credit", start=ca, dur=round(cb - ca, 3), y=cy(L["credit"]),
                            x=round((L["credit_left"] + f.getlength(c["credit"]) / 2 - W / 2) / (W / 2), 4)))
    return out


# ------------------------------------------------------------------ sound
def voice_master(slug, work):
    src = ROOT / "projects" / slug / "raw-assets" / "voiceover.wav"
    out = work / "voice_master.wav"
    subprocess.run([FF, "-v", "error", "-y", "-i", str(src), "-af", "highpass=f=70,acompressor=threshold=-20dB:ratio=2.5:attack=8:release=120,"
                    "loudnorm=I=-15:TP=-1.5:LRA=7", "-ar", str(SR), "-ac", "1", str(out)], check=True)
    return out


def music_bed(e, voice, total, hits, work):
    m = e["MUSIC"]
    x = decode(ROOT / "library" / "sfx" / m["file"])[int(m.get("start", 0) * SR):]
    n = int(total * SR)
    if len(x) < n:                                           # loop with a 2 s crossfade
        f = 2 * SR
        r = np.linspace(0, 1, f, dtype=np.float32)
        while len(x) < n:
            x = np.concatenate([x[:-f], x[-f:] * (1 - r) + x[:f] * r, x[f:]])
    x = x[:n].copy()
    win = SR // 20
    k = n // win + 1
    v = np.zeros(n, np.float32)
    v[:min(n, len(voice))] = voice[:n]
    rms = np.array([np.sqrt((v[i * win:(i + 1) * win] ** 2).mean()) if i * win < n else 0 for i in range(k)])
    talk = np.convolve((rms > 0.02).astype(float), np.ones(7), "same") > 0
    sp, mr = np.median(rms[rms > 0.02]), np.sqrt((x ** 2).mean()) + 1e-6
    S = FLOW["sound"]
    g = np.where(talk, sp * db(S["music_under_voice_db"]) / mr, sp * db(S["music_under_voice_db"] + S["music_gap_db"]) / mr)
    for h in hits:                                           # a short breath of silence before the big cut
        a = int((h - 0.35) * SR / win)
        g[max(0, a):int(h * SR / win)] *= 0.15
    g = np.convolve(g, np.ones(5) / 5, "same")
    env = np.interp(np.arange(n), np.arange(k) * win, g).astype(np.float32)
    x *= env
    x[:int(.4 * SR)] *= np.linspace(0, 1, int(.4 * SR))
    x[-int(.8 * SR):] *= np.linspace(1, 0, int(.8 * SR))
    out = work / "music_bed.wav"
    sf.write(out, x, SR)
    return out


def sfx_clips(e, T, total, cuts=()):
    out, X = [], FLOW["look"]["transition"]
    for i, t in enumerate(cuts):
        p = ROOT / "library" / "sfx" / X["sfx"][i % len(X["sfx"])]
        x = np.abs(decode(p))
        w = np.convolve(x, np.ones(960) / 960, "same")
        pk, t0 = int(w.argmax()) / SR, 0.0
        if pk > t:
            t0 = pk - t
        out.append(dict(src=str(p), start=round(t - pk + t0, 3), dur=round(len(x) / SR - t0, 3), volume=round(float(min(4, db(X["sfx_db"]) / (x.max() + 1e-6))), 3),
                        fade_in=.06, fade_out=.2, **({"in": round(t0, 3)} if t0 else {})))
    for s in e.get("SFX", []):
        p = ROOT / "library" / "sfx" / s["file"]
        x = decode(p)[int(s.get("in", 0) * SR):]
        dur = min(s.get("dur", 99), len(x) / SR, total - T(s["on"]))
        pk = np.abs(x[:int(dur * SR)]).max() + 1e-6
        vol = min(4.0, db(-4) / pk * s.get("vol", 0.7) * FLOW["sound"]["sfx_level"])
        out.append(dict(src=str(p), start=round(max(0, T(s["on"])), 3), dur=round(dur, 3), volume=round(float(vol), 3),
                        fade_out=min(0.25, dur / 3), **({"in": s["in"]} if "in" in s else {})))
    for a in e.get("AUDIO", []):                             # real audio (911 / court): {"src" in raw-assets/media, "on", "in", "dur", "vol"}
        out.append(dict(src=str(ROOT / "projects" / e["_slug"] / "raw-assets" / "media" / a["src"]), start=round(T(a["on"]), 3),
                        dur=a["dur"], volume=a.get("vol", 1.0), fade_in=.05, fade_out=.1, **{"in": a.get("in", 0)}))
    return sorted(out, key=lambda c: c["start"])


def lanes(clips):
    ls = []
    for c in clips:
        for l in ls:
            if l[-1]["start"] + l[-1]["dur"] <= c["start"]:
                l.append(c)
                break
        else:
            ls.append([c])
    return ls


# ------------------------------------------------------------------ plan
def make_plan(slug):
    e, T = load_edit(slug), Times(slug)
    e["_slug"] = slug
    work = ROOT / "projects" / slug / "work"
    sh = load_json(str(work / "shots.json")) or sys.exit("no work/shots.json - render first")
    story_end = sh["total"]
    if abs(T(e.get("END", "END +1.2")) - story_end) > 0.05:
        sys.exit("shots.json is older than the edit file (END moved) - render again")
    vclips = []
    for s in sh["shots"]:
        f = work / s["file"]
        if not f.exists():
            sys.exit(f"missing {f}")
        c = dict(src=str(f), start=round(s["start"], 4), dur=round(s["dur"], 4), volume=0.0)
        vclips.append(c)
    # one swoosh transition on every cut (the user's CapCut favourite) + a soft swoosh sound whose peak sits on the cut
    X, cuts = FLOW["look"]["transition"], []
    own = {round(round(T(c["on"]) * FPS) / FPS, 3): c for c in e.get("CLIPS", [])}
    cut_tr = {round(round(T(k) * FPS) / FPS, 3): v for k, v in e.get("CUT_TRANSITIONS", {}).items()}   # {time of the cut: "CapCut transition name"}
    for a, c in zip(vclips, vclips[1:]):
        o = own.get(round(c["start"], 3), {})
        name = o.get("transition", None if o.get("item") else X["name"])      # "item" = seamless push: sound only
        k = round(c["start"], 3)
        if k in cut_tr:
            name = cut_tr[k]
            if not name:                                     # None = no transition on this cut, the swoosh sound stays
                cuts.append(c["start"])
        if o.get("item"):
            cuts.append(c["start"])
        if name:
            c.update(transition=name, transition_dur=min(o.get("transition_dur", X["dur"]), a["dur"] * .45, c["dur"] * .45))
            cuts.append(c["start"])
    total = story_end
    card = e.get("END_CARD")
    if card:
        black = work / "shots" / "end_card.mp4"
        subprocess.run([FF, "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=0x0A0908:s={W}x{H}:r={FPS}:d={card['dur']}", "-vf", "noise=alls=7:allf=t",
                        "-pix_fmt", "yuv420p", "-crf", "18", str(black)], check=True)
        vclips.append(dict(src=str(black), start=round(story_end, 4), dur=card["dur"], volume=0.0))
        total += card["dur"]
    title = e["TITLE"]
    t_title = round(max([T(c["until"]) for c in e.get("CLIPS", []) if c.get("frame")] or [0]), 3)   # the hook card has the title drawn in
    texts = []
    for x in e.get("TEXTS", []):
        a, b = T(x["on"]), T(x["until"])
        c = dict(text=x["text"], style=x["style"], start=round(max(0, a - 0.04), 3), dur=round(b - a, 3), highlight=x.get("hl", []),
                 **{k: x[k] for k in ("x", "y", "size") if k in x})
        c["kf"] = {"scale": [[0, 1.16], [0.10, 1.0]], "alpha": [[0, 0.0], [0.08, 1.0], [max(.1, c["dur"] - .12), 1.0], [c["dur"], 0.0]]}
        texts.append(c)
    texts += hook_texts(e, T)
    if card:
        texts.append(dict(text=card["text"], style="key", y=0.04, size=26, start=round(story_end + .08, 3), dur=round(card["dur"] - .08, 3),
                          highlight=[card["text"]], kf={"scale": [[0, 1.25], [0.12, 1.0], [card["dur"], 1.06]], "alpha": [[0, 0.0], [0.06, 1.0]]}))
    credits = []
    for c in sorted(e.get("CLIPS", []), key=lambda c: T(c["on"])):      # time order: CLIPS may be appended out of order
        if c.get("frame"):                                   # hook card: the credit is drawn inside the card
            continue
        a, b = T(c["on"]), T(c["until"])
        if credits and credits[-1]["text"] == c["credit"] and -0.1 < a - (credits[-1]["start"] + credits[-1]["dur"]) < 0.1:
            credits[-1]["dur"] = round(max(b, credits[-1]["start"] + credits[-1]["dur"]) - credits[-1]["start"], 3)
        else:
            credits.append(dict(text=c["credit"], style="credit", start=round(a, 3), dur=round(b - a, 3)))
    for c in credits:                                        # top left corner: left edge on the safe zone, whatever the length
        f = ImageFont.truetype(STYLES["credit"]["font_file"], int(STYLES["credit"]["size"] * 6))
        c["x"] = round(((FLOW["safe_zone"]["left"] + f.getlength(c["text"]) / 2) - W / 2) / (W / 2), 4)
    caps = captions(T, e, story_end) if FLOW["look"]["captions"]["enabled"] else []      # off: the user makes the captions by hand
    vm = voice_master(slug, work)
    hits = [T(s["on"]) for s in e.get("SFX", []) if "impact" in s["file"]]
    real = [dict(src=str(work / r["file"]), start=r["start"], dur=round(r["end"] - r["start"], 3), volume=1.0) for r in real_lines(slug)]
    talk = decode(vm).copy()                                 # the music also ducks under the real voices
    for c in real:
        x, a = decode(c["src"]), int(c["start"] * SR)
        x = x[:max(0, len(talk) - a)]
        talk[a:a + len(x)] += x
    bed = music_bed(e, talk, total, hits, work) if e.get("MUSIC") else None
    vlen = sf.info(str(vm)).duration
    tr = [dict(type="video", name="ai_video", clips=vclips),
          dict(type="text", name="ai_title", clips=[dict(text="\n".join(title["lines"]), style=title.get("style", "title"), start=t_title, dur=round(story_end - 1 / FPS - t_title, 3), highlight=[title["red"]], **{k: title[k] for k in ("x", "y", "size") if k in title})]),
          *([dict(type="text", name="ai_captions", clips=caps)] if caps else [])]
    tr += [dict(type="text", name=f"ai_text{i or ''}", clips=l) for i, l in enumerate(lanes(sorted(texts, key=lambda c: c["start"])))]
    tr += [dict(type="text", name="ai_credit", clips=credits)] if credits else []
    tr += [dict(type="audio", name="ai_voice", clips=[dict(src=str(vm), start=0, dur=round(min(vlen, total), 3), volume=1.0)])]
    if real:
        tr.append(dict(type="audio", name="ai_real", clips=real))
    if bed:
        tr.append(dict(type="audio", name="ai_music", clips=[dict(src=str(bed), start=0, dur=round(total - .01, 3), volume=1.0)]))
    tr += [dict(type="audio", name=f"ai_sfx{i or ''}", clips=l) for i, l in enumerate(lanes(sfx_clips(e, T, total, cuts)))]
    plan = dict(mode="merge", canvas=dict(width=W, height=H, fps=FPS, ratio="9:16"), tracks=tr)
    out = work / "capcut" / "plan.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(plan, indent=1, ensure_ascii=False), encoding="utf-8")
    # TikTok safe zone
    z, bad = FLOW["safe_zone"], []
    for t in tr:
        if t["type"] != "text":
            continue
        for c in t["clips"]:
            b = layout(c)[-1]
            if b[0] < z["left"] - 10 or b[2] > W - z["right"] + 70 or b[1] < z["top"] or b[3] > H - z["bottom"]:
                bad.append(f"'{c['text'][:24]!r}' box {[int(v) for v in b]}")
    print(f"plan: {total:.1f}s 9:16 | {len(vclips)} cuts | {len(caps)} captions | {len(texts)} texts | {sum(len(t['clips']) for t in tr if t['name'].startswith('ai_sfx'))} sounds")
    for b in bad:
        print("WARN outside the TikTok safe zone:", b)
    (work / "capcut" / "report.json").write_text(json.dumps(dict(total=total, safe_zone=bad, w=W, h=H)))
    return plan, total


def mix(plan, total):
    n = int(total * SR) + 1
    m = np.zeros(n, np.float32)
    for t in plan["tracks"]:
        if t["type"] != "audio":
            continue
        for c in t["clips"]:
            x = decode(c["src"])[int(c.get("in", 0) * SR):][:int(c["dur"] * SR)] * c["volume"]
            for key, side in (("fade_in", 1), ("fade_out", -1)):
                k = int(c.get(key, 0) * SR)
                if 0 < k <= len(x):
                    r = np.linspace(0, 1, k, dtype=np.float32)
                    if side == 1:
                        x[:k] *= r
                    else:
                        x[-k:] *= r[::-1]
            a = int(c["start"] * SR)
            x = x[:n - a]
            m[a:a + len(x)] += x
    return m


def preview(slug, plan, total):
    out = ROOT / "projects" / slug / "output" / f"{slug}.mp4"
    out.parent.mkdir(exist_ok=True)
    cdir = ROOT / "projects" / slug / "work" / "capcut"
    a = mix(plan, total)
    pk = 20 * math.log10(np.abs(a).max() + 1e-9)
    print(f"mix peak {pk:.1f} dBFS" + ("  WARN clips" if pk > -0.3 else ""))
    sf.write(cdir / "mix.wav", np.clip(a, -0.97, 0.97), SR)
    enc = subprocess.Popen([FF, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i",
                            str(cdir / "mix.wav"), "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                            "-movflags", "+faststart", "-shortest", str(out)], stdin=subprocess.PIPE)
    texts = sorted([c for t in plan["tracks"] if t["type"] == "text" for c in t["clips"]], key=lambda c: c["start"])
    cache, n = {}, 0
    vs = next(t for t in plan["tracks"] if t["name"] == "ai_video")["clips"]

    def still(src, t):
        b = subprocess.run([FF, "-v", "error", "-ss", f"{max(0, t):.3f}", "-i", src, "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
        return np.frombuffer(b[:W * H * 3], np.uint8).reshape(H, W, 3)

    def whip(a, b, p):
        """Stand-in for CapCut's "Left": a pushes out to the left, b follows, blurred by its speed."""
        s = p * p * (3 - 2 * p)
        o = int(s * W)
        fr = np.concatenate([a[:, o:], b[:, :o]], 1)
        k = int(260 * 4 * p * (1 - p)) | 1
        return cv2.blur(fr, (k, 1)) if k > 2 else fr.copy()
    for vi, v in enumerate(vs):
        nx = vs[vi + 1] if vi + 1 < len(vs) and vs[vi + 1].get("transition") else None
        first_nx = still(nx["src"], 0) if nx else None
        last_pv = still(vs[vi - 1]["src"], vs[vi - 1]["dur"] - .05) if v.get("transition") else None
        N = int(round(v["dur"] * FPS))
        dec = subprocess.Popen([FF, "-v", "error", "-i", v["src"], "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
        for k in range(N):
            b = dec.stdout.read(W * H * 3)
            if len(b) < W * H * 3:
                break
            fr = np.frombuffer(b, np.uint8).reshape(H, W, 3).copy()
            if v.get("transition") and k < v["transition_dur"] * FPS / 2:
                fr = whip(last_pv, fr, .5 + (k + .5) / (v["transition_dur"] * FPS))
            elif nx and N - k <= nx["transition_dur"] * FPS / 2:
                fr = whip(fr, first_nx, .5 - (N - k - .5) / (nx["transition_dur"] * FPS))
            t = n / FPS
            for i, c in enumerate(texts):
                if not c["start"] <= t < c["start"] + c["dur"]:
                    continue
                if i not in cache:
                    im = draw_text(c)
                    bb = im.getbbox()
                    cache[i] = (bb, np.asarray(im.crop(bb)).astype(np.float32))
                (x0, y0, x1, y1), px = cache[i]
                al = px[..., 3:] / 255
                if c.get("kf"):
                    p = c["kf"]["alpha"]
                    al = al * float(np.interp(t - c["start"], [q[0] for q in p], [q[1] for q in p]))
                fr[y0:y1, x0:x1] = fr[y0:y1, x0:x1] * (1 - al) + px[..., :3] * al
            enc.stdin.write(fr.tobytes())
            n += 1
        dec.stdout.close()
        dec.kill()
    enc.stdin.close()
    enc.wait()
    print(f"preview -> {out.relative_to(ROOT)} ({n / FPS:.1f}s, {W}x{H})")


def freeze(slug, plan, name):
    """The draft gets its own (hard-linked, no extra space) copies: a later render must never break an older draft."""
    work = ROOT / "projects" / slug / "work"
    d = work / "drafts" / "".join(c if c.isalnum() or c in " -_" else "_" for c in name) / time.strftime("%m%d-%H%M%S")
    d.mkdir(parents=True, exist_ok=True)
    for t in plan["tracks"]:
        for c in t["clips"]:
            p = Path(c.get("src", ""))
            if c.get("src") and work in p.parents:
                if not (d / p.name).exists():
                    os.link(p, d / p.name)
                c["src"] = str(d / p.name)
    (work / "capcut" / "plan.json").write_text(json.dumps(plan, indent=1, ensure_ascii=False), encoding="utf-8")


def media_check(name, plan):
    d = load_json(timeline_files(find_draft(name))[0])
    cc = d["canvas_config"]
    miss = [m["path"] for k in ("videos", "audios") for m in d["materials"].get(k, []) if m.get("path") and not Path(m["path"]).exists()]
    want = sum(bool(c.get("transition")) for t in plan["tracks"] for c in t["clips"])
    got = len(d["materials"].get("transitions", []))
    if got < want:
        miss.append(f"only {got} of {want} transitions written")
    print(f"draft check: {got}/{want} transitions")
    print(f"draft check: canvas {cc['width']}x{cc['height']} {cc.get('ratio')}, {d['duration'] / 1e6:.1f}s, {len(d['tracks'])} tracks, {len(miss)} missing media")
    return not miss and (cc["width"], cc["height"]) == (W, H)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("--draft")
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    plan, total = make_plan(a.slug)
    if a.preview:
        preview(a.slug, plan, total)
    if a.draft:
        if capcut_running():
            sys.exit("CapCut must be closed (also in the tray), then run this again.")
        if not any((Path(r) / a.draft).exists() for r in draft_roots()):
            subprocess.run([sys.executable, str(HERE / "new_draft.py"), a.draft, "--ratio", "9:16"], check=True)
        freeze(a.slug, plan, a.draft)
        r = subprocess.run([sys.executable, str(HERE / "build.py"), a.draft, "--plan",
                            str(ROOT / "projects" / a.slug / "work" / "capcut" / "plan.json")] + (["--force"] if a.force else []))
        if r.returncode:
            sys.exit(r.returncode)
        ok = media_check(a.draft, plan)
        (ROOT / "projects" / a.slug / "work" / "capcut" / "draft.json").write_text(json.dumps(dict(name=a.draft, ok=ok)))
        print("DRAFT OK" if ok else "DRAFT FAILED")


if __name__ == "__main__":
    main()
