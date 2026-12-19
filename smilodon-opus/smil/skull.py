# skull.py - Smilodon fatalis skull, mandible and sabres, modelled on ref_skull.jpg (lateral photo).
# Coordinates are taken in photo pixels (u: anterior->posterior, v: top->down, w: lateral)
# and converted to skull-local metres: X = w*k (lateral), Y = (u-20)*k (posterior), Z = -(v-290)*k (up).
import numpy as np
from mathutils import Matrix, Vector
from . import sdf

PHOTO_LEN = 770.0   # incisors (u=20) to occiput (u=790) in the photo


class SkullBuilder:
    def __init__(self, length=0.34):
        self.k = length / PHOTO_LEN

    def P(self, u, v, w=0.0):
        k = self.k
        return (w * k, (u - 20) * k, -(v - 290) * k)

    def R(self, rw, ru, rv):
        k = self.k
        return (rw * k, ru * k, rv * k)

    # ---------------------------------------------------------- cranium + face
    def skull_grid(self, vs=0.0016):
        P, R, k = self.P, self.R, self.k
        lo = np.array(P(-10, 420, -290)); hi = np.array(P(830, 20, 290))
        lo, hi = np.minimum(lo, hi), np.maximum(lo, hi)
        g = sdf.Grid(lo, hi, vs)
        S = 10 * k   # standard smoothing

        def U(prim, kk=S):
            f, a, b = prim; g.apply(a, b, f, 'union', kk)

        def D(prim, kk=S * 0.6):
            f, a, b = prim; g.apply(a, b, f, 'sub', kk)

        def both(fn):
            fn(1); fn(-1)

        # braincase: frontal dome (highest point above the orbits) + long parietal vault + low medial walls
        U(sdf.ellipsoid(P(360, 148), R(112, 155, 96)), 22 * k)
        U(sdf.ellipsoid(P(578, 162), R(112, 205, 92)), 22 * k)
        U(sdf.ellipsoid(P(500, 222), R(78, 230, 72)), 22 * k)
        # face: high, short maxilla block, cheek bridge to the zygoma, premaxilla
        U(sdf.ellipsoid(P(195, 222), R(102, 178, 110)), 22 * k)
        U(sdf.ellipsoid(P(300, 255), R(112, 95, 52)), 18 * k)
        U(sdf.ellipsoid(P(72, 262), R(70, 72, 56)), 18 * k)
        # nasal bones: broad flat bridge rising steeply to the forehead
        U(sdf.capsule(P(42, 232), P(250, 96), 34 * k, 44 * k, flat=((0, 0, 1), 0.6)), 18 * k)
        # canine roots bulge (alveolar jugae)
        both(lambda s: U(sdf.ellipsoid(P(118, 245, 74 * s), R(36, 56, 82)), 14 * k))
        # sagittal crest along the top + nuchal crest across the back
        U(sdf.capsule(P(330, 58), P(560, 64), 12 * k, 14 * k, flat=((1, 0, 0), 0.4)), 14 * k)
        U(sdf.capsule(P(560, 64), P(792, 106), 14 * k, 16 * k, flat=((1, 0, 0), 0.4)), 14 * k)
        U(sdf.capsule(P(785, 112, -120), P(785, 112, 120), 17 * k, 17 * k, flat=((0, 1, 0), 0.5)), 12 * k)
        # occipital plate (high, near-vertical) and condyles
        U(sdf.ellipsoid(P(762, 190), R(120, 40, 95)), 20 * k)
        both(lambda s: U(sdf.ellipsoid(P(762, 272, 42 * s), R(24, 28, 34)), 8 * k))
        # big mastoid processes (anchor of the head-depressing neck muscles) + paroccipital
        both(lambda s: U(sdf.ellipsoid(P(668, 298, 140 * s), R(44, 50, 60)), 18 * k))
        both(lambda s: U(sdf.ellipsoid(P(715, 318, 108 * s), R(22, 28, 40)), 10 * k))
        # palate and basicranium
        U(sdf.ellipsoid(P(300, 300), R(92, 255, 30)), 16 * k)
        U(sdf.ellipsoid(P(620, 262), R(85, 135, 42)), 16 * k)
        # zygomatic arches: wide, bowing out, from below the orbit to the jaw joint
        for s in (1, -1):
            pts = [P(200, 252, 108 * s), P(300, 262, 196 * s), P(420, 272, 230 * s), P(530, 285, 210 * s), P(575, 300, 170 * s)]
            rad = [34 * k, 30 * k, 27 * k, 25 * k, 24 * k]
            for prim in sdf.polyline_tube(pts, rad, flat=((s, 0, 0), 0.6)):
                U(prim, 14 * k)
            # glenoid (jaw joint) socket bar
            U(sdf.ellipsoid(P(565, 318, 158 * s), R(50, 26, 18)), 10 * k)
            # postorbital process
            U(sdf.capsule(P(325, 100, 100 * s), P(345, 150, 150 * s), 18 * k, 8 * k), 10 * k)
        # --- carve: orbits, temporal fossae, nasal aperture, infraorbital foramina
        both(lambda s: D(sdf.ellipsoid(P(322, 175, 136 * s), R(46, 54, 50)), 12 * k))
        both(lambda s: D(sdf.ellipsoid(P(472, 198, 166 * s), R(58, 118, 60)), 14 * k))
        D(sdf.ellipsoid(P(2, 228), R(40, 34, 46)), 10 * k)
        both(lambda s: D(sdf.ellipsoid(P(240, 186, 106 * s), R(18, 22, 28)), 5 * k))
        # --- upper teeth: incisor arc and the few cheek teeth
        for s in (1, -1):
            for (u, v, w, r) in ((30, 312, 12, 8), (38, 318, 30, 9), (52, 322, 48, 12)):
                U(sdf.capsule(P(u, v - 18, w * s), P(u + 3, v + 18, w * s), r * k, r * 0.45 * k), 3 * k)
            U(sdf.capsule(P(172, 312, 82 * s), P(196, 318, 84 * s), 13 * k, 10 * k), 3 * k)            # P3
            U(sdf.capsule(P(212, 318, 92 * s), P(325, 330, 98 * s), 20 * k, 16 * k, flat=((1, 0, 0), 0.5)), 3 * k)  # P4 carnassial
            U(sdf.capsule(P(262, 338, 95 * s), P(266, 368, 95 * s), 12 * k, 4 * k), 3 * k)           # carnassial cusp
        return g

    # ---------------------------------------------------------- mandible (closed position)
    def mandible_grid(self, vs=0.0015):
        P, R, k = self.P, self.R, self.k
        lo = np.array(P(10, 560, -230)); hi = np.array(P(620, 220, 230))
        lo, hi = np.minimum(lo, hi), np.maximum(lo, hi)
        g = sdf.Grid(lo, hi, vs)
        S = 9 * k

        def U(prim, kk=S):
            f, a, b = prim; g.apply(a, b, f, 'union', kk)

        for s in (1, -1):
            pts = [P(70, 360, 40 * s), P(200, 372, 72 * s), P(420, 368, 118 * s), P(545, 345, 142 * s)]
            for prim in sdf.polyline_tube(pts, [46 * k, 44 * k, 38 * k, 28 * k], flat=((1, 0, 0), 0.36)):
                U(prim)
            U(sdf.ellipsoid(P(86, 450, 44 * s), R(19, 50, 92)), 14 * k)                                         # flange
            U(sdf.capsule(P(462, 345, 125 * s), P(492, 262, 130 * s), 24 * k, 13 * k, flat=((1, 0, 0), 0.4)))  # coronoid
            U(sdf.capsule(P(562, 322, 118 * s), P(562, 322, 188 * s), 17 * k, 15 * k), 5 * k)              # condyle
            U(sdf.ellipsoid(P(585, 382, 140 * s), R(14, 30, 17)))                                       # angular process
            U(sdf.capsule(P(74, 350, 36 * s), P(78, 318, 37 * s), 12 * k, 5 * k), 3 * k)                 # lower canine
            for (u, w) in ((40, 10), (48, 22), (58, 30)):
                U(sdf.capsule(P(u, 345, w * s), P(u + 2, 322, w * s), 7 * k, 3.5 * k), 2 * k)              # incisors
            U(sdf.capsule(P(215, 345, 84 * s), P(260, 340, 88 * s), 13 * k, 12 * k, flat=((1, 0, 0), 0.55)), 3 * k)   # p4
            U(sdf.capsule(P(275, 342, 94 * s), P(345, 336, 100 * s), 17 * k, 15 * k, flat=((1, 0, 0), 0.5)), 3 * k)   # m1
        U(sdf.ellipsoid(P(78, 390, 0), R(55, 46, 76)), 14 * k)                                                   # symphysis
        return g

    def hinge(self):
        """jaw-joint axis point (skull-local)"""
        return Vector(self.P(562, 322, 0))

    # ---------------------------------------------------------- sabre (upper canine), one side
    def sabre_grid(self, side=1, vs=0.0009):
        P, k = self.P, self.k
        # centre line from the root (inside the maxilla) to the tip, and antero-posterior half widths
        cl = [(112, 232, 66), (114, 300, 68), (122, 400, 70), (134, 500, 70), (152, 585, 68), (180, 655, 64), (210, 705, 60), (240, 737, 58)]
        hw = [40, 44, 46, 44, 40, 30, 17, 3]
        pts = [P(u, v, w * side) for (u, v, w) in cl]
        lo = np.min(pts, 0) - 0.03; hi = np.max(pts, 0) + 0.03
        g = sdf.Grid(lo, hi, vs)
        for prim in sdf.polyline_tube(pts, [h * k for h in hw], flat=((1, 0, 0), 0.42)):
            f, a, b = prim; g.apply(a, b, f, 'union', 4 * k)
        return g, pts


def serrate(verts, pts, amp, period):
    """fine serrations: ripple the front/back edges of a sabre mesh (verts: Nx3 local)"""
    pts = np.array(pts)
    # project each vertex onto the polyline -> arc parameter s, and offset from the centre line in the
    # sagittal plane; ripple only where the vertex is near an edge (large |offset|)
    best_s = np.zeros(len(verts)); best_d = np.full(len(verts), 1e9); best_off = np.zeros((len(verts), 3))
    acc = 0.0
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]; ab = b - a; L = np.linalg.norm(ab)
        t = np.clip(((verts - a) @ ab) / (L * L), 0, 1)
        q = a + t[:, None] * ab; off = verts - q; d = np.linalg.norm(off, axis=1)
        m = d < best_d
        best_d[m] = d[m]; best_s[m] = acc + t[m] * L; best_off[m] = off[m]
        acc += L
    yz = np.linalg.norm(best_off[:, 1:], axis=1)
    edge = np.clip((yz / (np.abs(best_off[:, 0]) * 2.2 + 1e-6) - 1.0), 0, 1)
    ripple = amp * np.sin(best_s / period * 2 * np.pi) * edge
    n = best_off / (best_d[:, None] + 1e-9)
    return verts + n * ripple[:, None]
