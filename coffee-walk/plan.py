"""Writes params/step3/plan.json: which logged runs play which part of the video, and the texts that depend on data.
Everything is taken from data/sweep.csv, data/noise.json and the hero bakes; nothing is typed in by hand except the
choice of runs and the pixel positions measured on the frozen clip frame."""
import json, csv, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(HERE)
R = {r["id"]: r for r in csv.DictReader(open("data/sweep.csv"))}
HERO_DX = float(sys.argv[1]) if len(sys.argv) > 1 else 0.002
REF = "std_f180_p85_low_s1"
GRID = ["std_f140_p85_low_s1", "std_f200_p85_low_s1", "std_f240_p85_low_s1",
        "std_f180_p70_low_s1", "std_f180_p80_low_s1", "std_f180_p90_low_s1",
        "std_f180_p95_low_s1", "nar_f180_p85_low_s1", "wid_f180_p85_low_s1"]
for i in GRID:      # each differs from the reference in exactly one of cup / fill / step rate
    d = sum(R[i][k] != R[REF][k] for k in ("cup", "fill_pct", "step_freq")); assert d == 1 and R[i]["noise"] == R[REF]["noise"] and R[i]["seed"] == R[REF]["seed"], i
HERO = {"hero_worst": "wid_f200_p95_high_s1", "hero_best": "nar_f200_p70_high_s1"}
os.makedirs("params/step3", exist_ok=True)
params, results, res, samples, timing = {}, {}, {}, {}, {}
def job(key, src_params, extra, r, s):
    p = json.load(open(src_params)); p.pop("trace_mode", None); p.pop("phase", None)
    p.update(id=key, mesh=True, cache_dir=f"cache/b_{key}", out=f"data/step3/{key}.json", export_mesh=dict(dir=f"cache/b_{key}/mesh", frames="all"), **extra)
    json.dump(p, open(f"params/step3/{key}.json", "w"), indent=1)
    params[key] = f"params/step3/{key}.json"; results[key] = f"data/step3/{key}.json"; res[key] = r; samples[key] = s
TAG = f"dx{int(round(HERO_DX * 10000))}"
job("yw", "params/step1/yourwalk.json", dict(source_run="data/step1/yourwalk.json"), 960, 64); timing["yw"] = "data/step1/yourwalk.json"
job("hero_worst", f"params/sweep/{HERO['hero_worst']}.json", dict(dx=HERO_DX, source_run=HERO["hero_worst"]), 704, 64); timing["hero_worst"] = f"data/step3/hero_worst_{TAG}.json"
job("hero_best", f"params/sweep/{HERO['hero_best']}.json", dict(dx=HERO_DX, source_run=HERO["hero_best"]), 800, 64); timing["hero_best"] = f"data/step3/hero_best_{TAG}.json"
for i in GRID: job("g_" + i, f"params/sweep/{i}.json", dict(source_run=i), 400, 48); timing["g_" + i] = f"runs/{i}.json"
# rule text: counts from the sweep (normal walking 1.6-2.0 steps/s, noise low, seed 1, phases A and B)
S = [r for r in R.values() if r["phase"] in ("A", "B") and r["seed"] == "1" and r["noise"] == "low" and 1.6 <= float(r["step_freq"]) <= 2.0]
lo = [r for r in S if float(r["fill_pct"]) == 70.0]; hi = [r for r in S if float(r["fill_pct"]) >= 90.0]
rule = dict(line1="FILL IT TO 70 %,", line2="NOT TO THE RIM",
            evidence=f"SIM, NORMAL WALK, STEADY HAND:  70 % FULL: {sum(r['crossed_wall'] == '1' for r in lo)} OF {len(lo)} SPILLED  ·  90-95 % FULL: {sum(r['crossed_wall'] == '1' for r in hi)} OF {len(hi)}")
plan = dict(reference=REF, grid=GRID, hero=HERO, hero_dx=HERO_DX, params=params, results=results, timing=timing, res=res, samples=samples, rule=rule,
            freeze_frame=250,
            freeze_note="first visible crossing of the rim is frame 246 (data/clip.json); the picture is frozen 4 file frames later (0.03 s real), where the coffee over the rim is clear",
            mug_px=dict(note="measured by eye on frame 250 at 5x zoom (work/mug250_grid.jpg), source pixels of the 1920x1080 frame",
                        axis_x=620, rim_y=168, outer_width=116, anchor=[620, 215],
                        surface=[[598, 177], [628, 175], [652, 171], [672, 168], [688, 174], [699, 192]]))
json.dump(plan, open("params/step3/plan.json", "w"), indent=1)
print(rule["evidence"]); print(len(params), "runs to render")
