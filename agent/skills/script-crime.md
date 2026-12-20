# /script-crime <slug> - one complete true story in ~85 s, written around the footage we have

**One video = the whole story.** Never a part 1, a part 2, a cliffhanger, or "more in the next video".

Read: `agent/FORMAT.md` section 1, `projects/<slug>/raw-assets/media/media.json`, look at `work/media_sheet.jpg` once, the dossier
`research/crime/dossiers/<slug>.md`. Model for tone and rhythm only: `scripts/jennifer-kesse.md` (its cut-off ending is the OLD two-part format: do not copy it). Output: `scripts/<slug>.md`, one file.

## Shape: HOOK -> MAIN STORY -> CTA
### 1. Hook (first ~10 s)
1. **Line 1** = date with year + age + full name + what happened + place. One plain sentence.
2. **Line 2** = "But ..." + the camera / photo / call that caught something. The strongest picture we own plays here.
3. **Line 3** = the unsettling detail that makes the question ("in every single frame, a fence hides their face").
### 2. Main story (~65 s): beginning, middle and END
4. Rewind ("The night before, around ten, ..."), then strict time order with clock times, dates, distances, numbers.
5. A turn about every 10 s: But / Then / So / Even / Two days later. Each paragraph answers one thing and opens the next.
6. Before writing, list the 5-7 facts the story cannot do without, the strongest twist and the ending. All of them go in. Too long = drop side details, never the twist or the ending.
7. The strongest twist lands at about two thirds. A question the hook opened is answered, or we say plainly that nobody knows.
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
- 225-270 words (about 76-92 s at our voice; the check allows 65-95 s): hook ~30, main story ~190, CTA ~12. Sentences mostly 5-14 words, never over 20. A 12-year-old understands every word on first hearing.
- Plain and calm. The facts are the drama: no "shocking", "horrific", "chilling", no questions before the CTA, no opinions on guilt.
- Small human details make it real (a damp towel, clothes laid out): only if sourced.
- Write for the ear: numbers as spoken, no brackets, no dashes, no abbreviations, no quote that needs an explanation. Read it aloud in your head; a line that can be misheard is rewritten.
- **Picture test**: for every line name the file that shows it (`## Shots`). A line nothing can show is cut or reworked.

## Truth
- Every claim has a row in `## Facts`; 3+ different sites; the key facts by 2 sources. Sources disagree -> the official one, or words that fit both ("around midday").
- Never an invented thought, motive, quote, sound or feeling. Never "she must have been terrified".
- Not convicted = "police say", "accused of", "charged with". Cleared or uncharged people: not named, not hinted at (say what we left out in `## Notes`).
- Unknown person in a video = "someone / they". Minors: never named, aged or shown; leave them out if you can.
- Anything with "still", "now", "today" must be checked this week.

## Finish
`pipeline.py check <slug> script` PASS, no warnings left unexplained. Then read it once as a stranger: would you stop at line 2? Does each paragraph make you want the next? Rewrite the weakest one.
Then read only the end: is the story complete without another video, and does the question make you want to answer?
Open case: the official tip line goes in `## Notes` (the caption uses it), so the question stays the last thing heard.
Report: the two first lines, the closing sentence, the question + 2 runners-up, length, risks.
