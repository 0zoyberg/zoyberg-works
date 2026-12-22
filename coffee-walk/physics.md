# physics.md: why coffee sloshes at the pace we walk

All numbers here are either computed from the formula below (`forcing.slosh_freq`), read from the cited sources,
or measured by our own scripts (the script and the log file are named next to each number).

## 1. First sloshing mode of a cup (analytic)

For an upright cylinder of inside radius R filled to depth h, the first antisymmetric (side to side) mode is

    omega^2 = g * k * tanh(k * h),   k = 1.8412 / R,   f = omega / (2 * pi)

(1.8412 = first zero of J1'; the same formula is Eq. (1) of Mayer & Krechetnikov with eps_11 = 1.841.)

| cup (inside diameter x height) | fill 70 % | fill 85 % | fill 95 % | step rate whose 2nd harmonic hits it |
|---|---|---|---|---|
| narrow 6 x 10 cm | 3.90 Hz (h 7.0 cm, 198 mL) | 3.91 Hz (h 8.5 cm, 240 mL) | 3.91 Hz (h 9.5 cm, 269 mL) | 1.95 steps/s |
| standard 7 x 10 cm | 3.61 Hz (h 7.0 cm, 269 mL) | 3.62 Hz (h 8.5 cm, 327 mL) | 3.62 Hz (h 9.5 cm, 366 mL) | 1.81 steps/s |
| wide 9 x 8 cm | 3.16 Hz (h 5.6 cm, 356 mL) | 3.18 Hz (h 6.8 cm, 433 mL) | 3.18 Hz (h 7.6 cm, 483 mL) | 1.58 to 1.59 steps/s |
| mug in the real clip, 9 x 5.5 cm, coffee 5.0 cm deep | | 3.14 Hz (318 mL, about 91 % full) | | 1.57 steps/s |

Two things to read from the table:

* The fill level barely matters for the frequency (the cups are deep: tanh(kh) is 0.98 to 1.00). The width sets it.
* Fill matters for a different reason: it sets how far the surface is from the rim (15 mm at 85 % of a 10 cm cup,
  5 mm at 95 %).

## 2. How people walk (sources)

Step frequency:

| source | what it gives |
|---|---|
| Kavanagh 2009, J NeuroEng Rehabil 6:9, doi 10.1186/1743-0003-6-9 (table 1) | slow 0.93 m/s at 95.7 steps/min (1.60 steps/s, step 0.59 m); preferred 1.32 m/s at 111.9 steps/min (1.86 steps/s, 0.71 m); fast 1.78 m/s at 126.5 steps/min (2.11 steps/s, 0.84 m). Step length / cadence = 0.0062 to 0.0066 m per step/min |
| Murtagh et al. 2021, Sports Med 51:125-141, doi 10.1007/s40279-020-01351-3 (meta-analysis) | usual walking: 1.31 m/s at 116.65 steps/min (1.94 steps/s) |
| Mayer & Krechetnikov 2012, Phys. Rev. E 85, 046117, doi 10.1103/PhysRevE.85.046117 | the cup is driven at the step frequency, 1 to 2.5 Hz for 0.5 to 2.5 m/s |

So the brief's range of 1.4 to 2.4 steps/s covers slow to very fast walking; 1.6 to 2.0 steps/s is the normal range.

Acceleration of the trunk, the hand and the cup:

| source | what it gives |
|---|---|
| Mayer & Krechetnikov 2012 (text read from the authors' slides and an unofficial copy of the paper, see log.md) | start-up: maximum forward acceleration 0.5 to 2.6 m/s^2, numerically about the final speed (example: 80 cm/s reached with 71 cm/s^2). Steady walking, cup level: forward about +-0.1 to 0.2 m/s^2 (read from their graph), vertical about +-0.3 to 0.4 m/s^2 at 0.8 m/s ("about 5 % of g", about 1 cm). Noise to signal ratios used in their model: 0.1, 0.3, 0.5. Carrying without watching the cup increases the spill |
| Whittle 1997 (quoted in the Mayer & Krechetnikov slides) | trunk moves vertically +-18 to 20 mm and forward/back +-9 to 13 mm at the step frequency |
| Orendurff et al. 2004, J Rehabil Res Dev 41(6A):829-834 | vertical excursion of the centre of mass: 2.74 cm at 0.7 m/s rising to 4.83 cm at 1.6 m/s (peak to peak) |
| Cole et al. 2014, PLoS ONE 9(5):e98395 | trunk acceleration RMS in normal walking: forward 1.32 to 1.37 m/s^2, vertical 2.07 to 2.08 m/s^2 |
| Mazza et al. 2008, J NeuroEng Rehabil 5:30 | the first four harmonics of the stride hold more than 98 % of the power; forward and vertical motion are dominated by the even stride harmonics, that is the step frequency and its multiples |
| Han 2016, Achievements in the Life Sciences 10(1):87-101, doi 10.1016/j.als.2016.05.009 | an 82 x 95 mm mug: first mode 3.95 Hz computed, 3.8 Hz measured; the 2nd harmonic of the hand motion matches the mode. (Claw grip and walking backwards are from this paper only. We do not simulate them and do not attribute them to the 2012 paper.) |
| our own clip, `clip_hand_fit.py`, `work/hand_fit.json` | carrying hand at 1.60 steps/s: forward sway at the step frequency 8 to 10 mm = 0.81 to 1.00 m/s^2; vertical bob 9 mm = 0.90 to 0.93 m/s^2; second harmonic of the forward motion 0.24 to 0.47 m/s^2; mean speed 0.73 m/s. Window: 2.5 steps, so these are rough |

Not verified by us (not used as numbers): the amplitude of the 2nd harmonic relative to the fundamental in the
literature; Sekiya's walk ratio; Menz 2003.

## 3. Which harmonic of the walk meets the mug's mode

* Standard mug (7 x 10 cm): mode 3.62 Hz. Walking at 1.4 to 2.4 steps/s never drives it directly
  (that would need 3.6 steps per second).
* The **second harmonic** of the step rhythm (two pushes per step: 2 x step frequency) meets 3.62 Hz at
  **1.81 steps/s**, in the middle of normal walking (1.6 to 2.0 steps/s). In other words the step rhythm is
  close to half the slosh rhythm.
* For the wide cup and the mug in the clip the match is at 1.57 to 1.59 steps/s (slow walking), for the narrow
  cup at 1.95 steps/s (brisk walking). The third harmonic would need 1.0 to 1.3 steps/s (a stroll).
* The real clip: 1.60 steps/s measured, mug mode 3.14 Hz, ratio 3.14 / 1.60 = 1.96. The step rhythm is
  within 2 % of half the slosh rhythm.

## 4. Comparison with Mayer & Krechetnikov (2012)

| | paper | here |
|---|---|---|
| natural frequency of a typical cup (R 3.5 cm, H 10 cm) | about 3.65 Hz (their range 2.6 to 4.3 Hz for cups from 2.5 x 5.7 to 6.7 x 8.9 cm) | 3.62 Hz from the same formula (0.9 % lower); 3.21 Hz in our simulation (11 % lower, see validation) |
| what drives the spill | they do **not** claim that a harmonic hits resonance: start-up acceleration, the back and forth at the step frequency ("typically about 0.6 of the natural frequency"), pitching of the cup (about 2 degrees) and noise | our model has start-up, step frequency, its 2nd harmonic, vertical bob and noise; no pitching (the cup stays upright) |
| when it spills | "most often coffee spills in the range of 4 to 5 m (7 to 10 steps)" | step 1 results only: "your walk" run first spills in step 2, mid test (85 % full) does not spill in 20 steps. The sweep (step 2) will give the distribution |

## 5. The walking model used in the simulations (`forcing.py`)

Cup acceleration, x = walking direction, z = up, phi = step phase (2 pi per step):

    a_x(t) = startup(t) + A1 cos(phi) + A2 cos(2 phi) + noise_x(t)
    a_z(t) = B1 cos(phi + pi/2) + noise_z(t)

The simulation runs in the cup's frame: the liquid feels the body force g_eff = (-a_x, 0, -9.81 - a_z).

| quantity | value | where it comes from |
|---|---|---|
| A1 (forward, at the step frequency) | 0.90 m/s^2 at 1.6 steps/s, scaled with f^2 (fixed 8.9 mm sway) | measured on the hand in our clip (0.81 to 1.00); the trunk values of Whittle (+-9 to 13 mm) agree |
| A2 (forward, at twice the step frequency) | 0.4 x A1 | measured ratio 0.27 to 0.52 in our clip (weak: 2.5 steps) |
| B1 (vertical bob) | 0.90 m/s^2 at 1.6 steps/s, scaled with f^2 (8.9 mm) | measured in our clip (0.90 to 0.93); Mayer & Krechetnikov give about 1 cm |
| walking speed | 0.0063 x 60 x f^2 m/s | step length / cadence ratio, Kavanagh 2009 |
| start-up | half-sine pulse, peak 0.9 x speed (m/s^2), area = speed | Mayer & Krechetnikov (80 cm/s reached with 71 cm/s^2) |
| start from rest | sway and noise grow smoothly over the first 2 steps | our assumption (a hand does not jump to full sway in one frame) |
| noise off / low / high | noise RMS = 0 / 0.1 / 0.3 of (A1 + A2) and of B1, band 0.5 to 8 Hz; step period varies by 0 / 2 / 5 % | ratios 0.1 and 0.3 from Mayer & Krechetnikov; the step variation is our assumption |

**What you should know about these amplitudes.** The first version of the model used cup-level numbers from the
literature (A1 0.30, B1 0.50 m/s^2 at 1.8 steps/s, close to the graph of Mayer & Krechetnikov). With it almost nothing
spilled in the simulation (at most about 0.6 mL once, from a 95 % full mug with high noise), and the simulated
"your walk" did not spill although the real one did. The hand in our clip moves 3 to 5 times more than that (it follows the trunk, the
carrier is not steadying the mug). The amplitudes above are therefore **measured on our own clip**, not taken
from the paper, and they were fixed before the sweep. They describe a person who does not watch the mug.
