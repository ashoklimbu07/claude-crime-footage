# /caption-tiktok-crime <project> - the TikTok post description, ready to paste

Independent: not a pipeline stage. Never run `pipeline.py`, never change the script, edit file, draft or `state.json`. Works on any project with a
script, finished or not. This is the text in TikTok's post box; the rule "no captions from the agent" is about words on the video, not this.
Output: `scripts/<slug>.caption.txt` (only the caption) + the same text in the chat. PY = `.venv/Scripts/python`.

## 1. Find the project
Match the user's words to `scripts/*.md` ("jennifer kesse" -> `jennifer-kesse`, "... part 2" -> `jennifer-kesse-part2`). No part named = part 1.
No match or two matches: list the slugs and ask.

## 2. Read (nothing else)
`scripts/<slug>.md` (voiceover, `## Facts`, `## Notes`), plus if they exist `research/crime/dossiers/<base slug>.md` and the case's
`## Pick` in `research/crime/ideas-*.md` (`Status:`, `Search keywords:`). Wording limits in `## Notes` count here too.

## 3. Search data
1. `PY tools/research/caption.py suggest "<full name>" "<name or place + the hook, 2-4 words>"`: what people type right now. TikTok's row counts most.
2. Main phrase = the full name + the suggestion that this video really answers ("jennifer kesse security footage"). 1-2 more as support.
3. `PY tools/research/caption.py tags <8-10 candidates>`: views per hashtag.
**Suggestions are search words, never facts.** People type rumours and suspects' names: never use a name, claim or "update" the script does not have.

## 4. Write
```
<Line 1: full name + main phrase + the strangest real detail. Works alone: the feed shows only about the first 80 characters.>
<Line 2: 1-2 short sentences: what happened, city and year, and the open question. Support phrases in natural words.>
<Open case: the official tip line, if the script or its ## Notes has it. Otherwise leave this line out. Old two-part stories only (scripts/<slug>-part2.md exists), part 1: "Part 2 is next.">

#five #hashtags #last #line #only
```
- 120-400 characters with hashtags. Plain, calm, short sentences. A person wrote it: no keyword list, the main phrase once, no emoji, no long dash.
- Don't give away the twist or the ending. Never ask for comments; the video's closing question may be echoed in other words. No hype ("shocking", "chilling"), no "follow for more".
- Exactly 5 hashtags (TikTok's maximum), lower case, most specific first: 1 case name · 1-2 case type (`#missingperson` `#coldcase` `#unsolved`) ·
  1 what the video shows or place (`#caughtoncamera` `#orlando`) · `#truecrime`. Choose by fit first, then by views. No `#fyp`, `#viral`, or a tag that isn't true.
- Truth as in the script: every fact is in `## Facts`; "police say / accused of" if not convicted; uncharged people never named or hinted at; minors never.
- "still", "today", "unsolved": one WebSearch that it is true this week. Changed -> correct words here, and tell the user the script is out of date.

## 5. Check and hand over
Save the file, `PY tools/research/caption.py check <slug>` until PASS. Read it once as a stranger: clear in 2 seconds? Then reply with ONLY:
1. the caption in one code block (copy-paste, nothing else inside);
2. one line under it: the search phrase it targets and where that came from (or "no search data today");
3. a warning line only if the user must act.
One version. Alternatives only when asked.
