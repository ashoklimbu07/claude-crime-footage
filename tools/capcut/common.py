"""Shared helpers: config, paths, ids, time units, draft lookup. Keep tiny and dependency-free."""
import json, os, re, subprocess, uuid, shutil, datetime, glob

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
US = 1_000_000  # CapCut time unit: microseconds


def p(*parts):
    return os.path.join(ROOT, *parts)


def load_json(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path, "rb") as f:
        raw = f.read()
    try:
        return json.loads(raw.decode("utf-8-sig"))
    except UnicodeDecodeError:  # vendor scripts on Windows may write cp1252
        return json.loads(raw.decode("cp1252"))


def save_json(path, data, compact=False):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        if compact:
            json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        else:
            json.dump(data, f, ensure_ascii=False, indent=2)


def settings():
    s = load_json(p("config", "settings.json"), {})
    local = load_json(p("config", "settings.local.json"), {})  # optional per-machine overrides
    _merge(s, local)
    return s


def _merge(a, b):
    for k, v in b.items():
        if isinstance(v, dict) and isinstance(a.get(k), dict):
            _merge(a[k], v)
        else:
            a[k] = v


def expand(path):
    return os.path.normpath(os.path.expandvars(path))


def draft_roots():
    return [expand(r) for r in settings()["capcut"]["draft_roots"] if os.path.isdir(expand(r))]


def find_draft(name):
    """Return the draft folder for a draft name. Tolerates case and -/_/space differences."""
    name = name.strip().strip('"').replace("file:///", "")
    if os.path.isfile(os.path.join(name, "draft_content.json")):   # a full folder path was given
        return os.path.abspath(name)
    name = os.path.basename(os.path.normpath(name)) or name
    norm = lambda s: re.sub(r"[\s_\-]", "", s.lower())
    hits = []
    for r in draft_roots():
        for d in os.listdir(r):
            full = os.path.join(r, d)
            if os.path.isfile(os.path.join(full, "draft_content.json")):
                if d == name:
                    return full
                if norm(d) == norm(name):
                    hits.append(full)
    if len(hits) == 1:
        return hits[0]
    if hits:
        raise SystemExit(f"Ambiguous draft name '{name}': {hits}")
    raise SystemExit(f"Draft '{name}' not found in {draft_roots()}. Create it with: python tools/capcut/new_draft.py <name>  (CapCut closed).")


def timeline_files(draft_dir):
    """All copies of the timeline JSON CapCut keeps (root + main timeline + backups)."""
    files = [os.path.join(draft_dir, "draft_content.json")]
    proj = load_json(os.path.join(draft_dir, "Timelines", "project.json"))
    if proj:
        tdir = os.path.join(draft_dir, "Timelines", proj["main_timeline_id"])
        files.append(os.path.join(tdir, "draft_content.json"))
    return [f for f in files if os.path.exists(f)]


def new_id():
    u = str(uuid.uuid4()).upper()
    # CapCut style: lowercase 3rd group, e.g. 7E88804A-D0DA-4b26-8979-EC460987218E
    parts = u.split("-")
    parts[2] = parts[2].lower()
    return "-".join(parts)


def sec(x):
    return int(round(float(x) * US))


def tool(name):
    """Path to ffmpeg/ffprobe: project bin/ first, then PATH."""
    local = p("bin", name + (".exe" if os.name == "nt" else ""))
    return local if os.path.exists(local) else (shutil.which(name) or name)


def probe(path):
    """(duration_seconds, width, height, has_audio) via ffprobe (falls back to parsing `ffmpeg -i`)."""
    if not os.path.exists(tool("ffprobe")) and not shutil.which("ffprobe"):
        err = subprocess.run([tool("ffmpeg"), "-hide_banner", "-i", path], capture_output=True, text=True).stderr
        m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", err)
        dur = int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else 0.0
        v = re.search(r"Video: .*?(\d{2,5})x(\d{2,5})", err)
        return dur, int(v[1]) if v else 0, int(v[2]) if v else 0, "Audio:" in err
    out = subprocess.run([tool("ffprobe"), "-v", "error", "-show_entries",
                          "format=duration:stream=codec_type,width,height", "-of", "json", path],
                         capture_output=True, text=True).stdout
    j = json.loads(out or "{}")
    dur = float(j.get("format", {}).get("duration") or 0)
    w = h = 0
    has_audio = False
    for s in j.get("streams", []):
        if s.get("codec_type") == "video" and not w:
            w, h = s.get("width", 0), s.get("height", 0)
        if s.get("codec_type") == "audio":
            has_audio = True
    return dur, w, h, has_audio


def now_stamp():
    return datetime.datetime.now().strftime("%Y%m%d-%H%M%S")


def capcut_running():
    if os.name != "nt":
        return False
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq CapCut.exe"], capture_output=True, text=True).stdout
    return "CapCut.exe" in out


def flow_config(script_path):
    """Per-flow overrides for a script: its 'Flow: <name>' line (first 12 lines) -> config/flows/<name>.json.
    No Flow line (or 'horror') -> {} = the horror defaults in channel.json/settings.json."""
    try:
        with open(script_path, encoding="utf-8") as fh:
            head = [next(fh, "") for _ in range(12)]
    except OSError:
        return {}
    for line in head:
        m = re.match(r"\s*Flow:\s*([\w-]+)", line)
        if m and m.group(1).lower() != "horror":
            return load_json(p("config", "flows", m.group(1).lower() + ".json"), {}) or {}
    return {}
