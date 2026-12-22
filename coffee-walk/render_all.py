"""Runs Blender jobs with a few workers.
usage: render_all.py N bake key key ...   -> sim.py with params/step3/<key>.json (bake + surface export, no render)
       render_all.py N mesh key key ...   -> render_mesh.py with params/step3/rm_<key>.json (render stored surfaces)
       render_all.py N sim  key key ...   -> sim.py with params/step3/render_<key>.json (old: bake and render together)"""
import sys, os, subprocess, threading, queue, time, json
HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(HERE)
B = "/Applications/Blender.app/Contents/MacOS/Blender"
nw = int(sys.argv[1]); kind = sys.argv[2]; q = queue.Queue()
for k in sys.argv[3:]: q.put(k)
SCRIPT, PAR = {"bake": ("sim.py", "params/step3/{}.json"), "mesh": ("render_mesh.py", "params/step3/rm_{}.json"), "sim": ("sim.py", "params/step3/render_{}.json")}[kind]
lock = threading.Lock()
def log(s):
    with lock:
        open("logs/render.log", "a").write(time.strftime("%H:%M:%S ") + s + "\n"); print(s, flush=True)
def work(w):
    while True:
        try: k = q.get_nowait()
        except queue.Empty: return
        t0 = time.time(); lg = f"logs/{kind}_{k}.log"
        r = subprocess.run(["caffeinate", "-i", B, "-b", "-t", "2", "--python", SCRIPT, "--", PAR.format(k)], stdout=open(lg, "w"), stderr=subprocess.STDOUT)
        done = [l for l in open(lg, errors="replace") if "DONE" in l]
        rt = sum(float(l.split(" in ")[1].split("s")[0]) for l in open(lg, errors="replace") if "rendered frame" in l)
        nr = sum(1 for l in open(lg, errors="replace") if "rendered frame" in l)
        log(f"w{w} {kind} {k} exit={r.returncode} {time.time() - t0:.0f}s total, {nr} frames rendered, render time {rt:.0f}s " + (done[0].split("DONE")[1].strip()[:170] if done else "NO DONE LINE"))
ths = [threading.Thread(target=work, args=(w,)) for w in range(nw)]
[t.start() for t in ths]; [t.join() for t in ths]
