# body.py - the clay body of the living Smilodon as one signed-distance field:
#   axial sweep (head - neck - trunk) with super-elliptic sections + 4 legs as generalized cylinders
#   fitted to the reference silhouettes + tail + ears + muscle blobs, then trimmed by the
#   front/side silhouette "profile templates" (like cutting a clay block from front & side drawings).
import numpy as np
from . import sdf
import refgeo


def lerp_table(y, pts):
    pts = np.array(pts, np.float64)
    return np.interp(y, pts[:, 0], pts[:, 1])


def smooth1d(a, n):
    if n <= 1:
        return a
    k = np.ones(n) / n
    pad = np.concatenate([np.full(n, a[0]), a, np.full(n, a[-1])])
    return np.convolve(pad, k, 'same')[n:-n]


# designed half-width of the head/neck/trunk along y (top view is not in the references)
WIDTH = [(-0.775, 0.040), (-0.765, 0.058), (-0.75, 0.068), (-0.72, 0.074), (-0.70, 0.077), (-0.68, 0.080), (-0.665, 0.086), (-0.65, 0.100),
         (-0.635, 0.110), (-0.62, 0.116), (-0.58, 0.121), (-0.53, 0.122), (-0.47, 0.118), (-0.40, 0.125), (-0.34, 0.148), (-0.26, 0.185), (-0.16, 0.218), (0.00, 0.220),
         (0.18, 0.200), (0.34, 0.192), (0.50, 0.205), (0.62, 0.200), (0.70, 0.175), (0.745, 0.130), (0.77, 0.070)]
# chin / throat / belly line where the side silhouette is merged with legs or sabres
ZB_HEAD = [(-0.775, 0.855), (-0.745, 0.815), (-0.715, 0.795), (-0.68, 0.775), (-0.63, 0.752), (-0.57, 0.748),
           (-0.50, 0.738), (-0.45, 0.722)]
ZB_BELLY = [(-0.30, 0.375), (-0.22, 0.385), (-0.10, 0.390), (0.05, 0.392), (0.36, 0.418), (0.46, 0.430),
            (0.58, 0.445), (0.68, 0.480), (0.74, 0.530), (0.77, 0.580)]


class BodyModel:
    def __init__(self, rg: refgeo.RefGeo):
        self.rg = rg
        self.y_nose = rg.Y0 + 0.004
        self.y_end = 0.77
        self._axial_profiles()
        self._leg_profiles()

    # ------------------------------------------------------------------ axial sweep profiles
    def _axial_profiles(self):
        rg = self.rg
        ys = np.arange(self.y_nose, self.y_end + 1e-6, 0.0025)
        zt = np.zeros_like(ys); zbm = np.zeros_like(ys)
        for i, y in enumerate(ys):
            iy = int(np.clip((y - rg.Y0) / rg.res, 0, rg.side.shape[1] - 1))
            col = rg.side[:, iy] >= 0.5
            if not col.any():
                zt[i] = zbm[i] = np.nan; continue
            d = np.diff(np.concatenate([[0], col.astype(int), [0]]))
            s = np.nonzero(d == 1)[0]; e = np.nonzero(d == -1)[0]
            j = np.argmax(e - s)                # main (largest) run
            zt[i] = e[j] * rg.res; zbm[i] = s[j] * rg.res
        # fill nans
        ok = ~np.isnan(zt)
        zt = np.interp(ys, ys[ok], zt[ok]); zbm = np.interp(ys, ys[ok], zbm[ok])
        # ears are separate pieces: clip the cranium top under the ears
        ear = (ys > -0.585) & (ys < -0.365)
        cap = np.interp(ys, [-0.585, -0.365], [1.045, 1.062])
        zt = np.where(ear, np.minimum(zt, cap), zt)
        zt = smooth1d(zt, 21) + 0.010
        zb = zbm.copy()
        head = ys < -0.45
        zb[head] = lerp_table(ys[head], ZB_HEAD)
        belly = ys > -0.30
        zb[belly] = lerp_table(ys[belly], ZB_BELLY)
        blend = (ys >= -0.45) & (ys <= -0.30)
        zb[blend] = np.minimum(zbm[blend], np.interp(ys[blend], [-0.45, -0.30], [0.722, 0.375]) + 0.06)
        zb = smooth1d(zb, 21) - 0.006
        zt = np.maximum(zt, zb + 0.02)
        self.ys, self.zt, self.zb = ys, zt, zb
        self.W = lerp_table(ys, WIDTH)

    # ------------------------------------------------------------------ legs from the silhouettes
    def _leg_profiles(self):
        rg = self.rg
        zs = np.arange(0.0, 0.62, 0.005)
        legs = {k: dict(yc=np.full(len(zs), np.nan), ry=np.full(len(zs), np.nan),
                        xc=np.full(len(zs), np.nan), rx=np.full(len(zs), np.nan)) for k in ('FL', 'FR', 'HL', 'HR')}
        # L = +X (left side of the animal, seen in the LEFT view), R = -X
        top = {'F': 0.47, 'H': 0.50}
        for i, z in enumerate(zs):
            iv = rg.side_intervals(min(z, rg.H - 0.01))
            fiv = [v for v in rg.front_intervals(min(z, rg.H - 0.01)) if v[0] > 0.0]
            for grp, (ylo, yhi) in (('F', (-0.42, 0.14)), ('H', (0.24, 0.83))):
                if z > top[grp]:
                    continue
                g_iv = [v for v in iv if ylo < (v[0] + v[1]) / 2 < yhi and (v[1] - v[0]) > 0.012]
                if not g_iv:
                    continue
                a = min(v[0] for v in g_iv); b = max(v[1] for v in g_iv); w = b - a
                if w > 0.50:      # merged into the trunk
                    continue
                if grp == 'F':
                    if w > 0.17:
                        L, R = (a, a + 0.78 * w), (b - 0.78 * w, b)
                    else:
                        L = R = (a, b)
                else:
                    if len(g_iv) >= 2:
                        g_iv.sort(); L, R = g_iv[-1], g_iv[0]      # +X keeps the rear hind paw
                    elif w > 0.17:
                        L, R = (b - 0.80 * w, b), (a, a + 0.80 * w)
                    else:
                        L = R = (a, b)
                # x extent from the front view (outer interval for fore legs, inner one if visible for hind)
                fiv_w = [v for v in fiv if v[1] - v[0] > 0.06]
                xi = max(fiv_w, key=lambda v: v[1] - v[0]) if fiv_w else None
                for side, (p, q) in (('L', L), ('R', R)):
                    lg = legs[grp + side]
                    lg['yc'][i] = 0.5 * (p + q); lg['ry'][i] = 0.5 * (q - p)
                    if xi is not None:
                        lg['xc'][i] = 0.5 * (xi[0] + xi[1]); lg['rx'][i] = 0.5 * (xi[1] - xi[0])
        # a lifted hind paw: drop low samples that jump away from the leg above
        for name in ('HL', 'HR'):
            lg = legs[name]
            for i in range(len(zs) - 1, -1, -1):
                if zs[i] < 0.10 and not np.isnan(lg['yc'][i]):
                    j = min(i + 10, len(zs) - 1)
                    if not np.isnan(lg['yc'][j]) and abs(lg['yc'][i] - lg['yc'][j]) > 0.06:
                        lg['yc'][:i + 1] = np.nan; lg['ry'][:i + 1] = np.nan
                        break
        for name, lg in legs.items():
            for key in ('yc', 'ry', 'xc', 'rx'):
                a = lg[key]; ok = ~np.isnan(a)
                idx = np.nonzero(ok)[0]
                a = np.interp(np.arange(len(a)), idx, a[idx])         # hold ends
                lg[key] = smooth1d(a, 13)
        self.zs = zs
        self.legs = legs

    def leg_at(self, name, z):
        lg = self.legs[name]
        return (np.interp(z, self.zs, lg['xc']), np.interp(z, self.zs, lg['yc']),
                np.interp(z, self.zs, lg['rx']), np.interp(z, self.zs, lg['ry']))

    # ------------------------------------------------------------------ field
    def build_grid(self, vs=0.005, blobs=(), extra=(), trim=True, inflate=0.0015, p_axial=2.35, p_leg=2.6):
        rg = self.rg
        g = sdf.Grid((-0.30, self.y_nose - 0.02, -0.01), (0.30, 0.92, rg.H + 0.03), vs)
        X, Y, Z = g.all_coords()
        # --- axial sweep
        y1 = Y[0, :, 0]
        zt = np.interp(y1, self.ys, self.zt); zb = np.interp(y1, self.ys, self.zb); W = np.interp(y1, self.ys, self.W)
        # rounded muzzle seen from above: the width closes over the last 8 cm to the nose
        u = np.clip((y1 - self.y_nose) / 0.04, 0, 1)
        W = W * np.maximum(np.sqrt(1 - (1 - u) ** 2), 0.45)
        # rounder (more elliptic) sections on the head and neck, fuller super-ellipse on the trunk
        th = np.clip((y1 + 0.40) / 0.15, 0, 1)[None, :, None]
        zc = (0.5 * (zt + zb))[None, :, None]; hz = (0.5 * (zt - zb))[None, :, None]; Wb = W[None, :, None]
        # head: rounded jaw below, broader flatter cranium above (less of a ball)
        pa = np.where(Z > zc, 2.75 + (p_axial - 2.75) * th, 2.05 + (p_axial - 2.05) * th)
        # cat head cross-sections: the width depends on the height inside the section.
        #  muzzle: broad whisker pads low, a narrow nasal bridge on top, a narrower chin;
        #  cranium: widest at the cheek bones (zygomatic arch + masseter), narrower dome and jaw.
        h = np.clip((Z - zc) / hz, -1.2, 1.2)
        m = np.clip((-0.655 - y1) / 0.06, 0, 1)[None, :, None]           # 1 on the muzzle
        s_muz = 1.0 - 0.50 * np.clip((h + 0.15) / 1.15, 0, 1) ** 1.25 - 0.22 * np.clip((-0.55 - h) / 0.45, 0, 1)
        s_cra = 0.78 + 0.22 * np.exp(-((h + 0.22) / 0.60) ** 2)
        s_head = m * s_muz + (1 - m) * s_cra
        Wb = Wb * (1.0 + (s_head * 1.0 - 1.0) * (1 - th))
        q = (np.abs(X) / Wb) ** pa + (np.abs(Z - zc) / hz) ** pa
        f = (q ** (1.0 / pa) - 1.0) * np.minimum(Wb, hz)
        outside_y = (y1 < self.y_nose) | (y1 > self.y_end)
        f = np.where(outside_y[None, :, None], np.maximum(f, 0.02), f).astype(np.float32)
        g.f = f
        del q
        # --- legs (generalized cylinders, z-parameterized)
        for name in ('FL', 'FR', 'HL', 'HR'):
            sgn = 1.0 if name[1] == 'L' else -1.0
            ztop = 0.58 if name[0] == 'F' else 0.56
            zmax = np.array([ztop])
            sl = g._slices((-0.3, -0.6 if name[0] == 'F' else 0.15, 0.0), (0.3, 0.25 if name[0] == 'F' else 0.92, ztop))
            Xs, Ys, Zs = g.coords(sl)
            z1 = Zs[0, 0, :]
            xc, yc, rx, ry = self.leg_at(name, z1)
            # above the belly line the limb dives into the trunk: taper and pull inwards
            zm = 0.40 if name[0] == 'F' else 0.42
            t = np.clip((z1 - zm) / (ztop - zm), 0, 1)
            rx = rx * (1 - 0.35 * t); ry = ry * (1 - 0.15 * t); xc = sgn * (xc - 0.035 * t)
            q = (np.abs(Xs - xc[None, None, :]) / rx[None, None, :]) ** p_leg + (np.abs(Ys - yc[None, None, :]) / ry[None, None, :]) ** p_leg
            d = (q ** (1.0 / p_leg) - 1.0) * np.minimum(rx, ry)[None, None, :]
            d = np.maximum(d, -(Zs - 0.0))                      # flat sole on the base
            d = np.maximum(d, Zs - ztop)
            g.f[sl] = sdf.smin(g.f[sl], d.astype(np.float32), 0.035)
        # --- tail (bobtail) and ears
        for prim in sdf.polyline_tube([(0, 0.725, 0.785), (0, 0.785, 0.715), (0, 0.83, 0.64), (0, 0.858, 0.595)], [0.055, 0.05, 0.047, 0.042]):
            f_, a, b = prim; g.apply(a, b, f_, 'union', 0.03)
        for s in (1, -1):
            R = sdf.rot_matrix(rx=-12, ry=-14 * s, rz=0)
            f_, a, b = sdf.ellipsoid((0.098 * s, -0.476, 1.030), (0.050, 0.028, 0.048), R)
            g.apply(a, b, f_, 'union', 0.02)
            f_, a, b = sdf.ellipsoid((0.106 * s, -0.479, 1.072), (0.030, 0.020, 0.042), R)   # rounded-triangular tip
            g.apply(a, b, f_, 'union', 0.018)
        for f_, a, b in extra:
            g.apply(a, b, f_, 'union', 0.02)
        for (c, r) in blobs:
            f_, a, b = sdf.ellipsoid(c, r)
            g.apply(a, b, f_, 'union', 0.025)
        # --- trim with the silhouette templates
        if trim:
            self.trim(g, inflate)
        return g

    def hull_fields(self):
        rg = self.rg
        if not hasattr(self, '_hs'):
            # soft profile templates: a blurred mask gives a smooth, sub-pixel zero crossing
            sig = 2.2; scale = sig * rg.res * 2.5
            self._hs = ((0.5 - blur(rg.side, sig)) * scale).astype(np.float32)
            self._hf = ((0.5 - blur(rg.front, sig)) * scale).astype(np.float32)
        return self._hs, self._hf

    def trim(self, g, inflate):
        rg = self.rg
        hs, hf = self.hull_fields()
        X, Y, Z = g.all_coords()
        s = bilinear(hs, Z / rg.res, (Y - rg.Y0) / rg.res)      # (1,ny,nz)
        fr = bilinear(hf, Z / rg.res, (X - rg.X0) / rg.res)     # (nx,1,nz)
        g.f = sdf.smax(g.f, (s - inflate).astype(np.float32), 0.006)
        g.f = sdf.smax(g.f, (fr - inflate).astype(np.float32), 0.006)


def bilinear(a, fr, fc):
    fr = np.clip(fr - 0.5, 0, a.shape[0] - 1.001); fc = np.clip(fc - 0.5, 0, a.shape[1] - 1.001)
    r0 = fr.astype(int); c0 = fc.astype(int); tr = fr - r0; tc = fc - c0
    return ((a[r0, c0] * (1 - tc) + a[r0, c0 + 1] * tc) * (1 - tr) +
            (a[r0 + 1, c0] * (1 - tc) + a[r0 + 1, c0 + 1] * tc) * tr)


def blur(a, sigma):
    r = int(3 * sigma) + 1
    x = np.arange(-r, r + 1); k = np.exp(-x * x / (2 * sigma * sigma)); k /= k.sum()
    a = np.apply_along_axis(lambda m: np.convolve(m, k, 'same'), 0, a)
    a = np.apply_along_axis(lambda m: np.convolve(m, k, 'same'), 1, a)
    return a
