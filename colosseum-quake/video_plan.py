# Video timeline from the recorded runs (plain Python).
#   .venv/bin/python video_plan.py BEST_ID GRID_ID1,...,GRID_ID9
# Writes out/timeline.json, out/job_main.json, out/job_orbit.json, out/job_cell_<k>.json.
# 30 fps: grid 0..179 (6 s) | best run 180..569 (13 s) | orbit 570..689 (4 s) + hold 690..719 (1 s) = 24 s.
import json, os, sys
import numpy as np
import scoring

FPS_SIM = 60
best_id, grid_ids = sys.argv[1], sys.argv[2].split(",")
os.makedirs("out", exist_ok=True)
truth = scoring.truth_grid(json.load(open("data/truth_outer.json")))
summ = json.load(open("data/sweep_summary.json"))


def analyse(run_id):
    d = np.load(f"runs/{run_id}_rec.npz")
    names, rec, plate = [str(x) for x in d["names"]], d["rec"], d["plate"]
    F = rec.shape[0]
    outer = np.array([n.startswith("q_outer") for n in names])
    q = rec[:, :, 3:]
    zax = np.stack([2 * (q[..., 1] * q[..., 3] + q[..., 0] * q[..., 2]), 2 * (q[..., 2] * q[..., 3] - q[..., 0] * q[..., 1]),
                    1 - 2 * (q[..., 1] ** 2 + q[..., 2] ** 2)], axis=-1)
    cos = np.clip((zax * zax[0][None]).sum(-1), -1, 1)
    fallen = ((rec[0, :, 2][None] - rec[:, :, 2]) > 2.0) | (np.degrees(np.arccos(cos)) > 25.0)
    n_fallen = fallen[:, outer].sum(1)
    vel = np.linalg.norm(np.diff(rec[:, :, :3], axis=0), axis=2) * FPS_SIM            # (F-1, K) m/s
    hit = (vel[:-1] > 4.0) & (vel[1:] < 0.5 * vel[:-1])
    impact = np.zeros(F)
    impact[2:] = (vel[:-1] * hit).sum(1)
    pv = np.linalg.norm(np.diff(plate, axis=0), axis=1) * FPS_SIM
    k = 18
    env = np.convolve(np.concatenate([[0.0], pv]), np.ones(k) / k, mode="same")
    env = env / max(env.max(), 1e-9)
    return {"F": F, "n_fallen": n_fallen, "impact": impact, "env": env, "plate": plate}


def cumulative_map(seg):
    """seg: list of (sim_from, sim_to, n_video_frames) -> sim frame per video frame."""
    out = []
    for a, b, n in seg:
        out += [int(round(a + (b - a) * j / max(1, n))) for j in range(n)]
    return out


# ------------------------------------------------------------------ best run
B = analyse(best_id)
F = B["F"]
nf = B["n_fallen"]
win = 30
rate = np.array([nf[min(F - 1, f + win)] - nf[max(0, f - win)] for f in range(F)])
tc = int(np.argmax(rate)) + 1
moving = np.nonzero(B["env"] > 0.05)[0]
f_shake = int(moving[0]) + 1 if len(moving) else 1
first_fall = int(np.argmax(nf >= 3)) + 1 if nf.max() >= 3 else F
last_fall = int(np.nonzero(np.diff(nf) > 0)[0][-1]) + 2 if nf.max() > 0 else F
f_end = min(F, last_fall + 3 * FPS_SIM)
s0, s1 = max(f_shake, tc - 30), min(f_end, tc + 60)          # slow-motion window, shown at 0.5x (one sim frame per video frame)
n_slow = s1 - s0
n_hold, n_main = 30, 390
rest = n_main - n_hold - n_slow
pre_len, post_len = max(1, s0 - f_shake), max(1, f_end - s1)
n_pre = int(round(rest * pre_len / (pre_len + post_len)))
n_pre = min(max(n_pre, 45), rest - 45)
n_post = rest - n_pre
main_map = [1] * n_hold + cumulative_map([(f_shake, s0, n_pre), (s0, s1, n_slow), (s1, f_end, n_post)])
assert len(main_map) == n_main
stage = []
for j, f in enumerate(main_map):
    stage.append("INTACT" if j < n_hold or f < f_shake + 6 else ("SHAKING" if f < first_fall else "COLLAPSE"))
slow = [n_hold + n_pre <= j < n_hold + n_pre + n_slow for j in range(n_main)]
best_run = json.load(open(f"runs/{best_id}.json"))
grid = best_run["standing"]
bays_agree = [int(all(grid[i][lv] == truth[i][lv] for lv in range(4))) for i in range(80)]

# ---------------------------------------------------------------------- grid
cells = []
for k, rid in enumerate(grid_ids):
    A = analyse(rid)
    fr = [int(round(1 + (A["F"] - 1) * j / 179)) for j in range(180)]
    r = json.load(open(f"runs/{rid}.json"))
    cells.append({"id": rid, "iou": scoring.iou(r["standing"], truth), "sim_frames": fr,
                  "env": [float(A["env"][f - 1]) for f in fr], "impact": [float(A["impact"][max(0, fr[max(0, j - 1)]):f].sum()) for j, f in enumerate(fr)]})
    json.dump({"mode": "cell", "rec": f"runs/{rid}_rec.npz", "out": f"out/frames_cell{k}", "res": 332, "samples": 16,
               "sim_frames": fr, "shake": 5.0}, open(f"out/job_cell_{k}.json", "w"))
N = summ["runs"]
bsf = summ["best_so_far"]
order_of = {}
import csv
for row in csv.DictReader(open("data/sweep.csv")):
    order_of[row["id"]] = int(row["order"])
counter = []
for j in range(180):
    n = min(N, 1 + int((N - 1) * j / 165))
    counter.append({"run": n, "best": bsf[n - 1]})

json.dump({"mode": "main", "rec": f"runs/{best_id}_rec.npz", "out": "out/frames_main", "res": 1080, "samples": 32,
           "sim_frames": main_map, "shake": 5.0}, open("out/job_main.json", "w"))
json.dump({"mode": "orbit", "rec": f"runs/{best_id}_rec.npz", "out": "out/frames_orbit", "res": 1080, "samples": 32,
           "sim_frames": [f_end] * 120, "bays_agree": bays_agree, "orbit_deg": 60, "reveal_frames": 45}, open("out/job_orbit.json", "w"))
tl = {"fps": 30, "best_id": best_id, "best_iou": scoring.iou(grid, truth), "runs": N, "grid_ids": grid_ids,
      "grid_order": [order_of.get(r.replace("g_", ""), 0) for r in grid_ids], "cells": cells, "counter": counter,
      "main": {"sim_frames": main_map, "stage": stage, "slow": slow,
               "env": [float(B["env"][f - 1]) for f in main_map],
               "impact": [float(B["impact"][main_map[max(0, j - 1)]:f].sum()) if f > main_map[max(0, j - 1)] else 0.0 for j, f in enumerate(main_map)],
               "f_shake": f_shake, "first_fall": first_fall, "tc": tc, "last_fall": last_fall, "f_end": f_end, "F": F,
               "n_hold": n_hold, "n_pre": n_pre, "n_slow": n_slow, "n_post": n_post,
               "speed_pre_x": round((s0 - f_shake) / max(1, n_pre) / 2, 2), "speed_post_x": round((f_end - s1) / max(1, n_post) / 2, 2)},
      "bays_agree": bays_agree, "bays_differ": 80 - sum(bays_agree)}
json.dump(tl, open("out/timeline.json", "w"))
m = tl["main"]
print(f"best {best_id}: F={F} shake from f{f_shake}, first fall f{first_fall}, peak collapse f{tc}, last fall f{last_fall}, end f{f_end}")
print(f"main: hold {n_hold} + pre {n_pre} ({m['speed_pre_x']}x) + slow {n_slow} (0.5x) + post {n_post} ({m['speed_post_x']}x); bays that differ from the real ruin: {tl['bays_differ']}")
