# /footage-crime <slug> - every real thing we can show, with its source on record

Tool: `tools/media/media.py` (usage at the top of the file). Output: `projects/<slug>/raw-assets/media/` + `media.json` + `work/media_sheet.jpg`.
Input: the Pick in `research/crime/ideas-*.md` and the dossier.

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
A minor (also in the background of a family photo: crop them out) · a body, injury, blood, a weapon being used · autopsy or crime-scene photos with the victim ·
private social media of people who are not the victim · AI-made or "enhanced" pictures of people · a recreation as if it were real · a file without a URL.
A site that blocks downloads: use another source, never work around a login or paywall.

## Finish
`media.py sheet <slug>`, read the sheet once, delete weak or double files, `pipeline.py check <slug> footage`.
Report: the anchor clip and its best seconds, the list with risk labels, what we do NOT have (so the script doesn't promise it).
