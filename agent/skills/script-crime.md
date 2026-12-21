# /script-crime <slug> - one complete true story in 2:00-2:30, written around the footage we have

**One video = the whole story.** Never a part 1, a part 2, a cliffhanger, or "more in the next video".

Read, each once and nothing else: `agent/FORMAT.md` section 1, `research/crime/angle-<slug>.md` + `work/source_transcript.md` (when there is a source video), `projects/<slug>/raw-assets/media/media.json`, look at `work/media_sheet.jpg` once, the dossier
`research/crime/dossiers/<slug>.md`. Model for tone and rhythm only: `scripts/jennifer-kesse.md` (its cut-off ending is the OLD two-part format: do not copy it). Output: `scripts/<slug>.md`, one file.
**Fast**: the research is done. You have no web access: every fact comes from the angle file or the dossier. A fact you need that is in neither = leave it out and say so in `## Notes`.
Take the REAL lines from the angle file's `## Best moments` (they are already timed); `source.py words` only to trim them exactly. Write it in one go, run the check, fix, done: aim for 4-5 minutes.

Feedback: if `insights/FEEDBACK.md` exists, read it. Rows with who = script come from our own results: follow them, also where they change the default shape below
(never against `agent/LESSONS.md`, never at the cost of truth). Answer each in `## Notes`: `F1 done: <how>` or `F1 skipped: <why it can't work in this story>`.

## REAL lines: the people of the case speak for themselves (only with a source video)
The script is a conversation between our narrator and short real clips: narrator sets it up -> REAL line -> narrator answers it with what the evidence says.
Format, on its own line: `[REAL 11:03.2-11:05.9 Tyler] "She had a gun in her drawer."`
- **Short**: 1-4 s each (6 is the limit), 5-12 of them, 15-45 s together. One sentence or half of one. A long answer = take its strongest 4 seconds and let the narrator say the rest.
- **Exact**: find it in the transcript, then `$PY tools/media/source.py words <slug> 11:00 11:10` for the word times. Start ~0.1 s before the first word, end ~0.15 s after the last. Never cut a sentence so that its meaning changes.
- **Only raw voices** of the case (911, police, interview room, court). Never the narrator of the source video, never words under loud music, no swearing, no crying child, no child's name.
- **It must do work**: a claim we then test, a slip, a human moment. The narrator never repeats what the clip just said.
- Rhythm: a REAL line about every 10-15 s, never two in a row unless they answer each other, never as the last line. A REAL line of 1-3 s may open the video, before line 1.
- Our story, not theirs: follow the chosen angle and our order. Never copy a sentence of the source video's narrator.
What no camera saw (the struggle he describes, the position of the phone, a route, a time line) = write it so it can be animated, and mark it SCENE in `## Shots`.

## Shape: HOOK -> MAIN STORY -> CTA
### 1. Hook (first ~10 s)
1. **Line 1** = date with year + age + full name + what happened + place. One plain sentence.
2. **Line 2** = "But ..." + the camera / photo / call that caught something. The strongest picture we own plays here.
3. **Line 3** = the unsettling detail that makes the question ("in every single frame, a fence hides their face").
### 2. Main story (~1:50): beginning, middle and END
4. Rewind ("The night before, around ten, ..."), then strict time order with clock times, dates, distances, numbers.
5. A turn about every 7-8 s: But / Then / So / Even / Two days later. Each paragraph answers one thing and opens the next.
6. Before writing, list the 7-10 facts the story cannot do without, the strongest twist and the ending. All of them go in. Too long = drop side details, never the twist or the ending.
7. Two turns that change the picture: one near the middle, the strongest at about two thirds (2 minutes need a second hook at ~45 s and ~80 s). A question the hook opened is answered, or we say plainly that nobody knows.
8. Close the story in 1-2 sentences: the verdict, or where the case stands today ("Nearly eleven months later, nobody has been arrested."). The viewer must feel it is finished.

### 3. CTA (last ~5 s): one open question, its own last paragraph
The last sentence is a question about THIS case that people cannot help answering. The question does the work: never ask for anything.
- **Built on a real detail** the video just showed, ideally the one that does not fit. Never generic ("What do you think?", "What would you do?", "Who did it?").
- **Open**: starts with why / how / what / where, or "If ..., why ...?". Never answerable with yes or no, never already answered by the script.
- **Two people could disagree** on the answer, and anyone can answer from the video alone.
- 6-16 words, easy to say, one question only. It is the only question in the script.
- **Never** mention comments, likes, follows, shares, "tell me", "let me know", or another video.
- **Fair**: never invites people to accuse or guess at an uncharged person, relative or witness, never blames the victim, never hides an unproven claim inside the question
  (unproven part = "If ..."). Ask about the act, the object, the clue or the official decision.
- Good: "Why would someone park her car a mile away, and leave the valuables inside?" · "If the videos are from two different days, why would he come back?"
- Bad: "Do you think he did it?" (yes/no + guilt) · "Comment your theory." (asks) · "What really happened to her?" (generic)
Write 5 questions, keep the one you would answer yourself. Put the 2 runners-up in `## Notes`.

## Voice
- Total 2:00-2:30, narrator + REAL lines (the check adds them up: words / 2.92 + REAL seconds; Bella, the default voice). With ~30 s of real voices = 265-335 narrator words: hook ~30, main story ~255, CTA ~12. Without a source video 350-425 words. Sentences mostly 4-12 words, never over 18. Fast: no warm-up sentence, no sentence that only repeats or links. A 12-year-old understands every word on first hearing.
- Plain and calm. The facts are the drama: no "shocking", "horrific", "chilling", no questions before the CTA, no opinions on guilt.
- Small human details make it real (a damp towel, clothes laid out): only if sourced.
- Write for the ear: numbers as spoken, no brackets, no dashes, no abbreviations, no quote that needs an explanation. Read it aloud in your head; a line that can be misheard is rewritten.
- **Picture test**: for every line name the file that shows it (`## Shots`). A line nothing can show is cut or reworked.

## Truth
- A person's own claim in a REAL line is a claim: the narrator says so ("he says"), and the evidence answers it.
- The source video is not a source for facts. Every claim has a row in `## Facts`; 3+ different sites; the key facts by 2 sources. Sources disagree -> the official one, or words that fit both ("around midday").
- Never an invented thought, motive, quote, sound or feeling. Never "she must have been terrified".
- Not convicted = "police say", "accused of", "charged with". Cleared or uncharged people: not named, not hinted at (say what we left out in `## Notes`).
- Unknown person in a video = "someone / they". Minors: never named; shown only blurred. Say "her children", nothing more than the story needs.
- Anything with "still", "now", "today" must have a dated row from this week in the angle file; otherwise say it with the date ("as of December 2026").

## Finish
`pipeline.py check <slug> script` PASS, no warnings left unexplained. Then read it once as a stranger: would you stop at line 2? Does each paragraph make you want the next? Rewrite the weakest one.
Then read only the end: is the story complete without another video, and does the question make you want to answer?
Open case: the official tip line goes in `## Notes` (the caption uses it), so the question stays the last thing heard.
Report: the two first lines, the closing sentence, the question + 2 runners-up, length, risks.
