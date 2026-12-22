# score.md: what the sweep shows

Every number below is computed by `score.py` from `data/sweep.csv`, `data/noise.json` and `runs/*.json`. Nothing is adjusted.

## Runs

* 121 sweep runs (phase A grid 90, phase B refinement 31), plus 6 repeat runs and 26 tall-wall drift checks.
* Simulated time in total: 32.0 minutes of walking and standing (153 Mantaflow runs, 182 minutes of Blender time, 3 processes).
* Each run: 20 steps from standstill, then 1.5 s standing. Grid 3 mm, 40 frames/s.

## How to read the mL

* **0** = no coffee crossed the rim (direct observation, exact).
* **<24 mL** ("small") = coffee did cross the rim, but the amount is below what this simulation can measure. Reason: in the 39 runs where nothing crossed the rim, the liquid volume in the cup still changed by -12.7 to +23.2 mL (median size 4.8 mL). That is the solver's own volume drift.
* **24 mL or more** ("clear") = measured drop of the liquid level in the cup, good to about +-24 mL.

## Normal walking (1.6 to 2.0 steps/s): how often coffee crosses the rim

| fill | noise | runs | none (0) | small | clear | first drop over the rim (step) |
|---|---|---|---|---|---|---|
| 70 % | low | 9 | 9 | 0 | 0 | never |
| 70 % | high | 9 | 5 | 2 | 2 | 6 to 15, median 14 |
| 80 % | low | 9 | 6 | 3 | 0 | 3 to 20, median 6 |
| 85 % | off | 9 | 6 | 3 | 0 | 3 to 5, median 4 |
| 85 % | low | 9 | 2 | 7 | 0 | 3 to 18, median 9 |
| 85 % | high | 9 | 0 | 7 | 2 | 3 to 20, median 5 |
| 90 % | low | 9 | 0 | 8 | 1 | 2 to 5, median 3 |
| 95 % | off | 9 | 0 | 7 | 2 | 2 to 3, median 2 |
| 95 % | low | 9 | 0 | 6 | 3 | 2 to 3, median 2 |
| 95 % | high | 9 | 0 | 3 | 6 | 2 to 3, median 2 |

By cup (normal walking, seed 1, all noise levels): runs with a clear spill / runs

| cup | 70 % | 80 % | 85 % | 90 % | 95 % |
|---|---|---|---|---|---|
| narrow | 0 / 6 | 0 / 3 | 0 / 9 | 0 / 3 | 0 / 9 |
| standard | 0 / 6 | 0 / 3 | 0 / 9 | 0 / 3 | 5 / 9 (max 37 mL) |
| wide | 2 / 6 (max 28 mL) | 0 / 3 | 2 / 9 (max 40 mL) | 1 / 3 (max 25 mL) | 6 / 9 (max 83 mL) |

## Worst and best realistic setting

* **Worst:** wide cup, 95 % full, 2.0 steps/s, noise high, seed 1: **83 mL** in 20 steps, first drop over the rim in step 2.
  Top five: wide 95 % 2.0/s high = 83 mL; wide 95 % 1.8/s high = 79 mL; wide 95 % 2.0/s low = 49 mL; wide 95 % 2.0/s off = 46 mL; wide 95 % 1.6/s high = 42 mL.
* **Best:** 28 of 90 realistic runs spill nothing at all (0 mL, nothing crosses the rim).
  * 70 % full: 14 of 18 runs with nothing over the rim.
  * 80 % full: 6 of 9 runs with nothing over the rim.
  * 85 % full: 8 of 27 runs with nothing over the rim.
  * 90 % full: 0 of 9 runs with nothing over the rim.
  * 95 % full: 0 of 27 runs with nothing over the rim.
  The same setting with other seeds: seed 2: 118 mL, seed 3: 108 mL.
* **Threshold check (worst against best must differ at least 3x):** best is 0 mL, so a ratio cannot be formed; the worst (83 mL) is 3.5 times the measurement noise (24 mL). **Passed.**

## The rule the data shows

**Fill the cup to about three quarters, not to the top.** Normal walking, steady hand: at 70 % full nothing crossed the rim in 9 of 9 runs, at 80 % in 6 of 9; at 90 and 95 % coffee crossed the rim in 18 of 18 runs, always within the first 5 steps.
With a shaky hand even 70 % is not safe in every cup: nothing crossed the rim in 5 of 9 runs.
Second, weaker rule: **a narrow cup spills less than a wide one.** Clear spills in normal walking: narrow 0 of 30 runs, standard 5 of 30, wide 11 of 30.

The step rate, inside normal walking, shows no trend that rises above the noise.

## Reference run and one-parameter variations

Reference: standard cup, 85 % full, 1.8 steps/s, noise low, seed 1: **<24 mL** (level change +0.1 mL, first drop over the rim in step 15, highest surface 99.84 mm, rim 100 mm).

| changed parameter | value -> result (first drop over the rim) |
|---|---|
| step rate | 1.4/s: 0; 1.6/s: <24 mL (step 5); 1.8/s: <24 mL (step 15); 2.0/s: <24 mL (step 9); 2.2/s: <24 mL (step 3); 2.4/s: 30 mL (step 3) |
| fill | 70 %: 0; 80 %: 0; 85 %: <24 mL (step 15); 90 %: <24 mL (step 3); 95 %: <24 mL (step 2) |
| cup | narrow: <24 mL (step 4); standard: <24 mL (step 15); wide: 0 |
| noise | off: 0; low: <24 mL (step 15); high: <24 mL (step 4) |
| seed | seed 1: <24 mL (step 15); seed 2: <24 mL (step 6); seed 3: <24 mL (step 15) |

## Effect of each parameter (normal walking)

* **Shaky hand (noise high against low):** 27 pairs with everything else equal. The level drop is larger with high noise in 21 of 27; median difference +7.7 mL. Coffee crossed the rim in 22 of 27 high-noise runs against 16 of 27 low-noise runs.
* **narrow cup:** coffee crossed the rim in 18 of 30 runs, clear spill in 0; largest 17 mL.
* **standard cup:** coffee crossed the rim in 21 of 30 runs, clear spill in 5; largest 37 mL.
* **wide cup:** coffee crossed the rim in 23 of 30 runs, clear spill in 11; largest 83 mL.
* **Step rate, whole range 1.4 to 2.4 steps/s (noise low, 85 % full):** narrow: 1.4/s 0, 1.6/s <24, 1.8/s <24, 2.0/s 0, 2.2/s 0, 2.4/s <24; standard: 1.4/s 0, 1.6/s <24, 1.8/s <24, 2.0/s <24, 2.2/s <24, 2.4/s 30 mL; wide: 1.4/s 68 mL, 1.6/s <24, 1.8/s 0, 2.0/s <24, 2.2/s 56 mL, 2.4/s 110 mL.

## Repeatability and seeds

* same parameters and seed, 3 runs (`std_f180_p70_low_s1`): level drop +0.7, +0.7, +0.7 mL (spread 0.0 mL); first drop over the rim in step 0, 0, 0.
* same parameters and seed, 3 runs (`std_f180_p85_low_s1`): level drop -0.1, -0.1, -0.1 mL (spread 0.0 mL); first drop over the rim in step 15, 15, 15.
* same parameters and seed, 3 runs (`wid_f200_p95_high_s1`): level drop +83.0, +83.0, +83.0 mL (spread 0.0 mL); first drop over the rim in step 2, 2, 2.
* different seeds, standard 85 % 1.8/s noise low: seed 1: <24, first step 15; seed 2: <24, first step 6; seed 3: <24, first step 15.
* different seeds, wide 95 % 2.0/s noise high: seed 1: 83 mL, first step 2; seed 2: 118 mL, first step 2; seed 3: 108 mL, first step 2.

## Agreement with Mayer & Krechetnikov (2012)

* **Natural frequency.** Paper: about 3.65 Hz for a typical cup. Formula here: 3.62 Hz. Simulated cup: 3.21 Hz (-11.3 %): the simulated coffee sloshes slower than real coffee, so every resonance in the map sits at a lower step rate than in reality (open triangles in `spill_map.png`).
* **When it spills.** Paper: most often after 7 to 10 steps. Here, normal walking: 85 % full with a steady hand, first drop over the rim in step 3 to 18, median 9 (7 runs): consistent. 95 % full: step 2 to 3 in all 27 runs: earlier than the paper. All runs between 80 and 90 % full: median step 4 (31 runs).
* **Noise.** Paper: irregular motion and not watching the cup increase spilling. Here: more spilled with high noise in 21 of 27 like-for-like pairs.
* **Resonance.** The paper does not claim that a harmonic of the walk hits the cup's mode. In this sweep one cup shows it clearly: the wide cup at 1.4 steps/s, where two pushes per step match its simulated mode, spills 68 mL at 85 % full, against <24 mL at 1.6 and 0 at 1.8 steps/s. For the standard and the narrow cup no such peak rises above the noise.
* **Fast walking.** The largest value of each cup at 95 % full (noise low) is at 2.4 steps/s for the narrow cup (28 mL), 2.4 steps/s for the standard cup (58 mL), 2.4 steps/s for the wide cup (156 mL). In our model the sway and the start-up push grow with speed.

## Cross-check with the particle-count method (upper bound)

* "your walk" (real mug, 91 % full, 1.60 steps/s): level method 20.5 mL (first drop over the rim in step 2); particle count 37.4 mL (step 2), while the count-mode solver itself made +33.8 mL of liquid.
* reference run: level method 0.0 mL (first drop over the rim in step 15); particle count 1.7 mL (step 15), while the count-mode solver itself made +16.2 mL of liquid.
The two methods agree on whether and when coffee crosses the rim. On the amount they differ by up to a factor of two, the count giving more.

## Limits (what these numbers are not)

* mL are good to about +-24 mL. The map separates "nothing", "a little" and "a lot", not 30 mL from 40 mL.
* Grid 3 mm: the rim height is known to one cell. At 95 % full the gap to the rim (4 to 5 mm) is about one and a half cells.
* The simulated cup sloshes 11 % too slowly and is damped more than real coffee (quality factor about 10).
* The walking motion comes from one clip of one person who does not steady the mug (2.5 steps measured), scaled to other step rates by a simple rule. The cup does not tilt in the model.
* One seed per grid point. Different seeds change a large spill by tens of mL (83, 118, 108 mL above) and move the first drop by several steps.
* Identical runs repeat exactly (spread 0.0 mL).
