"""Is this PC ready? Shows what is missing and downloads the free parts.

    .venv-media/Scripts/python tools/setup.py          check only
    .venv-media/Scripts/python tools/setup.py --get    download missing free sounds (library/LICENSES.csv), cutout model, voice models
Never downloaded, because the licence does not allow sharing: CapCut sounds (library/sfx/capcut) and interface sounds (library/sfx/ui).
"""
import csv, os, shutil, subprocess, sys, tempfile, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "capcut"))
from common import draft_roots, load_json, settings   # noqa: E402

VOICE = Path(settings()["voice"]["kokoro"]["dir"])
KOKORO = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
MODELS = [(ROOT / "library/models/isnet-general-use.onnx", "https://github.com/danielgatis/rembg/releases/download/v0.0.0/isnet-general-use.onnx"),
          (VOICE / "models/kokoro-v1.0.onnx", KOKORO + "kokoro-v1.0.onnx"),
          (VOICE / "models/voices-v1.0.bin", KOKORO + "voices-v1.0.bin")]


def fetch(url, out, seconds=None):
    """Download to a temp file first (a stopped download leaves nothing behind); sounds are converted to the wanted format."""
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as d:
        tmp = Path(d) / "in.bin"
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "crime-footage-setup/1.0"}), timeout=120) as r, open(tmp, "wb") as f:
            shutil.copyfileobj(r, f)
        if seconds:
            conv = Path(d) / out.name
            subprocess.run([str(ROOT / "bin/ffmpeg.exe"), "-v", "error", "-y", "-i", str(tmp), "-t", str(seconds), str(conv)], check=True)
            tmp = conv
        os.replace(tmp, out)


def main():
    get, bad = "--get" in sys.argv, 0

    def row(ok, what, fix=""):
        nonlocal bad
        bad += not ok
        print(("OK      " if ok else "MISSING ") + what + ("" if ok else f"  ->  {fix}"))

    for f in ("ffmpeg.exe", "ffprobe.exe"):
        row((ROOT / "bin" / f).exists(), f"bin/{f}", "README step 2")
    row((ROOT / ".venv/Scripts/yt-dlp.exe").exists(), ".venv (yt-dlp)", "README step 3")
    row((ROOT / ".venv-media/Scripts/python.exe").exists(), ".venv-media (picture + video tools)", "README step 3")
    row((VOICE / "venv/Scripts/python.exe").exists(), f"voice: {VOICE}/venv", "README step 3")

    with open(ROOT / "library/LICENSES.csv", encoding="utf-8") as f:
        sounds = [(ROOT / r["file"], r["url"], r["seconds"]) for r in csv.DictReader(f) if r["url"]]
    for out, url, sec in [(a, b, None) for a, b in MODELS] + sounds:
        if not out.exists() and get:
            print("getting", out.name, flush=True)
            try:
                fetch(url, out, sec)
            except Exception as e:
                print("  failed:", e)
    for out, _ in MODELS:
        row(out.exists(), out.name, "run again with --get")
    left = [o.name for o, _, _ in sounds if not o.exists()]
    row(not left, f"free sounds ({len(sounds) - len(left)}/{len(sounds)})", "run again with --get")

    swoosh = load_json(str(ROOT / "config/flows/crime.json"))["look"]["transition"]["sfx"]
    left = [s for s in swoosh if not (ROOT / "library/sfx" / s).exists()]
    row(not left, "swoosh sounds", f"put your own files in library/sfx/: {', '.join(left)}")
    row(bool(draft_roots()), "CapCut draft folder", "install CapCut desktop, or set capcut.draft_roots in config/settings.local.json")
    lib = load_json(str(ROOT / "library/capcut/effects.json"), {})
    row((ROOT / "library/capcut/prototypes.json").exists() and "Left" in lib.get("transition", {}), "CapCut samples", "README step 5")
    print("\nREADY: open Claude Code here and type /producer-crime" if not bad else f"\n{bad} thing(s) missing")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
