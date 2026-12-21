"""Kokoro TTS (free, local, CPU) -> voiceover for a script, with several speakers and exact line timings.

Runs with the Kokoro environment (installed in D:/kokoro, see config/settings.json voice.kokoro):
    D:/kokoro/venv/Scripts/python tools/voice/kokoro_tts.py <slug>                 full voiceover
    D:/kokoro/venv/Scripts/python tools/voice/kokoro_tts.py <slug> --sample         one line in many voices, to pick
       (horror narrator samples: config voice.kokoro.sample_voices at sample_speed with the storyteller fx)
    D:/kokoro/venv/Scripts/python tools/voice/kokoro_tts.py --sample --flow hunger-game   samples for another flow
       (voices/speed/fx from config/flows/<flow>.json "voice"; slug optional; -> library/voice-samples/<flow>/)
    D:/kokoro/venv/Scripts/python tools/voice/kokoro_tts.py --list                  list voices
A 'Flow: <name>' line under the script title makes config/flows/<name>.json "voice" the narrator default + gaps.

Script (scripts/<slug>.md):
  ## Voices                       optional; speaker: voice speed fx   (fx: none|storyteller|radio|creepy|whisper)
  narrator: female                (or male / any kokoro voice; female|male = the flow's voice preset)
  brother: am_puck 0.9 creepy
  ## Voiceover                    untagged lines = narrator;  [brother] Where are you?  = that speaker
  [REAL 11:03.2-11:05.9 Tyler] "exact words"   a real voice from projects/<slug>/source/: the narrator is silent for exactly that long,
                                  the sound goes to work/real/NN.wav (its own CapCut track, same loudness as the narrator)
Writes projects/<slug>/raw-assets/voiceover.wav (replace it with your own recording any time)
       projects/<slug>/work/voice_lines.json  (every sentence: text, speaker, start, end)  -> align.py uses it
       projects/<slug>/work/voice/NN.wav       (each sentence, for re-takes)
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import voscript   # noqa: E402
FF = str(ROOT / "bin" / "ffmpeg.exe")
CFG = json.loads((ROOT / "config" / "settings.json").read_text(encoding="utf-8"))["voice"]["kokoro"]
SR = 24000


def flow_voice(name=None, md=None):
    """'voice' block of config/flows/<name>.json; name from the script's 'Flow:' line if not given."""
    if not name and md and md.exists():
        head = md.read_text(encoding="utf-8").splitlines()[:12]
        m = next((re.match(r"\s*Flow:\s*([\w-]+)", l) for l in head if re.match(r"\s*Flow:", l)), None)
        name = m.group(1) if m else None
    if not name or name.lower() == "horror":
        return {}
    f = ROOT / "config" / "flows" / f"{name.lower()}.json"
    return json.loads(f.read_text(encoding="utf-8")).get("voice", {}) if f.exists() else {}

FX = {  # ffmpeg audio filters per effect
    "none": None,
    "radio": "highpass=f=350,lowpass=f=3200,acrusher=bits=8:mix=0.25,volume=1.4",
    "creepy": "asetrate=24000*0.86,aresample=24000,atempo=1.08,aecho=0.8:0.7:60|120:0.35|0.2,volume=1.2",
    "whisper": "highpass=f=500,lowpass=f=6000,volume=0.8",
    # horror narrator: warmer low end, softer top, tiny room
    "storyteller": "bass=g=4:f=110,treble=g=-3:f=6500,aecho=0.8:0.35:28|46:0.10|0.06,volume=1.15",
}


def cut_real(src, r, out48, out24, lufs=-15.0):
    """One real voice from the source video: cut, rumble off, brought to the narrator's loudness (peaks limited). Returns its length."""
    cut = ["-ss", f"{r['in']:.3f}", "-t", f"{r['out'] - r['in']:.3f}", "-i", src["video"], "-vn", "-ac", "1"]
    err = subprocess.run([FF, "-hide_banner", *cut, "-af", "highpass=f=90,loudnorm=print_format=json", "-f", "null", "-"], capture_output=True, text=True).stderr
    m = re.search(r'"input_i" : "(-?[\d.]+|-inf)"', err)
    if not m or m[1] == "-inf" or float(m[1]) < -55:
        sys.exit(f"no voice in the source at {voscript.clock(r['in'])}-{voscript.clock(r['out'])}")
    gain = max(-20.0, min(24.0, lufs - float(m[1])))
    n = r["out"] - r["in"]
    af = f"highpass=f=90,volume={gain:.2f}dB,alimiter=limit=0.84:level=false,afade=t=in:d=0.03,afade=t=out:st={max(0, n - .06):.3f}:d=0.06"
    subprocess.run([FF, "-v", "error", "-y", *cut, "-af", af, "-ar", "48000", str(out48)], check=True)
    subprocess.run([FF, "-v", "error", "-y", "-i", str(out48), "-ar", str(SR), str(out24)], check=True)
    return sf.info(str(out48)).duration


def model():
    from kokoro_onnx import Kokoro
    d = Path(CFG["dir"]) / "models"
    return Kokoro(str(d / "kokoro-v1.0.onnx"), str(d / "voices-v1.0.bin"))


def parse(md):
    txt = md.read_text(encoding="utf-8")
    C = dict(CFG, **flow_voice(md=md))
    presets = C.get("presets", {})   # flow voice presets: 'female' / 'male' -> voice, speed, fx
    narr = presets.get(C.get("default_preset")) or dict(voice=C["narrator"], speed=C.get("speed", 1.0),
                                                         fx=C.get("fx", "none"))
    voices = {"narrator": dict(narr)}
    m = re.search(r"## Voices\s*\n(.*?)(\n## |\Z)", txt, re.S)
    if m:
        for line in m.group(1).splitlines():
            mm = re.match(r"\s*([\w-]+)\s*:\s*(\w+)(?:\s+([\d.]+))?(?:\s+(\w+))?", line)
            if mm:
                p = presets.get(mm.group(2).lower())   # 'narrator: male' -> the flow's male preset
                base = dict(p) if p else dict(voice=mm.group(2), speed=1.0, fx="none")
                if mm.group(3):                        # a speed in the script = that speed for every line
                    base["speed"] = float(mm.group(3))
                    base.pop("pace", None)
                if mm.group(4):
                    base["fx"] = mm.group(4)
                voices[mm.group(1).lower()] = base
    C.update({k: voices["narrator"][k] for k in ("gap", "para_gap") if k in voices["narrator"]})
    vo = re.search(r"## Voiceover\s*\n(.*?)\n## ", txt, re.S).group(1).strip()
    items = []          # (speaker, sentence, gap_after)
    for para in voscript.parse(vo):
        for kind, x in para:
            if kind == "real":
                items.append([x, x["text"], C.get("gap", 0.22)])
                continue
            spk = "narrator"
            for part in re.split(r"(\[[\w-]+\])", x):
                tag = re.fullmatch(r"\[([\w-]+)\]", part.strip())
                if tag:
                    spk = tag.group(1).lower()
                    continue
                for s in re.split(r"(?<=[.?!])\s+", part.strip()):
                    if s.strip():
                        items.append([spk, s.strip(), C.get("gap", 0.22)])
                spk = "narrator"
        if items:
            items[-1][2] = C.get("para_gap", 0.45)
    return voices, items


def apply_fx(audio, fx):
    if not FX.get(fx):
        return audio
    r = subprocess.run([FF, "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-af", FX[fx],
                        "-f", "f32le", "-ar", str(SR), "-ac", "1", "-"], input=audio.astype(np.float32).tobytes(),
                       capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slug", nargs="?")
    ap.add_argument("--sample", action="store_true")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--flow")
    a = ap.parse_args()
    k = model()
    if a.list:
        print(" ".join(sorted(k.get_voices())))
        return
    if a.sample and a.flow:
        fv = flow_voice(a.flow) or sys.exit(f"no voice block in config/flows/{a.flow}.json")
        md = ROOT / "scripts" / f"{a.slug}.md" if a.slug else None
        line = (" ".join(s for _, s, _ in parse(md)[1][:2]) if md and md.exists() else
                fv.get("sample_text") or "He finished his shift and got on the train home. Police say he never made it.")
        out = ROOT / "library" / "voice-samples" / a.flow
        out.mkdir(parents=True, exist_ok=True)
        for v in fv.get("sample_voices", [fv.get("narrator", "am_michael")]):
            audio, _ = k.create(line, voice=v, speed=fv.get("speed", 1.0),
                                lang="en-gb" if v.startswith("b") else "en-us")
            sf.write(out / f"{v}.wav", apply_fx(audio, fv.get("fx", "none")), SR)
            print("sample", out / f"{v}.wav")
        return
    pdir = ROOT / "projects" / a.slug
    work = pdir / "work"
    (work / "voice").mkdir(parents=True, exist_ok=True)
    (pdir / "raw-assets").mkdir(parents=True, exist_ok=True)
    voices, items = parse(ROOT / "scripts" / f"{a.slug}.md")

    if a.sample:
        line = " ".join(s for _, s, _ in items[:2])
        out = ROOT / "library" / "voice-samples"
        out.mkdir(exist_ok=True)
        for v in CFG["sample_voices"]:
            audio, _ = k.create(line, voice=v, speed=CFG.get("sample_speed", 0.9),
                                lang="en-gb" if v.startswith("b") else "en-us")
            sf.write(out / f"{v}.wav", apply_fx(audio, "storyteller"), SR)
            print("sample", out / f"{v}.wav")
        return

    chunks, lines, t, nr = [], [], 0.0, 0
    say = [i for i, x in enumerate(items) if x[0] == "narrator"]
    src = voscript.source(a.slug)
    (work / "real").mkdir(exist_ok=True)
    for i, (spk, sent, gap) in enumerate(items):
        if isinstance(spk, dict):                            # a real voice: silence here, its sound is a track of its own
            if not src:
                sys.exit("the script has REAL lines but there is no source video: tools/media/source.py init")
            nr += 1
            dur = cut_real(src, spk, work / "real" / f"real_{nr:02d}.wav", work / "voice" / f"{i + 1:02d}.wav")
            lines.append(dict(text=sent, speaker=spk["who"], start=round(t, 3), end=round(t + dur, 3),
                              real={"n": nr, "in": spk["in"], "out": spk["out"], "file": f"real/real_{nr:02d}.wav"}))
            chunks.append(np.zeros(int((dur + gap) * SR), np.float32))
            t += dur + gap
            print(f"{i + 1:02d} REAL {nr:<4} {dur:4.1f}s  {spk['who']}: {sent[:60]}", flush=True)
            continue
        v = voices.get(spk) or sys.exit(f"speaker '{spk}' has no voice in ## Voices")
        pace = v.get("pace", {}).get("hook" if i in say[:3] else "question" if i == say[-1:][0] else "story", v["speed"]) if spk == "narrator" else v["speed"]
        audio, _ = k.create(sent, voice=v["voice"], speed=pace,
                            lang="en-gb" if v["voice"].startswith("b") else "en-us")
        audio = apply_fx(audio, v["fx"])
        sf.write(work / "voice" / f"{i + 1:02d}.wav", audio, SR)
        dur = len(audio) / SR
        lines.append(dict(text=sent, speaker=spk, start=round(t, 3), end=round(t + dur, 3)))
        chunks += [audio, np.zeros(int(gap * SR), np.float32)]
        t += dur + gap
        print(f"{i + 1:02d} {spk:<9} {dur:4.1f}s  {sent[:60]}", flush=True)
    full = np.concatenate(chunks)
    sf.write(pdir / "raw-assets" / "voiceover.wav", full, SR)
    (work / "voice_lines.json").write_text(json.dumps(lines, indent=1), encoding="utf-8")
    print(f"voiceover.wav {len(full) / SR:.1f}s, {len(lines)} lines")


if __name__ == "__main__":
    main()
