# Refine pass: perturb the best 5 coarse runs (plain Python).
#   .venv/bin/python make_refine.py MINUTES  -> data/plan_refine.json (as many runs as fit into MINUTES with 3 processes)
import csv, json, sys
import numpy as np

budget_s = float(sys.argv[1]) * 60 * 3
rng = np.random.default_rng(13490)
rows = [r for r in csv.DictReader(open("data/sweep.csv")) if r["pass"] == "coarse"]
top = sorted(rows, key=lambda r: -float(r["iou"]))[:5]
LEVELS = [0.02, 0.1, 0.3]
plan, used, k = [], 0.0, 0
while True:
    b = top[k % 5]
    A0 = float(b["soil_A"])
    p = {"id": f"r{k + 1:03d}", "seed": 2000 + k + 1, "parent": b["id"],
         "az": int((int(b["az"]) + int(rng.choice([-30, -15, 0, 0, 15, 30]))) % 360),
         "pga_g": round(float(np.clip(float(b["pga_g"]) * rng.uniform(0.85, 1.15), 0.05, 0.35)), 3),
         "f0": round(float(np.clip(float(b["f0"]) * rng.uniform(0.85, 1.15), 0.3, 1.0)), 3),
         "dur": round(float(np.clip(float(b["dur"]) * rng.uniform(0.8, 1.2), 8.0, 30.0)), 1),
         "soil_A": 1.0 if (A0 == 1.0 and rng.random() < 0.5) else round(float(np.clip(A0 + rng.uniform(-0.3, 0.3), 1.0, 2.5)), 2),
         "sigma_mpa": float(b["sigma_mpa"]) if rng.random() < 0.7 else float(rng.choice(LEVELS))}
    cost = (p["dur"] + 4) * 60 * 0.069 + 1
    if used + cost > budget_s:
        break
    plan.append(p)
    used += cost
    k += 1
json.dump(plan, open("data/plan_refine.json", "w"), indent=0)
print(len(plan), "refine runs around", [t["id"] for t in top], "estimated", round(used / 3 / 60, 1), "min")
