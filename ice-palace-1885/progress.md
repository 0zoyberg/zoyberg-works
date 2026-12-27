# Progress, ice palace firework film

To continue: read `2026-12-26-ice-palace-firework-prompt.md`, then this file, then go to "Next".

## State (26.12, 23:20)
- User wrote "ice ok" with additions: wet highlights, a few clearer blocks where light bends through, no brown stains or black gaps in joints, snow on the table with thickness and crumbs, check frames 80 and 225 early. **Working on step 4, next stop is STOP B.** The film still needs "go".
- STOP B was due 21:00 and is late. Film due 07:00 on 27.12, render limit 6 h: "go" is needed by about 01:00.
- `motion_freeze.py`, `grey_freeze.py`, `out/preview-freeze.mp4` appeared after STOP A and are not mine. The film uses the approved `motion.py`; `palace.py` has one line `MOTION='motion'`.

## Files made
- `ice.py`: shared module. 32 block meshes (24 long, 8 short; clear / plume / milky), slush joints, materials, geometry-nodes instancer `build(A, scene)`, camera, light and Cycles helpers. The palace must use the same module.
- `s2_block.py` -> `out/s2_block.png`: three single blocks, 1200x640, 160 samples, 42 s. Rendered BEFORE the shader changes below.
- `s2_wall.py`: wall of 40. Arguments after `--`: name width height samples lamp(0/1) near(1/0).

- `layout_fix.py`: trims `layout.py` without changing it. 2,757 overlapping pairs before, 0 after in plan. 376 doubled blocks removed (7,729 used), 686 corners bonded, 1,445 cuts, ring blocks are wedges. Also finds places for 1,213 snow caps and 2,339 icicles.
- `palace.py`: the whole scene, everything that moves is set in `step(K)`. `figures.py`: 15 figures, switched on at frame 80 when all their places are outside the picture.
- `s4_palace.py`: chosen frames. Arguments: name width height samples frames...

- `bench.py`: speed and brightness of frames 225 and 80. `check_palace.py -- 0..3`: hull overlaps and movement of seated blocks, in four parts.
- `s5_motion.py`: motion test, 240 frames 540x676, `out/test/`, then `out/motion_test.mp4`. Resumes.
- `s6_stills.py -- tag samples threshold frames`: full-quality stills `out/still_TAG_FFF.png`, times in `out/still_times.json`. `grain.py`: light grain, last step.
- `s9_film.py -- samples threshold`: the film, ONLY after "go". Resumes.

## Run
```
caffeinate -i /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python-exit-code 1 -P s2_wall.py -- wall_r1 900 420 40 1 1
```
One Blender at a time (`pgrep -lf Blender` first). numpy only exists in Blender's own Python, not in the system python3.

## Rounds on the wall (limit 5)
- Block test: refraction, bubbles and wet edges good. Saw marks were zebra stripes, milk was smoky. Changed: finer broken saw marks, denser and whiter milk, wider frost edges. Not yet seen on a block.
- Round 1: `out/wall_r1.png` looked like glass bricks: egg-shaped cores, joints like grey plastic strips, too dark. Changed: milk as 6 feathered veils, recessed uneven slush, rougher cuts, more frost, cold front light x3.
- Round 2: `out/wall_r2.png`, 28 s. Much brighter, reads as cloudy ice, but the joints still look like grout and the blocks like panes.
- **User notes on the first block render (15:4x), fix on the block BEFORE more wall work:**
  1. saw marks only on some faces, faint, broken, uneven; 2. edges softer, chipped, melted, thin uneven white frost rim, frost patches on faces; 3. no block dark, more scatter inside, a wall must glow like `refs/key_final.jpg`; 4. no saturated blue band at the bottom, tint very pale blue-green; 5. blocks seated flat, contact, a little meltwater.
- Block after the five fixes: `out/s2_block_v2.png` (had black spots where puddles overlapped), `out/s2_block_v3.png` (fixed, brighter, no blue band, 13.5 s).
- **User notes on the first wall (after the block fixes):**
  1. Milky cores: no ovals with an outline. Soft cloudy zones without a visible edge, irregular, fading into clear ice, different in every block, in only a third of the blocks.
  2. Joints: no flat grey-blue frames. Blocks almost touch. Thin broken line of white frozen slush, 0.02 to 0.05 wide, uneven, sometimes missing, sometimes overflowing.
  3. Light: the wall glows as one thing. Lamp light spreads through neighbouring blocks, brightest low in the middle, fading to pale cold ice at the top. No dark blocks, night sky never clearly visible through one.
  4. Outline: rounded, chipped, slightly turned blocks, uneven faces, frost on edges, a little snow on top. No straight ruler lines.
  5. Firework: thin trails, or leave it out of the ice test (left out).
  Before showing the next wall: put it beside `refs/key_final.jpg` (glow) and `refs/ice-block-1.jpg` (ice).
- Round 3: `out/wall_r3.png`, `out/cmp_wall_r3.jpg`: even glow, no dark block, but overexposed and opaque like plaster, 37 s. Changed: shadow rays skip all textures (speed), 4 veils, clearer body, light /3, lamp closer and lower.
- Round 4: `out/wall_r4.png`, `out/cmp_wall_r4.jpg`: 11 s (was 37), glow shape right, but reads as sandstone. Changed: 30 % of blocks really clear, less scatter on far faces, small lamps for wet glints, snow behind and in front, front light and lamp separated.
- Round 5 (last allowed): `out/wall_r5.png`, `out/cmp_wall_r5.jpg`.

## Found, to fix in step 4
- `layout.py`: walls overlap by .25 x .25 at box corners, ring blocks are straight boxes and cut into each other on the inner side, the gate arch wall (ends at GX +-2.6) runs into the round towers (outer face at GX +-2.05). Trim with numbers, seated blocks must not intersect.
- Motion: put the `motion.py` formulas into geometry nodes with Scene Time, so motion blur is right.

## Decisions
- Lamps are hidden from camera and refraction. Shadow rays pass through ice with a tint, so lamps light the frost and milk without caustics.
- Mac was on battery at 15:32 (60 %). It must be plugged in before the long renders.

## STOP A, shown 15:47 on 26.12, waiting for "ice ok"
- Images: `out/stopA_vs_key_sparks.jpg` (lamp off above, lamp on below), `out/cmp_stopA_lamp.jpg` (beside key_final and ice-block-1), `out/stopA_film.png` (distance 15, as in the film).
- Times on battery, 1080x606: lamp 45 s and cold 42 s at 64 samples, film distance 15 s at 48 samples.
- `check_overlap.py`: 40 blocks, 0 pairs of ice hulls cut into each other. 32 variants, 11,804 triangles per block on average.
- Still wrong: (1) lamp off is too warm, the gold back light (9000 W) turns the ice beige, key_sparks is cold and pale; (2) clear blocks near the lamp look smoky brown; (3) bubbles, cracks and sharp wet glints hardly show in the wall; (4) outlines still fairly even; (5) snow on the table is a flat sheet.
- Battery 53 % and 1 h 35 min left at 15:46: plug in before step 4.

## Step 4 log (26.12, 23:10 to 23:30)
- First full-size timing: frame 225 took 109 s at 48 samples, frame 80 more than 125 s. Too slow. Changed: textures only where a ray first meets ice, a plain twin deeper, milk and bubbles cast no shadow, fewer bounces. Same two frames 12.3 -> 7.6 s and 20.9 -> 12.1 s, brightness within 3 %.
- Cold light drops by 42 % while the lamps come on (187 to 209), so the amber reads.
- Smoke, breath, city, falling snow, 15 figures are in.

- 23:42: real meshes checked, all 25,399 neighbour pairs. 38 corner blocks cut into a neighbour by up to .02 because of the small random turn. `palace.py` now shortens those ends; result in `out/check_blocks.txt`. Seated blocks move 0.
- Lamps moved close behind the front walls (hot spots instead of even beige), gold firework, night with a little teal, ripple in the table ice so the sparks draw gold paths.

- 27.12, 00:00: motion test done (240 frames), looked at 1 to 45 and 180 to 240 one by one, the rest every 4th: no jumps, seated blocks stay.
- 00:04: stills round 1 at 40 samples: frame 1 7 s, 80 84 s, 140 77 s, 225 57 s. Critic round 1, five problems, all changed:
  1. 225 looked like sandstone: lamps lower and closer, cold light 64 % down when lamps burn, tall window glints fade.
  2. 80: embers were flat peach. Now deep orange with a lit top; heat only in the newest courses; hot ice is gold inside.
  3. Short blocks at the gate edge looked loose: frozen slush seam and foot (`SEAM`).
  4. Snow looked like cones: new noise (`fbm`), lower, broken edges, wood shows.
  5. No mirror at frame 1. The true mirror image is below the picture (the lens is 4.6 high), so a flattened copy seen only by reflections stands behind the table and fades out between frames 26 and 44. Lens focus starts at 40 (near the burst) and goes to the towers by frame 44.
- The biggest firework ages at 78 % speed, so frame 240 is still full. f-stop .14 everywhere.

- 00:15: stills round 2: 7.7, 85, 79, 60 s. Critic round 2 (the last allowed), five problems, all worked on:
  1. 225 still flat: front lamps x3 low and close, wide lamps behind x.38, firework light through the walls halved.
  2. Snow caps looked loose on the front wall: snow has its own cold light and a little lamp warmth (light linking), so battlements stand out.
  3. Flying blocks were flat orange: darker body, bright edges, lit from above. At frame 80 the blur still hides most of it.
  4. Frame 1 table looked like a sea: no waves, softer and weaker mirror, city no longer cuts it, powdery snow.
  5. City was a paper cut-out: houses close to the sky colour.
- Calculated film time from r2 stills and the motion test: 60 to 64 s a frame, 4.0 to 4.3 hours at 40 samples.

- 00:25: flying blocks are clear ice with bright edges and turn frosty in nine frames after landing (`w_` in `step`). Final stills: 1 and 225 from r3, 80 and 140 from r4: 7.5, 88, 78, 62.5 s. Peak memory 5.5 GB.
- STOP B files, grain added: `out/stopB_001.png`, `_080`, `_140`, `_225`, `out/stopB_140_beside_key.jpg`, `out/stopB_225_beside_key.jpg`. Sent at 00:29.

- 00:45: motion test with the final look done, 240 frames. 1 to 45 and 180 to 240 looked at one by one, the rest every 4th: no jumps in motion. Sent as `out/stopB_motion_test.mp4`.
- Found by measuring: the palace got 3 % brighter in one frame at 212. Cause: a new lamp switched on, and Cycles shares its rays differently when the number of lamps changes. Now every lamp is always on with at least 1 W. `probe.py -- frames` measures it: 184 to 218 is smooth. The sent test still has the step.
- `s11_clay.py` tested on 5 frames: about 4.5 s a frame, 18 minutes for all.
- Film time, calculated: 61 to 66 s a frame, 4.1 to 4.4 hours, 40 samples.

- 01:11: motion test again with the fixed light, 240 frames, `out/stopB_motion_test_2.mp4`. 200 to 240 looked at one by one, the rest every 8th. The step at 212 is gone. `flicker.py` measures sudden steps: lower palace at most about 1 level of 255 from 180 to 240; the great tower gets 4 levels brighter at 204, that is the finale burst lighting it.
- Film time from this test: 62 to 66 s a frame, 4.1 to 4.4 hours.

- 09:25, 27.12: the user wrote "go". Film render started: `s9_film.py -- 40 .03`, then by itself `s10_finish.py` and `s11_clay.py`. Logs `out/film.log`, `out/finish.log`, `out/clay.log`.
- 07:00 is missed, and 11:00 cannot be met at the approved quality: the film needs about 4.1 to 4.4 hours, so about 13:45, the clay video about 14:05.

- 12:25: 133 of 240 frames done. Frames 131 and 132 took 15 and 38 minutes because the Mac slept: lid closed, on battery, 11:47 to 12:21. `caffeinate -i` does not stop sleep from a closed lid. The frames themselves are fine. About 2.0 to 2.25 hours left, film at about 14:40, clay at about 15:00.

- 13:06: 154 of 240 frames. The Mac slept again (lid closed) from about 12:55 to 13:05, frames 153 and 154 took 267 and 557 s. Film at about 14:44, clay at about 15:03 if it stays awake.

- 14:40: all 240 frames rendered. 4.23 hours of work, 63.5 s a frame on average; 5.25 hours with the time the Mac slept.
- 14:57: `out/clay.mp4` done, then encoded again in the normal video range.
- 15:01: the last hold shimmered by about 1 % (what is left of the render noise). `s10_finish.py` now averages 5 to 7 neighbouring frames from 209 to 240, before the grain; sparks and snow are left alone. Shimmer on the walls is 3 times smaller, detail kept. Measured with `boil.py`. The render itself in `out/film/` is untouched, the frames used are in `out/film_final/`.
- Lighter copy for the phone: `out/film_small.mp4`, CRF 18.
- Film: `out/film.mp4`, H.264, yuv420p, CRF 14, no sound, 240 frames, 10.0 s, 45 MB. `out/contact_sheet.jpg`, `out/measurements.json`.

## Still looks wrong
1. Lit walls in the last hold read partly as pale stone, not ice.
2. Flying blocks are very blurred at frames 50 to 90.
3. The table in the first second looks like wet wood, not thin ice.

## Next
Nothing is left to run. Waiting for what the user says about the film.
