"""The low cat: head with ears, eyes and whiskers, a little neck and chest below the edge, two forelegs (leg.py). Everything the camera cannot see is left out."""
import bpy, math, os, inspect
import numpy as np
from mathutils import Vector, Matrix, Quaternion
import setup, motion as m, leg, headshape as hs
from leg import smin, capsule, ellipsoid, V, step, unit, attr, Noise
IN, OUT = 52, 226                                                                      # outside these frames there is no cat in the kitchen

def chest_d(P):
    """torso axes: +X the cat's right, +Y into the fridge, +Z up; origin between the shoulder joints"""
    X = np.stack([np.abs(P[:, 0]), P[:, 1], P[:, 2]], 1); d = ellipsoid(P, V(0, -34, -52), V(60, 52, 88)); d = smin(d, ellipsoid(X, V(42, -10, -30), V(30, 32, 36)), .022)
    return smin(d, capsule(P, V(0, -14, -20), V(-10, -22, 34), .046, .036), .024)

# ---------------------------------------------------------------- lids and ears as shape keys
def _on_ball(X, u, th, r): c = r * np.cos(th); s = r * np.sin(th); return hs.EYE_C + u[:, None] * hs.EX + s[:, None] * hs.EU + c[:, None] * hs.ED
def shut(p, k):
    """the lids slide over the ball: the upper one comes down, the lower one rises a little. k = 1 shut"""
    X = np.stack([np.abs(p[:, 0]), p[:, 1], p[:, 2]], 1); sg = np.where(p[:, 0] < 0, -1, 1); u, v, w = hs.eye_uv(X); r = np.sqrt(v * v + w * w); R = np.sqrt(np.maximum(hs.EYE_R ** 2 - np.minimum(np.abs(u), hs.OPEN_W) ** 2, 1e-9)); th = np.arctan2(v, w)
    up, lo = hs.lid_edges(u); tu, tl = np.arcsin(np.clip(up / R, -.99, .99)), np.arcsin(np.clip(lo / R, -.99, .99)); tc = tl + .20 * (tu - tl); T, B = tu + .95, tl - .75
    new = np.where(th >= (tu + tl) / 2, np.where(th < T, tc + np.clip((th - tu) / (T - tu), -.2, 1) * (T - tc), th), np.where(th > B, B + np.clip((th - B) / (tl - B), 0, 1.2) * (tc - B), th))
    near = step(.0085, .0030, np.linalg.norm(X - hs.EYE_C, axis=1) - hs.EYE_R) * (np.abs(u) < hs.OPEN_W) * step(-.3, .1, np.cos(th)); th2 = th + (new - th) * k * near; Y = _on_ball(X, u, th2, r); Y[:, 0] *= sg; d = Y - p; d[near <= 0] = 0; return d
def turn_ear(p, side, deg):
    """+ = the opening turns forward and in"""
    X = np.stack([np.abs(p[:, 0]), p[:, 1], p[:, 2]], 1); a, s, n = hs.ear_uv(X); w = step(-.002, .016, a) * step(.010, .002, hs.ear_d(X)) * (p[:, 0] * side > 0); an = math.radians(deg); c, sn = math.cos(an), math.sin(an)
    Y = hs.EAR_B + a[:, None] * hs.EA + (s * c + n * sn)[:, None] * hs.ES + (n * c - s * sn)[:, None] * hs.EN; Y[:, 0] *= side; return (Y - p) * w[:, None]

# ---------------------------------------------------------------- whiskers
def whiskers():
    """twelve on each side: rows on the whisker pad, thick at the root, thin at the tip, curved down. A few shorter ones above the eyes"""
    r = np.random.default_rng(12); C, R = [], []; t = np.linspace(0, 1, 14)
    for s in (-1, 1):
        for row, (z, n, el) in enumerate(((-14.5, 3, 16), (-18.0, 4, 5), (-21.5, 3, -7), (-25.0, 2, -18))):
            for i in range(n):
                x = 11.5 + 2.9 * i + r.uniform(-.4, .4); root = np.array((s * x, -50.5 + .16 * (x - 9) ** 2 * .55 + .5 * abs(row - 1), z + r.uniform(-.4, .4))) * .001; L = (.046 + .0115 * i + r.uniform(-.004, .005)) * (1 if row < 3 else .78); e, y = math.radians(el + r.uniform(-4, 4)), math.radians(14 + 9 * i + r.uniform(-5, 5))
                d = np.array((s * math.cos(e) * math.cos(y), math.cos(e) * math.sin(y) - .10, math.sin(e))); C.append(root + d * (L * t)[:, None] + np.array((0, .14, -.42))[None] * (L * t ** 2.1)[:, None]); R.append(.000135 * (1 - .90 * t ** .9) * r.uniform(.85, 1.1))
        for i in range(3):
            root = np.array((s * (15.5 + 2.7 * i), -36 + 1.5 * i, 19 + .5 * i)) * .001; L = .021 + .004 * r.uniform(-1, 1); d = unit(np.array((s * (.45 + .25 * i), -.55, .70))); C.append(root + d * (L * t)[:, None] + np.array((s * .15, .10, -.12))[None] * (L * t ** 2)[:, None]); R.append(.000070 * (1 - .9 * t))
    return np.array(C, np.float32), np.array(R, np.float32)

# ---------------------------------------------------------------- eyes
REST = .18                                                                             # the upper lid always covers the top of the iris a little
IRIS = math.radians(66)                                                                # how far round the ball the iris reaches: it fills the opening, there is no white
def eye_aim(f, s, M):
    """direction of the pupil in head space: the axis of the opening, turned towards what the cat looks at, never far"""
    c = Vector((0, float(hs.EYE_C[1]), float(hs.EYE_C[2]))); d = M.to_3x3().inverted() @ (m.gaze(f, 1.0, 1.0) - M @ c); yw = max(-.20, min(.20, math.atan2(d.x, -d.y))); pt = max(-.24, min(.14, math.atan2(d.z, math.hypot(d.x, d.y))))
    base_y, base_p = hs.EYE_YAW * s * .75 - s * min(.035, abs(float(hs.EYE_C[0])) / d.length), hs.EYE_PITCH      # both eyes look the same way and turn in by 2 degrees at most
    y, p = base_y + yw, base_p + pt; return Vector((math.sin(y) * math.cos(p), -math.cos(y) * math.cos(p), math.sin(p)))
def ball(name, rad, seg=64):
    import bmesh; bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2, radius=rad); me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.shade_smooth(); return bpy.data.objects.new(name, me)
def iris_material():
    """amber green, darker towards its rim, radial fibres, an upright pupil"""
    M = bpy.data.materials.new("iris"); M.use_nodes = True; N, K = M.node_tree.nodes, M.node_tree.links; b = N["Principled BSDF"]
    def ma(op, a, b_=None, c=None, cl=False):
        x = N.new("ShaderNodeMath"); x.operation = op; x.use_clamp = cl
        for i, v in enumerate((a, b_, c)):
            if v is None: continue
            if isinstance(v, (int, float)): x.inputs[i].default_value = v
            else: K.new(v, x.inputs[i])
        return x.outputs[0]
    tc = N.new("ShaderNodeTexCoord"); s = N.new("ShaderNodeSeparateXYZ"); nv = N.new("ShaderNodeVectorMath"); nv.operation = "NORMALIZE"; K.new(tc.outputs["Object"], nv.inputs[0]); K.new(nv.outputs[0], s.inputs[0]); pw = N.new("ShaderNodeValue"); pw.name = pw.label = "pupil"; pw.outputs[0].default_value = .5
    rho = ma("DIVIDE", ma("ARCCOSINE", ma("MULTIPLY", s.outputs[1], -1.0)), IRIS); ph = ma("ARCTAN2", s.outputs[0], s.outputs[2]); vis = math.sin(math.radians(55))
    pup = ma("SQRT", ma("ADD", ma("POWER", ma("ABSOLUTE", ma("DIVIDE", s.outputs[0], ma("MULTIPLY", pw.outputs[0], vis))), 2), ma("POWER", ma("ABSOLUTE", ma("DIVIDE", s.outputs[2], .56)), 2.2))); hole = ma("DIVIDE", ma("SUBTRACT", 1.03, pup), .06, cl=True)
    fv = N.new("ShaderNodeCombineXYZ"); K.new(ma("MULTIPLY", ma("SINE", ph), 9), fv.inputs[0]); K.new(ma("MULTIPLY", ma("COSINE", ph), 9), fv.inputs[1]); K.new(ma("MULTIPLY", rho, 1.1), fv.inputs[2]); no = N.new("ShaderNodeTexNoise"); no.inputs["Scale"].default_value = 1.7; no.inputs["Detail"].default_value = 4; K.new(fv.outputs[0], no.inputs["Vector"])
    r = N.new("ShaderNodeValToRGB"); e = r.color_ramp.elements; e[0].position, e[1].position = .30, 1.0; e[0].color, e[1].color = (.30, .235, .080, 1), (.010, .012, .006, 1); a = e.new(.52); a.color = (.235, .235, .085, 1); a = e.new(.72); a.color = (.130, .150, .062, 1); a = e.new(.88); a.color = (.030, .038, .016, 1); K.new(ma("ADD", rho, ma("MULTIPLY", ma("SUBTRACT", no.outputs["Fac"], .5), .22)), r.inputs[0])
    fib = N.new("ShaderNodeMix"); fib.data_type = "RGBA"; fib.blend_type = "MULTIPLY"; fib.inputs[0].default_value = 1; K.new(r.outputs[0], fib.inputs[6]); g = N.new("ShaderNodeMapRange"); g.inputs[1].default_value, g.inputs[2].default_value, g.inputs[3].default_value, g.inputs[4].default_value = .30, .70, .55, 1.45; K.new(no.outputs["Fac"], g.inputs[0]); K.new(g.outputs[0], fib.inputs[7])
    mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.inputs[7].default_value = (.002, .002, .002, 1); K.new(hole, mx.inputs[0]); K.new(fib.outputs[2], mx.inputs[6]); K.new(mx.outputs[2], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .55; b.inputs["Specular IOR Level"].default_value = .15; return M
GLINT = (.06, .04, .125)
def cornea_material():
    """clear and wet: what is behind it shows, the lamp and the plate mirror in it"""
    M = bpy.data.materials.new("cornea"); M.use_nodes = True; N, K = M.node_tree.nodes, M.node_tree.links; N.remove(N["Principled BSDF"]); t, g, f, x = N.new("ShaderNodeBsdfTransparent"), N.new("ShaderNodeBsdfGlossy"), N.new("ShaderNodeFresnel"), N.new("ShaderNodeMixShader"); f.inputs["IOR"].default_value = 1.50; g.inputs["Roughness"].default_value = .11
    K.new(f.outputs[0], x.inputs[0]); K.new(t.outputs[0], x.inputs[1]); K.new(g.outputs[0], x.inputs[2])
    # the lamp's mirror image: seen where the mirrored view ray points at GLINT. The true place of the lamp would mirror under the upper lid of one eye, so it is taken lower
    tc, ge, su, no, do, ra, em, ad = (N.new("ShaderNode" + n) for n in ("TexCoord", "NewGeometry", "VectorMath", "VectorMath", "VectorMath", "MapRange", "Emission", "AddShader")); su.operation, no.operation, do.operation = "SUBTRACT", "NORMALIZE", "DOT_PRODUCT"; su.inputs[0].default_value = GLINT; K.new(ge.outputs["Position"], su.inputs[1]); K.new(su.outputs[0], no.inputs[0]); K.new(tc.outputs["Reflection"], do.inputs[0]); K.new(no.outputs[0], do.inputs[1])
    ra.interpolation_type = "SMOOTHSTEP"; ra.inputs[1].default_value, ra.inputs[2].default_value, ra.inputs[4].default_value = math.cos(math.radians(11)), math.cos(math.radians(5)), 1.1; K.new(do.outputs["Value"], ra.inputs[0]); K.new(ra.outputs[0], em.inputs["Strength"]); em.inputs["Color"].default_value = (1, .90, .76, 1); K.new(x.outputs[0], ad.inputs[0]); K.new(em.outputs[0], ad.inputs[1]); K.new(ad.outputs[0], N["Material Output"].inputs["Surface"]); return M

def _mesh(sc, name, p, q, mat): me = bpy.data.meshes.new(name); me.from_pydata(p.tolist(), [], q.tolist()); me.shade_smooth(); me.materials.append(mat); o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); return o
def flat_mat(n, c, r=.6, sss=0):
    x = bpy.data.materials.new(n); x.use_nodes = True; b = x.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (*c, 1); b.inputs["Roughness"].default_value = r
    if sss: b.inputs["Subsurface Weight"].default_value = sss; b.inputs["Subsurface Radius"].default_value = (1, .4, .3); b.inputs["Subsurface Scale"].default_value = .0025
    return x
HEAD_BOX = (-.066, -.074, -.082), (.066, .092, .096)
def head_mesh(h=.0008): return hs.cached("headL", hs.head_d, *HEAD_BOX, h, open(os.path.join(setup.ROOT, "headshape.py")).read())
def build(sc, contact, frames, density=1.0, fur=True):
    """returns {name: object}. Rigid parts carry their own keys, the legs have skeletons"""
    out = leg.build(sc, contact, frames, density, fur); p, q = head_mesh(); skin = flat_mat("cat_face", (.085, .070, .066), .55, .2); H = _mesh(sc, "CatHead", p, q, skin); out["head"] = H; H.add_rest_position_attribute = True
    H.shape_key_add(name="Basis"); amp = {"half": shut(p, .5), "shut": shut(p, 1.0), "earR": turn_ear(p, -1, 15), "earL": turn_ear(p, 1, 15)}
    for n, d in amp.items(): k = H.shape_key_add(name=n); k.data.foreach_set("co", (p + d).astype(np.float32).ravel()); k.slider_min = -1.5; k.value = 0
    pn, qn = hs.cached("noseL", hs.nose_d, (-.012, -.066, -.024), (.012, -.044, -.002), .0003, inspect.getsource(hs.nose_d) + str(hs.NOSE)); out["nose"] = _mesh(sc, "CatNose", pn, qn, flat_mat("nose", (.100, .058, .052), .44, .15))
    C, R = whiskers(); hc = bpy.data.hair_curves.new("CatWhiskers"); hc.add_curves([C.shape[1]] * len(C)); hc.attributes["position"].data.foreach_set("vector", C.ravel()); attr(hc, "radius", "FLOAT", "POINT", R); hc.materials.append(flat_mat("whisker", (.62, .60, .56), .35)); w = bpy.data.objects.new("CatWhiskers", hc); sc.collection.objects.link(w); out["whiskers"] = w
    im, cm = iris_material(), cornea_material(); eyes = {}
    for s in (-1, 1):
        a, b = ball(f"CatEye{s}", hs.EYE_R - .0009), ball(f"CatCornea{s}", hs.EYE_R); a.data.materials.append(im); b.data.materials.append(cm); [sc.collection.objects.link(o) for o in (a, b)]; out[f"eye{s}"], out[f"cornea{s}"] = a, b; eyes[s] = (a, b)
    pc, qc = hs.cached("chestL", chest_d, (-.100, -.100, -.150), (.100, .065, .096), .0016, inspect.getsource(chest_d)); out["chest"] = _mesh(sc, "CatChest", pc, qc, flat_mat("cat_dark", (.040, .038, .037), .9))
    last = {}; kb = H.data.shape_keys.key_blocks; pv = im.node_tree.nodes["pupil"].outputs[0]
    def put(o, M, f):
        o.rotation_mode = "QUATERNION"; loc, q_, _ = M.decompose()
        if o.name in last and last[o.name].dot(q_) < 0: q_.negate()
        last[o.name] = q_.copy(); o.location, o.rotation_quaternion = loc, q_; o.keyframe_insert("location", frame=f); o.keyframe_insert("rotation_quaternion", frame=f)
    for f in frames:
        M = m.head_matrix(f); put(out["chest"], m.torso(f), f)
        for n in ("head", "nose", "whiskers"): put(out[n], M, f)
        for s in (-1, 1):
            c = Matrix.Translation((s * float(hs.EYE_C[0]), float(hs.EYE_C[1]), float(hs.EYE_C[2]))); q_ = Vector((0, -1, 0)).rotation_difference(eye_aim(f, s, M)); put(eyes[s][0], M @ c @ q_.to_matrix().to_4x4(), f); put(eyes[s][1], M @ c, f)
        b = m.pchip(f, m.BLINK); kb["half"].value = (REST + (1 - REST) * 2 * b if b < .5 else 2 - 2 * b); kb["shut"].value = max(0, 2 * b - 1); kb["earR"].value = m.pchip(f, m.EAR_R) / 15; kb["earL"].value = m.pchip(f, m.EAR_L) / 15; [kb[n].keyframe_insert("value", frame=f) for n in amp]
        pv.default_value = m.pchip(f, m.PUPIL); pv.keyframe_insert("default_value", frame=f)
    if fur: import coat; coat.build(sc, out, density)
    return out
