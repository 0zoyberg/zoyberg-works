# data/score.md from data/sweep.csv (plain Python). Run summarize.py first.
#   .venv/bin/python make_score.py [determinism note]
import csv, json, sys

rows = list(csv.DictReader(open("data/sweep.csv")))
for r in rows:
    for k in ("az", "fallen_cells", "fallen_south", "fallen_north", "order", "seed"):
        r[k] = int(r[k])
    for k in ("pga_g", "f0", "dur", "soil_A", "sigma_mpa", "iou", "pgd_m", "sim_s"):
        r[k] = float(r[k])
S = json.load(open("data/sweep_summary.json"))
B = S["baselines"]
top = sorted(rows, key=lambda r: -r["iou"])
best = top[0]
pc = lambda v: f"{100 * v:.1f} %"
mean = lambda xs: sum(xs) / len(xs) if xs else 0.0


def group(name, key, fmt):
    out = [f"| {name} | runs | with collapse | mean match | best match | above 58.75 % |", "|---|---|---|---|---|---|"]
    keys = sorted(set(key(r) for r in rows))
    for k in keys:
        g = [r for r in rows if key(r) == k]
        out.append(f"| {fmt(k)} | {len(g)} | {sum(1 for r in g if r['fallen_cells'] > 0)} | {pc(mean([r['iou'] for r in g]))} | "
                   f"{pc(max(r['iou'] for r in g))} | {sum(1 for r in g if r['iou'] > B['everything_falls'])} |")
    return out


def sector(az):                     # epicentre direction, 8 compass sectors of 45 deg... az comes in 15 deg steps
    return ["N", "NE", "E", "SE", "S", "SW", "W", "NW"][int(((az + 22.5) % 360) // 45)]


L = ["# Colosseum 1349: sweep score", "",
     f"- Runs: **{len(rows)}** ({S['coarse']} coarse Latin-hypercube + {S['refine']} refine around the 5 best coarse runs), total simulation time {S['sim_s_total'] / 60:.0f} min (3 processes in parallel).",
     f"- Runs where at least one bay-storey fell: {S['runs_with_collapse']} of {len(rows)}. Runs above the everything-falls baseline: {S['runs_above_everything_falls']}.",
     f"- **Best match: {pc(best['iou'])}** (run {best['id']}, number {best['order']} in sweep order).",
     f"- Its parameters: epicentre azimuth {best['az']} deg, PGA {best['pga_g']} g on firm ground, dominant frequency {best['f0']} Hz, duration {best['dur']} s, "
     f"south plate x{best['soil_A']} (= {best['pga_g'] * best['soil_A']:.2f} g on the south side), joints {best['sigma_mpa']} MPa, seed {best['seed']}, peak ground displacement {best['pgd_m']} m on firm ground.",
     f"- Its result: {best['fallen_cells']} bay-storeys fall ({best['fallen_south']} in the south half, {best['fallen_north']} in the north half); the real ruin lost {B['truth_fallen_cells']}.",
     "", "## Baselines (same score, IoU of fallen bay-storeys)", "",
     f"- No earthquake: {pc(B['no_quake'])}",
     f"- Everything falls: {pc(B['everything_falls'])}",
     f"- Random collapse with the same number of fallen cells ({B['truth_fallen_cells']}), mean of {B['draws']} draws: {pc(B['random_same_count_mean'])} (best draw {pc(B['random_same_count_max'])})",
     "", "## Top 10 runs", "",
     "| # | run | match | fallen (S / N half) | azimuth | PGA g | Hz | s | south x | joints MPa | seed |", "|---|---|---|---|---|---|---|---|---|---|---|"]
for k, r in enumerate(top[:10]):
    L.append(f"| {k + 1} | {r['id']} | {pc(r['iou'])} | {r['fallen_cells']} ({r['fallen_south']} / {r['fallen_north']}) | {r['az']} | {r['pga_g']} | {r['f0']} | {r['dur']} | {r['soil_A']} | {r['sigma_mpa']} | {r['seed']} |")
L += ["", "## What the sweep shows", "", "### Ground: uniform vs soft south", ""]
L += group("ground", lambda r: "uniform" if r["soil_A"] == 1.0 else ("south x1.0-1.5" if r["soil_A"] <= 1.5 else ("south x1.5-2.0" if r["soil_A"] <= 2.0 else "south x2.0-2.5")), str)
L += ["", "### Epicentre direction (real compass, 45 deg sectors)", ""]
L += group("epicentre", lambda r: ["N", "NE", "E", "SE", "S", "SW", "W", "NW"].index(sector(r["az"])), lambda k: ["N", "NE", "E", "SE", "S", "SW", "W", "NW"][k])
L += ["", "### Dominant frequency", ""]
L += group("frequency", lambda r: 0 if r["f0"] < 0.45 else (1 if r["f0"] < 0.65 else 2), lambda k: ["0.30-0.45 Hz", "0.45-0.65 Hz", "0.65-1.00 Hz"][k])
L += ["", "### Shaking on the south side (PGA x south factor)", ""]
L += group("south PGA", lambda r: min(3, int(r["pga_g"] * r["soil_A"] / 0.2)), lambda k: ["< 0.2 g", "0.2-0.4 g", "0.4-0.6 g", ">= 0.6 g"][k])
L += ["", "### Joint strength", ""]
L += group("joints", lambda r: r["sigma_mpa"], lambda k: f"{k} MPa")
t10 = top[:10]
ese = sum(1 for r in t10 if sector(r["az"]) in ("E", "SE"))
soft = sum(1 for r in t10 if r["soil_A"] > 1.0)
uni_best = max([r["iou"] for r in rows if r["soil_A"] == 1.0] or [0.0])
L += ["", "### Plain reading", "",
      f"- Soft south ground: {soft} of the top 10 runs have the south plate amplified; the best run on uniform ground reaches {pc(uni_best)}. The match comes from the soft-south assumption, not from the direction of the epicentre.",
      f"- Epicentre east / south-east (where the 1349 sources were): {ese} of the top 10. The other {10 - ese} come from other directions, so the sweep does NOT single out the historical direction.",
      "- Caution on directions: the 61 refine runs sit around 5 parents (azimuths 90, 270, 300, 0, 210), so the direction table is biased towards them. "
      f"In the coarse pass alone (even 30 deg steps) the runs above the baseline have azimuths {sorted(r['az'] for r in rows if r['pass'] == 'coarse' and r['iou'] > B['everything_falls'])}.",
      f"- Strength: every run above the baseline has at least {min(r['pga_g'] * r['soil_A'] for r in rows if r['iou'] > B['everything_falls']):.2f} g on the south side at {max(r['f0'] for r in rows if r['iou'] > B['everything_falls']):.2f} Hz or slower. "
      "That is far stronger and slower shaking than the intensity 7 estimated for Rome in 1349.",
      "- Inside the range of the original brief (1-5 Hz, up to 0.35 g) 6 probe runs before the sweep dropped 0 of 320 bay-storeys (see log.md). The sweep range was changed to 0.3-1.0 Hz at STOP 1.",
      "- The loss of the south side is traditionally attributed to 1349; some scholars argue for 1231 or for dismantling. The score compares with the wall as it stands today."]
if len(sys.argv) > 1:
    L += ["", "## Determinism", "", "- " + sys.argv[1]]
open("data/score.md", "w").write("\n".join(L) + "\n")
print("\n".join(L[-40:]))
