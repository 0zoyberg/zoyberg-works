# skeleton.py - the posed skeleton (ivory clay), bone by bone, fitted inside the body model.
import numpy as np
import bpy
from mathutils import Matrix, Vector
from . import sdf, skull as skullmod

V = lambda *a: np.array(a, np.float64)


def catmull(points, n=400):
    P = [np.array(p, float) for p in points]
    P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for t in np.linspace(0, 1, n // (len(P) - 3), endpoint=False):
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(P[-2])
    out = np.array(out)
    seg = np.linalg.norm(np.diff(out, axis=0), axis=1)
    s = np.concatenate([[0], np.cumsum(seg)])
    return out, s


def at_arclen(curve, s, q):
    return np.array([np.interp(q, s, curve[:, i]) for i in range(3)]).T


def frame(t, up=(0, 0, 1)):
    t = np.array(t, float); t /= np.linalg.norm(t)
    u = np.array(up, float); u = u - t * (u @ t); u /= np.linalg.norm(u)
    x = np.cross(t, u)
    return x, t, u   # side, tangent, up


class Bone:
    def __init__(self, name, group, prims, vs=0.0026, rig='root', mirror_of=None, mesh=None, matrix=None):
        self.name, self.group, self.prims, self.vs, self.rig = name, group, prims, vs, rig
        self.mesh = mesh; self.matrix = matrix


class SkeletonBuilder:
    def __init__(self, bm, skull_len=0.33, skull_anchor=(0, -0.738, 0.795), skull_tilt=14.0):
        self.bm = bm
        self.sb = skullmod.SkullBuilder(skull_len)
        self.skullT = (Matrix.Translation(Vector(skull_anchor)) @ Matrix.Rotation(np.radians(skull_tilt), 4, 'X'))
        self.bones = []           # ordered list of Bone
        self.L = {}               # landmarks
        self.claw_tips = []
        self._landmarks()

    # ----------------------------------------------------------------- landmarks
    def _landmarks(self):
        bm = self.bm; L = self.L
        T = self.skullT
        L['condyle'] = np.array(T @ Vector(self.sb.P(765, 272, 0)))
        L['hinge'] = np.array(T @ self.sb.hinge())
        c1 = L['condyle'] + V(0, 0.02, -0.012)
        self.spine_ctrl = [c1, V(0, -0.36, 0.835), V(0, -0.30, 0.79), V(0, -0.245, 0.762), V(0, -0.15, 0.782),
                           V(0, -0.02, 0.800), V(0, 0.12, 0.808), V(0, 0.28, 0.805), V(0, 0.42, 0.800),
                           V(0, 0.56, 0.787), V(0, 0.64, 0.780), V(0, 0.70, 0.772), V(0, 0.75, 0.745),
                           V(0, 0.795, 0.700), V(0, 0.83, 0.645), V(0, 0.852, 0.605)]
        self.spine, self.spine_s = catmull(self.spine_ctrl, 1600)
        # legs (L = +X, R = -X)
        for leg in ('FL', 'FR'):
            sg = 1 if leg[1] == 'L' else -1
            g = lambda z: bm.leg_at(leg, z)
            xw, yw, rxw, ryw = g(0.12); xe, ye, rxe, rye = g(0.40); x0, y0, rx0, ry0 = g(0.02)
            L[leg] = dict(
                shoulder=V(sg * 0.118, ye - 0.085, 0.630),
                scap_top=V(sg * 0.092, ye + 0.035, 0.885),
                elbow=V(sg * (xe - 0.005), ye + 0.42 * rye, 0.425),
                wrist=V(sg * xw, yw + 0.01, 0.110),
                mcp=V(sg * x0, y0 - 0.25 * ry0, 0.032),
                toe=V(sg * x0, y0 - 0.80 * ry0, 0.018),
                width=rx0 * 1.45, sign=sg)
        for leg in ('HL', 'HR'):
            sg = 1 if leg[1] == 'L' else -1
            g = lambda z: bm.leg_at(leg, z)
            xk, yk, rxk, ryk = g(0.42); xh, yh, rxh, ryh = g(0.22); x0, y0, rx0, ry0 = g(0.03)
            L[leg] = dict(
                hip=V(sg * 0.088, 0.655, 0.665),
                knee=V(sg * (xk + 0.002), yk - 0.50 * ryk, 0.430),
                hock=V(sg * xh, yh + 0.45 * ryh, 0.215),
                mtp=V(sg * x0, y0 - 0.15 * ry0, 0.034),
                toe=V(sg * x0, y0 - 0.75 * ry0, 0.018),
                width=rx0 * 1.3, sign=sg)

    # ----------------------------------------------------------------- helpers
    def add(self, name, group, prims, vs=0.0026, rig='root'):
        self.bones.append(Bone(name, group, prims, vs * 1.45, rig))   # coarser voxels: half the vertices, same look

    def spine_point(self, s):
        p = at_arclen(self.spine, self.spine_s, np.atleast_1d(s))[0]
        d = at_arclen(self.spine, self.spine_s, np.atleast_1d(min(s + 0.004, self.spine_s[-1])))[0] - \
            at_arclen(self.spine, self.spine_s, np.atleast_1d(max(s - 0.004, 0)))[0]
        return p, d / np.linalg.norm(d)

    def s_of_y(self, y):
        i = np.argmin(np.abs(self.spine[:, 1] - y) + (self.spine[:, 2] < 0) * 9)
        return self.spine_s[i]

    # ----------------------------------------------------------------- vertebrae
    def vertebra(self, name, s0, s1, kind, idx, rig):
        p0, t0 = self.spine_point(s0); p1, _ = self.spine_point(s1)
        c = 0.5 * (p0 + p1); t = p1 - p0; L = np.linalg.norm(t); t /= L
        x, t, u = frame(t)
        P = lambda a, b, cc: c + x * a + t * b + u * cc      # side, along, up
        pr = []
        if kind == 'C':
            r = 0.016
            pr.append(sdf.capsule(P(0, -0.42 * L, 0), P(0, 0.42 * L, 0), r, r))
            if idx == 1:      # atlas: broad flat wings
                pr.append(sdf.ellipsoid(P(0, 0, 0.004), (0.058, 0.014, 0.012), rot_from(x, t, u)))
            elif idx == 2:    # axis: long blade-like dorsal crest
                pr.append(sdf.capsule(P(0, -0.4 * L, 0.018), P(0, 0.45 * L, 0.032), 0.007, 0.010, flat=(x, 0.45)))
                pr.append(sdf.ellipsoid(P(0, 0.05 * L, 0.012), (0.012, 0.42 * L, 0.012), rot_from(x, t, u)))
            else:
                h = 0.010 + 0.006 * (idx - 3)
                for sg in (1, -1):
                    pr.append(sdf.ellipsoid(P(sg * 0.030, 0.0, -0.010), (0.010, 0.022, 0.016), rot_from(x, t, u)))   # ventral laminae
                    pr.append(sdf.ellipsoid(P(sg * 0.016, 0.0, 0.016), (0.009, 0.020, 0.008), rot_from(x, t, u)))   # articular
                pr.append(sdf.capsule(P(0, 0, 0.012), P(0, 0.006, 0.014 + h), 0.008, 0.005, flat=(x, 0.5)))
        elif kind == 'T':
            r = 0.0155
            pr.append(sdf.capsule(P(0, -0.40 * L, 0), P(0, 0.40 * L, 0), r, r))
            sp = [0.105, 0.11, 0.105, 0.095, 0.085, 0.075, 0.066, 0.058, 0.052, 0.046, 0.042, 0.042, 0.042][idx - 1]
            lean = -0.55 if idx <= 10 else 0.15
            pr.append(sdf.capsule(P(0, 0, 0.012), P(0, lean * sp * 0.6, 0.012 + sp), 0.008, 0.006, flat=(x, 0.4)))
            for sg in (1, -1):
                pr.append(sdf.ellipsoid(P(sg * 0.021, 0, 0.010), (0.009, 0.010, 0.008)))
        elif kind == 'L':
            r = 0.017 + 0.0006 * idx
            pr.append(sdf.capsule(P(0, -0.42 * L, 0), P(0, 0.42 * L, 0), r, r))
            pr.append(sdf.capsule(P(0, 0.05 * L, 0.012), P(0, -0.25 * L, 0.050), 0.011, 0.008, flat=(x, 0.35)))
            for sg in (1, -1):
                pr.append(sdf.capsule(P(sg * 0.012, 0.0, -0.002), P(sg * 0.058, -0.022, -0.016), 0.008, 0.006, flat=(u, 0.4)))
                pr.append(sdf.ellipsoid(P(sg * 0.014, 0.3 * L, 0.018), (0.007, 0.010, 0.008)))
        elif kind == 'S':
            pr.append(sdf.capsule(P(0, -0.45 * L, 0), P(0, 0.45 * L, -0.004), 0.020, 0.012))
            pr.append(sdf.ellipsoid(P(0, -0.25 * L, 0.0), (0.050, 0.022, 0.016), rot_from(x, t, u)))
            pr.append(sdf.capsule(P(0, -0.35 * L, 0.016), P(0, 0.35 * L, 0.014), 0.006, 0.005, flat=(x, 0.5)))
        elif kind == 'Ca':
            r = max(0.0105 - 0.00045 * idx, 0.0048)
            pr.append(sdf.capsule(P(0, -0.40 * L, 0), P(0, 0.40 * L, 0), r, r * 0.9))
            if idx <= 4:
                for sg in (1, -1):
                    pr.append(sdf.ellipsoid(P(sg * r * 1.6, -0.1 * L, 0), (r * 0.8, r * 0.9, r * 0.5)))
        self.add(name, 'spine', pr, 0.0016 if kind != 'Ca' else 0.0012, rig)
        return c

    # ----------------------------------------------------------------- build all
    def build_list(self):
        L = self.L; bm = self.bm
        # 1 skull, 2 mandible are built separately (special meshes); placeholders keep the order
        self.bones.append(Bone('skull', 'skull', None, rig='head'))
        self.bones.append(Bone('mandible', 'skull', None, rig='jaw'))
        # --- spine
        sC1 = 0.0
        sT1 = self.s_of_y(-0.245); sL1 = self.s_of_y(0.30); sS = self.s_of_y(0.585); sS1 = self.s_of_y(0.68)
        sEnd = self.spine_s[-1]
        cw = np.array([0.6, 1.45, 1.05, 1.0, 1.0, 1.0, 1.05]); cb = sC1 + (sT1 - sC1) * np.concatenate([[0], np.cumsum(cw) / cw.sum()])
        self.vert_s = {}
        for i in range(7):
            self.vertebra(f'C{i+1}', cb[i] + 0.002, cb[i + 1] - 0.002, 'C', i + 1, 'neck' if i >= 2 else 'head')
            self.vert_s[f'C{i+1}'] = 0.5 * (cb[i] + cb[i + 1])
        tb = np.linspace(sT1, sL1, 14)
        for i in range(13):
            self.vertebra(f'T{i+1}', tb[i] + 0.002, tb[i + 1] - 0.002, 'T', i + 1, 'chest')
            self.vert_s[f'T{i+1}'] = 0.5 * (tb[i] + tb[i + 1])
        lw = np.linspace(1.0, 1.15, 7); lb = sL1 + (sS - sL1) * np.concatenate([[0], np.cumsum(lw) / lw.sum()])
        for i in range(7):
            self.vertebra(f'L{i+1}', lb[i] + 0.002, lb[i + 1] - 0.002, 'L', i + 1, 'lumbar')
        self.vertebra('sacrum', sS + 0.002, sS1, 'S', 1, 'hips')
        cwt = 0.92 ** np.arange(13); cbnd = sS1 + 0.004 + (sEnd - sS1 - 0.006) * np.concatenate([[0], np.cumsum(cwt) / cwt.sum()])
        for i in range(13):
            self.vertebra(f'Ca{i+1}', cbnd[i] + 0.0015, cbnd[i + 1] - 0.0015, 'Ca', i + 1, 'tail1' if i < 4 else ('tail2' if i < 9 else 'tail3'))
        # --- ribs + sternum
        stern = []
        for i in range(13):
            p, t = self.spine_point(self.vert_s[f'T{i+1}'])
            y = p[1]
            W = float(np.interp(y, bm.ys, bm.W)); zb = float(np.interp(y, bm.ys, bm.zb))
            Wr = (W - 0.05) * (0.62 + 0.38 * min(1.0, (i + 1) / 6.0))
            sternal = i < 9
            z_bot = zb + (0.055 if sternal else 0.10 + 0.03 * (i - 9))
            phi_end = np.pi * (0.98 if sternal else (0.80 if i < 12 else 0.62))
            slant = 0.02 + 0.010 * i
            for sg in (1, -1):
                pts = []
                for ph in np.linspace(0.05, phi_end, 12):
                    xx = 0.022 + (Wr - 0.022) * np.sin(ph) ** 0.85
                    if sternal and ph > np.pi * 0.85:
                        xx = 0.022 + (Wr - 0.022) * np.sin(ph) ** 0.85 * 0.9
                    zz = p[2] + 0.004 - (p[2] + 0.004 - z_bot) * (1 - np.cos(ph)) / 2
                    yy = y + slant * (1 - np.cos(ph)) / 2 * (1.0 if ph < np.pi * 0.7 else 0.85)
                    pts.append((sg * xx, yy, zz))
                rad = list(np.linspace(0.0072, 0.0058, len(pts)))
                self.add(f'rib{i+1}_{"L" if sg > 0 else "R"}', 'ribs', sdf.polyline_tube(pts, rad), 0.0018, 'chest')
            if sternal:
                stern.append((y + slant, z_bot))
        ys = np.linspace(stern[0][0] - 0.035, stern[-1][0] + 0.06, 9)
        zs = np.interp(ys, [s[0] for s in stern], [s[1] for s in stern]) - 0.004
        for i in range(8):
            a = V(0, ys[i] + 0.002, zs[i]); b = V(0, ys[i + 1] - 0.002, zs[i + 1])
            self.add(f'sternebra{i+1}', 'ribs', [sdf.capsule(a, b, 0.0095, 0.0085)], 0.0016, 'chest')
        # --- girdles: scapulae + pelvis
        for leg in ('FL', 'FR'):
            d = L[leg]; sg = d['sign']
            ax = d['scap_top'] - d['shoulder']; Ls = np.linalg.norm(ax); ax /= Ls
            nrm = np.array([sg, 0, 0.0]); nrm = nrm - ax * (nrm @ ax); nrm /= np.linalg.norm(nrm)
            wv = np.cross(nrm, ax)
            R = rot_from(nrm, ax, wv)
            c = d['shoulder'] + ax * Ls * 0.55
            prims = [sdf.ellipsoid(c, (0.008, Ls * 0.5, 0.062), R),
                     sdf.capsule(d['shoulder'] + ax * 0.04 + nrm * 0.008, d['scap_top'] - ax * 0.02 + nrm * 0.012, 0.006, 0.004),   # spine
                     sdf.ellipsoid(d['shoulder'] + ax * 0.012, (0.022, 0.024, 0.026))]                                     # glenoid
            self.add(f'scapula_{leg[1]}', 'girdle', prims, 0.0018, 'chest')
        for leg in ('HL', 'HR'):
            d = L[leg]; sg = d['sign']; h = d['hip']
            ilium_a = V(sg * 0.060, 0.555, 0.790)
            isch = V(sg * 0.062, 0.765, 0.672)
            pubis = V(sg * 0.014, 0.705, 0.605)
            prims = [sdf.capsule(ilium_a, h, 0.020, 0.016, flat=((sg, 0, 0.3), 0.45)),
                     sdf.capsule(h, isch, 0.015, 0.016, flat=((sg, 0, 0), 0.5)),
                     sdf.capsule(h + V(0, 0.01, -0.02), pubis, 0.010, 0.009),
                     sdf.capsule(pubis, isch, 0.010, 0.012),
                     sdf.ellipsoid(h, (0.024, 0.026, 0.026))]
            self.add(f'pelvis_{leg[1]}', 'girdle', prims, 0.0018, 'hips')
        # --- fore limbs
        for leg in ('FL', 'FR'):
            d = L[leg]; sg = d['sign']; S = leg[1]
            sh, el, wr = d['shoulder'], d['elbow'], d['wrist']
            self.add(f'humerus_{S}', 'limb', [sdf.ellipsoid(sh + V(0, -0.004, 0.006), (0.026, 0.032, 0.030)),
                                             sdf.capsule(sh, el, 0.020, 0.017),
                                             sdf.ellipsoid(el + V(0, -0.006, 0.004), (0.034, 0.020, 0.018))], 0.0018, f'upperarm_{S}')
            back = V(0, 0.018, 0); med = V(-sg * 0.010, 0, 0)
            self.add(f'ulna_{S}', 'limb', [sdf.capsule(el + back + V(0, 0.012, 0.035), el + back, 0.012, 0.013),
                                          sdf.capsule(el + back, wr + V(sg * 0.012, 0.008, 0.012), 0.012, 0.008)], 0.0016, f'forearm_{S}')
            self.add(f'radius_{S}', 'limb', [sdf.capsule(el - back * 0.5 + med, wr + V(-sg * 0.008, -0.004, 0.010), 0.011, 0.016)], 0.0016, f'forearm_{S}')
            self.paw(leg, d, fore=True)
        for leg in ('HL', 'HR'):
            d = L[leg]; sg = d['sign']; S = leg[1]
            hp, kn, hk, mt = d['hip'], d['knee'], d['hock'], d['mtp']
            self.add(f'femur_{S}', 'limb', [sdf.ellipsoid(hp + V(-sg * 0.006, 0, 0.004), (0.022, 0.022, 0.022)),
                                           sdf.ellipsoid(hp + V(sg * 0.018, 0.01, 0.010), (0.014, 0.018, 0.020)),
                                           sdf.capsule(hp, kn, 0.019, 0.017),
                                           sdf.ellipsoid(kn + V(0, 0.004, 0.006), (0.030, 0.022, 0.020))], 0.0018, f'thigh_{S}')
            fwd = kn - hp; fwd[2] = 0; fwd /= np.linalg.norm(fwd) + 1e-9
            self.add(f'patella_{S}', 'limb', [sdf.ellipsoid(kn + fwd * 0.024 + V(0, 0, 0.012), (0.012, 0.010, 0.019))], 0.0012, f'shin_{S}')
            self.add(f'tibia_{S}', 'limb', [sdf.ellipsoid(kn + V(0, 0.004, -0.008), (0.028, 0.020, 0.018)),
                                           sdf.capsule(kn, hk + V(0, -0.004, 0.012), 0.017, 0.013)], 0.0018, f'shin_{S}')
            self.add(f'fibula_{S}', 'limb', [sdf.capsule(kn + V(sg * 0.018, 0.010, -0.010), hk + V(sg * 0.014, 0.004, 0.016), 0.0065, 0.0055)], 0.0014, f'shin_{S}')
            self.paw(leg, d, fore=False)

    # ----------------------------------------------------------------- paws
    def paw(self, leg, d, fore):
        sg = d['sign']; S = leg[1]; rig = ('hand_' if fore else 'foot_') + S
        top = d['wrist'] if fore else d['hock']
        mcp, toe = (d['mcp'], d['toe']) if fore else (d['mtp'], d['toe'])
        width = d['width']
        fwd = toe - mcp; fwd[2] = 0; fwd /= np.linalg.norm(fwd) + 1e-9
        side = np.array([sg, 0, 0.0])
        if fore:
            # carpals: proximal row of 3, distal row of 4 (+ pisiform sticking back)
            c0 = top + V(0, -0.006, -0.018)
            for j, ox in enumerate((-0.016, 0.0, 0.016)):
                self.add(f'carpal{j+1}_{S}', 'paw', [sdf.ellipsoid(c0 + side * ox + V(0, 0, 0.006), (0.009, 0.010, 0.008))], 0.0011, rig)
            for j, ox in enumerate((-0.021, -0.007, 0.007, 0.021)):
                self.add(f'carpal{j+4}_{S}', 'paw', [sdf.ellipsoid(c0 + side * ox + V(0, -0.006, -0.010), (0.0075, 0.009, 0.007))], 0.0011, rig)
            self.add(f'carpal7_{S}', 'paw', [sdf.capsule(c0 + side * 0.012 + V(0, 0.008, 0), c0 + side * 0.014 + V(0, 0.028, -0.004), 0.007, 0.006)], 0.0011, rig)
            base = c0 + V(0, -0.010, -0.018); ndig = 5
        else:
            # tarsals: calcaneus (heel), talus, navicular, cuboid, 3 cuneiforms
            self.add(f'calcaneus_{S}', 'paw', [sdf.capsule(top + V(0, -0.004, -0.010), top + V(0, 0.038, 0.020), 0.012, 0.011)], 0.0012, rig)
            self.add(f'talus_{S}', 'paw', [sdf.ellipsoid(top + V(-sg * 0.006, -0.012, -0.004), (0.014, 0.012, 0.012))], 0.0012, rig)
            t1 = top + V(0, -0.008, -0.030)
            self.add(f'navicular_{S}', 'paw', [sdf.ellipsoid(t1 + V(-sg * 0.008, 0, 0), (0.010, 0.008, 0.007))], 0.0011, rig)
            self.add(f'cuboid_{S}', 'paw', [sdf.ellipsoid(t1 + V(sg * 0.012, 0, -0.004), (0.010, 0.009, 0.010))], 0.0011, rig)
            for j, ox in enumerate((-0.018, -0.006, 0.004)):
                self.add(f'cuneiform{j+1}_{S}', 'paw', [sdf.ellipsoid(t1 + side * ox + V(0, -0.004, -0.014), (0.006, 0.007, 0.006))], 0.0011, rig)
            base = t1 + V(0, -0.004, -0.020); ndig = 4
        # metapodials + phalanges, digits spread across the paw width
        offs = np.linspace(-width / 2, width / 2, 4)
        digits = []
        if fore:
            digits.append(('1', -width / 2 - 0.010, 0.35, 2))      # dewclaw: short, medial, 2 phalanges
        for k, ox in enumerate(offs):
            digits.append((str(k + 2), ox, 1.0, 3))
        for dname, ox, frac, nph in digits:
            a = base + side * ox
            spread = 1.0 + 0.12 * abs(ox) / (width / 2 + 1e-6)
            b = (mcp + side * ox * spread) if frac >= 1.0 else (a + (mcp - base) * frac + V(0, 0, 0.02))
            self.add(f'meta{dname}_{S}', 'paw', [sdf.capsule(a, b, 0.0075, 0.0068),
                                                  sdf.ellipsoid(b, (0.0085, 0.0085, 0.0080))], 0.0011, rig)
            p = b
            lens = [0.030, 0.020] if nph == 3 else [0.022]
            for j, ln in enumerate(lens):
                q = p + fwd * ln + V(0, 0, -0.006 if j == 0 else -0.002)
                q[2] = max(q[2], 0.012)
                self.add(f'phal{dname}_{j+1}_{S}', 'paw', [sdf.capsule(p, q, 0.0062 - 0.0008 * j, 0.0055 - 0.0008 * j)], 0.0010, rig)
                p = q
            # claw core (ungual): curved hook, retracted beside the middle phalanx
            h1 = p + fwd * 0.006 + V(0, 0, 0.010); h2 = h1 + fwd * 0.014 + V(0, 0, 0.004); h3 = h2 + fwd * 0.008 + V(0, 0, -0.012)
            self.claw_tips.append(h2)
            self.add(f'claw{dname}_{S}', 'paw', sdf.polyline_tube([p + V(0, 0, 0.004), h1, h2, h3], [0.0055, 0.006, 0.004, 0.0012]), 0.0009, rig)


def rot_from(x, y, z):
    """3x3 numpy rotation whose columns are the local axes x,y,z (world-space)"""
    R = np.stack([np.asarray(x, float), np.asarray(y, float), np.asarray(z, float)], axis=1)
    return R.astype(np.float32)


def bone_mesh(bone):
    """mesh a Bone's primitives; returns (verts_world, quads)"""
    los = np.min([p[1] for p in bone.prims], axis=0); his = np.max([p[2] for p in bone.prims], axis=0)
    g = sdf.Grid(los - 0.004, his + 0.004, bone.vs)
    k = bone.vs * 2.5
    for f, a, b in bone.prims:
        g.apply(a, b, f, 'union', k)
    return g.mesh_arrays()
