# kscene.py — deep-sea set: seabed, rocks, shipwreck, plankton, bubbles, god-ray gobo, haze, lights, render settings
import bpy, bmesh, math, os
import numpy as np
from mathutils import Vector, Matrix, Euler
from kspec import *
from kmat import G, new_mat

rng = np.random.default_rng(21)
PI = math.pi
def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def _hash(ix, iy, iz, seed):
    h = (ix * 374761393 + iy * 668265263 + iz * 1442695041 + seed * 1274126177) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF) / 65535.0
def vnoise(P, scale, seed=0):
    Q = P * scale + 31.7; I = np.floor(Q).astype(np.int64); F = Q - I; F = F * F * (3 - 2 * F); out = np.zeros(len(P))
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (F[:, 0] if dx else 1 - F[:, 0]) * (F[:, 1] if dy else 1 - F[:, 1]) * (F[:, 2] if dz else 1 - F[:, 2])
                out += w * _hash(I[:, 0] + dx, I[:, 1] + dy, I[:, 2] + dz, seed)
    return out * 2 - 1
def fbm(P, scale, seed=0):
    return (vnoise(P, scale, seed) + 0.5 * vnoise(P, scale * 2.03, seed + 1) + 0.25 * vnoise(P, scale * 4.1, seed + 2)) / 1.75

def coll(name):
    c = bpy.data.collections.get(name)
    if c is None: c = bpy.data.collections.new(name); bpy.context.scene.collection.children.link(c)
    return c
def mesh_obj(name, V, F, c, smooth=True, mat=None):
    me = bpy.data.meshes.new(name); me.from_pydata(np.asarray(V).tolist(), [], F); me.update()
    if smooth: me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    ob = bpy.data.objects.new(name, me); c.objects.link(ob)
    if mat: me.materials.append(mat)
    return ob

# ------------------------------------------------------------------ materials
def sand_mat():
    m, g, out = new_mat("env_sand"); tc = g.node("ShaderNodeTexCoord"); co = tc.outputs["Object"]
    n1, _ = g.noise(co, 1.3, 4.0); n2, _ = g.noise(co, 55.0, 3.0); n3, _ = g.noise(co, 420.0, 2.0)
    c = g.mix(n1, (0.008, 0.007, 0.006, 1), (0.026, 0.022, 0.017, 1)); c = g.mix(g.math('MULTIPLY', n2, 0.5), c, (0.040, 0.033, 0.025, 1))
    bump = g.node("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.5; bump.inputs["Distance"].default_value = 0.01
    g.put(bump.inputs["Height"], g.math('ADD', g.math('MULTIPLY', n2, 0.6), n3))
    p = g.node("ShaderNodeBsdfPrincipled"); g.put(p.inputs["Base Color"], c); p.inputs["Roughness"].default_value = 0.72
    # caustics: moving light net from the surface, drawn as light on the sand
    t = g.ctrl("time", "frame/24")
    _, wc = g.noise(co, 0.8, 2.0, w=g.math('MULTIPLY', t, 0.20))
    v = g.node("ShaderNodeTexVoronoi", feature='DISTANCE_TO_EDGE'); g.put(v.inputs["Vector"], g.vmath('ADD', co, g.vmath('SCALE', wc, scale=1.1))); v.inputs["Scale"].default_value = 1.9
    v2 = g.node("ShaderNodeTexVoronoi", feature='DISTANCE_TO_EDGE'); g.put(v2.inputs["Vector"], g.vmath('ADD', co, g.vmath('SCALE', wc, scale=-0.8))); v2.inputs["Scale"].default_value = 3.1
    n4, _ = g.noise(co, 0.45, 2.0, w=g.math('MULTIPLY', t, 0.10))
    ln = g.math('ADD', g.math('POWER', g.ss(v.outputs["Distance"], 0.0, 0.11, 1.0, 0.0), 2.0), g.math('MULTIPLY', g.math('POWER', g.ss(v2.outputs["Distance"], 0.0, 0.09, 1.0, 0.0), 2.0), 0.5))
    p.inputs["Emission Color"].default_value = (0.25, 1.0, 0.88, 1); g.put(p.inputs["Emission Strength"], g.math('MULTIPLY', g.math('MULTIPLY', ln, g.ss(n4, 0.42, 0.68)), 0.012))
    g.put(p.inputs["Normal"], bump.outputs[0]); g.put(out.inputs["Surface"], p.outputs[0]); return m
def grain_mat():
    m, g, out = new_mat("env_grain"); r = g.attr("p_rnd").outputs["Fac"]
    p = g.node("ShaderNodeBsdfPrincipled"); g.put(p.inputs["Base Color"], g.ramp(r, [(0.0, (0.07, 0.055, 0.04)), (0.8, (0.16, 0.13, 0.09)), (1.0, (0.34, 0.28, 0.20))]))
    p.inputs["Roughness"].default_value = 0.6; g.put(out.inputs["Surface"], p.outputs[0]); return m
def dust_mat(name, seed):
    """soft sand cloud: object-space noise density with a spherical falloff; node 'den' is keyed"""
    m, g, out = new_mat(name); tc = g.node("ShaderNodeTexCoord"); co = tc.outputs["Object"]
    dn = g.node("ShaderNodeValue"); dn.name = "den"; dn.outputs[0].default_value = 0.0
    n1, _ = g.noise(co, 2.6, 4.0, w=float(seed), rough=0.6)
    ln = g.node("ShaderNodeVectorMath", operation='LENGTH'); g.put(ln.inputs[0], co)
    fall = g.ss(ln.outputs["Value"], 0.25, 1.0, 1.0, 0.0)
    den = g.math('MULTIPLY', g.math('MULTIPLY', g.ss(n1, 0.36, 0.72), fall), g.math('MULTIPLY', dn.outputs[0], 7.0))
    v = g.node("ShaderNodeVolumePrincipled"); v.inputs["Color"].default_value = (0.62, 0.47, 0.30, 1); g.put(v.inputs["Density"], den); v.inputs["Anisotropy"].default_value = 0.3
    g.put(out.inputs["Volume"], v.outputs[0]); return m
def rock_mat():
    m, g, out = new_mat("env_rock"); tc = g.node("ShaderNodeTexCoord"); co = tc.outputs["Object"]
    n1, _ = g.noise(co, 2.5, 5.0); n2, _ = g.noise(co, 40.0, 4.0)
    c = g.mix(n1, (0.012, 0.012, 0.014, 1), (0.055, 0.050, 0.048, 1))
    bump = g.node("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.8; bump.inputs["Distance"].default_value = 0.03
    g.put(bump.inputs["Height"], g.math('ADD', n1, g.math('MULTIPLY', n2, 0.3)))
    p = g.node("ShaderNodeBsdfPrincipled"); g.put(p.inputs["Base Color"], c); g.put(p.inputs["Roughness"], g.ss(n2, 0.3, 0.7, 0.45, 0.8))
    g.put(p.inputs["Normal"], bump.outputs[0]); g.put(out.inputs["Surface"], p.outputs[0]); return m
def wood_mat():
    m, g, out = new_mat("env_wreck"); tc = g.node("ShaderNodeTexCoord"); n1, _ = g.noise(tc.outputs["Object"], 3.0, 5.0)
    p = g.node("ShaderNodeBsdfPrincipled"); g.put(p.inputs["Base Color"], g.mix(n1, (0.006, 0.007, 0.008, 1), (0.03, 0.028, 0.024, 1)))
    p.inputs["Roughness"].default_value = 0.85; g.put(out.inputs["Surface"], p.outputs[0]); return m
def plankton_mat():
    m, g, out = new_mat("env_plankton"); r = g.attr("p_rnd").outputs["Fac"]
    p = g.node("ShaderNodeBsdfPrincipled"); p.inputs["Base Color"].default_value = (0.75, 0.9, 0.9, 1); p.inputs["Roughness"].default_value = 0.4
    g.put(p.inputs["Emission Color"], g.ramp(r, [(0.0, (0.25, 0.9, 0.85)), (0.7, (0.6, 0.95, 1.0)), (1.0, (1.0, 0.75, 0.4))]))
    g.put(p.inputs["Emission Strength"], g.math('ADD', 0.25, g.math('MULTIPLY', g.math('POWER', r, 4.0), 4.0))); g.put(out.inputs["Surface"], p.outputs[0]); return m
def bubble_mat():
    m, g, out = new_mat("env_bubble")
    tr = g.node("ShaderNodeBsdfTransparent"); gl = g.node("ShaderNodeBsdfGlossy"); gl.inputs["Roughness"].default_value = 0.03
    gl.inputs["Color"].default_value = (0.8, 1.0, 1.0, 1)
    lw = g.node("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.45
    mx = g.node("ShaderNodeMixShader"); g.put(mx.inputs[0], g.math('ADD', g.math('MULTIPLY', lw.outputs["Facing"], 0.85), 0.05, clamp=True))
    g.put(mx.inputs[1], tr.outputs[0]); g.put(mx.inputs[2], gl.outputs[0]); g.put(out.inputs["Surface"], mx.outputs[0])
    m.surface_render_method = 'BLENDED'; m.use_transparent_shadow = True; return m
def gobo_mat():
    """caustic network that lets the surface light through as moving sheets -> god rays + dappled seabed"""
    m, g, out = new_mat("env_gobo"); tc = g.node("ShaderNodeTexCoord"); co = tc.outputs["Object"]
    t = g.ctrl("time", "frame/24")
    _, wc = g.noise(co, 0.35, 2.0, w=g.math('MULTIPLY', t, 0.22))
    v = g.node("ShaderNodeTexVoronoi", feature='DISTANCE_TO_EDGE'); g.put(v.inputs["Vector"], g.vmath('ADD', co, g.vmath('SCALE', wc, scale=1.6)))
    v.inputs["Scale"].default_value = 0.42
    n2, _ = g.noise(co, 0.18, 2.0, w=g.math('MULTIPLY', t, 0.12))
    hole = g.math('MULTIPLY', g.ss(v.outputs["Distance"], 0.03, 0.10, 1.0, 0.0), g.ss(n2, 0.38, 0.55))
    tr = g.node("ShaderNodeBsdfTransparent"); bk = g.node("ShaderNodeBsdfDiffuse"); bk.inputs["Color"].default_value = (0, 0, 0, 1)
    mx = g.node("ShaderNodeMixShader"); g.put(mx.inputs[0], hole); g.put(mx.inputs[1], bk.outputs[0]); g.put(mx.inputs[2], tr.outputs[0])
    g.put(out.inputs["Surface"], mx.outputs[0]); m.use_transparent_shadow = True; return m

# ------------------------------------------------------------------ geometry
def seabed_z(P):
    P = np.array(P, float); P[:, 2] = 0; r = np.hypot(P[:, 0], P[:, 1])
    z = 0.60 * fbm(P, 0.16, 1) * smoothstep(2.5, 10.0, r) + 0.07 * fbm(P, 0.9, 4) * smoothstep(0.9, 3.0, r) + 0.012 * fbm(P, 5.0, 7)
    return z + 0.008 * np.sin(P[:, 0] * 11 + 3.0 * vnoise(P, 0.8, 9)) - 0.02
def seabed(c):
    n = 260; L = 20.0; xs = np.linspace(-L, L, n); X, Y = np.meshgrid(xs, xs, indexing='ij')
    P = np.stack([X.ravel(), Y.ravel(), np.zeros(n * n)], 1)
    z = seabed_z(P)
    P[:, 2] = z; F = [(i * n + j, (i + 1) * n + j, (i + 1) * n + j + 1, i * n + j + 1) for i in range(n - 1) for j in range(n - 1)]
    return mesh_obj("seabed", P, F, c, mat=sand_mat())

def rocks(c, keep=None):
    mats = rock_mat(); protos = []
    for k in range(6):
        bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1.0)
        P = np.array([v.co[:] for v in bm.verts]); F = [tuple(v.index for v in f.verts) for f in bm.faces]; bm.free()
        d = 0.38 * fbm(P, 0.9, 50 + k) + 0.16 * fbm(P, 2.6, 70 + k) + 0.05 * fbm(P, 8.0, 90 + k)
        P = P * (1 + d)[:, None] * np.array([1.0, rng.uniform(0.7, 1.1), rng.uniform(0.45, 0.8)])
        me = bpy.data.meshes.new("rock%d" % k); me.from_pydata(P.tolist(), [], F); me.update()
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); me.materials.append(mats); protos.append(me)
    spots = [(-1.75, -2.55, 0.55), (1.95, -2.75, 0.50), (-2.9, -1.2, 0.8), (3.0, -0.6, 0.9), (-2.2, 1.8, 1.1), (2.4, 2.4, 1.3), (0.4, 3.4, 1.0),
             (-4.2, -3.6, 0.9), (4.4, -3.9, 0.8), (-0.9, -4.6, 0.33), (1.1, -4.9, 0.30)]
    for _ in range(90):
        a = rng.uniform(0, 2 * PI); r = rng.uniform(2.6, 16.0) ** 1.0; x, y = r * math.cos(a), r * math.sin(a)
        if abs(x) < 1.3 and y < -1.0: continue
        spots.append((x, y, rng.uniform(0.3, 1.0) * (1 + r * 0.12)))
    for i, (x, y, s) in enumerate(spots):
        if keep is not None and (np.linalg.norm(np.asarray(keep) - np.array([x, y, -0.25 * s]), axis=1) < 1.45 * s + 0.30).any(): continue
        o = bpy.data.objects.new("rock_%02d" % i, protos[i % 6]); c.objects.link(o)
        o.location = (x, y, -0.25 * s); o.scale = (s, s, s); o.rotation_euler = (rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), rng.uniform(0, 6.28))

def cyl(p0, p1, r0, r1, seg=8):
    p0, p1 = np.array(p0, float), np.array(p1, float); ax = p1 - p0; ax /= np.linalg.norm(ax)
    a = np.cross(ax, [0, 0, 1.0]); a = np.cross(ax, [1.0, 0, 0]) if np.linalg.norm(a) < 1e-3 else a; a /= np.linalg.norm(a); b = np.cross(ax, a)
    th = np.linspace(0, 2 * PI, seg, endpoint=False); ring = np.cos(th)[:, None] * a + np.sin(th)[:, None] * b
    V = np.vstack([p0 + ring * r0, p1 + ring * r1]); F = [(i, (i + 1) % seg, seg + (i + 1) % seg, seg + i) for i in range(seg)]
    F += [tuple(range(seg - 1, -1, -1)), tuple(range(seg, 2 * seg))]; return V, F

SHIP_AT = (4.6, 11.0, 0.5)
def shipwreck(c):
    parts = []
    nu, nv = 48, 18; Lh, Bh, Dh = 6.5, 1.55, 2.1
    u = np.linspace(-1, 1, nu); th = np.linspace(-PI / 2, PI / 2, nv)
    V = []
    for uu in u:
        b = Bh * (1 - abs(uu) ** 2.6) ** 0.55 * (1.0 if uu < 0 else 0.92); sheer = 0.55 * uu * uu + (0.9 * smoothstep(0.55, 1.0, uu))
        for t in th: V.append((uu * Lh, b * math.sin(t), -Dh * (math.cos(t) ** 0.75) * (1 - 0.35 * abs(uu) ** 3) + sheer))
    F = [(i * nv + j, (i + 1) * nv + j, (i + 1) * nv + j + 1, i * nv + j + 1) for i in range(nu - 1) for j in range(nv - 1)]
    F += [(i * nv, i * nv + nv - 1, (i + 1) * nv + nv - 1, (i + 1) * nv) for i in range(nu - 1)]        # deck
    parts.append((np.array(V), F))
    for (x0, x1, z0, z1, w) in ((3.6, 6.2, 0.5, 2.1, 1.25), (-6.0, -4.4, 0.3, 1.2, 0.9)):               # stern castle, forecastle
        bx = np.array([(x, y, z) for x in (x0, x1) for y in (-w, w) for z in (z0, z1)])
        parts.append((bx, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]))
    masts = [(-3.4, 7.2, 0.10, -0.05), (0.2, 9.4, 0.0, 0.06), (3.6, 5.0, -0.12, 0.02)]
    for (mx, h, tx, ty) in masts:
        top = (mx + tx * h, ty * h, 0.4 + h); parts.append(cyl((mx, 0, 0.2), top, 0.17, 0.07))
        for f, ln in ((0.45, 2.6), (0.72, 1.9), (0.92, 1.2)):
            if f * h > h - 0.4: continue
            cx, cy, cz = mx + tx * h * f, ty * h * f, 0.4 + h * f; tilt = rng.uniform(-0.25, 0.25)
            parts.append(cyl((cx, -ln, cz - ln * tilt), (cx, ln, cz + ln * tilt), 0.07, 0.05, 6))
            if rng.random() < 0.7:                                                                       # torn sail
                n = 7; S = []
                for a_ in range(n):
                    for b_ in range(n):
                        yy = -ln + 2 * ln * a_ / (n - 1); zz = -(b_ / (n - 1)) * ln * rng.uniform(0.6, 1.1) * (0.5 + 0.5 * math.sin(a_ * 1.3 + f * 9) ** 2)
                        S.append((cx + 0.25 * math.sin(b_ * 0.9) + 0.1 * rng.normal(), yy, cz + yy * tilt + zz))
                parts.append((np.array(S), [(a_ * n + b_, (a_ + 1) * n + b_, (a_ + 1) * n + b_ + 1, a_ * n + b_ + 1) for a_ in range(n - 1) for b_ in range(n - 1)]))
        for (ex, ey) in ((mx - 2.6, -1.4), (mx - 2.6, 1.4), (mx + 2.6, -1.4), (mx + 2.6, 1.4)):
            parts.append(cyl(top, (ex, ey, 0.35 + 0.55 * (ex / Lh) ** 2), 0.022, 0.022, 4))
    parts.append(cyl((-6.2, 0, 0.9), (-9.6, 0, 2.3), 0.13, 0.05)); parts.append(cyl((-9.6, 0, 2.3), (-3.4 + 0.72, -0.36, 7.6), 0.02, 0.02, 4))
    parts.append(cyl((-3.4 + 0.72, -0.36, 7.6), (0.2, 0.56, 9.8), 0.02, 0.02, 4)); parts.append(cyl((0.2, 0.56, 9.8), (3.0, 0.1, 5.4), 0.02, 0.02, 4))
    off = 0; AV = []; AF = []
    for V, F in parts: AV.append(V); AF += [tuple(i + off for i in f) for f in F]; off += len(V)
    o = mesh_obj("shipwreck", np.vstack(AV), AF, c, smooth=False, mat=wood_mat())
    o.location = SHIP_AT; o.rotation_euler = (math.radians(11), math.radians(-5), math.radians(152)); o.scale = (1.0, 1.0, 1.0)
    return o

TET = np.array([(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)], float)
TETF = [(0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)]
def plankton(c, n=11000):
    C = np.stack([rng.uniform(-7, 7, n), rng.uniform(-10, 8, n), rng.uniform(0.02, 7.5, n)], 1)
    C[: n // 3] = np.stack([rng.normal(0, 1.6, n // 3), rng.normal(-1.0, 1.9, n // 3), np.abs(rng.normal(0.9, 0.9, n // 3)) + 0.02], 1)   # denser near the kraken
    s = rng.uniform(0.0012, 0.0040, n); rot = rng.normal(size=(n, 3, 3)); rot, _ = np.linalg.qr(rot)
    V = (C[:, None, :] + s[:, None, None] * np.einsum('nij,kj->nki', rot, TET)).reshape(-1, 3)
    F = [tuple(6 * i + a for a in f) for i in range(n) for f in TETF]
    o = mesh_obj("plankton", V, F, c, smooth=True, mat=plankton_mat())
    a = o.data.attributes.new("p_rnd", 'FLOAT', 'POINT'); a.data.foreach_set('value', np.repeat(rng.random(n), 6).astype(np.float32)); return o

def bubbles(c):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    SV = np.array([v.co[:] for v in bm.verts]); SF = [tuple(v.index for v in f.verts) for f in bm.faces]; bm.free(); mat = bubble_mat(); out = []
    for k in range(7):
        n = 34; cx, cy = rng.uniform(-1.6, 1.6), rng.uniform(-2.4, 0.8)
        C = np.stack([cx + rng.normal(0, 0.35, n), cy + rng.normal(0, 0.35, n), rng.uniform(0, 5.0, n)], 1); r = rng.uniform(0.004, 0.022, n) * (1 + 1.5 * (rng.random(n) < 0.08))
        V = (C[:, None, :] + r[:, None, None] * SV[None]).reshape(-1, 3); F = [tuple(len(SV) * i + a for a in f) for i in range(n) for f in SF]
        o = mesh_obj("bubbles_%d" % k, V, F, c, mat=mat); o["rise"] = float(rng.uniform(0.35, 0.8)); out.append(o)
    return out

# ------------------------------------------------------------------ world, lights
def world():
    scn = bpy.context.scene; w = bpy.data.worlds.new("deep"); w.use_nodes = True; scn.world = w; g = G(w.node_tree)
    out = g.node("ShaderNodeOutputWorld"); bg = g.node("ShaderNodeBackground"); bg.inputs[0].default_value = (0.0008, 0.010, 0.014, 1); bg.inputs[1].default_value = 1.0
    g.put(out.inputs["Surface"], bg.outputs[0])
    sc = g.node("ShaderNodeVolumeScatter"); sc.inputs["Color"].default_value = (0.55, 0.92, 1.0, 1); sc.inputs["Density"].default_value = 0.019; sc.inputs["Anisotropy"].default_value = 0.55; sc.name = "haze"
    ab = g.node("ShaderNodeVolumeAbsorption"); ab.inputs["Color"].default_value = (0.25, 0.75, 0.85, 1); ab.inputs["Density"].default_value = 0.050
    add = g.node("ShaderNodeAddShader"); g.put(add.inputs[0], sc.outputs[0]); g.put(add.inputs[1], ab.outputs[0]); g.put(out.inputs["Volume"], add.outputs[0])
    return w

def light(name, kind, loc, target, energy, color, c, size=0.5, spot=60, shadow=True, vol=1.0):
    L = bpy.data.lights.new(name, kind); L.energy = energy; L.color = color; L.use_shadow = shadow; L.volume_factor = vol
    if kind == 'SPOT': L.spot_size = math.radians(spot); L.spot_blend = 0.35; L.shadow_soft_size = size
    elif kind == 'AREA': L.size = size
    elif kind == 'POINT': L.shadow_soft_size = size
    o = bpy.data.objects.new(name, L); c.objects.link(o); o.location = loc
    if target is not None: o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return o

def lights(c):
    out = {}
    for i in range(12):                                                    # god rays: narrow shafts from the surface
        x = rng.uniform(-6.0, 6.0); y = rng.uniform(-1.5, 10.0)
        o = light("L_ray%02d" % i, 'SPOT', (x + 1.2, y + 4.0, 17.0), (x * 0.8, y - 1.5, 0), rng.uniform(12000, 30000), (0.42, 1.0, 0.92), c,
                  size=0.05, spot=rng.uniform(3.0, 8.5), vol=1.0)
        o.data.spot_blend = 0.85; o.data.specular_factor = 0.45; o["base"] = float(o.data.energy); o["ph"] = float(rng.uniform(0, 6.28))
    out["back"] = light("L_back", 'SPOT', (-2.4, 6.6, 9.6), (0, 0, 1.2), 13500, (0.35, 0.95, 1.0), c, size=0.4, spot=38, vol=0.12)
    out["warm"] = light("L_warm", 'AREA', (0.5, -1.7, 0.12), (0, -0.1, 1.0), 40, (1.0, 0.42, 0.10), c, size=1.6, vol=0.0)
    out["warm"].data.shape = 'DISK'; out["warm"].data.specular_factor = 0.25
    out["fill"] = light("L_fill", 'AREA', (2.5, -5.0, 2.5), (0, 0, 1.0), 5, (0.10, 0.35, 0.55), c, size=5.0, vol=0.0)
    out["ship"] = light("L_ship", 'SPOT', (SHIP_AT[0] + 2.5, SHIP_AT[1] + 12.0, 12.0), (SHIP_AT[0], SHIP_AT[1], 3.5), 22000, (0.30, 0.90, 1.0), c, size=1.0, spot=42, vol=1.6)
    out["ship"].data.diffuse_factor = 0.0; out["ship"].data.specular_factor = 0.0
    out["key"] = light("L_key", 'SPOT', (-2.2, -2.6, 3.6), (0, 0, 1.1), 420, (0.75, 0.95, 1.0), c, size=0.6, spot=45, vol=0.0)
    s = bpy.data.lights.new("L_top", 'SUN'); s.energy = 0.03; s.color = (0.25, 0.85, 0.9); s.volume_factor = 0.0; s.angle = 0.6
    so = bpy.data.objects.new("L_top", s); c.objects.link(so); so.rotation_euler = (math.radians(12), 0, 0); out["top"] = so
    return out

GLOW_LIGHTS = [("body", (0, 0.35, 0), 3.0, (1.0, 0.42, 0.08), 0.25), ("mantle", (0, 0.2, 0), 1.0, (1.0, 0.15, 0.45), 0.05)] + \
              [("T%d_05" % t, (0, 0.5, 0), 0.9, [(1.0, 0.45, 0.08), (0.05, 0.85, 0.8), (0.55, 0.15, 1.0), (1.0, 0.2, 0.4)][t % 4], 0.55) for t in range(8)] + \
              [("T%d_12" % t, (0, 0.5, 0), 0.35, (1.0, 0.45, 0.08), 0.80) for t in range(8)]
def glow_lights(c):
    rig = bpy.data.objects["rig"]; out = []
    for i, (bone, off, en, colr, wave) in enumerate(GLOW_LIGHTS):
        L = bpy.data.lights.new("G_%s" % bone, 'POINT'); L.energy = en; L.color = colr; L.use_shadow = False; L.shadow_soft_size = 0.12; L.volume_factor = 1.6
        o = bpy.data.objects.new("G_%s" % bone, L); c.objects.link(o); o.parent = rig; o.parent_type = 'BONE'; o.parent_bone = bone
        o.location = (0, -rig.data.bones[bone].length * 0.5, 0); o["base"] = float(en); o["wave"] = float(wave); out.append(o)
    return out

def burst(c, name, center, spread, height, n=2400, seed=0, push=(0, 0, 0), size=1.0):
    """sand grains thrown up: basis = lying on the ground, key 'throw' = cloud, key 'fall' = settling. Animated by key values."""
    r = np.random.default_rng(seed); cx, cy = center; gz = float(seabed_z(np.array([[cx, cy, 0.0]]))[0])
    a = r.uniform(0, 2 * PI, n); rad0 = spread * 0.30 * np.sqrt(r.random(n))
    P0 = np.stack([cx + rad0 * np.cos(a), cy + rad0 * np.sin(a), np.full(n, gz - 0.05)], 1)
    a1 = a + r.normal(0, 0.35, n); rad1 = spread * (0.25 + 1.05 * r.random(n) ** 0.7); h = height * r.random(n) ** 1.5 * (1.15 - 0.45 * rad1 / (1.3 * spread))
    P1 = np.stack([cx + rad1 * np.cos(a1), cy + rad1 * np.sin(a1), gz + 0.02 + h], 1) + np.array(push)[None] * r.random(n)[:, None] ** 0.6
    P2 = P0 + np.stack([r.normal(0, 0.06, n), r.normal(0, 0.06, n), -0.32 * h], 1)
    sz = size * r.uniform(0.0008, 0.0026, n) * (1 + (2.2 if size == 1.0 else 0.5) * (r.random(n) < 0.03)); rot, _ = np.linalg.qr(r.normal(size=(n, 3, 3)))
    off = (sz[:, None, None] * np.einsum('nij,kj->nki', rot, TET))
    F = [tuple(6 * i + q for q in f) for i in range(n) for f in TETF]
    o = mesh_obj(name, (P0[:, None, :] + off).reshape(-1, 3), F, c, smooth=False, mat=grain_mat())
    at = o.data.attributes.new("p_rnd", 'FLOAT', 'POINT'); at.data.foreach_set('value', np.repeat(r.random(n), 6).astype(np.float32))
    o.shape_key_add(name="Basis")
    for nm, Pk in (("throw", P1), ("fall", P2)):
        k = o.shape_key_add(name=nm); k.data.foreach_set("co", (Pk[:, None, :] + off).reshape(-1).astype(np.float32)); k.slider_max = 3.0; k.value = 0.0
    return o

def dust(c, name):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
    V = [v.co[:] for v in bm.verts]; F = [tuple(v.index for v in f.verts) for f in bm.faces]; bm.free()
    o = mesh_obj(name, V, F, c, mat=dust_mat("env_" + name, len(bpy.data.materials))); return o

def build_env(keep=None):
    c = coll("env")
    seabed(c); rocks(c, keep); shipwreck(c); plankton(c); bubbles(c); world(); lights(c); glow_lights(coll("glow"))

# ------------------------------------------------------------------ render settings
def setup_render(engine='EEVEE', samples=None, scale=100):
    scn = bpy.context.scene; r = scn.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = 1080, 1350, scale; r.fps = FPS
    r.image_settings.file_format = 'PNG'; r.film_transparent = False
    scn.view_settings.gamma = 0.84; scn.view_settings.exposure = 0.15       # deeper blacks, the glow keeps its punch
    for vt in ('Standard',):
        try: scn.view_settings.view_transform = vt; break
        except Exception: pass
    for lk in ('None',):
        try: scn.view_settings.look = lk; break
        except Exception: pass
    if engine == 'EEVEE':
        r.engine = 'BLENDER_EEVEE'; e = scn.eevee
        e.taa_render_samples = samples or 32; e.use_raytracing = True
        try:
            e.ray_tracing_options.resolution_scale = '2'; e.ray_tracing_options.trace_max_roughness = 0.5; e.use_fast_gi = True
        except Exception as ex: print("rt opts", ex)
        e.use_volumetric_shadows = True; e.volumetric_tile_size = '4'; e.volumetric_samples = 96; e.volumetric_start = 0.05; e.volumetric_end = 60.0
        e.volumetric_sample_distribution = 0.85; e.use_shadows = True; e.shadow_ray_count = 2; e.shadow_step_count = 6
        r.use_motion_blur = True; r.motion_blur_shutter = 0.5; e.motion_blur_steps = 1
        e.use_bokeh_jittered = True; e.bokeh_max_size = 100
    else:
        r.engine = 'CYCLES'; cy = scn.cycles
        cp = bpy.context.preferences.addons['cycles'].preferences; cp.compute_device_type = 'METAL'; cp.get_devices()
        for d in cp.devices: d.use = (d.type == 'METAL')
        cy.device = 'GPU'; cy.samples = samples or 64; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.03
        cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'
        try: cy.denoising_use_gpu = True
        except Exception: pass
        cy.max_bounces = 6; cy.diffuse_bounces = 2; cy.glossy_bounces = 3; cy.transmission_bounces = 4; cy.volume_bounces = 0; cy.transparent_max_bounces = 8
        cy.volume_step_rate = 4.0; cy.sample_clamp_indirect = 6.0; cy.sample_clamp_direct = 0
        r.use_motion_blur = True; r.motion_blur_shutter = 0.5; r.use_persistent_data = True
