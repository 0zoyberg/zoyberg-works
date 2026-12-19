"""01_bones: every bone of the Smilodon as its own little clay solid (SDF -> voxel remesh).
The skeleton is posed like the living animal in the reference views so it fits inside the body."""
import numpy as np
from sdf import Sph, Ell, Cone, chain, Field, mirror_prim, mirror_mesh, frame_from_axis, rot_x, rot_y, rot_z, vnoise
from anatomy import skull_pt, jaw_pt, R_SK, SPINE, path_points, limb_joints, JAW_OPEN, JAW_HINGE

CM = 0.01
X = np.array([1.0, 0, 0])


def solid(ops, h, lump=0.0004, seed=0):
    """ops: list of (sign, prim-or-list, k). returns (verts, quads)"""
    flat = []
    for sg, p, k in ops:
        if sg > 0: flat += p if isinstance(p, list) else [p]
    F = Field.around(flat, h, pad=4 * h)
    for sg, p, k in ops:
        (F.add if sg > 0 else F.cut)(p, k)
    v, q = F.mesh()
    if lump: v = v + (vnoise(v, 55.0, seed)[:, None] * lump)       # thumb-pressed, not machined
    return v.astype(np.float32), q


def both(p):
    return (p + [mirror_prim(a) for a in p]) if isinstance(p, list) else [p, mirror_prim(p)]


def xf(p, R, t):
    """move a local primitive into the world"""
    if isinstance(p, list): return [xf(a, R, t) for a in p]
    if isinstance(p, Sph): return Sph(R @ p.c + t, p.r)
    if isinstance(p, Ell): return Ell(R @ p.c + t, p.r, R @ p.R)
    return Cone(R @ p.a + t, R @ p.b + t, p.ra, p.rb, None if p.flat is None else R @ p.flat, p.sx)


# ------------------------------------------------------------------ skull (the hook of the film)
def SE(f, l, u, rf, rl, ru, pitch=0.0, yaw=0.0, pt=skull_pt, R0=R_SK):
    return Ell(pt(f, l, u), np.array([rl, rf, ru]) * CM, R0 @ rot_x(pitch) @ rot_z(yaw))


def SC(a, b, ra, rb, sx=1.0, pt=skull_pt):
    return Cone(pt(*a), pt(*b), ra * CM, rb * CM, X if sx != 1.0 else None, sx)


def skull_ops():
    o = []
    A = lambda p, k=0.008: o.append((1, p, k))
    C = lambda p, k=0.004: o.append((-1, p, k))
    A(SE(6.5, 0, 4.2, 7.6, 4.6, 4.7), 0)                                  # braincase
    A(SE(16.5, 0, 3.4, 6.0, 5.0, 3.6), 0.015)                             # frontals between the orbits
    A(SE(22.3, 0, 0.3, 5.6, 4.3, 4.3), 0.015)                             # short, tall rostrum
    A(SE(27.8, 0, -1.9, 2.7, 2.7, 1.7), 0.010)                            # premaxilla
    A(SE(18.5, 0, -2.3, 9.5, 4.5, 1.1), 0.008)                            # palate
    A(both(SC((25.4, 3.7, -2.7), (21.0, 4.4, 3.2), 1.9, 1.4)), 0.010)     # sabre root swellings
    A(chain([skull_pt(*p) for p in [(15.0, 0, 6.0), (8.0, 0, 8.0), (1.0, 0, 9.9), (-2.4, 0, 10.2)]], [0.008, 0.012, 0.016, 0.012], flat=X, sx=0.33), 0.008)  # sagittal crest rising to the inion
    A(SE(-1.2, 0, 6.6, 1.0, 5.3, 3.9, pitch=-0.28), 0.008)                # nuchal crest
    A(SE(1.4, 0, 7.6, 3.2, 0.7, 2.7), 0.008)                              # crest root
    A(SE(0.6, 0, 2.0, 2.2, 4.3, 3.6), 0.010)                              # occiput
    A(both(SE(-0.2, 1.9, -0.3, 1.5, 1.3, 1.1)), 0.004)                    # condyles
    A(both(SC((2.0, 6.0, 1.2), (3.3, 6.7, -5.2), 2.1, 1.3)), 0.008)       # huge mastoid process
    A(both(SE(4.6, 3.0, -2.0, 2.1, 1.5, 1.3)), 0.005)                     # auditory bulla
    arch = chain([skull_pt(*p) for p in [(18.2, 5.8, -1.3), (15.5, 8.6, -1.5), (12.0, 9.9, -1.3), (8.5, 9.7, -1.1), (6.0, 8.3, -1.3), (3.8, 6.0, 0.3)]],
                 [r * CM for r in (2.0, 1.85, 1.5, 1.25, 1.35, 1.6)], flat=X, sx=0.36)
    A(both(arch), 0.006)                                                  # zygomatic arch
    A(both(SE(18.6, 5.2, -0.8, 2.6, 2.0, 2.3)), 0.010)                    # jugal root
    A(both(SC((14.6, 9.4, 0.0), (14.9, 9.0, 1.5), 0.8, 0.5)), 0.005)    # postorbital process (jugal)
    A(both(SC((16.8, 4.4, 5.3), (15.7, 6.8, 4.2), 1.2, 0.7)), 0.008)     # postorbital process (frontal)
    A(both(SE(6.0, 7.6, -1.9, 1.3, 2.3, 0.9)), 0.005)                     # glenoid
    A(both(SC((12.0, 1.6, -2.5), (8.0, 2.0, -3.3), 0.8, 0.6)), 0.004)     # pterygoids
    C(both(Sph(skull_pt(17.6, 7.0, 2.4), 2.5 * CM)), 0.004)               # orbits
    C(both(SE(11.0, 7.3, 1.8, 4.2, 2.3, 3.6)), 0.005)                     # temporal fossae
    C(SE(27.9, 0, 0.7, 3.2, 1.9, 2.3, pitch=0.5), 0.004)                  # nasal opening
    C(both(Sph(skull_pt(21.0, 5.3, 0.2), 0.7 * CM)), 0.002)               # infraorbital foramen
    C(Sph(skull_pt(-1.4, 0, 0.2), 1.2 * CM), 0.002)                       # foramen magnum
    C(SE(15.0, 0, -3.9, 8.0, 2.6, 1.2), 0.004)                            # vault of the palate
    for l in (-2.0, -1.2, -0.4, 0.4, 1.2, 2.0):                           # incisor arc
        A(SC((29.5 - 0.3 * abs(l), l, -2.6), (30.5 - 0.35 * abs(l), l * 1.06, -4.6), 0.5, 0.3), 0.0015)
    A(both(SE(16.8, 5.3, -3.9, 2.0, 0.65, 1.3)), 0.003)                   # P4 carnassial
    A(both(SC((16.2, 5.3, -4.0), (16.0, 5.3, -5.2), 0.6, 0.22)), 0.002)
    A(both(SC((17.9, 5.3, -4.0), (18.0, 5.3, -4.9), 0.5, 0.2)), 0.002)
    A(both(SE(20.4, 4.9, -3.5, 0.9, 0.5, 0.9)), 0.002)                    # P3
    return o


SABRE_PATH = [(24.9, -0.5), (25.4, -3.2), (25.9, -7.4), (25.8, -11.8), (25.0, -16.2), (23.5, -20.5)]
SABRE_R = (1.6, 1.85, 1.6, 1.25, 0.8, 0.12)
SABRE_LAT = 3.9


def sabre_ops(side=1, pt=skull_pt):
    pts = [pt(f, SABRE_LAT * side, u) for f, u in SABRE_PATH]
    o = [(1, chain(pts, [r * CM for r in SABRE_R], flat=X, sx=0.45), 0.003)]
    # fine serrations along both cutting edges
    P = np.array(pts); R = np.array(SABRE_R) * CM
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1); cum = np.r_[0, np.cumsum(seg)]
    for s in np.arange(cum[1] + 0.004, cum[-1] - 0.006, 0.0026):
        i = np.searchsorted(cum, s, 'right') - 1; t = (s - cum[i]) / seg[i]
        c = P[i] + t * (P[i + 1] - P[i]); r = R[i] + t * (R[i + 1] - R[i]); d = (P[i + 1] - P[i]) / seg[i]
        n = np.cross(d, X); n /= np.linalg.norm(n)
        for sg in (1, -1):
            o.append((1, Sph(c + n * sg * (r - 0.0002), 0.00085), 0.0003))
    return o


def mandible_ops(open_a=JAW_OPEN):
    pt = lambda f, l, u: jaw_pt(f, l, u, open_a)
    R0 = R_SK @ rot_x(open_a)
    E = lambda *a, **k: SE(*a, pt=pt, R0=R0, **k)
    K = lambda *a, **k: SC(*a, pt=pt, **k)
    o = []
    A = lambda p, k=0.005: o.append((1, p, k))
    ram = chain([pt(*p) for p in [(6.5, 7.4, -3.0), (8.5, 6.7, -5.6), (13, 5.6, -7.2), (19, 4.4, -8.3), (24.5, 2.8, -8.8), (27.6, 0.9, -8.9)]],
                [r * CM for r in (1.1, 1.7, 1.9, 1.8, 1.7, 1.6)], flat=X, sx=0.42)
    A(both(ram), 0)
    A(both(E(6.5, 7.3, -3.0, 0.8, 1.7, 0.8)), 0.003)                      # condyle
    A(both(K((8.5, 6.6, -6.3), (5.6, 6.4, -6.7), 1.0, 0.6)), 0.004)       # angular process
    A(both(K((10.0, 6.2, -5.0), (8.3, 6.6, -1.5), 1.4, 0.7, sx=0.4)), 0.005)  # low coronoid
    A(E(27.6, 0, -9.2, 1.5, 2.3, 2.0), 0.006)                             # symphysis
    A(both(E(26.8, 1.9, -11.6, 1.9, 0.8, 2.9)), 0.006)                    # mental flange guarding the sabres
    for l in (-1.4, -0.85, -0.3, 0.3, 0.85, 1.4):
        A(K((28.4, l, -7.8), (28.8, l, -6.6), 0.38, 0.25), 0.002)
    A(both(K((27.6, 2.2, -7.6), (27.9, 2.3, -5.6), 0.6, 0.2)), 0.002)     # small lower canine
    A(both(E(18.8, 4.5, -6.4, 0.9, 0.5, 0.8)), 0.002)                     # p4
    A(both(E(15.3, 5.1, -5.9, 1.8, 0.55, 1.1)), 0.003)                    # m1 carnassial
    A(both(K((15.9, 5.1, -5.6), (16.1, 5.1, -4.7), 0.5, 0.2)), 0.002)
    return o


# ------------------------------------------------------------------ vertebrae
def vertebra(rc, L, sp_h=0, sp_tilt=0, sp_len=0.8, tp=None, arch=True, wing=None, blade=None):
    """local frame: y tailward, z dorsal. sizes in cm."""
    o = [(1, Cone((0, -L / 2 * CM, 0), (0, L / 2 * CM, 0), rc * CM * 0.92, rc * CM * 0.92), 0)]
    o.append((1, Sph((0, -L / 2 * CM, 0), rc * CM * 0.98), 0.002)); o.append((1, Sph((0, L / 2 * CM, 0), rc * CM * 0.98), 0.002))
    if arch: o.append((1, Ell((0, 0, rc * 1.25 * CM), np.array([rc * 1.05, L * 0.42, rc * 0.7]) * CM), 0.004))
    if sp_h:
        o.append((1, Cone((0, 0, rc * 1.3 * CM), (0, sp_tilt * sp_h * CM, sp_h * CM), sp_len * CM, sp_len * 0.75 * CM, X, 0.38), 0.004))
    if blade:
        o.append((1, Ell((0, blade[0] * CM, blade[1] * CM), np.array([0.5, blade[2], blade[3]]) * CM), 0.005))
    if tp:
        (x1, y1, z1), r1, r2 = tp
        c = Cone((rc * 0.8 * CM, 0, rc * 0.3 * CM), (x1 * CM, y1 * CM, z1 * CM), r1 * CM, r2 * CM, np.array([0.0, 0, 1]), 0.55)
        o.append((1, both(c), 0.004))
    if wing:
        w = Ell((wing[0] * CM, 0, 0.2 * CM), np.array([wing[1], wing[2], 0.55]) * CM)
        o.append((1, both(w), 0.005))
    if arch:  # zygapophyses
        for sy in (-1, 1):
            o.append((1, both(Sph((rc * 0.75 * CM, sy * L * 0.45 * CM, rc * 1.45 * CM), 0.5 * CM)), 0.003))
    return o


def spine_frames(region, lens):
    fr = np.cumsum(np.r_[0, lens]) / np.sum(lens)
    mid = 0.5 * (fr[:-1] + fr[1:])
    P, T = path_points(SPINE[region], mid)
    A, _ = path_points(SPINE[region], fr)
    seg = np.linalg.norm(np.diff(A, axis=0), axis=1)
    out = []
    for p, t, l in zip(P, T, seg):
        z = np.cross(X, t); z /= np.linalg.norm(z)
        out.append((np.stack([X, t, z], 1), p, l / CM))
    return out


def build_spine(add):
    cer = spine_frames('cervical', [2.8, 5.2, 4.3, 4.3, 4.3, 4.3, 4.3])
    sp = [0, 0, 1.9, 2.1, 2.5, 3.1, 4.4]
    for i, (R, p, L) in enumerate(cer):
        if i == 0: o = vertebra(1.5, L * 0.8, arch=True, wing=(3.3, 2.7, 2.3))
        elif i == 1: o = vertebra(1.5, L * 0.9, blade=(0.3, 3.1, 3.4, 1.6), tp=((3.2, 2.2, -0.6), 0.7, 0.4))
        else: o = vertebra(1.55, L * 0.86, sp_h=sp[i] + 1.9, sp_tilt=-0.2, tp=((3.7, 0.6, -2.3), 1.0, 0.65))
        add(f'cervical_C{i + 1}', xf_ops(o, R, p), 0.0025, 'neck2' if i < 3 else 'neck1', 'neck')
    th = spine_frames('thoracic', [3.1] * 13)
    hts = [9.5, 10.5, 10.5, 10.0, 9.3, 8.5, 7.6, 6.8, 6.0, 5.2, 4.4, 4.2, 4.2]
    for i, (R, p, L) in enumerate(th):
        tilt = 0.45 if i < 10 else (0.0 if i == 10 else -0.2)
        o = vertebra(1.45 + 0.012 * i, L * 0.86, sp_h=hts[i], sp_tilt=tilt, sp_len=0.75 if i < 10 else 1.2, tp=((2.7, 0, 1.3), 0.65, 0.5))
        add(f'thoracic_T{i + 1}', xf_ops(o, R, p), 0.0025, 'chest', 'spine')
    lu = spine_frames('lumbar', [4.4] * 7)
    for i, (R, p, L) in enumerate(lu):
        o = vertebra(1.75, L * 0.88, sp_h=4.6, sp_tilt=-0.3, sp_len=1.5, tp=((5.3, -2.2, -1.5), 0.8, 0.45))
        add(f'lumbar_L{i + 1}', xf_ops(o, R, p), 0.0025, 'lumbar', 'spine')
    (R, p, L), = spine_frames('sacrum', [1])
    o = [(1, Cone((0, -L / 2 * CM, 0), (0, L / 2 * CM, 0), 1.9 * CM, 1.3 * CM), 0)]
    for k in range(3): o.append((1, Cone((0, (-0.3 + 0.3 * k) * L * CM, 1.5 * CM), (0, (-0.25 + 0.3 * k) * L * CM, 3.6 * CM), 0.9 * CM, 0.7 * CM, X, 0.4), 0.004))
    o.append((1, both(Ell((3.0 * CM, -0.25 * L * CM, 0.2 * CM), np.array([2.5, 2.7, 1.4]) * CM)), 0.006))
    add('sacrum', xf_ops(o, R, p), 0.0025, 'hips', 'spine')
    ca = spine_frames('caudal', [3.6, 3.5, 3.4, 3.2, 3.0, 2.8, 2.6, 2.4, 2.2, 2.1, 2.0, 1.9, 1.8])
    for i, (R, p, L) in enumerate(ca):
        rc = 1.15 - 0.055 * i
        o = vertebra(rc, L * 0.8, sp_h=(1.9 - 0.3 * i) if i < 5 else 0, sp_len=0.5, arch=i < 6, tp=((2.4 - 0.3 * i, 0.5, 0), 0.45, 0.3) if i < 6 else None)
        add(f'caudal_Ca{i + 1}', xf_ops(o, R, p), 0.002, 'tail1' if i < 4 else ('tail2' if i < 8 else 'tail3'), 'tail')
    return th


def xf_ops(o, R, t):
    return [(sg, xf(p, R, t), k) for sg, p, k in o]


# ------------------------------------------------------------------ ribs & sternum
STERN = [(-0.285, 0.578), (0.05, 0.470)]


def build_ribs(add, th):
    st0, st1 = np.array(STERN[0]), np.array(STERN[1])
    for i in range(13):
        R, p, L = th[i]
        y0, z0 = p[1] - 0.012, p[2] + 0.008
        u = i / 12.0
        W = 0.072 + (0.158 - 0.072) * np.sin(np.pi * min(u * 1.35, 1.0) * 0.5) ** 0.8      # half width of the cage
        true = i < 9
        if true:
            s = st0 + (st1 - st0) * (i / 8.5) ** 1.0; ye, ze = s[0], s[1] + 0.012; xe = 0.014
        else:
            ye = y0 + 0.085 - 0.01 * (i - 9); ze = 0.60 + 0.045 * (i - 9); xe = W * (0.80 + 0.05 * (i - 9))
        zc = 0.5 * (z0 + ze) - 0.02; H = z0 - zc
        pts, rad = [], []
        N = 14
        for j in range(N + 1):
            t = j / N
            if true:
                phi = np.radians(6) + t * np.radians(156)
                x = 0.014 + W * np.sin(phi) ** 0.85 * (1 - 0.0 * t)
                z = zc + H * np.cos(phi) * (1.0 if phi < np.pi / 2 else (zc - ze) / H / abs(np.cos(np.radians(162))))
                if j == N: x, z = xe, ze
                elif t > 0.8: x = x + (xe - x) * ((t - 0.8) / 0.2) ** 1.5
            else:
                phi = np.radians(6) + t * np.radians(96)
                x = 0.014 + W * np.sin(phi) ** 0.85
                z = zc + (z0 - zc) * np.cos(phi) if phi < np.pi / 2 else zc - (zc - ze) * np.sin(phi - np.pi / 2) / np.sin(np.radians(12))
            y = y0 + (ye - y0) * t + 0.055 * np.sin(np.pi * t) * (0.5 + u)
            pts.append((x, y, z)); rad.append((0.0062 - 0.0018 * t) * (1.0 if (not true or t < 0.78) else 0.8))
        c = chain(pts, rad, flat=np.array([0, 1.0, 0]), sx=0.75)
        o = [(1, c, 0.002), (1, Sph(pts[0], 0.0085), 0.003)]
        add(f'rib_{i + 1}', o, 0.003, 'chest', 'ribs', pair=True)
    n = 8
    for k in range(n):
        a = st0 + (st1 - st0) * (k / n) + (0, 0.0); b = st0 + (st1 - st0) * ((k + 0.82) / n)
        r = 0.011 if 0 < k < n - 1 else 0.009
        o = [(1, Cone((0, a[0], a[1]), (0, b[0], b[1]), r, r * 0.95, X if k else None, 1.25), 0)]
        if k == n - 1: o = [(1, Cone((0, a[0], a[1]), (0, b[0] + 0.03, b[1] - 0.012), 0.008, 0.012, np.array([0, 0, 1.0]), 0.45), 0)]
        add(['manubrium', 'sternebra_2', 'sternebra_3', 'sternebra_4', 'sternebra_5', 'sternebra_6', 'sternebra_7', 'xiphoid'][k], o, 0.003, 'chest', 'ribs')


# ------------------------------------------------------------------ limbs
def nrm(v):
    v = np.asarray(v, float); return v / np.linalg.norm(v)


def long_bone(a, b, rs, bow=(0, 0, 0), n=5):
    a = np.asarray(a, float); b = np.asarray(b, float); bow = np.asarray(bow, float)
    pts = [a + (b - a) * t + bow * np.sin(np.pi * t) for t in np.linspace(0, 1, n)]
    rad = [rs * (1.0 + 0.22 * (2 * t - 1) ** 2) for t in np.linspace(0, 1, n)]
    return chain(pts, rad)


def build_fore(add, J):
    G, T = J['shoulder'], J['scap']; sx = np.sign(G[0])
    a = nrm(T - G); n = nrm(X * sx - (X * sx @ a) * a); b = np.cross(n, a)
    G2 = G + a * 0.03
    # scapula: fan-shaped blade + spine with acromion
    Rb = np.stack([n, a, b], 1)
    o = [(1, Ell(G2 + a * 0.205 - b * 0.004, np.array([0.0052, 0.150, 0.088]), Rb), 0),
         (1, Ell(G2 + a * 0.265, np.array([0.0052, 0.075, 0.098]), Rb), 0.01),
         (1, Cone(G2, G2 + a * 0.09, 0.02, 0.03, n, 0.3), 0.012)]
    o.append((1, Cone(T - a * 0.02 + n * 0.012, G2 + n * 0.026 + a * 0.015 + b * 0.006, 0.012, 0.026, b, 0.22), 0.004))
    o.append((1, Sph(G2 - a * 0.008, 0.021), 0.006))
    add('scapula', o, 0.003, 'scapula', 'girdle', J=J)
    add('clavicle', [(1, Cone(G + np.array([-0.03 * sx, -0.045, -0.01]), G + np.array([-0.055 * sx, -0.03, -0.03]), 0.0045, 0.0035), 0)], 0.002, 'chest', 'girdle', J=J)
    E, W = J['elbow'], J['wrist']
    d = nrm(E - G); side = X * sx; back = nrm(np.cross(side, d)) * 1.0
    if back[1] < 0: back = -back
    o = [(1, long_bone(G - d * 0.0, E, 0.0175, bow=-back * 0.012), 0)]
    o.append((1, Sph(G + back * 0.012 - side * 0.006, 0.027), 0.008))                 # head
    o.append((1, Sph(G - back * 0.016 + side * 0.012 + d * 0.004, 0.02), 0.008))      # greater tubercle
    o.append((1, Cone(G + d * 0.04 - back * 0.02, G + d * 0.17 - back * 0.018, 0.012, 0.007, side, 0.5), 0.008))  # deltopectoral crest
    o.append((1, Cone(E - side * 0.03, E + side * 0.03, 0.021, 0.019), 0.008))        # condyle
    o.append((1, Sph(E - side * 0.036 * sx * sx + back * 0.008 - d * 0.012, 0.014), 0.006))
    add('humerus', o, 0.003, 'upperarm', 'limb', J=J)
    f = nrm(W - E); fb = nrm(np.cross(side, f));
    if fb[1] < 0: fb = -fb
    o = [(1, long_bone(E - fb * 0.014 + f * 0.012, W - fb * 0.008, 0.0125, bow=-fb * 0.01), 0),
         (1, Sph(E - fb * 0.014 + f * 0.012, 0.0165), 0.005),
         (1, Ell(W - fb * 0.006 - f * 0.004, np.array([0.024, 0.016, 0.014]), frame_from_axis(fb)), 0.006)]
    add('radius', o, 0.003, 'forearm', 'limb', J=J)
    ol = E - f * 0.05 + fb * 0.028
    o = [(1, Cone(ol, E + fb * 0.02 + f * 0.01, 0.016, 0.014, side, 0.7), 0),
         (1, Sph(ol, 0.0175), 0.004),
         (1, chain([E + fb * 0.02 + f * 0.01, E + fb * 0.024 + f * 0.12, W + fb * 0.016 + side * 0.012 - f * 0.005], [0.014, 0.0105, 0.0085]), 0.005),
         (-1, Sph(E - fb * 0.004, 0.019), 0.003)]
    add('ulna', o, 0.003, 'forearm', 'limb', J=J)
    return dict(f=f, fb=fb, side=side)


def build_paw(add, J, fore, sidev):
    sx = np.sign(J['shoulder'][0]); side = X * sx
    if fore:
        Wj, M, rig, pre = J['wrist'], J['mcp'], ('hand', 'toes_f'), ('carpal', 'metacarpal', 'manus')
        names = ['scapholunar', 'cuneiform', 'pisiform', 'trapezium', 'trapezoid', 'magnum', 'unciform']
        offs = [(-0.012, -0.004, 0.004, 0.0125), (0.014, -0.002, 0.004, 0.010), (0.016, 0.02, 0.0, 0.009),
                (-0.026, -0.006, -0.014, 0.0075), (-0.012, -0.008, -0.016, 0.008), (0.002, -0.009, -0.017, 0.009), (0.016, -0.007, -0.015, 0.0095)]
        base = Wj + np.array([0, -0.006, -0.012]); ndig = 5
    else:
        Wj, M, rig, pre = J['hock'], J['mtp'], ('foot', 'toes_h'), ('tarsal', 'metatarsal', 'pes')
        names = ['calcaneus', 'talus', 'navicular', 'cuboid', 'cuneiform_1', 'cuneiform_2', 'cuneiform_3']
        base = Wj; ndig = 5
    dm = nrm(M - Wj)
    if fore:
        for nm, (lx, ly, lz, r) in zip(names, offs):
            c = base + side * lx + np.array([0, ly, lz])
            add(f'{pre[0]}_{nm}', [(1, Ell(c, np.array([r * 1.15, r, r * 0.9])), 0)], 0.002, rig[0], 'paw', J=J, seed=len(nm))
        top = base + np.array([0, -0.008, -0.026])
    else:
        heel = Wj - dm * 0.042 + np.array([0, 0.014, 0.0])
        add('tarsal_calcaneus', [(1, Cone(heel, Wj + dm * 0.03 + np.array([0, 0.012, 0]) + side * 0.008, 0.0125, 0.013), 0), (1, Sph(heel, 0.0145), 0.004)], 0.0025, rig[0], 'paw', J=J)
        add('tarsal_talus', [(1, Ell(Wj - side * 0.006 + np.array([0, -0.006, 0.0]), np.array([0.017, 0.016, 0.015])), 0)], 0.002, rig[0], 'paw', J=J)
        for nm, (lx, ly, lz, r) in zip(names[2:], [(-0.008, -0.01, 0.028, 0.0115), (0.012, 0.0, 0.035, 0.012), (-0.02, -0.006, 0.047, 0.007), (-0.008, -0.01, 0.05, 0.008), (0.003, -0.01, 0.051, 0.0085)]):
            c = Wj + side * lx + dm * lz + np.array([0, ly, 0])
            add(f'{pre[0]}_{nm}', [(1, Ell(c, np.array([r * 1.1, r, r * 0.95])), 0)], 0.002, rig[0], 'paw', J=J, seed=len(nm))
        top = Wj + dm * 0.062 + np.array([0, -0.006, 0])
    # digits: index 0 = vestigial inner digit, 1..4 = weight bearing toes (2-5)
    spread = [-0.034, -0.012, 0.012, 0.034]; fw = [0.0, -0.012, -0.012, 0.0]
    if fore:
        a = top + side * -0.03 + np.array([0, -0.004, 0.006]); b = a + np.array([0, -0.014, -0.034]) - side * 0.006
        add('metacarpal_1', [(1, long_bone(a, b, 0.006), 0)], 0.002, rig[0], 'paw', J=J)
        c = b + np.array([0, -0.012, -0.014])
        add('manus_d1_phalanx_1', [(1, long_bone(b + (c - b) * 0.12, c, 0.0052), 0)], 0.0018, rig[0], 'paw', J=J)
        add('manus_d1_claw', claw_ops(c, np.array([0, -1.0, -0.5]), side, 0.9), 0.0015, rig[0], 'paw', J=J)
    else:
        a = top + side * -0.028 + np.array([0, 0.004, 0.0])
        add('metatarsal_1', [(1, long_bone(a, a + dm * 0.035, 0.005), 0)], 0.002, rig[0], 'paw', J=J)
    for d in range(4):
        a = top + side * spread[d] * 0.55
        kn = M + side * spread[d] + np.array([0, fw[d], 0.0])
        add(f'{pre[1]}_{d + 2}', [(1, long_bone(a, kn, 0.0072, bow=np.array([0, -0.004, 0])), 0), (1, Sph(kn, 0.0095), 0.003)], 0.002, rig[0], 'paw', J=J)
        p1 = kn + np.array([0, -0.036, -0.026]) + side * spread[d] * 0.12
        p2 = p1 + np.array([0, -0.026, 0.006])
        add(f'{pre[2]}_d{d + 2}_phalanx_1', [(1, long_bone(kn + (p1 - kn) * 0.14, p1, 0.0065), 0)], 0.0018, rig[1], 'paw', J=J)
        add(f'{pre[2]}_d{d + 2}_phalanx_2', [(1, long_bone(p1 + (p2 - p1) * 0.15, p2, 0.0058), 0)], 0.0018, rig[1], 'paw', J=J)
        add(f'{pre[2]}_d{d + 2}_claw', claw_ops(p2 + np.array([0, 0.004, 0.012]), np.array([0, -1.0, -0.12]), side, 1.0), 0.0015, rig[1], 'paw', J=J)


def claw_ops(base, fwd, side, s):
    """hooked claw core, held retracted above the middle phalanx"""
    fwd = nrm(fwd); up = nrm(np.cross(side, fwd));
    if up[2] < 0: up = -up
    pts = [base, base + fwd * 0.013 * s + up * 0.004 * s, base + fwd * 0.024 * s - up * 0.004 * s, base + fwd * 0.029 * s - up * 0.014 * s]
    return [(1, chain(pts, [0.0065 * s, 0.006 * s, 0.004 * s, 0.0008], flat=side, sx=0.5), 0.002)]


def build_hind(add, J):
    H, K, A = J['hip'], J['knee'], J['hock']; sx = np.sign(H[0]); side = X * sx
    # innominate (ilium + ischium + pubis)
    ia = nrm(np.array([-0.025 * sx, -0.14, 0.125])); ib = nrm(np.cross(side, ia)); inn = np.cross(ia, ib)
    Ri = np.stack([inn, ia, ib], 1)
    o = [(1, Ell(H + ia * 0.115 + np.array([0, 0, 0.004]), np.array([0.0065, 0.085, 0.05]), Ri), 0),
         (1, Cone(H + ia * 0.01, H + ia * 0.07, 0.02, 0.026, inn, 0.4), 0.01)]
    tub = np.array([0.088 * sx, 0.795, 0.772]); sym1 = np.array([0.01 * sx, 0.70, 0.722]); sym2 = np.array([0.01 * sx, 0.768, 0.714])
    o += [(1, Cone(H + np.array([0, 0.012, 0]), tub, 0.016, 0.014), 0.004), (1, Sph(tub, 0.02), 0.005),
          (1, Cone(H + np.array([-0.012 * sx, 0, -0.012]), sym1, 0.012, 0.011), 0.004), (1, Cone(tub, sym2, 0.01, 0.0095), 0.004),
          (1, Cone(sym1, sym2, 0.0105, 0.0095), 0.004), (1, Sph(H, 0.03), 0.006), (-1, Sph(H + side * 0.012, 0.022), 0.003)]
    add('innominate', o, 0.003, 'hips', 'girdle', J=J)
    d = nrm(K - H); fr = nrm(np.cross(d, side));
    if fr[1] > 0: fr = -fr                                    # towards the head
    o = [(1, long_bone(H + side * 0.03 + d * 0.012, K, 0.0165, bow=fr * 0.012), 0),
         (1, Sph(H + side * 0.004, 0.0215), 0.006), (1, Cone(H + side * 0.006, H + side * 0.03 + d * 0.02, 0.014, 0.016), 0.006),
         (1, Sph(H + side * 0.045 - d * 0.012, 0.018), 0.007),
         (1, both_local(Sph(K - fr * 0.012 + side * 0.019, 0.0215), Sph(K - fr * 0.012 - side * 0.019, 0.0215)), 0.006),
         (1, Sph(K + fr * 0.008 - d * 0.01, 0.022), 0.008)]
    add('femur', o, 0.003, 'thigh', 'limb', J=J)
    add('patella', [(1, Ell(K + fr * 0.034 - d * 0.004, np.array([0.014, 0.0095, 0.018]), frame_from_axis(fr)), 0)], 0.002, 'shin', 'limb', J=J)
    t = nrm(A - K); tf = nrm(np.cross(t, side));
    if tf[1] > 0: tf = -tf
    o = [(1, long_bone(K + t * 0.022, A - t * 0.012, 0.0142, bow=tf * 0.01), 0),
         (1, Ell(K + t * 0.022, np.array([0.03, 0.023, 0.014]), frame_from_axis(tf, t)), 0.006),
         (1, Cone(K + t * 0.03 + tf * 0.02, K + t * 0.11 + tf * 0.014, 0.011, 0.006), 0.006),
         (1, Ell(A - t * 0.014, np.array([0.02, 0.016, 0.013]), frame_from_axis(tf, t)), 0.005)]
    add('tibia', o, 0.003, 'shin', 'limb', J=J)
    o = [(1, chain([K + t * 0.03 + side * 0.026 - tf * 0.012, K + t * 0.16 + side * 0.022 - tf * 0.014, A - t * 0.012 + side * 0.02 - tf * 0.006], [0.0075, 0.0048, 0.0075]), 0)]
    add('fibula', o, 0.002, 'shin', 'limb', J=J)


def both_local(a, b): return [a, b]


# ------------------------------------------------------------------ assemble
def build_skeleton(log=print):
    bones = []
    J = limb_joints()

    def add(name, ops, h, rig, group, pair=False, J=None, seed=None):
        v, q = solid(ops, h, seed=len(bones) if seed is None else seed)
        if J is not None:      # limb bone built for one side; J tells which
            sd = 'L' if J['shoulder'][0] > 0 else 'R'
            bones.append(dict(name=f'{name}.{sd}', v=v, q=q, rig=f'{rig}.{sd}' if rig not in ('chest', 'hips') else rig, group=group))
        elif pair:
            bones.append(dict(name=f'{name}.L', v=v, q=q, rig=rig, group=group))
            v2, q2 = mirror_mesh(v, q)
            bones.append(dict(name=f'{name}.R', v=v2, q=q2, rig=rig, group=group))
        else:
            bones.append(dict(name=name, v=v, q=q, rig=rig, group=group))

    v, q = solid(skull_ops(), 0.0016, lump=0.0003); bones.append(dict(name='skull', v=v, q=q, rig='head', group='skull'))
    for sd, s in (('L', 1), ('R', -1)):
        v, q = solid(sabre_ops(s), 0.0009, lump=0); bones.append(dict(name=f'sabre.{sd}', v=v, q=q, rig='head', group='skull'))
    v, q = solid(mandible_ops(), 0.0016, lump=0.0003); bones.append(dict(name='mandible', v=v, q=q, rig='jaw', group='mandible'))
    add('hyoid', [(1, chain([skull_pt(4, 2.2, -5.5), skull_pt(7, 1.8, -9.0), skull_pt(10, 0, -9.6), skull_pt(7, -1.8, -9.0), skull_pt(4, -2.2, -5.5)], 0.0035), 0)], 0.002, 'head', 'mandible')
    log('  skull + mandible done')
    th = build_spine(add)
    build_ribs(add, th)
    log('  spine + ribs done')
    for sd in ('L', 'R'):
        build_fore(add, J[sd]); build_hind(add, J[sd])
    for sd in ('L', 'R'):
        build_paw(add, J[sd], True, sd); build_paw(add, J[sd], False, sd)
    log('  limbs + paws done')
    # film order: skull -> mandible -> neck -> spine -> ribs -> girdles -> limbs -> paws -> tail
    rank = {'skull': 0, 'mandible': 1, 'neck': 2, 'spine': 3, 'ribs': 4, 'girdle': 5, 'limb': 6, 'paw': 7, 'tail': 8}
    key = lambda b: (rank[b['group']], )
    bones = sorted(bones, key=key)          # stable: keeps build order inside a group
    # inside limbs/paws interleave left and right so both sides grow together
    for i, b in enumerate(bones): b['order'] = i
    return bones, J
