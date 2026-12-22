"""Choose phase B of the sweep from phase A (data/sweep.csv): extra runs where the spill border lies.
Rule (fixed before looking at phase B): a run 'spills' if spilled_ml >= 3 mL (the drift resolution).
 * fill 80 % between fills 70 and 85, fill 90 % between 85 and 95, wherever the two neighbours fall in different classes
 * the half-way step frequency between two neighbouring frequencies of different class (fills 85 and 95 %)
 * always: the reference cup (standard, 1.8 steps/s) at 80 and 90 %, and seeds 2 and 3 of the reference run
Priority: normal walking (1.6 to 2.0 steps/s) first; at most MAXB runs."""
import csv, json, sys
MAXB = int(sys.argv[1]) if len(sys.argv) > 1 else 40
THR = 3.0
R = [r for r in csv.DictReader(open("data/sweep.csv")) if r["phase"] == "A" and r["noise"] == "low" and r["spilled_ml"] != ""]
val = {(r["cup"], float(r["step_freq"]), float(r["fill_pct"])): float(r["spilled_ml"]) for r in R}
cls = lambda v: v >= THR
B = []
def add(cup, f, fill, noise="low", seed=1, why=""):
    j = dict(cup=cup, f=round(f, 2), fill=round(fill, 3), noise=noise, seed=seed)
    if j not in [b[0] for b in B]: B.append((j, why))
add("standard", 1.8, 0.80, why="reference: fill variation"); add("standard", 1.8, 0.90, why="reference: fill variation")
add("standard", 1.8, 0.85, seed=2, why="reference: other seed"); add("standard", 1.8, 0.85, seed=3, why="reference: other seed")
freqs = [1.4, 1.6, 1.8, 2.0, 2.2, 2.4]
cand = []
for cup in ("narrow", "standard", "wide"):
    for f in freqs:
        for lo, hi, mid in ((70.0, 85.0, 0.80), (85.0, 95.0, 0.90)):
            if (cup, f, lo) in val and (cup, f, hi) in val and cls(val[(cup, f, lo)]) != cls(val[(cup, f, hi)]):
                cand.append((0 if 1.6 <= f <= 2.0 else 1, cup, f, mid, f"fill border between {lo:.0f} and {hi:.0f} %"))
    for fill in (85.0, 95.0):
        for a, b in zip(freqs, freqs[1:]):
            if (cup, a, fill) in val and (cup, b, fill) in val and cls(val[(cup, a, fill)]) != cls(val[(cup, b, fill)]):
                m = (a + b) / 2
                cand.append((0 if 1.6 <= m <= 2.0 else 1, cup, m, fill / 100, f"step-rate border between {a} and {b}"))
cand.sort(key=lambda c: c[0])
for pr, cup, f, fill, why in cand:
    if len(B) >= MAXB: break
    add(cup, f, fill, why=why)
json.dump([b[0] for b in B], open("params/sweep_B.json", "w"), indent=0)
print(len(cand), "border candidates,", len(B), "phase B runs chosen")
for j, why in B: print(" ", j, "<-", why)
