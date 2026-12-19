"""Tiny numpy "clay" toolkit: signed-distance primitives, smooth unions, a surface-nets
voxel remesher and a few mesh helpers. Everything the sculpture is made of goes through here."""
import numpy as np

F32 = np.float32


def rot_x(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def rot_y(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def rot_z(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def frame_from_axis(d, up=(0, 0, 1)):
    """3x3 with columns (side, d, up') : local Y along d"""
    d = np.asarray(d, float); d = d / np.linalg.norm(d)
    u = np.asarray(up, float)
    s = np.cross(d, u)
    if np.linalg.norm(s) < 1e-6: s = np.cross(d, (1, 0, 0))
    s /= np.linalg.norm(s); u2 = np.cross(s, d)
    return np.stack([s, d, u2], 1)


# ----------------------------------------------------------------------------- primitives
class Sph:
    def __init__(s, c, r): s.c = np.asarray(c, float); s.r = float(r)
    def bbox(s): return s.c - s.r, s.c + s.r
    def dist(s, X, Y, Z):
        return np.sqrt((X - s.c[0]) ** 2 + (Y - s.c[1]) ** 2 + (Z - s.c[2]) ** 2) - s.r


class Ell:
    """ellipsoid, radii along the columns of rot"""
    def __init__(s, c, r, rot=None):
        s.c = np.asarray(c, float); s.r = np.asarray(r, float)
        s.R = np.eye(3) if rot is None else np.asarray(rot, float)
    def bbox(s):
        e = np.sqrt(((s.R * s.r[None, :]) ** 2).sum(1))
        return s.c - e, s.c + e
    def dist(s, X, Y, Z):
        dx, dy, dz = X - s.c[0], Y - s.c[1], Z - s.c[2]
        R = s.R.astype(F32)
        k0 = 0; k1 = 0
        for i in range(3):
            q = dx * R[0, i] + dy * R[1, i] + dz * R[2, i]
            q = q / F32(s.r[i]); k0 = k0 + q * q; k1 = k1 + (q / F32(s.r[i])) ** 2
        k0 = np.sqrt(k0); k1 = np.sqrt(k1)
        return np.where(k1 > 1e-9, k0 * (k0 - 1) / np.maximum(k1, 1e-9), -s.r.min()).astype(F32)


class Cone:
    """capsule with linearly varying radius; optional flattening: sx squashes the section along 'flat' axis"""
    def __init__(s, a, b, ra, rb=None, flat=None, sx=1.0):
        s.a = np.asarray(a, float); s.b = np.asarray(b, float); s.ra = float(ra); s.rb = float(ra if rb is None else rb)
        s.flat = None if flat is None else np.asarray(flat, float) / np.linalg.norm(flat); s.sx = sx
    def bbox(s):
        r = max(s.ra, s.rb) * max(1.0, s.sx)
        return np.minimum(s.a, s.b) - r, np.maximum(s.a, s.b) + r
    def dist(s, X, Y, Z):
        ba = s.b - s.a; l2 = max(float(ba @ ba), 1e-12)
        px, py, pz = X - s.a[0], Y - s.a[1], Z - s.a[2]
        t = np.clip((px * ba[0] + py * ba[1] + pz * ba[2]) / l2, 0, 1)
        qx, qy, qz = px - t * ba[0], py - t * ba[1], pz - t * ba[2]
        if s.flat is not None:
            f = s.flat; along = qx * f[0] + qy * f[1] + qz * f[2]
            k = (1.0 / s.sx - 1.0)
            qx, qy, qz = qx + along * k * f[0], qy + along * k * f[1], qz + along * k * f[2]
        return (np.sqrt(qx * qx + qy * qy + qz * qz) - (s.ra + t * (s.rb - s.ra))).astype(F32)


def chain(pts, radii, **kw):
    pts = [np.asarray(p, float) for p in pts]
    if np.isscalar(radii): radii = [radii] * len(pts)
    return [Cone(pts[i], pts[i + 1], radii[i], radii[i + 1], **kw) for i in range(len(pts) - 1)]


class Loft:
    """body of super-elliptic sections stacked along Y.
    stations: rows (y, z_top, z_bot, half_width, zc_frac, power)"""
    def __init__(s, st, x0=0.0):
        s.st = np.asarray(st, float); s.x0 = x0
    def bbox(s):
        st = s.st; w = st[:, 3].max()
        return np.array([s.x0 - w, st[0, 0], st[:, 2].min()]), np.array([s.x0 + w, st[-1, 0], st[:, 1].max()])
    def dist(s, X, Y, Z):
        st = s.st; y = Y.ravel()
        f = lambda c: np.interp(y, st[:, 0], st[:, c]).astype(F32).reshape(Y.shape)
        zt, zb, w, fr, pw = f(1), f(2), f(3), f(4), f(5)
        zc = zb + (zt - zb) * fr
        dz = Z - zc
        hz = np.where(dz > 0, zt - zc, zc - zb)
        hz = np.maximum(hz, 1e-4); w = np.maximum(w, 1e-4)
        rho = (np.abs((X - s.x0) / w) ** pw + np.abs(dz / hz) ** pw) ** (1.0 / pw)
        d = (rho - 1) * np.minimum(w, hz)
        dy = np.maximum(st[0, 0] - Y, Y - st[-1, 0])
        return np.maximum(d, dy).astype(F32)


class Mirror:
    """prim + its mirror image across x=0"""
    def __init__(s, p): s.p = p
    def bbox(s):
        lo, hi = s.p.bbox(); m = max(abs(lo[0]), abs(hi[0]))
        return np.array([-m, lo[1], lo[2]]), np.array([m, hi[1], hi[2]])
    def dist(s, X, Y, Z): return s.p.dist(np.abs(X), Y, Z)


def mirror_prim(p):
    """mirrored copy of a primitive (x -> -x)"""
    S = np.diag([-1.0, 1, 1])
    if isinstance(p, Sph): return Sph(p.c * [-1, 1, 1], p.r)
    if isinstance(p, Ell): return Ell(p.c * [-1, 1, 1], p.r, S @ p.R)
    if isinstance(p, Cone): return Cone(p.a * [-1, 1, 1], p.b * [-1, 1, 1], p.ra, p.rb, None if p.flat is None else p.flat * [-1, 1, 1], p.sx)
    raise TypeError(p)


# ----------------------------------------------------------------------------- field
def make_axis(lo, hi, h, fine=None):
    """grid coordinates; fine=(a, b, hf) uses spacing hf inside [a,b], easing back to h over 5 cm"""
    if fine is None: return lo + np.arange(int(np.ceil((hi - lo) / h)) + 1) * h
    a, b, hf = fine; xs = [lo]
    while xs[-1] < hi:
        x = xs[-1]; t = min(max(a - x, x - b, 0.0) / 0.05, 1.0)
        xs.append(x + hf + (h - hf) * t * t * (3 - 2 * t))
    return np.array(xs)


class Field:
    def __init__(s, lo, hi, h, fine=(None, None, None)):
        s.lo = np.asarray(lo, float); s.h = float(h)
        s.ax = [make_axis(float(lo[i]), float(hi[i]), h, fine[i]).astype(F32) for i in range(3)]
        s.n = np.array([len(a) for a in s.ax])
        s.f = np.full(tuple(s.n), 1e3, F32)

    @classmethod
    def around(cls, prims, h, pad=None):
        los, his = zip(*[p.bbox() for p in prims])
        pad = 3 * h if pad is None else pad
        return cls(np.min(los, 0) - pad, np.max(his, 0) + pad, h)

    def _reg(s, p, pad):
        lo, hi = p.bbox()
        i0 = np.array([max(0, np.searchsorted(s.ax[i], lo[i] - pad) - 1) for i in range(3)])
        i1 = np.array([min(s.n[i], np.searchsorted(s.ax[i], hi[i] + pad) + 1) for i in range(3)])
        if (i1 <= i0).any(): return None
        sl = tuple(slice(a, b) for a, b in zip(i0, i1))
        X = s.ax[0][sl[0]][:, None, None]; Y = s.ax[1][sl[1]][None, :, None]; Z = s.ax[2][sl[2]][None, None, :]
        return sl, X, Y, Z

    def add(s, p, k=0.0):
        if isinstance(p, (list, tuple)):
            for q in p: s.add(q, k)
            return s
        r = s._reg(p, k + 2 * s.h)
        if r is None: return s
        sl, X, Y, Z = r
        d = np.broadcast_to(p.dist(X, Y, Z), s.f[sl].shape); a = s.f[sl]
        if k <= 0: s.f[sl] = np.minimum(a, d)
        else:
            hh = np.clip(0.5 + 0.5 * (d - a) / k, 0, 1)
            s.f[sl] = d * (1 - hh) + a * hh - k * hh * (1 - hh)
        return s

    def cut(s, p, k=0.0):
        if isinstance(p, (list, tuple)):
            for q in p: s.cut(q, k)
            return s
        r = s._reg(p, k + 2 * s.h)
        if r is None: return s
        sl, X, Y, Z = r
        d = -np.broadcast_to(p.dist(X, Y, Z), s.f[sl].shape); a = s.f[sl]
        if k <= 0: s.f[sl] = np.maximum(a, d)
        else:
            hh = np.clip(0.5 - 0.5 * (d - a) / k, 0, 1)
            s.f[sl] = d * (1 - hh) + a * hh + k * hh * (1 - hh)
        return s

    def sample(s, P):
        """trilinear sample of the field at points P (N,3)"""
        g = (np.asarray(P, float) - s.lo) / s.h
        g = np.clip(g, 0, s.n - 1.001); i = np.floor(g).astype(int); t = (g - i).astype(F32)
        f = s.f; out = 0
        for dx in (0, 1):
            for dy in (0, 1):
                for dz in (0, 1):
                    w = (t[:, 0] if dx else 1 - t[:, 0]) * (t[:, 1] if dy else 1 - t[:, 1]) * (t[:, 2] if dz else 1 - t[:, 2])
                    out = out + w * f[i[:, 0] + dx, i[:, 1] + dy, i[:, 2] + dz]
        return out

    def mesh(s):
        vi, q = surface_nets(s.f)
        v = np.stack([np.interp(vi[:, i], np.arange(s.n[i]), s.ax[i]) for i in range(3)], 1)
        return v.astype(F32), q


def surface_nets(f):
    """voxel remesh: one vertex per sign-changing cell, one quad per sign-changing grid edge (index space)"""
    ins = f < 0
    cnt = np.zeros(tuple(np.array(f.shape) - 1), np.uint8)
    offs = [(dx, dy, dz) for dz in (0, 1) for dy in (0, 1) for dx in (0, 1)]
    nx, ny, nz = f.shape
    for dx, dy, dz in offs:
        cnt += ins[dx:nx - 1 + dx, dy:ny - 1 + dy, dz:nz - 1 + dz]
    act = (cnt > 0) & (cnt < 8)
    ci, cj, ck = np.nonzero(act); n = len(ci)
    if n == 0: return np.zeros((0, 3), F32), np.zeros((0, 4), np.int32)
    vals = np.stack([f[ci + dx, cj + dy, ck + dz] for dx, dy, dz in offs], 1)
    off = np.array(offs, F32)
    acc = np.zeros((n, 3), F32); w = np.zeros(n, F32)
    for a in range(8):
        for b in range(a + 1, 8):
            if bin(a ^ b).count('1') != 1: continue
            va, vb = vals[:, a], vals[:, b]
            cr = (va < 0) != (vb < 0)
            t = np.where(cr, va / np.where(cr, va - vb, 1), 0)
            acc += cr[:, None] * (off[a][None] + t[:, None] * (off[b] - off[a])[None]); w += cr
    v = np.stack([ci, cj, ck], 1) + acc / w[:, None]
    idx = np.full(act.shape, -1, np.int32); idx[ci, cj, ck] = np.arange(n, dtype=np.int32)
    quads = []
    for ax in range(3):
        b, c = (ax + 1) % 3, (ax + 2) % 3
        sl0 = [slice(1, -1)] * 3; sl0[ax] = slice(0, -1)
        sl1 = [slice(1, -1)] * 3; sl1[ax] = slice(1, None)
        a0 = ins[tuple(sl0)]; cr = a0 != ins[tuple(sl1)]
        e = list(np.nonzero(cr)); flip = a0[tuple(e)]
        e[b] += 1; e[c] += 1
        def cell(db, dc):
            q = [e[0], e[1], e[2]]; q[b] = q[b] + db; q[c] = q[c] + dc
            return idx[q[0], q[1], q[2]]
        q = np.stack([cell(-1, -1), cell(0, -1), cell(0, 0), cell(-1, 0)], 1)
        q[flip] = q[flip][:, ::-1]
        quads.append(q)
    q = np.concatenate(quads, 0)
    q = q[(q >= 0).all(1)]
    return v.astype(F32), q[:, ::-1].copy()


# ----------------------------------------------------------------------------- mesh helpers
def mirror_mesh(v, q):
    return v * np.array([-1, 1, 1], F32), q[:, ::-1].copy()


def join_meshes(parts):
    vs, qs, o = [], [], 0
    for v, q in parts:
        vs.append(v); qs.append(q + o); o += len(v)
    return np.concatenate(vs, 0), np.concatenate(qs, 0)


def quad_edges(q):
    e = np.concatenate([q[:, [0, 1]], q[:, [1, 2]], q[:, [2, 3]], q[:, [3, 0]]], 0)
    e.sort(1)
    return np.unique(e, axis=0)


def vertex_normals(v, q):
    a, b, c, d = v[q[:, 0]], v[q[:, 1]], v[q[:, 2]], v[q[:, 3]]
    fn = np.cross(c - a, d - b)
    n = np.zeros_like(v)
    for i in range(4):
        for ax in range(3):
            n[:, ax] += np.bincount(q[:, i], fn[:, ax], len(v)).astype(F32)
    l = np.linalg.norm(n, axis=1, keepdims=True)
    return n / np.maximum(l, 1e-12)


class Lap:
    """neighbour averaging on a fixed edge list"""
    def __init__(s, nv, edges):
        s.nv = nv; s.i = np.concatenate([edges[:, 0], edges[:, 1]]); s.j = np.concatenate([edges[:, 1], edges[:, 0]])
        s.deg = np.maximum(np.bincount(s.i, minlength=nv), 1).astype(F32)
    def avg(s, x):
        if x.ndim == 1: return (np.bincount(s.i, x[s.j], s.nv) / s.deg).astype(F32)
        return np.stack([np.bincount(s.i, x[s.j, c], s.nv) / s.deg for c in range(x.shape[1])], 1).astype(F32)
    def smooth(s, x, it=1, lam=0.5, w=None):
        for _ in range(it):
            a = s.avg(x); l = lam if w is None else (lam * w if x.ndim == 1 else lam * w[:, None])
            x = x + l * (a - x)
        return x


def signed_volume(v, q):
    a, b, c, d = v[q[:, 0]].astype(float), v[q[:, 1]].astype(float), v[q[:, 2]].astype(float), v[q[:, 3]].astype(float)
    return (np.einsum('ij,ij->i', a, np.cross(b, c)).sum() + np.einsum('ij,ij->i', a, np.cross(c, d)).sum()) / 6


def vnoise(P, scale, seed=0):
    """cheap smooth value noise in [-1,1] at points P (N,3)"""
    rng = np.random.default_rng(seed)
    T = rng.random((32, 32, 32)).astype(F32) * 2 - 1
    g = np.asarray(P, F32) * scale + 100.0
    i = np.floor(g).astype(int); t = g - i; t = t * t * (3 - 2 * t)
    out = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (t[:, 0] if dx else 1 - t[:, 0]) * (t[:, 1] if dy else 1 - t[:, 1]) * (t[:, 2] if dz else 1 - t[:, 2])
                out = out + w * T[(i[:, 0] + dx) % 32, (i[:, 1] + dy) % 32, (i[:, 2] + dz) % 32]
    return out
