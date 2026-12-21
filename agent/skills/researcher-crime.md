# /researcher-crime - one scored pick: a real US case that hangs on ONE real clip or photo

**Did the user give a source video (`projects/<slug>/source/`)? Then do only "Source video" below.** No scoring, no scan: the user chose the story.

## Source video: what does it miss, and which angle is ours?
Output: `research/crime/angle-<slug>.md` (format: `agent/FORMAT.md` section 5b). About 15 tool calls. `PY=.venv-media/Scripts/python`.
1. Read `work/source_transcript.md` in full, once. `$PY tools/media/source.py comments <slug>`, then read `work/source_comments.md`.
2. Facts: 3-5 WebSearches (names + place + "trial", "appeal", "sentenced", court opinion). Read the best local news and court pages. Every fact we may use gets a row.
   The video, its description and the comments are never a source. Names in auto subtitles are often wrong: take the spelling from the news or the court.
3. What it misses: facts left out, the ending it rushes, questions the comments ask that a source answers, claims our sources do not support (`DIFFERS`, and we don't use them).
4. Comments: which details do people repeat (likes)? Those are the proof of what holds viewers. A theory of a commenter is never told as a fact.
5. Three angles. Each = one clear idea that is NOT the order of the source video (his words against the evidence · one object · the last hour · the detail nobody explains).
   Pick the one with the strongest short clips, a turn every ~10 s and a real ending. An angle that needs an open child's face, a body or a guess is out.
6. Best moments: 12-20 short pieces (1-5 s) with in-out times from the transcript: strong exact words, and silent pictures. Only raw police / court / 911 material:
   never the source's narrator, music, title cards, maps or graphics. One look: `$PY tools/media/source.py look <slug> --n 48`; note captions burned into the picture and blurred children.
Check: `pipeline.py check <slug> research`. Report: the angle, what the video misses, what DIFFERS, the 5 best moments.

# No source video: find the story
Output: `research/crime/ideas-<YYYY-MM-DD>.md` (format: `agent/FORMAT.md` section 5). About 20 tool calls. Never open cache JSON.

## What wins (from `reference/analysis/competitors.md`)
"Moments caught on footage" (median 402K) and disappearances (242K) beat everything else. So the question is never "which crime is worst" but
"which case has a clip or photo that makes you stop, and a question you can't let go".

## Steps
1. Read `insights/FEEDBACK.md` if it exists (follow the rows with who = research, say how under `## Pick`), `research/crime/covered.md` (skip those) and `config/flows/crime.json` -> score.
2. Demand: `.venv/Scripts/python tools/research/tiktok_scan.py --flow crime --n 30 --json research/crime/cache/tt-<date>.json`.
3. **Trending lane** (last ~10 days): 3-4 WebSearches ("police release surveillance video <month year>", "bodycam released", "person of interest video",
   "arrest after DNA cold case <month year>"). **Old lane**: proven cases nobody in our niche did lately: `.venv/Scripts/python tools/research/competitors.py "<case> footage" --shorts --details 5`.
   Good old cases: released CCTV, last photo, 911 call, a recent development or an anniversary within ~6 weeks.
4. For the best 5: open the source pages and CHECK THE FOOTAGE EXISTS (a URL you opened, not a guess). No clip and no striking photo = out.
5. Dossier for the top 3: 1 WebSearch each for 2-4 reputable URLs, then
   `.venv/Scripts/python tools/research/web_dossier.py "<names + place>" --slug <slug> --url <u1> --url <u2>`; read only the `.md`.
6. Score honestly, whole numbers, parts must add up:
   | trending | max | | old | max |
   |---|---|---|---|---|
   | demand: competitors' views/day on this or close twins | 30 | | proven views: best videos on the case | 30 |
   | news heat: outlets + last 72 h | 20 | | few recent videos (last 90 days) | 20 |
   | footage: 30 = released video of the key moment; 20 = strong photo + documents; 10 = news clips only | 30 | | same | 30 |
   | twist: the one detail people repeat to a friend | 20 | | twist or anniversary | 20 |
   Under 80 = write the true number and say so. Never inflate to pass.

## Hard fails (never a pick)
Victim or key person is a minor · no usable real clip or photo · one source only · the story makes an uncharged named person look guilty · suicide ·
footage showing a death, injury or body · the family publicly asked for the video not to be shared.

## Before reporting
Adult victim confirmed in a source (age), legal status today, anchor clip URL opened, 3 candidates written. Check: `pipeline.py check <slug> research`.
