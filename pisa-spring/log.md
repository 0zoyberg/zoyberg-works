# pisa-spring log

Model: Claude Opus 5.6 (claude-opus-5-6). Started: 2026-12-22 18:49:06 EST. Step 1 finished: 2026-12-22 19:23:46 EST.

## Step 1: tower, set, crane, stills
- Everything is built by code: `src/build.py` (scene), `tower.py`, `setting.py`, `crane.py`, `materials.py`, `textures.py` (marble maps painted with numpy), `clouds.py` (cloud volume rendered in Cycles). No downloads, no AI images.
- Columns, counted in code while they are built (the build stops if the number is wrong): 15 + 180 + 12 = 207. See `logs/build.json`.
- Bells: 7. Tourists: 8.
- Final-quality time, measured on frames 144 to 146 with motion blur, 1080x1080, 128 samples, denoised: 22.9 s first frame, then 19.0 and 18.1 s. Mean of the last two 18.6 s, so about 1.85 h for 360 frames (`logs/time_128.json`).
- Framing: tower and boom tip are inside the frame at -5, 3.97 and +10.84 degrees (`logs/timetest.log`).

### Self-check rounds
| round | new frame | blind result |
|---|---|---|
| 1 | hard warm sun, volume clouds, colours measured against ref_hero | new wins, kept |
| 2 | striped cathedral, ribbed dome, block variation, yellow paint, mowing stripes, hills | new wins, kept |
| 3 | fixes for the 3 "most CG" points of the VFX critique (cathedral, marble contrast, cloud edges), turned truck | **old wins**, round 3 rejected |

After round 3 the round 2 scene was restored and checked by pixel difference (max 6 of 255). The rejected version is kept in `variants/round3/`.
The 3 "most CG" points are therefore still open: cathedral reads simplified, marble is too clean and even, cloud edges are soft.

### Simplified or done differently
- The self-check rounds were run on the whole scene, 3 rounds in total, not 3 rounds for every stage. The blind reviewer saw only the main camera angle; I checked the other angles myself. Test renders were 50 % size or larger, not 25 %.
- Clouds are one still plate, rendered once from my own volume and placed far behind the set. They do not move, which also keeps the loop clean.
- Boom: the main boom stays at y >= 12.6; a lattice jib carries the tip forward to (-30, 0, 72).
- "Extreme" still: exact peak of lean(t) = 10.838, which falls between frames 146 and 147. Frame 146 itself is 10.81.
- Bevels are modelled on cornices, mouldings, bases, abaci, boxes and the strap. Thin parts (railing rings, arch undersides) have none.
- Real grass blades reach from the camera to about 75 m; beyond that the lawn is a shaded surface.
- Known small flaw: the wheel hubs of the truck face inwards. Not visible at frame size.
- Cathedral windows are flat dark panels.

### Throwaway files (left in place)
`test/` (test renders, contact sheets, small check scripts), `variants/round3/`, `tex/clouds_new.exr`, `scene.blend1` if present, `__pycache__/`.
