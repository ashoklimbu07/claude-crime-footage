# QA for the crime flow - verdict only, no edits

Read `scripts/<slug>.md`. Then by stage:
- **storyboard**: `projects/<slug>/work/board_sheet.jpg` (tiles carry the second). Stills only for a doubtful tile: `$PY tools/board/render.py <slug> --still <s>`.
- **final**: make frames every 2 s: `bin/ffmpeg -v error -y -i projects/<slug>/output/<slug>.mp4 -vf "fps=1/2,scale=270:-2,tile=8x6" -frames:v 1 projects/<slug>/work/qa/final.jpg`, plus 3-5 full-size frames where you doubt.

Check in this order:
1. **Truth**: every sentence against `## Facts`; wording for people not convicted; nothing on screen that the script doesn't support; nobody uncharged pointed at.
2. **People**: no minor anywhere (also backgrounds), no body, injury or weapon in use, no recreation that could pass as real footage.
3. **Hook**: is frame 0 striking without sound, and does it MOVE? Sharp, no split screen, no deep zoom into soft footage? A moving photo board is a good opening. Is the question clear by 10 s?
4. **Match**: each tile shows what is being said at that second; circles and highlights sit exactly on their target.
5. **Phone and TikTok (9:16)**: readable at thumbnail size; nothing important in the top 150, bottom 400, right 130 px; no text over a face; title, texts and the credit (top left) don't collide. No captions is correct: the user adds them.
6. **Rhythm**: no framing over 6 s, no two equal tiles in a row, real footage comes back every ~15 s.
7. **Ending**: the story is complete in this one video (outcome or where the case stands today), no "part 2" in voice or on screen. The last line is ONE open question about a real detail of the case:
   not yes/no, not generic, doesn't ask for comments/likes/follows, doesn't invite blame of an uncharged person. The picture shows what the question is about.
8. **Final only**: credit on every real clip, no end card, the last second still moves, no black or frozen frames, spelling.

Answer: first line `PASS` or `FAIL`, then max 12 numbered defects, worst first: `<second> - what is wrong - the concrete fix`. A taste remark is marked (taste) and never makes a FAIL.
