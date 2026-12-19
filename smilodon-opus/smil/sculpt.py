# sculpt.py - programmatic sculpting on the single body mesh:
#   detail pass (anatomy dabs + sculpting-stick marks), fur combing strokes along a hair-flow map,
#   paint masks. Every stroke is a real displacement stamp on the vertices.
import numpy as np


class HashGrid:
    def __init__(self, P, h=0.03):
        self.h = h
        self.lo = P.min(0) - 1e-4
        ijk = np.floor((P - self.lo) / h).astype(np.int64)
        self.dims = ijk.max(0) + 1
        key = ijk[:, 0] + self.dims[0] * (ijk[:, 1] + self.dims[1] * ijk[:, 2])
        self.order = np.argsort(key, kind='stable')
        self.skey = key[self.order]

    def query(self, lo, hi):
        a = np.clip(np.floor((lo - self.lo) / self.h).astype(int), 0, self.dims - 1)
        b = np.clip(np.floor((hi - self.lo) / self.h).astype(int), 0, self.dims - 1)
        out = []
        for k in range(a[2], b[2] + 1):
            for j in range(a[1], b[1] + 1):
                base = self.dims[0] * (j + self.dims[1] * k)
                s = np.searchsorted(self.skey, base + a[0], 'left')
                e = np.searchsorted(self.skey, base + b[0], 'right')
                if e > s:
                    out.append(self.order[s:e])
        if not out:
            return np.zeros(0, np.int64)
        return np.concatenate(out) if len(out) > 1 else out[0]


def normalize(v):
    return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-12)


def tangentize(d, N):
    d = d - N * np.sum(d * N, axis=1, keepdims=True)
    return normalize(d)


# ------------------------------------------------------------------ hair-flow map
def hair_flow(P, N, L):
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    d = np.zeros_like(P)
    d[:] = (0.0, 1.0, -0.22)                                  # body: backwards, slightly down
    legs = z < 0.44
    d[legs] = (0.0, 0.12, -1.0)                               # down the legs
    neck_side = (y > -0.45) & (y < -0.22) & (z > 0.55)
    d[neck_side] = (0.0, 0.55, -0.7)
    throat = (y > -0.62) & (y < -0.20) & (z < 0.80) & (N[:, 2] < 0.2)
    d[throat] = (0.0, 0.25, -1.0)                             # long throat ruff hangs down
    head = y < -0.45
    d[head] = (0.0, 1.0, 0.15)                                # over the cranium, backwards
    cheeks = head & (np.abs(x) > 0.06) & (z < 0.93)
    d[cheeks] = np.stack([np.sign(x[cheeks]) * 0.8, np.full(cheeks.sum(), 0.5), np.full(cheeks.sum(), -0.6)], 1)
    muzzle = y < -0.68
    d[muzzle] = (0.0, -1.0, -0.35)                            # forward on the muzzle
    belly = (z < 0.52) & (N[:, 2] < -0.35) & (y > -0.25)
    d[belly] = (0.0, 0.7, -0.3)
    tail = (y > 0.74) & (z > 0.5)
    d[tail] = (0.0, 0.45, -1.0)
    d = normalize(d)
    # whorls at the shoulders: swirl around a centre on each side
    for s in (1, -1):
        c = np.array([s * 0.205, -0.16, 0.64])
        r = P - c
        w = np.exp(-np.sum(r * r, 1) / (0.075 ** 2))
        sw = normalize(np.cross(N, r)) * s
        d = normalize(d * (1 - w[:, None]) + sw * w[:, None])
    return tangentize(d, N)


def fur_region(P, N):
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    reg = np.zeros(len(P), np.int8)                           # 0 back/flanks
    reg[z < 0.42] = 1                                         # 1 legs
    reg[(y < -0.43) & (z > 0.66)] = 2                         # 2 head & ears
    throat = (y > -0.55) & (y < -0.20) & (z < 0.80) & (N[:, 2] < 0.15) & (z > 0.38)
    belly = (z < 0.56) & (z > 0.36) & (N[:, 2] < -0.35)
    tail = (y > 0.745) & (z > 0.52)
    cheek = (y > -0.60) & (y < -0.44) & (z < 0.885) & (z > 0.70) & (np.abs(x) > 0.065)
    reg[throat | belly | tail | cheek] = 3                    # 3 throat + cheek ruff, belly, tail
    return reg


# ------------------------------------------------------------------ stroke stamping
def stamp_strokes(P, N, grid, centers_idx, dirs, length, width, depth, S, raised_frac=0.15, rng=None, max_off=0.012):
    """each stroke: a groove along `dir` with raised clay ridges at its sides (sculpting stick),
    a fraction are raised strands instead. Accumulates the scalar normal displacement into S."""
    n = len(centers_idx)
    L = np.broadcast_to(length, n); Wd = np.broadcast_to(width, n); D = np.broadcast_to(depth, n)
    sgn = np.where(rng.random(n) < raised_frac, -0.8, 1.0) if rng is not None else np.ones(n)
    for k in range(n):
        vi = centers_idx[k]; c = P[vi]; nn = N[vi]; t = dirs[k]
        R = 0.5 * L[k] + Wd[k]
        cand = grid.query(c - R, c + R)
        if len(cand) == 0:
            continue
        d = P[cand] - c
        u = (d @ t) / (0.5 * L[k])
        b = np.cross(nn, t)
        v = (d @ b) / (0.5 * Wd[k])
        h = d @ nn
        m = (np.abs(u) < 1.0) & (np.abs(v) < 1.7) & (np.abs(h) < max_off)
        if not m.any():
            continue
        u = u[m]; v = v[m]
        taper = (1.0 - u * u) * (1.0 - 0.35 * (u > 0) * u)     # stick enters deep, lifts out
        prof = -np.exp(-(v / 0.55) ** 2) + 0.42 * np.exp(-((np.abs(v) - 1.05) / 0.32) ** 2)
        S[cand[m]] += sgn[k] * D[k] * taper * prof
    return S


def gauss(P, c, r, amp, S, mask=None):
    d2 = np.sum((P - c) ** 2, 1)
    w = amp * np.exp(-d2 / (r * r))
    if mask is not None:
        w = w * mask
    S += w
    return S


def onsurf(P, c):
    """nearest surface point of the head to c (stamps and paint dots are placed on the skin)"""
    c = np.asarray(c, float)
    near = np.nonzero(np.abs(P[:, 1] - c[1]) < 0.04)[0]
    return P[near[np.argmin(np.linalg.norm(P[near] - c, axis=1))]] if len(near) else c


def groove(P, pts, width, depth, S, mask=None):
    pts = np.asarray(pts, float)
    dmin = np.full(len(P), 1e9)
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]; ab = b - a; L2 = ab @ ab
        t = np.clip(((P - a) @ ab) / L2, 0, 1)
        q = a + t[:, None] * ab
        dmin = np.minimum(dmin, np.linalg.norm(P - q, axis=1))
    w = -depth * np.exp(-(dmin / width) ** 2)
    if mask is not None:
        w = w * mask
    S += w
    return S, dmin


def nearest_surface(P, q, mask=None):
    d = np.sum((P - q) ** 2, 1)
    if mask is not None:
        d = np.where(mask, d, 1e9)
    i = int(np.argmin(d))
    return P[i], i


# ------------------------------------------------------------------ detail pass (04)
def detail_pass(P, N, L, rng, grid):
    S = np.zeros(len(P))
    strokes = 0
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    # eyes: sockets, lids, eyeballs
    eyes = []
    for s in (1, -1):
        e0, _ = nearest_surface(P, np.array([s * 0.066, -0.652, 0.930]), (y < -0.60) & (s * x > 0.03) & (N[:, 1] < -0.20))
        eyes.append(e0)
        r = np.linalg.norm((P - e0) * [1.0, 1.0, 1.45], axis=1)   # almond: wider than tall
        S += -0.0095 * np.exp(-(r / 0.022) ** 2)              # socket
        S += 0.0030 * np.exp(-((r - 0.026) / 0.0045) ** 2)     # lid ring
        S += 0.0055 * np.exp(-(r / 0.0130) ** 2)               # eyeball
        S += 0.0062 * np.exp(-np.sum((P - (e0 + [s * 0.004, 0.000, 0.024])) ** 2, 1) / 0.018 ** 2)   # brow ridge
        S += 0.0060 * np.exp(-np.sum((P - (e0 + [s * 0.040, 0.050, -0.040])) ** 2, 1) / 0.032 ** 2)   # zygomatic cheek
        strokes += 24
    L['eyes'] = eyes
    # nose pad, nostrils, philtrum
    front = (np.abs(x) < 0.012) & (np.abs(z - 0.83) < 0.02)
    nose, _ = nearest_surface(P, np.array([0, -0.80, 0.832]), front)
    L['nose'] = nose
    S = gauss(P, nose + [0, 0, 0.004], 0.019, 0.004, S)
    for s in (1, -1):
        S = gauss(P, nose + [s * 0.011, 0.002, -0.006], 0.0055, -0.0045, S)
    S, _ = groove(P, [nose + [0, 0.002, -0.012], nose + [0, 0.006, -0.032]], 0.0028, 0.0035, S)
    # whisker pads either side of the philtrum and a nasal bridge running up between the eyes
    for s_ in (1, -1):
        S = gauss(P, nose + [s_ * 0.030, 0.022, -0.020], 0.022, 0.0065, S)
    for k in range(6):
        u = k / 5.0
        S = gauss(P, nose + [0, 0.012 + 0.085 * u, 0.020 + 0.080 * u], 0.016, 0.0022, S)
    strokes += 22
    # mouth line + upper lips (flews) draping over the sabres
    mouth = []
    for s in (1, -1):
        pts = []
        for (yy, zz, xx) in ((-0.768, 0.792, 0.004), (-0.752, 0.788, 0.030), (-0.725, 0.780, 0.058), (-0.690, 0.772, 0.078), (-0.650, 0.768, 0.090), (-0.615, 0.772, 0.094)):
            p, _ = nearest_surface(P, np.array([s * xx, yy, zz]), (y < -0.55) & (s * x > -0.002))
            pts.append(p)
        S, dm = groove(P, pts, 0.0035, 0.0055, S)
        mouth.append((pts, dm))
        for p in pts[1:-1]:
            S = gauss(P, p + [0, 0, 0.012], 0.013, 0.0035, S)   # flews above the lip line
        strokes += 18
        if 'sabre_root' in L:
            S = gauss(P, L['sabre_root'][s] + [s * 0.006, -0.004, 0.004], 0.012, 0.004, S)
    L['mouth'] = mouth
    # ears: hollow the inner cup (front-facing side)
    for s in (1, -1):
        ec = np.array([s * 0.098, -0.472, 1.040])
        r = np.linalg.norm(P - ec, axis=1)
        facing = np.clip(-N[:, 1] * 1.6 - 0.2, 0, 1)
        S += -0.010 * np.exp(-(r / 0.027) ** 2) * facing * (z > 1.0)
        S += 0.0025 * np.exp(-((r - 0.042) / 0.007) ** 2) * (z > 1.0)   # rim
        strokes += 12
    # face: upper-lid crease, forehead furrow, stop, lower-lid fold, muzzle sides and drooping upper lips
    for s, e0 in zip((1, -1), L['eyes']):
        crease = [e0 + [s * (0.016 * np.cos(a_) - 0.002), 0.004 - 0.004 * np.sin(a_), 0.012 + 0.008 * np.sin(a_)] for a_ in np.linspace(0.2, 2.9, 7)]
        S, _ = groove(P, crease, 0.0022, 0.0018, S)
        S = gauss(P, onsurf(P, e0 + [s * 0.006, 0.002, -0.020]), 0.012, 0.0028, S)               # lower lid / cheek pad
        S = gauss(P, onsurf(P, e0 + [-s * 0.030, -0.040, -0.035]), 0.020, 0.0040, S)             # side of the muzzle
        strokes += 16
    furrow = [L['nose'] + [0, 0.085 + 0.02 * k, 0.085 + 0.022 * k] for k in range(5)]
    S, _ = groove(P, furrow, 0.0035, 0.0022, S)
    S = gauss(P, L['nose'] + [0, 0.060, 0.062], 0.016, -0.0025, S)                       # the stop between the eyes
    for s in (1, -1):
        for k in range(5):                                                               # flews hanging over the jaw
            u = k / 4.0
            S = gauss(P, onsurf(P, L['nose'] + [s * (0.030 + 0.040 * u), 0.020 + 0.075 * u, -0.052 - 0.006 * u]), 0.016, 0.0040, S)
    strokes += 12
    # muscle masses under the skin
    for s in (1, -1):
        for c, r, a in (((0.20, -0.20, 0.64), 0.075, 0.0065), ((0.21, -0.11, 0.52), 0.06, 0.005),
                        ((0.15, -0.18, 0.30), 0.05, 0.0042), ((0.18, -0.24, 0.74), 0.06, 0.004),
                        ((0.21, 0.58, 0.55), 0.085, 0.0065), ((0.17, 0.69, 0.74), 0.07, 0.005),
                        ((0.17, 0.66, 0.30), 0.05, 0.0035), ((0.14, -0.40, 0.88), 0.07, 0.004),
                        ((0.12, -0.52, 0.80), 0.045, 0.0045), ((0.16, 0.15, 0.62), 0.12, 0.0025)):
            S = gauss(P, np.array([s * c[0], c[1], c[2]]), r, a, S)
            strokes += 30
    # skin folds: behind the elbows and on the neck
    for s in (1, -1):
        for k in range(3):
            yy = L['elbow_y'][s] + 0.012 + k * 0.014
            pts = [np.array([s * 0.24, yy - 0.01, 0.47 - 0.01 * k]), np.array([s * 0.24, yy + 0.012, 0.40 - 0.01 * k])]
            S, _ = groove(P, pts, 0.004, 0.0028, S, (s * x > 0.1) & (z < 0.52) & (z > 0.33))
            strokes += 6
        for k in range(4):
            yy = -0.36 + k * 0.03
            pts = [np.array([s * 0.15, yy, 0.86]), np.array([s * 0.17, yy + 0.02, 0.72]), np.array([s * 0.12, yy + 0.04, 0.60])]
            S, _ = groove(P, pts, 0.005, 0.0024, S, (s * x > 0.05))
            strokes += 6
    # paws: toes separated by grooves, knuckles raised
    for leg, info in L['paws'].items():
        toe, mcp, width, sg = info
        fwd = toe - mcp; fwd[2] = 0; fwd /= np.linalg.norm(fwd) + 1e-9
        side = np.array([1.0, 0, 0])
        pm = (z < 0.075) & (np.abs(x - toe[0]) < width) & (np.abs(y - toe[1]) < 0.10)
        for k in (-1, 0, 1):
            o = side * k * width * 0.42
            S, _ = groove(P, [mcp + o + [0, 0, 0.03], toe + o + fwd * 0.02 + [0, 0, 0.01]], 0.0045, 0.006, S, pm)
            strokes += 8
        for k in (-1.5, -0.5, 0.5, 1.5):
            S = gauss(P, toe + side * k * width * 0.42 + [0, 0.004, 0.02], 0.016, 0.003, S, pm)
            strokes += 4
    # sculpting-stick marks over all the skin (short scrapes, loosely following the forms)
    n_marks = 17000
    idx = rng.integers(0, len(P), n_marks)
    dirs = tangentize(rng.normal(size=(n_marks, 3)), N[idx])
    stamp_strokes(P, N, grid, idx, dirs, rng.uniform(0.008, 0.018, n_marks), rng.uniform(0.0035, 0.006, n_marks),
                  rng.uniform(0.00018, 0.00035, n_marks), S, 0.0, rng)
    strokes += n_marks
    return S, strokes


# ------------------------------------------------------------------ fur pass (05)
FUR_SPEC = {  # region: (strokes, length, width, depth)
    0: (52000, 0.024, 0.0060, 0.00115),
    1: (34000, 0.016, 0.0050, 0.00095),
    2: (30000, 0.011, 0.0040, 0.00075),
    3: (24000, 0.032, 0.0066, 0.00135),
}


def fur_pass(P, N, flow, reg, rng, grid, region):
    S = np.zeros(len(P))
    cnt, ln, wd, dp = FUR_SPEC[region]
    cand = np.nonzero(reg == region)[0]
    if region == 3:
        # tail strands shorter
        pass
    idx = cand[rng.integers(0, len(cand), cnt)]
    jitter = rng.normal(scale=0.18, size=(cnt, 3))
    dirs = tangentize(flow[idx] + jitter, N[idx])
    stamp_strokes(P, N, grid, idx, dirs, ln * rng.uniform(0.7, 1.3, cnt), wd * rng.uniform(0.8, 1.2, cnt),
                  dp * rng.uniform(0.7, 1.3, cnt), S, 0.15, rng)
    return S, cnt


# ------------------------------------------------------------------ paint masks (06)
def fbm(P, scale, seed=0):
    rng = np.random.default_rng(seed)
    v = np.zeros(len(P))
    amp = 1.0
    for o in range(4):
        k = rng.normal(size=(6, 3)) * scale * (2 ** o)
        ph = rng.uniform(0, 6.28, 6)
        v += amp * np.mean(np.sin(P @ k.T + ph), axis=1)
        amp *= 0.5
    return v


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def paint_masks(P, N, L, bm, rng, grid):
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    n1 = fbm(P, 9.0, 1) * 0.5
    zb = np.interp(y, bm.ys, bm.zb)
    M = {}
    # cream underside, throat, chest front, muzzle, chin, inner legs, paws
    under = smoothstep(-0.30, -0.65, N[:, 2] + n1 * 0.35) * (z < zb + 0.10)
    throat = (smoothstep(-0.1, -0.6, N[:, 1] + n1 * 0.3) * (y > -0.62) * (y < -0.15) * (z < 0.86) * (z > 0.45) * smoothstep(0.10, 0.06, np.abs(x) + n1 * 0.02))
    muzzle = np.zeros(len(P))
    for sg in (1, -1):
        c = onsurf(P, L['nose'] + [sg * 0.024, 0.016, -0.020])
        d = np.sqrt((((P - c) / [0.036, 0.040, 0.030]) ** 2).sum(1))
        muzzle = np.maximum(muzzle, smoothstep(1.0, 0.6, d + n1 * 0.12))
    chin = (y < -0.52) * smoothstep(0.80, 0.755, z + n1 * 0.01)
    inner = (z < 0.40) * smoothstep(0.06, 0.02, np.abs(x) + n1 * 0.01)
    paws = smoothstep(0.06, 0.02, z + n1 * 0.01)
    cheek = smoothstep(-0.50, -0.56, y) * smoothstep(-0.72, -0.66, y) * smoothstep(0.90, 0.85, z + n1 * 0.02) * smoothstep(0.055, 0.075, np.abs(x))
    M['cream'] = np.clip(np.maximum.reduce([under, throat, muzzle, chin, inner * 0.4, paws * 0.25, cheek * 0.85]), 0, 1)
    # faint rosettes / spots on flanks and legs
    flank = ((np.abs(x) > 0.08) & (z > 0.06) & (y > -0.40) & (y < 0.78)).astype(float) * (1 - M['cream'])
    cand = np.nonzero(flank > 0.5)[0]
    centers = P[cand[rng.integers(0, len(cand), 520)]]
    rad = rng.uniform(0.011, 0.024, len(centers))
    spot = np.zeros(len(P))
    for c, r in zip(centers, rad):
        ids = grid.query(c - 1.6 * r, c + 1.6 * r)
        if len(ids) == 0:
            continue
        d = np.linalg.norm(P[ids] - c, axis=1) / r
        ring = np.exp(-((d - 0.75) / 0.28) ** 2) * 0.9 + np.exp(-(d / 0.35) ** 2) * 0.35
        spot[ids] = np.maximum(spot[ids], ring)
    # faint dorsal stripes, tiger-like, on the back and flanks
    stripes = smoothstep(0.55, 0.9, np.sin(y * 48 + fbm(P, 6.0, 4) * 2.2 + np.abs(x) * 9)) * (z > 0.62) * (y > -0.25) * (y < 0.72)
    M['spots'] = np.clip(np.maximum(spot * flank, stripes * 0.22 * (1 - M['cream'])), 0, 1)
    # dark ear backs and tail tip
    ears = (z > 0.99) & (np.abs(y + 0.468) < 0.055) & (np.abs(x) > 0.06)
    earback = smoothstep(-0.05, 0.35, N[:, 1]) * ears
    tailtip = smoothstep(0.835, 0.862, y + n1 * 0.004) * (z > 0.5)
    M['dark'] = np.clip(np.maximum(earback, tailtip), 0, 1)
    # nose pad + lips
    dn = P - L['nose'] - [0, 0, 0.006]
    M['nose'] = smoothstep(0.028, 0.019, np.sqrt((dn[:, 0] / (1.0 + 0.6 * np.clip(dn[:, 2] / 0.02, 0, 1))) ** 2 + dn[:, 1] ** 2 + dn[:, 2] ** 2))
    lips = np.zeros(len(P))
    for pts, dm in L['mouth']:
        lips = np.maximum(lips, smoothstep(0.0055, 0.0025, dm))
    M['lips'] = np.maximum(lips, np.clip(M['nose'] * (1 - M['nose']) * 4.0, 0, 1) * 0.75)   # dark rim of the nose leather
    # eyes: amber iris, dark pupil, dark eyeliner
    eye = np.zeros(len(P)); pupil = np.zeros(len(P)); liner = np.zeros(len(P))
    for e in L['eyes']:
        r = np.linalg.norm((P - e) * [1.0, 1.0, 1.40], axis=1)     # almond opening
        eye = np.maximum(eye, smoothstep(0.0160, 0.0140, r))
        pv = np.linalg.norm(P - e, axis=1)                           # big cats: round pupil
        pupil = np.maximum(pupil, smoothstep(0.0060, 0.0046, pv))
        liner = np.maximum(liner, smoothstep(0.0228, 0.0182, r) * (1 - smoothstep(0.0160, 0.0140, r)))
        # tear line from the inner corner down the side of the muzzle
        for k in range(8):
            u = k / 7.0
            c = e + np.array([-np.sign(e[0]) * (0.010 + 0.006 * u), -0.006 - 0.030 * u, -0.012 - 0.040 * u])
            liner = np.maximum(liner, 0.55 * smoothstep(0.0055, 0.0025, np.linalg.norm(P - c, axis=1)))
    M['eye'] = eye; M['pupil'] = pupil; M['lips'] = np.maximum(M['lips'], liner)
    # cat face markings: pale patches under and above the eye, dark whisker-spot rows on the pads,
    # small forehead spots, a dark line back from the outer eye corner, dark nostrils
    patch = np.zeros(len(P)); fdark = np.zeros(len(P)); fsp = np.zeros(len(P))
    for e in L['eyes']:
        sg = np.sign(e[0])
        for c, rr in ((onsurf(P, e + [sg * 0.004, -0.004, -0.022]), (0.022, 0.016, 0.009)), (onsurf(P, e + [-sg * 0.002, 0.002, 0.025]), (0.012, 0.016, 0.006))):
            d = np.sqrt((((P - c) / rr) ** 2).sum(1))
            patch = np.maximum(patch, smoothstep(1.0, 0.55, d + n1 * 0.15))
        for k in range(7):
            c = onsurf(P, e + [sg * (0.012 + 0.006 * k), 0.010 + 0.011 * k, -0.002 - 0.004 * k])
            fsp = np.maximum(fsp, 0.9 * smoothstep(0.0050, 0.0025, np.linalg.norm(P - c, axis=1)))
    nz = L['nose']
    for sg in (1, -1):
        for row in range(4):
            for col in range(5):
                c = onsurf(P, nz + [sg * (0.018 + 0.009 * col), 0.012 + 0.0085 * col, -0.014 - 0.0075 * row + 0.002 * col])
                fdark = np.maximum(fdark, smoothstep(0.0030, 0.0016, np.linalg.norm(P - c, axis=1)))
        M['lips'] = np.maximum(M['lips'], smoothstep(0.0048, 0.0028, np.linalg.norm(P - (nz + [sg * 0.010, 0.001, -0.004]), axis=1)))
    fh = (y > -0.66) & (y < -0.50) & (z > 0.97) & (np.abs(x) < 0.09)
    cand = np.nonzero(fh)[0]
    if len(cand):
        for c in P[cand[rng.integers(0, len(cand), 40)]]:
            fsp = np.maximum(fsp, smoothstep(0.0065, 0.0030, np.linalg.norm(P - c, axis=1)) * rng.uniform(0.6, 1.0))
    # dark forehead lines running up from between the eyes (the classic cat 'M')
    for xo, ln in ((-0.030, 0.07), (-0.012, 0.09), (0.012, 0.09), (0.030, 0.07)):
        for k in range(10):
            c = onsurf(P, nz + [xo * (1 + 0.4 * k / 9), 0.090 + ln * 0.9 * k / 9, 0.105 + ln * k / 9])
            fsp = np.maximum(fsp, 0.8 * smoothstep(0.0045, 0.0020, np.linalg.norm(P - c, axis=1)))
    M['cream'] = np.maximum(M['cream'], patch * 0.9)
    M['dark'] = np.maximum(M['dark'], fdark * 0.85)
    M['spots'] = np.maximum(M['spots'], fsp)
    # ivory claw tips
    claw = np.zeros(len(P))
    for c in L['claw_tips']:
        ids = grid.query(c - 0.012, c + 0.012)
        if len(ids):
            claw[ids] = np.maximum(claw[ids], smoothstep(0.0075, 0.004, np.linalg.norm(P[ids] - c, axis=1)))
    M['claw'] = claw
    return M


# ------------------------------------------------------------------ muscle blobs (02)
def muscle_blobs(sk):
    L = sk.L
    B = []
    hinge = L['hinge']; cond = L['condyle']
    for s in (1, -1):
        # temporalis (over the skull crest) and masseter (cheek)
        B += [('temporalis_a', (s * 0.055, cond[1] - 0.15, cond[2] + 0.10), (0.050, 0.075, 0.045)),
              ('temporalis_b', (s * 0.060, cond[1] - 0.06, cond[2] + 0.075), (0.048, 0.060, 0.045)),
              ('masseter', (s * 0.090, hinge[1] - 0.045, hinge[2] - 0.020), (0.032, 0.050, 0.040))]
        # neck depressors (big head-depressing muscles to the mastoid) + neck flexors
        for k, (yy, zz) in enumerate(((-0.40, 0.90), (-0.35, 0.88), (-0.30, 0.86), (-0.38, 0.76), (-0.32, 0.72), (-0.27, 0.69))):
            B.append((f'neck_{k}', (s * (0.075 if zz > 0.8 else 0.085), yy, zz), (0.060, 0.070, 0.065)))
        sh = L['FL' if s > 0 else 'FR']
        B += [('trapezius', (s * 0.10, sh['scap_top'][1] - 0.02, 0.86), (0.055, 0.090, 0.050)),
              ('deltoid', (s * 0.15, sh['shoulder'][1] + 0.02, 0.66), (0.060, 0.070, 0.075)),
              ('infraspinatus', (s * 0.14, sh['scap_top'][1] - 0.05, 0.77), (0.050, 0.070, 0.070)),
              ('triceps', (s * 0.15, sh['elbow'][1] + 0.005, 0.53), (0.060, 0.065, 0.075)),
              ('biceps', (s * 0.14, sh['elbow'][1] - 0.07, 0.53), (0.045, 0.045, 0.065)),
              ('forearm_ext', (s * 0.13, sh['elbow'][1] - 0.035, 0.33), (0.045, 0.045, 0.075)),
              ('forearm_flex', (s * 0.13, sh['elbow'][1] + 0.005, 0.31), (0.042, 0.045, 0.070)),
              ('forearm_low', (s * 0.13, sh['wrist'][1] + 0.0, 0.20), (0.040, 0.042, 0.055)),
              ('pectoral_a', (s * 0.08, -0.22, 0.52), (0.060, 0.060, 0.070)),
              ('pectoral_b', (s * 0.07, -0.12, 0.45), (0.060, 0.070, 0.045))]
        for k, yy in enumerate((-0.10, 0.05, 0.20, 0.35, 0.50)):
            B.append((f'longissimus_{k}', (s * 0.065, yy, 0.86), (0.050, 0.085, 0.045)))
        B += [('obliquus_a', (s * 0.15, 0.20, 0.56), (0.050, 0.110, 0.070)),
              ('obliquus_b', (s * 0.14, 0.38, 0.55), (0.050, 0.090, 0.065))]
        hp = L['HL' if s > 0 else 'HR']
        B += [('gluteus', (s * 0.12, 0.66, 0.78), (0.060, 0.070, 0.055)),
              ('gluteus_b', (s * 0.13, 0.73, 0.70), (0.050, 0.050, 0.060)),
              ('quadriceps', (s * 0.15, hp['knee'][1] + 0.04, 0.52), (0.060, 0.065, 0.085)),
              ('biceps_femoris', (s * 0.15, 0.68, 0.53), (0.060, 0.070, 0.090)),
              ('adductor', (s * 0.10, 0.60, 0.47), (0.045, 0.060, 0.060)),
              ('semitendinosus', (s * 0.12, 0.72, 0.44), (0.045, 0.050, 0.070)),
              ('gastrocnemius', (s * 0.13, (hp['knee'][1] + hp['hock'][1]) / 2 + 0.02, 0.33), (0.040, 0.050, 0.065)),
              ('tibialis', (s * 0.13, (hp['knee'][1] + hp['hock'][1]) / 2 - 0.02, 0.30), (0.035, 0.040, 0.060))]
    return [(f'{n}_{"L" if c[0] > 0 else "R"}', np.array(c, float), np.array(r, float)) for n, c, r in B]
