"""Fur of the head, neck and chest: dense undercoat, longer guard hairs, tufts, a few strays. The hairs are combed step by step along the skin; colours are a grey tabby."""
import bpy, math, os, time, inspect, hashlib, glob
import numpy as np
import setup, leg, headshape as hs
from leg import step, unit, attr, Noise, V
MM = .001
def _x(P): return np.stack([np.abs(P[:, 0]), P[:, 1], P[:, 2]], 1)
def seg(a, b, X):
    """distance in the front view (x, z) to a line from a to b, mm in, metres out"""
    a, b = np.array(a, np.float32) * MM, np.array(b, np.float32) * MM; q = X[:, [0, 2]]; t = np.clip((q - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1); return np.linalg.norm(q - a - t[:, None] * (b - a), axis=1), t
def zones(P):
    """soft masks of the places that differ in length, direction or colour"""
    X = _x(P); x, y, z = X.T; a, w = hs.almond(X); a = np.where(w > -.002, a, .02); ea, es, en = hs.ear_uv(X); hw = hs.ear_half(np.clip(ea / hs.EAR_LEN, -.2, 1)); dp = .56 * hw + .0012; e = np.sqrt((es / hw) ** 2 + ((en - .10 * hw) / dp) ** 2); near = step(.0050, .0015, hs.ear_d(X)) * step(-.002, .007, ea)
    Z = {"eye": a, "ear": near, "in": near * (e < 1.0) * (en > -.9 * dp + .1 * hw) + 0 * e, "es": es / hw, "et": ea / hs.EAR_LEN}
    Z["bridge"] = step(.012, .006, x) * step(-.030, -.040, y) * step(.020, .008, z) * step(-.016, -.010, z); Z["muzzle"] = step(-.028, -.040, y) * step(-.008, -.015, z); Z["chin"] = step(-.024, -.031, z) * step(-.012, -.026, y)
    Z["cheek"] = step(.026, .038, x) * step(-.030, -.004, y) * step(.024, .004, z) * step(-.040, -.030, z); Z["neck"] = np.maximum(step(.018, .036, y) * step(.024, -.006, z), step(-.034, -.046, z) * step(-.026, -.010, y)); Z["crown"] = step(.018, .034, z); return X, Z
NTIP = V(0, -58, -13)
DARK = .66                                              # the head is a little darker than the paws, as in many tabbies
def flow(P):
    """away from the nose, up over the forehead, back on the cheeks, down the neck, up the ears"""
    X, Z = zones(P); sg = np.where(P[:, 0] < 0, -1, 1).astype(np.float32); F = unit(X - NTIP); c = Z["cheek"][:, None]; F = unit(F * (1 - .65 * c) + np.array([.18, .95, -.30], np.float32) * .65 * c); n = Z["neck"][:, None]; F = unit(F * (1 - n) + unit(np.array([[.10, .55, -.80]], np.float32)) * n)
    k = step(.0065, .0010, Z["eye"])[:, None]; g = np.stack([hs.almond(X + d)[0] - hs.almond(X - d)[0] for d in np.eye(3, dtype=np.float32) * .0006], 1); g = unit(g); F = unit(F - np.minimum((F * g).sum(1, keepdims=True), 0) * g * k + g * k * .45)
    r = Z["ear"][:, None]; i = (Z["in"] > .5)[:, None]; out = unit(hs.EA + .10 * hs.ES * Z["es"][:, None]); inn = unit(hs.EA * .75 + hs.ES * .55 + hs.EN * .35); F = unit(F * (1 - r) + np.where(i, inn, out) * r); F[:, 0] *= sg; return F.astype(np.float32)
def lengths(P, Z, rnd):
    l = np.full(len(P), 5.8, np.float32); mix = lambda l, v, k: l * (1 - k) + v * k
    l = mix(l, 7.5, Z["crown"]); l = mix(l, 16.0, Z["cheek"]); l = mix(l, 17.0, Z["neck"]); l = mix(l, 2.5, Z["muzzle"]); l = mix(l, 4.4, Z["chin"]); l = mix(l, 2.4, Z["bridge"]); l = l * (.30 + .70 * step(.0006, .0075, Z["eye"]))
    l = mix(l, 2.2 + 9 * step(.30, .02, Z["et"]), Z["ear"] * (Z["in"] < .5)); tuft = (Z["in"] > .5) & (Z["es"] < -.10 + 1.0 * rnd[:, 4]) & (Z["et"] < .80) & (rnd[:, 7] < .62); l = np.where(Z["in"] > .5, np.where(tuft, 25 * (1 - .60 * Z["et"]) * (.28 + .72 * rnd[:, 5]), 2.0), l); return l * MM, tuft
def tint(P, Z, rnd, tuft, u):
    """root, pale band and dark tip on every hair; dark stripes, pale parts"""
    n1, n2, n3 = Noise(41), Noise(42), Noise(43); X = _x(P); w1 = (n1(P, .011) - .5) * .0034 + (n2(P, .004) - .5) * .0020 + (rnd[:, 0] - .5) * .0014; X = X + np.stack([w1, w1 * 0, (n1(P + .3, .011) - .5) * .004 + (rnd[:, 1] - .5) * .003], 1); x, y, z = X.T; bar = np.zeros(len(P), np.float32)
    def line(d, wid, amt, k=1.0):
        nonlocal bar; bar = np.maximum(bar, amt * k * step(wid * 1.45, wid * .85, d))
    front = step(.004, -.010, y)
    for a, b, wid, amt in (((12.5, 14.5), (17, 38), 2.9, 1.0), ((14, 33), (3.8, 19), 2.3, 1.0), ((3.8, 19), (5, 42), 2.2, 1.0), ((23.5, 17), (30, 33), 2.4, .95)): line(seg(a, b, X)[0], wid * MM, amt, front)      # the M
    top = step(-.012, .0, y) * step(.012, .024, z)
    for c, wid in ((4.8, 2.4), (14, 2.7), (24, 2.7)): line(np.abs(x - (c + 60 * np.maximum(y, 0) * .4) * MM), wid * MM, .85, top)
    for a, b, wid, amt in (((32.5, 4.5), (47, -7), 2.4, 1.0), ((28, -9.5), (46, -21), 2.5, .95)): line(seg(a, b, X)[0], wid * MM, amt, step(.012, -.004, y))      # from the outer corner of the eye down over the cheek
    back = step(.036, .042, x) * step(.026, .010, z)
    for z0, sl, wid, amt in ((5.5, .10, 2.2, 1.0), (-7.0, .28, 2.5, .95), (-20.0, .42, 2.6, .75)): line(np.abs(z - (z0 * MM - sl * (y + .022))), wid * MM, amt, back)      # from the eye corners back over the cheek
    d, t = seg((10.4, .5), (8.2, -11), X); line(d, 1.1 * MM, .80, step(-.024, -.032, y))                                            # inner corner towards the nose
    line(np.abs((P[:, 1] * .6 - P[:, 2] * .8) - .012 - .022 * np.round((P[:, 1] * .6 - P[:, 2] * .8 - .012) / .022)), .0042, .70 * 1.0, Z["neck"] * step(.35, .55, n3(P, .025)))
    ring = step(.0085, .0045, Z["eye"]) * step(.0010, .0028, Z["eye"]); pale = np.clip(np.maximum.reduce([.90 * ring, 1.0 * Z["chin"], .85 * Z["muzzle"], .30 * step(-.020, -.034, y) * step(.006, -.006, z) * step(.012, .022, x)]), 0, 1); spots = np.zeros(len(P), np.float32)
    for r_ in (-15.5, -19.5, -23.5): spots = np.maximum(spots, step(1.1 * MM, .5 * MM, np.abs(z - r_ * MM)) * step(.30, .6, np.sin(x / (2.9 * MM) * 2 * math.pi) * .5 + .5) * Z["muzzle"] * step(.009, .011, x))
    md, gd = hs.mouth_d(P); bar = np.maximum.reduce([bar * (1 - .9 * Z["chin"]) * (1 - .8 * Z["muzzle"]), .60 * spots, .95 * step(.0015, .0006, np.minimum(md, gd)) * step(-.030, -.036, y)]); rimd = step(.0014, .0005, Z["eye"]); edge = step(.0022, .0006, np.abs(hs.nose_d(P))) * .85; bar = np.maximum(np.maximum(bar, rimd), edge); eo = Z["ear"] * (Z["in"] < .5); bar = np.maximum(bar, eo * (.35 + .45 * step(.60, .95, Z["et"])))
    D = np.clip((np.minimum(bar * 1.1, .97) > rnd[:, 2]) * .95 + (rnd[:, 3] - .5) * .20, 0, 1)[:, None]; k = (pale * (1 - eo))[:, None]; C = lambda *c: np.array(c, np.float32); dk = C(.022, .020, .019); warm = (Z["bridge"] * .7 + .25 * Z["cheek"])[:, None] * C(.030, .006, -.014)
    R0 = C(.110, .104, .098) * (1 - k) + C(.50, .48, .45) * k; B0 = C(.44, .412, .365) * (1 - k) + C(.80, .77, .72) * k + warm; T0 = C(.075, .070, .064) * (1 - k) + C(.66, .635, .59) * k
    R0, B0, T0 = R0 * (1 - .90 * D) + dk * .90 * D, B0 * (1 - .97 * D) + dk * .97 * D, T0 * (1 - .95 * D) + dk * .6 * .95 * D; v = (.66 + .60 * rnd[:, 5] + .55 * (n3(P, .0045) - .5) + .30 * (n3(P + .2, .012) - .5))[:, None]; q = (Z["in"] > .5)[:, None]; tf = tuft[:, None]
    out = np.empty((len(P), len(u), 4), np.float32); out[..., 3] = 1; c0, c1 = (.42 + .16 * rnd[:, 6])[:, None], (.74 + .18 * rnd[:, 7])[:, None]
    for i, s in enumerate(u):
        a, b = step(0, 1, (s - c0 + .22) / .22), step(0, 1, (s - c1 + .10) / .2); c = (R0 * (1 - a) + B0 * a) * (1 - b) + T0 * b; c = np.where(q, np.where(tf, C(.85, .82, .76), C(.16, .14, .13)), c); out[:, i, :3] = np.clip(c * v * (DARK + (1.08 - DARK) * k), .001, .88)
    return out
def comb(p, q, fn, seed, density, dens_fn, len_fn, flow_fn, tint_fn, npt=6, gap=.0001, lifts=(32, 15), cell=.0030, thick=1.0):
    """roots spread over the skin, strands laid down along it"""
    t0 = time.time(); rng = np.random.default_rng(seed); A, B, C_, D_ = (p[q[:, i]] for i in range(4)); area = .5 * (np.linalg.norm(np.cross(B - A, C_ - A), axis=1) + np.linalg.norm(np.cross(C_ - A, D_ - A), axis=1)) * 1e4; c = (A + B + C_ + D_) / 4
    fi = np.repeat(np.arange(len(q)), rng.poisson(area * dens_fn(c) * density)); H = len(fi); a, b = rng.random((2, H)).astype(np.float32); P = ((A[fi] * ((1 - a) * (1 - b))[:, None] + B[fi] * (a * (1 - b))[:, None] + C_[fi] * (a * b)[:, None] + D_[fi] * ((1 - a) * b)[:, None])).astype(np.float32); rnd = rng.random((H, 9)).astype(np.float32)
    ln, Z, tuft = len_fn(P, rnd); guard = rnd[:, 8] > .52; ln = ln * np.where(guard, 1.0, .62) * (.80 + .40 * rnd[:, 1]); N0 = leg.grad(P, fn, .0006); n1, n2 = Noise(seed + 1), Noise(seed + 2); stray = rnd[:, 8] > .965
    ang = (n1(P, .013) - .5) * .70 + (n2(P, .0045) - .5) * .50 + (rnd[:, 0] - .5) * .42 + np.where(stray, (rnd[:, 3] - .5) * 1.6, 0); l0 = np.radians(lifts[0] + 10 * (n2(P + 1, .007) - .5) + 10 * (rnd[:, 2] - .5) + 10 * stray + 40 * tuft); long = step(.008, .013, ln); l0 = l0 + np.radians(10) * long; l1 = np.radians(lifts[1] + 12 * rnd[:, 4] + 22 * stray + 34 * tuft + 9 * long)
    ce = cell * (1 + .6 * step(.006, .012, ln))[:, None]; I = np.floor(P / ce).astype(np.int64); best = np.full(H, 9.0, np.float32); G0 = np.zeros((H, 3), np.float32); st = np.zeros(H, np.float32)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                J = I + [dx, dy, dz]; h = ((J[:, 0] * 73856093) ^ (J[:, 1] * 19349663) ^ (J[:, 2] * 83492791)) & 0xffffff; r = np.stack([(h * 7919 % 1009) / 1009, (h * 6271 % 1013) / 1013, (h * 4513 % 1019) / 1019, (h * 3571 % 997) / 997], 1).astype(np.float32); G = (J + r[:, :3]) * ce; d = np.linalg.norm(G - P, axis=1); m_ = d < best; best[m_] = d[m_]; G0[m_] = G[m_]; st[m_] = r[m_, 3]
    pull = G0 - P; pull = (pull - (pull * N0).sum(1, keepdims=True) * N0) * ((.25 + .70 * st) * np.clip(ln / .0075, .25, 1.15))[:, None] * (~tuft)[:, None]; u = np.linspace(0, 1, npt); pts = np.empty((H, npt, 3), np.float32); X = P - N0 * .0002; pts[:, 0] = X; Nn = N0; dl = (ln / (npt - 1)).astype(np.float32)
    for i in range(1, npt):
        F = flow_fn(X); F = unit(F - (F * Nn).sum(1, keepdims=True) * Nn); Bn = np.cross(Nn, F); F = F * np.cos(ang)[:, None] + Bn * np.sin(ang)[:, None]; lf = l0 + (l1 - l0) * ((i - .5) / (npt - 1)) ** .8; X = X + dl[:, None] * (F * np.cos(lf)[:, None] + Nn * np.sin(lf)[:, None]) + pull * (u[i] ** 1.4 - u[i - 1] ** 1.4)
        d = fn(X); X = X + Nn * np.maximum(gap * i - d, 0)[:, None]; Nn = leg.grad(X, fn, .0006); pts[:, i] = X
    rad = np.where(guard, .036, .025)[:, None] * MM * thick * (1 - .80 * u[None] ** 1.5) * (.85 + .3 * rnd[:, :1]); col = tint_fn(P, Z, rnd, tuft, u); print(f"coat: {H} strands, {time.time() - t0:.1f} s"); return dict(fi=fi, a=a, b=b, pts=pts, rad=rad.astype(np.float32), col=col)
def kept(name, key, make):
    f = os.path.join(setup.ROOT, "out", "cache", f"{name}_{hashlib.md5(key.encode()).hexdigest()[:12]}.npz")
    if os.path.exists(f): z = np.load(f); return {k: z[k] for k in z.files}
    r = make()
    for o in sorted(glob.glob(os.path.join(setup.ROOT, "out", "cache", name + "_*.npz")), key=os.path.getmtime)[:-1]: os.remove(o)
    np.savez(f, **r); return r
def lay(sc, name, ob, q, r):
    """put the strands on the mesh so that lids and ears take their hairs along"""
    n = int(math.ceil(math.sqrt(len(q)))); cx, cy = np.arange(len(q)) % n, np.arange(len(q)) // n; g = .9 / n; ox, oy = (cx + .05) / n, (cy + .05) / n; ob.data.uv_layers.new(name="UV").data.foreach_set("uv", np.stack([ox, oy, ox + g, oy, ox + g, oy + g, ox, oy + g], 1).astype(np.float32).ravel())
    H, npt = r["pts"].shape[:2]; hc = bpy.data.hair_curves.new(name); hc.add_curves([npt] * H); hc.attributes["position"].data.foreach_set("vector", r["pts"].ravel()); attr(hc, "radius", "FLOAT", "POINT", r["rad"]); attr(hc, "tint", "FLOAT_COLOR", "POINT", r["col"]); fi = r["fi"]; attr(hc, "surface_uv_coordinate", "FLOAT2", "CURVE", np.stack([ox[fi] + r["a"] * g, oy[fi] + r["b"] * g], 1)); hc.surface = ob; hc.surface_uv_map = "UV"; hc.materials.append(bpy.data.materials.get("cat_hair") or leg.hair_material())
    o = bpy.data.objects.new(name, hc); sc.collection.objects.link(o); return o
def follow():
    g = bpy.data.node_groups.new("follow_skin", "GeometryNodeTree"); g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry"); g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry"); a, d, b = g.nodes.new("NodeGroupInput"), g.nodes.new("GeometryNodeDeformCurvesOnSurface"), g.nodes.new("NodeGroupOutput"); g.links.new(a.outputs[0], d.inputs[0]); g.links.new(d.outputs[0], b.inputs[0]); return g
def head_dens(c):
    X, Z = zones(c); d = np.full(len(c), 900.0); d = d * (1 - .35 * Z["cheek"]) * (1 - .55 * Z["neck"]); d = np.where(Z["in"] > .5, 420, d); md, gd = hs.mouth_d(c); d = d * (np.minimum(md, gd + .02 * (c[:, 1] > -.035)) > .0005); d = d * (Z["eye"] > .0007) * (hs.nose_d(c) > .0006) * step(-.080, -.074, c[:, 2]); return d * (1 + .5 * Z["bridge"]) * (1 + .3 * Z["muzzle"])
def head_len(P, rnd): X, Z = zones(P); l, t = lengths(P, Z, rnd); return l, Z, t
def skin_colour(p):
    X, Z = zones(p); C = lambda *c: np.array(c, np.float32); c = np.tile(C(.060, .054, .052), (len(p), 1)); i = (Z["in"] * step(.0, .10, Z["et"]))[:, None]; c = c * (1 - i) + C(.078, .053, .049) * i; r = step(.0016, .0007, Z["eye"])[:, None]; c = c * (1 - r) + C(.010, .008, .008) * r; m = (Z["muzzle"] * step(-.026, -.029, p[:, 2]) * step(-.034, -.030, p[:, 2]))[:, None]; return c * (1 - m) + C(.045, .025, .022) * m
def build(sc, out, density):
    import lowcat; src = open(os.path.join(setup.ROOT, "headshape.py")).read() + open(os.path.join(setup.ROOT, "coat.py")).read(); H, B = out["head"], out["chest"]; p, q = lowcat.head_mesh(); fol = follow()
    r = kept("coathead", src + str(density), lambda: comb(p, q, hs.head_d, 5, density, head_dens, head_len, flow, tint)); fo = lay(sc, "CatHeadFur", H, q, r); fo.modifiers.new("Follow", "NODES").node_group = fol; fo.parent = H; out["headfur"] = fo
    attr(H.data, "skin_col", "FLOAT_COLOR", "POINT", np.concatenate([skin_colour(p), np.ones((len(p), 1), np.float32)], 1)); t = H.data.materials[0].node_tree; a = t.nodes.new("ShaderNodeAttribute"); a.attribute_name = "skin_col"; t.links.new(a.outputs["Color"], t.nodes["Principled BSDF"].inputs["Base Color"])
    n = len(B.data.vertices); pc = np.empty(n * 3, np.float32); B.data.vertices.foreach_get("co", pc); pc = pc.reshape(-1, 3); qc = np.empty(len(B.data.polygons) * 4, np.int32); B.data.polygons.foreach_get("vertices", qc); qc = qc.reshape(-1, 4)
    def ctint(P, Z, rnd, tuft, u):
        n1 = Noise(51); s = P[:, 2] + .3 * np.abs(P[:, 0]) + (n1(P, .02) - .5) * .02; bar = .75 * step(.0065, .0035, np.abs(s - .026 * np.round(s / .026))); D = (bar > rnd[:, 2])[:, None] * .9; C = lambda *c: np.array(c, np.float32); pale = (step(.035, .010, np.abs(P[:, 0])) * step(-.01, .02, P[:, 1]) * .5)[:, None]; b = (C(.30, .288, .27) * (1 - pale) + C(.50, .48, .45) * pale) * (1 - .85 * D); o = np.ones((len(P), len(u), 4), np.float32)
        for i, x in enumerate(u): o[:, i, :3] = b * (.35 + .65 * step(.2, .6, x)) * (1 - .45 * step(.80, 1.0, x)) * (.56 + .40 * rnd[:, 5])[:, None]
        return np.maximum(o, .001)
    r = kept("coatchest", inspect.getsource(lowcat.chest_d) + src + str(density), lambda: comb(pc, qc, lowcat.chest_d, 7, density, lambda c: np.full(len(c), 110.0) * (c[:, 2] > -.145), lambda P, rnd: (np.full(len(P), .015, np.float32), None, np.zeros(len(P), bool)), lambda P: np.tile(unit(np.array([[0, -.12, -1]], np.float32)), (len(P), 1)) + np.stack([P[:, 0] * 4, P[:, 0] * 0, P[:, 0] * 0], 1), ctint, npt=5, cell=.005, thick=1.9))
    out["chestfur"] = lay(sc, "CatChestFur", B, qc, r); out["chestfur"].parent = B
