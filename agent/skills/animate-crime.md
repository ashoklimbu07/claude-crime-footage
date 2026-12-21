# /animate-crime <slug> - the few scenes no camera saw (max 8 per video, 2-5 s each)

You get from the producer: scene name, seconds, the spoken words over it, what it must show. Tool + helpers: top of `tools/board/scene.py` (Canvas: line, circle, poly, text, person).
Output: `scripts/<slug>_scenes.py` -> `raw-assets/media/scene_<name>.mp4`, always 1080x1920, 30 fps.
**Speed + RAM:** you may start together with the voice and the editor. Write the scenes at once, but render only after `$PY tools/producer/pipeline.py check <slug> voice` passes
(`sleep 30` and again), max 3 at a time, and never while `render.py` runs (12 GB PC).

## Look
Near-black background, off-white thin lines, **yellow = evidence / the phone signal**, **red = danger / the last point**. One idea per scene. Same grain and light as the desk (automatic).
Good scenes: phone pings moving over a street grid to one last point · a clock or timeline with the missing hours in red · a faceless figure crossing under a street lamp ·
two outlines compared · a floor plan with a door that opens · his version drawn as a dashed outline, then the evidence drawn over it in yellow · a hand with the phone in it.

## Motion
- Something moves in every frame; the main move takes 60-80% of the scene and ends on the spoken key word; then a small settle, never a freeze.
- Ease in and out (`prog(t, start, dur)`), stagger parts by 0.1-0.2 s, draw lines on instead of fading them in. No bounce, no spin, no cartoon faces.
- Composition: the subject between 15% and 75% of the height, 60 px from the left edge and 130 px from the right. Text: one line, 1-3 words, 80 px or more, only facts of the script.

## Rules
Faceless silhouettes only. Never draw a real person's likeness, a minor, violence, a weapon in use, a body. Never make it look like security footage (no fake timestamp, no fake CAM label): the credit says "Reconstruction".

## Steps
`--sheet` -> read `work/scenes_sheet.jpg` -> fix until each tile is clear at thumbnail size -> render -> report: files, seconds, the second the key moment lands.
