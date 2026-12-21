# /editor-crime <slug> - the main agent: voice + real footage -> edit file -> CapCut draft

Read: `agent/FORMAT.md` section 2, `scripts/<slug>.md`, `research/crime/angle-<slug>.md` (Best moments, when there is a source video), `media.json` notes, `work/media_sheet.jpg` (once), and the worked example `scripts/jennifer-kesse.edit.py`.
Item kinds: first 15 lines of `tools/board/props.py`. Don't read other tool source unless a tool fails. `PY=.venv-media/Scripts/python`.
**Speed (storyboard):** you start while the voice is still being made. Plan the beats and prints from the script's `## Shots` at once; before you need word times,
run `$PY tools/producer/pipeline.py check <slug> voice` and wait (`sleep 30`, then again) until it passes. A QA defect list comes as ONE list: fix all of it in one round.

Feedback: if `insights/FEEDBACK.md` exists, read it. Rows with who = editor come from our own results: follow them, also where they change the defaults below (never against
`agent/LESSONS.md`). Answer each in the docstring of the edit file: `F2 done: <how>` or `F2 skipped: <why>`.

## The look (from the user's editing guide)
- **BOARD** (user 2026-12-22): the desk surface, one per video, from config `look.boards` (oxblood felt, slate, steel, cork; never the old brown walnut).
  Pick the one that fits the story; never the same as the previous video (look at the last `scripts/*.edit.py`). The hook card lies on the same board.
One investigation desk, one real camera moving over it. Photos, documents, maps, a phone, all lying on dark wood under a lamp. The camera pushes into a print
and the print BECOMES the full-screen real clip, then we are back on the desk. Footage black-and-white or cold; **yellow = evidence, red = danger / the key mark**.
- **One hero per line.** The thing the voice names is in the middle, sharp and lit; the rest dims by itself.
- **On the word.** Every landing, circle, highlight, pin and cut sits on the spoken word that names it, never "around" it.
- **Never still, never busy.** Slow drift always; a new framing every 1.5-3 s (hook: every 1-2 s); no framing longer than 4 s. Vary: wide / close / tilted / flat, left / right.
- **Show once.** Never the same fact in a document and as big text. 6-10 big texts per video, 1-4 words.
- **Real first.** A full-screen real clip opens the video (frame 0 is already the striking one), and returns every 10-15 s. Aim for 35-60% of the time on real
  moving footage (full screen or playing inside a print), never under 25%.

## With a source video: short real clips, our edit around them
2:00-2:30. The story moves between three kinds of picture; never more than ~8 s of the same kind:
1. **REAL lines** (the person speaks): full screen, `dict(real=n, x=..)`, always in sync, never other people's lips over a voice. A 911 call has no picture: play it over the desk (phone, map, wave).
   Give each one a frame of ours: the desk camera pushes into his print and it starts to speak, or a 1-4 word key text of the claim ("SHE HAD A GUN").
2. **Silent pieces** under the narrator: `src="SOURCE"`, 1.5-3 s, a new one or a new crop each time. Max 6 s in one go. Never the same piece twice, except as the echo at the end.
3. **Desk + animated scenes** for everything no camera saw. This is our own work, at least a third of the video: his version drawn, then the evidence drawn over it. Up to 8 scenes, 2-5 s each (`SCENE NEEDED`).
- Only raw footage: never the source video's title cards, maps, graphics, sponsor or donation screens. Its captions burned into the picture: crop them out (`x`, `y`) or take another second.
- 16:9 to 9:16 keeps only a third of the width: check on a `--still` that the speaker's whole face is inside. Too soft full screen = play it inside a print.
- **Children: only with the face blurred in every frame.** Look at the first, middle and last frame of each such clip. Any open face: `source.py blur`, or drop it. No zoom into a child. List these seconds in your report.
- No body, no blood, no wound: also not at the edge of a crop.

## The hook (first ~8 s): the part that decides everything
0. (user 2026-12-22) **Case-file hook card**: the opening real clips (the first ~5 s) get `frame="casefile", tag="CASE FILE  ·  <TOWN>, <STATE>"`:
   a 1:1 crop (burned captions out) as a rounded card with a yellow frame, lying on the video's BOARD; the title above in typewriter type,
   its red line on yellow tape; credit inside the card. Same card and font every video; only the board changes. TITLE gets `"style": "title_typewriter"`.
   Check the first, middle and last frame of each card: the square shows more of the picture than a 9:16 crop (children's faces!).
1. Is there a clip that is sharp at 9:16 AND has movement? Open on it, starting ON the movement.
2. If not: open on the **hanging board**, camera already falling from frame 0 (pitch ~30 -> 14). Two or three photos in view joined by a red string that pulls across,
   the bad-quality footage playing small INSIDE its print, a red circle landing on the key detail, then a swing up to the person's face on the words that name them.
3. Then one big good-quality move if the story has a place: the satellite dive (copy `scripts/jennifer-kesse_scenes.py`, real USGS levels) on "in <city>".
Never a flat still, a deep zoom into soft footage, or a split screen.

## The ending: story closed, then the question
One video tells the whole story: no "PART 2" card, no end card at all (leave `END_CARD` out), no "to be continued", no cut in the middle of a sentence.
1. **Closing line** (verdict / where the case stands): a calm, wide framing. The desk with the whole case on it, or the person's photo. Let it breathe ~0.4 s.
2. **The question (CTA)**: push in on the ONE thing it asks about (the car, the glove, the second video), landing on its key word. Best is the real clip of that moment, playing again
   full screen or inside its print: here a repeat is a deliberate echo. Two things compared = two prints next to each other on the desk.
3. Optional: the core of the question as one key text, 1-4 words ("WHY COME BACK?"). Never the whole sentence, never a word the voice doesn't support.
4. **Hold**: `END = "END +1.2"`. The picture keeps moving slowly, no fade, no black, so people have time to think and the loop back to the hook is clean.
Never on screen: "comment", "like", "follow", "share", arrows, emoji, a fake comment box. Nothing that points at an uncharged person while the question is asked.

## Cuts
Every cut gets the user's favourite swoosh (`Left`) and a soft swoosh sound by itself. A clip with `item` (the push into its print) has no cut there: sound only. Let the desk camera ARRIVE during the clip (`lead` longer than the time left in
the clip), so the desk is settled when we swoosh back. 25-40 cuts per video.

## Stage storyboard
1. Beat list for yourself: each line -> hero item -> camera -> mark or text -> sound. Repeats of one framing are only allowed as a deliberate echo.
2. Lay out the desk: items near each other when the story moves between them, 150+ units apart, rot -5..5, none overlapping something shown earlier.
   `$PY tools/board/render.py <slug> --layout`.
3. Write `scripts/<slug>.edit.py`. 9:16 framing: portrait things fit .75-.9, landscape prints fit .8 (or 1.2-1.6 with `at` on the detail). Keep the hero
   between 15% and 75% of the height: below that are captions and TikTok's buttons. Clip crop: `x` = where the person or object is, checked on a still.
4. `$PY tools/board/check.py <slug>` until clean, then `$PY tools/board/render.py <slug> --sheet` and READ the sheet. Look at each tile:
   does it show what is said? cut-off heads, marks beside their target, empty desk, two equal tiles in a row, unreadable document? Doubtful -> `--still <seconds>`. Fix, repeat.
5. Something the kit can't show (a phone trace, a timeline, a figure on a street)? Max 8 per video: ask for it in your report (`SCENE NEEDED: name, seconds, words, what it shows`).
   It comes back as `scene_<name>.mp4`: use it like footage, credit "Reconstruction".
6. `pipeline.py check <slug> storyboard`. Report: beats in one line each, seconds real vs desk, doubts.

## Sound (in the same file)
Voice leads. A low investigative bed (`music/investigative`), 14-24 quiet effects besides the automatic swooshes: paper when a print lands, click on pins, camera shutter on photos,
one impact on the hook turn and one on the twist. Under the question: no impact, the music drops a little or stays on one low note. Max 4 uses of a file. No effect on top of a REAL line. No sound without a visible cause. Real audio (AUDIO): duck nothing under it, let the voice pause.

## Stage editor (after the render)
1. `$PY tools/capcut/make_draft.py <slug> --preview` -> fix every WARN (safe zone, clipping).
2. Look at the preview: `bin/ffmpeg -v error -y -i projects/<slug>/output/<slug>.mp4 -vf "fps=1/2,scale=180:-2,tile=10x8" -frames:v 1 projects/<slug>/work/preview_sheet.jpg`. No captions (the user adds them): keep the band at 60-75% of the height calm for them. Title readable; credit top left on every real clip; the last frames show what the question asks about, still moving, no black frame.
3. `$PY tools/capcut/make_draft.py <slug> --preview --draft "Crime - <Name>"` (CapCut closed; refused -> stop and report "CapCut must be closed").
4. `pipeline.py check <slug> editor`. Report: draft name, length, real seconds, anything you would still improve.

## Never
A part 1 / part 2 split or end card · asking for comments, likes or follows · Fake headlines, stamps, tape, filler text · recreated footage shown as real · text outside the safe zone · a clip without a credit · the user's own CapCut tracks · `--force` without the user's word.
