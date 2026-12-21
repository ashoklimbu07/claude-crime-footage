# Crime Footage Agent

AI agents for [Claude Code](https://claude.com/claude-code) that turn a real crime case into a 2:00-2:30 vertical TikTok video.

You give an idea (or nothing). You get a **CapCut draft**: real footage, voiceover, transitions and sound, ready for your final touch.

- Always 9:16, 1080x1920, 30 fps
- Real photos, clips and documents on an "investigation desk" with a moving camera
- Every fact and every clip keeps its source
- One complete story per video: hook, main story, then an open question that makes people want to answer

## Example

[![Example video, click to play with sound](docs/demo/demo.gif)](docs/demo/demo.mp4)

**[Play 28 seconds with sound](docs/demo/demo.mp4)**. This is the start of an 84 second demo about the 2006 disappearance of Jennifer Kesse.

<sub>Photo and alert: FBI. Footage: Orlando Police Department. Maps: USGS. Music: "Ghost Story" by Kevin MacLeod, [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/).</sub>

## How it works

```mermaid
flowchart TD
    A["You: /producer-crime"] --> B["Researcher: finds and scores a story"]
    B --> C["Footage: downloads real clips, photos, documents"]
    C --> D["Scriptwriter: hook, whole story, open question"]
    D --> E{"You approve the script"}
    E --> F["Voice"]
    F --> G["Editor: plans every shot, QA checks it"]
    G --> H{"You approve the storyboard"}
    H --> I["Render"]
    I --> J["Editor: preview + CapCut draft, QA checks it"]
    J --> K["You: captions, export, post"]
    K --> L["Analyst: reads your TikTok screenshots"]
    L -- "feedback for the next video" --> A
```

You approve **2 times** per video. The producer checks every step and sends failed work back, up to 3 times.

| Agent | Job |
|---|---|
| Producer | Runs everything, talks to you |
| Researcher | Finds a story with real footage and scores it (80+ to pass) |
| Footage | Finds and downloads the real material, with sources |
| Scriptwriter | Writes the voiceover around that footage |
| Editor | Camera moves, cuts, text, sound, CapCut draft |
| Animator | Makes a small scene, only when footage can't show it |
| QA | Checks the storyboard and the final video |
| Analyst | Reads your TikTok screenshots, finds where viewers leave, tells the other agents what to change next time |
| TikTok caption | Works on its own: writes the post description and 5 hashtags from the script and real search data |

## What you need

- Windows 10 or 11, 12 GB RAM or more
- [Claude Code](https://claude.com/claude-code) with a plan that includes Opus
- [Python 3.14](https://www.python.org/downloads/) (the version this was built with) and [Git](https://git-scm.com/)
- [CapCut desktop](https://www.capcut.com/)
- [FFmpeg](https://www.gyan.dev/ffmpeg/builds/) ("release essentials")

No API keys. The voice (Kokoro) runs free on your PC.

## Setup (once)

Run the commands in PowerShell.

**1. Get the project**
```powershell
git clone https://github.com/ashoklimbu07/claude-crime-footage.git
cd claude-crime-footage
```

**2. Add FFmpeg:** make a folder `bin` and copy `ffmpeg.exe` and `ffprobe.exe` into it.

**3. Install the Python parts**
```powershell
python -m venv .venv
.venv\Scripts\python -m pip install yt-dlp

python -m venv .venv-media
.venv-media\Scripts\python -m pip install -r requirements-media.txt

python -m venv D:\kokoro\venv
D:\kokoro\venv\Scripts\python -m pip install kokoro-onnx soundfile
```
No `D:` drive? Use another folder, then replace `D:/kokoro` in `config/settings.json`, `AGENTS.md` and `agent/skills/producer-crime.md`.

**4. Download the free sounds and models** (about 600 MB)
```powershell
.venv-media\Scripts\python tools\setup.py --get
```

**5. Teach it your CapCut:** make one small draft with a photo, a video, a sound, a text, and the transition **Left** between two clips. Close CapCut, then run:
```powershell
.venv-media\Scripts\python tools\capcut\harvest.py
```

**6. Add two swoosh sounds** of your own (CapCut's can't be shared here):
`library/sfx/capcut/cc_swish_whoosh.mp3` and `library/sfx/capcut/cc_fuwa_swipe.mp3`

**7. Check**
```powershell
.venv-media\Scripts\python tools\setup.py
```
It lists anything missing. `READY` means you can start.

If CapCut saves drafts in a custom folder, create `config/settings.local.json`:
```json
{ "capcut": { "draft_roots": ["D:/My CapCut Drafts"] } }
```

## Make a video

Open Claude Code in this folder and type:

| You want | Type |
|---|---|
| A new video, no idea | `/producer-crime` |
| A video on your idea | `/producer-crime <case name, link or sentence>` |
| To continue one | `/producer-crime <video name>` |
| To see progress | `/producer-crime status` |
| The TikTok description + 5 hashtags | `/caption-tiktok-crime <video name>` |
| To learn from a posted video | put TikTok screenshots in `insights/`, then `/analyst-crime` |

At each approval, answer "OK" or say what to change. **Close CapCut** before the draft is written. Then open the draft, add captions, export and post.

## Folders

| Folder | What is in it |
|---|---|
| `.claude/` | The agents and slash commands |
| `agent/` | How each agent works, and the rules learned so far |
| `config/` | Voice, look, sound and text settings |
| `tools/` | The Python tools |
| `insights/` | Your TikTok screenshots, the measured numbers and the feedback. They stay on your PC |
| `library/` | Sounds and models (only the source list is on GitHub) |
| `projects/`, `scripts/`, `research/` | Your videos. They stay on your PC |

## Good to know

- **Status:** the tools have made one full demo video. The agents have not yet run a whole video on their own.
- **Footage rights are yours to check.** Each clip is saved with its source and a risk label.
- **Sound credits:** see `library/LICENSES.csv`. Some music needs a credit in your post.
- People who are not convicted are always "accused", and minors are never shown. Keep it that way.
