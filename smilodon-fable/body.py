"""02_blobs + 03_forms: the muscle balls and the single clay body (SDF hull -> voxel remesh)."""
import numpy as np
from sdf import Sph, Ell, Cone, Loft, chain, Field, mirror_prim, rot_x, rot_y, rot_z
import anatomy
from anatomy import limb_joints, skull_pt
from skeleton import sabre_ops, both, nrm

X = np.array([1.0, 0, 0])
# face landmarks (left side, +X)
FACE_UP = np.array([0.0, 0.625, 0.78])            # up the slope of the face, nose -> forehead
FACE_N = np.array([0.0, -0.78, 0.625])            # outward normal of the face plane
EYE_S = np.array([0.065, -0.737, 1.040])          # eye opening, on the surface
EYE_G = np.array([0.35, -0.74, 0.57]) / np.linalg.norm([0.35, -0.74, 0.57])     # gaze
EYE_R = 0.019
EYE = EYE_S - EYE_G * 0.0205                      # eyeball centre, just under the lids
_h = np.cross(FACE_UP, EYE_G); _h /= np.linalg.norm(_h); _v = np.cross(EYE_G, _h)
EYE_H = _h * np.cos(0.2) + _v * np.sin(0.2); EYE_V = np.cross(EYE_G, EYE_H)     # slanted almond axes
ALMOND = Ell(EYE_S + EYE_G * 0.002, (0.0185, 0.0105, 0.012), np.stack([EYE_H, EYE_V, EYE_G], 1))
MOUTH = Ell((0, -0.79, 0.858), (0.085, 0.105, 0.004), rot_x(-0.10))
MOUTH_N = rot_x(-0.10) @ np.array([0, 0, 1.0])


def muscle_blobs(J):
    """50-90 terracotta balls where the big muscles go: (name, centre, radii, rotation)"""
    B = []
    def add(name, c, r, R=None): B.append((name, np.array(c, float), np.array(r, float), np.eye(3) if R is None else R))
    def pair(name, c, r, R=None):
        add(name + '.L', c, r, R)
        add(name + '.R', (-c[0], c[1], c[2]), r, None if R is None else np.diag([-1.0, 1, 1]) @ R @ np.diag([-1.0, 1, 1]))
    pair('temporalis', (0.062, -0.565, 1.105), (0.05, 0.07, 0.045))
    pair('masseter', (0.10, -0.615, 0.95), (0.038, 0.055, 0.06))
    pair('neck_depressor_upper', (0.085, -0.44, 0.93), (0.06, 0.10, 0.09), rot_x(0.5))
    pair('neck_depressor_lower', (0.075, -0.365, 0.76), (0.06, 0.085, 0.10), rot_x(0.5))
    pair('splenius', (0.06, -0.40, 1.085), (0.06, 0.11, 0.055), rot_x(-0.25))
    add('nuchal', (0, -0.29, 1.065), (0.075, 0.10, 0.05), rot_x(-0.25))
    add('throat', (0, -0.47, 0.83), (0.07, 0.08, 0.06))
    pair('pectoral', (0.07, -0.335, 0.60), (0.08, 0.085, 0.09))
    pair('longissimus_1', (0.065, -0.05, 0.975), (0.065, 0.14, 0.055), rot_x(-0.2))
    pair('longissimus_2', (0.065, 0.20, 0.945), (0.065, 0.14, 0.05))
    pair('longissimus_3', (0.065, 0.45, 0.935), (0.065, 0.13, 0.05))
    pair('latissimus', (0.165, 0.03, 0.75), (0.04, 0.17, 0.16))
    pair('serratus', (0.165, -0.10, 0.60), (0.04, 0.12, 0.11))
    pair('oblique', (0.165, 0.31, 0.66), (0.035, 0.15, 0.15))
    add('belly_front', (0, -0.04, 0.475), (0.13, 0.15, 0.045))
    add('belly_rear', (0, 0.22, 0.47), (0.13, 0.18, 0.045))
    pair('gluteal', (0.105, 0.62, 0.895), (0.08, 0.11, 0.065), rot_x(0.2))
    add('tail_base', (0, 0.80, 0.80), (0.08, 0.07, 0.06))
    for sd in ('L', 'R'):
        j = J[sd]; sx = np.sign(j['shoulder'][0]); s = X * sx
        sh, el, wr, sc = j['shoulder'], j['elbow'], j['wrist'], j['scap']
        add('supraspinatus.' + sd, 0.5 * (sh + sc) + s * 0.022 + (0, -0.04, 0.03), (0.055, 0.075, 0.13), rot_x(-0.55))
        add('infraspinatus.' + sd, 0.5 * (sh + sc) + s * 0.028 + (0, 0.05, -0.02), (0.055, 0.085, 0.13), rot_x(-0.55))
        add('deltoid.' + sd, sh + s * 0.03 + (0, 0.02, 0.02), (0.055, 0.08, 0.085))
        add('triceps.' + sd, 0.5 * (sh + el) + s * 0.02 + (0, 0.075, 0.02), (0.065, 0.085, 0.13), rot_x(0.6))
        add('biceps.' + sd, 0.5 * (sh + el) + s * 0.005 + (0, -0.045, -0.02), (0.055, 0.06, 0.12), rot_x(0.6))
        add('forearm_extensor.' + sd, el + (wr - el) * 0.3 + s * 0.015 + (0, -0.03, 0), (0.055, 0.06, 0.11), rot_x(-0.25))
        add('forearm_flexor.' + sd, el + (wr - el) * 0.35 + (0, 0.03, 0), (0.05, 0.055, 0.10), rot_x(-0.25))
        add('forearm_lower.' + sd, el + (wr - el) * 0.78, (0.05, 0.055, 0.075))
        hp, kn, hk = j['hip'], j['knee'], j['hock']
        d = nrm(kn - hp); a = np.arctan2(-d[1], -d[2])
        add('quadriceps.' + sd, 0.5 * (hp + kn) + s * 0.03 + (0, -0.06, 0.01), (0.06, 0.075, 0.16), rot_x(a))
        add('biceps_femoris.' + sd, 0.5 * (hp + kn) + s * 0.055 + (0, 0.03, 0.03), (0.05, 0.11, 0.17), rot_x(a))
        add('hamstring.' + sd, 0.5 * (hp + kn) + s * 0.0 + (0, 0.115, 0.03), (0.065, 0.065, 0.15), rot_x(a * 0.5))
        dd = nrm(hk - kn); a2 = np.arctan2(-dd[1], -dd[2])
        add('gastrocnemius.' + sd, kn + (hk - kn) * 0.35 + (0, 0.03, 0.02), (0.045, 0.055, 0.10), rot_x(a2))
        add('shin.' + sd, kn + (hk - kn) * 0.55 + (0, -0.02, -0.02), (0.04, 0.045, 0.09), rot_x(a2))
    return B


def blob_prims(B, scale=1.0):
    return [Ell(c, r * scale, R) for (_, c, r, R) in B]


def body_ops(J, blobs=None, forms=False):
    """forms=True: the raw lump of pass 03 (no face, no toes, softer joins)"""
    L = anatomy.LIMB; TAIL = anatomy.TAIL
    o = []; ks = 1.7 if forms else 1.0
    A = lambda p, k: o.append((1, p, k * ks))
    C = lambda p, k: o.append((-1, p, k))
    A(Loft(anatomy.TORSO), 0)
    A(Loft(anatomy.HEAD), 0.035)
    A(Loft(anatomy.JAW), 0.010)
    A(Ell((0, L['keel_y'], L['keel_z']), (L['keel_rx'], L['keel_ry'], L['keel_rz'])), 0.04)   # chest keel
    A(chain([p[:3] for p in TAIL], [p[3] for p in TAIL]), 0.03)                  # bobtail
    for sd in ('L', 'R'):
        j = J[sd]; sx = np.sign(j['shoulder'][0]); s = X * sx
        sh, el, wr, sc, mcp = j['shoulder'], j['elbow'], j['wrist'], j['scap'], j['mcp']
        A(Ell(0.5 * (sh + sc) + s * 0.03 + (0, 0.0, -0.02), (L['sh_rx'], L['sh_ry'], L['sh_rz']), rot_x(-0.55)), 0.05)   # shoulder
        A(Cone(sh, el, L['ua_ra'], L['ua_rb'], X, L['ua_sx']), 0.04)              # upper arm
        f = nrm(wr - el)
        A(Sph(el - f * 0.035 + (0, 0.035, 0), L['el_r']), 0.03)                   # point of the elbow
        A(Cone(el, wr, L['fa_ra'], L['fa_rb'], X, L['fa_sx']), 0.03)              # massive forearm
        A(Cone(wr, mcp, L['mc_ra'], L['mc_rb'], X, L['mc_sx']), 0.02)
        pc = mcp + s * 0.004 + (0, L['fp_dy'], -0.012)
        A(Ell(pc, (L['fp_rx'], L['fp_ry'], L['fp_rz'])), 0.02)                    # huge front paw
        for dx, dy in (() if forms else ((-0.05, -0.068), (-0.018, -0.09), (0.018, -0.09), (0.05, -0.07))):
            A(Ell(mcp + s * dx * L['fp_rx'] / 0.092 + (0, dy + L['fp_dy'] + 0.038, -0.031), (0.0215, 0.036, 0.024)), 0.006)
        A(Sph(wr + s * -0.05 + (0, -0.02, -0.035), 0.019), 0.012)                 # dewclaw
        hp, kn, hk, mtp = j['hip'], j['knee'], j['hock'], j['mtp']
        A(Cone(hp + (0, 0, -0.02), kn, L['th_ra'], L['th_rb'], X, L['th_sx']), 0.05)   # thigh
        A(Cone(kn, hk, L['sn_ra'], L['sn_rb'], X, L['sn_sx']), 0.03)
        dm = nrm(mtp - hk)
        A(Sph(hk - dm * 0.03 + (0, 0.02, 0), L['heel_r']), 0.02)                  # heel
        A(Cone(hk, mtp, L['mt_ra'], L['mt_rb'], X, L['mt_sx']), 0.02)
        A(Ell(mtp + s * 0.004 + (0, L['hp_dy'], -0.008), (L['hp_rx'], L['hp_ry'], L['hp_rz'])), 0.02)
        for dx, dy in (() if forms else ((-0.044, -0.062), (-0.016, -0.082), (0.016, -0.082), (0.044, -0.064))):
            A(Ell(mtp + s * dx * L['hp_rx'] / 0.08 + (0, dy + L['hp_dy'] + 0.035, -0.026), (0.019, 0.033, 0.022)), 0.006)
    if blobs is not None:
        for p in blob_prims(blobs, 1.0 if forms else 0.92): A(p, 0.012 if forms else 0.025)
    A(both(Ell((0.042, -0.765, 0.889), (0.036, 0.05, 0.036))), 0.015)            # whisker pads / upper lip
    A(both(Ell((0.105, -0.60, 0.94), (0.06, 0.085, 0.09))), 0.03)                # cheeks
    if forms: return o
    # ---- head details
    A(chain([(0, -0.805, 0.972), (0, -0.75, 1.04), (0, -0.70, 1.096)], [0.028, 0.038, 0.046]), 0.02)   # nose bridge
    A(both(Ell((0.040, -0.728, 0.868), (0.02, 0.03, 0.022))), 0.010)             # lip draped over the sabre
    A(both(Ell((0.098, -0.69, 0.995), (0.03, 0.05, 0.024), rot_x(-0.5))), 0.02)  # cheekbone under the eye
    A(both(Ell((0.062, -0.708, 1.078), (0.045, 0.04, 0.014), rot_x(-0.75))), 0.03)   # brows
    A(Ell((0, -0.765, 0.826), (0.031, 0.036, 0.03)), 0.012)                      # chin
    C(MOUTH, 0.003)                                                              # mouth, slightly open
    A(Ell((0, -0.821, 0.947), (0.025, 0.016, 0.018)), 0.006)                     # nose
    C(both(Sph((0.011, -0.837, 0.945), 0.006)), 0.003)                           # nostrils
    C(Cone((0, -0.834, 0.928), (0, -0.815, 0.868), 0.0045, 0.004), 0.004)        # philtrum
    C(both(ALMOND), 0.004)                                                       # eye openings between the lids
    A(both(Sph(EYE, EYE_R)), 0.0)                                                # eyeballs
    eR = rot_z(0.45)
    ex, ez = L['ear_x'], L['ear_z']
    A(both(Ell((ex, -0.538, ez), (L['ear_rx'], 0.015, L['ear_rz']), eR)), 0.012)       # ears
    C(both(Ell((ex + 0.008, -0.552, ez - 0.001), (L['ear_rx'] - 0.012, 0.013, L['ear_rz'] - 0.014), eR)), 0.004)
    return o


def eval_ops(ops, P):
    """the body SDF at arbitrary points (same op sequence as the grid)"""
    Xp, Yp, Zp = (np.ascontiguousarray(P[:, i], np.float32) for i in range(3))
    f = np.full(len(P), 1e3, np.float32)
    for sg, p, k in ops:
        for q in (p if isinstance(p, list) else [p]):
            lo, hi = q.bbox(); pad = k + 0.012
            idx = np.nonzero((Xp > lo[0] - pad) & (Xp < hi[0] + pad) & (Yp > lo[1] - pad) & (Yp < hi[1] + pad) & (Zp > lo[2] - pad) & (Zp < hi[2] + pad))[0]
            if len(idx) == 0: continue
            d = q.dist(Xp[idx], Yp[idx], Zp[idx]); a = f[idx]
            if sg < 0: d = -d
            if k <= 0: r = np.minimum(a, d) if sg > 0 else np.maximum(a, d)
            elif sg > 0:
                hh = np.clip(0.5 + 0.5 * (d - a) / k, 0, 1); r = d * (1 - hh) + a * hh - k * hh * (1 - hh)
            else:
                hh = np.clip(0.5 - 0.5 * (d - a) / k, 0, 1); r = d * (1 - hh) + a * hh + k * hh * (1 - hh)
            f[idx] = r
    return f


def project(ops, P, it=2, log=None, clip=0.004):
    """slide vertices onto the exact clay surface (Newton steps along the SDF gradient)"""
    P = P.astype(np.float32).copy(); e = 0.0006
    for i in range(it):
        f0 = eval_ops(ops, P)
        g = np.stack([(eval_ops(ops, P + np.array(ax, np.float32) * e) - f0) / e for ax in ((1, 0, 0), (0, 1, 0), (0, 0, 1))], 1)
        g2 = np.maximum((g * g).sum(1), 0.3)
        P -= (np.clip(f0 / g2, -clip, clip))[:, None] * g
        if log: log(f'    projection {i + 1}: mean |sdf| {np.abs(f0).mean() * 1000:.2f} mm')
    return P


def build_field(ops, h, lo=(-0.32, -0.88, -0.03), hi=(0.32, 1.03, 1.25), fine=(None, None, None)):
    F = Field(lo, hi, h, fine)
    for sg, p, k in ops: (F.add if sg > 0 else F.cut)(p, k)
    return F


def add_sabres(F):
    for s in (1, -1):
        for sg, p, k in sabre_ops(s)[:1]: F.add(p, 0)
    return F
