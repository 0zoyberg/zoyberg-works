"""03_forms .. 06_paint: one clay mesh with constant topology.
forms (Basis) -> detail -> fur_1..5 are shape keys; paint layers are vertex masks.
Every sculpting-stick stroke is a displacement stamp along a short path on the surface."""
import bpy, numpy as np, time
from mathutils import kdtree
import bl, anatomy, body
from sdf import Lap, vertex_normals, quad_edges, vnoise, rot_x

F32 = np.float32
from body import EYE, EYE_R, EYE_G, EYE_S, EYE_H, EYE_V, ALMOND, FACE_UP, MOUTH, MOUTH_N
NOSE = np.array([0.0, -0.826, 0.948])
MOUTH_C = MOUTH.c


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def seg_dist(P, a, b):
    a = np.asarray(a, F32); b = np.asarray(b, F32); ab = b - a
    t = np.clip(((P - a) @ ab) / max(float(ab @ ab), 1e-12), 0, 1)
    return np.linalg.norm(P - (a + t[:, None] * ab), axis=1)


def subdivide(v, q):
    """one Catmull-Clark level (Blender does it), back to numpy"""
    me = bl.new_mesh('tmp_body', v, q); ob = bpy.data.objects.new('tmp_body', me)
    bpy.context.scene.collection.objects.link(ob)
    m = ob.modifiers.new('s', 'SUBSURF'); m.levels = 1; m.render_levels = 1
    dg = bpy.context.evaluated_depsgraph_get(); ev = ob.evaluated_get(dg); em = ev.to_mesh()
    co = np.empty(len(em.vertices) * 3, F32); em.vertices.foreach_get('co', co)
    li = np.empty(len(em.loops), np.int32); em.loops.foreach_get('vertex_index', li)
    ev.to_mesh_clear(); bpy.data.objects.remove(ob); bpy.data.meshes.remove(me)
    return co.reshape(-1, 3), li.reshape(-1, 4)


# ------------------------------------------------------------------ regions, hair flow, fur length
def regions(P, N, J):
    x, y, z = P[:, 0], P[:, 1], P[:, 2]; ax = np.abs(x)
    R = {}
    R['leg'] = sstep(0.50, 0.40, z)
    R['paw'] = sstep(0.12, 0.07, z)
    R['head'] = sstep(-0.44, -0.50, y)
    R['muzzle'] = sstep(-0.69, -0.75, y) * sstep(1.07, 1.0, z)
    R['throat'] = sstep(-0.66, -0.58, y) * sstep(-0.22, -0.32, y) * sstep(0.99, 0.88, z)
    R['belly'] = sstep(-0.1, -0.5, N[:, 2]) * sstep(0.66, 0.56, z) * sstep(-0.35, -0.25, y) * (1 - R['leg'])
    tail = np.array(anatomy.TAIL)[:, :3]
    dt = np.min([seg_dist(P, tail[i], tail[i + 1]) for i in range(len(tail) - 1)], 0)
    R['tail'] = sstep(0.075, 0.055, dt) * sstep(0.83, 0.87, y)
    R['tail_tip'] = sstep(0.085, 0.045, np.linalg.norm(P - tail[-1], axis=1))
    EARC = np.array([anatomy.LIMB['ear_x'], -0.538, anatomy.LIMB['ear_z']], F32)
    R['ear'] = sstep(0.066, 0.048, np.linalg.norm(np.stack([ax, y, z], 1) - EARC, axis=1)) * sstep(float(EARC[2]) - 0.034, float(EARC[2]) - 0.012, z)
    R['ruff'] = sstep(0.085, 0.11, ax) * sstep(-0.69, -0.64, y) * sstep(-0.46, -0.52, y) * sstep(1.02, 0.94, z)
    Pm = P.copy(); Pm[:, 0] = ax
    de = np.linalg.norm(Pm - EYE.astype(F32), axis=1)
    R['eye'] = sstep(0.0016, 0.0006, np.abs(de - EYE_R)) * sstep(0.004, 0.008, (Pm - EYE.astype(F32)) @ EYE_G.astype(F32))
    R['eye_d'] = ALMOND.dist(Pm[:, 0], Pm[:, 1], Pm[:, 2])          # distance from the lid opening
    R['nose'] = sstep(0.034, 0.027, np.linalg.norm(P - NOSE.astype(F32), axis=1)) * sstep(0.924, 0.931, z) * sstep(-0.803, -0.814, y)
    rel = P - MOUTH_C.astype(F32); hgt = rel @ MOUTH_N.astype(F32)
    inside = sstep(0.0045, 0.0015, MOUTH.dist(x, y, z))
    R['mouth'] = inside
    R['jaw'] = sstep(0.001, -0.004, hgt) * sstep(-0.60, -0.665, y) * sstep(0.105, 0.085, ax) * sstep(0.90, 0.875, z)
    toes = []
    for sd in ('L', 'R'):
        j = J[sd]; s = np.sign(j['shoulder'][0])
        for base, offs, dz in ((j['mcp'], ((-0.05, -0.068), (-0.018, -0.09), (0.018, -0.09), (0.05, -0.07)), -0.031),
                               (j['mtp'], ((-0.044, -0.062), (-0.016, -0.082), (0.016, -0.082), (0.044, -0.064)), -0.026)):
            for dx, dy in offs: toes.append(base + np.array([s * dx, dy, dz]))
    R['toes'] = np.array(toes)
    dc = np.min([np.linalg.norm(P - (t + np.array([0, -0.036, 0.0])).astype(F32), axis=1) for t in toes], 0)
    R['claw'] = sstep(0.011, 0.006, dc)
    R['bare'] = np.clip(R['eye'] + R['nose'] + R['mouth'] + sstep(0.010, 0.003, R['eye_d']), 0, 1)
    return R


def hair_flow(P, N, R, lap):
    """the hair-flow map: backward along the body, down the legs, forward on the muzzle, whorls at the shoulders"""
    n = len(P); x = P[:, 0]
    f = np.tile(np.array([0, 1.0, 0], F32), (n, 1))
    f[:, 0] += 0.4 * np.sign(x) * R['head']
    mix = lambda f, v, w: f * (1 - w[:, None]) + np.asarray(v, F32)[None] * w[:, None]
    f = mix(f, (0, -1.0, -0.25), R['muzzle'])
    f = mix(f, (0, 0.45, -1.0), R['throat'])
    f = mix(f, (0, 0.15, -1.0), R['leg'])
    f = mix(f, (0, 0.55, -0.83), R['tail'])
    f = mix(f, (0, 0.2, 1.0), R['ear'])
    for s in (1, -1):
        c = np.array([0.20 * s, -0.19, 0.74], F32); r = P - c
        rot = np.cross(np.array([s, 0, 0], F32), r); rot /= np.maximum(np.linalg.norm(rot, axis=1, keepdims=True), 1e-6)
        w = np.exp(-(np.linalg.norm(r, axis=1) / 0.085) ** 2) * 0.92
        f = f * (1 - w[:, None]) + rot * w[:, None]
    for _ in range(2):
        f = f - (np.einsum('ij,ij->i', f, N))[:, None] * N
        f = lap.smooth(f, 2, 0.5)
    f = f - (np.einsum('ij,ij->i', f, N))[:, None] * N
    l = np.linalg.norm(f, axis=1, keepdims=True)
    alt = np.cross(N, np.array([1, 0, 0], F32)); alt /= np.maximum(np.linalg.norm(alt, axis=1, keepdims=True), 1e-6)
    f = np.where(l > 0.05, f / np.maximum(l, 1e-6), alt)
    return f.astype(F32)


def fur_length(P, R):
    """stroke length of the comb per region: finer on the face, longer on the throat ruff and the belly"""
    L = np.full(len(P), 0.040, F32)
    def to(v, w): return L * (1 - w) + v * w
    L = to(0.028, R['leg']); L = to(0.016, R['paw'])
    L = to(0.020, R['head']); L = to(0.014, R['muzzle']); L = to(0.012, R['ear'])
    L = to(0.050, R['ruff']); L = to(0.060, R['throat']); L = to(0.050, R['belly']); L = to(0.040, R['tail'])
    return L.astype(F32)


# ------------------------------------------------------------------ the stroke engine
class Stick:
    """programmatic sculpting stick: each stroke is a groove with raised lips, stamped into the mesh"""
    def __init__(s, P, N, log=print):
        s.P = P; s.N = N; s.log = log
        t = time.time(); s.kd = kdtree.KDTree(len(P))
        for i, p in enumerate(P.tolist()): s.kd.insert(p, i)
        s.kd.balance(); log(f'    kd-tree {len(P)} verts {time.time() - t:.1f}s')
        s.total = 0

    def snap(s, pts):
        return np.array([s.kd.find(tuple(p))[1] for p in pts], np.int64)

    def stamp(s, si, D, L, sig, dep, curv=None, ridge=0.55, count_ids=None):
        """si: start vertex ids, D: unit directions, L: lengths, sig: groove half-width, dep: depth (+ carves in).
        returns per-vertex displacement along the normal and the number of strokes that changed the mesh"""
        P, N, kd = s.P, s.N, s.kd; K = len(si)
        S = P[si]; Nk = N[si]
        D = D - np.einsum('ij,ij->i', D, Nk)[:, None] * Nk; D /= np.maximum(np.linalg.norm(D, axis=1, keepdims=True), 1e-9)
        Bn = np.cross(Nk, D)
        curv = np.zeros(K, F32) if curv is None else curv
        disp = np.zeros(len(P), np.float64); touched = np.zeros(K, bool)
        C = S + D * (L * 0.5)[:, None]; Rq = L * 0.5 + 2.7 * sig
        CH = 1500
        for c0 in range(0, K, CH):
            vid, cnt = [], np.zeros(min(CH, K - c0), np.int64)
            Cl = C[c0:c0 + CH].tolist(); Rl = Rq[c0:c0 + CH].tolist()
            for k in range(len(Cl)):
                r = kd.find_range(Cl[k], Rl[k]); cnt[k] = len(r); vid.append(np.fromiter((e[1] for e in r), np.int64, len(r)))
            vid = np.concatenate(vid) if vid else np.zeros(0, np.int64); kk = np.repeat(np.arange(c0, c0 + len(Cl)), cnt)
            rel = P[vid] - S[kk]
            u = np.einsum('ij,ij->i', rel, D[kk]); w = np.einsum('ij,ij->i', rel, Bn[kk]); hg = np.einsum('ij,ij->i', rel, Nk[kk])
            Lk = L[kk]; sg = sig[kk]
            fu = np.clip(u / Lk, 0, 1); w = w - curv[kk] * (fu - 0.5) ** 2 * Lk
            a = np.clip(np.sin(np.pi * fu), 0, 1) ** 0.6 * ((u > 0) & (u < Lk))
            prof = -np.exp(-(w / sg) ** 2) + ridge * np.exp(-((np.abs(w) - 1.7 * sg) / (0.8 * sg)) ** 2)
            dv = dep[kk] * a * prof * np.exp(-(hg / (4 * sg)) ** 2)
            disp += np.bincount(vid, dv, len(P))
            touched[c0:c0 + len(Cl)] = np.bincount(kk - c0, np.abs(dv), len(Cl)) > 1e-7
        nstrokes = int(touched.sum()) if count_ids is None else int(len(np.unique(count_ids[touched])))
        s.total += nstrokes
        return disp.astype(F32), nstrokes

    def polyline(s, pts, sig, dep, sid):
        """a long stroke through 3D points (snapped to the surface): arrays for stamp()"""
        vi = s.snap(pts); P = s.P
        a = vi[:-1]; b = vi[1:]; d = P[b] - P[a]; l = np.linalg.norm(d, axis=1); ok = l > 1e-4
        a, d, l = a[ok], d[ok], l[ok]
        return a, d / l[:, None], (l * 1.25).astype(F32), np.full(len(a), sig, F32), np.full(len(a), dep, F32), np.full(len(a), sid, np.int64)


def detail_strokes(st, P, N, R, flow, J, B, rng):
    """04_detail: stick marks all over + creases, lids, lips, toes, muscle borders. returns displacement, stroke count"""
    n = len(P); parts = []; sid = 0
    def circle(c, ax1, ax2, r1, r2, k=28, a0=0, a1=2 * np.pi):
        t = np.linspace(a0, a1, k); return [c + ax1 * r1 * np.cos(a) + ax2 * r2 * np.sin(a) for a in t]
    Y = np.array([0, 1.0, 0]); Z = np.array([0, 0, 1.0]); Xa = np.array([1.0, 0, 0])
    lines = []      # (points, sigma, depth)
    for s in (1, -1):
        e = EYE * [s, 1, 1]; g = EYE_G * [s, 1, 1]
        a1 = np.cross(g, Z); a1 /= np.linalg.norm(a1); a2 = np.cross(a1, g)
        hh = EYE_H * [s, 1, 1] * s; vv = EYE_V * [s, 1, 1]; es = EYE_S * [s, 1, 1]
        lines.append((circle(es, hh, vv, 0.027, 0.0165, 26), 0.002, 0.0009))            # lid crease
        lines.append((circle(es, hh, vv, 0.036, 0.026, 24, 0.2, np.pi - 0.2), 0.0026, 0.0009))   # brow fold
        lines.append(([es + np.array([-0.022 * s, -0.012, -0.012]) + t * np.array([-0.012 * s, -0.03, -0.055]) for t in np.linspace(0, 1, 10)], 0.0024, 0.0008))  # tear line
        for k in range(4):                                                                          # neck folds
            p0 = np.array([0.02 * s, -0.47 + 0.05 * k, 1.19]); p1 = np.array([0.16 * s, -0.40 + 0.055 * k, 0.80])
            lines.append(([p0 + (p1 - p0) * t + Y * 0.02 * np.sin(np.pi * t) for t in np.linspace(0, 1, 22)], 0.0045, 0.0016))
    for sd in ('L', 'R'):
        j = J[sd]; s = np.sign(j['shoulder'][0])
        el = j['elbow']
        for k in range(4):                                                                          # elbow folds
            c = el + np.array([0.02 * s, 0.045 - 0.012 * k, 0.03 - 0.03 * k])
            lines.append(([c + np.array([0.075 * s * np.cos(a), 0.03 * np.sin(a) + 0.02 * abs(np.cos(a)), 0.012 * np.sin(a)]) for a in np.linspace(-1.2, 1.2, 14)], 0.0038, 0.0015))
        for base, offs in ((j['mcp'], (-0.034, 0.0, 0.034)), (j['mtp'], (-0.03, 0.0, 0.03))):     # grooves between the toes
            for dx in offs:
                lines.append(([base + np.array([s * dx, -0.045 - 0.065 * t, 0.03 - 0.045 * t ** 2]) for t in np.linspace(0, 1, 9)], 0.003, 0.0022))
    for (name, c, r, Rm) in B:                                                                      # muscle borders
        if abs(c[0]) < 0.05 or 'belly' in name: continue
        sgn = np.sign(c[0]); c2 = c + np.array([sgn * r[0] * 0.9, 0, 0])
        lines.append((circle(c2, Rm[:, 1], Rm[:, 2], r[1] * 0.95, r[2] * 0.95, 30), 0.009, 0.0013))
    for pts, sg, dp in lines:
        parts.append(st.polyline(pts, sg, dp, sid)); sid += 1
    # whisker-pad dimples
    dots = []
    for s in (1, -1):
        for row in range(3):
            for k in range(5):
                dots.append(np.array([s * (0.022 + 0.011 * k), -0.80 + 0.012 * k, 0.905 - 0.013 * row]))
    di = st.snap(dots)
    parts.append((di, np.tile(Y, (len(di), 1)), np.full(len(di), 0.005, F32), np.full(len(di), 0.0022, F32), np.full(len(di), 0.0016, F32), sid + np.arange(len(di))))
    sid += len(di)
    # stick marks: short scratches along the muscle fibres, some pressed in, some raised
    K = 13000
    w = 1.0 - R['bare']; si = rng.choice(n, K, p=w / w.sum())
    ang = rng.normal(0, 0.5, K); d = flow[si]; bn = np.cross(N[si], d)
    d = d * np.cos(ang)[:, None] + bn * np.sin(ang)[:, None]
    parts.append((si, d, rng.uniform(0.012, 0.034, K).astype(F32), rng.uniform(0.0019, 0.003, K).astype(F32),
                  (rng.choice([1, 1, 1, -0.7], K) * rng.uniform(0.0004, 0.0009, K)).astype(F32), sid + np.arange(K)))
    A = [np.concatenate([p[i] for p in parts]) for i in range(6)]
    disp, cnt = st.stamp(A[0], A[1].astype(F32), A[2], A[3], A[4], count_ids=A[5])
    return np.clip(disp, -0.004, 0.003), cnt


FUR_PASSES = [   # name, strokes, region weight fn, length scale, sigma scale, depth scale
    ('undercoat', 30000, lambda R: np.ones_like(R['leg']), 1.3, 1.3, 0.9),
    ('head_neck', 26000, lambda R: np.clip(R['head'] + R['throat'] + R['ruff'], 0, 1) + 0.02, 0.9, 0.9, 1.0),
    ('torso', 30000, lambda R: (1 - R['head']) * (1 - R['leg']) + 0.02, 1.0, 1.0, 1.0),
    ('legs_tail', 24000, lambda R: np.clip(R['leg'] + R['tail'], 0, 1) + 0.02, 1.0, 0.95, 1.0),
    ('finish', 26000, lambda R: 0.6 + 2.0 * np.clip(R['throat'] + R['belly'] + R['ruff'], 0, 1), 1.25, 0.85, 1.15),
]


def fur_pass(st, P, N, R, flow, Lmap, spec, rng):
    name, K, wfn, ls, ss, ds = spec; n = len(P)
    w = wfn(R) * (1 - R['bare']) / Lmap            # short hair needs more strokes per area
    si = rng.choice(n, K, p=w / w.sum())
    ang = rng.normal(0, 0.07, K); d = flow[si]; bn = np.cross(N[si], d)
    d = d * np.cos(ang)[:, None] + bn * np.sin(ang)[:, None]
    L = (Lmap[si] * ls * rng.uniform(0.7, 1.3, K)).astype(F32)
    sig = ((0.0013 + 0.02 * Lmap[si]) * ss).astype(F32)
    dep = ((0.00035 + 0.012 * Lmap[si]) * ds * rng.uniform(0.7, 1.2, K)).astype(F32)
    curv = rng.normal(0, 0.2, K).astype(F32)
    disp, cnt = st.stamp(si, d.astype(F32), L, sig, dep, curv, ridge=0.7)
    lim = (0.0007 + 0.05 * Lmap).clip(0, 0.0028)
    return np.clip(disp, -lim, lim), cnt


# ------------------------------------------------------------------ paint masks
def paint_masks(P, N, R, J):
    x, y, z = P[:, 0], P[:, 1], P[:, 2]; ax = np.abs(x); n = len(P)
    nz = vnoise(P, 9.0, 3) * 0.5 + vnoise(P, 31.0, 4) * 0.25
    under = sstep(-0.15, -0.7, N[:, 2] + nz * 0.25) * sstep(0.74, 0.62, z) * sstep(-0.50, -0.40, y)
    inner = sstep(0.25, 0.7, -N[:, 0] * np.sign(x)) * R['leg'] * 0.5
    throat = R['throat'] * sstep(0.1, -0.4, N[:, 2] + N[:, 1] * 0.3 + nz * 0.2) * 0.85
    muzz = sstep(-0.705, -0.745, y + nz * 0.01) * sstep(0.925, 0.895, z + nz * 0.01) * 0.9
    chin = R['jaw']
    ruff = R['ruff'] * sstep(0.95, 0.86, z) * 0.35
    eyering = sstep(0.016, 0.006, R['eye_d']) * (1 - R['eye']) * 0.4
    earin = R['ear'] * sstep(0.0, -0.4, N[:, 1]) * 0.3
    toes = sstep(0.085, 0.04, z) * 0.3
    cream = np.clip(np.max([under, inner, throat, muzz, chin, ruff, eyering, earin, toes], 0), 0, 1)
    # faint rosettes on flanks and legs, bars on the legs, rings on the tail
    c1 = vnoise(P * np.array([1, 1, 1.3], F32), 30.0, 7); c2 = vnoise(P, 70.0, 8)
    blot = sstep(0.26, 0.46, c1 + 0.35 * c2) * (1 - 0.8 * sstep(0.52, 0.72, c1 + 0.35 * c2)) * 0.8
    flank = sstep(0.25, 0.7, np.abs(N[:, 0])) * sstep(-0.52, -0.40, y)
    bars = sstep(0.35, 0.75, np.sin(z * 58 + c1 * 2.2 + y * 9)) * R['leg'] * sstep(0.06, 0.14, z)
    rings = sstep(0.2, 0.7, np.sin(y * 95 - z * 40)) * R['tail']
    stripe = sstep(0.45, 0.8, np.sin(y * 42 + c1 * 2.5)) * sstep(0.2, 0.6, N[:, 2]) * sstep(-0.3, -0.2, y) * 0.5     # dorsal bars
    spots = np.clip(np.max([blot * flank, bars, rings, stripe], 0) * (1 - 0.85 * cream), 0, 1)
    spots += sstep(0.5, 0.9, N[:, 2]) * sstep(0.07, 0.0, ax) * sstep(-0.45, -0.3, y) * 0.5                              # darker spine line
    # dark: ear backs, tail tip, eye liner, whisker dots, tear line
    earback = R['ear'] * sstep(0.0, 0.35, N[:, 1])
    white_spot = sstep(0.022, 0.012, np.linalg.norm(np.stack([ax, y, z], 1) - np.array([anatomy.LIMB['ear_x'] + 0.012, -0.522, anatomy.LIMB['ear_z'] + 0.014], F32), axis=1))
    liner = sstep(0.009, 0.003, R['eye_d']) * (1 - R['eye'])
    dark = np.clip(np.max([earback * (1 - white_spot), R['tail_tip'], liner], 0), 0, 1)
    dots = np.zeros(n, F32)
    for s in (1, -1):
        for row in range(3):
            for k in range(5):
                c = np.array([s * (0.022 + 0.011 * k), -0.80 + 0.012 * k, 0.905 - 0.013 * row], F32)
                dots = np.maximum(dots, sstep(0.0065, 0.003, np.linalg.norm((P - c) * np.array([1, 0.25, 1], F32), axis=1)))
    dark = np.maximum(dark, dots * 0.8)
    for s in (1, -1):                                   # tear line: inner eye corner down to the lip above the sabre
        a = np.array([s * (EYE_S[0] - 0.019), EYE_S[1] - 0.012, EYE_S[2] - 0.010])
        b = np.array([s * 0.036, -0.796, 0.915])
        dark = np.maximum(dark, sstep(0.0065, 0.0025, seg_dist(P, a.astype(F32), b.astype(F32))) * 0.55 * (1 - R['eye']))
    cream = np.clip(cream * (1 - earback) + white_spot * R['ear'], 0, 1)
    lipline = sstep(0.011, 0.005, np.abs((P - MOUTH_C.astype(F32)) @ MOUTH_N.astype(F32))) * sstep(-0.66, -0.70, y) * sstep(0.10, 0.08, ax) * 0.9
    mouth = np.clip(np.maximum(R['mouth'], lipline), 0, 1)
    A = np.stack([cream, np.clip(spots, 0, 1), dark, R['nose']], 1).astype(F32)
    Bm = np.stack([mouth, R['claw'], R['eye'], np.zeros(n, F32)], 1).astype(F32)
    return A, Bm


def blink_key(P, N, R):
    """upper lid slides down over the eyeball"""
    out = P.copy()
    for s in (1, -1):
        m = np.array([s, 1, 1]); e = (EYE * m).astype(F32); g = (EYE_G * m).astype(F32)
        hx = (EYE_H * m * s).astype(F32); v = (EYE_V * m).astype(F32)
        rel = P - e; d = np.linalg.norm(rel, axis=1)
        a = rel @ hx; b = rel @ v; c = rel @ g
        th = np.arctan2(b, np.maximum(c, 1e-4))                       # angle above the eye's horizontal axis
        w = sstep(0.04, 0.03, d) * sstep(0.03, 0.022, np.abs(a)) * sstep(0.002, 0.008, c) * (1 - R['eye']) * (np.sign(P[:, 0]) == s)
        far = 1.25; rim = 0.42; low = -0.48
        t = np.clip((th - rim) / (far - rim), 0, 1)
        th2 = np.where(th > rim * 0.6, low + (far - low) * t, th)
        rr = np.sqrt(b * b + c * c); rr2 = np.maximum(rr, np.sqrt(np.maximum((EYE_R + 0.0025) ** 2 - a * a, 1e-8)))
        tgt = e + hx[None] * a[:, None] + v[None] * (rr2 * np.sin(th2))[:, None] + g[None] * (rr2 * np.cos(th2))[:, None]
        sel = (w > 0.01) & (th > rim * 0.6)
        out[sel] = P[sel] + (tgt[sel] - P[sel]) * w[sel][:, None]
    return out


# ------------------------------------------------------------------ the whole body pass
def build_body(J, B, h=0.006, log=print, seed=11):
    rng = np.random.default_rng(seed); T = {}; t0 = time.time()
    ops = body.body_ops(J, B)
    F = body.build_field(ops, h, fine=((-0.19, 0.19, 0.8 * h), (-0.87, -0.50, 0.5 * h), (0.76, 1.24, 0.5 * h)))   # finer clay on the head
    v0, q0 = F.mesh()
    lap0 = Lap(len(v0), quad_edges(q0)); v0 = lap0.smooth(v0, 3, 0.5)
    v, q = subdivide(v0, q0)
    log(f'    voxel remesh {len(v0)} -> subdivided {len(v)} verts, {len(q)} quads  ({time.time() - t0:.1f}s)')
    v = body.project(ops, v, 2, log)
    lap = Lap(len(v), quad_edges(q))
    D = v.astype(F32); N = vertex_normals(D, q)
    # 03_forms: the raw merged lump = the same vertices pressed onto a cruder SDF (blobs + hull, no face, no toes)
    fops = body.body_ops(J, B, forms=True)
    Fm = body.project(fops, D, 5, None, clip=0.03)
    Fm = lap.smooth(Fm, 12, 0.5)
    Fm = Fm + vertex_normals(Fm, q) * (0.0035 * vnoise(D, 14.0, 5))[:, None]
    T['forms'] = time.time() - t0; t1 = time.time()
    R = regions(D, N, J); flow = hair_flow(D, N, R, lap); Lmap = fur_length(D, R)
    st = Stick(D, N, log)
    d4, n4 = detail_strokes(st, D, N, R, flow, J, B, rng)
    Dd = D + N * d4[:, None]
    T['detail'] = time.time() - t1; t2 = time.time(); log(f'    04_detail: {n4} strokes ({T["detail"]:.1f}s)')
    vol = (0.002 + 0.06 * Lmap) * (1 - R['bare']) * (1 - 0.6 * R['paw'])           # fur lifts the surface a little
    furs, counts = [], []
    for i, spec in enumerate(FUR_PASSES):
        d, c = fur_pass(st, D, N, R, flow, Lmap, spec, rng)
        if i == 0: d = d + vol
        furs.append((Dd + N * d[:, None]).astype(F32)); counts.append(c)
        import resource; log(f'    05_fur pass {i + 1} {spec[0]}: {c} strokes  (peak RSS {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**30:.2f} GB)')
    T['fur'] = time.time() - t2; t3 = time.time()
    A, Bm = paint_masks(D, N, R, J)
    T['paint'] = time.time() - t3
    return dict(q=q, forms=Fm.astype(F32), detail=Dd.astype(F32), furs=furs, rest=D, normals=N, pA=A, pB=Bm,
                blink=blink_key(Dd, N, R), jaw=R['jaw'], strokes_detail=n4, strokes_fur=counts, lap=lap, times=T, ops=ops)


def make_body_object(data, coll, mat):
    me = bl.new_mesh('SmilodonClay', data['forms'], data['q'])
    ob = bl.new_obj('SmilodonClay', me, coll, mat)
    n = len(data['forms'])
    ob.shape_key_add(name='Basis')
    def key(name, co, rel):
        k = ob.shape_key_add(name=name); k.data.foreach_set('co', np.ascontiguousarray(co, F32).ravel())
        k.relative_key = me.shape_keys.key_blocks[rel]; k.value = 0.0; k.slider_max = 1.0
        return k
    key('detail', data['detail'], 'Basis')
    for i, f in enumerate(data['furs']): key(f'fur_{i + 1}', f, 'detail')
    key('blink', data['blink'], 'detail')
    for nm, arr in (('pA', data['pA']), ('pB', data['pB'])):
        a = me.color_attributes.new(nm, 'FLOAT_COLOR', 'POINT'); a.data.foreach_set('color', np.ascontiguousarray(arr, F32).ravel())
    a = me.attributes.new('rest', 'FLOAT_VECTOR', 'POINT'); a.data.foreach_set('vector', np.ascontiguousarray(data['rest'], F32).ravel())
    me.update()
    return ob
