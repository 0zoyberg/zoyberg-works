"""Sweep driver: runs sim.py jobs with 3 Blender processes (2 threads each), one reused cache folder per worker.
usage: caffeinate -i .venv/bin/python sweep.py <phase>      phase = A | B | ref | repeat
(The tall-wall twins belong to the abandoned band-mode measure, see log.md; in count mode none are run.) Results: runs/<id>.json. Log: logs/sweep.log. Resumable (skips finished ids)."""
import json, os, sys, subprocess, threading, time, queue, datetime
HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(HERE)
BLENDER = "/Applications/Blender.app/Contents/MacOS/Blender"
CUPS = {"narrow": (0.06, 0.10), "standard": (0.07, 0.10), "wide": (0.09, 0.08)}
SHORT = {"narrow": "nar", "standard": "std", "wide": "wid"}
N_STEPS = 20
TWINS = False      # tall-wall twins were tried in phase A and rejected as a correction (log.md)
TWIN_EXTRA = 0.06

def rid(cup, f, fill, noise, seed):
    return f"{SHORT[cup]}_f{int(round(f * 100)):03d}_p{int(round(fill * 100)):02d}_{noise}_s{seed}"

def job(cup, f, fill, noise, seed=1, phase="A", suffix=""):
    d, h = CUPS[cup]
    i = rid(cup, f, fill, noise, seed) + suffix
    return dict(id=i, phase=phase, mode="walk", cup=dict(name=cup, diam=d, height=h), fill=fill, step_freq=f, noise=noise,
                seed=seed, n_steps=N_STEPS, trace_mode="steps", out=f"runs/{i}.json")

def twin_of(p):
    q = json.loads(json.dumps(p))
    h = p["cup"]["height"]; q["cup"]["height"] = h + TWIN_EXTRA; q["cup"]["name"] = p["cup"]["name"] + "_tallwall"
    q["fill"] = p["fill"] * h / (h + TWIN_EXTRA); q["id"] = p["id"] + "_twin"; q["out"] = f"runs/{q['id']}.json"; q["twin_of"] = p["id"]
    return q

def phase_jobs(phase):
    J = []
    if phase == "A":
        for cup in CUPS:
            for f in (1.4, 1.6, 1.8, 2.0, 2.2, 2.4):
                for fill in (0.70, 0.85, 0.95):
                    J.append(job(cup, f, fill, "low"))
        for cup in CUPS:
            for f in (1.6, 1.8, 2.0):
                for fill in (0.85, 0.95):
                    for noise in ("off", "high"):
                        J.append(job(cup, f, fill, noise))
    elif phase == "B":
        # refinement where the result changes: the fill level, in the normal walking range (see log.md)
        for cup in CUPS:
            for f in (1.6, 1.8, 2.0):
                for fill in (0.80, 0.90):
                    J.append(job(cup, f, fill, "low", phase="B"))
                J.append(job(cup, f, 0.70, "high", phase="B"))
        J.append(job("standard", 1.8, 0.85, "low", seed=2, phase="B")); J.append(job("standard", 1.8, 0.85, "low", seed=3, phase="B"))
        J.append(job("wide", 2.0, 0.95, "high", seed=2, phase="B")); J.append(job("wide", 2.0, 0.95, "high", seed=3, phase="B"))
    elif phase == "twincheck":
        # tall-wall twins of runs in which nothing crossed the wall: run and twin should then show the same drift
        for i in json.load(open("params/sweep_twincheck.json")):
            p = json.load(open(f"params/sweep/{i}.json")); p.pop("cache_dir", None)
            J.append(twin_of(p))
    elif phase == "repeat":
        # same parameters and seed run twice more: how repeatable is one run?
        for (cup, f, fill, noise) in (("wide", 2.0, 0.95, "high"), ("standard", 1.8, 0.70, "low"), ("standard", 1.8, 0.85, "low")):
            for k in (1, 2):
                J.append(job(cup, f, fill, noise, phase="repeat", suffix=f"_rep{k}"))
    return J

def log(msg):
    line = f"{datetime.datetime.now().strftime('%H:%M:%S')} {msg}"
    print(line, flush=True)
    with LOCK: open("logs/sweep.log", "a").write(line + "\n")

LOCK = threading.Lock()
def worker(w, q):
    while True:
        try: p = q.get_nowait()
        except queue.Empty: return
        p = dict(p, cache_dir=f"cache/w{w}")
        pf = f"params/sweep/{p['id']}.json"; json.dump(p, open(pf, "w"))
        t0 = time.time()
        r = subprocess.run(["caffeinate", "-i", BLENDER, "-b", "-t", "2", "--python", "sim.py", "--", pf], capture_output=True, text=True)
        dt = time.time() - t0
        if not os.path.exists(p["out"]):
            log(f"w{w} FAILED {p['id']} ({dt:.0f}s) rc={r.returncode} :: {(r.stdout + r.stderr)[-400:]!r}")
            continue
        d = json.load(open(p["out"]))
        log(f"w{w} {p['id']} {dt:.0f}s crossed={d['crossed_wall']} deficit={d['raw_deficit_ml']:+.2f} first_step={d['first_spill_step']} out_index={d['outflow_index']:.1f}")
        if TWINS and d["crossed_wall"] and "twin_of" not in p:
            tw = twin_of({k: v for k, v in p.items() if k != "cache_dir"})
            if not os.path.exists(tw["out"]): q.put(tw)

if __name__ == "__main__":
    phase = sys.argv[1]
    for dname in ("runs", "logs", "params/sweep", "cache"): os.makedirs(dname, exist_ok=True)
    jobs = phase_jobs(phase)
    q = queue.Queue(); todo = 0
    for p in jobs:
        if "twin_of" in p:
            if not os.path.exists(p["out"]): q.put(p); todo += 1
            continue
        if os.path.exists(p["out"]):
            d = json.load(open(p["out"]))
            if TWINS and d["crossed_wall"]:
                tw = twin_of(p)
                if not os.path.exists(tw["out"]): q.put(tw); todo += 1
            continue
        q.put(p); todo += 1
    log(f"== phase {phase}: {len(jobs)} jobs defined, {todo} to run (twins are added as needed)")
    t0 = time.time()
    th = [threading.Thread(target=worker, args=(w, q)) for w in range(3)]
    for x in th: x.start(); time.sleep(1.0)
    for x in th: x.join()
    log(f"== phase {phase} done in {(time.time() - t0) / 60:.1f} min")
