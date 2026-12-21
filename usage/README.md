# usage/ = time + tokens of every video made with /producer-crime

One file per video: `<slug>.json`, written by `tools/producer/pipeline.py` while the producer runs.
- `stages.<stage>`: `min` = wall clock from `start` to the last `verify`, `attempts`, `result`, `runs` = every agent run (agent, tokens, min, tool_uses).
- `gates.approve_script|approve_storyboard`: `wait_min` = how long the video waited for the user's OK.
- `totals`: tokens, agent runs, agent minutes, stage minutes, user wait, `by_agent`. `video_s` = final length.

Look: `.venv-media/Scripts/python tools/producer/pipeline.py times <slug>` or `times all`.
Not counted: the producer's own (main session) tokens; Claude Code keeps them in its session .jsonl files.
Started 2026-12-22; videos before that (Ashley Fish and older) have no data.
