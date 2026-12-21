"""Pipeline state + independent checks. The producer never trusts an agent's own report: it runs these.

    PY=.venv-media/Scripts/python
    $PY tools/producer/pipeline.py status <slug>                  every stage: PASS / FAIL / WAIVED (+ first reasons) + NEXT
    $PY tools/producer/pipeline.py check <slug> <stage>           one stage, every reason; exit 0 = PASS
    $PY tools/producer/pipeline.py verify <slug> <stage> [..] [-m "note"]   the ONE call after an agent reports: check + log + NEXT
    $PY tools/producer/pipeline.py new <slug>                     start a project (after the research pick)
    $PY tools/producer/pipeline.py approve <slug> script|storyboard "<the user's words>"    ONLY after the user said so in chat
    $PY tools/producer/pipeline.py waive <slug> <stage> "<the user's words>"                ONLY when the user said to skip it
    $PY tools/producer/pipeline.py log <slug> "msg"   ·   list
    $PY tools/producer/pipeline.py prep <slug> "<names + place>"   source video: comments + top-5 article dossier + competitor views, in parallel (~1-2 min, no model)
    $PY tools/producer/pipeline.py start <slug> <stage>          before a stage starts (clock on; verify stops it and stores the minutes)
    $PY tools/producer/pipeline.py spend <slug> <stage> <agent> <tokens> <duration_ms> [tool_uses]   after EVERY agent run (numbers from its
                                                                 task notification "usage" line), retries, QA, animator, analyst, user changes too
    $PY tools/producer/pipeline.py times <slug>  ·  times all    minutes + tokens per stage / every video (usage/<slug>.json)

With a source video (projects/<slug>/source/, tools/media/source.py init) research = the angle file research/crime/angle-<slug>.md.
Stages: research, footage, script, approve_script, voice, storyboard, approve_storyboard, render, editor.
Approvals hold a hash: a changed script, or changed pictures in the edit file, voids them (sound tweaks do not).
Feedback from real TikTok results (insights/FEEDBACK.md): script and storyboard fail until each row that is older than the script's OK is answered.
"""
import hashlib, json, re, subprocess, sys, time, wave
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / "board"), str(ROOT / "tools" / "media"), str(ROOT / "tools" / "capcut"), str(ROOT / "tools" / "insights"), str(ROOT / "tools" / "voice")]
import voscript   # noqa: E402
FLOW = json.loads((ROOT / "config" / "flows" / "crime.json").read_text(encoding="utf-8"))
STAGES = ["research", "footage", "script", "approve_script", "voice", "storyboard", "approve_storyboard", "render", "editor"]
WHO = {"research": "agent crime-researcher", "footage": "agent crime-footage", "script": "agent crime-scriptwriter",
       "approve_script": "USER GATE 1: show script + media_sheet.jpg, wait for an explicit OK, then `approve <slug> script \"...\"`",
       "voice": "you: kokoro_tts.py <slug>, then tools/voice/words.py <slug>",
       "storyboard": "agent crime-editor (crime-animator only for a scene the desk kit can't do), then crime-qa",
       "approve_storyboard": "USER GATE 2: show board_sheet.jpg, wait for an explicit OK, then `approve <slug> storyboard \"...\"`",
       "render": "you: tools/board/render.py <slug> (background)", "editor": "agent crime-editor (CapCut closed), then crime-qa"}
VIS = (1080, 1920)


def rd(p):
    return p.read_text(encoding="utf-8") if p.exists() else ""


def js(p, d=None):
    return json.loads(rd(p)) if p.exists() else d


def pdir(slug):
    return ROOT / "projects" / slug


def state(slug):
    return js(pdir(slug) / "state.json", {"slug": slug, "created": time.strftime("%Y-%m-%d %H:%M"), "approvals": {}, "waived": {}, "attempts": {}, "log": []})


def save(slug, s):
    pdir(slug).mkdir(parents=True, exist_ok=True)
    (pdir(slug) / "state.json").write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding="utf-8")


def log(slug, msg):
    s = state(slug)
    s["log"].append(f"{time.strftime('%m-%d %H:%M')} {msg}")
    save(slug, s)


# ------------------------------------------------------------------ usage: time + tokens of each video -> usage/<slug>.json (kept for later)
USAGE = ROOT / "usage"


def num(x):
    """'120k' | '1.2m' | '98560' -> int."""
    x = str(x).strip().lower().replace(",", "")
    m = {"k": 1e3, "m": 1e6}.get(x[-1:], 1)
    return int(float(x[:-1] if m != 1 else x) * m)


def usage(slug):
    return js(USAGE / f"{slug}.json", {"slug": slug, "created": time.strftime("%Y-%m-%d %H:%M"), "stages": {}, "gates": {}, "totals": {}})


def usage_save(slug, u):
    st = u["stages"].values()
    runs = [r for x in st for r in x.get("runs", [])]
    u["totals"] = dict(agent_runs=len(runs), tokens=sum(r.get("tokens", 0) for r in runs),
                       agent_min=round(sum(r.get("min", 0) for r in runs), 1),
                       stage_min=round(sum(x.get("min", 0) for x in st), 1),
                       gate_wait_min=round(sum(g.get("wait_min", 0) for g in u["gates"].values()), 1),
                       by_agent={})
    for r in runs:
        b = u["totals"]["by_agent"].setdefault(r["agent"], dict(runs=0, tokens=0, min=0.0))
        b["runs"] += 1
        b["tokens"] += r.get("tokens", 0)
        b["min"] = round(b["min"] + r.get("min", 0), 1)
    u["updated"] = time.strftime("%Y-%m-%d %H:%M")
    USAGE.mkdir(exist_ok=True)
    (USAGE / f"{slug}.json").write_text(json.dumps(u, indent=1, ensure_ascii=False), encoding="utf-8")


def section(txt, name):
    m = re.search(rf"^## {re.escape(name)}[^\n]*\n(.*?)(?=^## |\Z)", txt, re.S | re.M)
    return m[1].strip() if m else ""


def words(t):
    return re.sub(r"[^a-z0-9 ]", "", re.sub(r"\s+", " ", t.lower())).split()


def size(p):
    o = subprocess.run([str(ROOT / "bin" / "ffprobe.exe"), "-v", "error", "-select_streams", "v", "-show_entries", "stream=width,height:format=duration",
                        "-of", "json", str(p)], capture_output=True, text=True)
    d = json.loads(o.stdout or "{}")
    s = (d.get("streams") or [{}])[0]
    return (s.get("width"), s.get("height")), float(d.get("format", {}).get("duration") or 0)


def feedback(slug, who, text):
    """Rows of insights/FEEDBACK.md this video has not answered. Feedback newer than the script's OK is for the next video."""
    import insights
    s = state(slug)
    ok = s["approvals"].get("script") or s["waived"].get("approve_script") or {}
    return insights.unanswered(who, text, ok.get("at"))


def news():
    import insights
    n = len(insights.pending())
    if n:
        print(f"INSIGHTS: {n} new TikTok screenshot(s) in insights/ -> agent crime-analyst first, if the script of this video is not written yet")


# ---------------------------------------------------------------- checks: each returns (fails, warnings)
def vrange(slug):
    """Length of the voice. Scripts the user approved before 2026-12-21 18:00 keep the old short length."""
    s = state(slug)
    at = (s["approvals"].get("script") or s["waived"].get("approve_script") or {}).get("at", "9")
    return FLOW["voice_seconds_old" if at < "2026-12-21 18:00" else "voice_seconds"]


def wps(script):
    """Words per second of the script's narrator, pauses included (measured, config voice.presets.*.words_per_s)."""
    V, m = FLOW["voice"], re.search(r"^narrator: *(\w+)", section(script, "Voices"), re.M)
    return V["presets"].get(m[1].lower() if m else V["default_preset"], {}).get("words_per_s", 2.95)


def sites(t):
    return {re.sub(r"^www\.", "", u) for u in re.findall(r"https?://([^/\s)|]+)", t)}


def c_angle(slug):
    f = ROOT / "research" / "crime" / f"angle-{slug}.md"
    t, bad = rd(f), []
    if not t:
        return [f"missing research/crime/angle-{slug}.md (the user gave a source video: facts, what it misses, angles)"], []
    for k in ("Source video:", "Victim adult: yes", "Status:", "Search keywords:", "Angle:"):
        if k not in t:
            bad.append(f"{f.name}: missing '{k}'")
    for h in ("What the video misses", "What the comments say", "Angles", "Best moments", "Facts"):
        if not section(t, h):
            bad.append(f"{f.name}: missing or empty '## {h}'")
    if len(re.findall(r"^### ", section(t, "Angles"), re.M)) < 3:
        bad.append("## Angles needs 3 angles, each under its own ###")
    if len(re.findall(rf"{voscript.TIME}\s*-\s*{voscript.TIME}", section(t, "Best moments"))) < 12:
        bad.append("## Best moments needs 12+ rows with in-out times")
    fx = section(t, "Facts")
    own = voscript.source(slug)
    dom = sites(fx) - sites(own["url"] if own else "")
    if len([l for l in fx.splitlines() if l.startswith("|") and "http" in l]) < 6 or len(dom) < 2:
        bad.append(f"## Facts needs 6+ rows with a URL, from 2+ sites besides the source video (now {len(dom)})")
    return bad, ["already in covered.md"] if slug in rd(ROOT / "research" / "crime" / "covered.md") else []


def c_research(slug):
    if (pdir(slug) / "source").exists():
        import source
        bad, warn = source.check(slug)
        b, w = c_angle(slug)
        return bad + b, warn + w
    for f in sorted((ROOT / "research" / "crime").glob("ideas-*.md"), reverse=True):
        t = rd(f)
        if re.search(rf"^Pick: *{re.escape(slug)} *$", t, re.M):
            break
    else:
        return [f"no research/crime/ideas-*.md with the line 'Pick: {slug}'"], []
    bad, warn = [], []
    row = next((l for l in t.splitlines() if l.startswith("|") and slug in l), "")
    c = [x.strip() for x in row.strip("|").split("|")]
    if len(c) < 7:
        return [f"{f.name}: no score row '| {slug} | trending/old | a | b | footage | twist | total |'"], []
    lane = "old" if c[1].lower().startswith("old") else "trending"
    mx = [v for v in FLOW["score"][lane].values()]
    try:
        v = [int(x) for x in c[2:7]]
    except ValueError:
        return [f"{f.name}: the scores of {slug} are not numbers"], []
    if any(a > m for a, m in zip(v, mx)) or sum(v[:4]) != v[4]:
        bad.append(f"score {v[:4]} (max {mx}) does not add up to {v[4]}")
    if v[4] < FLOW["score"]["min_pick"]:
        bad.append(f"score {v[4]} < {FLOW['score']['min_pick']}: show the user the best 3, never inflate (go on only if the user picks it: waive)")
    for k in ("Anchor clip:", "Victim adult: yes", "Status:", "Search keywords:"):
        if k not in t:
            bad.append(f"{f.name}: missing '{k}'")
    if not re.search(r"Anchor clip:.*https?://", t):
        bad.append("the anchor clip has no URL")
    if slug in rd(ROOT / "research" / "crime" / "covered.md"):
        warn.append("already in covered.md")
    return bad, warn


def c_footage(slug):
    import media
    bad, warn = media.check(slug)
    if not (pdir(slug) / "work" / "media_sheet.jpg").exists():
        bad.append("no work/media_sheet.jpg (media.py sheet)")
    return bad, warn


def c_real(real, own):
    """REAL lines: short, few, and really said at those seconds of the source video."""
    if not own:
        return ["the script has REAL lines but no source video"] if real else []
    bad, S, cs = [], FLOW["source"], voscript.cues(own["srt"])
    (lo, hi), (a, b) = S["real_lines"], S["real_total_s"]
    if not lo <= len(real) <= hi:
        bad.append(f"{len(real)} REAL lines, want {lo}-{hi}")
    tot = sum(r["out"] - r["in"] for r in real)
    if not a <= tot <= b:
        bad.append(f"real voices {tot:.0f}s in total, want {a}-{b}s")
    for r in real:
        at, d = f"REAL {voscript.clock(r['in'])}-{voscript.clock(r['out'])} {r['who']}", r["out"] - r["in"]
        if not .8 <= d <= S["max_clip_s"]:
            bad.append(f"{at}: {d:.1f}s, want 0.8-{S['max_clip_s']}s")
        if r["out"] > own["seconds"]:
            bad.append(f"{at}: after the end of the source video")
        if not r["text"]:
            bad.append(f"{at}: write the exact words in quotes")
        elif voscript.quote_match(cs, r) < .6:
            bad.append(f"{at}: the .srt does not have these words there: '{r['text'][:50]}'")
    return bad


def c_script(slug):
    f = ROOT / "scripts" / f"{slug}.md"
    t = rd(f)
    if not t:
        return [f"missing scripts/{slug}.md"], []
    bad, warn = [], []
    vo, facts = section(t, "Voiceover"), section(t, "Facts")
    for k in ("Flow: crime", "Series:", "Caption:"):
        if k not in t:
            bad.append(f"missing '{k}'")
    if not vo or not facts:
        return bad + ["needs ## Voiceover and ## Facts"], []
    full, own = vo, voscript.source(slug)
    try:
        vo, real = voscript.narration(full), voscript.real_lines(full)      # the text rules below are for our narrator only
    except SystemExit as err:
        return bad + [str(err)], []
    if not vo:
        return bad + ["the narrator says nothing"], []
    bad, warn = [*bad, *c_real(real, own)], []
    n = len(vo.split())
    lo, hi = vrange(slug)
    rs = sum(r["out"] - r["in"] for r in real)
    est = n / wps(t) + rs + .25 * len(real)
    if not lo <= est <= hi:
        bad.append(f"{n} narrator words + {rs:.0f}s real voices = about {est:.0f}s, target {lo}-{hi}s")
    low = vo.lower()
    for b in FLOW["script"]["banned"] + ["according to reports", "reports say", "sources say", "blood", "gore", "corpse", "stabbed to", "dismember"]:
        if b in low:
            bad.append(f"voiceover has '{b}'")
    sents = [s.strip() for s in re.split(r"(?<=[.?!])\s+", vo) if s.strip()]
    if not re.search(r"\b(19|20)\d\d\b", sents[0]):
        bad.append("line 1 needs the date (with year), age, name, what happened and where")
    if not any(s.startswith("But") for s in sents[1:3]):
        bad.append("line 2 or 3 must be the 'But ... camera/photo' turn")
    for s in sents:
        if len(s.split()) > 20:
            warn.append(f"long line ({len(s.split())} words): {s[:60]}...")
    if "—" in vo or " - " in vo:
        bad.append("no dashes in the voiceover")
    turns = sum(bool(re.search(r"\b(But|Then|So|Even|Two|Still)\b", s)) for s in sents)
    if turns < est / 14:
        warn.append(f"only {turns} turns in {est:.0f}s (want one about every 10 s)")
    rows = [l for l in facts.splitlines() if l.startswith("|") and "http" in l]
    dom = {re.sub(r"^www\.", "", u) for u in re.findall(r"https?://([^/\s)|]+)", facts)}
    if len(rows) < 4 or len(dom) < 3:
        bad.append(f"{len(rows)} sourced facts from {len(dom)} sites: need 4+ rows, 3+ different sites")
    if slug.endswith("-part2") or (ROOT / "scripts" / f"{slug}-part2.md").exists():
        warn.append("old two-part format (a -part2 file exists): new stories are one complete video")
    else:
        q = sents[-1]
        if not q.endswith("?"):
            bad.append("the last line must be the CTA: one open question about this case")
        else:
            if re.match(r"(is|are|was|were|do|does|did|can|could|would|will|should|has|have|had)\b", q.lower()):
                bad.append(f"the closing question can be answered with yes or no: {q}")
            if not 5 <= len(q.split()) <= 18:
                warn.append(f"closing question has {len(q.split())} words, want 6-16")
            if voscript.parse(full)[-1][-1][0] == "real":
                bad.append("the video ends on a REAL line: the closing question must be last")
            if len(re.split(r"\n\s*\n", vo.strip())[-1].split()) > len(q.split()):
                warn.append("the closing question should be its own last paragraph")
        if vo.count("?") > 1:
            warn.append("more than one question: keep only the closing one")
    if re.search(r"\b(accused|charged|suspect)\b", low) and not re.search(r"police say|prosecutors say|allegedly|accused of|convicted|pleaded", low):
        bad.append("an accusation without 'police say / accused of / allegedly'")
    bad += [f"## Notes: {x}" for x in feedback(slug, "script", section(t, "Notes"))]
    return bad, warn


def digest(slug, what):
    return hashlib.sha1(section(rd(ROOT / "scripts" / f"{slug}.md"), "Voiceover").encode()).hexdigest()[:12] if what == "script" else __import__("timing").visual_hash(slug)


def approved(slug, what):
    a = state(slug)["approvals"].get(what)
    if not a:
        return [f"waiting for the user's OK on the {what}"], []
    return ([] if a["sha"] == digest(slug, what) else [f"the {what} changed after the OK of {a['at']}: show it again"]), []


def c_voice(slug):
    w = pdir(slug) / "raw-assets" / "voiceover.wav"
    ws = pdir(slug) / "work" / "words.json"
    if not w.exists() or not ws.exists():
        return ["missing raw-assets/voiceover.wav or work/words.json"], []
    bad = []
    with wave.open(str(w)) as f:
        d = f.getnframes() / f.getframerate()
    lo, hi = vrange(slug)
    if not lo <= d <= hi:
        bad.append(f"voice is {d:.1f}s, target {lo}-{hi}s: the scriptwriter trims or extends")
    if ws.stat().st_mtime < w.stat().st_mtime - 1:
        bad.append("words.json is older than the voice: run tools/voice/words.py")
    said = words(" ".join(x["w"] for x in js(ws)))
    want = voscript.all_words(section(rd(ROOT / "scripts" / f"{slug}.md"), "Voiceover"))
    if said != want:
        bad.append("the voice does not match the script any more: make the voice again")
    return bad, []


def c_storyboard(slug):
    f = ROOT / "scripts" / f"{slug}.edit.py"
    if not f.exists():
        return [f"missing scripts/{slug}.edit.py"], []
    try:
        import check as ck
        from timing import Times, load_edit
        bad, warn = ck.check(slug)
        if bad:
            return bad, warn
        e, T = load_edit(slug), Times(slug)
    except SystemExit as err:
        return [str(err)], []
    sh = pdir(slug) / "work" / "board_sheet.jpg"
    if not sh.exists() or sh.stat().st_mtime < f.stat().st_mtime:
        bad.append("work/board_sheet.jpg is missing or older than the edit file: render.py --sheet")
    import media
    known = {r["file"] for r in media.load(slug)}
    used = {Path(d["src"]).name for d in list(e["ITEMS"].values()) + e.get("CLIPS", []) + [p for c in e.get("CLIPS", []) for p in c.get("panels", [])] if d.get("src")}
    own = voscript.source(slug)
    used -= {Path(own["video"]).name} if own else set()      # its source and credit are in source.json
    bad += [f"{n} is used but has no media.json row" for n in sorted(used - known)]
    if not e.get("CLIPS"):
        warn.append("no full-screen real clip")
    elif T(e["CLIPS"][0]["on"]) > 9:
        bad.append("the first full-screen real clip comes after 9 s: the strongest real clip opens the video")
    if not e.get("TITLE"):
        bad.append("no TITLE")
    bad += [f"comment at the top of the edit file: {x}" for x in feedback(slug, "editor", rd(f))]
    if e.get("END_CARD") and not slug.endswith("-part2") and not (ROOT / "scripts" / f"{slug}-part2.md").exists():
        bad.append("END_CARD: one video tells the whole story, end on the picture of the closing question")
    return bad, warn


def c_render(slug):
    sj = pdir(slug) / "work" / "shots.json"
    if not sj.exists():
        return ["no work/shots.json: run tools/board/render.py"], []
    from timing import Times, load_edit, visual_hash
    d, e, bad = js(sj), load_edit(slug), []
    if d.get("sha") not in (None, visual_hash(slug, render=True)):
        bad.append("the pictures in the edit file changed after the render: render again (--only N for one shot)")
    if abs(Times(slug)(e.get("END", "END +1.2")) - d["total"]) > .05:
        bad.append("the video length changed: render again")
    for s in d["shots"]:
        p = pdir(slug) / "work" / s["file"]
        if not p.exists():
            bad.append(f"missing {s['file']}")
            continue
        wh, dur = size(p)
        if wh != VIS:
            bad.append(f"{s['file']} is {wh}, must be 1080x1920 (9:16)")
        if abs(dur - s["dur"]) > .12:
            bad.append(f"{s['file']} is {dur:.2f}s, must be {s['dur']:.2f}s")
    return bad, []


def c_editor(slug):
    w, bad, warn = pdir(slug) / "work" / "capcut", [], []
    rep, dr = js(w / "report.json"), js(w / "draft.json")
    if not rep:
        return ["no draft built: tools/capcut/make_draft.py <slug> --preview --draft \"<name>\""], []
    bad += [f"text outside the TikTok safe zone: {b}" for b in rep.get("safe_zone", [])]
    pv = pdir(slug) / "output" / f"{slug}.mp4"
    if not pv.exists():
        bad.append("no preview output/<slug>.mp4")
    else:
        wh, dur = size(pv)
        if wh != VIS:
            bad.append(f"preview is {wh}, must be 1080x1920 (9:16)")
        if abs(dur - rep["total"]) > .3:
            bad.append(f"preview is {dur:.1f}s, plan is {rep['total']:.1f}s")
        if pv.stat().st_mtime < (pdir(slug) / "work" / "shots.json").stat().st_mtime:
            bad.append("preview is older than the render")
        o = subprocess.run([str(ROOT / "bin" / "ffmpeg.exe"), "-i", str(pv), "-af", "loudnorm=print_format=json", "-vn", "-f", "null", "-"], capture_output=True, text=True).stderr
        m = re.search(r'"input_i" : "(-?[\d.]+)"', o)
        if m and not -18.5 <= float(m[1]) <= -11:
            bad.append(f"loudness {m[1]} LUFS, want about -15")
    if not dr or not dr.get("ok"):
        bad.append("no finished CapCut draft (9:16, no missing media)")
    if not (ROOT / "research" / "crime" / "covered.md").exists() or slug not in rd(ROOT / "research" / "crime" / "covered.md"):
        warn.append("add the story to research/crime/covered.md")
    return bad, warn


CHECK = dict(research=c_research, footage=c_footage, script=c_script, approve_script=lambda s: approved(s, "script"), voice=c_voice,
             storyboard=c_storyboard, approve_storyboard=lambda s: approved(s, "storyboard"), render=c_render, editor=c_editor)


def prep(slug, query):
    """The research a script can do: run the scrapers at the same time, write small files the researcher reads."""
    w = pdir(slug) / "work"
    w.mkdir(parents=True, exist_ok=True)
    med, res = ROOT / ".venv-media" / "Scripts" / "python", ROOT / ".venv" / "Scripts" / "python"
    jobs = {"comments -> work/source_comments.md": ([str(med), "tools/media/source.py", "comments", slug], None),
            f"top 5 articles -> research/crime/dossiers/{slug}.md": ([str(res), "tools/research/web_dossier.py", query, "--slug", slug, "--max", "5"], None),
            "competitor views -> work/prep_competitors.txt": ([str(res), "tools/research/competitors.py", query, f"{query} bodycam", "--shorts", "--n", "10", "--details", "5"], w / "prep_competitors.txt")}
    t0, run_ = time.time(), {}
    for name, (cmd, out) in jobs.items():
        f = open(out, "w", encoding="utf-8") if out else subprocess.DEVNULL
        run_[name] = (subprocess.Popen(cmd, cwd=ROOT, stdout=f, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace"), f)
    for name, (p, f) in run_.items():
        err = p.communicate()[1]
        if f is not subprocess.DEVNULL:
            f.close()
        print(f"{'OK  ' if p.returncode == 0 else 'FAIL'} {name}" + ("" if p.returncode == 0 else f": {err.strip().splitlines()[-1:]}"))
    log(slug, f"prep \"{query}\" ({(time.time() - t0) / 60:.1f} min)")


def run(slug, st):
    w = state(slug)["waived"].get(st)
    if w:
        return "WAIVED", [f"user: \"{w['said']}\" ({w['at']})"], []
    try:
        bad, warn = CHECK[st](slug)
    except SystemExit as e:
        bad, warn = [str(e)], []
    return "FAIL" if bad else "PASS", bad, warn


def nxt(slug):
    for s in STAGES:
        if run(slug, s)[0] == "FAIL":
            return f"NEXT: {s} -> {WHO[s]}"
    return "DONE: every stage passes"


def main():
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    cmd, slug = a[0], a[1] if len(a) > 1 else None
    if cmd == "list":
        for p in sorted((ROOT / "projects").glob("*/state.json")):
            print(p.parent.name, "|", nxt(p.parent.name))
    elif cmd == "new":
        s = state(slug)
        save(slug, s)
        print(f"project {slug} ready | {nxt(slug)}")
        news()
    elif cmd == "status":
        for s in STAGES:
            r, bad, warn = run(slug, s)
            print(f"{r:6} {s:18} " + " · ".join((bad or warn)[:2])[:230])
            if r == "FAIL":
                print(f"NEXT: {s} -> {WHO[s]}")
                break
        else:
            print("DONE: every stage passes")
            u = usage(slug)
            if u["stages"] and "done" not in u:
                mp4 = pdir(slug) / "output" / f"{slug}.mp4"
                u["done"] = time.strftime("%Y-%m-%d %H:%M:%S")
                if mp4.exists():
                    u["video_s"] = round(size(mp4)[1], 1)
                usage_save(slug, u)
        news()
    elif cmd == "prep":
        if len(a) < 3:
            sys.exit('prep <slug> "<names + place>"')
        prep(slug, a[2])
    elif cmd == "start":
        s, u = state(slug), usage(slug)
        for st in a[2:]:
            s.setdefault("started", {})[st] = time.time()
            if st.startswith("approve_"):                    # a user gate: clock runs until approve / waive
                u["gates"].setdefault(st, {})["asked"] = time.strftime("%Y-%m-%d %H:%M:%S")
            else:
                u["stages"].setdefault(st, {}).setdefault("started", time.strftime("%Y-%m-%d %H:%M:%S"))
        save(slug, s)
        usage_save(slug, u)
        log(slug, f"start {' '.join(a[2:])}")
    elif cmd == "spend":
        if len(a) < 6:
            sys.exit("spend <slug> <stage> <agent> <tokens> <duration_ms> [tool_uses]")
        u = usage(slug)
        r = dict(agent=a[3], tokens=num(a[4]), min=round(num(a[5]) / 60000, 1), at=time.strftime("%Y-%m-%d %H:%M:%S"))
        if len(a) > 6:
            r["tool_uses"] = num(a[6])
        u["stages"].setdefault(a[2], {}).setdefault("runs", []).append(r)
        usage_save(slug, u)
        print(f"usage {slug} {a[2]}: {a[3]} {r['tokens']:,} tokens, {r['min']} min | total {u['totals']['tokens']:,} tokens")
    elif cmd == "times":
        files = sorted(USAGE.glob("*.json")) if slug in (None, "all") else [USAGE / f"{slug}.json"]
        for f in files:
            u = js(f, None)
            if not u:
                print(f"{f.stem}: nothing tracked yet (usage/ starts with the next /producer-crime run)")
                continue
            print(f"== {u['slug']}  ({u.get('created')} -> {u.get('updated')})")
            for st in STAGES + sorted(set(u["stages"]) - set(STAGES)):
                x = u["stages"].get(st) or u["gates"].get(st)
                if not x:
                    continue
                runs = x.get("runs", [])
                tok = sum(r.get("tokens", 0) for r in runs)
                mins = x.get("min", x.get("wait_min", 0))
                print(f"  {st:18} {mins:6.1f} min  {tok:>10,} tokens  {len(runs)} agent run(s)  {x.get('result', '')}")
            t = u["totals"]
            print(f"  {'TOTAL':18} {t.get('stage_min', 0):6.1f} min  {t.get('tokens', 0):>10,} tokens  {t.get('agent_runs', 0)} agent run(s)"
                  f"  + {t.get('gate_wait_min', 0)} min waiting for the user" + (f"  | video {u['video_s']} s" if u.get("video_s") else ""))
    elif cmd in ("check", "verify"):
        stages, note, tok = a[2:], "", ""
        if "-k" in stages:
            i = stages.index("-k")
            tok, stages = stages[i + 1], stages[:i] + stages[i + 2:]
        if "-m" in stages:
            i = stages.index("-m")
            note, stages = stages[i + 1], stages[:i]
        fail = False
        for st in stages:
            r, bad, warn = run(slug, st)
            fail |= r == "FAIL"
            print(f"{r} {st}")
            print("\n".join([f"  - {x}" for x in bad] + [f"  (warn) {x}" for x in warn]))
            if cmd == "verify":
                s = state(slug)
                s["attempts"][st] = s["attempts"].get(st, 0) + 1
                t0 = s.get("started", {}).get(st)
                u = usage(slug)
                x = u["stages"].setdefault(st, {})
                if t0:
                    s.setdefault("timing", {})[st] = dict(min=round((time.time() - t0) / 60, 1), tokens=tok)
                    x["min"] = s["timing"][st]["min"]                # wall clock from start to this verify (all attempts)
                    note = f"({s['timing'][st]['min']} min{', ' + tok if tok else ''}) {note}"
                if tok and not x.get("runs"):                        # old style -k: one run with that many tokens
                    x.setdefault("runs", []).append(dict(agent=WHO.get(st, "?").split(" (")[0], tokens=num(tok), min=0))
                x.update(attempts=s["attempts"][st], result=r, ended=time.strftime("%Y-%m-%d %H:%M:%S"))
                usage_save(slug, u)
                save(slug, s)
                log(slug, f"{st} attempt {s['attempts'][st]}: {r} {'; '.join(bad)[:200]} {note}")
                if r == "FAIL" and s["attempts"][st] >= 3:
                    print("  3 attempts used: stop and tell the user what is stuck")
        if cmd == "verify":
            print(nxt(slug))
        sys.exit(fail)
    elif cmd in ("approve", "waive"):
        if len(a) < 4 or not a[3].strip():
            sys.exit(f"{cmd} needs the user's own words from chat, in quotes")
        s, at = state(slug), time.strftime("%Y-%m-%d %H:%M")
        if cmd == "approve":
            if a[2] not in ("script", "storyboard"):
                sys.exit("approve script | storyboard")
            s["approvals"][a[2]] = dict(at=at, said=a[3], sha=digest(slug, a[2]))
        else:
            if a[2] not in ("research", "approve_script", "approve_storyboard"):
                sys.exit("only research and the two user gates can be waived; every other check must pass")
            s["waived"][a[2]] = dict(at=at, said=a[3])
        save(slug, s)
        gate = "approve_" + a[2] if cmd == "approve" else a[2]
        if gate.startswith("approve_"):
            u = usage(slug)
            g = u["gates"].setdefault(gate, {})
            if g.get("asked") and "wait_min" not in g:
                g["wait_min"] = round((time.time() - time.mktime(time.strptime(g["asked"], "%Y-%m-%d %H:%M:%S"))) / 60, 1)
            g.update(answered=time.strftime("%Y-%m-%d %H:%M:%S"), how=cmd)
            usage_save(slug, u)
        log(slug, f"{cmd} {a[2]}: \"{a[3]}\"")
        print(f"{cmd}d {a[2]} | {nxt(slug)}")
    elif cmd == "log":
        log(slug, " ".join(a[2:]))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
