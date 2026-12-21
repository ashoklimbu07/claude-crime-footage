# Lessons = RULES (one short line each; loaded by every agent, so keep it small)
Only rules for THIS flow. Viral-flow look/animation rules do not apply here (e.g. its "real media = hook only").
## Content
- Facts are sacred: every claim has a source URL; never an invented fact, quote, motive or number.
- Not convicted = "police say" / "accused of" / "allegedly". Cleared or uncharged people are never named or hinted at.
- (user 2026-12-21) Minors may be shown ONLY with the face blurred, as in the released video; an open face = `source.py blur` or another shot. Never named (also not in a quote), never drawn. No bodies, injuries or gore on screen.
- Every clip/photo keeps its source URL. No copyrighted music. Real audio only from official releases, or the raw police/court sound inside the user's source video: never its narrator, music or graphics.
- Never show a recreation as real footage (competitors do; we don't). Animated scenes are credited "Reconstruction".
## Format (user 2026-12-19)
- ALWAYS 9:16, 1080x1920, 30 fps, TikTok. No text, face or key object outside the safe zone (config `safe_zone`).
- (user 2026-12-20) ONE video = the whole story: hook -> main story with its ending -> CTA. No parts, no cliffhanger, no PART 2 card. Voice = af_bella since 2026-12-21 (`narrator: female`), brisk pace from the config.
- (user 2026-12-20) CTA = one open question about a detail of the case that makes people want to answer. Never say "comment", like, follow or share.
- (user 2026-12-21) Every video is 2:00-2:30. The user hands over ONE long source video + .srt; we use only very short pieces (real voice 1-5 s, picture 2-4 s), our own narrator, angle and edit carry it. What no camera saw = animated.
- (user 2026-12-21) With a source video the script follows ITS build: first ~5 s of its strongest real scene with the real voices, then the narrator hook on those people ("These are the daughters who will lead police to ..."), then the story in time order as the source tells it. Our angle comes in at one point inside the story, it is not the frame. Own words, never the source narrator's sentences.
- The source video and its comments are never a fact source: every claim is checked in our own sources (news, court). They differ = our sources win.
## Edit
- (user 2026-12-21) FAST pacing, this is TikTok, not YouTube: something new on screen every 1.5-3 s, no framing over 4 s, no dead air, every sentence moves the story.
- (user) HOOK: a real clip full screen only if it is GOOD QUALITY and moving; otherwise open on the hanging photo board with the camera already moving. Never a flat still, never a deep zoom into a bad clip.
- (user) NO split screens.
- (user 2026-12-22) Hook = the case-file card (rounded 1:1 clip, yellow frame, typewriter title with tape) on the video's BOARD. Every video a different board from `look.boards`, never brown.
- (user) NO captions from the agent: the user makes them by hand. Title, stamps, names and key words stay.
- (user) Source credit = small, top left corner.
- (user) Every cut = a swoosh transition from the user's CapCut favourites (Left) + a smooth swoosh sound on the cut (both added automatically).
- A timing phrase spoken twice needs more words or `#n` ("to>" once ended a video at 22 s).
- After a crop: look at a still. The person, car or document line must be fully inside, circles exactly on the target.
- Documents: crop phone numbers and contact blocks out unless the script speaks them.
- Cutouts come from `cutout.py` (smooth scissor edge); a ragged edge = use the plain print instead.
- Render with 5-6 workers: more makes this 12 GB PC swap and is slower.
## Working
- `insights/FEEDBACK.md` = tests from our own TikTok results: follow them in the next video, but the rules in this file always win.
- (user) Change only what the user asked for; keep everything else as it was. Re-render only the shots that changed (`--only`), never delete rendered shots.
- "Stop" = stop the job at once, then do exactly what was said.
- Approvals are the user's own words in chat only.
- CapCut must be closed while a draft is written; never remove the user's own tracks.
