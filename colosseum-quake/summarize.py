# Collect all sweep runs -> data/sweep.csv, best run, top 10 (plain Python).
#   .venv/bin/python summarize.py          prints the summary and writes data/sweep.csv + data/sweep_summary.json
import csv, json, os
import scoring

truth = scoring.truth_grid(json.load(open("data/truth_outer.json")))
rows = []
order = 0
for pas, plan_file in (("coarse", "data/plan_coarse.json"), ("refine", "data/plan_refine.json")):
    if not os.path.exists(plan_file):
        continue
    for p in json.load(open(plan_file)):
        f = f"runs/{p['id']}.json"
        if not os.path.exists(f):
            continue
        r = json.load(open(f))
        order += 1
        g = r["standing"]
        iou = scoring.iou(g, truth)
        south = sum(1 - g[i][lv] for i in range(41, 80) for lv in range(4))      # fallen cells, south half (bays 41..79)
        north = sum(1 - g[i][lv] for i in range(1, 40) for lv in range(4))       # fallen cells, north half (bays 1..39)
        rows.append({"order": order, "id": r["id"], "pass": pas, "seed": p["seed"], "az": p["az"], "pga_g": p["pga_g"], "f0": p["f0"],
                     "dur": p["dur"], "soil_A": p["soil_A"], "sigma_mpa": p["sigma_mpa"], "fallen_cells": r["fallen_cells"],
                     "fallen_south": south, "fallen_north": north, "iou": round(iou, 4), "pgd_m": round(r["motion"]["pgd_m"], 3),
                     "sim_s": r["sim_s"], "strip": "".join(str(sum(row)) for row in g)})
with open("data/sweep.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)
best_so_far, b = [], 0.0
for r in rows:
    b = max(b, r["iou"])
    best_so_far.append(b)
top = sorted(rows, key=lambda r: -r["iou"])
base = scoring.baselines(truth)
summ = {"runs": len(rows), "coarse": sum(1 for r in rows if r["pass"] == "coarse"), "refine": sum(1 for r in rows if r["pass"] == "refine"),
        "sim_s_total": round(sum(r["sim_s"] for r in rows), 1), "best": top[0], "top10": top[:10], "baselines": base,
        "best_so_far": best_so_far, "runs_with_collapse": sum(1 for r in rows if r["fallen_cells"] > 0),
        "runs_above_everything_falls": sum(1 for r in rows if r["iou"] > base["everything_falls"])}
json.dump(summ, open("data/sweep_summary.json", "w"), indent=1)
print(f"runs {summ['runs']} (coarse {summ['coarse']}, refine {summ['refine']}), with any collapse {summ['runs_with_collapse']}, "
      f"above 58.75 %: {summ['runs_above_everything_falls']}, sim time {summ['sim_s_total']} s")
for r in top[:10]:
    print(f"{r['id']} iou={100 * r['iou']:.1f}% fallen={r['fallen_cells']} (S {r['fallen_south']}, N {r['fallen_north']}) az={r['az']} pga={r['pga_g']} f0={r['f0']} "
          f"dur={r['dur']} A={r['soil_A']} sig={r['sigma_mpa']} seed={r['seed']}")
    print("   ", r["strip"])
