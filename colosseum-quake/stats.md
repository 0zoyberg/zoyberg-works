# Colosseum 1349 earthquake: stats

All numbers come from this folder's own logs (`log.md`, `data/sweep.csv`, `data/score.md`, `runs/`, `out/render_all.log`).

## Result
- **Best match with the real ruin: 94.0 %** (IoU of fallen bay-storeys of the outer wall, 80 bays x 4 storeys), run r016, number 126 of 171 in sweep order.
- Best parameters: epicentre azimuth 120 deg, PGA 0.308 g on firm ground, dominant frequency 0.47 Hz, duration 16.8 s, south plate x2.46 (0.76 g on the south side), joints 0.1 MPa, seed 2016.
- In that run 200 of 320 bay-storeys fall; the real ruin lost 188 (33 of 80 bays stand). 3 of 80 bays differ from the real ruin.
- Re-run with the same seed: identical grid (0 differing cells).

## Baselines
- No earthquake: 0.0 %
- Everything falls: 58.75 %
- Random collapse with the same number of fallen cells, mean of 100 draws: 41.4 %

## Runs and time
- Sweep: 171 runs (110 coarse + 61 refine), 103 with some collapse, 54 above the everything-falls baseline.
- Sweep simulation time: 247 min of process time, 85 min of wall time (coarse 3,417 s + refine 1,693 s, 3 Blender processes).
- Before the sweep: 22 test and probe runs (22 min of process time). After it: 10 recorded re-runs for the video (20 min of process time, 470 s wall).
- Physics: 1520 rigid blocks, 3200 breakable joints, outer wall 103,166 t at 2400 kg/m3, 60 fps x 5 substeps, about 0.069 s per simulated frame.
- Render: 720 video frames = 390 (best run) + 120 (orbit) at 1080x1080 and 9 x 180 grid cells at 332x332, EEVEE, 16 min of wall time with 3 processes; text overlay 8 s; sound synthesised (numpy), -16.0 LUFS.
- Whole session: started 12:05, final video 14:47 (same day).

## What the number does and does not say
- The match needs the south half of the ground to move 1.5 to 2.5 times more than the north half (soft alluvium under the south side: Funiciello et al. 1995, Moczo et al. 1995). On uniform ground the best run reaches 53.9 %, below the everything-falls baseline.
- It also needs slow, very strong shaking: every run above the baseline has at least 0.44 g on the south side at 0.62 Hz or slower. Inside the range of the original brief (1-5 Hz, up to 0.35 g) nothing fell in 6 probe runs.
- The sweep does not single out the historical epicentre direction.
- The loss of the south side is traditionally attributed to the 1349 earthquake; some scholars argue for 1231 or for dismantling.
