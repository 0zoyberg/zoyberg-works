# stats.md

Every number here is read from the logs by `stats.py`.

## Runs and simulated time

* Sweep: 127 runs in `data/sweep.csv` (grid 90, refinement 31, repeats 6) plus 26 drift checks: 153 Mantaflow runs, 32.0 minutes of simulated time, 182 minutes of Blender time.
* Step 1 (validation, pour-free controls, "your walk"): 6 official runs, 1.2 minutes simulated, 6.1 minutes of Blender time. Test runs of the method are listed in `log.md`.
* Step 3 (video): 15 bakes (g_nar_f180_p85_low_s1, g_std_f140_p85_low_s1, g_std_f180_p70_low_s1, g_std_f180_p80_low_s1, g_std_f180_p90_low_s1, g_std_f180_p95_low_s1, g_std_f200_p85_low_s1, g_std_f240_p85_low_s1, g_wid_f180_p85_low_s1, hero_best, hero_best_dx20, hero_worst, hero_worst_dx20, hero_worst_dx25, yw), 3.1 minutes simulated.

## Bake and render time (step 3)

* Clean bakes with surface export (no rendering): 12 Blender jobs, 34 minutes in total (up to 3 at once).
* Rendering of the stored surfaces (Cycles, Metal GPU, 48 to 64 samples, denoised): 24 Blender jobs, 2124 frames, 165 minutes in total (up to 3 at once).
* 2124 simulation pictures used by the compositor.
* Discarded first render pass (bake and render in one process, it disturbed the runs, see `log.md`): 11 logged jobs, 69 minutes, plus the first hero job (28 minutes, logged by hand).
* test bake `hero_worst_dx20`: 13.1 minutes, grid [62, 62, 66], cell 2.0 mm.
* test bake `hero_worst_dx25`: 6.1 minutes, grid [50, 50, 53], cell 2.5 mm.
* test bake `hero_best_dx20`: 5.2 minutes, grid [47, 47, 76], cell 2.0 mm.

## Validation (step 1)

* First sloshing mode, standard mug 85 % full: formula 3.615 Hz, simulation 3.206 Hz (-11.3 %, limit 15 %). Paper (Mayer & Krechetnikov 2012): about 3.65 Hz for a typical mug.
* Noise of the spilled-mL measure: 24 mL (largest level change among the 39 sweep runs in which nothing crossed the rim).
* Identical runs repeat exactly, with or without storing the liquid surface (table below: the nine tiles on screen equal their sweep runs). Rendering inside the bake process did disturb runs; that pass was discarded (`log.md`).

## Best and worst realistic settings (1.6 to 2.0 steps/s)

* Worst in the sweep (3 mm grid): wide cup, 95 % full, 2.0 steps/s, noise high: 83 mL, first drop over the rim in step 2.
* Best in the sweep: 28 of 90 realistic runs spill nothing (0 mL).
* Hero "worst" as shown in the video (2.0 mm grid, same parameters and seed as `wid_f200_p95_high_s1`): wide cup, 95 % full, 2.0 steps/s, noise high: 89 mL, first drop over the rim in step 1.
* Hero "best" as shown in the video (2.0 mm grid, same parameters and seed as `nar_f200_p70_high_s1`): narrow cup, 70 % full, 2.0 steps/s, noise high: 0 mL, nothing over the rim (level drop -1.3 mL, most beyond the wall at one moment 0.08 mL against the 0.1 mL threshold).
* "Your walk" (the mug and step rate of the real clip): first drop over the rim in step 2, 20 mL (below the 24 mL noise: the amount is not measurable). Real clip: step 2 in frame.

## Grid tiles: sweep run against the bake on screen

| setting | sweep run | bake on screen (surface stored) |
|---|---|---|
| standard, 85 %, 1.4 steps/s | 0 (level drop -11.6 mL, first step 0) | 0 (level drop -11.6 mL, first step 0) |
| standard, 85 %, 2.0 steps/s | <24 mL (level drop -0.8 mL, first step 9) | <24 mL (level drop -0.8 mL, first step 9) |
| standard, 85 %, 2.4 steps/s | 30 mL (level drop +30.1 mL, first step 3) | 30 mL (level drop +30.2 mL, first step 3) |
| standard, 70 %, 1.8 steps/s | 0 (level drop +0.7 mL, first step 0) | 0 (level drop +0.7 mL, first step 0) |
| standard, 80 %, 1.8 steps/s | 0 (level drop +0.5 mL, first step 0) | 0 (level drop +0.5 mL, first step 0) |
| standard, 90 %, 1.8 steps/s | <24 mL (level drop -0.4 mL, first step 3) | <24 mL (level drop -0.4 mL, first step 3) |
| standard, 95 %, 1.8 steps/s | <24 mL (level drop +13.1 mL, first step 2) | <24 mL (level drop +13.1 mL, first step 2) |
| narrow, 85 %, 1.8 steps/s | <24 mL (level drop +8.9 mL, first step 4) | <24 mL (level drop +8.9 mL, first step 4) |
| wide, 85 %, 1.8 steps/s | 0 (level drop +4.8 mL, first step 0) | 0 (level drop +4.8 mL, first step 0) |

## The video

* `out/coffee_walk_1x1.mp4`: 1080x1080, 30/1 fps, h264 yuv420p, 720 frames, 24.00 s, audio aac 48000 Hz, 5.0 MB.
* `out/preview.mp4`: 1080x1080, 30/1 fps, h264 yuv420p, 300 frames, 10.00 s, audio aac 48000 Hz, 2.4 MB.
* sound (final, second version): -16.0 LUFS integrated, peak -3.9 dBFS; quiet music at 120 beats per minute plus 24 soft step taps and 26 spill drops in the 24 s timeline, triggered by the simulation logs (6 more drops left out because they fell within 0.12 s of another). All synthesised from sine tones (`sound.py`); the real clip's own sound is not used.
* sound (preview, first version, replaced in the final): -16.0 LUFS integrated, peak -0.9 dBFS, 24 footsteps and 32 splashes in the 24 s timeline, triggered by the simulation logs; sim sounds synthesised (`sound.py`), real part = the clip's own sound.
