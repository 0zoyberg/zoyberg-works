# Colosseum 1349: sweep score

- Runs: **171** (110 coarse Latin-hypercube + 61 refine around the 5 best coarse runs), total simulation time 247 min (3 processes in parallel).
- Runs where at least one bay-storey fell: 103 of 171. Runs above the everything-falls baseline: 54.
- **Best match: 94.0 %** (run r016, number 126 in sweep order).
- Its parameters: epicentre azimuth 120 deg, PGA 0.308 g on firm ground, dominant frequency 0.47 Hz, duration 16.8 s, south plate x2.46 (= 0.76 g on the south side), joints 0.1 MPa, seed 2016, peak ground displacement 0.395 m on firm ground.
- Its result: 200 bay-storeys fall (156 in the south half, 36 in the north half); the real ruin lost 188.

## Baselines (same score, IoU of fallen bay-storeys)

- No earthquake: 0.0 %
- Everything falls: 58.8 %
- Random collapse with the same number of fallen cells (188), mean of 100 draws: 41.4 % (best draw 46.9 %)

## Top 10 runs

| # | run | match | fallen (S / N half) | azimuth | PGA g | Hz | s | south x | joints MPa | seed |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | r016 | 94.0 % | 200 (156 / 36) | 120 | 0.308 | 0.47 | 16.8 | 2.46 | 0.1 | 2016 |
| 2 | r018 | 91.8 % | 188 (156 / 24) | 270 | 0.251 | 0.406 | 21.1 | 2.41 | 0.02 | 2018 |
| 3 | c087 | 90.4 % | 170 (150 / 16) | 90 | 0.305 | 0.545 | 15.1 | 2.48 | 0.1 | 1087 |
| 4 | c100 | 89.8 % | 186 (152 / 26) | 270 | 0.302 | 0.364 | 20.8 | 1.88 | 0.02 | 1100 |
| 5 | r047 | 88.9 % | 188 (156 / 24) | 285 | 0.31 | 0.385 | 20.4 | 1.89 | 0.1 | 2047 |
| 6 | r007 | 87.2 % | 164 (152 / 4) | 270 | 0.264 | 0.331 | 21.6 | 2.17 | 0.02 | 2007 |
| 7 | r046 | 87.2 % | 164 (156 / 4) | 90 | 0.334 | 0.515 | 13.7 | 2.38 | 0.1 | 2046 |
| 8 | r026 | 86.7 % | 163 (151 / 4) | 75 | 0.329 | 0.547 | 17.4 | 2.43 | 0.02 | 2026 |
| 9 | r015 | 86.2 % | 162 (150 / 4) | 180 | 0.35 | 0.501 | 11.6 | 2.32 | 0.3 | 2015 |
| 10 | r048 | 85.0 % | 182 (154 / 20) | 330 | 0.242 | 0.423 | 24.2 | 2.4 | 0.02 | 2048 |

## What the sweep shows

### Ground: uniform vs soft south

| ground | runs | with collapse | mean match | best match | above 58.75 % |
|---|---|---|---|---|---|
| south x1.0-1.5 | 25 | 6 | 8.0 % | 56.7 % | 0 |
| south x1.5-2.0 | 34 | 21 | 28.6 % | 89.8 % | 11 |
| south x2.0-2.5 | 75 | 67 | 53.9 % | 94.0 % | 43 |
| uniform | 37 | 9 | 4.2 % | 53.9 % | 0 |

### Epicentre direction (real compass, 45 deg sectors)

| epicentre | runs | with collapse | mean match | best match | above 58.75 % |
|---|---|---|---|---|---|
| N | 18 | 10 | 30.9 % | 78.0 % | 6 |
| NE | 20 | 5 | 9.2 % | 75.9 % | 1 |
| E | 18 | 12 | 43.5 % | 90.4 % | 9 |
| SE | 22 | 11 | 19.3 % | 94.0 % | 4 |
| S | 12 | 7 | 23.8 % | 86.2 % | 3 |
| SW | 30 | 21 | 32.5 % | 83.0 % | 9 |
| W | 21 | 15 | 48.9 % | 91.8 % | 11 |
| NW | 30 | 22 | 38.0 % | 85.0 % | 11 |

### Dominant frequency

| frequency | runs | with collapse | mean match | best match | above 58.75 % |
|---|---|---|---|---|---|
| 0.30-0.45 Hz | 67 | 55 | 42.2 % | 91.8 % | 29 |
| 0.45-0.65 Hz | 64 | 44 | 39.2 % | 94.0 % | 25 |
| 0.65-1.00 Hz | 40 | 4 | 0.9 % | 16.5 % | 0 |

### Shaking on the south side (PGA x south factor)

| south PGA | runs | with collapse | mean match | best match | above 58.75 % |
|---|---|---|---|---|---|
| < 0.2 g | 35 | 3 | 0.3 % | 4.3 % | 0 |
| 0.2-0.4 g | 48 | 20 | 6.9 % | 53.9 % | 0 |
| 0.4-0.6 g | 40 | 32 | 48.6 % | 89.8 % | 19 |
| >= 0.6 g | 48 | 48 | 64.4 % | 94.0 % | 35 |

### Joint strength

| joints | runs | with collapse | mean match | best match | above 58.75 % |
|---|---|---|---|---|---|
| 0.02 MPa | 59 | 37 | 35.7 % | 91.8 % | 24 |
| 0.1 MPa | 52 | 24 | 23.7 % | 94.0 % | 13 |
| 0.3 MPa | 60 | 42 | 34.0 % | 86.2 % | 17 |

### Plain reading

- Soft south ground: 10 of the top 10 runs have the south plate amplified; the best run on uniform ground reaches 53.9 %. The match comes from the soft-south assumption, not from the direction of the epicentre.
- Epicentre east / south-east (where the 1349 sources were): 4 of the top 10. The other 6 come from other directions, so the sweep does NOT single out the historical direction.
- Caution on directions: the 61 refine runs sit around 5 parents (azimuths 90, 270, 300, 0, 210), so the direction table is biased towards them. In the coarse pass alone (even 30 deg steps) the runs above the baseline have azimuths [0, 30, 90, 180, 210, 270, 300, 330, 330].
- Strength: every run above the baseline has at least 0.44 g on the south side at 0.62 Hz or slower. That is far stronger and slower shaking than the intensity 7 estimated for Rome in 1349.
- Inside the range of the original brief (1-5 Hz, up to 0.35 g) 6 probe runs before the sweep dropped 0 of 320 bay-storeys (see log.md). The sweep range was changed to 0.3-1.0 Hz at STOP 1.
- The loss of the south side is traditionally attributed to 1349; some scholars argue for 1231 or for dismantling. The score compares with the wall as it stands today.

## Determinism

- The best run (r016, seed 2016) was re-run once with the same parameters: identical 80x4 grid, 0 differing cells. 9 more sweep runs re-run for the video grid were also identical to their first run.
