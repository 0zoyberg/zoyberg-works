# refgeo.py - reference silhouettes mapped into world space (metres), shared by build.py
import os
import numpy as np
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
RES = 0.0025            # m per pixel of the world-space 2D masks
SHOULDER = 1.0          # m, withers height (anatomy fact)


def load_mask(view):
    img = bpy.data.images.load(os.path.join(HERE, f"ref_mask_{view}.png"), check_existing=True)
    w, h = img.size
    px = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(px)
    m = px.reshape(h, w, 4)[::-1, :, 0] > 0.5
    return m


def crop(m):
    ys, xs = np.nonzero(m)
    return m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def resample(m, out_h, out_w):
    """nearest-neighbour resample of a bool mask to out_h x out_w (as float)"""
    h, w = m.shape
    yi = np.clip(((np.arange(out_h) + 0.5) * h / out_h).astype(int), 0, h - 1)
    xi = np.clip(((np.arange(out_w) + 0.5) * w / out_w).astype(int), 0, w - 1)
    return m[yi][:, xi].astype(np.float32)


class RefGeo:
    """side[iz, iy] and front[iz, ix] soft masks in world space.
    side: y from Y0 (nose side, -Y) increasing, z from 0 up.  front: x from -XW/2.."""

    def __init__(self):
        L = crop(load_mask("left"))                 # head at image left = -Y
        R = crop(load_mask("right"))[:, ::-1]       # mirror so head is at left too
        F = crop(load_mask("front"))                # +X on image right
        B = crop(load_mask("back"))[:, ::-1]        # back view: +X on image left -> mirror
        # world scale from the left view: withers height = 1.0 m
        hL, wL = L.shape
        top = np.array([np.argmax(L[:, c]) if L[:, c].any() else hL for c in range(wL)])
        # withers: highest back point in the 35-55 % band of the length (behind the head)
        band = slice(int(wL * 0.33), int(wL * 0.55))
        withers_row = top[band].min()
        self.px = SHOULDER / (hL - withers_row)      # metres per ref pixel (left view)
        self.H = hL * self.px                          # total height (ear tips)
        self.Lxy = wL * self.px                        # nose tip to tail tip
        # side mask in world: average of left and mirrored right, both at the same width
        nh = int(round(self.H / RES)); nw = int(round(self.Lxy / RES))
        side = 0.5 * (resample(L, nh, nw) + resample(R, nh, nw))
        self.side = side[::-1]                         # row 0 = z=0
        # y placement: nose at Y0
        self.Y0 = -0.5 * self.Lxy + 0.06              # body centre near mid-trunk (tail is thin)
        # front/back: scale to the same total height, average
        sF = self.H / F.shape[0]; sB = self.H / B.shape[0]
        wF = F.shape[1] * sF; wB = B.shape[1] * sB
        self.W = 0.5 * (wF + wB)
        fw = int(round(self.W / RES))
        front = 0.5 * (resample(F, nh, fw) + resample(B, nh, fw))
        self.front = front[::-1]
        self.X0 = -0.5 * self.W
        self.res = RES

    # ----- sampling helpers (world coords) -----
    def side_at(self, y, z):
        iy = np.clip(((y - self.Y0) / RES).astype(int), 0, self.side.shape[1] - 1)
        iz = np.clip((z / RES).astype(int), 0, self.side.shape[0] - 1)
        v = self.side[iz, iy]
        out = (y < self.Y0) | (y > self.Y0 + self.Lxy) | (z < 0) | (z > self.H)
        return np.where(out, 0.0, v)

    def front_at(self, x, z):
        ix = np.clip(((x - self.X0) / RES).astype(int), 0, self.front.shape[1] - 1)
        iz = np.clip((z / RES).astype(int), 0, self.front.shape[0] - 1)
        v = self.front[iz, ix]
        out = (x < self.X0) | (x > -self.X0) | (z < 0) | (z > self.H)
        return np.where(out, 0.0, v)

    def side_profile(self, y):
        """top / bottom z of the side silhouette at world y (outermost)"""
        iy = int(np.clip((y - self.Y0) / RES, 0, self.side.shape[1] - 1))
        col = self.side[:, iy] >= 0.5
        if not col.any():
            return None
        zs = np.nonzero(col)[0]
        return zs.min() * RES, zs.max() * RES

    def intervals(self, arr_row, origin):
        r = arr_row >= 0.5
        d = np.diff(np.concatenate([[0], r.astype(int), [0]]))
        s = np.nonzero(d == 1)[0]; e = np.nonzero(d == -1)[0]
        return [(origin + a * RES, origin + b * RES) for a, b in zip(s, e)]

    def side_intervals(self, z):
        return self.intervals(self.side[int(z / RES)], self.Y0)

    def front_intervals(self, z):
        return self.intervals(self.front[int(z / RES)], self.X0)


def edt2d(mask, res):
    """signed euclidean distance (m) of a 2D bool mask, negative inside. Separable exact EDT
    (brute-force 1D lower envelope, done in chunks)."""
    def dt_sq(f):
        # f: (n_rows, n) squared-distance seeds, returns 1D transformed along axis 1
        n = f.shape[1]
        idx = np.arange(n, dtype=np.float32)
        out = np.empty_like(f)
        d2 = (idx[:, None] - idx[None, :]) ** 2   # n x n
        for i0 in range(0, f.shape[0], 64):
            blk = f[i0:i0 + 64]
            out[i0:i0 + 64] = (blk[:, None, :] + d2[None]).min(axis=2)
        return out

    def edt(m):
        big = 1e8
        f = np.where(m, 0.0, big).astype(np.float32)
        g = dt_sq(f)                 # along x
        g = dt_sq(g.T.copy()).T      # along y
        return np.sqrt(g)

    inside = edt(~mask)   # distance to outside for inside pixels
    outside = edt(mask)
    return (outside - inside) * res
