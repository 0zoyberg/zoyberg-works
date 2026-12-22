"""runs/*.json -> data/sweep.csv + data/noise.json  (one row per run).
mL measure (log.md): spilled = drop of the in-cup volume (level deficit) if liquid crossed the wall, else 0.
The solver's own volume drift is taken from the runs in which NOTHING crossed the wall (their deficit should be 0):
noise_ml = largest |deficit| among them. A spill smaller than noise_ml is real (liquid was seen outside) but its
size is not measurable: class 'small'."""
import json, glob, os, csv, math
HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(HERE)

def load():
    R = {}
    for p in sorted(glob.glob("runs/*.json")):
        d = json.load(open(p)); R[d["id"]] = d
    main = {i: d for i, d in R.items() if "twin_of" not in d["params"]}
    quiet = [d["raw_deficit_ml"] for d in main.values() if not d["crossed_wall"]]
    twins = [d["raw_deficit_ml"] for d in R.values() if "twin_of" in d["params"]]
    aq = sorted(abs(x) for x in quiet)
    noise = dict(n_runs_nothing_crossed=len(quiet), deficit_min_ml=round(min(quiet), 2), deficit_max_ml=round(max(quiet), 2),
                 abs_median_ml=round(aq[len(aq) // 2], 2), abs_p90_ml=round(aq[int(0.9 * (len(aq) - 1))], 2), noise_ml=float(math.ceil(max(aq))),
                 tall_wall_twins=dict(n=len(twins), drift_min_ml=round(min(twins), 2) if twins else None, drift_max_ml=round(max(twins), 2) if twins else None))
    N = noise["noise_ml"]
    rows = []
    for i, d in main.items():
        P = d["params"]; tw = R.get(i + "_twin"); deficit = d["raw_deficit_ml"]
        if not d["crossed_wall"]: spilled, cls = 0.0, "none"
        elif deficit < N: spilled, cls = max(0.0, deficit), "small"
        else: spilled, cls = deficit, "clear"
        ps = d.get("per_step", {})
        rows.append(dict(
            id=i, phase=P.get("phase", ""), cup=P["cup"]["name"], diam_cm=round(P["cup"]["diam"] * 100, 1), height_cm=round(P["cup"]["height"] * 100, 1),
            fill_pct=round(d["fill"] * 100, 1), rim_gap_mm=round((1 - d["fill"]) * P["cup"]["height"] * 1000, 1), volume_ml=round(d["volume_nominal_ml"], 1),
            step_freq=P["step_freq"], noise=P["noise"], seed=P["seed"], n_steps=P["n_steps"], speed_mps=round(d["speed_mps"], 3),
            slosh_analytic_hz=round(d["slosh_freq_analytic_hz"], 3), ratio_slosh_to_step=round(d["slosh_freq_analytic_hz"] / P["step_freq"], 3),
            crossed_wall=int(d["crossed_wall"]), spill_class=cls, spilled_ml=round(spilled, 1), deficit_ml=round(deficit, 2),
            first_spill_step=d["first_spill_step"], first_spill_t_s=("" if d["first_spill_t"] is None else round(d["first_spill_t"], 3)),
            outside_peak_ml=round(d["outside_peak_ml"], 3), outflow_index=round(d.get("outflow_index", 0.0), 1),
            surface_max_mm=(max(ps["surface_max_mm"]) if ps else ""), tall_twin_drift_ml=("" if tw is None else round(tw["raw_deficit_ml"], 2)),
            sim_seconds=round(d["frames"] / d["fps"], 2), wall_s=round(d["wall_seconds"], 1)))
    order = {"narrow": 0, "standard": 1, "wide": 2}
    rows.sort(key=lambda r: (order.get(r["cup"], 9), r["noise"], r["fill_pct"], r["step_freq"], r["seed"], r["id"]))
    totals = dict(runs=len(main), twins=len(R) - len(main), sim_seconds=round(sum(d["frames"] / d["fps"] for d in R.values()), 1),
                  wall_minutes_blender=round(sum(d["wall_seconds"] for d in R.values()) / 60, 1))
    return rows, noise, totals

if __name__ == "__main__":
    rows, noise, totals = load()
    os.makedirs("data", exist_ok=True)
    with open("data/sweep.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    json.dump(dict(noise=noise, totals=totals), open("data/noise.json", "w"), indent=1)
    print(totals, noise)
