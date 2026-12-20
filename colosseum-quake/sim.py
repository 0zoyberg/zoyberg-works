# One earthquake simulation, headless:
#   blender -b -P sim.py -- params.json
# params.json: {"id": "t001", "seed": 1, "az": 100, "pga_g": 0.2, "f0": 2.5, "dur": 18, "soil_A": 1.0,
#               "sigma_mpa": 0.1, "record": false}
#   az       compass azimuth (deg, real north) from the Colosseum towards the epicentre
#   pga_g    peak ground acceleration of the radial horizontal component on firm ground (g)
#   f0       dominant frequency (Hz)
#   dur      duration of the shaking envelope (s): 15 % rise, 55 % hold, 30 % decay
#   soil_A   amplification of the south plate (1.0 = uniform ground)
#   sigma_mpa  nominal tensile strength of the joints (clamps / mortar), MPa
# Writes runs/<id>.json (parameters, 80x4 standing grid, score, timing); with "record": true also
# runs/<id>_rec.npz (per-frame transforms of every block) for rendering.
import bpy, json, math, os, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import geom as G
import scoring

argv = sys.argv[sys.argv.index("--") + 1:]
with open(argv[0]) as fh:
    P = json.load(fh)
P.setdefault("soil_A", 1.0)
P.setdefault("record", False)
P.setdefault("settle", 4.0)
P.setdefault("substeps", 5)
P.setdefault("iters", 20)
P.setdefault("trans_ratio", 0.7)      # transverse / radial amplitude
P.setdefault("vert_ratio", 0.5)       # vertical / radial amplitude
P.setdefault("jitter", 0.25)          # log-normal sigma of joint strength
P.setdefault("pre_k", 1.0)            # share of the static load counted as joint capacity
FPS = 60
GRAV = 9.81
T_WALL = time.time()

ORI = {"model_north_az": 0.0}
op = os.path.join(HERE, "data", "orientation.json")
if os.path.exists(op):
    ORI = json.load(open(op))

bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "sim_lean.blend"))
scene = bpy.context.scene
rbw = scene.rigidbody_world
rbw.substeps_per_frame = int(P["substeps"])
rbw.solver_iterations = int(P["iters"])
scene.render.fps = FPS

# ------------------------------------------------------------ ground motion
dur = float(P["dur"])
n = int(round((dur + P["settle"]) * FPS)) + 1
t = np.arange(n) / FPS
env = np.zeros(n)
r_end, h_end = 0.15 * dur, 0.70 * dur
m = t < r_end
env[m] = 0.5 - 0.5 * np.cos(np.pi * t[m] / r_end)
env[(t >= r_end) & (t < h_end)] = 1.0
m = (t >= h_end) & (t < dur)
env[m] = 0.5 + 0.5 * np.cos(np.pi * (t[m] - h_end) / (dur - h_end))
rng = np.random.default_rng(int(P["seed"]))
freqs = np.fft.rfftfreq(n, 1.0 / FPS)
f0 = float(P["f0"])
lo, hi = f0 / 1.6, f0 * 1.6
band = np.exp(-0.5 * (np.log(np.maximum(freqs, 1e-6) / f0) / math.log(1.35)) ** 2)   # log-normal bump around f0
band[freqs < 0.2] = 0.0


def component():
    acc = np.fft.irfft(np.fft.rfft(rng.standard_normal(n)) * band, n) * env
    spec = np.fft.rfft(acc)
    w = 2 * np.pi * freqs
    disp = np.zeros_like(spec)
    ok = freqs >= 0.2
    disp[ok] = -spec[ok] / (w[ok] ** 2)                 # double integration, 0.2 Hz high-pass
    d = np.fft.irfft(disp, n)
    taper = np.ones(n)
    k = int(0.5 * FPS)
    taper[:k] = 0.5 - 0.5 * np.cos(np.pi * np.arange(k) / k)
    tail = t >= dur
    taper[tail] = np.clip(1.0 - (t[tail] - dur) / 1.0, 0.0, 1.0)     # back to rest within 1 s after the envelope
    return d * taper


def peak_acc(d):
    return float(np.max(np.abs(np.diff(d, 2)))) * FPS * FPS


d_rad, d_tra, d_ver = component(), component(), component()
pga = float(P["pga_g"]) * GRAV
d_rad *= pga / peak_acc(d_rad)
d_tra *= P["trans_ratio"] * pga / peak_acc(d_tra)
d_ver *= P["vert_ratio"] * pga / peak_acc(d_ver)
az_m = math.radians(float(P["az"]) - float(ORI["model_north_az"]))    # epicentre azimuth in the model frame
ux, uy = math.sin(az_m), math.cos(az_m)               # radial direction (model x, y)
dx = d_rad * ux + d_tra * uy
dy = d_rad * uy - d_tra * ux
dz = d_ver
motion = {"pgd_m": float(np.max(np.hypot(dx, dy))), "pga_radial_g": peak_acc(d_rad) / GRAV,
          "pga_x_g": peak_acc(dx) / GRAV, "pga_y_g": peak_acc(dy) / GRAV, "pga_z_g": peak_acc(dz) / GRAV}

plates = {"N": bpy.data.objects["q_plate_N"], "S": bpy.data.objects["q_plate_S"]}
A_soil = float(P["soil_A"])
for side, ob in plates.items():
    k = A_soil if side == "S" else 1.0
    base = ob.location.copy()
    for f in range(n):
        ob.location = (base.x + k * dx[f], base.y + k * dy[f], base.z + k * dz[f])
        ob.keyframe_insert("location", frame=f + 1)
    ob.location = base
    ad = ob.animation_data
    try:
        from bpy_extras import anim_utils
        cb = anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot)
        fcs = cb.fcurves
    except Exception:
        fcs = ad.action.fcurves
    for fc in fcs:
        for kp in fc.keyframe_points:
            kp.interpolation = 'LINEAR'
scene.frame_start, scene.frame_end = 1, n
rbw.point_cache.frame_start, rbw.point_cache.frame_end = 1, n

# ------------------------------------------------------------- joint strength
dt_sub = 1.0 / (FPS * rbw.substeps_per_frame)
sig = float(P["sigma_mpa"]) * 1.0e6
jrng = np.random.default_rng(int(P["seed"]) + 100003)
cons = sorted((o for o in bpy.data.objects if o.rigid_body_constraint is not None), key=lambda o: o.name)
jit = np.exp(jrng.normal(0.0, P["jitter"], len(cons)))
for e, j in zip(cons, jit):
    cls = e["q_class"]
    cap = sig * e["q_area"] * (4.0 if cls == "core" else 1.0) * j + P["pre_k"] * e["q_load"] * GRAV
    e.rigid_body_constraint.breaking_threshold = cap * dt_sub

# ------------------------------------------------------------------ stepping
blocks = sorted((o for o in bpy.data.objects if "q_ring" in o and o.rigid_body is not None), key=lambda o: o.name)
names = [o.name for o in blocks]
scene.frame_set(1)
dg = bpy.context.evaluated_depsgraph_get()


def snapshot():
    out = np.empty((len(blocks), 7), dtype=np.float32)
    for k, ob in enumerate(blocks):
        mw = ob.evaluated_get(dg).matrix_world
        tr, q = mw.translation, mw.to_quaternion()
        out[k] = (tr.x, tr.y, tr.z, q.w, q.x, q.y, q.z)
    return out


start = snapshot()
rec = [start] if P["record"] else None
T_SIM = time.time()
progress = []
for f in range(2, n + 1):
    scene.frame_set(f)
    if P["record"]:
        rec.append(snapshot())
    if f % 120 == 0:
        print(f"  frame {f}/{n} {time.time() - T_SIM:.1f}s", flush=True)
final = rec[-1] if P["record"] else snapshot()
sim_s = time.time() - T_SIM

# ------------------------------------------------------------------- scoring
def quat_z(q):
    w, x, y, z = q
    return np.array([2 * (x * z + w * y), 2 * (y * z - w * x), 1 - 2 * (x * x + y * y)])


drop = start[:, 2] - final[:, 2]
tilt = np.array([math.degrees(math.acos(max(-1.0, min(1.0, float(np.dot(quat_z(start[k, 3:]), quat_z(final[k, 3:]))))))) for k in range(len(blocks))])
fallen_blk = (drop > 2.0) | (tilt > 25.0)
cells = {}
for k, ob in enumerate(blocks):
    if ob["q_ring"] == "outer":
        cells.setdefault((int(ob["q_bay"]), int(ob["q_lv"])), []).append(bool(fallen_blk[k]))
grid = [[0] * 4 for _ in range(G.NB)]          # 1 = standing
for (i, lv), fl in cells.items():
    grid[i][lv - 1] = 0 if sum(fl) * 2 >= len(fl) else 1
r2_fallen = sum(1 for k, ob in enumerate(blocks) if ob["q_ring"] == "ring2" and fallen_blk[k])
# diagnostics: joints whose two blocks ended more than 3 cm from their starting distance = broken and moved
idx = {nm: k for k, nm in enumerate(names)}
broken = 0
for e in cons:
    a, b = idx.get(e["q_a"]), idx.get(e["q_b"])
    if a is None or b is None:
        k = b if a is None else a
        moved = float(np.linalg.norm(final[k, :3] - start[k, :3]))
    else:
        moved = abs(float(np.linalg.norm(final[a, :3] - final[b, :3])) - float(np.linalg.norm(start[a, :3] - start[b, :3])))
    broken += moved > 0.03
resid = np.linalg.norm(final[:, :3] - start[:, :3], axis=1)

res = {"id": P["id"], "params": P, "motion": motion, "frames": n, "fps": FPS,
       "standing": grid, "fallen_cells": sum(1 - v for row in grid for v in row),
       "fallen_blocks_outer": int(sum(1 for k, ob in enumerate(blocks) if ob["q_ring"] == "outer" and fallen_blk[k])),
       "ring2_fallen_blocks": int(r2_fallen), "joints_displaced": int(broken),
       "blocks_moved_5cm": int((resid > 0.05).sum()), "max_resid_m": round(float(resid.max()), 3), "sim_s": round(sim_s, 1), "wall_s": round(time.time() - T_WALL, 1),
       "orientation": ORI}
tp = os.path.join(HERE, "data", "truth_outer.json")
if os.path.exists(tp):
    truth = scoring.truth_grid(json.load(open(tp)))
    res["iou"] = scoring.iou(grid, truth)
os.makedirs(os.path.join(HERE, "runs"), exist_ok=True)
with open(os.path.join(HERE, "runs", P["id"] + ".json"), "w") as fh:
    json.dump(res, fh)
if P["record"]:
    np.savez_compressed(os.path.join(HERE, "runs", P["id"] + "_rec.npz"), names=np.array(names), rec=np.stack(rec),
                        plate=np.stack([dx, dy, dz], axis=1).astype(np.float32), soil_A=A_soil)
print("SIMRESULT", json.dumps({k: res[k] for k in ("id", "frames", "fallen_cells", "fallen_blocks_outer", "ring2_fallen_blocks", "joints_displaced", "blocks_moved_5cm", "max_resid_m", "sim_s", "wall_s")}),
      "iou", res.get("iou"), "motion", json.dumps(motion))
print("STRIP", "".join(str(sum(row)) for row in grid))
