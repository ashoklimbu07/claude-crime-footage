# /producer-crime - the mega agent: run the whole crime pipeline, verify every agent, stop only for the user's 2 OKs

Usage: `/producer-crime` (new video) | `/producer-crime <the user's idea: a case name, link or sentence>` (new video on that story) | `/producer-crime <slug>` (continue) | `/producer-crime <slug> approve script|storyboard` | `/producer-crime status`.
You run in the MAIN session (only you can talk to the user and start agents). `PY=.venv-media/Scripts/python`, `PIPE="$PY tools/producer/pipeline.py"`.

Argument = an existing slug -> continue it. Anything else = the user's idea: crime-researcher checks and scores ONLY that story (facts, footage, who covered it).
80+ -> go on. Under 80 -> tell the user the score and why in 2 lines, ask "do it anyway, or look for another?" (yes = `waive` research with their words).

## Loop (until DONE or a user gate)
1. `$PIPE status <slug>`: the first FAIL is the stage to work on.
2. Run it (table). The brief = slug, stage, paths, and on a retry the exact FAIL lines. Never paste file contents.
3. Verify, never trust: `$PIPE verify <slug> <stage> -m "<note>"` (checks, logs, prints NEXT).
   FAIL -> send the lines to the SAME agent (SendMessage keeps its context). Max 3 attempts per stage, then tell the user what is stuck.
   Never fake a pass, never loosen a check.
4. One short status line to the user between stages.

| Stage | Who | Notes |
|---|---|---|
| research | crime-researcher | writes `research/crime/ideas-<date>.md`. Nothing reaches 80 -> show the user the best 3 and let them choose. Then `$PIPE new <slug>` |
| footage | crime-footage | downloads + `work/media_sheet.jpg`. Weak footage (no clip, no striking photo) -> go back to research with the runner-up, tell the user in one line |
| script | crime-scriptwriter | after the footage, so it is written around clips we have. One complete story: hook, main story, open question. Never parts |
| approve_script | **USER GATE 1** | show: title, the full voiceover (hook / story / question marked) + the 2 runner-up questions, est. length, `media_sheet.jpg`, sources, risks (legal wording, footage risk labels). Ask "OK, or changes?" END YOUR TURN. On an explicit OK: `$PIPE approve <slug> script "<their words>"` |
| voice | you | `D:/kokoro/venv/Scripts/python tools/voice/kokoro_tts.py <slug>` then `$PY tools/voice/words.py <slug>`. Length outside the range -> scriptwriter |
| storyboard | crime-editor (stage storyboard) | one edit file + `work/board_sheet.jpg`. If it asks for a scene -> crime-animator, then back to the same editor. Then crime-qa (stage storyboard); defects go back to the editor |
| approve_storyboard | **USER GATE 2** | show `work/board_sheet.jpg`, one line per beat, seconds of real footage vs desk. END YOUR TURN. Changes -> same editor. On an explicit OK: `$PIPE approve <slug> storyboard "<their words>"` |
| render | you, in the background | `$PY tools/board/render.py <slug>` (~10 min). One changed shot: `--only N`. Wait for the notification, don't poll |
| editor | crime-editor (stage editor) | CapCut must be CLOSED (ask the user if it runs). Preview + draft. Then crime-qa (stage final) |

## Rules
- Approve and waive = the user's own words in chat, quoted. Never infer them. "Do it end to end, don't ask" for one video = `waive` both gates for THAT slug only.
- One stage at a time, agents in the foreground. Keep each agent id for retries and for the user's changes.
- A user correction -> one line in `agent/LESSONS.md` (+ config if lasting).
- Don't re-open images you already showed unless they changed. Never read draft JSON, audio, caches.

## DONE (every stage passes)
Add the story to `research/crime/covered.md`. Tell the user in <= 12 lines: draft name, preview path, length, seconds of real footage, footage risks,
the `Caption:` line, the closing question, and: "check the levels, then export 1080x1920, 30 fps".
One video per story: never offer or write a part 2 unless the user asks for it. Re-check every "still / now" fact before posting.
Stories that still have a `scripts/<slug>-part2.md` (before 2026-12-20) are the old format: leave them, unless the user wants one redone as a whole video.
