"""The ## Voiceover section: narrator lines + REAL lines (a real voice cut from the source video). Standard library only: used by every venv.

A REAL line stands on its own line:   [REAL 11:03.2-11:05.9 Tyler] "She had a gun in her drawer."
    = that stretch of projects/<slug>/source/ plays with its own sound, the narrator is silent. Times are times of the source video.
"""
import json, re
from difflib import SequenceMatcher
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
TIME = r"(?:\d+:)?(?:\d+:)?\d+(?:\.\d+)?"
REAL = re.compile(rf"^\s*\[REAL\s+({TIME})\s*-\s*({TIME})\s+([^\]]+?)\s*\]\s*(.*?)\s*$")


def sec(x):
    s = 0.0
    for p in str(x).split(":"):
        s = s * 60 + float(p)
    return s


def clock(t):
    return f"{int(t // 60)}:{t % 60:04.1f}"


def words(t):
    return re.sub(r"[^a-z0-9 ]", "", re.sub(r"\s+", " ", t.lower())).split()


def parse(vo):
    """[paragraph, ...]; paragraph = [("say", text) | ("real", {in, out, who, text}), ...] in spoken order"""
    out = []
    for para in re.split(r"\n\s*\n", vo.strip()):
        cur = []
        for line in para.splitlines():
            if line.lstrip().startswith("[REAL"):
                m = REAL.match(line)
                if not m:
                    raise SystemExit(f"bad REAL line: {line.strip()[:90]}   want: [REAL 11:03.2-11:05.9 Name] \"exact words\"")
                cur.append(("real", {"in": sec(m[1]), "out": sec(m[2]), "who": m[3], "text": m[4].strip().strip('"\u201c\u201d').strip()}))
            elif line.strip():
                if cur and cur[-1][0] == "say":
                    cur[-1] = ("say", cur[-1][1] + " " + line.strip())
                else:
                    cur.append(("say", line.strip()))
        if cur:
            out.append(cur)
    return out


def narration(vo):
    """Only what our narrator says, paragraphs kept."""
    return "\n\n".join(p for p in (" ".join(x for k, x in para if k == "say") for para in parse(vo)) if p)


def real_lines(vo):
    return [x for para in parse(vo) for k, x in para if k == "real"]


def all_words(vo):
    return words(" ".join(x if k == "say" else x["text"] for para in parse(vo) for k, x in para))


# ------------------------------------------------------------------ the source video
def source(slug):
    """source.json with absolute paths, or None (a video without a source video)."""
    d = ROOT / "projects" / slug / "source"
    if not (d / "source.json").exists():
        return None
    s = json.loads((d / "source.json").read_text(encoding="utf-8"))
    return dict(s, video=str(d / s["video"]), srt=str(d / s["srt"]))


def cues(path):
    """[(start, end, text)]; the rolling double lines of YouTube auto captions are removed."""
    raw, out, last = Path(path).read_bytes(), [], None
    try:
        t = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        t = raw.decode("cp1252", "replace")
    for b in re.split(r"\r?\n[ \t]*\r?\n", t):
        ls = [x.strip() for x in b.strip().splitlines()]
        i = next((i for i, x in enumerate(ls) if "-->" in x), None)
        if i is None:
            continue
        a, z = [sec(x.strip().split()[0].replace(",", ".")) for x in ls[i].split("-->")]
        for x in ls[i + 1:]:
            x = re.sub(r"<[^>]+>", "", x).strip()
            if x and x != last:
                out.append((a, z, x))
                last = x
    return out


def quote_match(cs, r):
    """0..1: how much of the quote the subtitles really have around those seconds."""
    q = words(r["text"])
    have = [w for a, z, x in cs if z > r["in"] - 2 and a < r["out"] + 2 for w in words(x)]
    return sum(b.size for b in SequenceMatcher(None, q, have, autojunk=False).get_matching_blocks()) / max(1, len(q))
