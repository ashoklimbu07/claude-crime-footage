"""Exact start/end of EVERY spoken word (captions, desk moves and sounds all hang on these).

    .venv-media/Scripts/python tools/voice/words.py <slug>

Local speech aligner (faster-whisper small.en, CPU) on each narration line, matched to the script's own words (the
script text always wins; a word the aligner missed is placed between its neighbours). Needs work/voice_lines.json +
work/voice/NN.wav (kokoro_tts.py), or a recorded raw-assets/voiceover.wav with the same lines.
Writes work/words.json [{w, s, e, line}] and prints every line with its times + a WARN for weak lines.
"""
import difflib, json, re, sys
from pathlib import Path
import numpy as np
import soundfile as sf
ROOT = Path(__file__).resolve().parents[2]
NUM = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "ten": "10", "thirty": "30", "24yearold": "24"}


def norm(w):
    w = re.sub(r"[^a-z0-9]", "", w.lower())
    return NUM.get(w, w)


def load16(path):
    a, sr = sf.read(str(path), dtype="float32")
    a = a if a.ndim == 1 else a.mean(1)
    n = int(len(a) * 16000 / sr)
    return np.interp(np.arange(n) * sr / 16000, np.arange(len(a)), a).astype(np.float32)


def main():
    from faster_whisper import WhisperModel
    slug = sys.argv[1]
    work = ROOT / "projects" / slug / "work"
    lines = json.loads((work / "voice_lines.json").read_text(encoding="utf-8"))
    m = WhisperModel("small.en", device="cpu", compute_type="int8")
    out = []
    for li, ln in enumerate(lines):
        a = load16(work / "voice" / f"{li + 1:02d}.wav")
        env = np.sqrt(np.convolve(a ** 2, np.ones(160) / 160, "same"))
        on = np.nonzero(env > 0.06 * env.max())[0]
        t0, t1 = on[0] / 16000, on[-1] / 16000
        pad = np.zeros(4800, np.float32)                     # whisper likes a little silence around a short line
        segs, _ = m.transcribe(np.concatenate([pad, a, pad]), word_timestamps=True, language="en", beam_size=5,
                               condition_on_previous_text=False, initial_prompt=ln["text"])
        hw = [(norm(w.word), w.start - 0.3, w.end - 0.3) for s in segs for w in s.words if norm(w.word)]
        toks = ln["text"].split()
        st, en = [None] * len(toks), [None] * len(toks)
        sm = difflib.SequenceMatcher(None, [norm(t) for t in toks], [h[0] for h in hw], autojunk=False)
        for b in sm.get_matching_blocks():
            for k in range(b.size):
                st[b.a + k], en[b.a + k] = hw[b.b + k][1], hw[b.b + k][2]
        hit = sum(x is not None for x in st)
        st[0], en[-1] = t0, t1
        known = [i for i, x in enumerate(st) if x is not None]
        c = np.cumsum([0] + [len(t) + 1 for t in toks])      # missing words: by letters between the known neighbours
        ks, kx = [c[i] for i in known] + [c[-1]], [st[i] for i in known] + [t1]
        st = [x if x is not None else float(np.interp(c[i], ks, kx)) for i, x in enumerate(st)]
        for i in range(1, len(st)):
            st[i] = min(max(st[i], st[i - 1] + 0.05), t1 - 0.04)
        for i in range(len(toks)):
            nx = st[i + 1] if i + 1 < len(st) else t1
            e = min(en[i], nx) if en[i] else nx
            out.append(dict(w=toks[i], s=round(ln["start"] + st[i], 3), e=round(ln["start"] + max(e, st[i] + 0.05), 3), line=li))
        flag = "" if hit >= 0.7 * len(toks) else f"   WARN only {hit}/{len(toks)} words matched"
        print(f"{li + 1:02d} " + " ".join(f"{o['w']}@{o['s']:.2f}" for o in out[-len(toks):]) + flag, flush=True)
    (work / "words.json").write_text(json.dumps(out), encoding="utf-8")
    print(f"{len(out)} words -> work/words.json")


if __name__ == "__main__":
    main()
