"""The rest of the cat, in the dark: head with ears, neck, chest, and two eyes that throw the lamp back. Only an outline is meant to be seen."""
import bpy, math
import numpy as np
from mathutils import Vector, Matrix, Quaternion
import setup, motion, paw
from paw import smin, capsule, ellipsoid, V, step, unit, attr, Noise
EYE, EYE_R = (0.0185, -0.0386, 0.0050), 0.0104
BLINK = [(130, 1.0), (132, .45), (133.2, 0.0), (134.8, 0.0), (137, .6), (139, 1.0)]     # one blink between the two misses
IN, OUT = 54, 227                                                                      # outside these frames there is no cat in the kitchen

def head_d(P):
    d = ellipsoid(P, V(0, 0, 0), V(43, 50, 37)); X = np.stack([np.abs(P[:, 0]), P[:, 1], P[:, 2]], 1)
    d = smin(d, ellipsoid(X, V(22, -16, -9), V(20, 23, 16)), .010); d = smin(d, ellipsoid(X, V(6.5, -47, -17), V(11.5, 13, 10.5)), .008); d = smin(d, capsule(P, V(0, -28, 8), V(0, -53, -8), .013, .0075), .010)
    a, b = V(26, 4, 26), V(41, 7, 71); ax = b - a; ln = np.linalg.norm(ax); ax = ax / ln; q = X - a; t = np.clip(q @ ax / ln, 0, 1.02); sd = unit(V(1, .25, -.33)); sd = unit(sd - (sd @ ax) * ax); th = np.cross(ax, sd)
    w = .0205 * np.maximum(1 - t, 0) ** .80 + .0012; e = np.sqrt(((q @ sd) / w) ** 2 + ((q @ th) / (.0050 * (1 - t) + .0011)) ** 2 + (np.maximum(q @ ax - ln, 0) / .002) ** 2); d = smin(d, (e - 1) * .0040, .005)
    d = smin(d, capsule(P, V(0, 26, -14), V(4, 72, -56), .036, .033), .020)
    return np.maximum(d, -(np.linalg.norm(X - np.array(EYE, np.float32), axis=1) - EYE_R * 1.0))
def body_d(P):
    """chest and shoulder. Origin: the shoulder joint; the back runs away from the fridge"""
    return smin(ellipsoid(P, V(-58, 112, -72), V(66, 105, 78)), smin(ellipsoid(P, V(-10, 26, -14), V(35, 48, 46)), ellipsoid(P, V(-88, 108, -12), V(56, 78, 62)), .040), .050)

CHEST = .25
def chest_d(P):
    """neck base to shoulder, along +Y: it is stretched to fit between the two in every frame, so there is one cat and no hole under the chin"""
    return smin(capsule(P, V(0, -6, -2), V(0, 205, -4), .060, .036), ellipsoid(P, V(0, 80, -34), V(50, 95, 52)), .030)
def tabby(P, r, head, bib=0):
    """the same banded grey hairs as on the leg. Head: the M on the forehead, lines back from the eyes, pale round eyes and muzzle, dark nose. Body: broken bars"""
    H = len(P); n1, n2 = Noise(31), Noise(32); X, Y, Z = np.abs(P[:, 0]), P[:, 1], P[:, 2]; wob = (n1(P, .012) - .5) * .005 + (r.random(H) - .5) * .0028; bar = np.zeros(H, np.float32); pale = np.zeros(H, np.float32); nose = np.zeros(H, np.float32)
    line = lambda d, w: step(w * 1.25, w * .75, np.abs(d))
    if head:
        up = step(.010, .017, Z) * step(.030, .010, Y)
        for c, w, a in ((.0, .0016, .75), (.0085, .0017, .90), (.0180, .0019, .85), (.0275, .0019, .6)): bar = np.maximum(bar, a * up * line(X + wob - c * (1 + 6 * np.maximum(Z - .018, 0)), w))
        sl = Z + .30 * (Y + .035) + wob
        for c, w, a in ((.004, .0018, .9), (-.010, .0020, .8), (-.024, .0022, .6)): bar = np.maximum(bar, a * step(.026, .031, X) * step(.040, .015, Y) * line(sl - c, w))
        for c in (.030, .055, .080): bar = np.maximum(bar, .7 * step(.02, .03, Y) * line(Y - c + wob * 1.5, .0045))
        e = np.sqrt((X - EYE[0]) ** 2 + (Z - EYE[2]) ** 2); pale = np.maximum(.55 * step(.019, .013, e) * step(0, -.02, Y), .75 * step(-.040, -.050, Y) * step(-.004, -.012, Z)); nose = step(.0075, .0050, np.sqrt(P[:, 0] ** 2 + (Z + .0065) ** 2)) * step(-.050, -.055, Y)
    else:
        pale = np.full(H, bib, np.float32)
        for i in range(-7, 8): bar = np.maximum(bar, .75 * line(Z + .25 * Y + .35 * X + wob * 2.2 - i * .024, .0050) * step(.25, .45, n2(P, .020)))
    D = ((bar > r.random(H)) * .95 + (r.random(H) - .5) * .2).clip(0, 1)[:, None]; k = pale[:, None]; C = lambda *c: np.array(c, np.float32); dk = C(.026, .024, .023)
    root, band, tip = (C(*a) * (1 - k) + C(*b) * k for a, b in (((.120, .118, .117), (.235, .229, .223)), ((.345, .336, .322), (.430, .418, .400)), ((.050, .048, .047), (.200, .193, .185))))
    root, band, tip = root * (1 - .55 * D) + dk * .55 * D, band * (1 - .86 * D) + dk * .86 * D, tip * (1 - .8 * D) + dk * .5 * D; v = (.78 + .44 * r.random(H))[:, None]; q = nose[:, None]
    root, band, tip = (x * v * (1 - q) + C(.060, .034, .032) * q for x in (root, band, tip)); return np.stack([root, band, band * .8 + tip * .2, tip], 1)

def coat(name, fn, lo, hi, h, dens, ln, dark, seed, seen):
    import openvdb as vdb
    n = np.ceil((np.array(hi) - lo) / h).astype(int); ax = [np.float32(lo[i]) + h * np.arange(n[i], dtype=np.float32) for i in range(3)]; G = np.stack(np.meshgrid(*ax, indexing="ij"), -1).reshape(-1, 3).astype(np.float32)
    g = vdb.FloatGrid(.05); g.copyFromArray(fn(G).reshape(n).astype(np.float32)); g.transform = vdb.createLinearTransform(h); p, q = g.convertToQuads(isovalue=0.0); p = p.astype(np.float32) + np.array(lo, np.float32); q = q[:, ::-1].astype(np.int32)
    me = bpy.data.meshes.new(name); me.from_pydata(p.tolist(), [], q.tolist()); me.shade_smooth(); m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (.040, .038, .037, 1); b.inputs["Roughness"].default_value = 1; b.inputs["Specular IOR Level"].default_value = 0; me.materials.append(m); o = bpy.data.objects.new(name, me)
    r = np.random.default_rng(seed); A, B, C, D = (p[q[:, i]] for i in range(4)); area = .5 * (np.linalg.norm(np.cross(B - A, C - A), axis=1) + np.linalg.norm(np.cross(C - A, D - A), axis=1)) * 1e4; c = (A + B + C + D) / 4; near = np.linalg.norm(np.stack([np.abs(c[:, 0]), c[:, 1], c[:, 2]], 1) - np.array(EYE, np.float32), axis=1) if fn is head_d else np.full(len(c), 1.0)
    fi = np.repeat(np.arange(len(q)), r.poisson(area * dens * (near > .0108))); H = len(fi); u, v = r.random((2, H, 1)).astype(np.float32); P = A[fi] * (1 - u) * (1 - v) + B[fi] * u * (1 - v) + C[fi] * u * v + D[fi] * (1 - u) * v; N = paw.grad(P, fn, .0008)
    F = np.array([0, 1, -.35], np.float32); ear = step(.034, .050, P[:, 2])[:, None] if fn is head_d else 0; F = unit(F * (1 - ear) + np.array([0, .2, 1], np.float32) * ear + (r.random((H, 3)) - .5) * .7); F = unit(F - (F * N).sum(1, keepdims=True) * N)
    L = ln * (.6 + .7 * r.random((H, 1))) * (1 - .55 * ear) * (((1 - .62 * step(-.020, -.046, P[:, 1])) * (.30 + .70 * step(.0105, .021, np.linalg.norm(np.stack([np.abs(P[:, 0]), P[:, 1], P[:, 2]], 1) - np.array(EYE, np.float32), axis=1))))[:, None] if fn is head_d else 1); t = np.linspace(0, 1, 4)[None, :, None]; pts = P[:, None] + (F[:, None] * t * .92 + N[:, None] * (.80 * t - .20 * t * t)) * L[:, None]
    hc = bpy.data.hair_curves.new(name + "Fur"); hc.add_curves([4] * H); hc.attributes["position"].data.foreach_set("vector", pts.astype(np.float32).ravel()); attr(hc, "radius", "FLOAT", "POINT", np.repeat(((.040 if fn is head_d else .068) * (1 - .75 * np.linspace(0, 1, 4)) * .001)[None], H, 0))
    col = np.concatenate([tabby(P, r, fn is head_d, .25 if fn is chest_d else 0) * dark, np.ones((H, 4, 1))], 2); attr(hc, "tint", "FLOAT_COLOR", "POINT", np.maximum(col, .002)); attr(hc, "fade", "FLOAT", "CURVE", seen(P)); hc.materials.append(bpy.data.materials["cat_hair"])
    fo = bpy.data.objects.new(name + "Fur", hc); fo.parent = o; return o, fo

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
    gap = ma("SUBTRACT", ma("MULTIPLY", val["lid"], ma("SUBTRACT", .68, ma("MULTIPLY", ma("MULTIPLY", X, X), .74))), ma("ABSOLUTE", ma("ADD", Z, .06))); op = ma("DIVIDE", gap, .10, cl=True); rim = ma("DIVIDE", ma("ADD", gap, .16), .10, cl=True)
    r = N.new("ShaderNodeValToRGB"); e = r.color_ramp.elements; e[0].color, e[1].color = (.60, .72, .16, 1), (.17, .40, .11, 1); K.new(iris, r.inputs[0]); lit = ma("MULTIPLY", ma("MULTIPLY", slit, edge), op); K.new(r.outputs[0], b.inputs["Emission Color"]); K.new(ma("MULTIPLY", ma("MULTIPLY", lit, ma("SUBTRACT", 1.15, ma("MULTIPLY", iris, .6))), ma("MULTIPLY", val["on"], EYE_E)), b.inputs["Emission Strength"])
    skin = N.new("ShaderNodeMix"); skin.data_type = "RGBA"; skin.inputs[6].default_value, skin.inputs[7].default_value = (.066, .063, .060, 1), (.008, .008, .008, 1); K.new(rim, skin.inputs[0])                                  # the lid is grey like the coat, with a dark rim
    mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.inputs[7].default_value = (.10, .13, .035, 1); K.new(lit, mx.inputs[0]); K.new(skin.outputs[2], mx.inputs[6]); K.new(mx.outputs[2], b.inputs["Base Color"]); K.new(ma("SUBTRACT", .7, ma("MULTIPLY", op, .7 - EYE_R0)), b.inputs["Roughness"]); return m
SLIT = .19                                                                             # half width of the pupil, in eye radii
EYE_E = .85
EYE_R0 = float(__import__("os").environ.get("EYER", .26))                                # not glossier: a mirror this small shows the lamp in one frame and loses it in the next

WATCH = [(110, 0.0), (117, 1.0), (150, 1.0), (157, 0.0)]                               # during both misses the eyes leave the ham and go with the paw
def meat(f): return Vector((-.055, .265, .006)) + setup.ham(min(f, 206))
def gaze(f, share=1.0): w = motion.pchip(f, WATCH) * share; return meat(f) * (1 - w) + setup.paw(f - 1) * w
def head_matrix(f):
    p = motion.head(f) + Vector((.0012 * math.sin(f * .21), 0, .0016 * math.sin(f * .16 + 1))); d = gaze(f, .35) - p; d.z *= .75; q = d.to_track_quat("-Y", "Z") @ Quaternion((0, 1, 0), math.radians(6 + 2.5 * math.sin(f * .045)))      # the head turns a third of the way, the eyes do the rest
    return Matrix.Translation(p) @ q.to_matrix().to_4x4()
def pupils(f, M):
    """where the slits sit in the eyes, in eye radii"""
    d = (M.to_3x3().inverted() @ (gaze(f) - M @ Vector((0, EYE[1], EYE[2])))).normalized(); return max(-.34, min(.34, 3.3 * d.x)), max(-.16, min(.16, 1.2 * (d.z + .06)))

def build(sc, frames, density=1.0, fur=True):
    if "cat_hair" not in bpy.data.materials: paw.hair_material()
    head, hf = coat("CatHead", head_d, (-.066, -.068, -.150), (.075, .170, .082), .0017, 270 * density, .0090, 1.0, 3, lambda P: .45 + .55 * step(-.050, -.020, P[:, 2] + .35 * np.minimum(P[:, 1], 0))); body, bf = coat("CatBody", body_d, (-.165, -.045, -.170), (.055, .240, .075), .0035, 45 * density, .013, 1.0, 4, lambda P: np.full(len(P), .45)); em = eye_material(); eyes = []; chest, cf = coat("CatChest", chest_d, (-.080, -.085, -.110), (.080, .270, .080), .0030, 55 * density, .012, 1.0, 6, lambda P: .56 - .24 * step(.04, .20, P[:, 1]))
    for s in (-1, 1):
        import bmesh; bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=24, radius=EYE_R); me = bpy.data.meshes.new("eye"); bm.to_mesh(me); bm.free(); me.shade_smooth(); me.materials.append(em); o = bpy.data.objects.new(f"CatEye{s}", me); eyes.append((o, Vector((s * EYE[0], EYE[1], EYE[2]))))
    objs = [head, hf, body, bf, chest, cf] + [o for o, _ in eyes]
    if not fur: [bpy.data.objects.remove(o) for o in (hf, bf, cf)]; objs = [head, body, chest] + [o for o, _ in eyes]
    for o in objs: sc.collection.objects.link(o); o.rotation_mode = "QUATERNION"
    N = em.node_tree.nodes; last = {}
    for f in frames:
        M = head_matrix(f); S = motion.pose(f)["shoulder"]; A_ = M @ Vector((.004, .066, -.054)); way = S - A_; chest.scale = (1, way.length / CHEST, 1); chest.keyframe_insert("scale", frame=f)
        mats = [(head, M), (body, Matrix.Translation(S) @ Matrix.Rotation(.18, 4, "Z")), (chest, Matrix.Translation(A_) @ way.to_track_quat("Y", "Z").to_matrix().to_4x4())] + [(o, Matrix.Translation(M @ c) @ M.to_3x3().to_4x4()) for o, c in eyes]
        for o, m in mats:
            q = m.to_quaternion()
            if o.name in last and last[o.name].dot(q) < 0: q.negate()
            last[o.name] = q.copy(); o.location, o.rotation_quaternion = m.to_translation(), q; o.keyframe_insert("location", frame=f); o.keyframe_insert("rotation_quaternion", frame=f)
        for n_, v_ in zip(("px", "pz"), pupils(f, M)): N[n_].outputs[0].default_value = v_; N[n_].outputs[0].keyframe_insert("default_value", frame=f)
        N["lid"].outputs[0].default_value = float(motion.pchip(f, BLINK)); N["lid"].outputs[0].keyframe_insert("default_value", frame=f)
        N["on"].outputs[0].default_value = setup.lamp(f) * float(step(54, 60, np.float32(f))) * float(1 - step(216, 224, np.float32(f))); N["on"].outputs[0].keyframe_insert("default_value", frame=f)
    return objs
