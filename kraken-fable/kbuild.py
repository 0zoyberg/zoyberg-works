# kbuild.py — procedural kraken geometry. Run: Blender -b --factory-startup --python kbuild.py -- [std|eye|tent]
import bpy, sys, os, math, time, random
import numpy as np
from mathutils import Vector, Matrix, kdtree
from mathutils.bvhtree import BVHTree
sys.path.insert(0, os.path.expanduser("~/zoyberg-work/kraken-fable"))
from kspec import *

VARIANT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "std"
T0 = time.time()
def log(*a): print("[%6.1fs]" % (time.time() - T0), *a, flush=True)
rng = np.random.default_rng(7); random.seed(7)
PI = math.pi

def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def unit(v): return v / np.linalg.norm(v, axis=-1, keepdims=True)

def _hash(ix, iy, iz, seed):
    h = (ix * 374761393 + iy * 668265263 + iz * 1442695041 + seed * 1274126177) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF) / 65535.0
def vnoise(P, scale, seed=0):
    Q = P * scale + 31.7; I = np.floor(Q).astype(np.int64); F = Q - I; F = F * F * (3 - 2 * F)
    out = np.zeros(len(P))
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (F[:, 0] if dx else 1 - F[:, 0]) * (F[:, 1] if dy else 1 - F[:, 1]) * (F[:, 2] if dz else 1 - F[:, 2])
                out += w * _hash(I[:, 0] + dx, I[:, 1] + dy, I[:, 2] + dz, seed)
    return out * 2 - 1
def fbm(P, scale, seed=0):
    return (vnoise(P, scale, seed) + 0.5 * vnoise(P, scale * 2.03, seed + 1) + 0.25 * vnoise(P, scale * 4.1, seed + 2)) / 1.75

# ---------------------------------------------------------------- scene reset
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
for m in list(bpy.data.meshes): bpy.data.meshes.remove(m)
col = bpy.context.scene.collection

def new_obj(name, V, F, smooth=True):
    me = bpy.data.meshes.new(name); me.from_pydata(np.asarray(V).tolist(), [], F); me.update()
    if smooth: me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    ob = bpy.data.objects.new(name, me); col.objects.link(ob); return ob

def uvsphere(nu=32, nv=16):
    V = [(0, 0, 1)]
    for j in range(1, nv):
        th = PI * j / nv
        for i in range(nu):
            ph = 2 * PI * i / nu
            V.append((math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th)))
    V.append((0, 0, -1)); F = []
    for i in range(nu): F.append((0, 1 + i, 1 + (i + 1) % nu))
    for j in range(nv - 2):
        a = 1 + j * nu; b = a + nu
        for i in range(nu): F.append((a + i, b + i, b + (i + 1) % nu, a + (i + 1) % nu))
    last = len(V) - 1; a = 1 + (nv - 2) * nu
    for i in range(nu): F.append((last, a + (i + 1) % nu, a + i))
    return np.array(V), F

def rot_x(d):
    c, s = math.cos(math.radians(d)), math.sin(math.radians(d)); return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])

# ---------------------------------------------------------------- tentacle centrelines
def catmull(P, n=24):
    P = np.array(P); Q = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]]); out = []
    for i in range(1, len(Q) - 2):
        p0, p1, p2, p3 = Q[i - 1], Q[i], Q[i + 1], Q[i + 2]
        t = np.linspace(0, 1, n, endpoint=False)[:, None]
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(P[-1][None]); return np.vstack(out)

def arclen(poly):
    return np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(poly, axis=0), axis=1))])

def centerline(phi_deg, pts, R0, turns, twist=0.0, ds=0.004):
    ph = math.radians(phi_deg)
    er = np.array([math.sin(ph), -math.cos(ph), 0.0]); ep = np.array([math.cos(ph), math.sin(ph), 0.0]); ez = np.array([0, 0, 1.0])
    sg = 1 if phi_deg > 0 else -1
    def p3(r, z, dp):
        a = ph + math.radians(dp) * sg; return np.array([math.sin(a) * r, -math.cos(a) * r, z])
    main = catmull([p3(*q) for q in pts])
    Te = unit(main[-1] - main[-4]); Be = unit(ep - (ep @ Te) * Te); Ne = np.cross(Te, Be)
    twe = math.radians(twist) * sg
    Ne, Be = Ne * math.cos(twe) + Be * math.sin(twe), Be * math.cos(twe) - Ne * math.sin(twe)   # the curl lives in the twisted frame: it always bends toward the dorsal side
    TH = 2 * PI * turns; k = math.log(1 / 0.22) / TH
    th = np.linspace(0, TH, 700); R = R0 * np.exp(-k * th); dth = th[1] - th[0]
    d = np.cos(th)[:, None] * Te + np.sin(th)[:, None] * Ne
    pitch = 0.035 * (1 if phi_deg > 0 else -1)
    sp = main[-1] + np.cumsum(R[:, None] * d * dth, axis=0) + Be * pitch * (th / TH)[:, None]
    raw = np.vstack([main, sp[1:]]); Lr = arclen(raw); L = Lr[-1]; Lmain = Lr[len(main) - 1]
    n = int(L / ds) + 1; ell = np.linspace(0, L, n)
    C = np.stack([np.interp(ell, Lr, raw[:, a]) for a in range(3)], 1)
    T = unit(np.gradient(C, axis=0)); B = unit(ep[None] - (T @ ep)[:, None] * T); N = np.cross(T, B)
    tw = twe * smoothstep(0.10, 1.0, ell / Lmain)
    N, B = N * np.cos(tw)[:, None] + B * np.sin(tw)[:, None], B * np.cos(tw)[:, None] - N * np.sin(tw)[:, None]
    sp_ = ell > Lmain                                                    # spiral: frame from the curl plane itself
    B[sp_] = unit(Be[None] - (T[sp_] @ Be)[:, None] * T[sp_]); N[sp_] = np.cross(T[sp_], B[sp_])
    # bone joints: 8 over the main run, 16 equal-angle over the spiral
    jm = np.linspace(0, Lmain, N_BONES_MAIN + 1)
    ith = np.linspace(0, len(th) - 1, N_BONES_SPIRAL + 1).astype(int)[1:]
    js = Lr[len(main) - 1 + ith]; js[-1] = L
    s = ell / L
    r = R_TIP + (R_BASE - R_TIP) * (1 - s) ** TAPER
    pz = rng.random() * 6
    r = r * (1 + 0.035 * np.sin(ell * 2 * PI / 0.13 + pz) + 0.018 * np.sin(ell * 2 * PI / 0.047 + pz * 2))
    return dict(C=C, T=T, N=N, B=B, ell=ell, L=L, Lmain=Lmain, r=r, J=np.concatenate([jm, js]), phi=phi_deg)

TENTS = []
for name, phi, pts, R0, turns, twist in TENT_R:
    TENTS.append((name + "_R", phi, pts, R0, turns, twist))
left = []
for name, phi, pts, R0, turns, twist in reversed(TENT_R):
    p2 = [pts[0]] + [(r * (1 + rng.uniform(-0.05, 0.05)), z + rng.uniform(-0.03, 0.03), dp + rng.uniform(-3, 3)) for r, z, dp in pts[1:]]
    left.append((name + "_L", -(phi + rng.uniform(-4, 4)), p2, R0 * (1 + rng.uniform(-0.08, 0.08)), turns + rng.uniform(-0.12, 0.12), twist + rng.uniform(-10, 10)))
TENTS += left
def open_spiral(phi, pts, R0, turns, twist, gap=0.013):
    """widen the curl until neighbouring coils (tube + suckers) keep a real gap, so the voxel union never fuses them"""
    for it in range(6):
        st = rng.bit_generator.state; cl = centerline(phi, pts, R0, turns, twist)
        TH = 2 * PI * turns; k = math.log(1 / 0.22) / TH; q = math.exp(-k * 2 * PI)
        th = np.linspace(0, max(TH - 2 * PI, 0.0), 60); Lsp = cl["L"] - cl["Lmain"]
        lth = lambda a: cl["Lmain"] + Lsp * (1 - np.exp(-k * a)) / (1 - 0.22)          # arc length at spiral angle a
        r0 = np.interp(lth(th), cl["ell"], cl["r"]); r1 = np.interp(lth(th + 2 * PI), cl["ell"], cl["r"])
        need = float(((0.92 * r0 + 1.0 * r1 + gap) / (np.exp(-k * th) * (1 - q))).max())
        if need <= R0 * 1.01: return cl, R0
        R0 = need * 1.03; rng.bit_generator.state = st
    return cl, R0
CL = []
for (nm_, phi, pts, R0, turns, twist) in TENTS:
    cl, R0n = open_spiral(phi, pts, R0, turns, twist); CL.append(cl); log("spiral", nm_, "R0 %.3f -> %.3f" % (R0, R0n), "L %.2f" % cl["L"])
NT = len(CL); assert NT == 8
log("centrelines", [round(c["L"], 2) for c in CL])

def cl_at(cl, l):
    return (np.array([np.interp(l, cl["ell"], cl["C"][:, a]) for a in range(3)]),
            unit(np.array([np.interp(l, cl["ell"], cl["N"][:, a]) for a in range(3)])))

# ---------------------------------------------------------------- union primitives
parts = []
def add(V, F): parts.append((np.asarray(V, float), F))

def tube(cl, M=24, step=2):
    C, T, N, B, r = cl["C"][::step], cl["T"][::step], cl["N"][::step], cl["B"][::step], cl["r"][::step]
    al = np.linspace(0, 2 * PI, M, endpoint=False); sa = np.sin(al)
    x = SEC_A * np.cos(al); y = np.where(sa >= 0, SEC_BT * sa, -SEC_BB * np.abs(sa) ** 0.7)
    rings = C[:, None, :] + r[:, None, None] * (x[None, :, None] * B[:, None, :] + y[None, :, None] * N[:, None, :])
    n = len(C); V = np.vstack([rings.reshape(-1, 3), C[0][None], (C[-1] + T[-1] * r[-1])[None]]); F = []
    for i in range(n - 1):
        for j in range(M):
            j2 = (j + 1) % M; F.append((i * M + j, i * M + j2, (i + 1) * M + j2, (i + 1) * M + j))
    c0, c1 = n * M, n * M + 1
    for j in range(M):
        j2 = (j + 1) % M; F.append((c0, j2, j)); F.append((c1, (n - 1) * M + j, (n - 1) * M + j2))
    return V, F

def slab(P, Nn, thick):
    nu, nl, _ = P.shape; top = P + Nn * thick[..., None] / 2; bot = P - Nn * thick[..., None] / 2
    V = np.vstack([top.reshape(-1, 3), bot.reshape(-1, 3)]); o = nu * nl; F = []
    idx = lambda a, b: a * nl + b
    for a in range(nu - 1):
        for b in range(nl - 1):
            F.append((idx(a, b), idx(a + 1, b), idx(a + 1, b + 1), idx(a, b + 1)))
            F.append((o + idx(a, b), o + idx(a, b + 1), o + idx(a + 1, b + 1), o + idx(a + 1, b)))
    for a in range(nu - 1):
        for b in (0, nl - 1): F.append((idx(a, b), idx(a + 1, b), o + idx(a + 1, b), o + idx(a, b)))
    for b in range(nl - 1):
        for a in (0, nu - 1): F.append((idx(a, b), idx(a, b + 1), o + idx(a, b + 1), o + idx(a, b)))
    return V, F

def web(c1, c2, Lw, nu=16, nl=12):
    P = np.zeros((nu, nl, 3)); Nn = np.zeros((nu, nl, 3)); th = np.zeros((nu, nl))
    for a, u in enumerate(np.linspace(0, 1, nu)):
        lw = Lw * (1 - 0.6 * math.sin(PI * u) ** 0.8)
        for b, v in enumerate(np.linspace(0, 1, nl)):
            l = 0.02 + v * lw; p1, n1 = cl_at(c1, l); p2, n2 = cl_at(c2, l)
            n = unit((1 - u) * n1 + u * n2)
            P[a, b] = (1 - u) * p1 + u * p2 - n * 0.035 * math.sin(PI * u) * v; Nn[a, b] = n; th[a, b] = 0.030 - 0.012 * v
    return slab(P, Nn, th)

for cl in CL: add(*tube(cl))
for i in range(NT):
    j = (i + 1) % NT; add(*web(CL[i], CL[j], 0.30 if (i == 3) else 0.42))

SV, SF = uvsphere(40, 24)
def ellipsoid(center, radii, R=None):
    V = SV * np.array(radii)
    if R is not None: V = V @ np.asarray(R).T
    add(V + np.array(center), SF)

ellipsoid(CROWN, (0.24, 0.23, 0.17))
ellipsoid((0, -0.03, 1.34), (0.235, 0.215, 0.20))
egg = SV.copy(); zl = np.clip(egg[:, 2], 0, 1); f = 1 - 0.09 * zl ** 1.6
egg[:, 0] *= f; egg[:, 1] *= f; egg[:, 2] = np.where(egg[:, 2] > 0, egg[:, 2] * 1.08, egg[:, 2])
add((egg * np.array((0.355, 0.39, 0.365))) @ rot_x(-18).T + np.array((0, 0.08, 1.62)), SF)
ellipsoid((0.10, -0.20, 1.27), (0.05, 0.085, 0.05), rot_x(25))      # funnel / siphon, breaks the symmetry

EYES = []
for side in (1, -1):
    az, el = math.radians(EYE_AZ * side), math.radians(EYE_EL)
    d = np.array([math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)])
    up = unit(np.array([0, 0, 1.0]) - d[2] * d); xr0 = np.cross(up, d)
    ro = math.radians(LID_ROLL * side)
    xr = math.cos(ro) * xr0 + math.sin(ro) * up; yr = np.cross(d, xr)
    c = np.array([EYE_POS[0] * side, EYE_POS[1], EYE_POS[2]])
    EYES.append(dict(c=c, d=d, x0=xr0, y0=up, xr=xr, yr=yr, side=side))
    add(SV * TURRET_R + c - d * 0.014, SF)
    Rb = np.stack([xr, yr, d], 1)                                   # brow ridge in the rolled frame
    add((SV * np.array((0.125, 0.036, 0.062))) @ Rb.T + c + yr * 0.104 + d * 0.040, SF)

off = 0; AV = []; AF = []
for V, F in parts:
    AV.append(V); AF += [tuple(i + off for i in f) for f in F]; off += len(V)
union = new_obj("blockout", np.vstack(AV), AF, smooth=True)
log("blockout verts", off)

rm = union.modifiers.new("rm", 'REMESH'); rm.mode = 'VOXEL'; rm.voxel_size = VOXEL; rm.adaptivity = 0; rm.use_smooth_shade = True
sm = union.modifiers.new("sm", 'SMOOTH'); sm.factor = 0.5; sm.iterations = 4
dg = bpy.context.evaluated_depsgraph_get()
base_me = bpy.data.meshes.new_from_object(union.evaluated_get(dg)); base_me.name = "base"
union.modifiers.clear(); union.hide_render = True; union.hide_viewport = True
base = bpy.data.objects.new("skin_base", base_me); col.objects.link(base)
NB = len(base_me.vertices); log("remeshed base verts", NB, "polys", len(base_me.polygons))

def get_co(me):
    a = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", a); return a.reshape(-1, 3)
def get_no(me):
    a = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("normal", a); return a.reshape(-1, 3)
def set_co(me, P):
    me.vertices.foreach_set("co", P.reshape(-1)); me.update()
def set_attr(me, name, arr, kind='FLOAT'):
    if name in me.attributes: me.attributes.remove(me.attributes[name])
    a = me.attributes.new(name, kind, 'POINT')
    a.data.foreach_set({'FLOAT': 'value', 'FLOAT_VECTOR': 'vector', 'FLOAT_COLOR': 'color'}[kind], np.asarray(arr, np.float32).reshape(-1))
def get_attr(me, name):
    a = np.empty(len(me.vertices), np.float32); me.attributes[name].data.foreach_get('value', a); return a.astype(float)

P = get_co(base_me)

# ---------------------------------------------------------------- per-vertex tentacle data
SS = [cl["C"][::2] for cl in CL]; SL = [cl["ell"][::2] for cl in CL]; SR = [cl["r"][::2] for cl in CL]; SN = [cl["N"][::2] for cl in CL]
def tent_fields(P):
    n = len(P); D = np.empty((n, NT)); LL = np.empty((n, NT)); RR = np.empty((n, NT)); UN = np.empty((n, NT))
    for t in range(NT):
        S = SS[t].astype(np.float32); s2 = (S * S).sum(1)
        for a in range(0, n, 40000):
            v = P[a:a + 40000].astype(np.float32)
            d2 = (v * v).sum(1)[:, None] + s2[None] - 2 * v @ S.T
            dn = np.sqrt(np.maximum(d2, 1e-12)); cosn = ((PN[a:a + 40000].astype(np.float32) * v).sum(1)[:, None] - PN[a:a + 40000].astype(np.float32) @ S.T) / dn
            k = (dn / SR[t].astype(np.float32)[None] + 1.6 * (1 - cosn)).argmin(1)   # own coil = close AND the surface faces away from that centreline
            dd = np.sqrt(np.maximum(d2[np.arange(len(v)), k], 1e-12))
            D[a:a + 40000, t] = dd; LL[a:a + 40000, t] = SL[t][k]; RR[a:a + 40000, t] = SR[t][k]
            UN[a:a + 40000, t] = -((v - S[k]) * SN[t][k]).sum(1) / dd
    return D, LL, RR, UN

PN = get_no(base_me)
D, LL, RR, UN = tent_fields(P)
near = (D / RR).argmin(1); ar = np.arange(NB)
Mi = 1 - smoothstep(1.30, 2.40, D / (SEC_A * RR))                    # membership per tentacle: 1 on the whole arm surface, fades into the web
G = smoothstep(0.02, 0.16, LL)
Wt = Mi * G
Wt[(LL > 0.40) & (np.arange(NT)[None] != near[:, None])] = 0          # no cross-talk away from the crown
S = Wt.sum(1)
far = smoothstep(0.16, 0.30, LL[ar, near]) * smoothstep(0.0, 0.12, S)  # past the web zone an arm vertex belongs to the arms only (no body lag)
Wt *= (1 + far * (1 / np.maximum(S, 1e-3) - 1))[:, None]
S = Wt.sum(1); over = S > 1; Wt[over] /= S[over, None]
mt = np.clip(Wt.sum(1), 0, 1); bw = 1 - mt
# diagnostics: fused geometry = mesh edges that join two arms, or two far-apart places of one arm
_e = np.empty(len(base_me.edges) * 2, np.int32); base_me.edges.foreach_get("vertices", _e); _e = _e.reshape(-1, 2)
_n0, _n1 = near[_e[:, 0]], near[_e[:, 1]]; _l0, _l1 = LL[_e[:, 0], _n0], LL[_e[:, 1], _n1]; _on = (mt[_e[:, 0]] > 0.5) & (mt[_e[:, 1]] > 0.5)
_x = _on & (_n0 != _n1) & (_l0 > 0.45) & (_l1 > 0.45); _c = _on & (_n0 == _n1) & (np.abs(_l0 - _l1) > 0.06)
log("FUSION edges between arms:", int(_x.sum()), "within one arm (coil to coil):", int(_c.sum()), "arm verts with body weight >5%% past the web: %d" % int(((bw > 0.05) & (LL[ar, near] > 0.34) & (mt > 0.3)).sum()))
for t in range(NT):
    m = _c & (_n0 == t); lm_ = CL[t]["Lmain"]; lo_ = np.minimum(_l0, _l1); hi_ = np.maximum(_l0, _l1)
    log("   arm %d Lmain %.2f L %.2f: both in spiral %d | both in main %d (lo<0.4: %d) | main-spiral %d | median dl %.3f max dl %.3f | D/r of those verts %.2f" % (
        t, lm_, CL[t]["L"], int((m & (lo_ > lm_)).sum()), int((m & (hi_ < lm_)).sum()), int((m & (hi_ < lm_) & (lo_ < 0.4)).sum()), int((m & (lo_ < lm_) & (hi_ > lm_)).sum()),
        float(np.median((hi_ - lo_)[m])) if m.any() else 0, float((hi_ - lo_)[m].max()) if m.any() else 0, float(np.median((D[_e[:, 0], _n0] / RR[_e[:, 0], _n0])[m])) if m.any() else 0))
    m2 = _x & ((_n0 == t) | (_n1 == t))
    if m.any() or m2.any(): log("   arm %d: coil-fused %d (l %.2f..%.2f of %.2f), arm-fused %d" % (t, int(m.sum()), _l0[m].min() if m.any() else 0, _l0[m].max() if m.any() else 0, CL[t]["L"], int(m2.sum())))
k_s = LL[ar, near] / np.array([c["L"] for c in CL])[near]
k_r = RR[ar, near]
k_under = np.clip((UN[ar, near] - 0.30) / 0.45, 0, 1) * mt
k_vent = smoothstep(-0.40, 0.30, UN[ar, near]) * mt
log("tentacle fields")

# ---------------------------------------------------------------- sculpt pass on the base mesh
Nrm = get_no(base_me); x, y, z = P[:, 0], P[:, 1], P[:, 2]; zz = z + 0.30 * y
disp = bw * 0.016 * fbm(P, 2.3, 3)
mm = smoothstep(1.50, 1.64, zz) * bw
disp += mm * 0.008 * np.exp(-(x / 0.030) ** 2)                                           # crest seam
zc = 1.50 + 0.025 * vnoise(P, 3.0, 5)
disp += bw * (0.009 * np.exp(-((zz - zc) / 0.022) ** 2) - 0.006 * np.exp(-((zz - zc + 0.045) / 0.020) ** 2))   # mantle collar fold
nk = smoothstep(1.15, 1.22, z) * (1 - smoothstep(1.33, 1.40, z)) * bw
disp += nk * 0.006 * np.sin(2 * PI * z / 0.046 + 4 * vnoise(P, 4.0, 9))                   # neck wrinkles
disp += mm * 0.0035 * np.sin(2 * PI * (0.7 * x + 0.5 * y + 0.5 * zz + 0.3 * vnoise(P, 2.0, 12)) / 0.11) * smoothstep(0.08, 0.25, y)  # soft mantle folds
disp += mt * 0.10 * k_r * fbm(P, 9.0, 14)                                                # muscle lumps on arms
P = P + Nrm * disp[:, None]

eye_e = np.full(NB, 90.0)
def eye_coords(P, E):
    v = P - E["c"]; dist = np.linalg.norm(v, axis=1) + 1e-9
    xx, yy, zf = v @ E["xr"], v @ E["yr"], v @ E["d"]
    lam = np.degrees(np.arcsin(np.clip(xx / dist, -1, 1))); th = np.degrees(np.arctan2(yy, zf))
    Vv = np.where(th > 0, LID_UP, LID_LO)
    e = (np.sqrt((lam / LID_H) ** 2 + (th / Vv) ** 2) - 1) * Vv        # deg outside the almond opening (<0 = inside)
    e = np.where((dist < 0.17) & (zf > -0.02), e, 90.0)
    return v, dist, e
for E in EYES:
    v, dist, e = eye_coords(P, E)
    ins = e < 0
    P[ins] = E["c"] + v[ins] / dist[ins, None] * (EYE_R * 0.78)                # socket: skin dives behind the eyeball
    eye_e = np.minimum(eye_e, e)
set_co(base_me, P)
log("sculpt + sockets")

# local thickness by ray-casting inward (thin parts glow more)
Nrm = get_no(base_me)
polys = [tuple(p.vertices) for p in base_me.polygons]
bvh = BVHTree.FromPolygons(P.tolist(), polys)
thick = np.empty(NB); Pl = (P - Nrm * 0.002).tolist(); Dl = (-Nrm).tolist()
for i in range(NB):
    h = bvh.ray_cast(Pl[i], Dl[i], 0.6); thick[i] = h[3] if h[0] is not None else 0.6
k_thin = 1 - smoothstep(0.035, 0.16, thick)
k_wave = (1 - mt) * 0.3 * np.clip((2.0 - z) / 0.9, 0, 1) + mt * (0.3 + 0.7 * k_s)
for nm, arr in (("k_s", k_s), ("k_r", k_r), ("k_mt", mt), ("k_under", k_under), ("k_thin", k_thin), ("k_wave", k_wave), ("k_vent", k_vent)):
    set_attr(base_me, nm, arr)
log("thickness")

# ---------------------------------------------------------------- vertex groups (skin weights)
groups = {}
def addw(name, idx, w):
    g = groups.setdefault(name, base.vertex_groups.new(name=name))
    for i, ww in zip(idx.tolist(), w.tolist()):
        if ww > 1e-4: g.add((i,), ww, 'REPLACE')
NBT = N_BONES_MAIN + N_BONES_SPIRAL
def chain_weights(l, J):
    j = np.clip(np.searchsorted(J, l, side='right') - 1, 0, NBT - 1)
    t = np.clip((l - J[j]) / (J[j + 1] - J[j]), 0, 1)
    wn = np.where(j < NBT - 1, 0.5 * smoothstep(0.5, 1.0, t), 0); wp = np.where(j > 0, 0.5 * (1 - smoothstep(0.0, 0.5, t)), 0)
    return j, wp, 1 - wn - wp, wn
for t in range(NT):
    idx = np.nonzero(Wt[:, t] > 1e-4)[0]; w = Wt[idx, t]
    j, wp, ws, wn = chain_weights(LL[idx, t], CL[t]["J"])
    for b in range(NBT):
        acc = np.zeros(len(idx)); acc += np.where(j == b, ws, 0) + np.where(j == b + 1, wp, 0) + np.where(j == b - 1, wn, 0)
        m = acc > 1e-4
        if m.any(): addw("T%d_%02d" % (t, b), idx[m], (acc * w)[m])
wm = smoothstep(1.40, 1.60, zz); wtip = smoothstep(1.72, 1.98, zz)
addw("body", ar, bw * (1 - wm)); addw("mantle", ar, bw * wm * (1 - wtip)); addw("mantle_tip", ar, bw * wm * wtip)
log("vertex groups", len(groups))

# ---------------------------------------------------------------- subdivide -> dense skin
LEVEL = 1
ss = base.modifiers.new("ss", 'SUBSURF'); ss.levels = LEVEL; ss.render_levels = LEVEL
dg = bpy.context.evaluated_depsgraph_get(); dg.update()
skin_me = bpy.data.meshes.new_from_object(base.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg); skin_me.name = "skin"
skin = bpy.data.objects.new("skin", skin_me); col.objects.link(skin)
for g in base.vertex_groups:
    if g.name not in skin.vertex_groups: skin.vertex_groups.new(name=g.name)
base.modifiers.clear(); base.hide_render = True; base.hide_viewport = True
ND = len(skin_me.vertices); log("dense skin verts", ND, "attrs", [a.name for a in skin_me.attributes if a.name.startswith("k_")], "vgroups", len(skin.vertex_groups))

P = get_co(skin_me); Nrm = get_no(skin_me)
k_s, k_r, mt, k_under = get_attr(skin_me, "k_s"), get_attr(skin_me, "k_r"), np.clip(get_attr(skin_me, "k_mt"), 0, 1), np.clip(get_attr(skin_me, "k_under"), 0, 1)

eye_e = np.full(ND, 90.0)
for E in EYES:
    _, _, e = eye_coords(P, E); eye_e = np.minimum(eye_e, e)
fold = (0.0050 * np.exp(-((eye_e - 4) / 4.5) ** 2) + 0.0030 * np.exp(-((eye_e - 14) / 4.0) ** 2) + 0.0018 * np.exp(-((eye_e - 24) / 4.0) ** 2)) * (eye_e > -6)
fade = smoothstep(20, 36, eye_e) * smoothstep(-40, -25, -np.abs(eye_e - 0) * 0 + np.where(eye_e < 0, -90, 0))  # no beads inside the socket
fade = np.where(eye_e < 0, 0.0, smoothstep(14, 30, eye_e))
P = P + Nrm * fold[:, None]

sp = (1 - mt) * BEAD_BODY + mt * np.clip(0.26 * k_r, BEAD_MIN, BEAD_BODY)
sp = sp * (1 - 0.2 * k_under)
hgt = 0.30 * sp * (1 - 0.6 * k_under) * fade

# Poisson-disc bead seeds straight on the dense vertices
co = P.tolist(); kd = kdtree.KDTree(ND)
for i in range(ND): kd.insert(co[i], i)
kd.balance()
alive = bytearray(b"\x01") * ND; order = rng.permutation(ND).tolist(); spl = (sp * 0.93).tolist(); seeds = []
for i in order:
    if alive[i]:
        seeds.append(i)
        for _, j, _ in kd.find_range(co[i], spl[i]): alive[j] = 0
seeds = np.array(seeds); NS = len(seeds); log("bead seeds", NS)
kd2 = kdtree.KDTree(NS)
for k, i in enumerate(seeds.tolist()): kd2.insert(co[i], k)
kd2.balance()
I3 = []; D3 = []
for i in range(ND):
    r = kd2.find_n(co[i], 3); I3.append((r[0][1], r[1][1], r[2][1])); D3.append((r[0][2], r[1][2], r[2][2]))
I3 = np.array(I3); D3 = np.array(D3); log("bead lookup")
Dw = D3 / sp[seeds][I3]; o = np.argsort(Dw, axis=1); arD = np.arange(ND)
d1 = Dw[arD, o[:, 0]]; d2 = Dw[arD, o[:, 1]]; sid = I3[arD, o[:, 0]]
tt = (d2 - d1) / (d2 + d1 + 1e-9)
dome = np.sqrt(1 - (1 - np.clip((tt - 0.05) / 0.55, 0, 1)) ** 2)
srnd = rng.random(NS)
P = P + Nrm * (hgt[seeds][sid] * (0.75 + 0.5 * srnd[sid]) * dome)[:, None]
set_co(skin_me, P)

# per-bead colour
Ps = P[seeds]; r1, r2, r3, r4, r5 = (rng.random(NS) for _ in range(5))
n1 = fbm(Ps, 6.5, 41); n1m = fbm(Ps, 3.6, 43); n2 = vnoise(Ps, 4.0, 57)
s_s, mt_s, un_s, ve_s = k_s[seeds], mt[seeds], k_under[seeds], np.clip(get_attr(skin_me, "k_vent"), 0, 1)[seeds]
warm = np.array(PAL_WARM); cool = np.array(PAL_COOL); vent = np.array(PAL_VENT)
colr = warm[(r4 * 5).astype(int) % 5]
mantle_s = (1 - mt_s) * smoothstep(1.45, 1.62, Ps[:, 2] + 0.3 * Ps[:, 1])
prob = (1 - mantle_s) * (0.85 * smoothstep(0.17, 0.27, n1)) + mantle_s * (0.8 * smoothstep(0.07, 0.21, n1m))
is_blotch = r1 < prob; is_speck = (~is_blotch) & (r2 < 0.09)
hb = np.array([4, 3, 4, 0, 3])[((n2 * 0.5 + 0.5) * 5).astype(int) % 5]            # blotches: cobalt / magenta / violet / blue
colr[is_blotch] = cool[hb[is_blotch]]
colr[is_speck] = cool[np.where(r5[is_speck] < 0.55, 2, 0)]                        # single turquoise / electric-blue beads
vf = np.maximum(ve_s, smoothstep(0.28, 0.66, s_s) * mt_s * 0.94)
vf = np.maximum(vf, (1 - mt_s) * smoothstep(1.22, 1.08, Ps[:, 2]))
is_vent = r3 < vf * 0.97
colr[is_vent] = vent[(r4[is_vent] * 5).astype(int) % 5]
spk = is_vent & (r2 < 0.14); colr[spk] = cool[np.where(r5[spk] < 0.4, 2, np.where(r5[spk] < 0.7, 0, 3))]
crest = (mt_s < 0.2) & (np.abs(Ps[:, 0]) < 0.020) & (Ps[:, 2] + 0.3 * Ps[:, 1] > 1.55) & (r1 < 0.65)
colr[crest] = cool[np.where(r5[crest] < 0.5, 2, 0)]
colr = colr * (0.62 + 0.33 * r5)[:, None]
set_attr(skin_me, "bead_col", np.concatenate([colr[sid], np.ones((ND, 1))], 1), 'FLOAT_COLOR')
set_attr(skin_me, "bead_h", dome * (fade > 0.02) + (fade <= 0.02) * 1.0)
set_attr(skin_me, "bead_rnd", srnd[sid]); set_attr(skin_me, "k_fade", fade)
set_attr(skin_me, "rest", P, 'FLOAT_VECTOR')
skin_me.polygons.foreach_set("use_smooth", [True] * len(skin_me.polygons)); skin_me.update()
log("beads + colour")

# ---------------------------------------------------------------- suckers (real geometry)
PROF = [(0.78, -0.35, 0), (0.72, 0.05, 0), (0.70, 0.35, 0), (0.78, 0.58, 0), (0.92, 0.74, 0), (1.00, 0.86, 0), (1.00, 0.95, 0), (0.94, 1.00, 0),
        (0.84, 1.00, 1), (0.76, 0.93, 1), (0.70, 0.80, 1), (0.62, 0.62, 1), (0.48, 0.45, 1), (0.32, 0.34, 1), (0.20, 0.28, 1), (0.14, 0.16, 1), (0.09, 0.04, 1)]
sV = []; sF = []; sRho = []; sIn = []; sRnd = []; sWave = []; sW = []; sAng = []; soff = 0; NSUCK = 0; sI = []
for t, cl in enumerate(CL):
    l = 0.07; side = 1
    while l < cl["L"] - 0.006:
        k = np.searchsorted(cl["ell"], l); r = cl["r"][k]; a = SEC_A * r; rs = 0.43 * a
        C, T, N, B = cl["C"][k], cl["T"][k], cl["N"][k], cl["B"][k]
        rs_j = rs * (1 + rng.uniform(-0.08, 0.08)); tau = math.radians(20 + rng.uniform(-7, 7)); tw = math.radians(rng.uniform(-6, 6))
        ax = unit(-N * math.cos(tau) + side * B * math.sin(tau) + T * math.sin(tw))
        e1 = unit(T - (T @ ax) * ax); e2 = np.cross(ax, e1)
        basep = C + side * B * (0.50 * a) - N * (SEC_BB * r * 0.86)
        seg = 20 if rs > 0.012 else (14 if rs > 0.007 else 10)
        ps = np.linspace(0, 2 * PI, seg, endpoint=False); cs, sn = np.cos(ps), np.sin(ps)
        nr = len(PROF)
        for (rho, h, inside) in PROF:
            ring = basep + rs_j * (rho * (cs[:, None] * e1 + sn[:, None] * e2) + h * 0.72 * ax)
            sV.append(ring); sRho += [rho] * seg; sIn += [inside] * seg; sAng += ps.tolist()
        sV.append((basep + rs_j * 0.02 * ax)[None]); sRho.append(0.0); sIn.append(1); sAng.append(0.0)
        for a_ in range(nr - 1):
            for b_ in range(seg):
                b2 = (b_ + 1) % seg
                sF.append((soff + a_ * seg + b_, soff + a_ * seg + b2, soff + (a_ + 1) * seg + b2, soff + (a_ + 1) * seg + b_))
        cidx = soff + nr * seg
        for b_ in range(seg): sF.append((soff + (nr - 1) * seg + b_, soff + (nr - 1) * seg + (b_ + 1) % seg, cidx))
        nv = nr * seg + 1
        j, wp, ws, wn = chain_weights(np.array([l]), cl["J"])
        sW.append((t, int(j[0]), float(wp[0]), float(ws[0]), float(wn[0]), soff, nv))
        sI.append((t, int(j[0]), basep + rs_j * 0.72 * ax, ax, rs_j))
        sRnd += [rng.random()] * nv; sWave += [0.3 + 0.7 * l / cl["L"]] * nv
        soff += nv; NSUCK += 1
        l += 0.97 * rs; side = -side
suck = new_obj("suckers", np.vstack(sV), sF)
sme = suck.data
set_attr(sme, "sk_ang", sAng); set_attr(sme, "sk_rho", sRho); set_attr(sme, "sk_in", sIn); set_attr(sme, "sk_rnd", sRnd); set_attr(sme, "k_wave", sWave)
set_attr(sme, "rest", np.vstack(sV), 'FLOAT_VECTOR')
sg = {}
for (t, j, wp, ws, wn, o0, nv) in sW:
    ids = list(range(o0, o0 + nv))
    for b, w in ((j - 1, wp), (j, ws), (j + 1, wn)):
        if w > 1e-4:
            nm = "T%d_%02d" % (t, b)
            if nm not in sg: sg[nm] = suck.vertex_groups.new(name=nm)
            sg[nm].add(ids, w, 'REPLACE')
log("suckers", NSUCK, "verts", soff)

# ---------------------------------------------------------------- mucus strands between suckers + hanging drips (real geometry, rigid to one bone)
def sweep(Pp, R, seg=6):
    Pp = np.asarray(Pp); n = len(Pp); T_ = unit(np.gradient(Pp, axis=0))
    a = np.cross(T_, [0, 0, 1.0]); bad = np.linalg.norm(a, axis=1) < 1e-3; a[bad] = np.cross(T_[bad], [1.0, 0, 0]); a = unit(a); b = np.cross(T_, a)
    th = np.linspace(0, 2 * PI, seg, endpoint=False)
    V = (Pp[:, None, :] + R[:, None, None] * (np.cos(th)[None, :, None] * a[:, None, :] + np.sin(th)[None, :, None] * b[:, None, :])).reshape(-1, 3)
    F = [(i * seg + k, i * seg + (k + 1) % seg, (i + 1) * seg + (k + 1) % seg, (i + 1) * seg + k) for i in range(n - 1) for k in range(seg)]
    F += [tuple(range(seg - 1, -1, -1)), tuple(range((n - 1) * seg, n * seg))]
    return V, F
mV = []; mF = []; mG = []; moff = 0; NSTR = 0; NDRIP = 0
for t in range(NT):
    idx = [i for i, q in enumerate(sI) if q[0] == t and q[4] > 0.011]
    for i in rng.choice(idx[:-3], size=min(6, len(idx) - 3), replace=False):
        (_, jb, p0, a0, r0) = sI[i]; (_, _, p1, a1, r1) = sI[i + int(rng.choice([1, 2, 2]))]
        d = unit(p1 - p0); q0 = p0 + d * r0 * 0.85; q1 = p1 - d * r1 * 0.85; u = np.linspace(0, 1, 16)
        sagd = unit(0.5 * (a0 + a1) + np.array([0, 0, -0.7])); sag = np.linalg.norm(q1 - q0) * rng.uniform(0.25, 0.75); u0 = rng.uniform(0.35, 0.65)
        Pp = q0[None] + (q1 - q0)[None] * u[:, None] + sagd[None] * (sag * 4 * u * (1 - u))[:, None]
        R = 0.0008 + 0.0022 * np.abs(2 * u - 1) ** 3 + rng.uniform(0.0015, 0.0032) * np.exp(-((u - u0) / 0.09) ** 2)
        V, F = sweep(Pp, R); mV.append(V); mF += [tuple(moff + k for k in f) for f in F]; mG.append(("T%d_%02d" % (t, jb), moff, len(V))); moff += len(V); NSTR += 1
    for i in rng.choice(idx, size=min(5, len(idx)), replace=False):
        (_, jb, p0, a0, r0) = sI[i]; dn = unit(np.array([0, 0, -1.0]) + 0.35 * a0); u = np.linspace(0, 1, 12); Ld = rng.uniform(0.025, 0.075) * min(1.5, r0 / 0.018)
        q0 = p0 + unit(dn - (dn @ a0) * a0) * r0 * 0.9
        Pp = q0[None] + dn[None] * (Ld * u)[:, None]
        R = 0.0009 + 0.0010 * (1 - u) ** 2 + rng.uniform(0.0028, 0.0052) * np.exp(-((u - 0.86) / 0.11) ** 2)
        V, F = sweep(Pp, R); mV.append(V); mF += [tuple(moff + k for k in f) for f in F]; mG.append(("T%d_%02d" % (t, jb), moff, len(V))); moff += len(V); NDRIP += 1
muc = new_obj("mucus", np.vstack(mV), mF)
mgr = {}
for nm, o0, nv in mG:
    if nm not in mgr: mgr[nm] = muc.vertex_groups.new(name=nm)
    mgr[nm].add(list(range(o0, o0 + nv)), 1.0, 'REPLACE')
log("mucus strands", NSTR, "drips", NDRIP, "verts", moff)

# ---------------------------------------------------------------- eyes, corneas, lids
EV, EF = uvsphere(96, 64)
def eye_matrix(E, rolled):
    X, Y = (E["xr"], E["yr"]) if rolled else (E["x0"], E["y0"])
    M = Matrix.Identity(4)
    for i in range(3): M[i][0], M[i][1], M[i][2], M[i][3] = X[i], Y[i], E["d"][i], E["c"][i]
    return M
def lune(th0, th1, r_in, r_out, edge_at_th0, nl=48, nt=28):
    lam = np.radians(np.linspace(-72, 72, nl)); th = np.radians(np.linspace(th0, th1, nt))
    LA, THh = np.meshgrid(lam, th, indexing='ij')
    dirs = np.stack([np.sin(LA), np.cos(LA) * np.sin(THh), np.cos(LA) * np.cos(THh)], -1)
    edge = math.radians(th0 if edge_at_th0 else th1)
    rim = 0.0035 * np.exp(-((THh - edge) / math.radians(5)) ** 2)
    return slab(dirs * ((r_in + r_out) / 2 + rim / 2)[..., None], dirs, (r_out - r_in) + rim)
for E in EYES:
    tag = "R" if E["side"] > 0 else "L"
    a = np.degrees(np.arccos(np.clip(EV[:, 2], -1, 1))); psi = np.arctan2(EV[:, 1], EV[:, 0])
    rr = EYE_R * (1 - 0.085 * np.cos(np.clip(a / 50, 0, 1) * PI / 2) ** 2) + 0.0005 * np.sin(psi * 56 + 3 * np.sin(a * 0.9)) * (a < 50) * (a > 6)
    eb = new_obj("eye_" + tag, EV * rr[:, None], EF); eb.matrix_world = eye_matrix(E, False)
    set_attr(eb.data, "eyeco", EV * (rr / EYE_R)[:, None], 'FLOAT_VECTOR')
    keep = a < 74
    remap = -np.ones(len(EV), int); remap[keep] = np.arange(keep.sum())
    cf = [tuple(remap[list(f)]) for f in EF if all(keep[list(f)])]
    rc = EYE_R * 1.012 + 0.0030 * np.cos(np.clip(a / 74, 0, 1) * PI / 2) ** 2
    co_ = new_obj("cornea_" + tag, (EV * rc[:, None])[keep], cf); co_.matrix_world = eye_matrix(E, False)
    up = new_obj("lid_up_" + tag, *lune(LID_UP + 5, LID_UP + 88, EYE_R + 0.0055, EYE_R + 0.0130, True)); up.matrix_world = eye_matrix(E, True)
    lo = new_obj("lid_lo_" + tag, *lune(-LID_LO - 88, -LID_LO - 5, EYE_R + 0.0045, EYE_R + 0.0120, False)); lo.matrix_world = eye_matrix(E, True)
log("eyes")

# ---------------------------------------------------------------- save
np.savez(os.path.join(W, "kraken_data_%s.npz" % VARIANT),
         **{"C%d" % t: c["C"] for t, c in enumerate(CL)}, **{"T%d" % t: c["T"] for t, c in enumerate(CL)},
         **{"N%d" % t: c["N"] for t, c in enumerate(CL)}, **{"B%d" % t: c["B"] for t, c in enumerate(CL)},
         **{"ell%d" % t: c["ell"] for t, c in enumerate(CL)}, **{"J%d" % t: c["J"] for t, c in enumerate(CL)},
         **{"r%d" % t: c["r"] for t, c in enumerate(CL)},
         eye_c=np.array([E["c"] for E in EYES]), eye_d=np.array([E["d"] for E in EYES]),
         eye_xr=np.array([E["xr"] for E in EYES]), eye_yr=np.array([E["yr"] for E in EYES]),
         stats=np.array([ND, len(skin_me.polygons), NSUCK, soff, NS]))
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(W, "kraken_model_%s.blend" % VARIANT), compress=True)
log("saved. skin verts", ND, "skin polys", len(skin_me.polygons), "suckers", NSUCK, "beads", NS)
