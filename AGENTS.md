# Crime Footage Agent: real footage + investigation desk -> CapCut draft (TikTok, 9:16)

2:00-2:30 vertical true-crime videos built on ONE long source video the user hands over: very short real clips with their real voices, our narrator and our angle in between,
animation for what no camera saw. A real camera moves over an investigation desk (photos, documents, maps);
prints become full-screen real footage. The editor does most of the work. Never edit sibling projects from here.
**Format: always 9:16, 1080x1920, 30 fps, TikTok safe zone** (`config/flows/crime.json`).

## Start
`/producer-crime` = new video · `/producer-crime <slug>` = continue. The producer runs in the main session and starts the agents.
`/caption-tiktok-crime <project>` = the TikTok post description + 5 hashtags, copy-paste. Independent of the producer.
`/analyst-crime` = the user put TikTok screenshots in `insights/`: measure them, write the feedback for the next video. The producer also does this by itself.
The user's video + .srt go in `projects/<slug>/source/`. No source video = the old way: the footage agent finds everything.
State of a video: `.venv-media/Scripts/python tools/producer/pipeline.py status <slug>`

## Chat replies
Direct, clear, simple, short. Lead with the answer, then only what the user needs to act on.

## Map
| Need | Where |
|---|---|
| How each step works (one file per agent) | `agent/skills/*.md` |
| Agents (model, tools) / slash commands | `.claude/agents/*.md` / `.claude/skills/` |
| Script, edit-file, media, ideas formats | `agent/FORMAT.md` |
| Rules learned from mistakes | `agent/LESSONS.md` |
| Results of posted videos + feedback for the next one | `insights/` (`README.md`, `FEEDBACK.md`), `tools/insights/insights.py` |
| Settings: voice, score, look, sound, safe zone / text styles | `config/flows/crime.json` / `config/styles.json` |
| Pipeline + checks | `tools/producer/pipeline.py` |
| Desk: checker, renderer, animated scenes | `tools/board/{check,render,scene}.py` |
| Source video: transcript, comments, word times, blur | `tools/media/source.py` |
| Footage with sources, cutouts | `tools/media/{media,cutout}.py` |
| Voice, REAL lines, word times | `tools/voice/{kokoro_tts,voscript,words}.py` |
| Preview + CapCut draft | `tools/capcut/make_draft.py` |
| Research tools, ideas, covered stories | `tools/research/`, `research/crime/` |
| What we learned from the competitors and the editing guide | `reference/analysis/` |
| Worked example (local, not on GitHub) | `scripts/jennifer-kesse.{md,edit.py}` |
| Time + tokens of each video (per stage, per agent, user wait) | `usage/<slug>.json`, `pipeline.py times <slug>\|all` |
| Plan, open points / setup of a new PC | `docs/PLAN.md` / `README.md`, `tools/setup.py` |

Python: `.venv-media/Scripts/python` for our tools · `.venv/Scripts/python` for `tools/research/` · `D:/kokoro/venv/Scripts/python` for the voice.
ffmpeg/ffprobe = `bin/`, yt-dlp = `.venv/Scripts/`. `.venv` and `bin` are links to a sibling project: don't install into them.

## Token rules
- Reference videos: never watch one in full. Use captions/transcript + one contact sheet of frames per video.
- Never read draft JSON, audio or caches. Don't read tool source unless the tool fails.
