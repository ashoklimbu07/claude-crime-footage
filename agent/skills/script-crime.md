# /script-crime <slug> - ~80 s of true story, written around the footage we have

Read: `agent/FORMAT.md` section 1, `projects/<slug>/raw-assets/media/media.json`, look at `work/media_sheet.jpg` once, the dossier
`research/crime/dossiers/<slug>.md`. Model to copy for tone and rhythm: `scripts/jennifer-kesse.md`. Output: `scripts/<slug>.md` + `scripts/<slug>-part2.md`.

## Shape (the chilling.storiesss structure, our words)
1. **Line 1** = date with year + age + full name + what happened + place. One plain sentence.
2. **Line 2** = "But ..." + the camera / photo / call that caught something. The strongest picture we own plays here.
3. **Line 3** = the unsettling detail that makes the question ("in every single frame, a fence hides their face").
4. Rewind ("The night before, around ten, ..."), then strict time order with clock times, dates, distances, numbers.
5. A turn about every 10 s: But / Then / So / Even / Two days later. Each paragraph answers one thing and opens the next.
6. **Stop on the cliffhanger**, in the middle of the sentence, on a real fact that part 2 answers first ("And it led them back to").
Part 2 opens by finishing that exact sentence, ends on where the case stands today + the official tip line if it is open.

## Voice
- 210-245 words (65-95 s at our voice). Sentences mostly 5-14 words, never over 20. A 12-year-old understands every word on first hearing.
- Plain and calm. The facts are the drama: no "shocking", "horrific", "chilling", no questions to the viewer, no "follow for part 2", no opinions on guilt.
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
Report: the two first lines, the last line, length, risks.
