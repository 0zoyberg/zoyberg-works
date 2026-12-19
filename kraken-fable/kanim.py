# kanim.py — 5 shots. Each shot lives in its own gapped frame range so motion blur never interpolates across a cut.
import bpy, math, os
import numpy as np
from mathutils import Vector, Euler, Matrix, Quaternion
from kspec import *
import kscene

SH = {1: (1, 60), 2: (101, 160), 3: (201, 272), 4: (301, 372), 5: (401, 496)}      # 60+60+72+72+96 = 360 frames
IMPACT = 490                                                                        # shot 5: from this frame the film is cut to black
KIND = "ABCDDCBA"; SIDE = [1, 1, 1, 1, -1, -1, -1, -1]
NB = N_BONES_MAIN + N_BONES_SPIRAL
HERO = 1                                                                            # B_R uncurls at the lens in shot 3

def ss(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a))); return t * t * (3 - 2 * t)
def lerp(a, b, t): return a + (b - a) * t
def wob(t, seed, n=3):
    return sum(math.sin(t * (0.9 + 0.63 * k) * 2 * math.pi / 2.7 + seed * 1.7 + k * 2.1) / (k + 1) for k in range(n)) / 1.8

#                 base raise, mid bend, uncurl      (degrees, fraction).  Arms that end up under the sand are laid on it by the ground solver.
LOW = dict(A=(70, -40, 0.10), B=(35, -20, 0.06), C=(-12, 0, 0.05), D=(70, -40, 0.08))    # crouched, arms sprawled on the seabed
HIGH = dict(A=(6, -4, 0.10), B=(14, -6, 0.12), C=(30, -8, 0.10), D=(6, 0, 0.10))      # risen, arms spread
ROOT_LOW = -0.62

def tent_params(shot, t, sec, dur):
    """-> base, mid, side (deg), uncurl, wave amplitude (deg), wave speed"""
    k = KIND[t]; x = sec / dur; s = SIDE[t]
    if shot in (1, 2):
        b, m, u = LOW[k]; return b, m, 0.0, u, 1.6, 1.0
    if shot == 3:
        b, m, u = LOW[k]
        if t == HERO:
            g = ss(0.0, 0.85, x)
            return lerp(b, 60, g), lerp(m, 4, g), -s * lerp(0, 28, g), lerp(u, 0.74, ss(0.05, 0.92, x)), 2.2, 1.0
        return b, m, 0.0, u, 1.6, 1.0
    if shot == 4:
        r = ss(0.06, 0.74, x); r2 = ss(0.22, 0.96, x)
        return lerp(LOW[k][0], HIGH[k][0], r), lerp(LOW[k][1], HIGH[k][1], r), 0.0, lerp(LOW[k][2], HIGH[k][2], r2), 2.4, 1.2
    ant = ss(0.0, 0.16, x) * (1 - ss(0.18, 0.32, x)); go = ss(0.20, 0.86, x) ** 1.35
    b, m, u = HIGH[k]
    if k == 'A':
        hit = ss(0.80, 0.98, x) if t == 0 else 0.0                       # A_R swings up across the lens at the end
        return b - 8 * ant + 44 * go + 30 * hit, m - 4 * go, s * 20 * go - s * 34 * hit, u - 0.08 * ant + 0.70 * go, 3.2, 1.9
    if k == 'B': return b - 8 * ant + 46 * go, m, -s * 36 * go, u - 0.08 * ant + 0.46 * go, 3.2, 1.9
    if k == 'C': return b + 6 * ant + 26 * go, m, -s * 10 * go, u + 0.15 * go, 3.0, 1.9
    return b + 30 * go, m, 0.0, u + 0.40 * go, 3.0, 1.9

def rig_state(shot, sec, dur):
    """-> rig location, rig rotation (deg), body tilt (deg)"""
    x = sec / dur
    if shot in (1, 2, 3): return (0, 0, ROOT_LOW + 0.012 * math.sin(sec * 1.9)), (0, 0, 0), 0.0
    if shot == 4:
        r = ss(0.06, 0.80, x); return (0, 0.05 * r, lerp(ROOT_LOW, -0.05, r) + 0.015 * math.sin(sec * 2.2)), (-7 * r, 0, 0), -4 * r
    ant = ss(0.0, 0.16, x) * (1 - ss(0.18, 0.32, x)); go = ss(0.20, 0.90, x) ** 1.5
    return (0.02 * go, 0.05 + 0.18 * ant - 1.32 * go, -0.05 + 0.03 * ant + 0.17 * go), (-7 - 4 * ant + 21 * go, 0, 0), -4 - 5 * ant + 13 * go

def ctrl_state(shot, sec, dur):
    x = sec / dur
    if shot == 1: return dict(glow=1.0, ignite=lerp(-0.35, 1.45, ss(0.10, 0.92, x)), pupil=0.9, eyeglow=0.0, lid=0.0)
    if shot == 2: return dict(glow=1.0, ignite=2.0, pupil=lerp(0.95, 0.20, ss(0.42, 0.74, x)), eyeglow=1.25 * ss(0.14, 0.42, x), lid=ss(0.10, 0.36, x))
    if shot == 3: return dict(glow=1.0, ignite=2.0, pupil=0.3, eyeglow=1.0, lid=1.0)
    if shot == 4: return dict(glow=lerp(0.8, 1.15, ss(0.1, 0.8, x)), ignite=2.0, pupil=0.32, eyeglow=1.1, lid=0.92)
    return dict(glow=lerp(1.05, 1.35, ss(0.2, 0.9, x)), ignite=2.0, pupil=lerp(0.22, 0.6, ss(0.6, 0.9, x)), eyeglow=1.6, lid=lerp(0.82, 1.0, ss(0.3, 0.6, x)))

DOWN = 2 ** -1.5                                                                    # wide shots: environment light 1.5 stops down
GLOW_MULT = {1: 2.2, 2: 1.0, 3: 1.0, 4: 2.2, 5: 2.2}                                # ... and the creature's practical glow light up
LIGHT_MULT = {1: dict(key=0.0, warm=0.40, back=0.45 * DOWN, fill=0.2 * DOWN, rays=0.40 * DOWN, ship=0.0),
              2: dict(key=0.9, warm=0.7, back=0.7, fill=1.0, rays=0.7, ship=0.0),
              3: dict(key=0.9, warm=1.1, back=1.1, fill=1.0, rays=1.0, ship=0.0),
              4: dict(key=0.8 * DOWN, warm=1.6, back=1.3 * DOWN, fill=1.0 * DOWN, rays=1.1 * DOWN, ship=1.0 * DOWN),
              5: dict(key=1.1 * DOWN, warm=2.0, back=1.2 * DOWN, fill=1.5 * DOWN, rays=1.25 * DOWN, ship=0.6 * DOWN)}

CAM_ROLL = {3: -24.0}
B_DIR = Vector((math.sin(math.radians(52)), -math.cos(math.radians(52)), 0))        # azimuth of the hero arm
def camera_state(shot, sec, dur, eye_c, eye_d):
    """-> position, target, lens, fstop, focus distance (None = distance to target)"""
    x = sec / dur
    if shot == 1:
        return Vector((lerp(1.95, 1.75, x), lerp(-3.10, -2.85, x), lerp(1.85, 1.70, x))), Vector((0.0, -0.10, 0.42)), 48.0, 2.8, None
    if shot == 2:
        c = eye_c + Vector((0, 0, ROOT_LOW)); p = c + eye_d * lerp(0.80, 0.72, x) + Vector((0.035, 0.0, 0.03)); tg = c + eye_d * 0.07
        d = (tg - p).length; return p, tg, 100.0, 2.2, lerp(d - 0.085, d, ss(0.18, 0.50, x))
    if shot == 3:
        p = Vector((lerp(0.96, 0.86, x), lerp(-1.74, -1.60, x), lerp(0.40, 0.49, x))); g = ss(0.0, 0.9, x)
        tg = Vector((lerp(0.62, 0.68, g), lerp(-0.66, -1.05, g), lerp(0.36, 0.60, g)))
        return p, tg, 32.0, 2.4, None
    if shot == 4:
        r = ss(0.05, 0.85, x); return Vector((lerp(0.30, 0.22, x), lerp(-2.95, -2.75, x), lerp(0.26, 0.30, x))), Vector((0, 0, lerp(0.42, 0.98, r))), 38.0, 4.0, None
    go = ss(0.20, 0.90, x) ** 1.5
    return Vector((0.06, -2.35, lerp(1.28, 1.36, x))), Vector((0, 0.05 - 1.32 * go, lerp(1.22, 1.52, go))), 20.0, 4.0, lerp(2.35, 0.98, go)

def keepout_points():
    """points the rocks must stay away from: every camera position and its line of sight"""
    out = []
    for shot, (f0, f1) in SH.items():
        dur = (f1 - f0) / 24.0
        for x in (0.0, 0.5, 1.0):
            p, tg, *_ = camera_state(shot, x * dur, dur, Vector((0.2, -0.2, 1.45)), Vector((0.5, -0.8, 0.1)).normalized()); d = (tg - p).normalized()
            out += [tuple(p + d * q) for q in np.arange(0.0, 2.6, 0.3)]
    return np.array(out)

def heartbeat(frame, wave, ignite):
    ph = (frame / 24 / 1.2 - wave * 1.35) % 1.0
    p = 0.38 + math.exp(-((ph - 0.13) / 0.075) ** 2) + 0.55 * math.exp(-((ph - 0.40) / 0.10) ** 2)
    e0 = wave * 0.85 + 0.11; return p * ss(e0, e0 + 0.10, ignite)

class Anim:
    """collects keys, writes them as f-curves in one go (layered-action API)"""
    def __init__(self): self.d = {}
    def key(self, idb, path, idx, f, v): self.d.setdefault(idb, {}).setdefault((path, idx), []).append((f, v))
    def vec(self, idb, path, f, v):
        for i, x in enumerate(v): self.key(idb, path, i, f, x)
    def flush(self):
        n = 0
        for idb, curves in self.d.items():
            act = bpy.data.actions.new(idb.name + "_act"); ad = idb.animation_data_create(); ad.action = act
            slot = act.slots.new(id_type=idb.id_type, name=idb.name); ad.action_slot = slot
            strip = act.layers.new("base").strips.new(type='KEYFRAME'); cb = strip.channelbag(slot, ensure=True)
            for (path, idx), pts in curves.items():
                fc = cb.fcurves.new(path, index=idx); fc.keyframe_points.add(len(pts))
                fc.keyframe_points.foreach_set("co", [x for p in pts for x in p])
                for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'
                fc.update(); n += 1
        print("ANIM f-curves:", n)

# ------------------------------------------------------------------ ground contact
class Ground:
    def __init__(self, half=4.5, n=181):
        xs = np.linspace(-half, half, n); X, Y = np.meshgrid(xs, xs, indexing='ij')
        self.z = kscene.seabed_z(np.stack([X.ravel(), Y.ravel(), np.zeros(n * n)], 1)).reshape(n, n); self.h = half; self.n = n
    def __call__(self, x, y):
        u = min(max((x + self.h) / (2 * self.h) * (self.n - 1), 0), self.n - 1.001); v = min(max((y + self.h) / (2 * self.h) * (self.n - 1), 0), self.n - 1.001)
        i, j = int(u), int(v); a, b = u - i, v - j; z = self.z
        return (z[i, j] * (1 - a) + z[i + 1, j] * a) * (1 - b) + (z[i, j + 1] * (1 - a) + z[i + 1, j + 1] * a) * b

def fk(rigM, bodyM, rel, blen, rx, rz):
    """world positions of the 25 joints of one arm"""
    M = bodyM; pts = []
    for j in range(NB):
        M = M @ rel[j] @ Euler((math.radians(rx[j]), 0.0, math.radians(rz[j])), 'XYZ').to_matrix().to_4x4()
        pts.append(rigM @ M.translation)
    pts.append(rigM @ (M @ Vector((0, blen, 0)))); return pts

def settle(ground, rigM, bodyM, rel, blen, rad, rx, rz, margin=0.012):
    """raise the bones that carry a joint below the sand until the arm lies on it. Returns the per-bone correction (deg)."""
    corr = [0.0] * NB
    for it in range(16):
        pts = fk(rigM, bodyM, rel, blen, [a + c for a, c in zip(rx, corr)], rz)
        worst, kk = 0.0, -1
        for k in range(1, NB + 1):
            pen = ground(pts[k].x, pts[k].y) + rad[k] + margin - pts[k].z
            if pen > worst: worst, kk = pen, k
        if kk < 0: break
        best, bb = 0.0, 0
        for b in sorted({0, 2, 4, 6, min(kk - 1, 7)}):                    # which bone lifts that joint most per degree?
            c2 = list(corr); c2[b] += 3.0
            p2 = fk(rigM, bodyM, rel, blen, [a + c for a, c in zip(rx, c2)], rz)[kk]
            gain = (p2.z - pts[kk].z) / 3.0
            if gain > best * 1.15: best, bb = gain, b                     # prefer bones nearer the body only when clearly better
        if best < 1e-4: break
        corr[bb] += min(14.0, worst / best * 1.05)
    return corr

def build_animation(eye_c, eye_d, D=None):
    scn = bpy.context.scene; rig = bpy.data.objects["rig"]; arm = rig.data; ctrl = bpy.data.objects["CTRL"]; A = Anim()
    rig.rotation_mode = 'XYZ'
    # rest bend of every joint (deg) -> uncurl targets
    bend = np.zeros((8, NB)); rel = []; blen = []; rad = []
    for t in range(8):
        rl = []
        for j in range(NB):
            b = arm.bones["T%d_%02d" % (t, j)]; par = arm.bones["body"] if j == 0 else arm.bones["T%d_%02d" % (t, j - 1)]
            rl.append(par.matrix_local.inverted() @ b.matrix_local)
            if j > 0: bend[t, j] = math.degrees(par.matrix_local.col[1].xyz.angle(b.matrix_local.col[1].xyz))
        rel.append(rl); blen.append(arm.bones["T%d_%02d" % (t, NB - 1)].length)
        J = D["J%d" % t]; rad.append([float(np.interp(l, D["ell%d" % t], D["r%d" % t])) * 0.80 for l in J])      # underside half-height (+ suckers)
    body_rest = arm.bones["body"].matrix_local.copy(); ground = Ground()
    wbase = [0.45, 0.35, 0.20]; ph = [0.0, 2.1, 4.4, 1.3, 5.2, 3.3, 0.7, 2.9]
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); scn.collection.objects.link(cam); scn.camera = cam
    cam.data.sensor_width = 36; cam.data.clip_start = 0.01; cam.data.clip_end = 200; cam.data.dof.use_dof = True; cam.rotation_mode = 'XYZ'
    L = {k: bpy.data.objects["L_" + k] for k in ("key", "warm", "back", "fill", "ship")}
    Lb = {k: o.data.energy for k, o in L.items()}
    rays = [o for o in bpy.data.objects if o.name.startswith("L_ray")]; glows = [o for o in bpy.data.objects if o.name.startswith("G_")]
    plank = bpy.data.objects["plankton"]; bubs = [o for o in bpy.data.objects if o.name.startswith("bubbles_")]
    prev_e = None; ncorr = 0
    for shot, (f0, f1) in SH.items():
        dur = (f1 - f0) / 24.0; frames = list(range(f0 - 2, f1 + 3)); RX = {}; RZ = {}; CO = {}
        for f in frames:
            sec = (f - f0) / 24.0; secc = min(max(sec, 0.0), dur)
            loc, rot, tilt = rig_state(shot, secc, dur)
            A.vec(rig, "location", f, loc); A.vec(rig, "rotation_euler", f, [math.radians(a) for a in rot])
            A.vec(rig, 'pose.bones["body"].rotation_euler', f, (math.radians(tilt), 0, 0))
            rigM = Matrix.Translation(loc) @ Euler([math.radians(a) for a in rot], 'XYZ').to_matrix().to_4x4()
            bodyM = body_rest @ Euler((math.radians(tilt), 0, 0), 'XYZ').to_matrix().to_4x4()
            br = 1 + 0.035 * math.sin(sec * 2 * math.pi / 2.4); br2 = 1 + 0.05 * math.sin(sec * 2 * math.pi / 2.4 - 0.9)
            A.vec(rig, 'pose.bones["mantle"].scale', f, (br, 1 + 0.012 * math.sin(sec * 2.6), br)); A.vec(rig, 'pose.bones["mantle_tip"].scale', f, (br2, 1.0, br2))
            A.vec(rig, 'pose.bones["mantle"].rotation_euler', f, (math.radians(2.0 * wob(sec, 5)), 0, math.radians(1.5 * wob(sec, 9))))
            for t in range(8):
                rx_l = []; rz_l = []
                for j in range(NB):
                    lag = 0.0 if j < 3 else (0.10 if j < 8 else 0.20 + 0.018 * (j - 8))
                    b, m, side, u, amp, spd = tent_params(shot, t, min(max(sec - lag, 0.0), dur), dur)
                    u = u + 0.05 * math.sin(sec * 2 * math.pi / 3.1 + ph[t])
                    env = 0.35 + 0.65 * min(1.0, j / 9.0)
                    rx = amp * env * math.sin(sec * spd * 2 * math.pi / 2.6 - 0.5 * j + ph[t]); rz = 1.1 * env * math.sin(sec * spd * 2 * math.pi / 3.7 - 0.4 * j + ph[t] * 1.7)
                    if j < 3: rx += b * wbase[j]; rz += side * wbase[j]
                    elif j < 8: rx += m / 5.0
                    else: rx -= u * bend[t, j]
                    rx_l.append(rx); rz_l.append(rz)
                RX[f, t] = rx_l; RZ[f, t] = rz_l
                CO[f, t] = settle(ground, rigM, bodyM, rel[t], blen[t], rad[t], rx_l, rz_l)
            cs = ctrl_state(shot, secc, dur)
            for k in ("glow", "ignite", "pupil", "eyeglow"): A.key(ctrl, '["%s"]' % k, 0, f, cs[k])
            for tag in ("R", "L"):
                A.vec(rig, 'pose.bones["lid_up_%s"].rotation_euler' % tag, f, (math.radians(34 * (1 - cs["lid"])), 0, 0))
                A.vec(rig, 'pose.bones["lid_lo_%s"].rotation_euler' % tag, f, (math.radians(-33 * (1 - cs["lid"])), 0, 0))
            # camera with handheld drift, kept above the sand
            p, tg, lens, fst, foc = camera_state(shot, secc, dur, eye_c, eye_d)
            hs = 0.004 if shot == 2 else (0.012 if shot < 5 else 0.012 + 0.03 * ss(0.5, 0.9, secc / dur))
            p = p + Vector((wob(sec, 1), wob(sec, 2), wob(sec, 3))) * hs; tg = tg + Vector((wob(sec, 4), wob(sec, 6), wob(sec, 7))) * hs * 0.8
            p.z = max(p.z, ground(p.x, p.y) + 0.09)
            q = (tg - p).to_track_quat('-Z', 'Y') @ Quaternion((0, 0, 1), math.radians(CAM_ROLL.get(shot, 0.0)))        # dutch tilt
            e = q.to_euler('XYZ') if prev_e is None else q.to_euler('XYZ', prev_e); prev_e = e
            A.vec(cam, "location", f, p); A.vec(cam, "rotation_euler", f, e)
            A.key(cam.data, "lens", 0, f, lens); A.key(cam.data, "dof.aperture_fstop", 0, f, fst); A.key(cam.data, "dof.focus_distance", 0, f, foc if foc else (tg - p).length)
            # lights
            lm = LIGHT_MULT[shot]
            for k, o in L.items():
                m_ = lm[k] * (lerp(0.2, 1.0, ss(0.3, 0.9, secc / dur)) if shot == 1 else 1.0); A.key(o.data, "energy", 0, f, Lb[k] * m_)
            dark = lerp(0.30, 1.0, ss(0.25, 0.9, secc / dur)) if shot == 1 else 1.0                       # shot 1 opens in darkness
            for o in rays: A.key(o.data, "energy", 0, f, o["base"] * lm["rays"] * dark * (0.78 + 0.22 * math.sin(f / 24 * 1.3 + o["ph"])))
            for o in glows: A.key(o.data, "energy", 0, f, o["base"] * GLOW_MULT[shot] * cs["glow"] * heartbeat(f, o["wave"], cs["ignite"]))
            A.vec(plank, "location", f, (0.04 * sec + 0.3 * shot, 0.02 * sec, 0.035 * sec + 0.07 * shot))
            for o in bubs: A.vec(o, "location", f, (0.03 * math.sin(sec * 1.3 + o["rise"] * 9), 0.0, o["rise"] * sec - 1.2 + 0.4 * shot))
        # ground corrections: smooth in time (no pops), then key the arms
        for t in range(8):
            C = np.array([CO[f, t] for f in frames]); ncorr += int((C > 0.5).sum())
            ker = np.array([1, 2, 3, 4, 3, 2, 1], float); ker /= ker.sum()
            Cp = np.pad(C, ((3, 3), (0, 0)), mode='edge'); Cs = np.stack([np.convolve(Cp[:, j], ker, mode='valid') for j in range(NB)], 1)
            Cs = np.maximum(Cs, C * 0.85)
            for i, f in enumerate(frames):
                for j in range(NB):
                    A.vec(rig, 'pose.bones["T%d_%02d"].rotation_euler' % (t, j), f, (math.radians(RX[f, t][j] + Cs[i, j]), 0.0, math.radians(RZ[f, t][j])))
    print("ANIM ground corrections (bone-frames):", ncorr)
    build_fx(A, ground)
    A.flush()
    scn.frame_start = 1; scn.frame_end = 496

# ------------------------------------------------------------------ sand: grain bursts + dust clouds
def az(deg, r): return (math.sin(math.radians(deg)) * r, -math.cos(math.radians(deg)) * r)
#        shot, start (fraction of the shot), centre xy, spread, height, push, grains
BURSTS = [(4, 0.10, az(17, 1.05), 0.55, 0.55, (0, -0.10, 0), 6000), (4, 0.13, az(-17, 1.10), 0.55, 0.50, (0, -0.10, 0), 6000),
          (4, 0.16, az(52, 1.10), 0.50, 0.45, (0.10, 0, 0), 5000), (4, 0.18, az(-52, 1.10), 0.50, 0.45, (-0.10, 0, 0), 5000),
          (4, 0.08, (0.0, 0.0), 0.80, 0.40, (0, 0, 0), 6000),
          (5, 0.17, (0.0, 0.10), 1.50, 1.50, (0, -0.50, 0), 16000), (5, 0.34, (0.30, -0.65), 1.20, 1.40, (0, -0.60, 0), 12000),
          (5, 0.46, (-0.35, -1.05), 1.20, 1.50, (0, -0.60, 0), 12000), (5, 0.58, (0.20, -1.45), 1.30, 1.60, (0, -0.50, 0.10), 14000),
          (5, 0.68, (-0.25, -1.75), 1.30, 1.70, (0, -0.45, 0.15), 14000), (5, 0.76, (0.35, -1.95), 1.20, 1.70, (0, -0.30, 0.20), 12000)]
def build_fx(A, ground):
    c = kscene.coll("fx")
    for i, (shot, x0, cxy, spread, height, push, n) in enumerate(BURSTS):
        big = shot == 5                                  # the lunge: coarser clumps (sub-pixel grains vanish on the 20 mm lens) and thicker clouds
        o = kscene.burst(c, "burst_%d" % i, cxy, spread, height, n=n, seed=40 + i, push=push, size=2.3 if big else 1.0); kb = o.data.shape_keys
        d = kscene.dust(c, "dust_%d" % i); gz = ground(*cxy); dnt = d.data.materials[0].node_tree
        for sh, (f0, f1) in SH.items():
            dur = (f1 - f0) / 24.0
            for f in range(f0 - 2, f1 + 3):
                sec = (f - f0) / 24.0; tt = sec - x0 * dur if sh == shot else -1.0
                thr = 0.0 if tt <= 0 else 1 - math.exp(-tt / 0.42) + 0.06 * tt; fal = 0.0 if tt <= 0 else ss(0.5, 3.5, tt) * 0.9
                A.key(kb, 'key_blocks["throw"].value', 0, f, thr); A.key(kb, 'key_blocks["fall"].value', 0, f, fal)
                gr = 0.0 if tt <= 0 else 1 - math.exp(-tt / 0.6)
                A.vec(d, "location", f, (cxy[0] + push[0] * gr, cxy[1] + push[1] * gr, gz + 0.05 + 0.30 * height * gr + 0.04 * max(tt, 0)))
                sc = spread * (0.25 + 1.05 * gr) + 0.05 * max(tt, 0); A.vec(d, "scale", f, (sc, sc, 0.25 * spread + 0.62 * height * gr))
                A.key(dnt, 'nodes["den"].outputs[0].default_value', 0, f, 0.0 if tt <= 0 else (1.9 if big else 1.0) * ss(0.0, 0.12, tt) * (1 - 0.55 * ss(0.4, 3.0, tt)))
