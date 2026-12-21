# File formats (crime flow) - video is ALWAYS 9:16, 1080x1920, 30 fps, TikTok
Safe zone (config `safe_zone`): no text, face or key object in the top 150, bottom 400, right 130, left 60 px.

## 1. scripts/<slug>.md
```
# Title
Flow: crime
Series: CAUGHT ON CAMERA          (one of config series)
Caption: one hook line + full name + city + 4-6 hashtags
## Voices
narrator: female                  (= Bella, the default; the pace is set in config/flows/crime.json)
## Voiceover
Only spoken words. Blank line = longer pause. No headings, no dashes.
[REAL 11:03.2-11:05.9 Tyler] "exact words"     (own line: this piece of the source video plays with its own sound, our narrator is silent)
Hook -> main story with its ending -> last paragraph = one open question (the CTA).
## Facts (claim -> source)
| Claim | Source |                (every claim in the voiceover, with its URL)
## Shots                          (written AFTER the footage: line -> media file -> REAL / DESK / SCENE)
## Notes                          (what we leave out and why; wording limits; 2 runner-up questions; tip line if the case is open;
                                   one line per feedback row: `F1 done: ..` / `F1 skipped: ..`)
```
One file = the whole story. No part 2 (`*-part2.md` files are from the old two-part format).

## 2. scripts/<slug>.edit.py (the edit; plain Python data). Copy the working example: `scripts/jennifer-kesse.edit.py`
A **time** is seconds or a spoken phrase: `"every single frame"` (starts) · `"frame>"` (ends) · `"fence +0.4"` · `"her car #2"` (2nd time said).
A phrase spoken twice without `#n` is an error on purpose. `check.py` lists every problem at once.

| Block | Entries |
|---|---|
| TITLE | `{"lines": [2 short lines], "red": "the red part", "style": "title_typewriter"}` stays on top the whole video (from the end of the hook card; the card has it drawn in) |
| CUT_TRANSITIONS | `{time of the cut: "CapCut transition name"}` = another transition on that one cut (`None` = straight cut, the swoosh sound stays) (names: library/capcut/effects_index.md) |
| BOARD | desk surface: `"oxblood"` \| `"slate"` \| `"steel"` \| `"cork"` (config `look.boards`); missing = old brown `"walnut"` |
| END | last moment: `"END +1.2"` = the end of the voice + a moving hold for the question. `END_CARD` is the old two-part format: leave it out |
| ITEMS | id -> dict(kind, x, y, w, rot, on) in desk units (1080 = one screen width). Kinds + args: top of `tools/board/props.py`. `on` = lands on the desk on that word; without it, it was always there. `video={"in": s, "dur": s, "at": phrase, "hold": True}` = footage plays inside the print |
| MARKS | dict(item, kind=circle/highlight/line/route/paws/sketch/text, on, dur, ...) with u,v = 0..1 of the item |
| PINS, STRINGS | dict(item, at=[u,v], on) · dict(a=[item,[u,v]], b=[item,[u,v]], on, dur) |
| CAMERA | dict(on, item, at=[u,v], fit= item width / screen width, pitch, roll, dur, lead, push, hero=[...]) in time order |
| CLIPS, real voice | dict(real=2, x=.58) = the 2nd REAL line of the script, picture and voice in sync: `on`, `until`, `in` and `credit` come by themselves. `pad=[.2, .3]` = more picture before / after. `src="walk_blur.mp4"` = a piece made with `source.py blur`, still in sync. The sound is added automatically (track `ai_real`), never list it in AUDIO |
| CLIPS, silent source | dict(src="SOURCE", **{"in": 125.4}, on=, until=, x=) = silent picture of the source video at that second. Items too: kind print + src="SOURCE" + video={..}. A still: `source.py frame` |
| CLIPS, hook card | `frame="casefile", tag="CASE FILE  ·  TOWN, ST"`: the clip as a rounded 1:1 card on the BOARD, title in typewriter type above, credit inside (only the hook clips) |
| CLIPS | full-screen real footage: dict(src, item, on, until, x= crop centre 0..1, y=[top, bottom], in=seconds or "sync", speed, credit, transition). With `item`, the camera pushes into that print and it becomes the clip. `name` labels the shot |
| TEXTS | dict(text, style=stamp/name/key, on, until, hl) few words, shown once |
| HL | only used if captions are ever switched on again (config `look.captions.enabled`, off: the user adds captions by hand) |
| SFX, MUSIC | the swoosh on each cut is automatic, never list it here · dict(file= path under library/sfx/, on, vol, dur) · dict(file, start) |
| AUDIO | real 911/court moments: dict(src= file in raw-assets/media, on, in, dur, vol) |

The docstring at the top also answers the editor rows of `insights/FEEDBACK.md`: `F2 done: ..` / `F2 skipped: ..`.

## 3. scripts/<slug>_scenes.py (only if the animator was needed) -> see top of `tools/board/scene.py`

## 4. projects/<slug>/raw-assets/media/media.json: one row per file (file, kind, what, source, credit, risk, people, note), written by `media.py`

## 5. research/crime/ideas-<date>.md
```
| slug | lane | demand or views | heat or gap | footage | twist | total |     lane = trending | old
...
## Candidates   (3, each: the story in 2 lines, Status:, risks, what competitors posted)
## Pick
Pick: <slug>
Victim adult: yes
Status: <convicted / charged / unsolved + the words we may use>
Anchor clip: <what it shows> <URL>
Search keywords: ...
```

## 5b. research/crime/angle-<slug>.md (instead of 5, when the user gave a source video)
```
Source video: <URL>
Victim adult: yes
Status: <convicted / charged + the words we may use>
Search keywords: ...
## What the video misses      facts it leaves out, rushes or gets wrong, each with our source
## What the comments say      | likes | what they say | how we use it |     (opinions, never facts)
## Angles                     3x `### A: <name>`: the idea in 2 lines, the 5-7 moments, why people stay, risk
Angle: A                      (the one we take, and why in one line)
## Best moments               12-20 rows: | 11:03.2-11:05.9 | who | exact words or what is seen | for which angle | logo / caption / blurred child / x of the subject |
## Facts                      | Claim | Source |     6+ rows, 2+ sites besides the source video; what differs from the video is marked DIFFERS
```

## 6. insights/FEEDBACK.md (what our own results taught us) and insights/<slug>/data.json: written by crime-analyst, format in `agent/skills/analyst-crime.md`
