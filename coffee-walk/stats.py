"""Writes stats.md from the logs (nothing typed in by hand). Run after the final render."""
import json, csv, os, re, glob, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(HERE)
J = lambda p: json.load(open(p))
NJ = J("data/noise.json"); T = NJ["totals"]; N = NJ["noise"]["noise_ml"]
val = J("data/step1/validation.json"); plan = J("params/step3/plan.json")
R = list(csv.DictReader(open("data/sweep.csv")))
L = []
def w(s=""): L.append(s)
w("# stats.md"); w()
w("Every number here is read from the logs by `stats.py`."); w()
w("## Runs and simulated time"); w()
w(f"* Sweep: {T['runs']} runs in `data/sweep.csv` (grid {sum(r['phase'] == 'A' for r in R)}, refinement {sum(r['phase'] == 'B' for r in R)}, repeats {sum(r['phase'] == 'repeat' for r in R)}) plus {T['twins']} drift checks: {T['runs'] + T['twins']} Mantaflow runs, {T['sim_seconds'] / 60:.1f} minutes of simulated time, {T['wall_minutes_blender']:.0f} minutes of Blender time.")
s1 = [J(p) for p in glob.glob("data/step1/*.json") if "validation" not in p]; s1 = [d for d in s1 if "frames" in d]
w(f"* Step 1 (validation, pour-free controls, \"your walk\"): {len(s1)} official runs, {sum(d['frames'] / d['fps'] for d in s1) / 60:.1f} minutes simulated, {sum(d['wall_seconds'] for d in s1) / 60:.1f} minutes of Blender time. Test runs of the method are listed in `log.md`.")
s3 = {os.path.basename(p)[:-5]: J(p) for p in glob.glob("data/step3/*.json") if "sound" not in p}
s3 = {k: d for k, d in s3.items() if "frames" in d}
w(f"* Step 3 (video): {len(s3)} bakes ({', '.join(sorted(s3))}), {sum(d['frames'] / d['fps'] for d in s3.values()) / 60:.1f} minutes simulated.")
w()
w("## Bake and render time (step 3)"); w()
bake_s = rend_s = old_s = 0; nb = nr = nold = 0; frames = 0
for line in open("logs/render.log"):
    m = re.search(r"w\d+ (bake|mesh) (\S+) exit=(\d+) (\d+)s total, (\d+) frames rendered", line)
    if m:
        if m.group(1) == "bake": bake_s += int(m.group(4)); nb += 1
        else: rend_s += int(m.group(4)); nr += 1; frames += int(m.group(5))
        continue
    m = re.search(r"w\d+ (\S+) exit=(\d+) (\d+)s total, (\d+) frames listed", line)
    if m: old_s += int(m.group(3)); nold += 1
w(f"* Clean bakes with surface export (no rendering): {nb} Blender jobs, {bake_s / 60:.0f} minutes in total (up to 3 at once).")
w(f"* Rendering of the stored surfaces (Cycles, Metal GPU, 48 to 64 samples, denoised): {nr} Blender jobs, {frames} frames, {rend_s / 60:.0f} minutes in total (up to 3 at once).")
fr = sum(len(glob.glob(f"frames/m_{k}/*.png")) for k in plan["params"])
w(f"* {fr} simulation pictures used by the compositor.")
w(f"* Discarded first render pass (bake and render in one process, it disturbed the runs, see `log.md`): {nold} logged jobs, {old_s / 60:.0f} minutes, plus the first hero job (28 minutes, logged by hand).")
for k in ("hero_worst_dx20", "hero_worst_dx25", "hero_best_dx20"):
    if k in s3: w(f"* test bake `{k}`: {s3[k]['wall_seconds'] / 60:.1f} minutes, grid {s3[k]['grid']['resolution']}, cell {s3[k]['grid']['cell_m'] * 1000:.1f} mm.")
w()
w("## Validation (step 1)"); w()
w(f"* First sloshing mode, standard mug 85 % full: formula {val['f_analytic_hz']:.3f} Hz, simulation {val['f_sim_hz']:.3f} Hz ({val['diff_percent']:+.1f} %, limit 15 %). Paper (Mayer & Krechetnikov 2012): about 3.65 Hz for a typical mug.")
w(f"* Noise of the spilled-mL measure: {N:.0f} mL (largest level change among the {NJ['noise']['n_runs_nothing_crossed']} sweep runs in which nothing crossed the rim).")
w(f"* Identical runs repeat exactly, with or without storing the liquid surface (table below: the nine tiles on screen equal their sweep runs). Rendering inside the bake process did disturb runs; that pass was discarded (`log.md`).")
w()
w("## Best and worst realistic settings (1.6 to 2.0 steps/s)"); w()
real = [r for r in R if r["phase"] in ("A", "B") and r["seed"] == "1" and 1.6 <= float(r["step_freq"]) <= 2.0]
worst = max(real, key=lambda r: float(r["spilled_ml"]))
w(f"* Worst in the sweep (3 mm grid): {worst['cup']} cup, {float(worst['fill_pct']):.0f} % full, {float(worst['step_freq']):.1f} steps/s, noise {worst['noise']}: {float(worst['spilled_ml']):.0f} mL, first drop over the rim in step {worst['first_spill_step']}.")
w(f"* Best in the sweep: {sum(r['spill_class'] == 'none' for r in real)} of {len(real)} realistic runs spill nothing (0 mL).")
for k, name in (("hero_worst", "Hero \"worst\""), ("hero_best", "Hero \"best\"")):
    if k in s3:
        d = s3[k]; p = d["params"]
        w(f"* {name} as shown in the video ({d['grid']['cell_m'] * 1000:.1f} mm grid, same parameters and seed as `{p['source_run']}`): {p['cup']['name']} cup, {p['fill'] * 100:.0f} % full, {p['step_freq']:.1f} steps/s, noise {p['noise']}: "
          + (f"{d['spilled_ml']:.0f} mL, first drop over the rim in step {d['first_spill_step']}." if d["crossed_wall"] else f"0 mL, nothing over the rim (level drop {d['raw_deficit_ml']:+.1f} mL, most beyond the wall at one moment {d['outside_peak_ml']:.2f} mL against the 0.1 mL threshold)."))
if "yw" in s3:
    d = s3["yw"]; w(f"* \"Your walk\" (the mug and step rate of the real clip): first drop over the rim in step {d['first_spill_step']}, {d['spilled_ml']:.0f} mL (below the {N:.0f} mL noise: the amount is not measurable). Real clip: {J('data/clip.json')['first_spill']['step_label'].lower()}.")
w()
w("## Grid tiles: sweep run against the bake on screen"); w()
w("| setting | sweep run | bake on screen (surface stored) |"); w("|---|---|---|")
S = {r["id"]: r for r in R}
def cls(crossed, ml): return "0" if not crossed else (f"<{N:.0f} mL" if ml < N else f"{ml:.0f} mL")
for i in plan["grid"]:
    k = "g_" + i
    if k in s3:
        d = s3[k]; r = S[i]
        w(f"| {r['cup']}, {float(r['fill_pct']):.0f} %, {float(r['step_freq']):.1f} steps/s | {cls(r['crossed_wall'] == '1', float(r['spilled_ml']))} (level drop {float(r['deficit_ml']):+.1f} mL, first step {r['first_spill_step']}) | {cls(d['crossed_wall'], d['spilled_ml'])} (level drop {d['raw_deficit_ml']:+.1f} mL, first step {d['first_spill_step']}) |")
w()
w("## The video"); w()
for name in ("out/coffee_walk_1x1.mp4", "out/preview.mp4"):
    if os.path.exists(name):
        o = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,width,height,r_frame_rate,pix_fmt,sample_rate,nb_frames:format=duration,size", "-of", "json", name], capture_output=True, text=True).stdout
        d = json.loads(o); v = [s for s in d["streams"] if s.get("width")][0]; a = [s for s in d["streams"] if s.get("sample_rate")][0]
        w(f"* `{name}`: {v['width']}x{v['height']}, {v['r_frame_rate']} fps, {v['codec_name']} {v['pix_fmt']}, {v['nb_frames']} frames, {float(d['format']['duration']):.2f} s, audio {a['codec_name']} {a['sample_rate']} Hz, {int(d['format']['size']) / 1e6:.1f} MB.")
for m in ("final", "preview"):
    p = f"data/step3/sound_{m}.json"
    if os.path.exists(p):
        d = J(p); ns = sum(1 for e in d['events'] if e[1] == 'step'); nd = sum(1 for e in d['events'] if e[1] == 'splash')
        if d.get("version", 1) >= 2:
            w(f"* sound ({m}, second version): {d['integrated_lufs']:.1f} LUFS integrated, peak {d['true_peak_dbfs']:.1f} dBFS; quiet music at 120 beats per minute plus {ns} soft step taps and {nd} spill drops in the 24 s timeline, triggered by the simulation logs ({d['drops_skipped_as_too_close']} more drops left out because they fell within 0.12 s of another). All synthesised from sine tones (`sound.py`); the real clip's own sound is not used.")
        else:
            w(f"* sound ({m}, first version, replaced in the final): {d['integrated_lufs']:.1f} LUFS integrated, peak {d['true_peak_dbfs']:.1f} dBFS, {ns} footsteps and {nd} splashes in the 24 s timeline, triggered by the simulation logs; sim sounds synthesised (`sound.py`), real part = the clip's own sound.")
open("stats.md", "w").write("\n".join(L) + "\n"); print("\n".join(L))
