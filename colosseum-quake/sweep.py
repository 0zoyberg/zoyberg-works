# Run a list of simulations with N parallel Blender processes (plain Python, no bpy).
#   .venv/bin/python sweep.py plan.json [workers]
# plan.json: list of parameter dicts (each with "id"). Skips ids that already have runs/<id>.json.
import json, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
BLENDER = "/Applications/Blender.app/Contents/MacOS/Blender"
plan = json.load(open(sys.argv[1]))
workers = int(sys.argv[2]) if len(sys.argv) > 2 else 3
os.makedirs(os.path.join(HERE, "runs"), exist_ok=True)
T0 = time.time()


def one(p):
    out = os.path.join(HERE, "runs", p["id"] + ".json")
    if os.path.exists(out):
        return p["id"], "skip"
    pf = os.path.join(HERE, "runs", p["id"] + ".params.json")
    json.dump(p, open(pf, "w"))
    with open(os.path.join(HERE, "runs", p["id"] + ".log"), "w") as lg:
        subprocess.run(["caffeinate", "-i", BLENDER, "-b", "-P", os.path.join(HERE, "sim.py"), "--", pf], stdout=lg, stderr=subprocess.STDOUT)
    if not os.path.exists(out):
        return p["id"], "FAILED"
    r = json.load(open(out))
    strip = "".join(str(sum(row)) for row in r["standing"])
    print(f"{time.time() - T0:7.0f}s {p['id']} fallen={r['fallen_cells']:3d} iou={r.get('iou', 0):.3f} sim={r['sim_s']}s {strip}", flush=True)
    return p["id"], "ok"


with ThreadPoolExecutor(workers) as ex:
    res = list(ex.map(one, plan))
print("DONE", len(res), "runs,", sum(1 for _, s in res if s == "FAILED"), "failed,", round(time.time() - T0), "s")
