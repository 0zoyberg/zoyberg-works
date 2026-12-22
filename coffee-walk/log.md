# coffee-walk log

Times are local (EST), 2026-12-21. Times marked `~` are taken from file timestamps, the rest from the clock when the step ran.

## Step 1

### Timeline

| time | what |
|---|---|
| 16:44:47 | `started.txt` written. `pgrep -fl Blender`: no Blender running. Blender 5.3.0 confirmed. Machine: Apple M1 Pro, 8 cores, 16 GB |
| ~16:45 | `.venv` (python 3.12) with pillow 13.0.0, numpy 2.5.5, matplotlib 3.11.2. ffmpeg 9.0.1 has no drawtext (confirmed), all text will be drawn with Pillow |
| ~16:45 | read `input/clip_note.txt` (use `walk6.mov`, own clip, "8x slow-mo") and `input/mug.txt` (9.0 cm inside, 5.5 cm deep, coffee 5.0 cm deep) |
| ~16:46 | metadata of `input/walk6.mov` stripped in place: `ffmpeg -i input/walk6.mov -map_metadata -1 -c copy input/walk6_clean.mov`, then the clean file moved over the original. Before: sha256 starts `7fcce9d1e6af2de2`; it was already clean (only the encoder tag, no dates, no GPS, no device). After: h264 1920x1080, 30 fps, 458 frames, 15.267 s, 21,336,189 bytes. The other clips in `input/` were not touched and are not used |
| ~16:46 to 18:40 | real clip measured (see "Real clip") |
| ~16:55 to 18:32 | `forcing.py`, `sim.py`, solver tests and slosh validation (see "Solver settings"). In between: pause asked by the owner; one short test that was already running finished by itself, nothing was started during the pause |
| 18:32 | resumed. `pgrep -fl Blender`: none |
| ~18:38 | test runs with literature amplitudes: nothing spills (see "Walking model") |
| ~18:40 to 18:50 | carrying hand tracked in the clip (`clip_hand.py`, `clip_hand_fit.py`) |
| ~18:50 to 19:10 | spill measurement reworked and checked on pour tests (see "Spill measurement") |
| 19:11 to 19:13 | six official step 1 runs (`params/step1/*.json` -> `data/step1/*.json`) |
| ~19:14 to 19:24 | render look (`look.py`), 8 stills in `stills/` |
| ~19:25 to 19:45 | `physics.md`, `data/clip.json`, this log, commit |

### Real clip (`input/walk6.mov`) -> `data/clip.json`

* Tools: `clip_sheet.py` (numbered contact sheets), `clip_track.py` (template tracking, sub-pixel), `clip_hand.py` + `clip_hand_fit.py` (carrying hand).
* Camera is static within about 1 px to frame 400. Duplicated frames at 153, 174, 184, 239, 245, 252, 259, 306, 313, 315, 322, 412.
* Heel strikes (foot comes to rest): frames 177, 236, 318, 402 (+-3). Intervals 59, 82, 84 frames. 0.40 steps per file second.
* First spill: frame 246 (first visible crossing of the front lip), unmistakable by 248 to 250. A pale drip on the handle side is visible from frame 244, so a small earlier spill hidden by the hand is possible. The person enters the frame already walking: the label is `STEP 2 IN FRAME`.
* **Slow-motion factor: the note says 8x, the footage says about 4x.** (1) 0.40 steps per file second is 1.60 steps/s at 4x and 3.2 steps/s at 8x (a sprint cadence, the person walks). (2) The falling stream near the mug fits free fall at 3.7x to 4.8x. (3) The coffee takes 42.5 file frames from the mug to the floor: 0.62 m of fall at 4x, 0.15 m at 8x. 4x is used; the owner is asked to confirm at STOP 1.
* Mug: opaque, so the fill is taken from `input/mug.txt`.
* Walking speed 0.73 m/s (hand track), cross-check 0.8 +- 0.15 m/s (stride of the feet).
* Hand motion at the step frequency: forward 8 to 10 mm (0.81 to 1.00 m/s^2), vertical 9 mm (0.90 to 0.93 m/s^2), second harmonic of the forward motion 0.24 to 0.47 m/s^2. Only 2.5 steps are in view.
* Errors and fixes while measuring: trackers that follow "the dark blob" jumped to the oven door and to a shirt shadow; a template refreshed every frame drifted about 30 px. Fix: 72 px template refreshed every 6 frames; checked by eye on crops of frames 228 to 420 (`work/hand_check.jpg`).

### Simulation set-up (`sim.py`)

* Cup's frame: the cup is a static collision object in a small domain; walking is scene gravity changed every frame, `g_eff = (-a_x, 0, -9.81 - a_z)`.
* Cup: cylinder inside, wall 4 mm, bottom 6 mm. Domain: 12.5 mm free around the cup, 30 mm above, 15 mm below, **sides and bottom open** so spilled liquid falls out and cannot pool or come back.
* Grid 3.0 mm (standard cup 35 x 35 x 51 cells), 40 frames/s, one solver step per frame (CFL 4), FLIP ratio 1.0, narrow band 3 cells, particle radius 1.4, 8 particles per cell.
* Proof that the force reaches the liquid (`data/step1/val_impulse.json`, `val_still.json`): surface tilt before the pulse 0.01 mm, after a sideways pulse (1.5 m/s^2 for 0.05 s) it oscillates with 14 mm amplitude front to back; with no force the volume stays 321.4 -> 321.5 mL and the level 84.6 mm for 12 s.

### Validation (standard mug 7 x 10 cm, 85 % full, sideways pulse)

| | Hz | vs analytic 3.615 Hz |
|---|---|---|
| analytic first mode | 3.615 | |
| simulation, damped sine fit of the surface tilt (`validate_fit.py`) | 3.206 | -11.3 % |
| simulation, FFT peak of the centre of mass (`analyze_slosh.py`) | 3.268 | -9.6 % |
| simulation, spacing of the extrema | 3.111 | -13.9 % |

Within the 15 % limit by all three estimates, but always low: **the simulated mug sloshes about 11 % slower than a real one**, so its resonance with the walk sits at about 1.6 steps/s instead of 1.8. Quality factor about 10 to 15.

### Solver settings: errors and fixes

| problem | cause | fix |
|---|---|---|
| liquid collapsed (level 82 -> 3 mm in 0.5 s) | "fractional obstacles" on | off |
| frequency 14 % low, Q 1.7 | 3 solver steps per frame: every step damps | 40 fps, 1 step per frame, CFL 4 |
| 120 fps: 13 % low, Q 3.6 | same | same |
| APIC method: 0.58 Hz | broken for this set-up | FLIP |
| 3.5 mm grid: 18 % low | too coarse | 3.0 mm (2.5 mm: 8 % low but twice the time) |
| cache format RAW not accepted | Blender 5.3 offers only UNI and OPENVDB | OPENVDB (UNI is slower and bigger) |
| liquid volume drifts down while sloshing with nothing spilled (8 to 47 mL in 10 to 20 steps) | FLIP particles bunch up | particle radius 1.4 (tested 1.0, 1.2, 1.4, 1.5, 1.6, 1.75, 2.0: drift 32, 29, 1, 3, 28, 72, 265 mL in the same no-spill test). Not affected by: resampling limits, "delete in obstacle", 48 fps, full band |
| closed domain: spilled liquid pooled and grew to 411 mL | particle resampling inflates thin layers | open sides and bottom |
| spilled particles are deleted by the solver within about 1 s | | spill is measured inside the cup, not outside |
| stills: white block instead of coffee | the liquid source shape was rendered | hidden from the render; lights reduced 10x |

### Spill measurement (how mL and the first-spill step are obtained)

1. **In-cup volume** at every frame = sum over the grid columns inside the cup of the height of the highest particle in the column, times the column area.
2. **Deficit** = in-cup volume at the start (frames 2 to 6) minus at the end (last 0.5 s, liquid at rest after 1.5 s of standing).
3. Liquid has **crossed the wall** if at any frame at least 0.1 mL of particles are beyond the outer wall.
4. **spilled mL** = deficit if liquid crossed the wall, otherwise 0 (then the deficit is recorded as solver drift).
5. **First spill** = first frame with at least 0.1 mL beyond the outer wall; step number = which step of the walk that frame is in, counted from standstill.

Check against a known answer, slow tilt ("pour test": sideways acceleration ramped up in 2 s, held 1 s, ramped down; the liquid left in an upright cylinder tilted to the rim is known from geometry):

| pour test | geometry says | simulation deficit |
|---|---|---|
| standard 85 %, 6 m/s^2 | 24.7 mL | 25.5 mL |
| standard 85 %, 8 m/s^2 | 52.1 mL | 48.7 mL |
| wide 85 %, 5 m/s^2 | 69.6 mL | 54.0 mL |
| real mug 91 %, 3 m/s^2 | 55.7 mL | 56.8 mL |

The largest miss (wide cup, 15.6 mL) equals 2.4 mm of level, less than one grid cell: **the rim height is only known to about one cell (3 mm)**.

Two other measures were tried and rejected: counting the liquid outside the cup (the solver deletes it) and the flow of particles over the rim (overstates the pour tests 1.4 to 3.4 times, because the volume one particle stands for is not constant).

**Known weakness: solver drift.** With nothing spilled the in-cup volume still changes while sloshing. Measured with tall-wall twins (same liquid, same forcing, wall too high to spill): standard cup mid test 1.4 mL, "your walk" 2.2 mL, and 33.7 mL in the worst case tried (wide cup 70 % at 1.6 steps/s with high noise, old abrupt start). So small spills (a few mL) are below the resolution, and for violent cases a twin run is needed. Plan for the sweep: every run in which liquid crossed the wall gets a tall-wall twin and `spilled = deficit(run) - deficit(twin)`, both raw numbers kept.

### Walking model: what changed and why

* First model: cup-level amplitudes from the literature (0.30 m/s^2 forward, 0.50 vertical at 1.8 steps/s). Result: mid test no spill; "your walk" no spill (surface 1.5 to 2.5 mm below the rim at closest); 95 % full with high noise at most about 0.6 mL once. The real walk did spill.
* The hand in the clip moves 3 to 5 times more. Model changed to the measured amplitudes (`forcing.py`, `physics.md` section 5) **before** any sweep.
* The periodic sway used to start at full size in the first frame (a jump of 1.26 m/s^2). Changed to a smooth growth over the first 2 steps.

### Official step 1 runs (3 Blender processes in parallel, 2 threads each)

| run | what | result | wall time |
|---|---|---|---|
| `val_impulse` | validation pulse, 4 s | 3.206 Hz, see above | 18 s |
| `val_still` | no force, 12 s | volume 321.4 -> 321.5 mL | 49 s |
| `t_mid` | standard 85 %, 1.8 steps/s, noise low, seed 1, 20 steps | no spill (deficit -0.07 mL); 0.2 mL beyond the wall once, in step 15; highest surface 99.8 mm, rim 100 mm | 57 s (506 frames) |
| `t_mid_twin` | same with a 16 cm wall | drift 1.4 mL | 72 s |
| `yourwalk` | real mug 9 x 5.5 cm, coffee 5.0 cm, 1.60 steps/s, 0.73 m/s, noise low, seed 1, 20 steps | **first spill in step 2** (0.43 mL beyond the wall at 0.70 s), big spills in steps 3 and 6; deficit 20.5 mL in 20 steps | 87 s (562 frames) |
| `yourwalk_twin` | same with a 13 cm wall | drift 2.2 mL -> 18.3 mL spilled after drift | 88 s |

"Your walk", real against simulated first spill: real `STEP 2 IN FRAME` (frame 246; the walk began before the clip), simulation step 2 from standstill. Both spill within the first steps; the two step counts do not start at the same moment, so the equal number is partly luck.

Run time for the sweep: narrow cup about 41 s, standard 57 s, wide 85 s per run with three in parallel, mean about 61 s -> **about 265 runs in 90 minutes** with 3 processes, or about 170 parameter points if every spilling run also gets its tall-wall twin.

A run with the liquid mesh switched on and 3 threads gave slightly different small numbers than the same parameters without mesh and 2 threads (0.03 against 0.20 mL beyond the wall in the mid test). Repeatability with identical settings will be measured in step 2.

### Stills (`stills/`, not in git)

`mid_0002, mid_0027, mid_0079, mid_0191, mid_0324, mid_0435` (mid test: rest, start-up tilt, steps 4, 9, 15, 20) and `yourwalk_0057, yourwalk_0140` (spills in steps 3 and 6). Cut-away side view at the plane through the cup axis, Cycles, 64 samples, about 7 s per frame at 1080 x 1080 (the first frame of a new set-up took 160 s once, for the shader build).

### Sources read online (physics.md)

Mayer & Krechetnikov 2012: publisher page is paywalled; text read from the authors' slides (pdfs.semanticscholar.org/b399/d9c761f11d326c50d72c1c82325f6a627812.pdf) and an unofficial copy (ildidu.altervista.org/ignobel/immagini/walkingcaffe.pdf). Values marked "read from their graph" are approximate.

### Files to move to the macOS Trash at the end (nothing deleted so far)

* `cache/` test bakes, about 5 GB: `t_impulse, d_nofrac, d_band3, d_nofrac_band3, v_dx25, v_dx25_band3, v_dx35, v_tmin3, v_fps120, v_apic3, v_flip1, v_flip1_t2, v_flip1_dx3, dbg_cut, dbg_nocut, test_a, test_b, test_c, still_mid, still_yw`.
* `work/` scratch: `clip/` and `full/` (extracted frames, 64 MB), contact sheets, debug renders `dbg_*.png`.
* Cache policy for the sweep: each of the 3 workers reuses one cache folder (Blender overwrites its own replay cache); only the hero bakes are kept until the video is done.

## Step 2

### Timeline

| time | what |
|---|---|
| 19:46:26 | owner said "так". `pgrep -fl Blender`: none. `sweep.py` (3 workers, 2 threads each, one reused cache folder per worker), `collect.py`, `charts.py`, `refine.py` written |
| 19:46:33 | phase A started: 90 runs on a grid (3 cups x 6 step rates x fills 70/85/95 % at noise low, plus noise off/high at 1.6/1.8/2.0 steps/s and fills 85/95 %), seed 1, tall-wall twins added automatically |
| 20:30 | all 90 runs done (0 failed); 64 of 90 had liquid beyond the wall; twins running |
| 20:35:58 | **phase A stopped by hand** after 25 of 64 twins (my own processes, killed by name). Reason below |

### Error: the mL measure of step 1 does not survive the sweep

* In the sweep the solver's volume drift is much larger than in the step 1 tests, and of both signs. In runs where
  **nothing** crossed the wall the in-cup volume changed by -12.7 to +23.2 mL (standard cup), -8.5 to +18.3 mL (narrow),
  and the tall-wall twins drifted from -38.5 to +22.2 mL. The drift is largest near the step rate where the simulated
  cup resonates (1.4 to 1.6 steps/s), exactly where the result matters.
* A twin does not cancel it: the twin keeps all its liquid and sloshes higher than the real run, so its drift is not
  the run's drift (example: wide 85 % at 1.4 steps/s, run deficit 68 mL, twin -38 mL, "corrected" 107 mL).
* What is always sound: whether liquid crossed the wall and in which step it first did (a direct observation of
  particles outside the cup).

### What was tried to fix it (20:36 to 21:08), all on no-spill controls and pour tests

| attempt | result | verdict |
|---|---|---|
| count particles instead of volume: particles in every cell, no resampling, so their number is conserved ("count mode") | with "delete particles in obstacle" on, 26 to 42 % of the particles vanish with nothing spilled; with it off only 0.3 to 0.9 % vanish. But then the liquid is not tied to the particle count: the level rises or falls by itself (wide tall-wall control at 1.4 steps/s: -130 mL at particle radius 1.0, +24 at 1.2, +31 at 1.3, +54 at 1.4; standard 70 % at 1.6 steps/s: -19 mL at 1.2) and after a spill the level grows back. Pour tests: 32.7 mL counted against 24.7 mL from geometry, 59.3 against 55.7. "Your walk": 37.4 mL counted while the level fell only 3.6 mL (the solver made 34 mL of liquid) | rejected as the main measure; kept as an upper bound for cross-checks (`data/method2/`) |
| 27 particles per cell | drift +27 mL in 10 steps in the worst control | no better |
| 2 mm grid | drift +96 mL in the same control, 4 times slower | worse |
| 2 solver steps per frame | no drift for 8 steps, then a steady gain (+31 and +46 mL in 20 steps); slosh 14.5 % low, Q 6.5 | rejected |
| flow of particles over the rim ("outflow index") | 1.5 to 3.5 times the true volume in pour tests, and more than the cup holds in the most violent runs | diagnostic only |
| tall-wall twin as drift correction | twin sloshes higher than the run, drifts differently (-38.5 to +22.2 mL) | rejected; the 26 twin runs stay in `runs/` as drift evidence |

Conclusion: at 3 mm cells this solver keeps the liquid volume only to about +-5 to 9 % during resonant sloshing,
whatever the settings. **Final method (band mode as in step 1, no correction, honest noise level):**

* spilled mL = level deficit if liquid crossed the wall, otherwise 0;
* the noise of that number is measured, not assumed: it is the largest level change among the sweep runs in which
  nothing crossed the wall (`data/noise.json`);
* three classes in every table and chart: `0` (nothing crossed the rim), `small` (crossed, amount below the noise),
  `clear` (at least the noise level).

The 90 phase A runs were made with exactly these solver settings, so they are the sweep; nothing was re-run.
The step 1 numbers stand ("your walk" 20.5 mL, which is below the noise level and is therefore class `small`).

### Phase B (21:08): refinement

The rule written before phase A (`refine.py`, border = 3 mL) cannot be used: 3 mL is far below the noise. Phase B
instead refines the one parameter that changes the outcome in normal walking, the fill level: 80 % and 90 % and
70 % with high noise, for 3 cups at 1.6, 1.8, 2.0 steps/s (27 runs), plus seeds 2 and 3 for the reference run
(standard, 85 %, 1.8 steps/s, noise low) and for the worst realistic run of phase A (wide, 95 %, 2.0 steps/s, noise
high). Then 6 repeat runs (same parameters and seed twice more for the worst, the reference and a no-spill run).

### Sweep result (21:22)

| time | what |
|---|---|
| 21:08:11 to 21:19:44 | phase B, 31 runs, 0 failed |
| 21:19:44 to 21:22:17 | 6 repeat runs |
| 21:22 to 21:24 | `collect.py` -> `data/sweep.csv`, `data/noise.json`; `charts.py` -> `spill_map.png`, `cups.png`; `score.py` -> `data/score.md` |

* 127 runs in `data/sweep.csv` (90 phase A, 31 phase B, 6 repeats) + 26 tall-wall drift checks = 153 Mantaflow runs, 32.0 minutes of simulated time, 182 minutes of Blender time. Seeds: 1 everywhere, 2 and 3 for two settings (column `seed`).
* Noise level of the mL measure: 24 mL (largest level change among the 39 runs in which nothing crossed the rim: -12.7 to +23.2 mL, median size 4.8 mL).
* Repeat runs (same parameters, same seed, same thread count): identical to 0.0 mL and the same first-spill step, three settings. One run is reproducible.
* Worst realistic: wide cup, 95 % full, 2.0 steps/s, noise high: 83 mL (seeds 2 and 3: 118 and 108 mL). Best: 0 mL, nothing over the rim (28 of 90 realistic runs). Threshold (3x): passed against the noise level (3.5x).
* Everything else is in `data/score.md`, generated by `score.py`.

### Housekeeping notes

* `runs_bandmode/sweep_bandmode.csv` is the first, twin-corrected table of phase A. It is kept as the record of the rejected correction and is not used.
* **Slip:** at about 21:23 I removed `data/score_auto.md` with `rm` instead of moving it to the Trash. It was a draft that `score.py` had written a minute earlier and is identical to the first version of `data/score.md`; nothing else was deleted. From here on nothing is removed except by moving it to the Trash at the end.
* `refine.py` (the border rule written before phase A) was not used, see "Phase B". The twin-check phase of `sweep.py` was not run.
* More throw-away items for the Trash at the end: `cache/w0, w1, w2` (sweep worker caches), `work/*.json` test outputs stay in git as the record.

## Step 3: the video (started 21:32 after "Так" at STOP 2)

### Timeline

| time | what |
|---|---|
| 21:32 | `pgrep -fl Blender`: none running. Re-read the step 3 brief, looked at clip frames 150 to 300, planned the shots |
| 21:36 to 21:50 | three test bakes of the hero runs at a finer grid (2.0 and 2.5 mm), same parameters and seed |
| 21:38 to 21:46 | `video.py` (timeline, compositor, Pillow text), `plan.py` (which logged runs play which part), `render_all.py`, `sound.py` |
| 21:45 | render jobs started: "your walk", grid tiles, then the hero runs (never more than 3 Blender processes) |

### Hero runs at a finer grid (same parameters, same seed)

| run | grid | spilled | first drop over the rim | Blender time |
|---|---|---|---|---|
| worst realistic (wide, 95 %, 2.0 steps/s, noise high, seed 1), sweep | 3.0 mm | 83.0 mL | step 2 (0.575 s) | 97 s |
| same | 2.5 mm | 95.0 mL | step 1 (0.475 s) | 365 s |
| same | 2.0 mm | 89.4 mL | step 1 (0.475 s) | 788 s |
| best realistic (narrow, 70 %, 2.0 steps/s, noise high, seed 1), sweep | 3.0 mm | 0 (nothing over the rim) | none | 38 s |
| same | 2.0 mm | 0 (nothing over the rim; level change +1.3 mL) | none | 312 s |

The three grids agree within the noise of the measure (24 mL) and step by step (in-cup volume after steps 3 / 10 / 20:
462, 408, 403 mL at 3 mm; 454, 405, 393 at 2.5 mm; 451, 408, 406 at 2.0 mm). The first drop crosses the rim one step
earlier on the finer grids (0.2 mL at the end of step 1). **The video uses the 2.0 mm bakes and their own numbers**
(89 mL, first spill step 1), not the sweep's 83 mL / step 2. Both are given in `stats.md`.

Why the best hero is the narrow cup at 70 % and not the wide cup at 70 %: with the same shaky walk the wide cup at
70 % still spilled 26 mL in the sweep (`wid_f200_p70_high_s1`); narrow and standard cups at 70 % spilled nothing. Both
hero runs use the identical walk (2.0 steps/s, noise high, seed 1), so the cups in the split screen really move in sync.

### Decisions and facts about the picture

* **Freeze frame = clip frame 250**, not 246. Frame 246 is the first visible crossing of the rim (`data/clip.json`);
  at 250 (4 file frames = 0.03 s real later) the coffee over the rim is clear. The labels are unchanged (step 2 in
  frame, 1.6 steps/s). `FILL ~91 %` comes from the owner's ruler (`input/mug.txt`), the mug is opaque, so the label
  says "measured with a ruler".
* The clip plays from frame 202 to 250 in its own slow motion (label `REAL · 4x SLOW-MO`, the measured factor), cropped
  to the left 1080 px of the frame; the freeze is at 1.6 s. Then the frozen picture is only enlarged (3.4x on the mug).
  Nothing in the footage is changed. Red line and mug position were measured by eye on frame 250 at 5x zoom.
* Sim pictures are shown in a thin-line window = the simulated box. Liquid that leaves the box is gone (open borders).
* Sim sections play in real time (sim frame nearest to the video time; the sim has 40 frames/s, the video 30).
* Split screen: 1x, then 0.5x from 0.15 s before to 1.05 s after the first drop over the rim, then 1x; it ends in
  step 8 of 20. The counter under each cup is "spilled so far" = level drop at the end of each finished step, made
  monotone from below (never more than any later reading), 0 before the first crossing, and ends at the logged value.
  The cup's motion in the frame = the walking model's acceleration integrated twice, everything slower than 1 Hz
  removed (camera moving at the mean walking speed), drawn at the same scale as the cup.
* Tile labels in the 3x3 grid are the numbers of the bakes that are on screen (re-baked with the surface mesh on),
  see the table below; the counter `127 RUNS` is the sweep (`data/sweep.csv`).

### Errors and fixes (step 3)

* `ffmpeg -vsync 0` does not exist in this build -> `-fps_mode passthrough`. Frame numbering checked against the
  step 1 extraction (frame 250 matches).
* `sim.py`: I turned the list of frames to render into a set inside the parameters, the result file could not be
  written (JSON). One broken file `data/step3/g_std_f240_p85_low_s1.json` was produced and then overwritten by the
  proper run. Fixed (separate variable).
* Turning on the surface mesh changes a run slightly (the solver makes extra calls): `std_f240_p85_low_s1` gives
  28.8 mL with mesh, 30.2 mL in the sweep, same first-spill step. So the tiles are labelled with their own numbers.
* 21:51 stopped my own hero render job after 1 minute to widen the slow-motion window, restarted it.
* Sound: searched Wikimedia Commons (no account) for CC0 footsteps on a floor and for water slosh / splash: nothing
  usable (one spoken word, thunder, a thud). **All sim sounds are synthesised in `sound.py`**, triggered by the
  simulation traces; the real part keeps the clip's own sound. No sound file was downloaded, so there is no
  `sound_credit.txt`.

### Error: rendering inside the bake process changes the run (found 22:21 to 22:30)

The first render pass (21:45 to 22:29) ran each simulation again and rendered the needed frames in the same Blender
process (`sim.py` with `render`). Its results are not the same as a bake without rendering:

| run | bake without render | bake with render in the same process |
|---|---|---|
| hero worst, 2.0 mm | 89.4 mL, first drop over the rim at frame 20 | 91.5 mL, frame 21 |
| hero best, 2.0 mm | nothing over the rim (most outside the wall at one time: 0.08 mL, below the 0.1 mL threshold) | 0.36 mL outside the wall in step 17: "crossed", level change +8.8 mL |
| your walk, 3 mm | 20.5 mL, step 2 (step 1 run, no mesh) | 20.6 mL, step 2 |
| tile standard 85 % 2.0 steps/s | sweep: crossed in step 9, level drop -0.8 mL | nothing over the rim |

Runs with identical settings and no rendering repeat exactly (step 2). So the renderer, which reads the fluid cache
back for its own copy of the scene, disturbs the solver. Consequences if left alone: numbers of the same run differ
between the preview pass and the final pass, and frames from two slightly different simulations would be mixed.

**Fix (22:30):** picture and numbers are separated.

1. `sim.py` + `export_mesh`: one clean bake per run (no rendering) that stores the liquid surface of every frame
   (`cache/b_<run>/mesh/m_%04d.npz`) and the result JSON (`data/step3/<run>.json`).
2. `render_mesh.py`: draws stored surfaces with the same look (`look.py`), no simulation. Preview and final use the
   same bake, so every number on screen belongs to the liquid on screen, and the final needs no new bake.

The results and logs of the first render pass are kept as the record (`data/step3/renderpass/`, `logs/render_*.log`);
its 656 pictures (`frames/yw`, `frames/hero_*`, `frames/g_*`) are not used and go to the Trash at the end.

Note on the best hero: its "nothing over the rim" rests on a small margin (0.08 mL seen beyond the wall against the
0.1 mL threshold fixed in step 1), and one disturbed re-bake had a 0.36 mL drop in step 17. In the 3 mm sweep run it
was 0.01 mL. The level in the cup does not drop in any of them.

### Clean bakes and render-only pass (22:32 to 23:08)

| time | what |
|---|---|
| 22:32 to 22:44 | 12 clean bakes with surface export (3 at once): heroes at 2.0 mm, "your walk" and 9 grid tiles at 3 mm; 0 failed |
| 22:44 to 23:08 | `render_mesh.py`: 614 pictures for the preview (72 "your walk" at 960 px, 82 + 82 hero at 704 / 800 px, 9 x 42 tiles at 400 px), 3 Blender processes, about 7 to 13 s per picture when three share the GPU |
| 23:08 to 23:10 | preview composed (`video.py compose preview`), sound (`sound.py preview`), mux, three stills |

The clean bakes repeat the logged runs exactly, so every label in the video equals the log:

* hero worst: 89.38 mL, first drop over the rim in step 1 (= test bake 89.38 mL); hero best: nothing over the rim, level change +1.31 mL (= test bake); "your walk": 20.47 mL, step 2 (= step 1 run 20.47 mL). So the surface mesh does not change a run; rendering in the same process did.
* grid tiles, level drop / crossed the rim / first step:

| tile | sweep run | clean bake (shown in the video) | discarded bake-and-render pass |
|---|---|---|---|
| standard, 85 %, 1.4 steps/s | -11.63 mL, crossed 0, step 0 | -11.63 mL, crossed 0, step 0 | -12.04 mL, crossed 0, step 0 |
| standard, 85 %, 2.0 steps/s | -0.79 mL, crossed 1, step 9 | -0.79 mL, crossed 1, step 9 | -3.46 mL, crossed 0, step 0 |
| standard, 85 %, 2.4 steps/s | +30.15 mL, crossed 1, step 3 | +30.15 mL, crossed 1, step 3 | +28.80 mL, crossed 1, step 3 |
| standard, 70 %, 1.8 steps/s | +0.65 mL, crossed 0, step 0 | +0.65 mL, crossed 0, step 0 | +0.81 mL, crossed 0, step 0 |
| standard, 80 %, 1.8 steps/s | +0.52 mL, crossed 0, step 0 | +0.52 mL, crossed 0, step 0 | +0.94 mL, crossed 0, step 0 |
| standard, 90 %, 1.8 steps/s | -0.44 mL, crossed 1, step 3 | -0.44 mL, crossed 1, step 3 | +0.72 mL, crossed 1, step 3 |
| standard, 95 %, 1.8 steps/s | +13.13 mL, crossed 1, step 2 | +13.13 mL, crossed 1, step 2 | +13.21 mL, crossed 1, step 2 |
| narrow, 85 %, 1.8 steps/s | +8.94 mL, crossed 1, step 4 | +8.94 mL, crossed 1, step 4 | +8.72 mL, crossed 1, step 4 |
| wide, 85 %, 1.8 steps/s | +4.82 mL, crossed 0, step 0 | +4.82 mL, crossed 0, step 0 | -0.95 mL, crossed 1, step 19 |

### Preview (`out/preview.mp4`, 23:10)

* 10.0 s = seven windows of the 24 s timeline (1.0-2.4, 3.2-4.4, 5.6-6.8, 8.4-9.6, 11.0-12.4, 16.4-18.6, 21.4-22.8 s), hard cuts between them. 1080x1080, 30 fps, H.264 yuv420p, AAC 48 kHz.
* Sound: -16.0 LUFS integrated (ffmpeg ebur128), peak -0.9 dBFS, 0.5 s fade-in, 1 s fade-out; 24 footsteps and 32 splashes triggered by the simulation traces (`data/step3/sound_preview.json` lists every event). I cannot listen to it; levels and event times are checked, the character of the synthesised sounds is not.
* Looked at 8 frames taken from the finished file (`work/pv_a.jpg`, `work/pv_b.jpg`): liquid clearly visible, no overlaps after two fixes (the wide tile covered its neighbour's label -> every tile now shows the same 104 mm window; `FIRST SPILL` tag ran off the frame -> anchored to the right edge). Smallest captions raised to 24 px.
* The split-screen counter uses the same three classes as the tables: `0 mL` until coffee crosses the rim, `<24 mL` while the level drop is below the noise, then the number.
* Stills: `out/still_1.png` (2.3 s, frozen real frame with the measured numbers), `out/still_2.png` (12.2 s, grid), `out/still_3.png` (18.0 s, split screen).

### For the Trash at the end (step 3 so far)

`frames/yw`, `frames/hero_worst`, `frames/hero_best`, `frames/g_*` (pictures of the discarded pass), `cache/hero_worst_dx20`, `cache/hero_worst_dx25`, `cache/hero_best_dx20`, `cache/hero_worst`, `cache/hero_best`, `cache/yw`, `cache/g_*` (caches of test and discarded bakes), `work/t_*.png|jpg`, `work/pv*`, `work/_lufs.wav`, `frames/comp_preview`. Kept until the final is done: `cache/b_*` (clean bakes with the stored surfaces), `frames/m_*`, `frames/real`.

## Step 3, final (after the "так" at STOP 3)

| time | what |
|---|---|
| 00:32 | `pgrep -fl Blender`: none. `video.py jobs final`: 2124 simulation pictures needed (120 "your walk", 192 + 192 hero, 9 x 180 tiles), 614 of them already there from the preview |
| 00:32 to 01:06 | `render_all.py 3 mesh ...` under `caffeinate -i`: the 1510 missing pictures from the stored surfaces, 3 Blender processes, 12 jobs, 0 failed. No new bake: the final shows the same 12 bakes as the preview |
| 01:06 | first `video.py compose final` stopped: `FileNotFoundError: frames/m_yw/yw_0189.png` (see below) |
| 01:07 | fixed, composed 720 frames, sound, mux -> `out/coffee_walk_1x1.mp4` |
| 01:08 | looked at 27 frames taken from the finished file (`work/fv_0.jpg`, `fv_1.jpg`, `fv_2.jpg`), stills rewritten from the final timeline, `stats.py` -> `stats.md` |
| 01:09 | throw-away files moved to the Trash (list below) |

### Errors and fixes

* **Missing picture at the section joins.** The 0.3 s cross-fades held the previous section at "its end minus 1 ms", a time that is not a video frame, so the nearest simulation frame (e.g. `yw` frame 189) was not in the render list. The preview never crossed a join, so it did not show. Fix: the cross-fade holds the previous section's last real video frame (end minus 1/30 s), which is in the list. Nothing was re-rendered.
* **Peak of the final sound.** The first final mix measured a true peak of -0.1 dBFS (the limiter capped samples at -1 dBFS, the peak between samples was higher). Limiter ceiling lowered to -2 dBFS; result: -16.1 LUFS integrated, true peak -1.0 dBFS, measured again on the finished mp4 (after AAC): -16.1 LUFS, -1.0 dBFS.
* **Correction to the preview note above:** "24 footsteps and 32 splashes" is the count for the whole 24 s timeline, not for the 10 s preview (the preview played the part of them inside its seven windows). In the final: 24 footsteps (C 3, D 1, E 3, F 10, G 7) and 32 splashes (C 3, D 2, E 2, F 18, G 7); every event with its time and run is in `data/step3/sound_final.json`.
* **Slip with the Trash:** the pattern `work/t_*` also caught four step 1 test outputs that are in git (`work/t_impulse.json`, `t_mid.json`, `t_mid_stills.json`, `t_strong.json`). Moved straight back from the Trash; `git status` shows no deleted file.
* The per-run logs `logs/mesh_<run>.log` hold the final pass only (the preview pass wrote to the same names); the one-line summaries of both passes are in `logs/render.log`.

### The final file

* `out/coffee_walk_1x1.mp4`: 1080x1080, 30 fps, 720 frames, 24.00 s, H.264 yuv420p + AAC 48 kHz, 5.2 MB, container metadata stripped (`-map_metadata -1`).
* Sound: the real clip's own sound in 0-2.1 s and 23-24 s (one gain for both), synthesised footsteps, slosh and splashes in the sim parts (no downloaded sound, so no `sound_credit.txt`). 0.5 s fade-in, 1 s fade-out. I cannot listen; levels and event times are checked.
* Checked in the 27 frames: liquid clearly visible in every sim part, no text over a cup or the liquid, smallest captions 24 px. During the 0.3 s cross-fades two sections overlap by design.
* Things on screen worth knowing: the split-screen counter shows `0 mL` until 0.1 mL is beyond the wall, `<24 mL` while the level drop is under the noise, then the number; it reaches `~34 mL` by step 8, where the 5 s section ends, and the full 20 steps give the 89 mL shown before and after. The freeze is clip frame 250 (first rim crossing: frame 246). `4x SLOW-MO` is the measured factor (the note in `input/` says 8x).
* Stills: `out/still_1.png` (2.3 s), `out/still_2.png` (12.2 s), `out/still_3.png` (18.0 s).

### Moved to the macOS Trash (`~/.Trash/coffee-walk-2026-12-22/`, 19 GB, nothing deleted)

* test and sweep caches, caches of the discarded bake-and-render pass (`cache/`): `t_impulse` (132M), `d_nofrac` (32M), `d_band3` (33M), `d_nofrac_band3` (15M), `v_dx25` (361M), `v_dx25_band3` (166M), `v_dx35` (135M), `v_tmin3` (417M), `v_fps120` (563M), `v_apic3` (394M), `v_flip1` (288M), `v_flip1_t2` (398M), `v_flip1_dx3` (165M), `dbg_cut` (48M), `dbg_nocut` (48M), `test_a` (568M), `test_b` (657M), `test_c` (669M), `still_mid` (535M), `still_yw` (258M), `w0` (354M), `w1` (440M), `w2` (354M), `hero_worst_dx20` (1.5G), `hero_worst_dx25` (928M), `hero_best_dx20` (847M), `hero_worst` (1.5G), `hero_best` (850M), `yw` (644M), `g_nar_f180_p85_low_s1` (442M), `g_std_f140_p85_low_s1` (656M), `g_std_f180_p70_low_s1` (478M), `g_std_f180_p80_low_s1` (510M), `g_std_f180_p90_low_s1` (577M), `g_std_f180_p95_low_s1` (589M), `g_std_f200_p85_low_s1` (487M), `g_std_f240_p85_low_s1` (430M), `g_wid_f180_p85_low_s1` (685M)
* pictures of the discarded pass and the composited frames, which `video.py compose` rebuilds in a minute (`frames/`): `yw` (57M), `hero_worst` (37M), `hero_best` (46M), `g_nar_f180_p85_low_s1` (6.3M), `g_std_f140_p85_low_s1` (6.4M), `g_std_f180_p70_low_s1` (6.4M), `g_std_f180_p80_low_s1` (6.4M), `g_std_f180_p90_low_s1` (6.4M), `g_std_f180_p95_low_s1` (6.4M), `g_std_f200_p85_low_s1` (6.4M), `g_std_f240_p85_low_s1` (6.6M), `g_wid_f180_p85_low_s1` (6.4M), `comp_preview` (228M), `comp_final` (548M)
* scratch (`work/`): `_lufs.wav` (4.4M), `clip` (21M), `full` (64M), `dbg_cut_0027.png` (840K), `dbg_nocut_0027.png` (1.0M), `dbg_sheet.jpg` (20K), `pv` (2.9M), `sheet_a.jpg` (208K), `sheet_all.jpg` (364K), `sheet_b.jpg` (224K), `sheet_c.jpg` (216K), `sheet_d.jpg` (224K), `sheet_e.jpg` (508K), `sheet_f.jpg` (252K), `sheet_g.jpg` (228K), `stills_sheet.jpg` (84K), `t_8.6.png` (376K), `t_9.5.png` (372K), `t_a.png` (668K), `t_ab.jpg` (128K), `t_b.png` (592K), `t_c0.png` (524K), `t_c1.png` (356K), `t_c2.png` (372K), `t_c3.png` (372K), `t_ce.jpg` (88K), `t_f.png` (336K), `t_f_0.3.png` (656K), `t_f_0.9.png` (628K), `t_f_23.5.png` (616K), `t_fa.jpg` (136K), `t_h0.png` (340K), `t_h1.png` (324K), `t_h2.png` (328K), `t_h3.png` (336K), `t_hero.jpg` (52K), `t_hh.jpg` (204K), `video_preview.mp4` (2.0M), `sound_preview.wav` (1.8M)

Kept in the folder, not in git: `cache/b_*` (the 12 clean bakes with the stored surfaces, 12 GB), `frames/m_*` (2124 pictures) and `frames/real` (clip frames), so the video can be recomposed or re-rendered without a new bake; `work/video_final.mp4`, `work/sound_final.wav`; measurement pictures in `work/` (`clip_plan.jpg`, `hand_check.jpg`, `mug*.jpg`, `strike*.jpg`, `watch_find.jpg`, `pv_a.jpg`, `pv_b.jpg`, `fv_*.jpg`); `out/preview.mp4`; `.venv`.

## Step 3, change after the final: the freeze graphics sit on the photo (2026-12-22)

Asked by the owner after seeing the final: the numbers of the freeze should be on the photo itself, not on a separate white panel, and the frame need not be zoomed in so much.

| time | what |
|---|---|
| 02:05 | looked at the frozen frame (clip frame 250) plain and zoomed. The 3.4x zoom is soft (a 116 px wide mug blown up to 394 px) |
| 02:10 | `video.py`: the white panel is gone and the freeze is no longer zoomed (`Z1 = 1.0`). On the full frame, one after another: `STEP 1` at the rear foot (1.6 s), `STEP 2`, `1.6 STEPS/S`, `COUNTED IN FRAME` at the front foot (1.8 s), the red line along the liquid surface with `FIRST SPILL` (2.1 s), a ruler drawn on the mug with `FILL ~91 %`, `MEASURED BY RULER` (2.4 s). White text with a soft shadow, no panel |
| 02:12 | first try failed: `NameError: ImageFilter` (import missing). Added to the import line |
| 02:17 | first version kept as `out/coffee_walk_1x1_v1.mp4`, `out/still_1_v1.png`, `work/video_final_v1.mp4` (nothing overwritten without a copy) |
| 02:17 to 02:18 | `video.py compose final` (720 frames), `mux final` with the unchanged `work/sound_final.wav`, stills. No Blender run, no new bake or render: the same 2124 simulation pictures |
| 02:19 | looked at 12 frames taken from the new file (`work/fv2_0.jpg`) and 9 more around the freeze |

* Nothing measured has changed: the same numbers as before (`STEP 2 IN FRAME`, 1.6 steps/s, fill 91 % from `input/mug.txt`), only where they are drawn. Positions of the labels (`FOOT1`, `FOOT2`, `RULER_TOP`, mug tilt 6 degrees) were read by eye on frame 250; they place graphics, they are not measurements.
* The ruler on the mug is to the mug's scale (5.5 cm inside depth, red bar = 5.0 cm of coffee). The mug is opaque: the fill comes from the owner's ruler, not from the footage, hence `MEASURED BY RULER`.
* `STEP 1` is new on screen: heel strike 1 (clip frame 177), the rear foot in the frozen frame. Counted in frame, like step 2.
* Because the mug is small in the unzoomed frame, the sim cup now starts at the real mug's place and size and grows to the centre during the cross-fade (it starts moving at 3.15 s instead of 3.6 s); the `SIM SPILLS` text comes at 3.8 s instead of 3.5 s so the cup never passes under it. Sim time, the sound and every other section are unchanged.
* The last second (23 to 24 s) returns to the same frozen frame with the same graphics.
* New file: 1080x1080, 30 fps, 720 frames, 24.00 s, H.264 yuv420p + AAC 48 kHz, 5.0 MB; measured again: -16.1 LUFS, true peak -1.0 dBFS. `out/still_1.png` is now at 2.9 s (was 2.3 s).
* For the Trash later (not moved yet, the owner may want to compare): `out/coffee_walk_1x1_v1.mp4`, `out/still_1_v1.png`, `work/video_final_v1.mp4`, `frames/comp_final` (rebuilt by `compose`).

## Step 3, change after the final: new sound, light music and light effects (2026-12-22)

Asked by the owner: take the awful sounds out, put light music and light sound effects instead.

| time | what |
|---|---|
| 02:40 | measured the first mix (`work/sound_final_v1.wav`): the level sits near silence (median of 50 ms windows -45 dB) with bursts up to -5 dB, 75 % of the energy under 150 Hz (the step thumps), the rest band noise (slosh, splashes) and the slowed clip's own sound. That is why it was unpleasant: loud bangs and hiss out of silence |
| 02:48 | `sound.py` rewritten. Music: 12 bars at 120 beats per minute (so 3, 5, 8, 10, 16, 21, 23 s fall on beats), soft pad chords, a kalimba-like arpeggio, a soft bass, all in C major. Effects: a soft low "tok" on each step, a short water-drop tone on each spill, four rising notes when the freeze labels appear, two notes when the rule appears. Everything is made of sine tones; no noise source, no downloaded file, so still no `sound_credit.txt` |
| 02:49 | second pass: less pad and bass, softer taps, a quiet octave on top of the melody (the first pass had 67 % of its energy in 150 to 500 Hz, too thick) |
| 02:49 | `video.py mux final`: picture untouched (`work/video_final.mp4`), only the sound replaced |

* Kept from before: step taps on the step times of the run on screen and drops when liquid appears beyond the cup wall, both from the simulation traces (`data/step3/sound_final.json` lists every event). 24 steps (C 3, D 1, E 3, F 10, G 7) and 26 drops (C 3, D 2, E 2, F 12, G 7); 6 more drops in the grid part are left out because they fell within 0.12 s of another one.
* Removed: the slosh noise, the noise splashes, the thump steps, and the real clip's own sound (0 to 2.1 s and 23 to 24 s). This departs from the brief ("real clip keeps its own sound") on the owner's request; it is one block in the first version of `sound.py` (git) if it is wanted back under the music.
* Measured on the finished mp4: -16.0 LUFS integrated, true peak -3.9 dBFS, loudness range 1.5 LU (the first mix had bursts 40 dB above its median). No sample reaches the limiter. Energy: 10 % under 150 Hz, 61 % 150 to 500 Hz, 29 % 500 Hz to 2 kHz, nothing above 5 kHz. 0.5 s fade-in, 1 s fade-out as before.
* **I cannot listen.** The numbers and the spectrogram say: tonal, even, no noise, no bangs. Whether the tune is pleasant only the owner can tell.
* Kept, not overwritten: `out/coffee_walk_1x1_v2.mp4` (the picture of this version with the first sound), `work/sound_final_v1.wav`, `data/step3/sound_final_v1.json`. `out/preview.mp4` still has the first sound.
* For the Trash later, with the files listed in the section above: `out/coffee_walk_1x1_v2.mp4`, `work/sound_final_v1.wav`.
