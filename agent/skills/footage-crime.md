# /footage-crime <slug> - every real thing we can show, with its source on record

Tool: `tools/media/media.py` (usage at the top of the file). Output: `projects/<slug>/raw-assets/media/` + `media.json` + `work/media_sheet.jpg`.
Input: the Pick in `research/crime/ideas-*.md` and the dossier.

## With a source video (`projects/<slug>/source/`): only fill the gaps, max ~12 tool calls, aim for 3-5 minutes
The source video is the footage. Do NOT look for other clips of the same event, never more than 6 items.
You may start at the same time as the researcher: then take names, places and the outcome from `research/crime/dossiers/<slug>.md`;
the article URLs and image links are already in its `## Sources` and in `<slug>.images.json` (pass its links to `media.py`, never read the JSON whole).
Read `research/crime/angle-<slug>.md` if it exists. Get only what the story needs and the source does not have, 3-6 items:
- a good portrait of each named adult · 1-2 news headlines or court pages that prove a key fact (as PNG, contact blocks cropped out) · a map of each place (`media.py map`) · the outcome (verdict, appeal).
- a stock image (free licence, credited: Unsplash / Pexels / Wikimedia) only for a general thing the story needs and no real picture shows (a highway at night, a courtroom door). Never a person, never as if it were the real place.
- stills we need as prints on the desk: `$PY tools/media/source.py frame <slug> 11:55 --as gun.png --what ".."` (no burned-in caption, no blood).
- check the "Best moments" rows on a dense look (`source.py look <slug> --from .. --to .. --n 24`): x of the subject for the 9:16 crop, captions or logos in the crop, sharp or soft. Correct the rows in the angle file.
- **Children**: allowed only when every face is fully blurred in EVERY frame of that piece. Any open face: `source.py blur`, look at the result, or drop the piece. Files with a child: `--minors blurred`.
Then go to Finish. The rest of this file is for videos without a source video.

## Find, in this order (config `footage.source_order`)
1. Police / sheriff / FBI / state police releases: press pages, their own YouTube or X, wanted and missing posters (PDF pages are strong visuals).
2. Court records: filings, exhibits, trial photos. 3. Federal public domain: USGS maps/aerials (`media.py map`), NASA, FBI.
4. Family or official case website photo. 5. Creative Commons / licensed. 6. News clip: last resort, under 3 s, label `high`.
Official release does not mean free of rights: label honestly. low = US federal · medium = police/family photo or a re-upload of a release · high = broadcast, documentary, agency photo.
**Real audio**: 911, court or dispatch audio from an official release only (`--audio`). Max 2 short moments. Never news or documentary sound. None found = fine, say so.

## What the edit needs (aim for 8-14 items)
- 1 anchor clip of the key moment, the longest and cleanest copy there is (compare 2-3 uploads, take the one without logos and text).
- 1 good portrait of each named adult we show (>= 600 px). Cutout: `$PY tools/media/cutout.py portrait.jpg portrait_cut.png`, then add its row.
- 1-2 real documents (poster, release, affidavit page) as PNG at >= 1600 px wide.
- A map or aerial of every place in the story. Places and objects (car, building) as frames of the released video: `media.py frame`.

## Pick the seconds
Download, then `media.py look <slug> <clip>` and READ the sheet once. Write for each clip in `--note`: what happens at which seconds, the best 2-5 s parts,
which part of the frame matters (x 0..1) because we crop 4:3 and 16:9 to 9:16. Burned-in logos or circles: note them.

**Hook first:** name the 2-3 stretches where something really MOVES (dense look: `--from a --to b --n 48`), with seconds. A case with only stills needs a second moving source.

## Never
A minor with an open face (also in the background of a family photo: crop or blur them) · a body, injury, blood, a weapon being used · autopsy or crime-scene photos with the victim ·
private social media of people who are not the victim · AI-made or "enhanced" pictures of people · a recreation as if it were real · a file without a URL.
A site that blocks downloads: use another source, never work around a login or paywall.

## Finish
`media.py sheet <slug>`, read the sheet once, delete weak or double files, `pipeline.py check <slug> footage`.
Report: the anchor clip and its best seconds, the list with risk labels, what we do NOT have (so the script doesn't promise it).
