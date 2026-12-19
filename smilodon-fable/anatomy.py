"""Shared measurements of the Smilodon: pose joints, spine path and the body profile.
1 unit = 1 m, Z up, the cat faces -Y, paws on z=0. Profile numbers were taken with
"calipers" from ref_left / ref_right / ref_front / ref_back (see cache/measure.py)."""
import numpy as np
from math import radians, sqrt
from sdf import rot_x

TILT = radians(20)                     # skull carried nose-down
SK0 = np.array([0.0, -0.500, 1.035])   # occipital condyles
JAW_OPEN = radians(6)                  # resting gape, as in the reference views
JAW_HINGE = (6.5, -2.9)                # (fwd, up) of the jaw joint in skull space [cm]
R_SK = rot_x(TILT)


def skull_pt(f, l, u):
    """skull space (cm: forward, lateral(+left), up) -> world"""
    return R_SK @ (np.array([l, -f, u]) * 0.01) + SK0


def jaw_pt(f, l, u, open_a=JAW_OPEN):
    """mandible point, rotated about the jaw joint by the gape angle"""
    h = np.array([0, -JAW_HINGE[0], JAW_HINGE[1]]) * 0.01
    p = np.array([l, -f, u]) * 0.01
    return R_SK @ (rot_x(open_a) @ (p - h) + h) + SK0


# spine path (y, z) per region, head -> tail
SPINE = {
    'cervical': [(-0.497, 1.030), (-0.44, 1.012), (-0.36, 0.975), (-0.28, 0.945), (-0.205, 0.922)],
    'thoracic': [(-0.205, 0.922), (-0.10, 0.912), (0.0, 0.915), (0.10, 0.922), (0.205, 0.927)],
    'lumbar': [(0.205, 0.927), (0.36, 0.925), (0.525, 0.905)],
    'sacrum': [(0.525, 0.905), (0.645, 0.868)],
    'caudal': [(0.645, 0.868), (0.74, 0.832), (0.815, 0.785), (0.865, 0.715), (0.905, 0.668), (0.962, 0.648)],
}


def path_points(pts, fracs):
    """points at arclength fractions along a (y,z) polyline -> (N,3) with x=0, and tangents"""
    p = np.array(pts, float); seg = np.linalg.norm(np.diff(p, axis=0), axis=1)
    cum = np.r_[0, np.cumsum(seg)]; L = cum[-1]
    out, tan = [], []
    for f in fracs:
        s = np.clip(f, 0, 1) * L; i = min(np.searchsorted(cum, s, 'right') - 1, len(seg) - 1)
        t = (s - cum[i]) / seg[i]; q = p[i] + t * (p[i + 1] - p[i]); d = (p[i + 1] - p[i]) / seg[i]
        out.append((0, q[0], q[1])); tan.append((0, d[0], d[1]))
    return np.array(out), np.array(tan)


def ik2(a, c, l1, l2, bend):
    """two-bone IK in the YZ plane (x interpolated). bend=+1: middle joint towards +Y, -1 towards -Y"""
    a = np.asarray(a, float); c = np.asarray(c, float)
    d = c[1:] - a[1:]; D = min(np.linalg.norm(d), (l1 + l2) * 0.999); u = d / np.linalg.norm(d)
    x = (l1 * l1 - l2 * l2 + D * D) / (2 * D); h = sqrt(max(l1 * l1 - x * x, 0))
    n = np.array([-u[1], u[0]])
    if n[0] * bend < 0: n = -n
    m = a[1:] + u * x + n * h
    return np.array([0.5 * (a[0] + c[0]) + 0.01 * np.sign(a[0] + c[0]), m[0], m[1]])


L_HUM, L_RAD, L_FEM, L_TIB = 0.328, 0.300, 0.310, 0.300


def limb_joints():
    """standing pose, like the four reference views: right fore-paw and right hind-paw placed forward"""
    J = {}
    for side, sx, dyf, hock, ball in (('L', 1, 0.0, (0.842, 0.33), (0.795, 0.05)),
                                     ('R', -1, -0.09, (0.675, 0.285), (0.535, 0.05))):
        scap = np.array([0.070 * sx, -0.115, 0.985]); sh = np.array([0.125 * sx, -0.295, 0.70])
        wr = np.array([0.145 * sx, -0.155 + dyf, 0.15])
        el = ik2(sh, wr, L_HUM, L_RAD, +1); el[0] = 0.145 * sx
        mcp = wr + np.array([0.008 * sx, -0.035, -0.095]); tip = mcp + np.array([0.004 * sx, -0.085, -0.035])
        J[side] = dict(scap=scap, shoulder=sh, elbow=el, wrist=wr, mcp=mcp, ftip=tip)
        hip = np.array([0.095 * sx, 0.66, 0.80]); hk = np.array([0.125 * sx, hock[0], hock[1]])
        kn = ik2(hip, hk, L_FEM, L_TIB, -1); kn[0] = 0.135 * sx
        mtp = np.array([0.135 * sx, ball[0], ball[1]]); htip = mtp + np.array([0.004 * sx, -0.085, -0.03])
        J[side].update(hip=hip, knee=kn, hock=hk, mtp=mtp, htip=htip)
    return J


from proportions import TORSO, HEAD, JAW, TAIL, LIMB   # flesh profile, tuned against the reference masks
