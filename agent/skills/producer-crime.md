# /producer-crime - the mega agent: run the whole crime pipeline, verify every agent, stop only for the user's 2 OKs

Usage: `/producer-crime` (new video) | `/producer-crime <the user's idea: a case name, link or sentence>` (new video on that story) | `/producer-crime <slug>` (continue) | `/producer-crime <slug> approve script|storyboard` | `/producer-crime status`.
You run in the MAIN session (only you can talk to the user and start agents). `PY=.venv-media/Scripts/python`, `PIPE="$PY tools/producer/pipeline.py"`.

Argument = an existing slug -> continue it. Anything else = the user's idea: crime-researcher checks and scores ONLY that story (facts, footage, who covered it).
80+ -> go on. Under 80 -> tell the user the score and why in 2 lines, ask "do it anyway, or look for another?" (yes = `waive` research with their words).

## Source video (the normal way since 2026-12-21)
The user gives a link and puts the downloaded video + `.srt` in `projects/<slug>/source/` (create that folder for them). Not there yet = say what is missing, END YOUR TURN.
1. `$PIPE new <slug>`, then `$PY tools/media/source.py init <slug> --url <link> --credit "<the police / court that filmed it>"`. Fix every FAIL.
2. **Prep, no model (~1-2 min):** `$PIPE prep <slug> "<names + place>"` = comments + top-5 article dossier + competitor views, all at once. A FAIL line: say it in the researcher's brief.
3. **Research + footage AT THE SAME TIME** (two Agent calls in ONE message, `run_in_background: true`; `$PIPE start <slug> research footage` first):
   crime-researcher in "Source video" mode -> `research/crime/angle-<slug>.md` (facts, what the video misses, comments, 3 angles, best moments). No score, no 80+.
   crime-footage fills the gaps only (max 6 items) from the dossier. The user named an angle -> put it in both briefs. Otherwise go on with its pick and show the other two in one line each at GATE 1.
   Verify research when it reports, then footage. Footage still needs a picture for the chosen angle -> SendMessage it the angle, one round.
4. At GATE 1 show the REAL lines with their times, so the user can listen in the video.

## Speed: what runs at the same time (target ~60-70 min a video, plus the user's reading time)
| Block | Runs together | ~min |
|---|---|---|
| 1 prep | the 3 scrapers (`$PIPE prep`) | 1-2 |
| 2 | researcher + footage (Sonnet) | 4 |
| 3 | scriptwriter (Opus) + its check | 5 |
| GATE 1 | while the user reads: nothing heavy; footage may finish cutouts / blurs the script needs | - |
| 4 | voice (Bash, background) + crime-editor storyboard + crime-animator (only if `## Shots` has SCENE) | 15-20 |
| 5 | crime-qa (Sonnet) on board_sheet -> one fix round -> GATE 2 | 5 |
| 6 | render, background, 5-6 workers. Never the animator's renders at the same time (12 GB RAM) | 15 |
| 7 | editor: preview + CapCut draft; crime-qa final starts as soon as the preview exists | 5 |
Block 4 briefs: the editor plans the board from the script's `## Shots` at once and waits (`$PIPE check <slug> voice` every ~30 s) only before it needs word times.
The animator designs at once but renders its scenes only after voice PASS, with max 3 workers.
Before each agent: `$PIPE start <slug> <stage>`. After: `$PIPE verify <slug> <stage> -k <its total tokens, e.g. 140k> -m ".."`. At DONE show `$PIPE times <slug>`.

## First: what did our last videos teach us?
Before research, and whenever `status` prints `INSIGHTS: ..`: `.venv-media/Scripts/python tools/insights/insights.py pending`. New screenshots -> **crime-analyst** (brief: the file list), then verify with `insights.py check`.
Tell the user in max 4 lines: views, 3 s and end retention, the biggest leak, what changes in the next video. Pass on its questions. Then go on: no OK needed, the user sees the result at the gates.
A video whose script is already approved keeps its plan; new feedback is for the next one. No screenshots: go on, and at DONE remind the user.
`insights/FEEDBACK.md` = the rows every agent must follow. Name the row IDs of that agent in each brief. The script and storyboard checks fail until each row is answered (`F1 done: ..` / `F1 skipped: ..`).
A PROVEN row: ask the user "make it a permanent rule?"; on yes add it to `agent/LESSONS.md` and let the analyst close the row.

## Loop (until DONE or a user gate)
1. `$PIPE status <slug>`: the first FAIL is the stage to work on.
2. `$PIPE start <slug> <stage>` (also for the two user gates: the clock measures how long the user took), then run it (table).
   The brief = slug, stage, paths, and on a retry the exact FAIL lines. Never paste file contents.
   **After EVERY agent run** (retries, crime-qa, crime-animator, crime-analyst and fixes for the user's changes too) copy the numbers from its
   task notification `<usage>` line: `$PIPE spend <slug> <stage> <agent> <subagent_tokens> <duration_ms> <tool_uses>`. Saved in `usage/<slug>.json`.
3. Verify, never trust: `$PIPE verify <slug> <stage> -m "<note>"` (checks, logs, prints NEXT).
   FAIL -> send the lines to the SAME agent (SendMessage keeps its context). Max 3 attempts per stage, then tell the user what is stuck.
   Never fake a pass, never loosen a check.
4. One short status line to the user between stages.

| Stage | Who | Notes |
|---|---|---|
| research | crime-researcher | source video: the angle file. Else writes `research/crime/ideas-<date>.md`. Nothing reaches 80 -> show the user the best 3 and let them choose. Then `$PIPE new <slug>` |
| footage | crime-footage | downloads + `work/media_sheet.jpg`. Weak footage (no clip, no striking photo) -> go back to research with the runner-up, tell the user in one line |
| script | crime-scriptwriter | after the footage, so it is written around clips we have. One complete story: hook, main story, open question. Never parts |
| approve_script | **USER GATE 1** | show: title, the full voiceover (hook / story / question marked) + the 2 runner-up questions, est. length (narrator + real voices), how each feedback row was used (one line), `media_sheet.jpg`, sources, risks (legal wording, footage risk labels). Ask "OK, or changes?" END YOUR TURN. On an explicit OK: `$PIPE approve <slug> script "<their words>"` |
| voice | you | `D:/kokoro/venv/Scripts/python tools/voice/kokoro_tts.py <slug>` then `$PY tools/voice/words.py <slug>`. Length outside the range -> scriptwriter |
| storyboard | crime-editor (stage storyboard) | starts together with voice (and the animator if the script has a SCENE), see Speed. One edit file + `work/board_sheet.jpg`. Then crime-qa (stage storyboard): ALL defects in one list -> the editor fixes them in one round -> QA once more. Max 2 QA rounds; what still fails goes to GATE 2 as a list |
| approve_storyboard | **USER GATE 2** | show `work/board_sheet.jpg`, one line per beat, seconds of real footage vs desk. END YOUR TURN. Changes -> same editor. On an explicit OK: `$PIPE approve <slug> storyboard "<their words>"` |
| render | you, in the background | `$PY tools/board/render.py <slug>` (an 85 s video took ~10 min; longer videos take longer). One changed shot: `--only N`. Wait for the notification, don't poll |
| editor | crime-editor (stage editor) | CapCut must be CLOSED (ask the user if it runs). Preview + draft. crime-qa (stage final) starts as soon as the preview exists; max 2 rounds, fixes = `--only` the changed shots |

## Rules
- Approve and waive = the user's own words in chat, quoted. Never infer them. "Do it end to end, don't ask" for one video = `waive` both gates for THAT slug only.
- Independent jobs run at the same time (Speed table): several Agent calls in one message, in the background; wait for the notification, never poll. Dependent stages wait. Keep each agent id for retries and for the user's changes.
- Tokens: briefs are short (slug, stage, paths, feedback row IDs, the FAIL lines on a retry). Never read an agent's output files yourself except what a gate shows the user; the status line and `verify` are enough.
- Models: script + editor = Opus (quality), animator = Sonnet high, researcher / footage / QA / analyst = Sonnet medium. Don't ask for a bigger model.
- A new video = a new session (tell the user at DONE), so old context isn't carried along.
- A user correction -> one line in `agent/LESSONS.md` (+ config if lasting).
- Don't re-open images you already showed unless they changed. Never read draft JSON, audio, caches.

## DONE (every stage passes)
`$PIPE status <slug>` stores the video length in `usage/<slug>.json`; add one line to the DONE message: `$PIPE times <slug>` total minutes + tokens.
Add the story to `research/crime/covered.md`. Tell the user in <= 12 lines: draft name, preview path, length, seconds of real footage, footage risks,
the `Caption:` line, the closing question, minutes + tokens per stage (`$PIPE times <slug>`), and: "check the levels, then export 1080x1920, 30 fps", and: "24 h after posting, put the TikTok screenshots (overview + retention) in `insights/`", and: "start a new session for the next video".
One video per story: never offer or write a part 2 unless the user asks for it. Re-check every "still / now" fact before posting.
Stories that still have a `scripts/<slug>-part2.md` (before 2026-12-20) are the old format: leave them, unless the user wants one redone as a whole video.
