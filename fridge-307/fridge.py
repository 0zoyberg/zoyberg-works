"""Everything that is not the cat: liner, glass shelf, food, door, lamp, kitchen, clock. All geometry and textures are made here by code."""
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, Matrix, noise
import setup, layout as L
RNG = np.random.default_rng(1207)

# ---------------------------------------------------------------- helpers
def new_mat(n):
    m = bpy.data.materials.new(n); m.use_nodes = True; return m, m.node_tree.nodes, m.node_tree.links
def plain(n, col, rough=.5, bump=0, scale=300, var=0, **kw):
    """principled with a little noise in colour, gloss and height: nothing in a real fridge is perfectly even"""
    m, N, K = new_mat(n); b = N["Principled BSDF"]; b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough
    for k, v in kw.items(): b.inputs[k.replace("_", " ")].default_value = v
    if bump or var:
        tc = N.new("ShaderNodeTexCoord"); t = N.new("ShaderNodeTexNoise"); t.inputs["Scale"].default_value, t.inputs["Detail"].default_value = scale, 4; K.new(tc.outputs["Object"], t.inputs["Vector"])
        if bump: bp = N.new("ShaderNodeBump"); bp.inputs["Distance"].default_value = bump; K.new(t.outputs["Fac"], bp.inputs["Height"]); K.new(bp.outputs[0], b.inputs["Normal"])
        if var:
            t2 = N.new("ShaderNodeTexNoise"); t2.inputs["Scale"].default_value, t2.inputs["Detail"].default_value = 14, 5; K.new(tc.outputs["Object"], t2.inputs["Vector"])
            r = N.new("ShaderNodeMapRange"); r.inputs[1].default_value, r.inputs[2].default_value, r.inputs[3].default_value, r.inputs[4].default_value = .3, .7, 1 - var, 1 + var * .3
            K.new(t2.outputs["Fac"], r.inputs[0]); v = N.new("ShaderNodeVectorMath"); v.operation = "SCALE"; v.inputs[0].default_value = col; K.new(r.outputs[0], v.inputs["Scale"]); K.new(v.outputs[0], b.inputs["Base Color"])
            r2 = N.new("ShaderNodeMapRange"); r2.inputs[1].default_value, r2.inputs[2].default_value, r2.inputs[3].default_value, r2.inputs[4].default_value = .3, .7, max(.04, rough - .1 * min(1, var * 6)), rough + .12 * min(1, var * 6); K.new(t2.outputs["Fac"], r2.inputs[0]); K.new(r2.outputs[0], b.inputs["Roughness"])
    return m
def emit(n, col, s):
    m, N, K = new_mat(n); N.remove(N["Principled BSDF"]); e = N.new("ShaderNodeEmission"); e.inputs[0].default_value = (*col, 1); e.inputs[1].default_value = s; K.new(e.outputs[0], N["Material Output"].inputs[0]); return m
class Kit:
    def __init__(s, sc): s.sc = sc; s.objs = {}
    def add(s, n, bm, m, coll=None, bevel=0, smooth=True, parent=None):
        me = bpy.data.meshes.new(n); bm.to_mesh(me); bm.free(); return s.mesh(n, me, m, coll, bevel, smooth, parent)
    def mesh(s, n, me, m, coll=None, bevel=0, smooth=True, parent=None):
        o = bpy.data.objects.new(n, me); (coll or s.sc.collection).objects.link(o); s.objs[n] = o
        if m: me.materials.append(m)
        if smooth: me.shade_smooth()
        if bevel: b = o.modifiers.new("Bevel", "BEVEL"); b.width, b.segments, b.limit_method = bevel, 3, "ANGLE"; w = o.modifiers.new("WN", "WEIGHTED_NORMAL"); w.keep_sharp = True
        if parent:
            for v in me.vertices: v.co -= parent.location
            o.parent = parent
        return o
    def box(s, n, b, m, bevel=.002, **k):
        bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
        for v in bm.verts: v.co = Vector((b[0] + (v.co.x + .5) * (b[1] - b[0]), b[2] + (v.co.y + .5) * (b[3] - b[2]), b[4] + (v.co.z + .5) * (b[5] - b[4])))
        return s.add(n, bm, m, bevel=bevel, **k)
    def lathe(s, n, c, prof, m, N=72, wob=0, **k):
        bm = bmesh.new(); rs = [[bm.verts.new((c[0] + r * math.cos(2 * math.pi * i / N) * (1 + wob * math.sin(i * .7)), c[1] + r * math.sin(2 * math.pi * i / N), z)) for i in range(N)] for r, z in prof]
        for p, q in zip(rs, rs[1:]):
            for i in range(N): bm.faces.new((p[i], p[(i + 1) % N], q[(i + 1) % N], q[i]))
        for r in (rs[0], rs[-1]): bm.faces.new(r)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces); return s.add(n, bm, m, **k)
    def grid(s, n, X, m, **k):
        a, b = X.shape[:2]; idx = np.arange(a * b).reshape(a, b); q = np.stack([idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:]], -1).reshape(-1, 4)
        me = bpy.data.meshes.new(n); me.from_pydata(X.reshape(-1, 3).tolist(), [], q.tolist()); return s.mesh(n, me, m, **k)
    def blobs(s, n, P, R, m, sub=1, squash=1.0, normals=None, jitter=0, **k):
        """many small spheres joined into one mesh: drops, crumbs, frost"""
        bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1); v0 = np.array([v.co for v in bm.verts]); f0 = np.array([[v.index for v in f.verts] for f in bm.faces]); bm.free(); C = len(P); R = np.asarray(R); R = R if R.ndim == 2 else np.repeat(R[:, None], 3, 1)
        V = np.repeat(v0[None], C, 0)
        if jitter: V = V * (1 + jitter * (RNG.random(V.shape[:2]) - .5))[..., None]
        V = V * R[:, None, :]
        if normals is not None:                                                     # flatten along the surface normal
            d = np.einsum("cvi,ci->cv", V, normals); V = V - (1 - squash) * d[..., None] * normals[:, None, :]
        V = V + np.asarray(P)[:, None, :]; F = (f0[None] + (np.arange(C) * len(v0))[:, None, None]).reshape(-1, 3)
        me = bpy.data.meshes.new(n); me.from_pydata(V.reshape(-1, 3).tolist(), [], F.tolist()); return s.mesh(n, me, m, **k)

def image(n, arr):
    h, w = arr.shape[:2]; im = bpy.data.images.new(n, w, h, alpha=False, float_buffer=False); im.colorspace_settings.name = "Non-Color"
    if arr.shape[2] == 3: arr = np.concatenate([arr, np.ones((h, w, 1), np.float32)], -1)
    im.pixels.foreach_set(np.clip(arr, 0, 1).astype(np.float32).ravel()); im.update(); im.pack(); return im
def blur(a, k):
    c = np.exp(-np.linspace(-2, 2, 2 * k + 1) ** 2); c /= c.sum()
    for ax in (0, 1): a = np.apply_along_axis(lambda v: np.convolve(v, c, "same"), ax, a) if a.shape[ax] < 700 else sum(w * np.roll(a, i - k, ax) for i, w in enumerate(c))
    return a
def cloud(h, w, cells, seed):
    r = np.random.default_rng(seed); g = r.random((cells + 2, cells + 2)); y, x = np.linspace(0, cells, h, endpoint=False), np.linspace(0, cells, w, endpoint=False); i, j = y.astype(int), x.astype(int); u, v = (y - i)[:, None], (x - j)[None]; u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
    return (g[i][:, j] * (1 - u) * (1 - v) + g[i + 1][:, j] * u * (1 - v) + g[i][:, j + 1] * (1 - u) * v + g[i + 1][:, j + 1] * u * v).astype(np.float32)

RING_C, RING_R = (0.068, 0.236), 0.0325
def shelf_image():
    """red: dried milk and film, green: scratches, blue: greasy smears. 0.13 mm per pixel"""
    W, H = 4096, 3490; sx, sy = .54 / W, .46 / H; R, G, B = (np.zeros((H, W), np.float32) for _ in range(3)); r = np.random.default_rng(5)
    def line(x, y, ang, ln, curve, a, dst):
        n = int(ln / sx * 1.3) + 2; t = np.linspace(0, 1, n); th = ang + curve * (t - .5); px = x + np.cumsum(np.cos(th)) * ln / n; py = y + np.cumsum(np.sin(th)) * ln / n
        i, j = (py / sy).astype(int), ((px + .27) / sx).astype(int); m = (i >= 0) & (i < H) & (j >= 0) & (j < W); al = a * np.minimum(1, 5 * np.minimum(t, 1 - t)) * (.55 + .45 * np.sin(t * r.uniform(5, 40) + r.uniform(0, 6))); np.maximum.at(dst, (i[m], j[m]), al[m].astype(np.float32))
    for _ in range(520): line(r.uniform(-.27, .27), r.uniform(0, .46), r.normal(math.pi / 2, .35) if r.random() < .6 else r.uniform(0, math.pi), r.uniform(.004, .05), r.normal(0, .25), r.uniform(.12, .55), G)
    for _ in range(26): line(r.uniform(-.2, .2), r.uniform(.03, .40), r.normal(math.pi / 2, .3), r.uniform(.05, .13), r.normal(0, .2), r.uniform(.25, .6), G)
    y, x = np.mgrid[0:H, 0:W].astype(np.float32); x, y = x * sx - .27, y * sy
    for (cx, cy), rad, w, a in ((RING_C, RING_R, .0011, .13),):
        q = np.hypot(x - cx, y - cy); th = np.arctan2(y - cy, x - cx); brk = np.clip(1.9 * (.50 + .50 * np.sin(th * 4 + 1 + .8 * np.sin(th)) + .20 * np.sin(th * 11) + .15 * np.sin(th * 23)), 0, 1); wd = w * (1 + .45 * np.sin(th * 5) + .3 * np.sin(th * 13)); R = np.maximum(R, a * brk * np.exp(-((q - rad) / wd) ** 2)); R = np.maximum(R, .022 * np.clip((rad - q) / .003, 0, 1) * (.5 + cloud(H, W, 40, 8)))
    f = cloud(H, W, 5, 1) * .5 + cloud(H, W, 17, 2) * .3 + cloud(H, W, 60, 3) * .2; wipe = cloud(H, W, 9, 4); sweep = .5 + .5 * np.sin((np.hypot(x + .35, y + .25) + .02 * wipe) * 420); B = np.clip((f - .40) * 1.5, 0, 1) * (.55 + .45 * sweep)
    R = np.maximum(R, .012 * np.clip((f - .45) * 3, 0, 1)); return image("shelf_dirt", np.stack([R, G, B], -1))
def print_image(seed, n=512):
    """a cluster of fingerprints: curved ridges inside soft ovals"""
    y, x = np.mgrid[0:n, 0:n].astype(np.float32) / n; r = np.random.default_rng(seed); out = np.zeros((n, n), np.float32)
    for _ in range(5):
        cx, cy, a = r.uniform(.2, .8), r.uniform(.15, .85), r.normal(0, .5); u, v = (x - cx) * math.cos(a) + (y - cy) * math.sin(a), -(x - cx) * math.sin(a) + (y - cy) * math.cos(a); q = np.hypot(u / .10, v / .14); rid = .5 + .5 * np.sin(np.hypot(u, v * .7 + .05 + .04 * np.sin(u * 20)) * 330); out = np.maximum(out, r.uniform(.5, 1) * np.clip(1.25 - q, 0, 1) ** .6 * (.35 + .65 * rid) * (.5 + .5 * cloud(n, n, 9, int(r.integers(99)))))
    return image(f"prints{seed}", np.repeat(out[..., None], 3, -1))

# ---------------------------------------------------------------- materials that need care
def outer(N, K, ior):
    """mirror share of the outer faces only: rays inside thin glass must not be trapped"""
    fr = N.new("ShaderNodeFresnel"); fr.inputs[0].default_value = ior; ge = N.new("ShaderNodeNewGeometry"); iv = N.new("ShaderNodeMath"); iv.operation = "SUBTRACT"; iv.inputs[0].default_value = 1; K.new(ge.outputs["Backfacing"], iv.inputs[1]); mu = N.new("ShaderNodeMath"); mu.operation = "MULTIPLY"; K.new(fr.outputs[0], mu.inputs[0]); K.new(iv.outputs[0], mu.inputs[1]); return mu.outputs[0]
def glass_shelf():
    """thin glass: clear, green, with a mirror at low angles, plus the dirt that makes it visible. No refraction, so it stays quick and clean"""
    m, N, K = new_mat("shelf_glass"); N.remove(N["Principled BSDF"]); tc = N.new("ShaderNodeTexCoord"); mp = N.new("ShaderNodeMapping"); mp.inputs["Location"].default_value = (.5, 0, 0); mp.inputs["Scale"].default_value = (1 / .54, 1 / .46, 1); K.new(tc.outputs["Object"], mp.inputs[0])
    im = N.new("ShaderNodeTexImage"); im.image = shelf_image(); K.new(mp.outputs[0], im.inputs[0]); s = N.new("ShaderNodeSeparateColor"); tp = N.new("ShaderNodeNewGeometry"); sx = N.new("ShaderNodeSeparateXYZ"); K.new(tp.outputs["True Normal"], sx.inputs[0]); gt = N.new("ShaderNodeMath"); gt.operation = "GREATER_THAN"; gt.inputs[1].default_value = .5; K.new(sx.outputs[2], gt.inputs[0]); bf = N.new("ShaderNodeMath"); bf.operation = "SUBTRACT"; bf.inputs[0].default_value = 1; K.new(tp.outputs["Backfacing"], bf.inputs[1])
    tf = N.new("ShaderNodeMath"); tf.operation = "MULTIPLY"; K.new(gt.outputs[0], tf.inputs[0]); K.new(bf.outputs[0], tf.inputs[1]); vs = N.new("ShaderNodeVectorMath"); vs.operation = "SCALE"; K.new(im.outputs[0], vs.inputs[0]); K.new(tf.outputs[0], vs.inputs["Scale"]); K.new(vs.outputs[0], s.inputs[0])      # dirt lies on the upper face only
    tr = N.new("ShaderNodeBsdfTransparent"); tr.inputs[0].default_value = (.86, .94, .90, 1); gl = N.new("ShaderNodeBsdfGlossy"); ro = N.new("ShaderNodeMapRange"); ro.inputs[3].default_value, ro.inputs[4].default_value = .03, .06; K.new(s.outputs[2], ro.inputs[0]); K.new(ro.outputs[0], gl.inputs["Roughness"])
    m1 = N.new("ShaderNodeMixShader"); K.new(outer(N, K, 1.52), m1.inputs[0]); K.new(tr.outputs[0], m1.inputs[1]); K.new(gl.outputs[0], m1.inputs[2])
    df = N.new("ShaderNodeBsdfDiffuse"); df.inputs[0].default_value = (.60, .66, .63, 1); mk = N.new("ShaderNodeBsdfDiffuse"); mk.inputs[0].default_value = (.70, .68, .63, 1)
    hz = N.new("ShaderNodeMath"); hz.operation = "MULTIPLY_ADD"; hz.inputs[1].default_value, hz.inputs[2].default_value = .006, .050; K.new(s.outputs[2], hz.inputs[0]); m2 = N.new("ShaderNodeMixShader"); K.new(hz.outputs[0], m2.inputs[0]); K.new(m1.outputs[0], m2.inputs[1]); K.new(df.outputs[0], m2.inputs[2])
    ad = N.new("ShaderNodeMath"); ad.operation = "MULTIPLY_ADD"; ad.inputs[1].default_value = .30; ad.use_clamp = True; K.new(s.outputs[1], ad.inputs[0]); K.new(s.outputs[0], ad.inputs[2]); m3 = N.new("ShaderNodeMixShader"); K.new(ad.outputs[0], m3.inputs[0]); K.new(m2.outputs[0], m3.inputs[1]); K.new(mk.outputs[0], m3.inputs[2]); K.new(m3.outputs[0], N["Material Output"].inputs[0]); return m
def thin_glass(n, tint=(.93, .97, .95), haze=.05, mist=0):
    m, N, K = new_mat(n); N.remove(N["Principled BSDF"]); tr = N.new("ShaderNodeBsdfTransparent"); tr.inputs[0].default_value = (*tint, 1); gl = N.new("ShaderNodeBsdfGlossy"); gl.inputs["Roughness"].default_value = .04;     m1 = N.new("ShaderNodeMixShader"); K.new(outer(N, K, 1.5), m1.inputs[0]); K.new(tr.outputs[0], m1.inputs[1]); K.new(gl.outputs[0], m1.inputs[2]); df = N.new("ShaderNodeBsdfDiffuse"); df.inputs[0].default_value = (.85, .88, .88, 1); m2 = N.new("ShaderNodeMixShader"); m2.inputs[0].default_value = haze
    if mist:
        tc = N.new("ShaderNodeTexCoord"); t = N.new("ShaderNodeTexNoise"); t.inputs["Scale"].default_value, t.inputs["Detail"].default_value = 38, 6; mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1, 1, .35); K.new(tc.outputs["Object"], mp.inputs[0]); K.new(mp.outputs[0], t.inputs["Vector"]); r = N.new("ShaderNodeMapRange"); r.inputs[1].default_value, r.inputs[2].default_value, r.inputs[3].default_value, r.inputs[4].default_value = .38, .66, haze, mist; K.new(t.outputs["Fac"], r.inputs[0]); K.new(r.outputs[0], m2.inputs[0])
    K.new(m1.outputs[0], m2.inputs[1]); K.new(df.outputs[0], m2.inputs[2]); K.new(m2.outputs[0], N["Material Output"].inputs[0]); return m
def water():
    m, N, K = new_mat("drops"); N.remove(N["Principled BSDF"]); g = N.new("ShaderNodeBsdfGlass"); g.inputs["IOR"].default_value = 1.33; g.inputs["Roughness"].default_value = .0; tr = N.new("ShaderNodeBsdfTransparent"); lp = N.new("ShaderNodeLightPath"); mx = N.new("ShaderNodeMixShader"); K.new(lp.outputs["Is Shadow Ray"], mx.inputs[0]); K.new(g.outputs[0], mx.inputs[1]); K.new(tr.outputs[0], mx.inputs[2]); K.new(mx.outputs[0], N["Material Output"].inputs[0]); return m

def mathn(N, K):
    def ma(op, a, b_=None, c=None, cl=False):
        x = N.new("ShaderNodeMath"); x.operation = op; x.use_clamp = cl
        for i, v in enumerate((a, b_, c)):
            if v is None: continue
            if isinstance(v, (int, float)): x.inputs[i].default_value = v
            else: K.new(v, x.inputs[i])
        return x.outputs[0]
    return ma
def fill(n, col, level, glass=(.90, .92, .90), crust=None, at=None):
    """a bottle: liquid up to a level, clear glass above it. Or a full squeeze bottle with dried sauce under the cap"""
    m, N, K = new_mat(n); ma = mathn(N, K); b = N["Principled BSDF"]; b.inputs["Roughness"].default_value = .16; b.inputs["Coat Weight"].default_value = .4; tc = N.new("ShaderNodeTexCoord"); sp = N.new("ShaderNodeSeparateXYZ"); K.new(tc.outputs["Object"], sp.inputs[0]); mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1, 1, .22); K.new(tc.outputs["Object"], mp.inputs[0])
    t = N.new("ShaderNodeTexNoise"); t.inputs["Scale"].default_value, t.inputs["Detail"].default_value = 170, 5; K.new(mp.outputs[0], t.inputs["Vector"]); t2 = N.new("ShaderNodeTexNoise"); t2.inputs["Scale"].default_value = 30; K.new(tc.outputs["Object"], t2.inputs["Vector"])
    mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.inputs[6].default_value = (*col, 1); mx.inputs[7].default_value = (*(crust or [c * .6 for c in col]), 1); K.new(mx.outputs[2], b.inputs["Base Color"]); K.new(ma("ADD", .12, ma("MULTIPLY", t2.outputs["Fac"], .22)), b.inputs["Roughness"])
    if crust: K.new(ma("MULTIPLY", ma("SUBTRACT", t.outputs["Fac"], .52), ma("MULTIPLY", 7, ma("DIVIDE", ma("SUBTRACT", sp.outputs[2], at[0]), at[1] - at[0], cl=True)), cl=True), mx.inputs[0]); return m
    K.new(ma("MULTIPLY", t2.outputs["Fac"], .4), mx.inputs[0]); tr = N.new("ShaderNodeBsdfTransparent"); tr.inputs[0].default_value = (*glass, 1); gl = N.new("ShaderNodeBsdfGlossy"); gl.inputs["Roughness"].default_value = .06; m1, m2 = N.new("ShaderNodeMixShader"), N.new("ShaderNodeMixShader"); K.new(ma("ADD", outer(N, K, 1.5), .02), m1.inputs[0]); K.new(tr.outputs[0], m1.inputs[1]); K.new(gl.outputs[0], m1.inputs[2])
    film = ma("MULTIPLY", ma("SUBTRACT", t2.outputs["Fac"], .5, cl=True), .30); K.new(ma("MAXIMUM", ma("LESS_THAN", sp.outputs[2], level), film), m2.inputs[0]); K.new(m1.outputs[0], m2.inputs[1]); K.new(b.outputs[0], m2.inputs[2]); K.new(m2.outputs[0], N["Material Output"].inputs[0]); return m
def paper(n, col, z0, z1):
    """a worn paper label: a muted band, rubbed edges, a few stains, nothing to read"""
    m, N, K = new_mat(n); ma = mathn(N, K); b = N["Principled BSDF"]; b.inputs["Roughness"].default_value = .62; tc = N.new("ShaderNodeTexCoord"); sp = N.new("ShaderNodeSeparateXYZ"); K.new(tc.outputs["Object"], sp.inputs[0]); t = N.new("ShaderNodeTexNoise"); t.inputs["Scale"].default_value, t.inputs["Detail"].default_value = 60, 6; K.new(tc.outputs["Object"], t.inputs["Vector"]); u = ma("DIVIDE", ma("SUBTRACT", sp.outputs[2], z0), z1 - z0)
    band = ma("MULTIPLY", ma("LESS_THAN", ma("ABSOLUTE", ma("SUBTRACT", u, .72)), .11), ma("ADD", .55, ma("MULTIPLY", t.outputs["Fac"], .5))); a = N.new("ShaderNodeMix"); a.data_type = "RGBA"; a.inputs[6].default_value = (*[c * .8 for c in col], 1); a.inputs[7].default_value = ({"s": (.12, .16, .12), "k": (.30, .055, .04), "v": (.16, .10, .06)}.get(n[0], (.15, .16, .2)) + (1,)); K.new(band, a.inputs[0])
    c = N.new("ShaderNodeMix"); c.data_type = "RGBA"; c.inputs[7].default_value = (.26, .20, .13, 1); K.new(a.outputs[2], c.inputs[6]); K.new(ma("MULTIPLY", ma("SUBTRACT", t.outputs["Fac"], .56), 4, cl=True), c.inputs[0]); K.new(c.outputs[2], b.inputs["Base Color"]); return m

# ---------------------------------------------------------------- parts
def liner(k):
    x0, x1, y0, y1, z0, z1 = L.IN; white = plain("liner", (.42, .415, .39), .36, bump=.00012, scale=700, var=.03)
    zs = np.unique(np.concatenate([np.linspace(z0, z1, 60)] + [c + np.linspace(-.0065, .0065, 9) for c in np.arange(-.2975, .31, .035)])); zs = zs[(zs >= z0) & (zs <= z1)]
    ys = np.concatenate([np.linspace(0, .43, 24), np.linspace(.436, .456, 8), np.linspace(.462, .490, 6)]); lip = [(-.0004, .4925), (-.0018, .4955), (-.0045, .4982), (-.0085, .4996), (-.0275, .5000)]
    rib = np.zeros_like(zs)
    for c in np.arange(-.2975, .31, .035): rib = np.maximum(rib, .0032 * np.clip(np.cos(np.clip((zs - c) / .0062, -1, 1) * math.pi / 2), 0, 1) ** .7)
    for side in (-1, 1):
        G = np.zeros((len(zs), len(ys) + len(lip), 3))
        for j, y in enumerate(ys): f = 1 - np.clip((y - .436) / .020, 0, 1); f = f * f * (3 - 2 * f); G[:, j] = np.stack([side * (.27 - rib * f), np.full(len(zs), y), zs], -1)
        for j, (dx, y) in enumerate(lip): G[:, len(ys) + j] = np.stack([np.full(len(zs), side * (.27 - dx)), np.full(len(zs), y), zs], -1)
        k.grid("wall_L" if side < 0 else "wall_R", G if side < 0 else G[::-1], white)
    for n, z, s in (("ceiling", z1, 1), ("base", z0, -1)):
        yy = np.concatenate([ys, [q[1] for q in lip]]); dz = np.concatenate([np.zeros(len(ys)), [-q[0] for q in lip]]); xs = np.linspace(-.2985, .2985, 30); G = np.stack(np.broadcast_arrays(xs[:, None], yy[None], (z + s * dz)[None]), -1).copy(); k.grid(n, G if s > 0 else G[::-1], white)
    k.box("back", (-.30, .30, -.02, -.0002, -.33, .35), white, 0)
    shell = plain("shell", (.55, .55, .55), .4); k.box("shell_L", (-.33, -.2990, 0, .4985, -.35, .37), shell, .003); k.box("shell_R", (.2990, .33, 0, .4985, -.35, .37), shell, .003); k.box("shell_T", (-.33, .33, 0, .4985, .3500, .39), shell, .003); k.box("shell_B", (-.33, .33, 0, .4985, -.37, -.3300), shell, .003)
    for s in (-1, 1): k.box(f"ledge{s}", (min(s * .2700, s * .2560), max(s * .2700, s * .2560), .0, .4400, -.0135, -.0054), white, .002)
    hood = plain("lampcover", (.80, .79, .75), .4); a = L.LAMP_BOX                      # the housing keeps the light out of the kitchen and off the ceiling
    k.box("hood_F", (a[0], a[1], a[3] - .003, a[3], a[4], a[5]), hood, .001); k.box("hood_B", (a[0], a[1], a[2], a[2] + .003, a[4], a[5]), hood, .001)
    for s, (p, q) in enumerate(((a[0], a[0] + .003), (a[1] - .003, a[1]))): k.box(f"hood_S{s}", (p, q, a[2] + .0032, a[3] - .0032, a[4], a[5]), hood, .001)
    k.box("hood_tab", (a[0] + .0005, a[0] + .0115, a[3] - .0028, a[3] - .0002, .2745, .2848), hood, .0006)                      # a corner of the cover hangs lower: the cat's face stays dark when it leans in

def frosted(k):
    """a breath of frost in the upper left corner near the door: painted on the liner as a soft white film, no edge and no thickness to speak of"""
    m = k.objs["wall_L"].data.materials[0].copy(); m.name = "liner_frost"; N, K = m.node_tree.nodes, m.node_tree.links; ma = mathn(N, K); b = N["Principled BSDF"]; tc = N.new("ShaderNodeTexCoord"); sp = N.new("ShaderNodeSeparateXYZ"); K.new(tc.outputs["Object"], sp.inputs[0])
    def noi(sc, det): t = N.new("ShaderNodeTexNoise"); t.inputs["Scale"].default_value, t.inputs["Detail"].default_value = sc, det; K.new(tc.outputs["Object"], t.inputs["Vector"]); return ma("SUBTRACT", t.outputs["Fac"], .5)
    d = ma("ADD", ma("ADD", sp.outputs[0], .27), ma("SUBTRACT", .32, sp.outputs[2])); along = ma("DIVIDE", ma("SUBTRACT", sp.outputs[1], FROST_Y), FROST_L); width = ma("MULTIPLY", FROST_W, ma("SUBTRACT", 1, ma("MULTIPLY", along, along)))      # distance from the corner line, and how wide the frost is here
    big, fine = noi(70, 3), noi(900, 5); body = ma("DIVIDE", ma("SUBTRACT", ma("ADD", width, ma("MULTIPLY", big, .022)), d), .015, cl=True); mask = ma("MULTIPLY", ma("MULTIPLY", body, ma("ADD", 1.0, ma("MULTIPLY", fine, 1.8)), cl=True), 1.0)
    old = b.inputs["Base Color"].links[0].from_socket; mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.inputs[7].default_value = (.92, .975, 1.0, 1); K.new(mask, mx.inputs[0]); K.new(old, mx.inputs[6]); K.new(mx.outputs[2], b.inputs["Base Color"])
    ro = b.inputs["Roughness"].links[0].from_socket; K.new(ma("ADD", ro, ma("MULTIPLY", mask, .4)), b.inputs["Roughness"]); bp = N.new("ShaderNodeBump"); bp.inputs["Distance"].default_value = .0009; K.new(ma("MULTIPLY", mask, ma("ADD", 1, fine)), bp.inputs["Height"]); K.new(b.inputs["Normal"].links[0].from_socket, bp.inputs["Normal"]); K.new(bp.outputs[0], b.inputs["Normal"])
    for n in ("wall_L", "ceiling"): k.objs[n].data.materials[0] = m
FROST_Y, FROST_L, FROST_W = .425, .060, .019

def china():
    """white glaze, a thin grey-blue line near the rim, and a wet film where the ham lay and was dragged"""
    m, N, K = new_mat("china"); b = N["Principled BSDF"]; b.inputs["Coat Weight"].default_value = .4; b.inputs["Coat Roughness"].default_value = .04; g = N.new("ShaderNodeNewGeometry"); sp = N.new("ShaderNodeSeparateXYZ"); K.new(g.outputs["Position"], sp.inputs[0])
    def ma(op, a, b_=None, c=None, cl=False):
        x = N.new("ShaderNodeMath"); x.operation = op; x.use_clamp = cl
        for i, v in enumerate((a, b_, c)):
            if v is None: continue
            if isinstance(v, (int, float)): x.inputs[i].default_value = v
            else: K.new(v, x.inputs[i])
        return x.outputs[0]
    def noi(sc, det=4): t = N.new("ShaderNodeTexNoise"); t.inputs["Scale"].default_value, t.inputs["Detail"].default_value = sc, det; K.new(g.outputs["Position"], t.inputs["Vector"]); return t.outputs["Fac"]
    X, Y = ma("SUBTRACT", sp.outputs[0], L.PLATE_C[0]), ma("SUBTRACT", sp.outputs[1], L.PLATE_C[1]); rad = ma("SQRT", ma("ADD", ma("MULTIPLY", X, X), ma("MULTIPLY", Y, Y))); n1, n2 = noi(45), noi(260)
    line = ma("SUBTRACT", 1, ma("DIVIDE", ma("ABSOLUTE", ma("SUBTRACT", rad, .0688)), .0007), cl=True)
    u, v = ma("ADD", ma("MULTIPLY", X, .80), ma("MULTIPLY", Y, .60)), ma("ADD", ma("MULTIPLY", X, -.60), ma("MULTIPLY", Y, .80)); e = ma("SQRT", ma("ADD", ma("POWER", ma("ABSOLUTE", ma("DIVIDE", ma("ADD", u, .008), .034)), 2), ma("POWER", ma("ABSOLUTE", ma("DIVIDE", v, .040)), 2)))
    foot = ma("MULTIPLY", ma("SUBTRACT", ma("ADD", 1.25, ma("MULTIPLY", ma("SUBTRACT", n1, .5), 1.3)), e), 5, cl=True)
    a, c = ma("ADD", ma("MULTIPLY", X, -.55), ma("MULTIPLY", Y, .835)), ma("ADD", ma("MULTIPLY", X, .835), ma("MULTIPLY", Y, .55)); st = N.new("ShaderNodeTexNoise"); cv = N.new("ShaderNodeCombineXYZ"); K.new(ma("MULTIPLY", a, .10), cv.inputs[0]); K.new(c, cv.inputs[1]); st.inputs["Scale"].default_value = 330; K.new(cv.outputs[0], st.inputs["Vector"])
    drag = ma("MULTIPLY", ma("MULTIPLY", ma("GREATER_THAN", a, -.01), ma("SUBTRACT", 1.0, ma("DIVIDE", ma("ABSOLUTE", c), .036), cl=True)), ma("MULTIPLY", ma("SUBTRACT", st.outputs["Fac"], .40), 6, cl=True))
    lead = N.new("ShaderNodeValue")                                                     # how far the middle of the ham has come: a streak exists only where the ham has already been, so it is born under the slice
    for f in range(0, setup.FRAMES + 2): h = setup.ham(f); lead.outputs[0].default_value = h.x * -.55 + h.y * .835; lead.outputs[0].keyframe_insert("default_value", frame=f)
    drag = ma("MULTIPLY", drag, ma("DIVIDE", ma("SUBTRACT", lead.outputs[0], a), .006, cl=True)); wet = ma("MAXIMUM", foot, drag)
    col = N.new("ShaderNodeMix"); col.data_type = "RGBA"; col.inputs[6].default_value, col.inputs[7].default_value = (.60, .595, .57, 1), (.17, .22, .27, 1); K.new(ma("MULTIPLY", line, .75), col.inputs[0]); c2 = N.new("ShaderNodeMix"); c2.data_type = "RGBA"; c2.inputs[7].default_value = (.50, .40, .355, 1); K.new(ma("ADD", ma("MULTIPLY", wet, ma("ADD", .20, ma("MULTIPLY", n1, .50))), ma("MULTIPLY", drag, .22)), c2.inputs[0]); K.new(col.outputs[2], c2.inputs[6]); K.new(c2.outputs[2], b.inputs["Base Color"])
    K.new(ma("SUBTRACT", ma("ADD", .14, ma("MULTIPLY", n1, .10)), ma("MULTIPLY", wet, .15)), b.inputs["Roughness"]); bp = N.new("ShaderNodeBump"); bp.inputs["Distance"].default_value = .00025; K.new(ma("MULTIPLY", wet, n2), bp.inputs["Height"]); K.new(bp.outputs[0], b.inputs["Normal"]); return m
def shelf(k, con):
    k.box("shelf", L.SHELF, glass_shelf(), .0008, coll=con); k.box("trim", L.TRIM, plain("trim", (.62, .64, .64), .30, bump=.0001, scale=500, var=.10), .0035, coll=con)
    white = china(); rs = np.concatenate([[.002], np.linspace(.01, .073, 26)]); top = [(r, L.plate_z(L.PLATE_C[0] + r, L.PLATE_C[1])) for r in rs] + [(.0742, .00335), (.0749, .0028)]; bot = [(.0743, .0021), (.070, .0016), (.050, .0003), (.045, .0002), (.002, .0002)]
    k.lathe("plate", L.PLATE_C, top + bot, white, N=128, coll=con)
    ap = k.lathe("apron", L.PLATE_C, [(.0725, .0036), (.0746, .0041), (.0760, .0040), (.0785, .0026), (.0825, .0002)], None, N=128, coll=con)      # never seen: skin and fur bridge the step at the rim instead of cutting its corner
    for v in ("camera", "diffuse", "glossy", "transmission", "volume_scatter", "shadow"): setattr(ap, "visible_" + v, False)
    # crumbs: a few loose groups and strays, many tiny, very few big
    P, R, q = [], [], np.random.default_rng(41); groups = [((.055, .165), .016, .30), ((-.150, .150), .030, .22), ((-.02, .150), .010, .16), ((.120, .255), .022, .12)]
    while len(P) < 52:
        u = q.random(); c = 0
        for g, sd, w in groups:
            c += w
            if u < c: p = (g[0] + q.normal(0, sd), g[1] + q.normal(0, sd)); break
        else: p = (q.uniform(-.2, .2), q.uniform(.10, .43))
        s = min(.0017, .00036 * math.exp(q.normal(0, .62))) * min(1, max(.40, (p[1] - .02) / .2))
        if abs(p[0]) < .25 and .02 < p[1] < .44 and math.hypot(p[0] - L.JAR_C[0], p[1] - L.JAR_C[1]) > .038 and math.hypot(p[0] - L.PLATE_C[0], p[1] - L.PLATE_C[1]) > .078 and not (p[0] < -.165 and p[1] < .265) and not (p[0] > .145 and p[1] > .275) and not (-.23 < p[0] < .05 and p[1] > .27): P.append((*p, s * .62)); R.append((s * q.uniform(.8, 1.7), s * q.uniform(.7, 1.1), s * .7))
    k.blobs("crumbs", np.array(P), np.array(R), plain("crumb", (.34, .23, .13), .9, bump=.0002, scale=900, var=.4), sub=1, jitter=1.3, smooth=False)

def jar(k):
    c, r = L.JAR_C, L.JAR_R; k.lathe("jar", c, [(.004, .0004), (.029, .0004), (.0325, .0014), (.0346, .0042), (r, .008), (r, .086), (.0343, .0915), (.0320, .0965), (.0305, .0995), (.0305, .1025), (.004, .1026)], thin_glass("jar_glass", haze=.02, mist=.13), N=96)
    li, N, K = new_mat("brine"); N.remove(N["Principled BSDF"]); tr = N.new("ShaderNodeBsdfTransparent"); tr.inputs[0].default_value = (.84, .84, .60, 1); df = N.new("ShaderNodeBsdfTranslucent"); df.inputs[0].default_value = (.44, .43, .21, 1); d2 = N.new("ShaderNodeBsdfDiffuse"); d2.inputs[0].default_value = (.38, .38, .19, 1)
    m0, m1 = N.new("ShaderNodeMixShader"), N.new("ShaderNodeMixShader"); m0.inputs[0].default_value = .5; K.new(df.outputs[0], m0.inputs[1]); K.new(d2.outputs[0], m0.inputs[2]); lw = N.new("ShaderNodeLayerWeight"); lw.inputs[0].default_value = .35; mr = N.new("ShaderNodeMapRange"); mr.inputs[3].default_value, mr.inputs[4].default_value = .12, .62; K.new(lw.outputs["Facing"], mr.inputs[0]); K.new(mr.outputs[0], m1.inputs[0]); K.new(tr.outputs[0], m1.inputs[1]); K.new(m0.outputs[0], m1.inputs[2]); K.new(m1.outputs[0], N["Material Output"].inputs[0])
    k.lathe("brine", c, [(.003, .0036), (.0290, .0030), (.0326, .0050), (.0343, .0085), (.0343, .0862), (.0337, .0852), (.0322, .0846), (.003, .0845)], li, N=96)
    gm = plain("pickle", (.085, .110, .022), .34, bump=.0016, scale=300, var=.65, Subsurface_Weight=.15, Subsurface_Scale=.002); bm = bmesh.new()
    for i, (px, py, tilt, h, w) in enumerate([(-.0195, -.0040, .06, .036, .0098), (-.0060, -.0195, -.05, .038, .0105), (.0135, -.0150, .07, .035, .0098), (.0200, .0050, -.07, .037, .0095), (.0055, .0195, .05, .036, .0100), (-.0135, .0155, -.05, .035, .0090), (.0010, .0010, .03, .037, .0092)]):
        q = bmesh.ops.create_icosphere(bm, subdivisions=5, radius=1); M = Matrix.Translation((c[0] + px, c[1] + py, .0455 + .001 * (i % 3))) @ Matrix.Rotation(tilt * 2.1, 4, "X" if i % 2 else "Y") @ Matrix.Rotation(i * 1.3, 4, "Z") @ Matrix.Diagonal((1.10 * (1.16, .86, 1.0, 1.12, .84, 1.08, 1.0)[i], (1.12, .88, 1.02, 1.0, .86, 1.1, 1.0)[i], (.96, .84, 1.0, .80, .97, .90, 1.0)[i], 1))
        for v in q["verts"]: n_ = v.co.copy(); s = 1 + .13 * noise.noise(n_ * 2.2 + Vector((i * 7, 0, 0))) + .20 * max(0, noise.noise(Vector((n_.x * 5, n_.y * 5, n_.z * 13)) + Vector((0, i * 5, 0))) - .22); v.co = M @ Vector((n_.x * w * s, n_.y * w * s, math.copysign(abs(n_.z) ** .8, n_.z) * h * .98))
    k.add("pickles", bm, gm)
    cu = bpy.data.curves.new("dill", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = .00028; cu.bevel_resolution = 1                                 # dill: stems with thin side threads
    for a0, r0, z0, h in ((-2.0, .0300, .012, .055), (-1.1, .0305, .030, .046), (-2.7, .0295, .040, .040)):
        P = [Vector((c[0] + r0 * math.cos(a0 + .25 * t + .05 * math.sin(9 * t)), c[1] + r0 * math.sin(a0 + .25 * t + .05 * math.sin(9 * t)), z0 + h * t)) for t in np.linspace(0, 1, 14)]
        for Q in [P] + [[p, p + Vector((s_ * .0035 * math.sin(a0) * -1, s_ * .0035 * math.cos(a0), .0030)), p + Vector((s_ * .0052 * math.sin(a0) * -1, s_ * .0052 * math.cos(a0), .0062))] for p in P[3:] for s_ in (-1, 1)]:
            q_ = cu.splines.new("POLY"); q_.points.add(len(Q) - 1)
            for i_, p in enumerate(Q): q_.points[i_].co = (*p, 1); q_.points[i_].radius = 1 if Q is P else .5
    dl = bpy.data.objects.new("dill", cu); k.sc.collection.objects.link(dl); cu.materials.append(plain("dill", (.05, .085, .018), .6)); n = 60; a, q = RNG.uniform(0, 6.28, n), .0275 * np.sqrt(RNG.random(n)); k.blobs("seeds", np.stack([c[0] + q * np.cos(a), c[1] + q * np.sin(a), np.full(n, .0050)], -1), np.full(n, .0010), plain("seed", (.55, .40, .12), .5))
    lid = plain("lid", (.045, .105, .065), .30, bump=.00006, scale=900, var=.12, Metallic=.55); kn = [(.003, .1200), (.0290, .1200), (.0312, .1194), (.0324, .1180), (.0327, .1160), (.0327, .1060), (.0332, .1050), (.0332, .1034), (.0318, .1030), (.003, .1030)]; k.lathe("lid", c, kn, lid, N=96)
    lb = plain("label", (.70, .66, .52), .62, bump=.00005, var=.06); th = np.linspace(math.radians(-10), math.radians(112), 40); z = np.linspace(.030, .068, 12); G = np.stack(np.broadcast_arrays(c[0] + (r + .00025) * np.cos(th)[:, None], c[1] + (r + .00025) * np.sin(th)[:, None], z[None]), -1).copy(); k.grid("label", G, lb)
    # condensation: many small drops, a few that ran down
    n = 1500; a = RNG.uniform(0, 2 * math.pi, n); z = .006 + .082 * RNG.random(n) ** .9; s = np.minimum(.00020 + RNG.exponential(.00026, n), .0013); P = np.stack([c[0] + (r + .00002) * np.cos(a), c[1] + (r + .00002) * np.sin(a), z], -1); Nn = np.stack([np.cos(a), np.sin(a), 0 * a], -1); run = s > .00115
    R = np.stack([s, s, s * np.where(run, RNG.uniform(1.1, 1.7, n), RNG.uniform(.9, 1.15, n))], -1); keep = ~((a > math.radians(-12)) & (a < math.radians(114)) & (z > .028) & (z < .070)); k.blobs("drops", P[keep], R[keep], water(), sub=2, squash=.5, normals=Nn[keep])
    m = 40; a = RNG.uniform(0, 6.28, m); q = r + .001 + RNG.exponential(.0016, m); k.blobs("puddle", np.stack([c[0] + q * np.cos(a), c[1] + q * np.sin(a), np.full(m, .00012)], -1), np.stack([RNG.uniform(.0004, .0017, m)] * 2 + [np.full(m, .00035)], -1), water(), sub=2)

def food(k):
    e = L.EGGS; pulp = plain("pulp", (.36, .345, .31), .92, bump=.0009, scale=420, var=.14); u, v = np.linspace(0, 1, 60), np.linspace(0, 1, 100); U, V = np.meshgrid(u, v, indexing="ij"); d = np.minimum(np.minimum(U, 1 - U) * .08, np.minimum(V, 1 - V) * .14)
    dome = np.abs(np.sin(U * 2 * math.pi)) ** .6 * np.abs(np.sin(V * 3 * math.pi)) ** .6; Z = .036 + .024 * np.clip(d / .012, 0, 1) ** .5 + .0070 * dome * np.clip(d / .012, 0, 1); k.grid("eggs_lid", np.stack([e[0] + .0015 + U * .077, e[2] + .0015 + V * .137, Z], -1), pulp)
    k.box("eggs", (e[0] + .003, e[1] - .003, e[2] + .003, e[3] - .003, .0004, .0352), pulp, .006); k.box("eggs_rim", (e[0], e[1], e[2], e[3], .0354, .0380), pulp, .001)
    q = L.MILK; card = plain("card", (.74, .74, .72), .42, var=.05); k.box("milk", (q[0], q[1], q[2], q[3], .0004, .150), card, .0015); bm = bmesh.new(); xm = (q[0] + q[1]) / 2; pts = [(q[0] + .0005, .1502), (q[1] - .0005, .1502), (xm + .0012, .190), (xm + .0012, .203), (xm - .0012, .203), (xm - .0012, .190)]
    A, B = [bm.verts.new((x, q[2] + .0005, z)) for x, z in pts], [bm.verts.new((x, q[3] - .0005, z)) for x, z in pts]; bm.faces.new(A[::-1]); bm.faces.new(B); [bm.faces.new((A[i], A[(i + 1) % 6], B[(i + 1) % 6], B[i])) for i in range(6)]; bmesh.ops.recalc_face_normals(bm, faces=bm.faces); k.add("gable", bm, card, bevel=.0008); k.box("milk_band", (q[0] - .0003, q[1] + .0003, q[2] - .0003, q[3] + .0003, .040, .092), plain("band", (.10, .20, .42), .42, var=.05), .0015)
    # lower compartment, seen through the glass: stacked boxes hide the cat until it reaches up
    tub, lid = plain("tub", (.25, .25, .24), .38, var=.10), plain("tublid", (.13, .145, .15), .42, var=.10); z = -.2998
    for i, h in enumerate((.112, .098, .064)): o = .004 * (i % 2); k.box(f"tub{i}", (-.238 + o, -.092 + o, .262, .408, z, z + h - .012), tub, .020); k.box(f"tublid{i}", (-.241 + o, -.089 + o, .259, .411, z + h - .0118, z + h), lid, .0055); z += h + .0004
    for i, (x, y, r, col) in enumerate(((.02, .34, .036, (.48, .045, .02)), (.095, .30, .034, (.50, .06, .02)), (.055, .225, .037, (.42, .035, .018)), (-.03, .255, .035, (.50, .10, .02)))): k.lathe(f"tomato{i}", (x, y), [(.0012, -.2995)] + [(r * math.sin(t) * (1.06 - .06 * math.cos(t)), -.2995 + r * .92 * (1 - math.cos(t))) for t in np.linspace(.12, 3.0, 22)] + [(.0012, -.2995 + r * 1.78)], plain(f"tom{i}", col, .22, var=.15), N=48)

ROCK = {"sauce": (1.9, 2.7, .4), "mustard": (.8, 2.4, 1.9), "ketchup": (1.3, 3.1, 2.6), "juice": (1.4, 2.9, .9), "vinegar": (2.0, 3.3, 1.4), "water": (1.2, 2.8, 2.1), "wine": (1.5, 3.2, .2)}      # degrees, frames per swing, phase
def shake(f):
    """how hard the bottles in the door tremble: about 8 frames after it stops at 46 and after it shuts at 252"""
    t = f - 46 if f < 200 else f - 252
    return math.exp(-t / 3.4) * min(1, (8.5 - t) / 2) if 0 <= t < 8.5 else 0.0
def door(k):
    D = L.DOOR; pv = bpy.data.objects.new("door_pivot", None); k.sc.collection.objects.link(pv); pv.location = setup.HINGE
    out = plain("door_out", (.60, .60, .60), .35); ins = plain("door_in", (.75, .755, .735), .33, bump=.00012, scale=700, var=.08); k.box("door", (D[0], D[1], .5135, D[3], D[4], D[5]), out, .004, parent=pv); k.box("door_panel", (-.262, .262, .5092, .5132, -.302, .322), ins, .001, parent=pv)
    for n, b in (("fr_L", (-.256, -.234, .4880, .5090, -.296, .316)), ("fr_R", (.234, .256, .4880, .5090, -.296, .316)), ("fr_T", (-.2338, .2338, .4900, .5090, .292, .316)), ("fr_B", (-.2338, .2338, .4900, .5090, -.296, -.272))): k.box(n, b, ins, .006, parent=pv)
    # rubber seal, a soft double fold, with fingerprints where people pull
    rub, N, K = new_mat("seal"); b = N["Principled BSDF"]; b.inputs["Roughness"].default_value = .55; tc = N.new("ShaderNodeTexCoord"); mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (17, 1, 17); K.new(tc.outputs["Object"], mp.inputs[0]); sw = N.new("ShaderNodeVectorRotate"); sw.rotation_type = "X_AXIS"; sw.inputs["Angle"].default_value = -math.pi / 2; K.new(mp.outputs[0], sw.inputs[0]); im = N.new("ShaderNodeTexImage"); im.image = print_image(3); K.new(sw.outputs[0], im.inputs[0])
    no = N.new("ShaderNodeTexNoise"); no.inputs["Scale"].default_value = 9; K.new(tc.outputs["Object"], no.inputs["Vector"]); mu = N.new("ShaderNodeMath"); mu.operation = "MULTIPLY"; K.new(im.outputs[0], mu.inputs[0]); K.new(no.outputs["Fac"], mu.inputs[1]); mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.inputs[6].default_value, mx.inputs[7].default_value = (.50, .505, .50, 1), (.17, .15, .12, 1); K.new(mu.outputs[0], mx.inputs[0]); K.new(mx.outputs[2], b.inputs["Base Color"])
    for n, b_ in (("seal_L", (-.2795, -.2625, .5008, .5130, -.316, .336)), ("seal_R", (.2625, .2795, .5008, .5130, -.316, .336)), ("seal_T", (-.2623, .2623, .5008, .5130, .3235, .336)), ("seal_B", (-.2623, .2623, .5008, .5130, -.316, -.3035))):
        k.box(n, b_, rub, .0038, parent=pv)
    pl = plain("bin", (.70, .725, .73), .22, bump=.00008, var=.05)
    def bottle(n, x, z, prof, m, lab=None, cap=None, y=.4650):
        had = set(k.objs); _bottle(n, x, z, prof, m, lab, cap, y); e = bpy.data.objects.new("rock_" + n, None); k.sc.collection.objects.link(e); e.parent = pv; base = Vector((x, y, z)) - pv.location; e.location = base; amp, T, ph, r0 = *ROCK[n], prof[1][0]
        for o in [k.objs[i] for i in k.objs if i not in had]: o.parent = e; o.matrix_parent_inverse = Matrix.Translation(-base)
        for f in range(0, setup.FRAMES + 2):
            w = shake(f); t = f - (46 if f < 200 else 252); a_ = math.radians(amp) * w * math.sin(2 * math.pi * t / T); b_ = math.radians(amp) * .45 * w * math.sin(2 * math.pi * t / (T * .83) + ph)
            e.rotation_euler = (b_, a_, 0); e.location = base + Vector((0, 0, r0 * (abs(math.sin(a_)) + abs(math.sin(b_))))); e.keyframe_insert("rotation_euler", frame=f); e.keyframe_insert("location", frame=f)      # it rocks on the edge of its foot, so it never sinks into the shelf
    def _bottle(n, x, z, prof, m, lab, cap, y):
        k.lathe(n, (x, y), [(r, z + h) for r, h in prof], m, N=56, parent=pv); rmax = max(r for r, _ in prof)
        if lab: h0, h1, col = lab; k.lathe(n + "_label", (x, y), [(rmax + .0001, z + h0), (rmax + .0004, z + h0 + .0003), (rmax + .0004, z + h1 - .0003), (rmax + .0001, z + h1)], paper(n + "_lab", col, z + h0, z + h1), N=56, parent=pv)
        if cap: r, h0, h1, col = cap; k.lathe(n + "_cap", (x, y), [(.002, z + h0), (r, z + h0), (r, z + h1 - .0015), (r - .0015, z + h1), (.002, z + h1)], plain(n + "_c", col, .35, var=.05), N=40, parent=pv)
    for i, (z0, y0) in enumerate(((.035, .424), (-.27, .424))):
        k.box(f"bin{i}_floor", (-.2325, .2325, y0 + .0032, .4878, z0, z0 + .0035), pl, .001, parent=pv); k.box(f"bin{i}_front", (-.2325, .2325, y0, y0 + .0030, z0, z0 + .055), pl, .0014, parent=pv); k.box(f"bin{i}_lip", (-.2325, .2325, y0 - .0022, y0 + .0036, z0 + .0552, z0 + .0600), pl, .0018, parent=pv)
        for s in (-1, 1): k.box(f"bin{i}_side{s}", (min(s * .2325, s * .2295), max(s * .2325, s * .2295), y0 + .0032, .4878, z0 + .0037, z0 + .055), pl, .001, parent=pv)
    z = .0388
    bottle("sauce", -.165, z, [(.003, 0), (.022, 0), (.0245, .003), (.0245, .092), (.022, .104), (.0125, .120), (.0105, .128), (.0105, .150), (.003, .1502)], fill("sauce_g", (.016, .042, .020), z + .098, (.45, .66, .48)), (.022, .076, (.62, .55, .38)), (.0118, .1504, .1660, (.30, .045, .03)))
    bottle("mustard", -.095, z, [(.003, 0), (.024, 0), (.0275, .004), (.0275, .066), (.0245, .076), (.0230, .080), (.003, .0802)], fill("mustard_g", (.32, .205, .040), None, crust=(.20, .11, .02), at=(z + .058, z + .079)), None, (.0255, .0804, .0980, (.68, .66, .60)))
    bottle("ketchup", -.022, z, [(.003, 0), (.023, 0), (.0262, .004), (.0255, .060), (.0262, .112), (.0215, .128), (.0150, .134), (.003, .1342)], fill("ketchup_p", (.20, .024, .014), None, crust=(.10, .012, .008), at=(z + .098, z + .130)), (.040, .092, (.70, .66, .58)), (.0165, .1344, .1590, (.72, .71, .68)))
    bottle("juice", .060, z, [(.003, 0), (.026, 0), (.0290, .004), (.0290, .085), (.0280, .105), (.0170, .135), (.0135, .142), (.0135, .152), (.003, .1522)], fill("juice_p", (.36, .185, .050), z + .104), None, (.0150, .1524, .1680, (.07, .14, .09)))
    bottle("vinegar", .140, z, [(.003, 0), (.022, 0), (.0250, .003), (.0250, .100), (.0110, .135), (.0110, .160), (.003, .1602)], fill("vin_g", (.085, .042, .018), z + .083, (.80, .66, .45)), (.030, .080, (.60, .58, .50)), (.0122, .1604, .1760, (.05, .05, .05)))
    z = -.2662; bottle("water", -.150, z, [(.003, 0), (.029, 0), (.0315, .004), (.0315, .110), (.0140, .150), (.0140, .160), (.003, .1602)], plain("water_p", (.42, .52, .58), .10, var=.05, Coat_Weight=.5), None, (.0155, .1604, .1760, (.10, .20, .50))); bottle("wine", -.060, z, [(.003, 0), (.030, 0), (.0325, .004), (.0325, .125), (.0150, .165), (.0150, .180), (.003, .1802)], plain("wine_g", (.012, .035, .015), .07, var=.1, Coat_Weight=.6), (.030, .095, (.62, .60, .52)), None)
    for f in range(0, setup.FRAMES + 2): pv.rotation_euler = (0, 0, -math.radians(setup.door(f))); pv.keyframe_insert("rotation_euler", index=2, frame=f)
    return pv

def lamp(k):
    d = bpy.data.lights.new("lamp", "POINT"); o = bpy.data.objects.new("lamp", d); k.sc.collection.objects.link(o); o.location = L.LAMP; d.shadow_soft_size = .007; d.color = (1, .885, .735)
    for f in range(0, setup.FRAMES + 2): d.energy = LAMP_W * setup.lamp(f); d.keyframe_insert("energy", frame=f)
    return o
LAMP_W = 14.0

def tiles():
    """kitchen floor: 20 cm tiles with grout, each a little different"""
    m, N, K = new_mat("floor"); b = N["Principled BSDF"]; g = N.new("ShaderNodeNewGeometry"); mp = N.new("ShaderNodeMapping"); mp.inputs["Rotation"].default_value = (0, 0, .06); K.new(g.outputs["Position"], mp.inputs[0]); br = N.new("ShaderNodeTexBrick"); br.offset = 0; K.new(mp.outputs[0], br.inputs["Vector"])
    for k, v in (("Color1", (.105, .092, .078, 1)), ("Color2", (.082, .072, .062, 1)), ("Mortar", (.030, .027, .024, 1)), ("Scale", 1.0), ("Mortar Size", .0022), ("Mortar Smooth", .3), ("Brick Width", .20), ("Row Height", .20)): br.inputs[k].default_value = v
    K.new(br.outputs["Color"], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .38; bp = N.new("ShaderNodeBump"); bp.invert = True; bp.inputs["Distance"].default_value = .0015; K.new(br.outputs["Fac"], bp.inputs["Height"]); K.new(bp.outputs[0], b.inputs["Normal"]); return m
SEG = {"0": "abcdef", "3": "abgcd", "7": "abc"}
def kitchen(k):
    k.box("floor", (-2.6, 2.6, .62, 3.1, -.56, L.FLOOR), tiles(), 0); k.box("kwall", (-2.6, 2.6, 3.0, 3.1, -.5, 2.0), plain("kwall", (.30, .30, .28), .8, var=.08), 0); k.box("side_wall", (-2.7, -2.6, .3, 3.1, -.5, 2.0), plain("side", (.30, .30, .29), .8), 0)
    cab, top, st, blk = plain("cabinet", (.20, .22, .22), .45, var=.12), plain("counter", (.16, .15, .14), .30, var=.2), plain("steel", (.30, .30, .30), .30, var=.1, Metallic=.8), plain("oven_glass", (.008, .008, .009), .12)
    k.box("range", (-1.55, -.79, 2.38, 2.899, -.44, .325), st, .008); k.box("oven_door", (-1.50, -.84, 2.366, 2.379, -.34, .20), blk, .006); k.box("oven_bar", (-1.48, -.86, 2.325, 2.345, .235, .255), st, .008); k.box("panel", (-1.55, -.79, 2.905, 2.985, .326, .60), blk, .008)
    k.box("cab_L", (-2.55, -1.56, 2.40, 2.98, -.42, .35), cab, .006); k.box("top_L", (-2.58, -1.555, 2.37, 2.99, .351, .385), top, .004); k.box("cab_R", (-.78, 1.2, 2.40, 2.98, -.42, .35), cab, .006); k.box("top_R", (-.785, 1.2, 2.37, 2.99, .351, .385), top, .004)
    k.box("upper_L", (-2.55, -1.60, 2.66, 2.98, .95, 1.75), cab, .006); k.box("hoodk", (-1.55, -.79, 2.50, 2.98, 1.05, 1.20), st, .01); k.box("upper_R", (-.74, 1.2, 2.66, 2.98, .95, 1.75), cab, .006)
    for i, x in enumerate((-2.24, -1.90)): k.box(f"gap{i}", (x, x + .008, 2.395, 2.3995, -.40, .34), blk, 0); k.box(f"pull{i}", (x - .05, x - .035, 2.372, 2.3995, .12, .28), st, .004)
    k.lathe("kettle", (-1.72, 2.68), [(.01, .3852), (.085, .3852), (.095, .40), (.085, .49), (.055, .53), (.015, .54), (.015, .56), (.004, .562)], st, N=48); k.lathe("pan", (-1.36, 2.60), [(.01, .3262), (.10, .3262), (.115, .34), (.118, .39), (.112, .39), (.108, .342), (.01, .336)], blk, N=48)
    # clock: three digits and a colon as real segments behind dark glass
    cx, cy, cz = L.CLOCK_C; h, w, t = .092, .050, .0125; bm = bmesh.new(); sl = .10
    def quad(x0, x1, z0, z1): bm.faces.new([bm.verts.new((cx + x + sl * z, cy, cz + z)) for x, z in ((x0, z0), (x1, z0), (x1, z1), (x0, z1))])
    def digit(ch, x):
        g = .0022; H = h / 2
        for s in SEG[ch]:
            if s == "a": quad(x + g, x + w - g, H - t, H)
            if s == "d": quad(x + g, x + w - g, -H, -H + t)
            if s == "g": quad(x + g, x + w - g, -t / 2, t / 2)
            if s == "b": quad(x + w - t, x + w, g + t * .4, H - g - (t if ch != "1" else 0) * .4)
            if s == "c": quad(x + w - t, x + w, -H + g + t * .4, -g - t * .4)
            if s == "f": quad(x, x + t, g + t * .4, H - g - t * .4)
            if s == "e": quad(x, x + t, -H + g + t * .4, -g - t * .4)
    digit("3", -.1225); quad(-.0445, -.0320, .014, .0265); quad(-.0445, -.0320, -.0265, -.014); digit("0", -.0040); digit("7", .0725)
    k.add("clock", bm, emit("led", (.06, 1.0, .30), CLOCK_E), smooth=False)
    d = bpy.data.lights.new("window", "AREA"); o = bpy.data.objects.new("window", d); k.sc.collection.objects.link(o); d.shape = "RECTANGLE"; d.size, d.size_y = 1.0, 1.1; d.energy = WINDOW_W; d.color = (.38, .56, 1.0)
    for f in range(0, setup.FRAMES + 2): d.energy = WINDOW_W * min(1, setup.door(f) / .6); d.keyframe_insert("energy", frame=f)      # a shut door lets nothing in through the hair-thin gap at the seal
    o.location = (-2.55, 1.75, .95); o.rotation_euler = Vector((1, .10, -.30)).to_track_quat("-Z", "Y").to_euler()
CLOCK_E, WINDOW_W = 1.1, 21.0

def build(sc, con):
    k = Kit(sc); liner(k); frosted(k); shelf(k, con); RNG.bit_generator.state = {"bit_generator": "PCG64", "state": {"state": 302507896450438312543871185327374956154, "inc": 213016161879566945272750558548253852929}, "has_uint32": 0, "uinteger": 0}      # so the drops on the jar stay where they were
    jar(k); food(k); pv = door(k); lamp(k); kitchen(k)
    sc.world = bpy.data.worlds.new("dark"); sc.world.use_nodes = True; sc.world.node_tree.nodes["Background"].inputs[0].default_value = (0, 0, 0, 1); return k
