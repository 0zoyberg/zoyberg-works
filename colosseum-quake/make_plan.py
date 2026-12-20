# Coarse pass plan: Latin hypercube over the earthquake parameters (plain Python).
#   .venv/bin/python make_plan.py N  -> data/plan_coarse.json
# Ranges (variant A, approved at STOP 1): frequency 0.3-1.0 Hz instead of the prompt's 1-5 Hz.
import json, math, sys
import numpy as np

N = int(sys.argv[1])
rng = np.random.default_rng(1349)


def lhs(lo, hi, log=False):
    u = (rng.permutation(N) + rng.random(N)) / N
    return np.exp(math.log(lo) + u * (math.log(hi) - math.log(lo))) if log else lo + u * (hi - lo)


az = rng.permutation(np.arange(N) % 12) * 30                 # full circle, 30 deg steps
pga = lhs(0.05, 0.35)
f0 = lhs(0.3, 1.0, log=True)
dur = lhs(8.0, 30.0)
soil = lhs(1.0, 2.5)
uniform = rng.permutation(np.arange(N) % 3) == 0             # one third of the runs: uniform ground
sig = np.array([0.02, 0.1, 0.3])[rng.permutation(np.arange(N) % 3)]   # joints: low / mid / high
plan = [{"id": f"c{k + 1:03d}", "seed": 1000 + k + 1, "az": int(az[k]), "pga_g": round(float(pga[k]), 3),
         "f0": round(float(f0[k]), 3), "dur": round(float(dur[k]), 1),
         "soil_A": 1.0 if uniform[k] else round(float(soil[k]), 2), "sigma_mpa": float(sig[k])} for k in range(N)]
json.dump(plan, open("data/plan_coarse.json", "w"), indent=0)
est = sum((p["dur"] + 4) * 60 * 0.069 + 1 for p in plan)
print(N, "runs, estimated", round(est / 3 / 60, 1), "min with 3 processes")
