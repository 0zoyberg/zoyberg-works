"""Shape of the low cat's head, millimetres in the table, metres in the code. Head space: the face looks along -Y, the crown is +Z, X is the cat's left or right (mirror image)."""
import math, os
import numpy as np
from paw import smin, capsule, ellipsoid, V, step, unit
M = .001
EYE_C, EYE_R = np.array((22.0, -25.8, 3.0), np.float32) * M, 13.4 * M          # ball; one eye width between the inner corners
EYE_YAW, EYE_PITCH, SLANT = math.radians(13), math.radians(2), math.radians(13)   # the axis looks a little outwards; the inner corner sits lower
OPEN_W, OPEN_H = 11.0 * M, 7.7 * M                                                # half width and half height of the opening
EAR_B, EAR_LEN, EAR_W = np.array((30.0, 6.0, 31.0), np.float32) * M, 51.0 * M, 20.5 * M
def _eye_axes():
    d = np.array((math.sin(EYE_YAW) * math.cos(EYE_PITCH), -math.cos(EYE_YAW) * math.cos(EYE_PITCH), math.sin(EYE_PITCH))); r = unit(np.cross((0, 0, 1.0), -d)); r = r if r[0] > 0 else -r; u = np.cross(r, d); u = u if u[2] > 0 else -u
    c, s = math.cos(SLANT), math.sin(SLANT); return (r * c + u * s).astype(np.float32), (u * c - r * s).astype(np.float32), d.astype(np.float32)      # outwards (rising), up, out of the head
EX, EU, ED = _eye_axes()
def eye_uv(X):
    """X is mirrored to the +x side. Position in the eye's own frame: along the opening, up, forward"""
    q = X - EYE_C; return q @ EX, q @ EU, q @ ED
def lid_edges(u):
    """height of the upper and lower rim of the open eye above the line between the corners"""
    t = np.clip(u / OPEN_W, -1, 1); up = OPEN_H * 1.10 * np.maximum(1 - np.abs(t + .06 * (1 - t * t)) ** 2.3, 0) ** .86; lo = -OPEN_H * .86 * np.maximum(1 - np.abs(t - .10 * (1 - t * t)) ** 2.1, 0) ** .95; return up, lo
def almond(X):
    """below 0 inside the opening, about in metres"""
    u, v, w = eye_uv(X); up, lo = lid_edges(u); d = np.maximum(v - up, lo - v); return np.maximum(d * .8, np.abs(u) - OPEN_W * 1.0), w
def ear_axes():
    a = unit(np.array((.34, .10, .94))); s = np.array((.93, .22, -.30)); s = unit(s - (s @ a) * a); n = np.cross(s, a); n = n if n[1] < 0 else -n      # up the ear, across, out of the opening (forward and a little outwards)
    return a.astype(np.float32), s.astype(np.float32), n.astype(np.float32)
EA, ES, EN = ear_axes()
def ear_uv(X): q = X - EAR_B; return q @ EA, q @ ES, q @ EN
def ear_half(t): return EAR_W * np.maximum(1 - np.clip(t, 0, 1) ** 1.75, 0) ** .66 * (1 - .30 * step(.08, -.25, t)) + .0003
def ear_d(X):
    """a thin cup, open to the front, with a rounded tip"""
    a, s, n = ear_uv(X); t = a / EAR_LEN; w = ear_half(np.clip(t, -.25, 1)); dp = .56 * w + .0012; e = np.sqrt((s / w) ** 2 + ((n - .10 * w) / dp) ** 2); sc = np.minimum(w, dp) ; shell = np.abs((e - 1) * sc) - (.00070 + .0007 * step(.40, .0, t))
    d = np.maximum(shell, n - .30 * w); return np.maximum(np.maximum(d, a - EAR_LEN), -a - .012)
def mouth_d(P):
    """the line of the mouth and the groove under the nose: an upside-down Y"""
    x = np.abs(P[:, 0]); mouth = np.maximum(np.sqrt((P[:, 1] + .053) ** 2 * .12 + (P[:, 2] - (-.0300 - .0040 * np.clip(x / .016, 0, 1.25) * (1.6 - np.clip(x / .016, 0, 1.25)) + .0040 * np.exp(-(x / .004) ** 2))) ** 2) - .0009, x - .0200)
    return mouth, np.sqrt(P[:, 0] ** 2 + (P[:, 1] + .0535) ** 2 * .25 + np.maximum(np.abs(P[:, 2] + .0225) - .0048, 0) ** 2) - .0010
def head_d(P, ears=True, eyes=True):
    X = np.stack([np.abs(P[:, 0]), P[:, 1], P[:, 2]], 1)
    d = ellipsoid(P, V(0, 9, 8), V(43.5, 47, 37))                                                       # skull
    d = smin(d, ellipsoid(X, V(24.6, -5, -13.5), V(22, 25, 23.5)), .012)                                       # broad cheeks
    d = smin(d, ellipsoid(X, V(19, -22, 13), V(16, 13, 11)), .010)                                         # brow above the eye, no crease
    d = smin(d, capsule(P, V(0, -26, 16), V(0, -44, -5), .0125, .0078), .010); d = smin(d, capsule(P, V(0, -44, -5), V(0, -52, -12), .0078, .0062), .004)      # straight bridge after a slight stop
    d = smin(d, ellipsoid(P, V(0, -29, -22), V(23, 20, 18)), .012)                                         # short muzzle
    d = smin(d, ellipsoid(X, V(9.4, -42.8, -20.4), V(11.2, 11.6, 9.6)), .0030)                              # two round whisker pads, a groove between them
    d = smin(d, ellipsoid(P, V(0, -34.5, -32.5), V(12.5, 12.5, 11.2)), .0050)                                      # small chin
    d = smin(d, capsule(P, V(0, 24, -14), V(0, 60, -62), .034, .036), .024)                               # neck, away down and back
    mouth, groove = mouth_d(P); d = -smin(-d, mouth, .0015); d = -smin(-d, groove, .0015)
    if eyes:
        a, w = almond(X); ball = np.linalg.norm(X - EYE_C, axis=1); lid = ball - (EYE_R + .0011)
        d = smin(d, lid, .0060)                                 # the lids follow the ball
        d = np.maximum(d, -np.maximum(a - .0002, -w)); d = np.maximum(d, -(ball - EYE_R - .00015))
    if ears:
        a, s, n = ear_uv(X); t = a / EAR_LEN; w = ear_half(np.clip(t, -.25, 1)); d = smin(d, ear_d(X), .0060)
        cup = np.sqrt((s / (w * .74)) ** 2 + ((n - .30 * w) / (.62 * w)) ** 2 + np.maximum((.06 - t) * 6, 0) ** 2) - 1; d = -smin(-d, cup * .008, .004)      # the cup runs a little into the head
    return d
NOSE = V(0, -58.3, -11.6)
def nose_d(P):
    """nose leather: a small rounded triangle 12 mm wide with two nostrils"""
    x, y, z = P[:, 0], P[:, 1] - NOSE[1], P[:, 2] - NOSE[2]; ax = np.abs(x); w = np.interp(z, V(-6.0, -4.2, -1.0, 2.2, 3.6), V(1.2, 2.2, 5.4, 6.0, 4.6)).astype(np.float32)
    tri = np.maximum(ax - w, np.abs(z + .0008) - .0045); body = np.sqrt((x / 1.35) ** 2 + (y - .0046) ** 2 + ((z + .001) / 1.1) ** 2) - .0054; d = -smin(-tri, -body, .0016)
    nos = np.sqrt(((ax - .0031) * .8 - (z + .0016) * .4) ** 2 + ((z + .0016) * .9 + (ax - .0031) * .35) ** 2 * 1.6 + np.maximum(y + .0010, 0) ** 2 * .1) - .00115; cut = np.sqrt((ax - .0055) ** 2 + (y - .0015) ** 2 + (z + .0030) ** 2) - .0014
    d = -smin(-d, nos, .0006); d = -smin(-d, cut, .0008); return -smin(-d, np.sqrt(x * x + (y + .0006) ** 2 * .6 + np.maximum(np.abs(z + .0035) - .003, 0) ** 2) - .0004, .0006)

def grid(fn, lo, hi, h, K=4):
    """distance field -> quads. A coarse pass finds the skin, the fine pass works only there"""
    import openvdb as vdb
    lo, hi = np.array(lo, np.float32), np.array(hi, np.float32); nc = np.ceil((hi - lo) / (h * K)).astype(int) + 1; n = (nc - 1) * K + 1; ax = [lo[i] + h * K * np.arange(nc[i], dtype=np.float32) for i in range(3)]
    C = fn(np.stack(np.meshgrid(*ax, indexing="ij"), -1).reshape(-1, 3).astype(np.float32)).reshape(nc); vol = np.clip(np.repeat(np.repeat(np.repeat(C, K, 0), K, 1), K, 2)[:n[0], :n[1], :n[2]], -.01, .01).astype(np.float32); idx = np.argwhere(np.abs(vol) < h * K * 2.0)
    for a in range(0, len(idx), 400000): i = idx[a:a + 400000]; vol[i[:, 0], i[:, 1], i[:, 2]] = fn(lo + h * i.astype(np.float32))
    g = vdb.FloatGrid(.01); g.copyFromArray(vol); g.transform = vdb.createLinearTransform(h); p, q = g.convertToQuads(isovalue=0.0); return p.astype(np.float32) + lo, q[:, ::-1].astype(np.int32)
def cached(name, fn, lo, hi, h, src):
    import hashlib, setup
    key = hashlib.md5((src + str((lo, hi, h))).encode()).hexdigest()[:12]; f = os.path.join(setup.ROOT, "out", "cache", f"{name}_{key}.npz")
    if os.path.exists(f): z = np.load(f); return z["p"], z["q"]
    p, q = grid(fn, lo, hi, h); np.savez(f, p=p, q=q); return p, q
