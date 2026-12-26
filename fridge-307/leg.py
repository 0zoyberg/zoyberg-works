"""The low cat's forelegs (made from paw.py, the leg of the first film): one skin grown from an anatomical distance field, a real skeleton, claws, pads and hair curves.
build() makes everything in the current scene, animate(a, b) keys the skeleton from motion.pose()."""
import bpy, math, os, sys, time
import numpy as np
from mathutils import Vector, Matrix
import setup, motion, layout as L

RNG = np.random.default_rng(307)
MMV = 0.001
def V(*a): return np.array(a, dtype=np.float32) * MMV

# ---------------------------------------------------------------- distance field helpers (all in paw space, metres)
def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1); return b + (a - b) * h - k * h * (1 - h)
def capsule(P, a, b, ra, rb, sx=1.0):
    """rounded cone, optionally widened along X"""
    a, b = np.asarray(a, np.float32), np.asarray(b, np.float32); ba = b - a; pa = P - a
    t = np.clip((pa @ ba) / (ba @ ba), 0, 1); q = pa - t[:, None] * ba
    if sx != 1.0: q = q * np.array([1 / sx, 1, 1], np.float32)
    return np.sqrt((q * q).sum(1)) - (ra + (rb - ra) * t)
def ellipsoid(P, c, r, rot=None):
    q = P - np.asarray(c, np.float32)
    if rot is not None: q = q @ np.asarray(rot, np.float32)
    r = np.asarray(r, np.float32); k0 = np.sqrt(((q / r) ** 2).sum(1)); k1 = np.sqrt(((q / (r * r)) ** 2).sum(1))
    return k0 * (k0 - 1) / np.maximum(k1, 1e-9)

W, E, S = (np.array(v, np.float32) for v in (motion.WRIST, motion.ELBOW, motion.SHOULDER))
AX = (E - W) / np.linalg.norm(E - W)                     # wrist -> elbow
#        knuckle, middle joint (the visible bump), end joint, tip bulb; radii. Short round toes that sit together: a compact oval, not fingers
TOE = {
    "II":  dict(k=V(-6.2, -1.6, 3.0), m=V(-8.1, 4.4, 2.5),  d=V(-8.8, 8.6, -3.9),   r=(5.3, 5.4, 4.95), out=-0.12),
    "III": dict(k=V(-3.0, 1.0, 5.2),  m=V(-3.5, 8.0, 4.2),  d=V(-3.8, 13.4, -3.6),  r=(5.7, 5.8, 5.20), out=-0.04),
    "IV":  dict(k=V(3.1, 0.8, 5.2),   m=V(3.7, 7.6, 4.1),   d=V(4.0, 12.9, -3.7),   r=(5.7, 5.8, 5.20), out=0.04),
    "V":   dict(k=V(6.3, -2.4, 2.8),  m=V(8.4, 3.5, 2.3),   d=V(9.2, 7.5, -4.0),    r=(5.2, 5.3, 4.85), out=0.13),
}
def toe_d(P, n):
    t = TOE[n]; r = [x * MMV for x in t["r"]]
    a = capsule(P, t["k"], t["m"], r[0], r[1]); b = capsule(P, t["m"], t["d"], r[1], r[2])
    return smin(a, b, 0.005)
def toe_pad_c(n):
    d = TOE[n]["d"]; return np.array([d[0], d[1] - 0.0030, motion.SOLE + 0.0038], np.float32)
def toe_pad_d(P, n):
    c, s = math.cos(-TOE[n]["out"]), math.sin(-TOE[n]["out"]); R = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
    return ellipsoid(P, toe_pad_c(n), V(3.4, 4.4, 3.8), R)
def big_pad_d(P):
    """the three-lobed metacarpal pad"""
    z = motion.SOLE
    a = ellipsoid(P, (0, -.0008, z + 0.0050), V(6.4, 5.4, 5.0)); b = ellipsoid(P, (-0.0054, -0.0050, z + 0.0049), V(4.4, 5.2, 4.9)); c = ellipsoid(P, (0.0056, -0.0054, z + 0.0049), V(4.4, 5.2, 4.9))
    return smin(smin(a, b, 0.0022), c, 0.0022)
def pads_d(P):
    d = big_pad_d(P)
    for n in TOE: d = np.minimum(d, toe_pad_d(P, n))
    return np.minimum(d, ellipsoid(P, V(4.5, -38.0, 7.5), V(3.0, 3.8, 3.0)))
UPV = np.cross(AX, np.array([1, 0, 0], np.float32)); UPV = UPV if UPV[2] > 0 else -UPV
DEW_A, DEW_B = V(-9.6, -26, 13.0), V(-12.6, -18.5, 9.5)
#  the leg as one smooth sweep: centre line and half sizes across and up, from the elbow down into the paw. No ball at the wrist, no ring where paw and leg meet
CL = [(E + AX * .150, .0330, .0370), (E + AX * .075, .0260, .0290), (E + AX * .030, .0200, .0218), (E, .0177, .0190), (W + AX * .118, .0162, .0174), (W + AX * .060, .0143, .0146), (W + AX * .025, .0134, .0132), (W + AX * .004, .0132, .0123), (V(0, -24, 14.6), .0136, .0111), (V(0, -12, 8.2), .0142, .0099), (V(0, -2, 4.4), .0136, .0084)]
def _fine(n=7):
    """the table above as many short steps along a smooth curve"""
    k = len(CL); A = np.array([(*np.asarray(c, float), w, h) for c, w, h in CL]); out = []
    for i in range(k - 1):
        a, b, c, d = A[max(i - 1, 0)], A[i], A[i + 1], A[min(i + 2, k - 1)]; L1, L2, L3 = (max(np.linalg.norm((y - x)[:3]), 1e-6) for x, y in ((a, b), (b, c), (c, d))); m1 = (c - a) / (L1 + L2) * L2 if i else c - b; m2 = (d - b) / (L2 + L3) * L2 if i < k - 2 else c - b
        for j in range(n): t = j / n; out.append((2 * t ** 3 - 3 * t ** 2 + 1) * b + (t ** 3 - 2 * t ** 2 + t) * m1 + (3 * t ** 2 - 2 * t ** 3) * c + (t ** 3 - t ** 2) * m2)
    return np.array(out + [A[-1]], np.float32)
CF = _fine()
def leg_d(P):
    d = np.full(len(P), 9.0, np.float32)
    for A, B in zip(CF, CF[1:]):
        a, b = A[:3], B[:3]; ba = b - a; L2 = float(ba @ ba); pa = P - a; t = np.clip(pa @ ba / L2, 0, 1); q = pa - t[:, None] * ba; w, h = A[3] + (B[3] - A[3]) * t, A[4] + (B[4] - A[4]) * t
        x = q[:, 0]; r = np.sqrt(np.maximum((q * q).sum(1) - x * x, 0)); e = np.sqrt((x / w) ** 2 + (r / h) ** 2); d = np.minimum(d, (e - 1) * np.minimum(w, h))
    return d
WEB = 1.0
SHIFT = {"II": V(-4.6, -.6, 0), "III": V(-1.5, .4, 0), "IV": V(1.5, .4, 0), "V": V(4.6, -.6, 0)}      # how far the toe tips move apart when the paw opens for the hook
def spread_key(p):
    """the open paw as a shape of its own: toes apart with real gaps between them, not the closed paw pulled wide"""
    global WEB; tw = toe_weights(p); q = p.copy(); old = {n: dict(t) for n, t in TOE.items()}
    for n, t in TOE.items():
        ax = t["d"] - t["k"]; u = np.clip(((p - t["k"]) @ ax) / (ax @ ax), -.3, 1.1)[:, None]; q = q + tw[n][:, None] * SHIFT[n] * (.35 + .65 * np.clip(u, 0, 1.1))
    try:
        for n, t in TOE.items(): t["k"] = old[n]["k"] + SHIFT[n] * .35; t["m"] = old[n]["m"] + SHIFT[n] * .72; t["d"] = old[n]["d"] + SHIFT[n]
        WEB = .80; near = (p[:, 1] > -.022) & (np.abs(q - p).sum(1) >= 0); x = q[near]
        for _ in range(7): x = x - np.clip(field(x), -.0012, .0012)[:, None] * grad(x, e=.0003) * .9
    finally:
        WEB = 1.0
        for n in TOE: TOE[n].update(old[n])
    k = step(-.020, -.010, p[near][:, 1])[:, None]; q[near] = q[near] * (1 - k) + x * k; return q - p
def field(P, pads=True):
    """skin of the whole leg; fur adds 1.5 to 3 mm on top"""
    d = leg_d(P); q = P - W; d = smin(d, ellipsoid(P, E + UPV * .0175 + AX * .005, V(6.5, 12, 8.5)), .010); d = smin(d, ellipsoid(P, W + AX * 0.012 + V(2.5, 0, -8.5), V(5, 8, 3.6)), 0.006); d = smin(d, capsule(P, DEW_A, DEW_B, 0.0036, 0.0030), 0.0040)
    toes = None
    for n in ("II", "III", "IV", "V"):
        t = toe_d(P, n); toes = t if toes is None else smin(toes, t, 0.0010)
    web = smin(smin(capsule(P, V(-7.8, 2.4, 2.0), V(8.0, 1.4, 1.8), .0070 * WEB, .0070 * WEB), capsule(P, V(-4.6, 6.6, 2.5), V(4.8, 6.2, 2.4), .0071 * WEB, .0071 * WEB), .004), capsule(P, V(-3.4, 9.4 * WEB, .8), V(3.6, 9.0 * WEB, .7), .0063 * WEB, .0063 * WEB), .004); toes = smin(toes, web, .0035)      # only their front third stands free
    d = smin(d, toes, .0060); return smin(d, pads_d(P), 0.0012) if pads else d

def grow(h=0.00065):
    """distance field -> quads, with the volume tools inside Blender. A coarse pass finds the skin, the fine pass works only there. Cached."""
    import openvdb as vdb, hashlib, inspect
    key = hashlib.md5((inspect.getsource(field) + str([(n, {k: np.asarray(v).tolist() for k, v in t.items()}) for n, t in TOE.items()]) + inspect.getsource(pads_d) + inspect.getsource(big_pad_d)
                       + inspect.getsource(toe_pad_d) + inspect.getsource(toe_d) + inspect.getsource(leg_d) + str(CL) + str(W) + str(S) + str(motion.SOLE) + str(h)).encode()).hexdigest()[:12]
    fn = os.path.join(setup.ROOT, "out", "cache", f"legL_{key}.npz")
    if os.path.exists(fn): z = np.load(fn); return z["p"], z["q"]
    lo = np.array([-0.052, S[1] - 0.050, -0.016], np.float32); hi = np.array([0.052, 0.034, S[2] + 0.052], np.float32); K = 4
    nc = np.ceil((hi - lo) / (h * K)).astype(int) + 1; n = (nc - 1) * K + 1
    ax = [lo[i] + h * K * np.arange(nc[i], dtype=np.float32) for i in range(3)]
    C = np.concatenate([field(np.stack(np.meshgrid(ax[0], [y], ax[2], indexing="ij"), -1).reshape(-1, 3).astype(np.float32)) for y in ax[1]]).reshape(nc[1], nc[0], nc[2]).transpose(1, 0, 2)
    vol = np.clip(np.repeat(np.repeat(np.repeat(C, K, 0), K, 1), K, 2)[:n[0], :n[1], :n[2]], -0.01, 0.01).astype(np.float32)
    idx = np.argwhere(np.abs(vol) < h * K * 2.0)
    for a in range(0, len(idx), 400000):
        i = idx[a:a + 400000]; vol[i[:, 0], i[:, 1], i[:, 2]] = field(lo + h * i.astype(np.float32))
    g = vdb.FloatGrid(0.01); g.copyFromArray(vol); g.transform = vdb.createLinearTransform(h)
    pts, quads = g.convertToQuads(isovalue=0.0)
    p, q = pts.astype(np.float32) + lo, quads[:, ::-1].astype(np.int32)
    os.makedirs(os.path.dirname(fn), exist_ok=True); np.savez(fn, p=p, q=q); return p, q

def grad(P, fn=None, e=0.0004):
    fn = fn or field
    g = np.stack([fn(P + d) - fn(P - d) for d in np.eye(3, dtype=np.float32) * e], 1)
    return g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-9)

# ---------------------------------------------------------------- smooth 3D noise, no textures needed
class Noise:
    def __init__(s, seed): s.t = np.random.default_rng(seed).random((32, 32, 32)).astype(np.float32)
    def __call__(s, P, size):
        q = P / size + 100.0; i = np.floor(q).astype(int); f = q - i; f = f * f * (3 - 2 * f); out = 0
        for dx in (0, 1):
            for dy in (0, 1):
                for dz in (0, 1):
                    w = (f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1]) * (f[:, 2] if dz else 1 - f[:, 2])
                    out = out + w * s.t[(i[:, 0] + dx) % 32, (i[:, 1] + dy) % 32, (i[:, 2] + dz) % 32]
        return out                                                                    # 0..1, mean 0.5
def step(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def unit(v): return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)

# ---------------------------------------------------------------- skeleton
CLAW_R, CLAW_L = 0.0050, 0.0100                          # radius of the curve and length of a claw
CLAW_TILT = {"II": 0.34, "III": 0.20, "IV": -0.10, "V": -0.26}      # radians
def claw_frame(n):
    """centre of the claw's own arc and its sagittal plane. The claw slides out by turning about that centre, like a real one."""
    d, o = TOE[n]["d"], TOE[n]["out"]; fwd = np.array([math.sin(o), math.cos(o), 0]); base = d + fwd * 0.0020 + np.array([0, 0, 0.0036])
    return base, fwd, base + np.array([0, 0, -1.0]) * CLAW_R * math.cos(0.12) + fwd * CLAW_R * math.sin(0.12) * -1
def toe_weights(P):
    w = {}; ds = {n: toe_d(P, n) for n in TOE}; allw = 0
    for n in TOE:
        t = TOE[n]; ax = unit((t["d"] - t["k"]) * np.array([1, 1, 0.3], np.float32)); s = (P - t["k"]) @ ax
        w[n] = np.exp(-np.maximum(ds[n], -0.002) / 0.0010); allw = allw + w[n]
        w[n] = w[n] * step(-0.0100, 0.0120, s) * step(0.0050, 0.0015, ds[n])
    keep = 1 - step(0.0012, -0.0004, big_pad_d(P)) * step(-0.003, -0.006, P[:, 2])
    return {n: w[n] / np.maximum(allw, 1e-9) * keep for n in TOE}

def build_rig(sc, side=1):
    name = "CatLeg" + ("" if side > 0 else "_L"); arm = bpy.data.armatures.new(name); rig = bpy.data.objects.new(name, arm); mir = lambda v: Vector((v[0] * side, v[1], v[2])); sc.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode="EDIT")
    def bone(n, a, b, parent):
        e = arm.edit_bones.new(n); e.head, e.tail = Vector(a), Vector(b); e.align_roll(Vector((0, 0, 1)) if abs((Vector(b) - Vector(a)).normalized().z) < .95 else Vector((0, -1, 0)))
        if parent: e.parent = arm.edit_bones[parent]
    bone("shoulder", S, E, None); bone("elbow", E, W, "shoulder"); bone("wrist", W, (0, 0.002, 0.004), "elbow")
    for n in TOE:
        bone("toe_" + n, mir(TOE[n]["k"].tolist()), mir(TOE[n]["d"].tolist()), "wrist"); b, f, c = claw_frame(n)
        if side > 0: bone("claw_" + n, c, c + f * 0.006, "toe_" + n)
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in rig.pose.bones: pb.rotation_mode = "QUATERNION"
    return rig

RF = motion._frame(motion.ELBOW, motion.WRIST - motion.ELBOW, Vector((0, 0, 1))).inverted()
RH = motion._frame(motion.SHOULDER, motion.ELBOW - motion.SHOULDER, Vector((0, 0, 1))).inverted()
def _claw(mod, n, toe, cl, base):
    b, fw, c = mod.claw_frame(n); side = Vector(np.cross(fw, [0, 0, 1])); a = math.radians(-20) + (1 - cl) * math.radians(113); sl = (Vector(fw) * 0.0011 + Vector((0, 0, -0.0033))) * cl * {"II": .92, "III": 1.12, "IV": .98, "V": 1.16}[n]
    M = base @ toe @ Matrix.Translation(Vector(c) + sl) @ Matrix.Rotation(mod.CLAW_TILT[n] * cl, 4, Vector(fw)) @ Matrix.Rotation(a, 4, side) @ Matrix.Translation(-Vector(c)); th = -.12 + mod.CLAW_L / mod.CLAW_R
    return M, M @ Vector((c + (fw * math.sin(th) + np.array([0, 0, 1.0]) * math.cos(th)) * mod.CLAW_R).tolist())
def bone_world(f, side=1, p=None):
    """for each bone: the matrix that carries the modelled leg to where this bone is at frame f. side 1 = the reaching leg, -1 = the holding leg"""
    p = p or motion.pose(f); t = "" if side > 0 else "_L"; T = {"shoulder": p["humerus" + t] @ RH, "elbow": p["forearm" + t] @ RF, "wrist": p["paw" + t]}
    if side < 0:
        for n in TOE: T["toe_" + n] = p["paw_L"] @ p["toes_L"][n]
        return T
    import paw; h = motion.pchip(f, motion.HOOK)
    for n in TOE:
        M, tip = _claw(sys.modules[__name__], n, p["toes"][n], p["claw"], p["paw"]); d = Vector()
        if h > 0: d = (_claw(paw, n, p["toes_1"][n], p["claw"], p["paw"])[1] - tip) * h
        own = p["paw"].to_3x3() @ Vector(SHIFT[n].tolist()) * motion.pchip(f, motion.OPEN); T["toe_" + n] = Matrix.Translation((d - own) * .5) @ p["paw"] @ p["toes"][n]; T["claw_" + n] = Matrix.Translation(d) @ M
    return T
def animate(rig, frames, side=1):
    """one key per frame, straight lines between them"""
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"; last = {}
    rest = {b.name: b.matrix_local.copy() for b in rig.data.bones}; inv = {k: v.inverted() for k, v in rest.items()}
    for f in frames:
        T = bone_world(f, side)
        for pb in rig.pose.bones:
            par = T[pb.parent.name].inverted() if pb.parent else Matrix.Identity(4)
            loc, q, _ = (inv[pb.name] @ par @ T[pb.name] @ rest[pb.name]).decompose()
            if pb.name in last and last[pb.name].dot(q) < 0: q.negate()
            last[pb.name] = q.copy(); pb.location, pb.rotation_quaternion = loc, q
            pb.keyframe_insert("location", frame=f); pb.keyframe_insert("rotation_quaternion", frame=f)

# ---------------------------------------------------------------- contact: skin and hair give way to shelf, plate and ham
def contact_tree(kind, coll, mask=None):
    """kind 'skin' or 'hair'. Rays are cast straight down on the real objects in the CONTACT collection."""
    g = bpy.data.node_groups.new("contact_" + kind, "GeometryNodeTree"); g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry"); g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, K = g.nodes, g.links; new = N.new
    gi, go = new("NodeGroupInput"), new("NodeGroupOutput"); geo = gi.outputs[0]
    if kind == "hair":
        d = new("GeometryNodeDeformCurvesOnSurface"); K.new(geo, d.inputs[0]); geo = d.outputs[0]
    ci = new("GeometryNodeCollectionInfo"); ci.inputs["Collection"].default_value = coll; ci.transform_space = "RELATIVE"
    rl = new("GeometryNodeRealizeInstances"); K.new(ci.outputs[0], rl.inputs[0])
    pos = new("GeometryNodeInputPosition"); up = new("ShaderNodeVectorMath"); up.operation = "ADD"; up.inputs[1].default_value = (0, 0, 0.025); K.new(pos.outputs[0], up.inputs[0])
    ray = new("GeometryNodeRaycast"); K.new(rl.outputs[0], ray.inputs["Target Geometry"]); K.new(up.outputs[0], ray.inputs["Source Position"])
    ray.inputs["Ray Direction"].default_value = (0, 0, -1); ray.inputs["Ray Length"].default_value = 0.045
    def math_(op, a, b=None, c=None):
        m = new("ShaderNodeMath"); m.operation = op
        for i, v in enumerate((a, b, c)):
            if v is None: continue
            if isinstance(v, (int, float)): m.inputs[i].default_value = v
            else: K.new(v, m.inputs[i])
        return m.outputs[0]
    sp, sh = new("ShaderNodeSeparateXYZ"), new("ShaderNodeSeparateXYZ"); K.new(pos.outputs[0], sp.inputs[0]); K.new(ray.outputs["Hit Position"], sh.inputs[0])
    if kind == "skin": gap = 0.0004
    else:
        rnd = new("FunctionNodeRandomValue"); rnd.data_type = "FLOAT"; gap = math_("ADD", 0.0001, math_("MULTIPLY", [o for o in rnd.outputs if o.enabled][0], 0.0005))
    need = math_("MAXIMUM", math_("SUBTRACT", math_("ADD", sh.outputs[2], gap), sp.outputs[2]), 0.0)
    need = math_("MULTIPLY", need, ray.outputs["Is Hit"])
    if kind == "skin":                                                              # flesh around the contact follows a little and spreads sideways
        bl = new("GeometryNodeBlurAttribute"); bl.data_type = "FLOAT"; bl.inputs["Iterations"].default_value = 10; K.new(need, [i for i in bl.inputs if i.enabled and i.name == "Value"][0])
        need2 = math_("MAXIMUM", need, [o for o in bl.outputs if o.enabled][0]); nrm = new("GeometryNodeInputNormal"); sn = new("ShaderNodeSeparateXYZ"); K.new(nrm.outputs[0], sn.inputs[0])
        k = math_("MULTIPLY", need2, 0.35); off = new("ShaderNodeCombineXYZ"); K.new(math_("MULTIPLY", sn.outputs[0], k), off.inputs[0]); K.new(math_("MULTIPLY", sn.outputs[1], k), off.inputs[1]); K.new(need2, off.inputs[2])
    else:
        off = new("ShaderNodeCombineXYZ"); K.new(need, off.inputs[2])
    st = new("GeometryNodeSetPosition"); K.new(geo, st.inputs["Geometry"]); K.new(off.outputs[0], st.inputs["Offset"])
    sel = math_("LESS_THAN", sp.outputs[2], 0.035)
    if mask: at = new("GeometryNodeInputNamedAttribute"); at.data_type = "FLOAT"; at.inputs["Name"].default_value = mask; sel = math_("MULTIPLY", sel, [o for o in at.outputs if o.enabled][0])      # only the paws touch things
    K.new(sel, st.inputs["Selection"]); K.new(st.outputs[0], go.inputs[0])
    return g

# ---------------------------------------------------------------- materials
def _mat(n):
    m = bpy.data.materials.new(n); m.use_nodes = True; return m, m.node_tree.nodes, m.node_tree.links
def skin_material():
    m, N, K = _mat("cat_skin"); b = N["Principled BSDF"]
    a = N.new("ShaderNodeAttribute"); a.attribute_name = "pad"; tc = N.new("ShaderNodeAttribute"); tc.attribute_name = "rest_co"
    n1 = N.new("ShaderNodeTexNoise"); n1.inputs["Scale"].default_value = 260; n1.inputs["Detail"].default_value = 4; K.new(tc.outputs["Vector"], n1.inputs["Vector"])
    vo = N.new("ShaderNodeTexVoronoi"); vo.inputs["Scale"].default_value = 1500; K.new(tc.outputs["Vector"], vo.inputs["Vector"])
    r = N.new("ShaderNodeValToRGB"); r.color_ramp.elements[0].position, r.color_ramp.elements[1].position = .32, .68
    r.color_ramp.elements[0].color, r.color_ramp.elements[1].color = (.070, .046, .046, 1), (.150, .092, .087, 1); K.new(n1.outputs["Fac"], r.inputs[0])
    mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.inputs[6].default_value = (.085, .080, .078, 1); K.new(a.outputs["Fac"], mx.inputs[0]); K.new(r.outputs[0], mx.inputs[7]); K.new(mx.outputs[2], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = .52; b.inputs["Subsurface Weight"].default_value = .25; b.inputs["Subsurface Radius"].default_value = (1, .35, .25); b.inputs["Subsurface Scale"].default_value = .0015
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = .55; bp.inputs["Distance"].default_value = .00025; K.new(vo.outputs["Distance"], bp.inputs["Height"]); K.new(bp.outputs[0], b.inputs["Normal"])
    return m
def claw_material():
    m, N, K = _mat("claw"); b = N["Principled BSDF"]; a = N.new("ShaderNodeAttribute"); a.attribute_name = "along"
    r = N.new("ShaderNodeValToRGB"); e = r.color_ramp.elements; e[0].color, e[1].color = (.30, .26, .21, 1), (.50, .45, .38, 1); e[0].position, e[1].position = .30, .50
    K.new(a.outputs["Fac"], r.inputs[0]); K.new(r.outputs[0], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .22; b.inputs["Subsurface Weight"].default_value = .5
    b.inputs["Subsurface Radius"].default_value = (1, .6, .4); b.inputs["Subsurface Scale"].default_value = .0012; b.inputs["IOR"].default_value = 1.54; return m
def hair_material():
    m, N, K = _mat("cat_hair"); N.remove(N["Principled BSDF"]); h = N.new("ShaderNodeBsdfHairPrincipled"); h.model = "CHIANG"; h.parametrization = "COLOR"
    a = N.new("ShaderNodeAttribute"); a.attribute_name = "tint"; K.new(a.outputs["Color"], h.inputs["Color"])
    for k, v in (("Roughness", .34), ("Radial Roughness", .50), ("Coat", .0), ("IOR", 1.38), ("Random Roughness", .25)):
        if k in h.inputs: h.inputs[k].default_value = v
    K.new(h.outputs[0], N["Material Output"].inputs["Surface"]); return m

# ---------------------------------------------------------------- hair
def flow(P):
    """which way the coat lies: down the leg, along each toe, then over its tip"""
    q = P - W; s = q @ AX; arm = -AX; pw = unit(np.array([0, 1, -0.32], np.float32)); t = step(-0.012, 0.012, s)[:, None]; F = arm * t + pw * (1 - t)
    tw = toe_weights(P)
    for n in TOE:
        T = TOE[n]; a = unit(T["m"] - T["k"]); b = unit(T["d"] - T["m"]); o = T["out"]; tip = unit(np.array([math.sin(o) * .3, .3, -1.0], np.float32))
        u = np.clip(((P - T["k"]) @ a) / np.linalg.norm(T["m"] - T["k"]), 0, 1); v = np.clip(((P - T["m"]) @ b) / np.linalg.norm(T["d"] - T["m"]), 0, 1.3)
        D = a * (1 - step(.55, 1.0, u))[:, None] + b * step(.55, 1.0, u)[:, None]; k = step(.7, 1.25, v)[:, None]; D = D * (1 - k) + tip * k
        F = F * (1 - tw[n])[:, None] + D * tw[n][:, None]
    return unit(F)

def tint(P, N, rnd, npt, u):
    """agouti tabby: every hair is banded; faint bars cross the leg"""
    n1, n2, n3 = Noise(11), Noise(12), Noise(13); q = P - W; s = q @ AX; perp = unit(q - s[:, None] * AX); side = perp @ UPV
    around = np.arctan2(perp[:, 0], side); warp = (n1(P, 0.020) - .5) * 0.017 + (n2(P, 0.0065) - .5) * 0.005; bar = np.zeros(len(P), np.float32)
    s2 = s + warp + (rnd[:, 0] - .5) * 0.0062                                        # each root is read a little up or down the leg: ragged edges
    #        centre mm, half width, share of dark hairs, tilt, gap centre (rad, 0 = front), gap width
    for c, w, a, tl, gc, gw in ((-17, 2.4, .26, 3, .8, .9), (3, 2.6, .42, -5, .4, .6), (15, 2.4, .66, 5, -.5, .7), (30, 3.7, .74, -3, 9, 0), (41, 2.6, .66, 5, .15, .6), (57, 3.3, .82, 3, -.9, .6), (73, 4.0, .90, -3, 9, 0),
                                (85, 2.5, .62, 5, .1, .6), (102, 3.8, .88, 2, -.1, .45), (115, 2.8, .70, -4, 9, 0), (136, 4.0, .90, 3, .1, .5), (151, 2.8, .7, -3, -.5, .8), (172, 4.0, .85, 2, 9, 0), (194, 4, .8, -2, 9, 0)):
        x = np.abs(s2 - (c + tl * np.sin(around)) * MMV) / (w * 1.25 * MMV); g_ = step(gw * .30, gw * .8 + .10, np.abs(around - gc)) if gw else 1.0
        bar = np.maximum(bar, a * step(1.12, .88, x) * (.18 + .82 * g_) * step(.10, .40, n3(P, 0.017)))
    bar = (np.minimum(bar * 1.35, .98) > rnd[:, 7]).astype(np.float32) * .95
    toe = sum(toe_weights(P).values()); under = step(-.25, -.75, N[:, 2]) * step(.03, -.01, s)
    spot = step(.62, .80, n2(P, 0.0045)) * .05 * toe
    dark = np.clip(np.maximum(bar, spot) + (rnd[:, 2] - .5) * .22, 0, 1)
    C = lambda *c: np.array(c, np.float32)
    root, band, tip = C(.120, .114, .108), C(.42, .395, .355), C(.060, .056, .052)
    lroot, lband, ltip = C(.235, .225, .213), C(.43, .410, .378), C(.150, .143, .136)     # toes are paler
    k = np.clip(toe * .02 + .50 * step(.095, -.030, s), 0, 1)[:, None]             # paler towards the toes, over 13 cm, no border
    R0, B0, T0 = root * (1 - k) + lroot * k, band * (1 - k) + lband * k, tip * (1 - k) + ltip * k
    dk = C(.026, .024, .023); D = dark[:, None]; B0 = B0 * (1 - .95 * D) + dk * .95 * D; T0 = T0 * (1 - .92 * D) + dk * .6 * .92 * D; R0 = R0 * (1 - .85 * D) + dk * .85 * D
    un = (under * .8)[:, None]; R0, B0, T0 = (x * (1 - un) + C(.052, .044, .040) * un for x in (R0, B0, T0))
    val = ((.90 + .50 * rnd[:, 1]))[:, None];           # the upper arm sinks into the dark
    out = np.empty((len(P), npt, 4), np.float32); out[..., 3] = 1
    c0 = (.50 + .14 * rnd[:, 2])[:, None]; c1 = (.76 + .16 * rnd[:, 3])[:, None]          # where the pale band starts and the dark tip begins
    pale = (rnd[:, 4] < .10)[:, None]; solid = (rnd[:, 4] > .93)[:, None]
    for i, x in enumerate(u):
        a = step(0, 1, (x - c0 + .22) / .22); b = step(0, 1, (x - c1 + .10) / .2); c = (R0 * (1 - a) + B0 * a) * (1 - b) + T0 * b
        c = np.where(pale, R0 * (1 - a) + B0 * 1.12 * a, c); c = np.where(solid, R0 * (1 - a) * .7 + T0 * (1.15 * a + .3 * (1 - a)), c)
        out[:, i, :3] = np.clip(c * np.array([.985, 1.0, 1.02], np.float32) * val, .0008, .8)
    return out

def make_hair(p, q, vn, padv, scale=1.0):
    """roots on the skin, strands combed step by step along the distance field so that they hug the toes"""
    t0 = time.time(); A, B, C_, D_ = (p[q[:, i]] for i in range(4)); area = .5 * (np.linalg.norm(np.cross(B - A, C_ - A), axis=1) + np.linalg.norm(np.cross(C_ - A, D_ - A), axis=1)) * 1e4   # cm2
    c = (A + B + C_ + D_) / 4; s = (c - W) @ AX; pad = padv[q].mean(1)
    dens = np.interp(s * 1000, [-60, -12, 20, 90, 165, 230, 320, 380], [2100, 2000, 1900, 1750, 1100, 420, 200, 100]) * (pad < .35) * scale
    for n in TOE:                                                                    # the slit the claw comes out of
        b, f, _ = claw_frame(n); g = b + f * 0.0036 + np.array([0, 0, -.0008]); dens *= step(.0002, .0009, np.linalg.norm(c - g, axis=1)) * .6 + .4
    num = RNG.poisson(area * dens); fi = np.repeat(np.arange(len(q)), num); H = len(fi); a, b = RNG.random((2, H)).astype(np.float32)
    bl = lambda X: (X[q[fi, 0]] * ((1 - a) * (1 - b))[:, None] + X[q[fi, 1]] * (a * (1 - b))[:, None] + X[q[fi, 2]] * (a * b)[:, None] + X[q[fi, 3]] * ((1 - a) * b)[:, None]).astype(np.float32)
    P0, N0 = bl(p), unit(bl(vn)); s = (P0 - W) @ AX; rnd = RNG.random((H, 8)).astype(np.float32); toe = sum(toe_weights(P0).values())
    guard = rnd[:, 5] > .45                                                          # long outer hairs and short soft ones under them
    ln = np.interp(s * 1000, [-45, -25, -5, 15, 60, 165, 320], [3.3, 3.4, 4.0, 5.2, 6.6, 7.4, 13]) * (1 - .20 * toe) * np.where(guard, 1.0, .66) * (.82 + .36 * rnd[:, 6]) * MMV
    dd = np.sort(np.stack([toe_d(P0, n) for n in TOE], 1), axis=1)[:, 1]; ln = ln * (1 - .42 * step(.0032, .0002, dd) * step(-.012, .004, P0[:, 1]))
    for n in TOE:
        d_ = TOE[n]["d"]; m_ = toe_d(P0, n) < .0008; ln = np.where(m_, ln * (1 + .15 * step(.003, -.001, P0[:, 2] - d_[2])) * (1 - .30 * step(-.0005, -.0042, P0[:, 2] - d_[2])), ln)
        cb, cf_, _ = claw_frame(n); ln = ln * (.85 + .15 * step(.0006, .0020, np.linalg.norm(P0 - (cb + cf_ * .0036 + np.array([0, 0, -.0008])), axis=1)))
    n1, n2 = Noise(21), Noise(22); calm = 1 - .45 * step(-.010, .02, s); ang = ((n1(P0, 0.011) - .5) * .62 + (n2(P0, 0.0035) - .5) * .42 + (rnd[:, 7] - .5) * .36) * calm + np.where(rnd[:, 5] > .97, (rnd[:, 6] - .5) * 1.4, 0)
    lift0 = np.radians(np.where(guard, 25, 29) + 8 * (n2(P0 + 1, 0.006) - .5) + 9 * (rnd[:, 3] - .5)) ; lift1 = np.radians(9 + 10 * rnd[:, 2] + toe * (4 + 16 * (rnd[:, 4] > .80))); up_ = (rnd[:, 4] > .78) * guard * step(-.02, .02, s); far_ = (rnd[:, 4] > .955) * guard * step(-.015, .03, s); lift0 = lift0 + np.radians(9) * up_ + np.radians(12) * far_; lift1 = lift1 + np.radians(12) * up_ + np.radians(16) * far_
    # tufts: neighbouring tips lean to a common point
    cell = 0.0019; I = np.floor(P0 / cell).astype(np.int64); best = np.full(H, 9.0, np.float32); F = np.zeros((H, 3), np.float32); st = np.zeros(H, np.float32)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                J = I + [dx, dy, dz]; h = ((J[:, 0] * 73856093) ^ (J[:, 1] * 19349663) ^ (J[:, 2] * 83492791)) & 0xffffff
                r = np.stack([(h * 7919 % 1009) / 1009, (h * 6271 % 1013) / 1013, (h * 4513 % 1019) / 1019, (h * 3571 % 997) / 997], 1).astype(np.float32); G = (J + r[:, :3]) * cell
                d = np.linalg.norm(G - P0, axis=1); m = d < best; best[m] = d[m]; F[m] = G[m]; st[m] = r[m, 3]
    pull = F - P0; pull = (pull - (pull * N0).sum(1, keepdims=True) * N0) * ((.12 + .55 * st) * np.clip(ln / .0065, .3, 1.2))[:, None]
    npt = 6; u = np.linspace(0, 1, npt) ** 1.0; pts = np.empty((H, npt, 3), np.float32); X = P0 - N0 * 0.0002; pts[:, 0] = X; Nn = N0; dl = (ln / (npt - 1)).astype(np.float32)
    for i in range(1, npt):
        T = flow(X); T = unit(T - (T * Nn).sum(1, keepdims=True) * Nn); Bn = np.cross(Nn, T); T = T * np.cos(ang)[:, None] + Bn * np.sin(ang)[:, None]
        lf = lift0 + (lift1 - lift0) * ((i - .5) / (npt - 1)) ** .8; X = X + dl[:, None] * (T * np.cos(lf)[:, None] + Nn * np.sin(lf)[:, None]) + pull * ((u[i] ** 1.4 - u[i - 1] ** 1.4))[None]
        d = field(X); low = np.maximum(0.00015 * i - d, 0); Nn = grad(X); X = X + Nn * low[:, None]; pts[:, i] = X
    rad = np.where(guard, .034, .022)[:, None] * MMV * (1 - .78 * u[None] ** 1.6) * (.85 + .3 * rnd[:, :1])
    print(f"hair: {H} strands, {time.time() - t0:.1f} s"); return fi, a, b, pts, rad.astype(np.float32), tint(P0, N0, rnd, npt, u)

def cached_hair(p, q, vn, padv, density):
    """combing takes 15 s, so the result is kept until the code or the skin changes"""
    import hashlib, inspect, glob
    key = hashlib.md5(("".join(inspect.getsource(f) for f in (make_hair, tint, flow, toe_weights, claw_frame, field)) + str(p.sum()) + str(len(q)) + str(density)).encode()).hexdigest()[:12]
    d = os.path.join(setup.ROOT, "out", "cache"); fn = os.path.join(d, f"hair_{key}.npz")
    if os.path.exists(fn): z = np.load(fn); print(f"hair: {len(z['fi'])} strands, cached"); return [z[k] for k in ("fi", "a", "b", "pts", "rad", "col")]
    r = make_hair(p, q, vn, padv, density); os.makedirs(d, exist_ok=True)
    for old in sorted(glob.glob(d + "/hair_*.npz"), key=os.path.getmtime)[:-1]: os.remove(old)     # keep two at most
    np.savez(fn, **dict(zip(("fi", "a", "b", "pts", "rad", "col"), r))); return r

def attr(d, name, typ, dom, val):
    x = d.attributes.get(name) or d.attributes.new(name, typ, dom); x.data.foreach_set({"FLOAT_VECTOR": "vector", "FLOAT_COLOR": "color", "FLOAT2": "vector"}.get(typ, "value"), np.asarray(val, np.float32).ravel())

def skin_weights(p):
    s = (p - W) @ AX; wr = step(-0.020, 0.026, s); el = step(motion.FOREARM - .046, motion.FOREARM + .046, s); tw = toe_weights(p); dewd = capsule(p, DEW_A, DEW_B, .0040, .0034); wr = wr * (1 - .8 * step(.003, 0, dewd)); ts = sum(tw.values())
    return {"shoulder": el, "elbow": wr * (1 - el), "wrist": (1 - wr) * (1 - ts), **{"toe_" + k: (1 - wr) * v for k, v in tw.items()}}
def claws(sc, rig):
    cv, cf, cg, al = [], [], [], []; SEG, RNGN = 14, 12
    for k in TOE:
        b, f, c = claw_frame(k); up = np.array([0, 0, 1.0]); sd = np.cross(f, up); o0 = len(cv)
        for i in range(SEG + 1):
            t = i / SEG; th = -0.12 + t * CLAW_L / CLAW_R; rd = f * math.sin(th) + up * math.cos(th); w_ = .00068 * (1 - t) ** .80 + .00002; h_ = .00150 * (1 - t) ** .95 + .00002
            for j in range(RNGN):
                a_ = 2 * math.pi * j / RNGN; cv.append((c + rd * (CLAW_R - .0006 * (1 - t) + h_ * math.sin(a_)) + sd * w_ * math.cos(a_)).tolist()); al.append(t); cg.append(k)
        for i in range(SEG):
            for j in range(RNGN): cf.append([o0 + i * RNGN + j, o0 + i * RNGN + (j + 1) % RNGN, o0 + (i + 1) * RNGN + (j + 1) % RNGN, o0 + (i + 1) * RNGN + j])
    cm = bpy.data.meshes.new("Claws"); cm.from_pydata(cv, [], cf); cm.shade_smooth(); o = bpy.data.objects.new("Claws", cm); sc.collection.objects.link(o); attr(cm, "along", "FLOAT", "POINT", al); cm.materials.append(claw_material())
    for k in TOE: o.vertex_groups.new(name="claw_" + k).add([i for i, x in enumerate(cg) if x == k], 1, "REPLACE")
    o.modifiers.new("Skeleton", "ARMATURE").object = rig; return o
def build(sc, contact, frames, density=1.0, fur=True):
    """both forelegs, moving. The holding leg is the mirror image of the reaching one"""
    p, q = grow(); vn = grad(p); f0 = field(p, pads=False); padv = step(.0002, .0009, f0) * step(.0012, .0004, pads_d(p)); G = skin_weights(p); touch = step(.17, .14, (p - W) @ AX); out = {}; hair = cached_hair(p, q, vn, padv, density) if fur else None
    n = int(math.ceil(math.sqrt(len(q)))); cx, cy = np.arange(len(q)) % n, np.arange(len(q)) // n; g = .9 / n; ox, oy = (cx + .05) / n, (cy + .05) / n; uv = np.stack([ox, oy, ox + g, oy, ox + g, oy + g, ox, oy + g], 1).astype(np.float32); sm = skin_material()
    for side in (1, -1):
        t = "" if side > 0 else "_L"; flip = np.array([side, 1, 1], np.float32); P = p * flip; Q = q if side > 0 else q[:, ::-1]; UV = uv if side > 0 else uv.reshape(-1, 4, 2)[:, ::-1].reshape(-1, 8)
        me = bpy.data.meshes.new("CatSkin" + t); me.from_pydata(P.tolist(), [], Q.tolist()); me.shade_smooth(); skin = bpy.data.objects.new("CatSkin" + t, me); sc.collection.objects.link(skin); me.materials.append(sm); skin.add_rest_position_attribute = True
        if side > 0:
            skin.shape_key_add(name="Basis"); k_ = skin.shape_key_add(name="open"); k_.data.foreach_set("co", (P + spread_key(p)).astype(np.float32).ravel()); k_.value = 0
            for f in frames: k_.value = motion.pchip(f, motion.OPEN); k_.keyframe_insert("value", frame=f)
        attr(me, "pad", "FLOAT", "POINT", padv); attr(me, "touch", "FLOAT", "POINT", touch); attr(me, "along", "FLOAT", "POINT", (p - W) @ AX); attr(me, "rest_co", "FLOAT_VECTOR", "POINT", p); me.uv_layers.new(name="UV").data.foreach_set("uv", UV.ravel()); rig = build_rig(sc, side)
        for k, w in G.items():
            vg = skin.vertex_groups.new(name=k); w = np.round(w, 2)
            for val in np.unique(w[w > 0]): vg.add(np.nonzero(w == val)[0].tolist(), float(val), "REPLACE")
        am = skin.modifiers.new("Skeleton", "ARMATURE"); am.object = rig; am.use_deform_preserve_volume = True; skin.modifiers.new("Contact", "NODES").node_group = contact_tree("skin", contact, "touch"); out["skin" + t], out["rig" + t] = skin, rig
        if side > 0: out["claws"] = claws(sc, rig)
        if fur:
            fi, a, b, pts, rad, col = hair; s = (pts[:, 0] - W) @ AX
            for part, (lo, hi) in {"paw": (-9, .012), "fore": (.012, .150), "arm": (.150, 9)}.items():                          # three pieces, so that each can ride on its own bone and blur the right way
                if side < 0 and part == "arm": continue                                                                          # it stays below the edge
                k = (s >= lo) & (s < hi); k &= (np.arange(len(s)) % 9 < 4) if side < 0 else (part != "arm") | (np.arange(len(s)) % 10 < 6); wide = 1.45 if side < 0 else 1.25 if part == "arm" else 1.0      # farther from the lens: fewer, thicker hairs
                H, npt = int(k.sum()), pts.shape[1]; hc = bpy.data.hair_curves.new("CatFur" + t); hc.add_curves([npt] * H); hc.attributes["position"].data.foreach_set("vector", (pts[k] * flip).ravel()); attr(hc, "radius", "FLOAT", "POINT", rad[k] * wide); attr(hc, "tint", "FLOAT_COLOR", "POINT", col[k])
                attr(hc, "surface_uv_coordinate", "FLOAT2", "CURVE", np.stack([ox[fi[k]] + a[k] * g, oy[fi[k]] + b[k] * g], 1)); attr(hc, "touch", "FLOAT", "CURVE", step(.17, .14, s[k])); hc.surface = skin; hc.surface_uv_map = "UV"
                fo = bpy.data.objects.new(f"CatFur_{part}{t}", hc); sc.collection.objects.link(fo); hc.materials.append(bpy.data.materials.get("cat_hair") or hair_material()); fo.modifiers.new("Contact", "NODES").node_group = contact_tree("hair", contact, "touch"); out[part + t] = fo
        animate(rig, frames, side)
    return out
