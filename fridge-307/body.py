"""One cat, one skin: head, neck, chest, shoulders, both front legs, belly and hind part are a single surface grown from one distance field and carried by one skeleton.
The reaching paw is the approved one from paw.py; the holding paw is its mirror image. Everything is modelled in the space of the reaching paw, motion comes from motion.py."""
import bpy, bmesh, math, os
import numpy as np
from mathutils import Vector, Matrix, Quaternion
import setup, motion as m, paw
from paw import smin, capsule, ellipsoid, V, step, unit, attr
IN, OUT = 58, 223                                                                       # outside these frames there is no cat in the kitchen
np3 = lambda M: (np.array(M.to_3x3(), np.float32), np.array(M.to_translation(), np.float32))
def into(P, M): R, t = np3(M); return (P - t) @ R                                         # world to local for a matrix without scale
C3 = lambda *a: np.array(a, np.float32)

# ---------------------------------------------------------------- rest pose, in paw space
TR = Matrix.Translation(m.SHOULDER) @ Matrix.Rotation(math.radians(50), 4, "X") @ Matrix.Translation((-m.HALF, 0, 0))      # torso axes -> paw space
SL = Vector((-m.HALF, 0, 0)); EL = SL + Vector((-.20, -.14, -.97)).normalized() * m.HUMERUS; PLT = Matrix.Translation(EL - m.ELBOW); PL = TR @ PLT      # holding leg: upper arm hangs down, forearm points forward
HT = Matrix.Translation(m.HEAD_C) @ m.HEAD_R0; HR = TR @ HT                               # head
sn, cs = math.sin(m.SPINE), math.cos(m.SPINE); SP = C3(0, -sn, -cs); AXES = np.array([[1, 0, 0], [0, cs, sn], [0, -sn, cs]], np.float32)      # columns: right, belly side, along the spine
EYE, EYE_R = (0.0185, -0.0386, 0.0050), 0.0104
PROF_R = np.array([m.pchip(float(s) * 1000, [(-20, -6.0), (-13, 0.0), (-9, 6.5), (-4, 10.6), (2, 13.4), (18, 13.8), (45, 14.6), (80, 17.2), (120, 21.0), (165, 23.8), (240, 26.0), (315, 28)]) for s in paw.PROF_S], np.float32) * .001

def limb_d(P, cut, pads=True):
    """the leg of paw.py, ended with a round joint at distance cut from the wrist. Same paw, same toes"""
    W, AX = paw.W, paw.AX; q = P - W; s = q @ AX; perp = q - s[:, None] * AX; sc = np.minimum(s, cut); r = np.interp(sc, paw.PROF_S, PROF_R); wide = np.interp(sc, [0, 0.10, 0.165, 0.30], [1.06, 1.0, 0.95, 0.98]); up = perp @ paw.UPV
    d = (np.sqrt((perp[:, 0] / wide) ** 2 + (up * np.where(up > 0, 1.0, 1.04)) ** 2 + np.maximum(s - cut, 0) ** 2) - r) * .97
    k = s < .07
    if k.any():
        Q = P[k]; met = capsule(Q, W + V(0, 2, 0), V(0, 0.5, 5.4), 0.0106, 0.0088, 1.24); met = smin(met, capsule(Q, V(-8.4, -3, 4.6), V(8.6, -4.2, 4.4), 0.0078, 0.0078), 0.006); car = ellipsoid(Q, W + V(0, 1, -0.4), V(14.6, 17.0, 12.0))
        a = smin(d[k], ellipsoid(Q, W + AX * 0.012 + V(2.5, 0, -9.5), V(5.5, 8, 4.0)), 0.006); e = smin(smin(met, car, 0.004), a, 0.004); e = smin(e, capsule(Q, paw.DEW_A, paw.DEW_B, 0.0042, 0.0036), 0.0035); toes = None
        for n in ("II", "III", "IV", "V"): t = paw.toe_d(Q, n); toes = t if toes is None else smin(toes, t, 0.0018 if n == "IV" else 0.0007)
        web = smin(capsule(Q, V(-10.0, 3.6, 1.2), V(10.2, 2.4, 1.0), 0.0066, 0.0066), capsule(Q, V(-4.6, 8.4, 1.6), V(4.8, 8.0, 1.5), 0.0066, 0.0066), 0.004); e = smin(e, smin(toes, web, 0.0050), 0.0050); d[k] = smin(e, paw.pads_d(Q), 0.0012) if pads else e
    return d
def flip(P): return P * C3(-1, 1, 1)
def head_d(P):
    """head space: face along -Y. Skull, cheeks, muzzle, chin, bridge of the nose, ears, sockets"""
    d = ellipsoid(P, V(0, 0, 0), V(43, 47, 37)); X = np.stack([np.abs(P[:, 0]), P[:, 1], P[:, 2]], 1)
    d = smin(d, ellipsoid(X, V(29, -14, -15), V(21, 23, 21)), .012); d = smin(d, ellipsoid(X, V(8.6, -42, -16.5), V(13.5, 12.5, 11.5)), .010); d = smin(d, ellipsoid(P, V(0, -37, -27), V(13, 13, 9)), .009); d = smin(d, capsule(P, V(0, -26, 9), V(0, -51, -8.0), .0135, .0078), .010)
    a, b = V(28, 4, 22), V(43, 7, 54); ax = b - a; ln = np.linalg.norm(ax); ax = ax / ln; q = X - a; t = np.clip(q @ ax / ln, 0, 1.02); sd = unit(V(1, .25, -.33)); sd = unit(sd - (sd @ ax) * ax); th = np.cross(ax, sd)
    w = .0235 * np.maximum(1 - t, 0) ** .66 + .0024; e = np.sqrt(((q @ sd) / w) ** 2 + ((q @ th) / (.0056 * (1 - t) + .0026)) ** 2 + (np.maximum(q @ ax - ln, 0) / .002) ** 2); d = smin(d, (e - 1) * .0040, .005)
    return np.maximum(d, -(np.linalg.norm(X - C3(*EYE), axis=1) - EYE_R))
def torso_d(Q):
    """torso space. One trunk from the withers to the hind feet, no legs in front"""
    X = np.stack([np.abs(Q[:, 0]), Q[:, 1], Q[:, 2]], 1); hip = SP * .315 + C3(.030, .008, -.012); knee, hock, foot = C3(.040, -.030, -.415), C3(.034, -.105, -.535), C3(.034, -.090, -.645)
    d = ellipsoid(Q, SP * .098 + C3(0, .006, 0), V(51, 69, 110), AXES); d = smin(d, ellipsoid(Q, SP * .160, V(56, 64, 80), AXES), .040); d = smin(d, ellipsoid(Q, SP * .235, V(56, 60, 100), AXES), .050); d = smin(d, ellipsoid(Q, SP * .312 + C3(0, .006, 0), V(56, 55, 72), AXES), .045)
    d = smin(d, ellipsoid(Q, V(0, 20, -30), V(42, 40, 58)), .032); d = smin(d, ellipsoid(Q, V(0, -24, 10), V(44, 43, 38)), .036); d = smin(d, ellipsoid(X, V(47, -10, -2), V(25, 39, 48)), .028)
    d = smin(d, capsule(X, hip, knee, .040, .026), .030); d = smin(d, capsule(X, knee, hock, .025, .013), .014); d = smin(d, capsule(X, hock, foot, .0125, .0125), .010); d = smin(d, capsule(X, foot, foot + V(0, 62, -6), .0135, .0125), .010)
    return smin(d, capsule(Q, SP * .35 + V(12, -22, 0), SP * .35 + V(85, -50, -190), .0135, .0095), .016)
NA, NB = C3(.002, -.004, .004), np.array(m.HEAD_C, np.float32) + C3(-.004, -.024, -.012)
def parts(P):
    """the pieces of the field; they are blended into one skin and also tell every point which bones it follows"""
    Q = into(P, TR); return dict(torso=torso_d(Q), neck=capsule(Q, NA, NB, .053, .048), head=head_d(into(P, HR)), arm=limb_d(P, m.FOREARM + m.HUMERUS), upper=capsule(Q, np.array(EL, np.float32), np.array(SL, np.float32), .0205, .0285), fore=limb_d(flip(into(P, PL)), m.FOREARM))
def field(P):
    D = parts(P); d = smin(smin(D["torso"], D["neck"], .034), D["head"], .018); d = smin(smin(d, D["arm"], .010), D["upper"], .010); return smin(d, D["fore"], .012)

# ---------------------------------------------------------------- skin
DRAFT = os.environ.get("DRAFT") == "1"                                                  # coarse skin for trying shapes
def axis(lo, hi, fine, h0=.0013 if DRAFT else .00065, h1=.0042 if DRAFT else .0022, grow=.045, K=4):
    """grid lines: 0.65 mm apart around the paws, up to 2.2 mm elsewhere, so that one surface can carry both the toes and the trunk"""
    x, out = lo, [lo]
    while x < hi or (len(out) - 1) % K: x += min(h1, h0 + grow * min(max(a - x, x - b, 0) for a, b in fine)); out.append(x)
    return np.array(out, np.float32)
def grow():
    import openvdb as vdb, hashlib, inspect; from concurrent.futures import ThreadPoolExecutor as Pool
    key = hashlib.md5(("".join(inspect.getsource(f) for f in (limb_d, head_d, torso_d, parts, field, axis, weights, paw.toe_d, paw.pads_d, paw.big_pad_d, paw.toe_pad_d)) + str([(n, {k: np.asarray(v).tolist() for k, v in t.items()}) for n, t in paw.TOE.items()]) + str(PROF_R.tolist()) + str((TR, PL, HR, NA.tolist(), NB.tolist(), m.NECK, DRAFT))).encode()).hexdigest()[:12]
    fn = os.path.join(setup.ROOT, "out", "cache", f"body_{key}.npz")
    if os.path.exists(fn): z = np.load(fn); return z["p"], z["q"], {n: z["w_" + n] for n in z["names"].tolist()}
    box = np.array([[x, y, z] for x in (-.024, .024) for y in (-.052, .033) for z in (-.013, .038)], np.float32); R, t = np3(PL); bl = box @ R.T + t; fine = [[(box[:, i].min(), box[:, i].max()), (bl[:, i].min(), bl[:, i].max())] for i in range(3)]
    corner = np.array([(TR @ Vector(c))[:] for c in ((-.13, -.30, -.70), (.12, .14, .19), (-.13, .20, -.70), (.12, -.30, .19))]); lo = np.minimum(corner.min(0), bl.min(0) - .02); hi = np.maximum(np.maximum(corner.max(0), box.max(0) + .008), bl.max(0) + .01)
    ax = [axis(float(lo[i]), float(hi[i]), fine[i]) for i in range(3)]; n = [len(a) for a in ax]; K = 4; co = [a[::K] for a in ax]; print("grid", n, flush=True)
    pool = Pool(4); C = np.concatenate(list(pool.map(lambda x: field(np.stack(np.meshgrid(x, co[1], co[2], indexing="ij"), -1).reshape(-1, 3)), np.array_split(co[0], max(1, len(co[0]) // 6))))).reshape([len(c) for c in co]).astype(np.float32)
    vol = np.clip(C.repeat(K, 0).repeat(K, 1).repeat(K, 2)[:n[0], :n[1], :n[2]], -.02, .02); sp_ = [np.gradient(a) for a in ax]; H = np.maximum(np.maximum(sp_[0][:, None, None], sp_[1][None, :, None]), sp_[2][None, None, :]); idx = np.argwhere(np.abs(vol) < H * K * 1.7); print("points", len(idx), flush=True)
    part = [idx[a:a + 150000] for a in range(0, len(idx), 150000)]
    for i, d in zip(part, pool.map(lambda i: field(np.stack([ax[k][i[:, k]] for k in range(3)], 1)), part)): vol[i[:, 0], i[:, 1], i[:, 2]] = d
    pool.shutdown()
    g = vdb.FloatGrid(.02); g.copyFromArray(vol.astype(np.float32)); p, q = g.convertToQuads(isovalue=0.0); p = np.stack([np.interp(p[:, i], np.arange(n[i]), ax[i]) for i in range(3)], 1).astype(np.float32); q = q[:, ::-1].astype(np.int32)
    p, q = largest(p, q); w = weights(p, q); os.makedirs(os.path.dirname(fn), exist_ok=True); np.savez(fn, p=p, q=q, names=np.array(list(w)), **{"w_" + k: v for k, v in w.items()}); return p, q, w
def largest(p, q):
    """proof that it is one surface: keeps the biggest connected piece and says how many there were"""
    lab = np.arange(len(p)); e = np.concatenate([q[:, [0, 1]], q[:, [1, 2]], q[:, [2, 3]], q[:, [3, 0]]])
    while True:
        new = lab.copy(); np.minimum.at(new, e[:, 0], lab[e[:, 1]]); np.minimum.at(new, e[:, 1], lab[e[:, 0]]); new = new[new]
        if (new == lab).all(): break
        lab = new
    u, c = np.unique(lab, return_counts=True); print(f"skin: {len(p)} points, {len(u)} connected piece(s), sizes {sorted(c.tolist())[-4:]}", flush=True); keep = lab == u[c.argmax()]; re = np.cumsum(keep) - 1; return p[keep], re[q[keep[q[:, 0]]]].astype(np.int32)

def weights(p, q):
    """which bones a point follows. Every joint is a soft transition; nothing is a separate part"""
    D = parts(p); Q = into(p, TR); names = ("torso", "neck", "head", "arm", "upper", "fore"); M = np.stack([D[n] for n in names]); g = np.exp(-(M - M.min(0)) / .0065); g[4] *= 1.0; g /= g.sum(0); G = dict(zip(names, g)); w = {}
    u = Q @ SP; hip = step(.15, .30, u); out = lambda sgn: step(.056, .018, np.linalg.norm((Q - C3(sgn * m.HALF, -.010, .008)) * C3(1, .85, .8), axis=1)); nd = NB - NA; v = ((Q - NA) @ nd) / (nd @ nd); up = step(.05, .75, v)
    front = step(-.02, .035, Q @ C3(0, cs, -sn) - (SP * .1) @ C3(0, cs, -sn)) * step(.0, .05, u) * step(.21, .13, u)                                   # breast and ribs: they breathe
    sR, sL = out(1), out(-1); t = G["torso"]; w["hips"] = t * hip; t = t * (1 - hip); w["scap"], w["scap_L"] = t * sR, t * sL; t = t * (1 - sR - sL).clip(0, 1); w["ribs"] = t * front; w["chest"] = t * (1 - front)
    w["neck"] = G["neck"] * up; w["chest"] += G["neck"] * (1 - up); hd = step(.55, 1.15, v); w["head"] = G["head"] * hd; w["neck"] += G["head"] * (1 - hd)
    for tag, P, arm, hum in (("", p, G["arm"], None), ("_L", flip(into(p, PL)), G["fore"], G["upper"])):
        s = (P - paw.W) @ paw.AX; wr = step(-.011, .013, s); el = step(m.FOREARM - .026, m.FOREARM + .026, s); tw = paw.toe_weights(P); wr = wr * (1 - .8 * step(.003, 0, capsule(P, paw.DEW_A, paw.DEW_B, .0045, .004))); ts = sum(tw.values())
        if hum is None: a = step(m.FOREARM + m.HUMERUS + .005, m.FOREARM + m.HUMERUS - .055, s); w["shoulder"] = arm * el * a; w["scap"] += arm * el * (1 - a)
        else:
            a = step(-.005, .055, np.linalg.norm(Q - C3(*SL), axis=1)); w["shoulder_L"] = hum * a + arm * el; w["scap_L"] += hum * (1 - a)
        w["elbow" + tag] = arm * wr * (1 - el); w["wrist" + tag] = arm * (1 - wr) * (1 - ts)
        for k, x in tw.items(): w["toe_" + k + tag] = arm * (1 - wr) * x
    hand = [np.where(((P - paw.W) @ paw.AX < .09) & (G[n] > .9), 1.0, 0.0) for P, n in ((p, "arm"), (flip(into(p, PL)), "fore"))]; pin = np.maximum(*hand)[:, None]                         # the paws keep their approved weights
    A = np.stack(list(w.values()), 1).astype(np.float32); A /= A.sum(1, keepdims=True); A0 = A.copy(); e = np.concatenate([q[:, [0, 1]], q[:, [1, 2]], q[:, [2, 3]], q[:, [3, 0]]]); big = [i for i, n in enumerate(w) if not n.startswith("toe_")]; deg = np.maximum(np.bincount(e[:, 0], minlength=len(p)) + np.bincount(e[:, 1], minlength=len(p)), 1)
    for it in range(70):
        for i in big: c = A[:, i]; A[:, i] = (np.bincount(e[:, 0], c[e[:, 1]], len(p)) + np.bincount(e[:, 1], c[e[:, 0]], len(p))) / deg * .8 + c * .2
        A = A * (1 - pin) + A0 * pin
    A[A < .012] = 0; A /= A.sum(1, keepdims=True); w = {n: A[:, i] for i, n in enumerate(w)}; w["hand_R"], w["hand_L"] = (h.astype(np.float32) for h in hand); return w

# ---------------------------------------------------------------- skeleton
def hinge(S, E, W): d = (W - S).normalized(); b = E - S; b = (b - b.dot(d) * d).normalized(); return b.cross(d).normalized()
def rest_left():
    S, E, W = TR @ SL, TR @ EL, PL @ m.WRIST; h = hinge(S, E, W); x = PL.to_3x3() @ Vector((1, 0, 0)); return m.bone_frame(S, E - S, h).inverted(), m.bone_frame(E, W - E, (h + x * .8).normalized()).inverted()
RH_L, RF_L = rest_left(); TRI, HRI, PLI = TR.inverted(), HR.inverted(), PL.inverted()
def bone_world(f):
    """for each bone: the matrix that carries the modelled cat to where this bone is at frame f"""
    p = m.pose(f); T = paw.bone_world(f); t = p["torso"]; T["chest"], T["hips"] = t @ TRI, p["hips"] @ TRI; T["head"] = m.head_matrix(f) @ HRI
    q0, q1 = T["chest"].to_quaternion(), T["head"].to_quaternion(); nk = q0.slerp(q1, .5).to_matrix().to_4x4(); piv = TR @ m.NECK; T["neck"] = Matrix.Translation(t @ m.NECK) @ nk @ Matrix.Translation(-piv)
    T["scap"] = Matrix.Translation(p["shoulder"] - t @ Vector((m.HALF, 0, 0))) @ T["chest"]; T["scap_L"] = Matrix.Translation(p["shoulder_L"] - t @ SL) @ T["chest"]
    br = math.sin(f * 2 * math.pi / 46); T["ribs"] = Matrix.Translation(t.to_3x3() @ (Vector((0, cs, -sn)) * .0016 * br + Vector((0, 0, .0005 * br)))) @ T["chest"]
    T["shoulder_L"], T["elbow_L"], T["wrist_L"] = p["humerus_L"] @ RH_L, p["forearm_L"] @ RF_L, p["paw_L"] @ PLI
    for n in m.TOES: T["toe_" + n + "_L"] = p["paw_L"] @ p["toes_L"][n] @ PLI
    return T
def build_rig(sc):
    arm = bpy.data.armatures.new("Cat"); rig = bpy.data.objects.new("Cat", arm); sc.collection.objects.link(rig); bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode="EDIT")
    def bone(n, a, b): e = arm.edit_bones.new(n); e.head, e.tail = Vector(a), Vector(b)
    v = lambda *c: TR @ Vector(c); sp = Vector(SP.tolist()); bone("chest", v(0, 0, 0), TR @ (sp * .16)); bone("hips", TR @ (sp * .18), TR @ (sp * .32)); bone("ribs", TR @ (sp * .05), TR @ (sp * .12)); bone("neck", TR @ m.NECK, TR @ (m.NECK + (m.HEAD_C - m.NECK) * .5)); bone("head", TR @ (m.NECK + (m.HEAD_C - m.NECK) * .5), HR @ Vector((0, -.03, 0)))
    bone("scap", v(m.HALF, -.03, .05), v(m.HALF, 0, 0)); bone("scap_L", v(-m.HALF, -.03, .05), v(-m.HALF, 0, 0)); bone("shoulder", m.SHOULDER, m.ELBOW); bone("elbow", m.ELBOW, m.WRIST); bone("wrist", m.WRIST, (0, .002, .004)); bone("shoulder_L", TR @ SL, TR @ EL); bone("elbow_L", TR @ EL, PL @ m.WRIST); bone("wrist_L", PL @ m.WRIST, PL @ Vector((0, .002, .004)))
    for n in paw.TOE: a, b = (Vector(paw.TOE[n][k].tolist()) for k in "kd"); bone("toe_" + n, a, b); bone("toe_" + n + "_L", PL @ m.mirror(a), PL @ m.mirror(b)); _, fw, c = paw.claw_frame(n); bone("claw_" + n, c, c + fw * .006)
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in rig.pose.bones: pb.rotation_mode = "QUATERNION"
    return rig
def animate(rig, frames, ride=()):
    """one key per frame, straight lines between them. ride: objects that sit on the head"""
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"; rest = {b.name: b.matrix_local.copy() for b in rig.data.bones}; inv = {k: v.inverted() for k, v in rest.items()}; last = {}
    def put(o, n, M, f):
        loc, q, _ = M.decompose()
        if n in last and last[n].dot(q) < 0: q.negate()
        last[n] = q.copy(); o.location, o.rotation_quaternion = loc, q; o.keyframe_insert("location", frame=f); o.keyframe_insert("rotation_quaternion", frame=f)
    for f in frames:
        T = bone_world(f); H = T["head"] @ HR
        for pb in rig.pose.bones: put(pb, pb.name, inv[pb.name] @ T[pb.name] @ rest[pb.name], f)
        for o, off in ride: put(o, o.name, H @ off, f)

# ---------------------------------------------------------------- build
def claws(sc, rig):
    cv, cf, cg, al = [], [], [], []; SEG, RN = 14, 12
    for k in paw.TOE:
        b, f, c = paw.claw_frame(k); up = np.array([0, 0, 1.0]); sd = np.cross(f, up); o0 = len(cv)
        for i in range(SEG + 1):
            t = i / SEG; th = -0.12 + t * paw.CLAW_L / paw.CLAW_R; rd = f * math.sin(th) + up * math.cos(th); w_ = .00068 * (1 - t) ** .80 + .00002; h_ = .00150 * (1 - t) ** .95 + .00002
            for j in range(RN): a = 2 * math.pi * j / RN; cv.append((c + rd * (paw.CLAW_R - .0006 * (1 - t) + h_ * math.sin(a)) + sd * w_ * math.cos(a)).tolist()); al.append(t); cg.append(k)
        for i in range(SEG):
            for j in range(RN): cf.append([o0 + i * RN + j, o0 + i * RN + (j + 1) % RN, o0 + (i + 1) * RN + (j + 1) % RN, o0 + (i + 1) * RN + j])
    me = bpy.data.meshes.new("Claws"); me.from_pydata(cv, [], cf); me.shade_smooth(); o = bpy.data.objects.new("Claws", me); sc.collection.objects.link(o); attr(me, "along", "FLOAT", "POINT", al); me.materials.append(paw.claw_material())
    for k in paw.TOE: o.vertex_groups.new(name="claw_" + k).add([i for i, x in enumerate(cg) if x == k], 1, "REPLACE")
    o.modifiers.new("Skeleton", "ARMATURE").object = rig; return o
SLIT, EYE_E, EYE_R0 = .19, .85, .26                                                        # half width of the pupil in eye radii; glow; roughness: a smaller mirror would flicker
BLINK = [(130, 1.0), (132, .45), (133.2, 0.0), (134.8, 0.0), (137, .6), (139, 1.0)]     # one blink between the two misses
def eye_material():
    """a cat's eye in lamp light: the iris throws the light back green gold, the pupil is a dark upright slit that slides over to where the cat looks. 'lid' closes it"""
    m = bpy.data.materials.new("eye"); m.use_nodes = True; N, K = m.node_tree.nodes, m.node_tree.links; b = N["Principled BSDF"]; tc = N.new("ShaderNodeTexCoord"); s = N.new("ShaderNodeSeparateXYZ"); K.new(tc.outputs["Object"], s.inputs[0])
    def ma(op, a, b_=None, c=None, cl=False):
        x = N.new("ShaderNodeMath"); x.operation = op; x.use_clamp = cl
        for i, v in enumerate((a, b_, c)):
            if v is None: continue
            if isinstance(v, (int, float)): x.inputs[i].default_value = v
            else: K.new(v, x.inputs[i])
        return x.outputs[0]
    val = {}
    for n in ("lid", "on", "px", "pz"): v = N.new("ShaderNodeValue"); v.name = v.label = n; val[n] = v.outputs[0]
    X, Z = ma("DIVIDE", s.outputs[0], EYE_R), ma("DIVIDE", s.outputs[2], EYE_R); oval = lambda cx, cz, w, h: ma("SQRT", ma("ADD", ma("POWER", ma("DIVIDE", ma("SUBTRACT", X, cx), w), 2), ma("POWER", ma("DIVIDE", ma("SUBTRACT", Z, cz), h), 2)))
    slit = ma("DIVIDE", ma("SUBTRACT", oval(val["px"], val["pz"], SLIT, .80), .80), .30, cl=True); iris = oval(ma("MULTIPLY", val["px"], .6), val["pz"], .98, .98); edge = ma("DIVIDE", ma("SUBTRACT", 1.0, iris), .16, cl=True)      # slit: 0 inside the pupil
    gap = ma("SUBTRACT", ma("MULTIPLY", val["lid"], ma("SUBTRACT", .92, ma("MULTIPLY", ma("MULTIPLY", X, X), .80))), ma("ABSOLUTE", ma("ADD", Z, .06))); op = ma("DIVIDE", gap, .10, cl=True); rim = ma("DIVIDE", ma("ADD", gap, .16), .10, cl=True)
    r = N.new("ShaderNodeValToRGB"); e = r.color_ramp.elements; e[0].color, e[1].color = (.60, .72, .16, 1), (.17, .40, .11, 1); K.new(iris, r.inputs[0]); lit = ma("MULTIPLY", ma("MULTIPLY", slit, edge), op); K.new(r.outputs[0], b.inputs["Emission Color"]); K.new(ma("MULTIPLY", ma("MULTIPLY", lit, ma("SUBTRACT", 1.15, ma("MULTIPLY", iris, .6))), ma("MULTIPLY", val["on"], EYE_E)), b.inputs["Emission Strength"])
    skin = N.new("ShaderNodeMix"); skin.data_type = "RGBA"; skin.inputs[6].default_value, skin.inputs[7].default_value = (.066, .063, .060, 1), (.008, .008, .008, 1); K.new(rim, skin.inputs[0])                                  # the lid is grey like the coat, with a dark rim
    mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.inputs[7].default_value = (.10, .13, .035, 1); K.new(lit, mx.inputs[0]); K.new(skin.outputs[2], mx.inputs[6]); K.new(mx.outputs[2], b.inputs["Base Color"]); K.new(ma("SUBTRACT", .7, ma("MULTIPLY", op, .7 - EYE_R0)), b.inputs["Roughness"]); return m
def pupils(f, M):
    """where the slits sit in the eyes, in eye radii: the head turns part of the way, the eyes do the rest"""
    d = (M.to_3x3().inverted() @ (m.gaze(f, 1.0, 1.0) - M @ Vector((0, EYE[1], EYE[2])))).normalized(); return max(-.34, min(.34, 3.3 * d.x)), max(-.16, min(.16, 1.2 * (d.z + .06)))
def animate_eyes(frames):
    N = bpy.data.materials["eye"].node_tree.nodes
    for f in frames:
        vals = (*pupils(f, m.head_matrix(f)), float(m.pchip(f, BLINK)), setup.lamp(f))
        for n, v in zip(("px", "pz", "lid", "on"), vals): N[n].outputs[0].default_value = v; N[n].outputs[0].keyframe_insert("default_value", frame=f)
def face(sc):
    """eyes, a small wet nose, whiskers. They sit on the head and move with it"""
    out = []
    def ball(name, r, mat, seg=32): bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg * 3 // 4, radius=1); [setattr(v, "co", Vector((v.co.x * r[0], v.co.y * r[1], v.co.z * r[2]))) for v in bm.verts]; me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.shade_smooth(); me.materials.append(mat); o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); return o
    em = eye_material(); nm = bpy.data.materials.new("nose"); nm.use_nodes = True; b = nm.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (.075, .040, .038, 1); b.inputs["Roughness"].default_value = .22
    for s in (-1, 1): out.append((ball(f"CatEye{s}", (EYE_R,) * 3, em), Matrix.Translation((s * EYE[0], EYE[1], EYE[2]))))
    out.append((ball("CatNose", (.0052, .0036, .0036), nm, 20), Matrix.Translation((0, -.0580, -.0074)) @ Matrix.Rotation(math.radians(-18), 4, "X"))); r = np.random.default_rng(11); cv = bpy.data.curves.new("Whiskers", "CURVE"); cv.dimensions = "3D"; cv.bevel_depth = .00016; cv.bevel_resolution = 1; cv.use_fill_caps = False
    for s in (-1, 1):
        for row in range(3):
            for i in range(4):
                a = Vector((s * (.0095 + .0022 * i), -.0555 + .0032 * i, -.0135 - .0030 * row)); ln = .036 + .016 * r.random() + .004 * i; dr = Vector((s * (1.0 + .1 * i), -.38 + .16 * i, .10 - .16 * row + .10 * (r.random() - .5))).normalized(); sp = cv.splines.new("POLY"); sp.points.add(6)
                for k in range(7): u = k / 6; q = a + dr * ln * u + Vector((0, .010 * u * u, -.011 * u * u)); sp.points[k].co = (*q, 1); sp.points[k].radius = 1 - .8 * u
    wm = bpy.data.materials.new("whisker"); wm.use_nodes = True; b = wm.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (.62, .60, .56, 1); b.inputs["Roughness"].default_value = .4; cv.materials.append(wm); o = bpy.data.objects.new("Whiskers", cv); sc.collection.objects.link(o); out.append((o, Matrix.Identity(4)))
    for o, _ in out: o.rotation_mode = "QUATERNION"
    return out
def lift(p, q, w, nr, coat):
    """offsets that make the bare skin as thick as the furry cat: long coat on trunk and shoulder, short on the leg, almost none on toes, ears and around the eyes.
    The offsets are smoothed along the skin, so the two walls of a fold move out of it together instead of crossing"""
    X = into(p, HR); eye = np.linalg.norm(np.stack([np.abs(X[:, 0]), X[:, 1], X[:, 2]], 1) - C3(*EYE), axis=1); ear = step(.026, .040, X[:, 2]) * w["head"]; amp = 1 - .55 * w["head"]
    for tag, P in (("", p), ("_L", into(p, PL))):
        on = sum(x for k, x in w.items() if k in ("elbow" + tag, "shoulder" + tag, "wrist" + tag) or (k.startswith("toe_") and k.endswith("_L") == bool(tag))); s = (P - paw.W) @ paw.AX; up = nr if not tag else nr @ np3(PL)[0]; back = np.clip(up[:, 2], 0, 1) * step(-.052, -.030, s) * step(.012, -.004, s) * .34
        amp = amp * (1 - on) + on * np.maximum(np.interp(s, [-.01, .05, .15, .25], [.10, .34, .60, 1.0]), back)
    D = nr * (coat * amp * (1 - .8 * ear) * step(.012, .024, eye))[:, None]; e = np.concatenate([q[:, [0, 1]], q[:, [1, 2]], q[:, [2, 3]], q[:, [3, 0]]]); deg = np.maximum(np.bincount(e[:, 0], minlength=len(p)) + np.bincount(e[:, 1], minlength=len(p)), 1)
    for _ in range(24): D = np.stack([(np.bincount(e[:, 0], D[e[:, 1], i], len(p)) + np.bincount(e[:, 1], D[e[:, 0], i], len(p))) / deg * .7 + D[:, i] * .3 for i in range(3)], 1)
    return D
def build(sc, contact, frames, coat=0.0):
    """returns the skeleton, the skin, the claws and the things on the face"""
    p, q, w = grow(); me = bpy.data.meshes.new("CatSkin"); me.vertices.add(len(p)); me.vertices.foreach_set("co", p.ravel()); me.loops.add(q.size); me.loops.foreach_set("vertex_index", q.ravel()); me.polygons.add(len(q)); me.polygons.foreach_set("loop_start", np.arange(0, q.size, 4, dtype=np.int32)); me.update(calc_edges=True); me.shade_smooth(); hand = np.maximum(w["hand_R"], w["hand_L"])
    if coat: nr = np.empty(len(p) * 3, np.float32); me.vertices.foreach_get("normal", nr); me.vertices.foreach_set("co", (p + lift(p, q, w, nr.reshape(-1, 3), coat)).astype(np.float32).ravel())
    skin = bpy.data.objects.new("CatSkin", me); sc.collection.objects.link(skin); rig = build_rig(sc); attr(me, "touch", "FLOAT", "POINT", np.maximum(w["hand_R"], w["hand_L"]))
    for k, x in w.items():
        if k.startswith("hand_"): attr(me, k, "FLOAT", "POINT", x); continue
        vg = skin.vertex_groups.new(name=k); x = np.round(x, 2)
        for val in np.unique(x[x > 0]): vg.add(np.nonzero(x == val)[0].tolist(), float(val), "REPLACE")
    am = skin.modifiers.new("Skeleton", "ARMATURE"); am.object = rig; am.use_deform_preserve_volume = True; vg = skin.vertex_groups.new(name="_soft"); vg.add(np.nonzero(hand < .5)[0].tolist(), 1.0, "REPLACE"); cs_ = skin.modifiers.new("Folds", "CORRECTIVE_SMOOTH"); cs_.iterations = 12; cs_.factor = .5; cs_.smooth_type = "LENGTH_WEIGHTED"; cs_.vertex_group = "_soft"      # skin slides instead of folding into itself at armpit and elbow
    skin.modifiers.new("Contact", "NODES").node_group = paw.contact_tree("skin", contact, "touch")
    cl = claws(sc, rig); fc = face(sc); animate(rig, frames, fc); animate_eyes(frames); return rig, skin, cl, [o for o, _ in fc]
