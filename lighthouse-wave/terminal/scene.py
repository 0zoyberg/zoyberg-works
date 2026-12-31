"""Lighthouse and the giant wave: an 11 s storm shot, built and rendered in code.
blender --background --factory-startup --python scene.py -- START END
Every frame is a pure function of time, so frames can be rendered alone and in any order.
Everything (geometry, textures, water, spray, light) is generated here. No external assets.
Optional third argument: resolution percentage for quick tests (writes to frames_test/).
"""
import bpy, sys, os, math, time, tempfile
import numpy as np
import openvdb

HERE = os.path.dirname(os.path.abspath(__file__))
FPS, LAST = 24, 264
RX, RY = 540, 1350
SEED = 7341
G = 9.81
WIND = np.array([-7.0, -4.0, 0.0])
CAM_AIM = np.array([0.0, 0.0, 18.0])
BASE = 3.5                        # top of the rock, foot of the lighthouse
LAMP = np.array([0.0, 0.0, BASE + 27.0])
F32 = np.float32


def ss(a, b, x):
    t = np.clip((np.asarray(x, dtype=float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------ noise
class Field3:
    """Periodic 3D gaussian noise with a power-law spectrum, trilinear lookup, std 1."""
    def __init__(self, seed, n=96, beta=2.9, kmin=2):
        r = np.random.default_rng(seed)
        k = np.fft.fftfreq(n) * n
        kk = np.sqrt(k[:, None, None]**2 + k[None, :, None]**2 + np.fft.rfftfreq(n)[None, None, :]**2 * n * n)
        amp = np.where((kk >= kmin) & (kk < n * .45), np.maximum(kk, 1)**(-beta / 2 - 1.05), 0)
        a = np.fft.irfftn(np.fft.rfftn(r.standard_normal((n, n, n))) * amp, s=(n, n, n), axes=(0, 1, 2))
        self.a = (a / a.std()).astype(F32).ravel()
        self.n = n

    def __call__(self, x, y, z):
        """coordinates in periods"""
        n = self.n
        x, y, z = np.broadcast_arrays(x, y, z)
        out = 0
        ii, ff = [], []
        for c in (x, y, z):
            c = c * n
            f = np.floor(c)
            ii.append(f.astype(np.int64) % n)
            ff.append((c - f).astype(F32))
        for dx in (0, 1):
            wx = ff[0] if dx else 1 - ff[0]
            ix = (ii[0] + dx) % n * n
            for dy in (0, 1):
                wy = wx * (ff[1] if dy else 1 - ff[1])
                iy = (ix + (ii[1] + dy) % n) * n
                out = out + self.a[iy + ii[2]] * wy * (1 - ff[2]) + self.a[iy + (ii[2] + 1) % n] * wy * ff[2]
        return out


NA, NB, NC = Field3(SEED + 1), Field3(SEED + 2), Field3(SEED + 3)


def wobble(x, seed, waves):
    """sum of sines along X, smooth and without repetition in frame"""
    r = np.random.default_rng(seed)
    o = 0
    for L, a in waves:
        o = o + a * np.sin(2 * np.pi * x / L + r.uniform(0, 6.28))
    return o


# ------------------------------------------------------------------ ocean spectrum
class Tile:
    def __init__(self, L, n, lmin, lmax, rms, chop, rot, seed, spread):
        r = np.random.default_rng(seed)
        self.L, self.n, self.chop = L, n, chop
        self.c, self.s = math.cos(rot), math.sin(rot)
        k = 2 * np.pi * np.fft.fftfreq(n, L / n)
        self.kx, self.ky = np.meshgrid(k, k, indexing='ij')
        self.k = np.hypot(self.kx, self.ky)
        self.k[0, 0] = 1
        wx, wy = -.30, -.954                       # main travel direction, in world space
        dx, dy = wx * self.c + wy * self.s, -wx * self.s + wy * self.c
        cosang = (self.kx * dx + self.ky * dy) / self.k
        P = self.k**-4.0 * (spread + (1 - spread) * np.clip(cosang, 0, 1)**4)
        lam = 2 * np.pi / self.k
        P *= ss(lmin * .7, lmin * 1.3, lam) * (1 - ss(lmax * .8, lmax * 1.25, lam))
        P[0, 0] = 0
        self.h0 = np.sqrt(P) * (r.standard_normal((n, n)) + 1j * r.standard_normal((n, n)))
        self.h0 *= rms / np.fft.ifft2(self.h0).real.std()
        self.w = np.sqrt(G * self.k)

    def fields(self, t):
        H = self.h0 * np.exp(-1j * self.w * t)
        f = lambda a: np.fft.ifft2(a).real.astype(F32)
        ix, iy = 1j * self.kx / self.k * H, 1j * self.ky / self.k * H
        return np.stack([f(ix) * self.chop, f(iy) * self.chop, f(H)], -1)

    def foam(self, t, thr, wid):
        """foam left on the water by folding crests during the last seconds"""
        out = np.zeros((self.n, self.n), F32)
        for tau in (0, .2, .45, .8, 1.2, 1.7, 2.4, 3.2):
            H = self.h0 * np.exp(-1j * self.w * (t - tau))
            f = lambda a: np.fft.ifft2(a).real
            xx = -self.chop * f(self.kx**2 / self.k * H)
            yy = -self.chop * f(self.ky**2 / self.k * H)
            xy = -self.chop * f(self.kx * self.ky / self.k * H)
            J = (1 + xx) * (1 + yy) - xy * xy
            out = np.maximum(out, np.clip((thr - J) / wid, 0, 1) * math.exp(-tau / 1.9))
        return out[..., None].astype(F32)

    def sample(self, arr, x, y, vec=True):
        u = (x * self.c + y * self.s) / self.L * self.n
        v = (-x * self.s + y * self.c) / self.L * self.n
        i, j = np.floor(u).astype(np.int64), np.floor(v).astype(np.int64)
        fu, fv = (u - i).astype(F32)[..., None], (v - j).astype(F32)[..., None]
        n = self.n
        i0, j0, i1, j1 = i % n, j % n, (i + 1) % n, (j + 1) % n
        o = (arr[i0, j0] * (1 - fu) + arr[i1, j0] * fu) * (1 - fv) + (arr[i0, j1] * (1 - fu) + arr[i1, j1] * fu) * fv
        if vec:
            a, b = o[..., 0] * self.c - o[..., 1] * self.s, o[..., 0] * self.s + o[..., 1] * self.c
            o = np.stack([a, b, o[..., 2]], -1)
        return o


TILES = [Tile(211, 512, 9, 90, .62, 1.15, 0.0, SEED + 11, .06),
         Tile(71, 512, 1.6, 10, .15, 1.15, -.65, SEED + 12, .15),
         Tile(43, 512, .8, 6, .085, 1.1, .42, SEED + 13, .25),
         Tile(11.3, 512, .12, 1.0, .013, 1.0, 1.1, SEED + 14, .4)]

# ------------------------------------------------------------------ the giant wave: breaking profile over time
# control points of a cubic B-spline (y, z), from the camera side to the far side. Point 9 is the lip.
KEYS = [
 (0.0, [(-140,0),(-80,0),(-30,0),(60,0),(125,0),(165,.2),(195,1.2),(217,2.6),(228,3.4),(238,3.6),(256,3.2),(290,1.8),(420,0),(900,0)]),
 (3.0, [(-140,0),(-80,0),(-30,0),(25,0),(68,.1),(92,1.4),(108,3.8),(119,5.0),(126,5.9),(134,6.1),(150,5.0),(188,3.0),(320,0),(900,0)]),
 (4.5, [(-140,0),(-80,0),(-30,-.2),(12,-.8),(32,-.2),(46,3.),(56,9),(64,17.5),(71,26),(79,31),(94,28),(130,15),(260,1),(900,0)]),
 (5.3, [(-140,0),(-80,0),(-26,-.6),(4,-1.5),(18,-.8),(27,4.5),(33,14),(36.5,27),(40,41),(47,50.5),(62,47),(100,27),(230,2),(900,0)]),
 (6.0, [(-140,0),(-80,0),(-24,-1.2),(0,-2.1),(11.5,-1.8),(18,5),(21,17),(21.5,33),(19,49),(16,63),(28,66),(66,42),(200,4),(900,0)]),
 (6.4, [(-140,0),(-80,0),(-24,-1.8),(-1,-2.3),(10,-1.8),(17,5),(21,18),(22,35),(19,52),(6,60),(22,69),(56,47),(190,5),(900,0)]),
 (6.8, [(-140,0),(-80,0),(-24,-2),(-2,-2.3),(9,-1.5),(16,6),(20,19),(20.5,36),(14,53),(-7,49),(8,68),(46,53),(180,6),(900,0)]),
 (7.3, [(-140,0),(-80,0),(-24,-1.8),(-3,-1.8),(7,0),(13,8),(17,20),(18,34),(14,47),(-9,30),(0,58),(38,54),(165,7),(900,0)]),
 (8.0, [(-140,0),(-80,0),(-28,-1),(-12,0),(-3,4),(5,10),(11,18),(14,27),(13,35),(6,36),(10,45),(34,46),(150,8),(900,0)]),
 (9.0, [(-140,0),(-80,0),(-52,0),(-38,1),(-26,4),(-14,8),(-4,13),(5,18),(12,23),(18,27),(28,30),(46,28),(140,8),(900,0)]),
 (10.0,[(-160,0),(-120,0),(-80,0),(-62,0),(-48,.6),(-35,4),(-20,9),(-5,14),(8,18),(18,20),(30,22),(50,20),(140,6),(900,0)]),
 (12.0,[(-160,0),(-120,0),(-80,0),(-62,.3),(-48,1.5),(-35,5),(-20,9),(-5,13),(8,15),(18,16),(30,17),(50,16),(140,6),(900,0)]),
]
KT = np.array([k[0] for k in KEYS])
KP = np.array([k[1] for k in KEYS], float)
_d = np.diff(KP, axis=0) / np.diff(KT)[:, None, None]
_h = np.diff(KT)
KM = np.zeros_like(KP)
KM[0], KM[-1] = _d[0], _d[-1]
for _i in range(1, len(KT) - 1):
    KM[_i] = (_d[_i - 1] * _h[_i] + _d[_i] * _h[_i - 1]) / (_h[_i] + _h[_i - 1])


def ctrl(tl):
    tl = np.clip(np.asarray(tl, float), 0, 12)
    i = np.clip(np.searchsorted(KT, tl, 'right') - 1, 0, len(KT) - 2)
    h = _h[i]
    s = ((tl - KT[i]) / h)[..., None, None]
    h = h[..., None, None]
    return ((2*s**3-3*s**2+1)*KP[i] + (s**3-2*s**2+s)*h*KM[i] + (-2*s**3+3*s**2)*KP[i+1] + (s**3-s**2)*h*KM[i+1])


def bspline(P, u):
    """P (..., K, 2), u (M,) in control-point index units -> (..., M, 2)"""
    K = P.shape[-2]
    i = np.clip(np.floor(u).astype(int), 0, K - 1)
    f = (u - i)[:, None]
    g = lambda j: P[..., np.clip(j, 0, K - 1), :]
    return (g(i-1)*(1-f)**3 + g(i)*(3*f**3-6*f**2+4) + g(i+1)*(-3*f**3+3*f**2+3*f+1) + g(i+2)*f**3) / 6


def local_time(x, t):
    """the wave breaks first on the right, and the crest is never a straight line"""
    d = .0045 * np.clip(x, -60, 60) + wobble(x, SEED + 21, [(61, .07), (29, .05), (14.5, .018)])
    return t + d * ss(3.5, 5.5, t)


def height_var(x, t):
    return 1 + wobble(x, SEED + 22, [(83, .035), (31, .03), (14, .018)]) * ss(3.5, 5.5, t) - .075 * ss(4.8, 5.9, t)


U_LIP = 9.0
SX = np.concatenate([np.linspace(-420, -46, 18), np.linspace(-42, 42, 169), np.linspace(46, 420, 18)])
DS, S0, NS = .25, -130.0, 3000


class Profile:
    """table of the wave outline: arc length along the water -> (y, z), for every x"""
    def __init__(self, t):
        u = np.concatenate([np.linspace(0, 3, 60)[:-1], np.linspace(3, 12, 900)[:-1], np.linspace(12, 13, 60)])
        P = bspline(ctrl(local_time(SX, t)), u)
        z = P[..., 1]
        P[..., 1] = np.where(z > 0, z * height_var(SX, t)[:, None], z)
        seg = np.hypot(*np.moveaxis(np.diff(P, axis=1), -1, 0))
        s = np.concatenate([np.zeros((len(SX), 1)), np.cumsum(seg, 1)], 1) + P[:, :1, 0]
        q = S0 + DS * np.arange(NS)
        self.tab = np.zeros((len(SX), NS, 2), F32)
        self.lip = np.zeros(len(SX))
        for i in range(len(SX)):
            for c in (0, 1):
                self.tab[i, :, c] = np.interp(q, s[i], P[i, :, c])
            self.lip[i] = np.interp(U_LIP, u, s[i])
        self.t = t

    def at(self, x, m):
        """position, tangent (y, z) and distance along the water from the lip"""
        xi = np.interp(x, SX, np.arange(len(SX)))
        i = np.clip(xi.astype(np.int64), 0, len(SX) - 2)
        fx = (xi - i).astype(F32)[..., None]
        v = np.clip((m - S0) / DS, 1, NS - 3.001)
        j = v.astype(np.int64)
        f = (v - j).astype(F32)[..., None]
        w = [(-f**3+2*f**2-f)/2, (3*f**3-5*f**2+2)/2, (-3*f**3+4*f**2+f)/2, (f**3-f**2)/2]
        dw = [(-3*f**2+4*f-1)/2, (9*f**2-10*f)/2, (-9*f**2+8*f+1)/2, (3*f**2-2*f)/2]
        p = d = 0
        for q in range(4):
            a = self.tab[i, j+q-1] * (1 - fx) + self.tab[i+1, j+q-1] * fx
            p = p + a * w[q]
            d = d + a * dw[q]
        over = np.maximum(m - (S0 + DS * (NS - 4)), 0)
        p[..., 0] += over
        d = d / np.maximum(np.linalg.norm(d, axis=-1, keepdims=True), 1e-6)
        return p, d, m - np.interp(x, SX, self.lip)


def lip_pos(x, t):
    P = ctrl(local_time(x, t))
    p = bspline(P, np.array([U_LIP + .15]))[:, 0]
    return np.stack([x, p[:, 0], p[:, 1] * height_var(x, t)], -1)


def tower_r(z):
    h = np.clip((z - BASE) / 22.5, 0, 1)
    r = 4.0 - 1.5 * (1 - (1 - h)**1.6)
    r = np.where(z > BASE + 22.3, 3.6, r)
    r = np.where(z > BASE + 24.8, 2.2, r)
    r = np.where(z < BASE + 1.8, 4.75, r)
    return np.where(z > BASE + 30.3, 0, r)


def water(x0, m, t, fl, prof):
    """world position of the water particles (x0, m) at time t"""
    p, d, dl = prof.at(x0, m)
    y, z = p[..., 0], p[..., 1]
    D = 0
    steep = np.clip(z / 14, 0, 1)                    # on the big wave the short sea is stretched and calmer
    cam = np.maximum(m + 60, 1)
    rr = np.hypot(x0, y)
    near = 1 - .55 * np.exp(-(rr / 11)**4)
    for i, (T, a) in enumerate(zip(TILES, fl)):
        k = near * [1 - .86 * steep, 1 - .45 * steep, 1 - .2 * steep, 1][i]
        if i == 3:
            k = k * (1 - ss(40, 110, cam))
        if i in (1, 2):
            k = k * (1 - .8 * ss(300, 1200, cam))
        D = D + T.sample(a, x0, m) * k[..., None]
    ty, tz = d[..., 0], d[..., 1]                     # tangent runs away from the camera, normal is up / out of the face
    pos = np.stack([x0 + D[..., 0], y + D[..., 1] * ty - D[..., 2] * tz, z + D[..., 1] * tz + D[..., 2] * ty], -1)
    # ragged, lumpy lip
    lf = np.exp(-(dl / 4.5)**2) * ss(4.6, 6.0, t)
    lump = NA(x0 / 19, m / 19, t * .12) * .42 + NB(x0 / 7.5, m / 7.5, t * .2) * .16
    pos[..., 1] -= lf * lump * tz * 1.2
    pos[..., 2] += lf * lump * np.abs(ty) * 1.2
    # rock shelf: water piles up a little and keeps moving
    # water never enters the tower: push it radially outwards
    if t > 5.5:
        zz = pos[..., 2]
        R = 4.0 - 1.5 * (1 - (1 - np.clip((zz - BASE) / 22.5, 0, 1))**1.6) + .5 + .75 * ss(9, 3, zz) + .9 * np.exp(-((zz - 27.5) / 2.2)**2)
        R = R * ss(BASE + 33, BASE + 28, zz)
        r = np.hypot(pos[..., 0], pos[..., 1]) + 1e-6
        ins = (r < R + 2.0) & (R > .6)
        # soft radial push
        q = np.where(ins, R + 2.0 * np.exp(np.minimum(r - R - 2.0, 0) / (R + 2.0) * 1.6), r) / r
        q = np.where(ins, np.maximum(q, 1), 1)
        pos[..., 0] *= q
        pos[..., 1] *= q
    return pos, dl, D


# ------------------------------------------------------------------ camera
def cam_state(t):
    a = t / 11
    y = -60 + 12 * a
    w = lambda T, p: math.sin(2 * math.pi * t / T + p)
    pos = np.array([.10 * w(6.3, 1.0), y, 3 + .26 * w(4.7, .4) + .11 * w(2.9, 2.0)])
    roll = math.radians(1.0 * w(5.6, 2.1) + .42 * w(3.3, .3))
    aim = CAM_AIM + np.array([.18 * w(5.1, .7), 0, .22 * w(3.9, 2.4)])
    if t > 6.8:
        q = t - 6.8
        e = min(q / .04, 1) * max(1 - q, 0)**2
        aim = aim + .7 * e * np.array([.55 * math.sin(q * 47) + .3 * math.sin(q * 83), 0, .6 * math.sin(q * 55 + 1) + .3 * math.sin(q * 91)])
        roll += math.radians(.7) * e * math.sin(q * 39)
    return pos, aim, roll


def cam_matrix(t):
    from mathutils import Matrix, Vector
    p, aim, roll = cam_state(t)
    q = Vector(aim - p).to_track_quat('-Z', 'Y')
    return Matrix.Translation(Vector(p)) @ q.to_matrix().to_4x4() @ Matrix.Rotation(roll, 4, 'Z')


# ------------------------------------------------------------------ light over time
def beam_dir(t):
    a = math.radians(18 * t)
    return np.array([math.cos(a), math.sin(a), 0.0])


def lamp_level(t):
    if t >= 8.0:
        return 0.0
    if t < 6.95:
        return 1.0
    q = t - 6.95
    f = .74 + .26 * math.sin(q * 39) * math.sin(q * 23 + 1)
    if 7.42 < t < 7.50 or 7.70 < t < 7.80:
        f *= .22
    return f * (1 - .45 * float(ss(7.5, 8.0, t)))


def flash_level(t):
    f = t * FPS + 1
    return float(np.interp(f, [139, 140, 141, 142, 143.6], [0, 1, .62, .8, 0]))


SKYC = np.array([.60, .78, .86])            # colour of the light that falls on white water
WARM = np.array([1.0, .55, .20])
FOGC = np.array([.034, .047, .056])


# ------------------------------------------------------------------ white water: ballistic drops thrown in jets
def ballistic(p, v, a, kd):
    e = (1 - np.exp(-kd * a)) / kd
    term = WIND + np.stack([0 * kd[:, 0], 0 * kd[:, 0], -G / kd[:, 0]], -1)
    pos = p + term * a + (v - term) * e
    return pos, term + (v - term) * np.exp(-kd * a)


def swirl(pos, a, k=1.0):
    """turbulence that grows with the age of the drop"""
    q = pos / 13.0
    g = np.minimum(a, 1.6) * k
    o = np.stack([NA(q[:, 0], q[:, 1], q[:, 2]), NB(q[:, 0], q[:, 1], q[:, 2]), NC(q[:, 0], q[:, 1], q[:, 2])], -1)
    q = q * 4.1
    o2 = np.stack([NB(q[:, 1], q[:, 2], q[:, 0]), NC(q[:, 1], q[:, 2], q[:, 0]), NA(q[:, 1], q[:, 2], q[:, 0])], -1)
    return pos + (o * .62 + o2 * .20) * g


def drop_radius(r, n, lo=.006, hi=.05, p=2.2):
    return lo * (1 + r.pareto(p, n)).clip(1, hi / lo)


class Drops:
    def __init__(self):
        self.p, self.v, self.r, self.w = [], [], [], []

    def add(self, p, v, r, w):
        self.p.append(p.astype(F32)); self.v.append(v.astype(F32)); self.r.append(r.astype(F32))
        self.w.append(np.broadcast_to(np.asarray(w, F32), r.shape))

    def get(self):
        if not self.p:
            return None
        return [np.concatenate(a) for a in (self.p, self.v, self.r, self.w)]


def jets(r, n, nj, origin, vel, spread, lo=.18):
    """n drops shared by nj jets. Speed varies along each jet, so every jet stretches into a string."""
    j = np.minimum((r.random(n)**1.5 * nj).astype(int), nj - 1)
    s = lo + (1 - lo) * r.random(n)**.75
    nf = 26                                          # filaments: strings of water inside a jet
    fi = j * nf + (r.random(n)**1.4 * nf).astype(int)
    fd = r.standard_normal((nj * nf, 3)) * spread * 1.15
    fs = r.uniform(.55, 1.15, nj * nf)
    fine = r.standard_normal((n, 3)) * spread * r.random(n)[:, None]**2.5 * .75
    s = np.clip(s * fs[fi], 0, 1.15)
    v = vel[j] * s[:, None] + (fd[fi] + fine) * (.35 + s[:, None])
    p = origin[j] + r.standard_normal((nj * nf, 3))[fi] * .35 + r.standard_normal((n, 3)) * .08
    return p, v, j


# (time, angle on the rock in degrees, arc, top speed, amount)
BURSTS = [(-.80, 128, 38, 17.5, 1.0), (-.62, 38, 38, 16.0, 1.0), (.45, 205, 30, 8.0, .45), (.95, 142, 38, 16.0, 1.0),
          (1.35, 25, 34, 14.5, .9), (2.0, 285, 40, 6.5, .35), (2.45, 120, 36, 14.5, .9), (2.95, 48, 38, 16.0, 1.0),
          (3.6, 190, 30, 8.5, .5), (4.05, 140, 34, 13.5, .85), (4.5, 30, 34, 13.5, .85), (5.2, 118, 30, 8.6, .55),
          (5.5, 55, 34, 8.0, .5)]


def rock_bursts(D, t):
    for bi, (tb, ang, arc, vmax, amt) in enumerate(BURSTS):
        if not (tb < t < tb + 2.6):
            continue
        r = np.random.default_rng(SEED * 3 + bi)
        n, nj = int(380000 * amt), int(120 * amt)
        a0 = r.normal(0, .5, nj)
        a = np.radians(ang + arc * a0)
        R = 9.4 + r.uniform(-1.2, .6, nj)
        o = np.stack([np.cos(a) * R, np.sin(a) * R * .85, r.uniform(-.4, .9, nj)], -1)
        sp = vmax * np.exp(-a0**2 * 1.1) * r.uniform(.45, 1.0, nj)
        out = r.uniform(-.12, .5, nj)
        side = r.normal(0, .22, nj)
        v = np.stack([np.cos(a) * out - np.sin(a) * side, np.sin(a) * out + np.cos(a) * side, r.uniform(.8, 1.0, nj)], -1) * sp[:, None]
        p, v, j = jets(r, n, nj, o, v, .75)
        te = tb + r.uniform(0, .22, nj)[j] + r.random(n)**2 * .75
        v *= (1 - .45 * np.clip((te - tb - .2) / .7, 0, 1))[:, None]
        age = t - te
        kd = r.uniform(.25, .9, n)[:, None]
        k = (age > 0) & (age < 2.3)
        q, vv = ballistic(p[k], v[k], age[k][:, None], kd[k])
        q = swirl(q, age[k][:, None], .9)
        ok = q[:, 2] > -.6
        rad = drop_radius(r, n, .010, .05)[k] * (1 - ss(1.5, 2.3, age[k]) * .5)
        D.add(q[ok], vv[ok], rad[ok], (1 - ss(1.0, 2.2, age[k]))[ok] * 1.3)


def crest_spray(D, t):
    """wind tears spray off the crest"""
    dt, life = .1, 1.9
    if t < 4.0:
        return
    for c in range(int((t - life) / dt), int(t / dt) + 1):
        tb = c * dt
        amt = float(ss(4.0, 6.0, tb)) * (1 - .8 * float(ss(7.4, 8.4, tb)))
        n = int(46000 * amt)
        if n < 50:
            continue
        r = np.random.default_rng(SEED * 5 + c + 1000)
        nj = 110
        xj = r.uniform(-34, 34, nj)
        act = np.clip(.6 + .8 * wobble(xj, SEED + 33, [(23, .6), (9.7, .5), (4.3, .3)]) + .1 * tb, .05, 1.6)
        o = lip_pos(xj, tb)
        vel = (lip_pos(xj, tb + .02) - lip_pos(xj, tb - .02)) / .04
        o[:, 1] += r.uniform(-.5, 4.5, nj)
        v = vel * np.array([1, .72, .55]) + np.stack([r.normal(-1.5, 2.2, nj), r.normal(2, 4, nj), r.uniform(1, 9, nj) * act], -1)
        # throw the jets relative to the moving lip
        p, vv, j = jets(r, n, nj, o, v, 1.0, lo=.62)
        te = tb + r.random(n) * dt
        p = p + vel[j] * (te - tb)[:, None]
        p[:, 0] += r.normal(0, .7, n)
        age = t - te
        kd = r.uniform(.5, 1.8, n)[:, None]
        k = (age > 0) & (age < life) & (r.random(n) < act[j])
        q, v2 = ballistic(p[k], vv[k], age[k][:, None], kd[k])
        q = swirl(q, age[k][:, None], 1.6)
        fade = 1 - ss(.9, life, age[k])
        D.add(q, v2, drop_radius(r, n, .012, .055)[k] * (.5 + .5 * fade), fade * .95)


def clear_tower(q, v, gap=.12):
    R = tower_r(q[:, 2]) + gap
    rr = np.hypot(q[:, 0], q[:, 1]) + 1e-6
    ins = rr < R
    # drops that would enter the stone slide around it instead
    k = np.where(ins, (R + (R - rr) * .25) / rr, 1)
    q[:, 0] *= k
    q[:, 1] *= k
    return q


def impact(D, t):
    """the wave hits the tower: water goes up, around and forward, then falls"""
    if t < 6.72:
        return
    dt = .05
    for c in range(int(6.75 / dt), int(min(t, 9.3) / dt) + 1):
        tb = c * dt
        if t - tb > 2.4:
            continue
        r = np.random.default_rng(SEED * 7 + c)
        e = float(ss(6.72, 6.95, tb)) * (1 - .55 * float(ss(8.0, 9.3, tb)))
        rj = np.random.default_rng(SEED * 17 + c // 5)
        n, nj = int(75000 * e), 30
        if n < 100:
            continue
        hit = float(ss(6.7, 7.5, tb))
        side = rj.choice([-1, 1], nj)
        zc = BASE + rj.random(nj)**.9 * 27
        a = np.radians(90 - side * rj.uniform(18, 100, nj))
        R = tower_r(zc) + .5
        o = np.stack([np.cos(a) * R, np.sin(a) * R, zc], -1)
        pw = rj.uniform(.45, 1.0, nj)**1.2 * (1 - .4 * float(ss(7.6, 8.8, tb)))
        el = rj.uniform(.05, 1.25, nj)
        vx = side * np.cos(el) * rj.uniform(10, 25, nj)
        vz = np.sin(el) * rj.uniform(9, 24, nj)
        vy = -rj.uniform(1, 9 + 9 * hit, nj)
        v = np.stack([vx, vy, vz], -1) * pw[:, None]
        p, v, j = jets(r, n, nj, o, v, .85, lo=.06)
        te = tb + r.random(n) * dt
        age = t - te
        kd = r.uniform(.4, 1.5, n)[:, None]
        k = (age > 0) & (age < 2.4)
        q, vv = ballistic(p[k], v[k], age[k][:, None], kd[k])
        q = clear_tower(swirl(q, age[k][:, None], 1.5), vv)
        ok = (q[:, 2] > -2)
        D.add(q[ok], vv[ok], drop_radius(r, n, .011, .045, 2.2)[k][ok], (1 - .8 * ss(1.3, 2.4, age[k]))[ok] * 1.0)
    # white water bursting out of the foot of the wave on both sides of the rock
    for c in range(int(6.8 / dt), int(min(t, 9.6) / dt) + 1):
        tb = c * dt
        if t - tb > 2.0:
            continue
        r = np.random.default_rng(SEED * 11 + c)
        n, nj = 30000, 40
        adv = max(tb - 6.8, 0)
        front = 7 - 9 * adv - 7 * adv**2
        xj = r.choice([-1, 1], nj) * r.uniform(4.5, 24, nj)
        o = np.stack([xj, front + r.uniform(-1.5, 5, nj), r.uniform(-1, 3 + 5 * min(adv, 1), nj)], -1)
        up = r.uniform(3, 15, nj)
        v = np.stack([r.normal(0, 3.2, nj), -r.uniform(4, 15 + 10 * adv, nj), up], -1)
        p, v, j = jets(r, n, nj, o, v, 1.5, lo=.1)
        p[:, 0] += r.normal(0, .9, n)
        age = t - (tb + r.random(n) * dt)
        kd = r.uniform(.3, 1.2, n)[:, None]
        k = (age > 0) & (age < 2.0)
        q, vv = ballistic(p[k], v[k], age[k][:, None], kd[k])
        q = clear_tower(swirl(q, age[k][:, None], 1.8), vv)
        ok = q[:, 2] > -2
        D.add(q[ok], vv[ok], drop_radius(r, n, .011, .045, 2.2)[k][ok], (1 - .7 * ss(1.0, 2.0, age[k]))[ok])


def wall_front(t):
    q = max(t - 8.2, 0)
    return -4 - 17 * q - 7.5 * q * q          # reaches the camera just before 10 s


def wall_field(X, Y, Z, t):
    """density of the foam wall, 0..1, a turbulent mass of white water that runs at the camera"""
    if t < 8.15:
        return 0
    yf = wall_front(t)
    grow = float(ss(8.15, 9.0, t))
    lx = X + 40
    big = NA(lx / 34, (Y - yf * .85) / 34, Z / 34 - t * .11)
    mid = NB(lx / 13, (Y - yf * .8) / 13, Z / 13 - t * .32)
    fin = NC(lx / 4.4, (Y - yf * .7) / 4.4, Z / 4.4 - t * .8)
    dy = Y - yf
    top = (18 + 3.2 * NB(lx / 47, t * .1, .3)) * ss(-1.5, 9, dy) * grow * (.75 + .25 * ss(8.2, 9.4, t))
    d = (top - Z) / 3.2 + big * 1.0 + mid * .85 + fin * .62 - .50
    return np.clip(d, 0, 1)**1.5 * ss(-4, 1, dy + 2 * mid)


def wall_drops(D, t):
    if t < 8.3:
        return
    dt = .05
    for c in range(int(8.25 / dt), int(min(t, 10.2) / dt) + 1):
        tb = c * dt
        if t - tb > 1.1:
            continue
        r = np.random.default_rng(SEED * 13 + c)
        n, nj = 110000, 70
        yf = wall_front(tb)
        vf = (wall_front(tb - .02) - wall_front(tb + .02)) / .04
        o = np.stack([r.uniform(-15, 15, nj), yf + r.uniform(-1, 4, nj), r.random(nj)**.8 * 17], -1)
        v = np.stack([r.normal(0, 3, nj), -vf * r.uniform(.8, 1.35, nj), r.uniform(-1, 9, nj)], -1)
        p, vv, j = jets(r, n, nj, o, v, 1.6, lo=.75)
        p += r.standard_normal((n, 3)) * .5
        age = t - (tb + r.random(n) * dt)
        kd = np.full((n, 1), .35)
        k = (age > 0)
        q, v2 = ballistic(p[k], vv[k], age[k][:, None], kd[k])
        q = swirl(q, age[k][:, None], 2.0)
        ok = (q[:, 2] > -1) & (q[:, 1] > -60 + 12 * t / 11 + 1.6)
        D.add(q[ok], v2[ok], drop_radius(r, n, .008, .035)[k][ok], np.full(ok.sum(), .8))


def blur3(a, times=1):
    for _ in range(times):
        for ax in range(3):
            b = a.copy()
            sl = lambda s: tuple(s if i == ax else slice(None) for i in range(3))
            b[sl(slice(1, None))] += .5 * a[sl(slice(None, -1))]
            b[sl(slice(None, -1))] += .5 * a[sl(slice(1, None))]
            a = b * .5
    return a


def white_water(t):
    """all drops and the mist grid with its light, for time t"""
    D = Drops()
    rock_bursts(D, t); crest_spray(D, t); impact(D, t); wall_drops(D, t)
    got = D.get()
    cy = -60 + 12 * t / 11
    lamp = lamp_level(t)
    fl = flash_level(t)
    if got is None:
        p = np.array([[-8, 0, 0], [8, 8, 8]], F32)
        got = [p, p * 0, np.array([.01, .01], F32), np.zeros(2, F32)]
    p, v, r, w = got
    # keep what the camera can see, plus a margin
    dist = p[:, 1] - cy
    keep = (np.abs(p[:, 0]) < .27 * dist + 3) & (dist > .6) & (p[:, 2] < 3 + 1.1 * dist)
    p, v, r, w = clear_tower(p[keep], v[keep]), v[keep], r[keep], w[keep]
    lo, hi = p.min(0) - 2.5, p.max(0) + 2.5
    if t > 8.15:
        yf = wall_front(t)
        lo = np.minimum(lo, [-22, yf - 5, -2]); hi = np.maximum(hi, [22, min(yf + 26, 12), 26])
        lo[1] = max(lo[1], cy + .8)
    vox = max(.17, float(np.prod(hi - lo) / 9.0e6)**(1 / 3))
    dim = np.ceil((hi - lo) / vox).astype(int)
    ij = ((p - lo) / vox).astype(np.int64)
    idx = (ij[:, 0] * dim[1] + ij[:, 1]) * dim[2] + ij[:, 2]
    # every drop stands for the fine mist around it
    dens = np.bincount(idx, weights=w * .0021, minlength=int(np.prod(dim))).reshape(dim) / vox**3
    dens = blur3(dens.astype(F32), 1) * .55 + blur3(dens.astype(F32), 4) * .45
    ax = [lo[i] + vox * (np.arange(dim[i]) + .5) for i in range(3)]
    X, Y, Z = np.meshgrid(*ax, indexing='ij', sparse=True)
    if t > 8.15:
        dens = dens + (.75 * wall_field(X, Y, Z, t)).astype(F32)
    tr = tower_r(Z) + .05
    dens = np.where((np.hypot(X, Y) < tr), 0, dens).astype(F32)
    # light: sky from above and from the camera side, dimmed inside the mass
    up = np.cumsum(dens[:, :, ::-1], 2)[:, :, ::-1] * vox
    fr = np.cumsum(dens, 1) * vox
    lx = np.cumsum(dens, 0) * vox
    lit = .07 + .50 * np.exp(-.85 * up) + .33 * np.exp(-1.5 * fr) + .13 * np.exp(-.8 * lx)
    lit = (lit * .47 * (1 + .6 * fl)).astype(F32)
    d = np.stack(np.broadcast_arrays(X - LAMP[0], Y - LAMP[1], Z - LAMP[2]), -1).astype(F32)
    rl = np.linalg.norm(d, axis=-1)
    cosb = (d @ beam_dir(t).astype(F32)) / np.maximum(rl, .1)
    warm = lamp * (1.5 * np.exp(-rl / 3.0) / (1 + (rl / 2.4)**2) + 9.0 * ss(.965, .996, cosb) / (1 + (rl / 6)**1.6) * np.exp(-rl / 22))
    warm = warm.astype(F32)
    li, wa = lit[ij[:, 0], ij[:, 1], ij[:, 2]], warm[ij[:, 0], ij[:, 1], ij[:, 2]]
    h = np.random.default_rng(1).random(len(p))
    dn = np.clip(dens[ij[:, 0], ij[:, 1], ij[:, 2]] / .22, 0, 1)
    li = li * (.42 + .75 * dn)
    col = li[:, None] * (.75 + .6 * h[:, None]) * SKYC * 1.12 + wa[:, None] * WARM
    fog = 1 - np.exp(-(p[:, 1] - cy) / 520)
    col = col * (1 - fog[:, None]) + FOGC * fog[:, None]
    # very near drops stay small and never turn into balls
    r = np.minimum(r, .0009 * np.maximum(p[:, 1] - cy, .5) + .001)
    return dict(p=p, v=v, r=r, col=col, dens=dens, lit=lit, warm=warm, lo=lo, vox=vox)


# ------------------------------------------------------------------ blender helpers
def clear_datablocks():
    for coll in (bpy.data.objects, bpy.data.meshes, bpy.data.pointclouds, bpy.data.volumes, bpy.data.lights,
                 bpy.data.cameras, bpy.data.materials):
        for d in list(coll):
            coll.remove(d)


def link(ob):
    bpy.context.scene.collection.objects.link(ob)
    return ob


def attr(data, name, kind, dom, arr):
    a = data.attributes.get(name) or data.attributes.new(name, kind, dom)
    key = {'FLOAT': 'value', 'FLOAT_VECTOR': 'vector', 'FLOAT_COLOR': 'color'}[kind]
    a.data.foreach_set(key, np.ascontiguousarray(arr, F32).ravel())


def mesh_obj(name, V, Fq, mat, smooth=True, attrs=None):
    """fast mesh from numpy, faces are all quads or all triangles"""
    V, Fq = np.asarray(V, F32), np.asarray(Fq, np.int32)
    me = bpy.data.meshes.new(name)
    k = Fq.shape[1]
    me.vertices.add(len(V)); me.vertices.foreach_set('co', V.ravel())
    me.loops.add(Fq.size); me.loops.foreach_set('vertex_index', Fq.ravel())
    me.polygons.add(len(Fq)); me.polygons.foreach_set('loop_start', np.arange(0, Fq.size, k, dtype=np.int32))
    me.update(calc_edges=True)
    me.polygons.foreach_set('use_smooth', np.full(len(Fq), smooth))
    for n, a in (attrs or {}).items():
        a = np.asarray(a)
        kind = 'FLOAT' if a.ndim == 1 else ('FLOAT_COLOR' if a.shape[1] == 4 else 'FLOAT_VECTOR')
        attr(me, n, kind, 'POINT', a)
    me.materials.append(mat)
    return link(bpy.data.objects.new(name, me))


def grid_faces(nu, nv, wrap=False):
    i, j = np.meshgrid(np.arange(nu - 1), np.arange(nv if wrap else nv - 1), indexing='ij')
    j2 = (j + 1) % nv
    return np.stack([i * nv + j, i * nv + j2, (i + 1) * nv + j2, (i + 1) * nv + j], -1).reshape(-1, 4)


class Parts:
    """collects simple solids into one mesh"""
    def __init__(self):
        self.V, self.F, self.n = [], [], 0

    def add(self, V, F):
        self.V.append(np.asarray(V, float)); self.F.append(np.asarray(F) + self.n); self.n += len(V)

    def lathe(self, prof, seg=48):
        a = np.linspace(0, 2 * np.pi, seg, endpoint=False)
        P = np.array(prof, float)
        V = np.stack([P[:, :1] * np.cos(a), P[:, :1] * np.sin(a), np.repeat(P[:, 1:], seg, 1)], -1).reshape(-1, 3)
        self.add(V, grid_faces(len(P), seg, True))

    def rod(self, a, b, r, seg=8):
        a, b = np.array(a, float), np.array(b, float)
        d = (b - a) / np.linalg.norm(b - a)
        u = np.cross(d, [0, 0, 1] if abs(d[2]) < .9 else [1, 0, 0]); u /= np.linalg.norm(u)
        w = np.cross(d, u)
        g = np.linspace(0, 2 * np.pi, seg, endpoint=False)
        c = (np.cos(g)[:, None] * u + np.sin(g)[:, None] * w) * r
        self.add(np.concatenate([a + c, b + c]), grid_faces(2, seg, True))

    def ring(self, R, z, r, seg=64):
        a = np.linspace(0, 2 * np.pi, seg, endpoint=False)
        b = np.linspace(0, 2 * np.pi, 8, endpoint=False)
        A, B = np.meshgrid(a, b, indexing='ij')
        V = np.stack([(R + r * np.cos(B)) * np.cos(A), (R + r * np.cos(B)) * np.sin(A), z + r * np.sin(B)], -1).reshape(-1, 3)
        i, j = np.meshgrid(np.arange(seg), np.arange(8), indexing='ij')
        f = np.stack([i * 8 + j, (i + 1) % seg * 8 + j, (i + 1) % seg * 8 + (j + 1) % 8, i * 8 + (j + 1) % 8], -1)
        self.add(V, f.reshape(-1, 4))

    def box(self, c, size, ang=0.0):
        s = np.array([[x, y, z] for x in (-.5, .5) for y in (-.5, .5) for z in (-.5, .5)]) * np.array(size)
        R = np.array([[math.cos(ang), -math.sin(ang), 0], [math.sin(ang), math.cos(ang), 0], [0, 0, 1]])
        self.add(s @ R.T + np.array(c), [[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]])

    def obj(self, name, mat, smooth=False):
        return mesh_obj(name, np.concatenate(self.V), np.concatenate(self.F), mat, smooth)


class NT:
    """short helper for shader node trees"""
    def __init__(self, tree):
        self.t = tree
        tree.nodes.clear()

    def new(self, kind, **kw):
        n = self.t.nodes.new(kind)
        for k, v in kw.items():
            setattr(n, k, v)
        return n

    def put(self, sock, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.t.links.new(v, sock)
        elif v is not None:
            if hasattr(sock.default_value, '__len__') and not hasattr(v, '__len__'):
                v = [v] * len(sock.default_value)
            elif hasattr(v, '__len__') and hasattr(sock.default_value, '__len__') and len(sock.default_value) == 4 and len(v) == 3:
                v = (*v, 1)
            sock.default_value = v

    def m(self, op, a, b=None, c=None, clamp=False):
        n = self.new('ShaderNodeMath', operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b, c)):
            if v is not None:
                self.put(n.inputs[i], v)
        return n.outputs[0]

    def add(self, *a):
        o = a[0]
        for b in a[1:]:
            o = self.m('ADD', o, b)
        return o

    def mul(self, *a):
        o = a[0]
        for b in a[1:]:
            o = self.m('MULTIPLY', o, b)
        return o

    def sub(self, a, b): return self.m('SUBTRACT', a, b)

    def ss(self, a, b, x):
        n = self.new('ShaderNodeMapRange', interpolation_type='SMOOTHSTEP')
        for i, v in enumerate((x, a, b, 0.0, 1.0)):
            self.put(n.inputs[i], v)
        return n.outputs[0]

    def vm(self, op, a, b=None, scale=None):
        n = self.new('ShaderNodeVectorMath', operation=op)
        self.put(n.inputs[0], a)
        if b is not None:
            self.put(n.inputs[1], b)
        if scale is not None:
            self.put(n.inputs['Scale'], scale)
        return n.outputs['Value'] if op in ('LENGTH', 'DOT_PRODUCT', 'DISTANCE') else n.outputs[0]

    def noise(self, vec, scale, detail=5, rough=.55, dist=0.0, color=False):
        n = self.new('ShaderNodeTexNoise')
        self.put(n.inputs['Vector'], vec)
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough
        n.inputs['Distortion'].default_value = dist
        return n.outputs[1 if color else 0]

    def mix(self, f, a, b):
        n = self.new('ShaderNodeMix', data_type='RGBA')
        s = [x for x in n.inputs if x.type == 'RGBA']
        self.put(n.inputs[0], f); self.put(s[0], a); self.put(s[1], b)
        return [x for x in n.outputs if x.type == 'RGBA'][0]

    def attr(self, name, out='Fac'):
        n = self.new('ShaderNodeAttribute', attribute_name=name)
        return n.outputs[{'Fac': 'Fac', 'Vector': 'Vector', 'Color': 'Color'}[out]] if out in n.outputs else n.outputs[2]

    def sep(self, v):
        n = self.new('ShaderNodeSeparateXYZ')
        self.put(n.inputs[0], v)
        return n.outputs

    def comb(self, x, y, z):
        n = self.new('ShaderNodeCombineXYZ')
        for i, v in enumerate((x, y, z)):
            self.put(n.inputs[i], v)
        return n.outputs[0]

    def emit(self, col, s=1.0):
        n = self.new('ShaderNodeEmission')
        self.put(n.inputs[0], col); self.put(n.inputs[1], s)
        return n.outputs[0]

    def mixs(self, f, a, b):
        n = self.new('ShaderNodeMixShader')
        self.put(n.inputs[0], f)
        self.t.links.new(a, n.inputs[1]); self.t.links.new(b, n.inputs[2])
        return n.outputs[0]

    def adds(self, a, b):
        n = self.new('ShaderNodeAddShader')
        self.t.links.new(a, n.inputs[0]); self.t.links.new(b, n.inputs[1])
        return n.outputs[0]

    def bsdf(self, col, rough, normal=None, spec=.5, ior=1.45, metal=0.0):
        n = self.new('ShaderNodeBsdfPrincipled')
        self.put(n.inputs['Base Color'], col); self.put(n.inputs['Roughness'], rough)
        self.put(n.inputs['Specular IOR Level'], spec); self.put(n.inputs['IOR'], ior); self.put(n.inputs['Metallic'], metal)
        if normal is not None:
            self.put(n.inputs['Normal'], normal)
        return n.outputs[0]

    def bump(self, h, strength, dist, normal=None):
        n = self.new('ShaderNodeBump')
        self.put(n.inputs['Strength'], strength); self.put(n.inputs['Distance'], dist); self.put(n.inputs['Height'], h)
        if normal is not None:
            self.put(n.inputs['Normal'], normal)
        return n.outputs[0]

    def fog(self, sh, L=620.0, low=0.0):
        """mist between the camera and the surface, without the noise of a real volume"""
        lp = self.new('ShaderNodeLightPath').outputs['Is Camera Ray']
        d = self.new('ShaderNodeCameraData').outputs['View Distance']
        k = self.m('DIVIDE', d, -L)
        if low:                                      # spray haze hugging the water
            z = self.sep(self.new('ShaderNodeNewGeometry').outputs['Position'])[2]
            hz = self.m('EXPONENT', self.m('DIVIDE', self.m('MAXIMUM', z, 0.0), -9.0))
            k = self.mul(k, self.add(1.0, self.mul(hz, low)))
        f = self.mul(self.sub(1.0, self.m('EXPONENT', k)), lp)
        return self.mixs(f, sh, self.emit(tuple(FOGC), 1.0))

    def out(self, surf=None, vol=None):
        o = self.new('ShaderNodeOutputMaterial')
        if surf is not None:
            self.t.links.new(surf, o.inputs['Surface'])
        if vol is not None:
            self.t.links.new(vol, o.inputs['Volume'])


def material(name):
    m = bpy.data.materials.new(name)
    if m.node_tree is None:
        m.use_nodes = True
    return m, NT(m.node_tree)


# ------------------------------------------------------------------ materials
def mat_water(t):
    m, n = material('water')
    mc = n.attr('mc', 'Vector')                      # coordinates fixed to the water itself
    foam, thin, lipf = n.attr('foam'), n.attr('thin'), n.attr('lipf')
    d = n.new('ShaderNodeCameraData').outputs['View Distance']
    far = n.ss(25.0, 160.0, d)
    evo = n.vm('ADD', mc, (0, 0, t * .22))
    # foam: threshold on ridged, warped noise -> strings, holes, lace
    warp = n.vm('SCALE', n.vm('SUBTRACT', n.noise(evo, .55, 4, .6, color=True), (.5, .5, .5)), scale=1.7)
    q = n.vm('ADD', evo, warp)
    ridge = lambda v, s, det: n.sub(1.0, n.m('ABSOLUTE', n.mul(n.sub(n.noise(v, s, det, .55), .5), 5.0)))
    r1, r2 = ridge(q, .62, 3), ridge(q, 2.1, 4)
    fine = n.noise(q, 7.0, 6, .72)
    big = n.noise(q, .33, 4, .6)
    lace = n.add(n.mul(r1, .30), n.mul(r2, .27), n.mul(fine, .42), n.mul(big, .34), -.22)
    thr = n.sub(1.02, foam)
    mask = n.mul(n.ss(n.sub(thr, .05), n.add(thr, .09), lace), n.ss(.02, .10, foam))
    thick = n.ss(thr, n.add(thr, .55), lace)
    # ripples
    rip = n.add(n.mul(n.noise(evo, 1.3, 4, .6), .75), n.mul(n.noise(n.vm('MULTIPLY', evo, (1.0, 1.8, 1.0)), 4.2, 4, .62), .30))
    nb = n.bump(rip, n.sub(.85, n.mul(far, .30)), .20)
    fb = n.bump(n.add(n.mul(fine, .8), n.mul(n.noise(q, 17.0, 4, .7), .35), n.mul(mask, .5)), .95, .16)
    body = n.mix(thin, (.0025, .0085, .0100), (.0055, .023, .020))
    body = n.mix(n.mul(n.noise(evo, .09, 3, .5), .5), body, (.0030, .0135, .0135))
    rough = n.add(.07, n.mul(n.noise(evo, .8, 4, .6), .10), n.mul(far, .14))
    ws = n.bsdf(body, rough, nb, ior=1.333)
    glow = n.emit((.10, .42, .30), n.mul(thin, .014 * (1 + 1.0 * flash_level(t))))
    ws = n.adds(ws, glow)
    fcol = n.mix(thick, (.22, .30, .32), (.80, .86, .88))
    fs = n.bsdf(fcol, .55, fb, spec=.3, ior=1.33)
    n.out(n.fog(n.mixs(n.mul(mask, n.add(.68, n.mul(thick, .32))), ws, fs), 560.0, .8))
    return m


def mat_vcol(name, rough_attr=True, bumpy=.02, scale=9.0, spec=.5, coat=0.0):
    m, n = material(name)
    pos = n.new('ShaderNodeNewGeometry').outputs['Position']
    c = n.attr('col', 'Color')
    f = n.noise(pos, scale, 6, .65)
    f2 = n.noise(pos, scale * .22, 5, .6)
    c = n.mix(n.mul(n.ss(.35, .75, f), .35), c, n.vm('MULTIPLY', c, (.45, .45, .47)))
    c = n.mix(n.mul(n.ss(.5, .8, f2), .25), c, n.vm('MULTIPLY', c, (.6, .58, .52)))
    nb = n.bump(f, .8, bumpy)
    rg = n.add(n.attr('rough'), n.mul(n.sub(f, .5), .25))
    n.out(n.fog(n.bsdf(c, rg, nb, spec=spec)))
    return m


def mat_rock(t):
    m, n = material('rock')
    pos = n.new('ShaderNodeNewGeometry').outputs['Position']
    f = n.noise(pos, 2.2, 8, .62, .4)
    f2 = n.noise(pos, 11.0, 5, .65)
    c = n.mix(n.ss(.35, .7, f), (.007, .008, .009), (.030, .031, .031))
    c = n.mix(n.mul(n.ss(.55, .7, n.noise(pos, .8, 4)), n.attr('algae'), .6), c, (.020, .022, .008))
    nb = n.bump(n.add(n.mul(f, .8), n.mul(f2, .25)), .9, .16)
    wet = n.bsdf(c, n.add(.13, n.mul(f2, .30)), nb, spec=.6, ior=1.4)
    # white water running off
    run = n.attr('run')
    str_ = n.noise(n.attr('rc', 'Vector'), 1.0, 5, .62, .35)
    k = n.ss(n.sub(1.0, n.mul(run, .50)), n.sub(1.16, n.mul(run, .50)), n.add(str_, n.mul(f2, .36)))
    w = n.bsdf((.62, .68, .70), .4, nb)
    n.out(n.fog(n.mixs(n.mul(k, .85), wet, w)))
    return m


def mat_simple(name, col, rough, metal=0.0, spec=.5):
    m, n = material(name)
    pos = n.new('ShaderNodeNewGeometry').outputs['Position']
    f = n.noise(pos, 3.0, 6, .7)
    rust = n.mul(n.ss(.52, .70, f), .7)
    n.out(n.fog(n.bsdf(n.mix(rust, col, (.10, .035, .012)), n.add(rough, n.mul(rust, .3)), n.bump(f, .3, .02), spec=spec, metal=metal)))
    return m


def mat_white_water():
    m, n = material('drops')
    n.out(n.emit(n.attr('col', 'Color'), 1.0))
    return m


def mat_mist(t):
    m, n = material('mist')
    pos = n.new('ShaderNodeNewGeometry').outputs['Position']
    k = n.noise(n.vm('ADD', pos, (7 * t, (22 if t > 8.2 else 4) * t, 0)), 1.1, 6, .72, .4)
    d = n.mul(n.attr('density'), n.add(.04, n.mul(n.ss(.38, .66, k), 2.0)))
    ab = n.new('ShaderNodeVolumeAbsorption')
    ab.inputs['Color'].default_value = (0, 0, 0, 1)
    n.put(ab.inputs['Density'], d)
    e1 = n.emit(tuple(SKYC), n.mul(d, n.attr('lit')))
    e2 = n.emit(tuple(WARM), n.mul(d, n.attr('warm')))
    n.out(vol=n.adds(n.adds(ab.outputs[0], e1), e2))
    return m


BEAM_TAN, BEAM_LEN = math.tan(math.radians(8.2)), 95.0


def mat_beam(t):
    m, n = material('beam')
    o = n.new('ShaderNodeTexCoord').outputs['Object']
    x, y, z = n.sep(o)[0:3]
    r = n.m('DIVIDE', n.m('SQRT', n.add(n.mul(y, y), n.mul(z, z))), n.add(n.mul(x, BEAM_TAN), .55))
    prof = n.m('POWER', n.m('MAXIMUM', n.sub(1.0, n.mul(r, r)), 0.0), 1.6)
    fall = n.m('POWER', n.m('DIVIDE', 3.0, n.add(x, 3.0)), 1.15)
    fade = n.mul(n.sub(1.0, n.ss(BEAM_LEN * .45, BEAM_LEN * .97, x)), n.ss(1.7, 2.5, x))
    w = n.new('ShaderNodeNewGeometry').outputs['Position']
    k = n.noise(n.vm('ADD', w, (7 * t, 4 * t, 3 * t)), .35, 5, .62)
    n.out(vol=n.emit((1.0, .60, .27), n.mul(prof, fall, fade, n.add(.60, n.mul(n.ss(.3, .75, k), .8)), n.sub(1.0, n.mul(n.ss(0.0, 16.0, x), .35)), .52 * lamp_level(t))))
    return m


def world(t):
    w = bpy.data.worlds.get('storm') or bpy.data.worlds.new('storm')
    bpy.context.scene.world = w
    if w.node_tree is None:
        w.use_nodes = True
    n = NT(w.node_tree)
    d = n.new('ShaderNodeTexCoord').outputs['Generated']
    x, y, z = n.sep(d)[0:3]
    zz = n.add(n.m('MAXIMUM', z, 0.0), .34)
    # clouds lie on a layer above us and drift with the wind
    uv = n.comb(n.add(n.m('DIVIDE', x, zz), .012 * t), n.add(n.m('DIVIDE', y, zz), .010 * t), .02 * t + 9.4)
    wp = n.vm('SCALE', n.vm('SUBTRACT', n.noise(uv, 2.2, 3, .5, color=True), (.5, .5, .5)), scale=.32)
    q = n.vm('ADD', uv, wp)
    a = n.noise(q, 2.7, 9, .55)
    b = n.noise(n.vm('ADD', q, (.035, -.05, .02)), 2.7, 9, .55)      # the same cloud shifted towards the light: soft relief
    c = n.noise(n.vm('ADD', q, (4, 9, 2)), 5.5, 7, .62)
    relief = n.m('MAXIMUM', n.m('MINIMUM', n.mul(n.sub(a, b), 3.2), .5), -.5)
    dens = n.ss(.40, .60, n.add(n.mul(a, .8), n.mul(c, .22)))
    # one paler gap behind the tower
    gx, gz = n.sub(n.add(x, .06), n.mul(z, .02)), n.sub(z, .40)
    gap = n.m('EXPONENT', n.mul(n.add(n.mul(gx, gx, 26.0), n.mul(gz, gz, 12.0)), -1.0))
    gap = n.mul(gap, n.ss(.0, .5, y))
    bright = n.add(.017, n.mul(n.sub(1.0, dens), n.add(.026, n.mul(gap, .17))), n.mul(gap, .016), n.mul(relief, n.add(.040, n.mul(gap, .13))))
    bright = n.m('MAXIMUM', bright, .026)
    hor = n.m('EXPONENT', n.mul(n.m('ABSOLUTE', z), -13.0))         # haze at the horizon
    col = n.mix(n.ss(.02, .22, bright), (.62, .86, 1.06), (.74, .92, 1.0))
    front = n.vm('SCALE', col, scale=bright)
    front = n.mix(n.mul(hor, .93), front, tuple(FOGC))
    fl = flash_level(t)
    if fl > 0:
        fx, fz = n.sub(x, .05), n.sub(z, .56)
        g = n.m('EXPONENT', n.mul(n.add(n.mul(fx, fx, 9.0), n.mul(fz, fz, 11.0)), -1.0))
        g = n.mul(g, n.ss(0.0, .3, y), n.add(.35, n.mul(n.sub(1.0, dens), .5), n.mul(relief, .6)), .30 * fl)
        front = n.vm('ADD', front, n.vm('SCALE', (.72, .86, 1.0), scale=g))
    # the sky behind and above the camera is paler: it is the main light, never seen directly
    back = n.mul(n.ss(.35, -.35, y), n.ss(-.05, .5, z))
    top = n.ss(.70, .98, z)
    side = n.add(n.mul(back, .30), n.mul(top, .22))
    front = n.vm('ADD', front, n.vm('SCALE', (.66, .86, 1.0), scale=n.mul(side, n.add(.55, n.mul(c, .9)))))
    bg = n.new('ShaderNodeBackground')
    n.put(bg.inputs[0], front)
    bg.inputs[1].default_value = 1.0
    o = n.new('ShaderNodeOutputWorld')
    w.node_tree.links.new(bg.outputs[0], o.inputs[0])


# ------------------------------------------------------------------ the lighthouse
def tower_mesh(mat):
    nz, na = 640, 760
    z = np.linspace(0, 23.7, nz)
    # denser on the camera side
    g = np.linspace(-1, 1, na, endpoint=False)
    a = -np.pi / 2 + np.pi * (.62 * g + .38 * g**3)
    Z, A = np.meshgrid(z, a, indexing='ij')
    h = np.clip((Z - 1.8) / 20.6, 0, 1)
    R = 4.0 - 1.5 * (1 - (1 - h)**1.6)
    R = np.where(Z < 1.8, 4.65 - .1 * Z, R)
    R = R + .16 * np.exp(-((Z - 21.7) / .16)**2) + .72 * ss(22.1, 23.2, Z)**1.4
    X, Y = np.cos(A), np.sin(A)
    # blocks: courses with staggered joints
    ch = np.where(Z < 1.8, .60, .43)
    row = np.floor(Z / ch)
    nb = 24
    u = A / (2 * np.pi) * nb + (row % 2) * .5 + .21 * np.sin(row * 12.9)
    bi = np.floor(u)
    hsh = lambda i, j, k: np.modf(np.abs(np.sin(i * 127.1 + j * 311.7 + k * 74.7) * 43758.5453))[0]
    fz, fu = np.modf(Z / ch)[0], u - bi
    jz = np.minimum(fz, 1 - fz) * ch
    ju = np.minimum(fu, 1 - fu) * 2 * np.pi * R / nb
    n1 = NA(X * R / 9 + .3, Y * R / 9, Z / 9)
    n2 = NB(X * R / 3.1, Y * R / 3.1, Z / 3.1)
    n3 = NC(X * R / 1.3, Y * R / 1.3, Z / 1.3)
    shaft = Z < 21.4
    joint = (1 - ss(.012, .055 + .012 * n2, np.minimum(jz, ju))) * shaft
    v = hsh(bi % nb, row, 1)
    R = R - .035 * joint + (.022 * (v - .5) + .010 * n2 + .006 * n3) * shaft
    V = np.stack([X * R, Y * R, Z + BASE], -1).reshape(-1, 3)
    # paint
    white = np.array([.62, .62, .58])
    red = np.array([.170, .017, .018])
    stone = np.array([.135, .125, .105])
    rust = np.array([.20, .075, .022])
    c = white * (.84 + .22 * v)[..., None] * (1 + .05 * n1)[..., None]
    band = (Z > 13.4) & (Z < 18.4)
    c = np.where(band[..., None], red * (.8 + .4 * v)[..., None], c)
    worn = .85 * ss(1.15, 1.75, n2 * .62 + n3 * .62 + n1 * .35 + (v > .86) * .55 + joint * .45 - .15 * band + .35 * (1 - ss(2, 11, Z)))
    c = c * (1 - worn[..., None]) + stone * (.55 + .5 * v[..., None]) * worn[..., None]
    c = c * (1 - .42 * joint[..., None])
    # rust and dirt running down
    arc = A * 3.3
    st = NA(arc / 5.0, .37, Z / 60) * .6 + NB(arc / 1.7, .11, Z / 40) * .6
    rs = ss(.55, 1.5, st) * (np.exp(-(23.5 - Z) / 4.2) * 1.2 + .22 * np.exp(-np.maximum(13.4 - Z, 0) / 2.5) * (Z < 13.4))
    dirt = ss(-.1, 1.6, st + .4 * n1) * .30
    for wz, wa in WINDOWS:
        da = (np.angle(np.exp(1j * (A - wa)))) * R
        below = wz - .7 - Z
        rs = rs + .9 * np.exp(-np.maximum(below, 0) / 1.9) * (below > 0) * np.exp(-(da / .34)**2) * ss(-.9, .9, NB(arc / 1.1, .5, Z / 30))
    da = np.angle(np.exp(1j * (A - DOOR_A))) * R
    rs = rs + .7 * np.exp(-np.abs(np.abs(da) - .75) / .16) * (Z < 4.6) * (Z > 1.6)
    c = c * (1 - dirt[..., None] * np.array([.7, .75, .85]))
    rs = np.clip(rs, 0, .92)[..., None]
    c = c * (1 - rs) + rust * rs
    # wet, algae
    wet = np.clip(1 - ss(2.0, 5.4, Z + .8 * n1 + .4 * n2), 0, 1)
    c = c * (1 - .60 * wet[..., None]) + np.array([.018, .024, .008]) * (.55 * wet * ss(-.6, 1, n2))[..., None]
    base = Z < 1.82
    c = np.where(base[..., None], np.array([.030, .029, .025]) * (.6 + .8 * v[..., None]) * (1 - .5 * joint[..., None]), c)
    rough = np.where(base, .28, .55 - .28 * wet + .1 * worn)
    col = np.concatenate([np.clip(c, .002, .9), np.ones_like(Z)[..., None]], -1).reshape(-1, 4)
    mesh_obj('tower', V, grid_faces(nz, na, True)[:, ::-1], mat, True, dict(col=col, rough=rough.ravel()))


WINDOWS = [(20.4, math.radians(-90 - 24)), (20.4, math.radians(-90 + 24)), (16.9, math.radians(-90 - 25)), (10.8, math.radians(-90 + 27))]
DOOR_A = math.radians(-90 + 37)


def tower_parts(M, t):
    b = BASE
    dark, stone, iron, pale = Parts(), Parts(), Parts(), Parts()
    def shaft_r(z):
        h = np.clip((z - 1.8) / 20.6, 0, 1)
        return 4.0 - 1.5 * (1 - (1 - h)**1.6)
    for wz, wa in WINDOWS:
        r = shaft_r(wz)
        P = lambda rr, dz=0, s=0: (math.cos(wa) * rr - math.sin(wa) * s, math.sin(wa) * rr + math.cos(wa) * s, b + wz + dz)
        dark.box(P(r - .12), (.36, .52, .95), wa)
        for s in (-.33, .33):
            stone.box(P(r - .02, 0, s), (.30, .13, 1.15), wa)
        stone.box(P(r + .02, .57), (.36, .84, .15), wa)
        stone.box(P(r + .04, -.57), (.44, .90, .14), wa)
        iron.box(P(r + .075), (.03, .04, .92), wa); iron.box(P(r + .075, .05), (.03, .5, .04), wa)
    r = shaft_r(2.9)
    P = lambda rr, z, s=0: (math.cos(DOOR_A) * rr - math.sin(DOOR_A) * s, math.sin(DOOR_A) * rr + math.cos(DOOR_A) * s, b + z)
    dark.box(P(r - .1, 3.0), (.44, 1.05, 2.3), DOOR_A)
    for s in (-.66, .66):
        stone.box(P(r + .02, 3.0, s), (.5, .24, 2.45), DOOR_A)
    stone.box(P(r + .05, 4.33), (.62, 1.75, .26), DOOR_A)
    for i in range(6):                                   # steps up to the door
        h = 1.8 - .30 * i
        dark.box(P(4.45 + .33 * i, h / 2 - .1), (.40, 1.9, h), DOOR_A)
    # gallery slab, parapet, lantern
    pale.lathe([(3.1, b+23.55), (3.36, b+23.6), (3.40, b+23.70), (3.40, b+23.9), (3.34, b+23.96), (0, b+23.99)], 72)
    pale.lathe([(2.16, b+23.9), (2.16, b+25.05), (2.30, b+25.08), (2.30, b+25.25), (2.0, b+25.27), (0, b+25.28)], 64)
    for k in range(24):
        a = 2 * math.pi * k / 24
        c, s = math.cos(a) * 3.24, math.sin(a) * 3.24
        iron.rod((c, s, b+23.9), (c, s, b+25.1), .030)
    for zz, rr in ((24.35, .018), (24.72, .018), (25.1, .036)):
        iron.ring(3.24, b + zz, rr)
    for k in range(12):
        a = 2 * math.pi * (k + .5) / 12
        c, s = math.cos(a) * 1.93, math.sin(a) * 1.93
        iron.rod((c, s, b+25.2), (c, s, b+27.75), .040)
    for zz in (25.3, 26.1, 26.9, 27.7):
        iron.ring(1.93, b + zz, .032)
    dome = [(2.02, b+27.68), (2.22, b+27.70), (2.24, b+27.82), (2.05, b+27.92)]
    for q in np.linspace(.1, 1, 12):
        dome.append((2.0 * math.cos(q * math.pi / 2)**.85 + .17, b + 27.95 + 1.35 * math.sin(q * math.pi / 2)))
    dome += [(.22, b+29.45), (.34, b+29.58), (.36, b+29.75), (.22, b+29.92), (.05, b+30.0), (.0, b+30.0)]
    pale.lathe(dome, 64)
    for k in range(12):
        a = 2 * math.pi * k / 12
        pts = [(2.0 * math.cos(q * math.pi / 2)**.85 + .19, b + 27.97 + 1.35 * math.sin(q * math.pi / 2)) for q in np.linspace(.08, .97, 9)]
        for (r0, z0), (r1, z1) in zip(pts[:-1], pts[1:]):
            pale.rod((math.cos(a) * r0, math.sin(a) * r0, z0), (math.cos(a) * r1, math.sin(a) * r1, z1), .028, 6)
    iron.rod((0, 0, b+29.9), (0, 0, b+32.0), .032)
    obs = [dark.obj('openings', M['dark']), stone.obj('trim', M['trim']), iron.obj('iron', M['iron']), pale.obj('gallery', M['pale'], False)]
    # smooth the lathed parts by angle
    obs[3].data.polygons.foreach_set('use_smooth', np.full(len(obs[3].data.polygons), True))
    obs[3].data.set_sharp_from_angle(angle=math.radians(38))
    # glass and lens
    gl = Parts(); gl.lathe([(1.90, b+25.3), (1.90, b+27.7)], 12)
    o = gl.obj('glass', M['glass']); o.visible_shadow = False; o.visible_diffuse = False
    ln = Parts(); ln.lathe([(0.0, b+26.0), (.34, b+26.05), (.58, b+26.5), (.64, b+27.0), (.56, b+27.4), (.34, b+27.62), (0.0, b+27.66)], 32)
    o = ln.obj('lens', M['lens'], True); o.visible_shadow = False
    for o in obs[2:4]:
        o.visible_shadow = True


# ------------------------------------------------------------------ the rock
def rock_mesh(mat, t):
    r = np.random.default_rng(SEED + 51)
    N = 430
    x = np.linspace(-13, 13, N)
    X, Y = np.meshgrid(x, x * .95, indexing='ij')
    wx = X + .75 * NA(X / 14, Y / 14, .3) + .22 * NB(X / 5, Y / 5, .7)
    wy = Y + .75 * NB(X / 14, Y / 14, .6) + .22 * NC(X / 5, Y / 5, .2)
    H = np.full_like(X, -9.0)
    ang = np.arange(44) * 2.39996
    rad = 9.0 * np.sqrt((np.arange(44) + .5) / 44)
    for a, q in zip(ang, rad):                          # rounded boulders and ledges
        cx, cy = math.cos(a) * q, math.sin(a) * q * .92
        sx, sy = r.uniform(1.8, 3.6), r.uniform(1.6, 3.0)
        th = r.uniform(0, 3.14)
        top = 3.5 - 3.1 * (q / 9.6)**1.7 + r.uniform(-.55, .45)
        u = ((wx - cx) * math.cos(th) + (wy - cy) * math.sin(th)) / sx
        v = (-(wx - cx) * math.sin(th) + (wy - cy) * math.cos(th)) / sy
        d = (np.abs(u)**2.7 + np.abs(v)**2.7)
        H = np.maximum(H, top + 1.6 * (np.sqrt(np.clip(1 - d, 0, 1)) - 1) - 5 * np.clip(d - 1, 0, 3))
    rr = np.hypot(X, Y / .95)
    H = np.maximum(H, 2.9 - 6.0 * ss(4.5, 11.8, rr + .8 * NA(X / 9, Y / 9, .1)))
    # cracks
    cr = np.abs(NB(X / 11 + .2, Y / 11, .45)) + .25 * np.abs(NC(X / 4, Y / 4, .5))
    H = H - .45 * np.exp(-(cr / .10)**2) * ss(5.0, 5.8, rr) + .10 * NC(X / 3.2, Y / 3.2, .9) + .05 * NA(X / 1.1, Y / 1.1, .4)
    k = 1 - ss(4.9, 6.0, rr)
    H = H * (1 - k) + (BASE + .02 + .05 * NA(X / 2, Y / 2, .2)) * k
    H = np.minimum(H, 4.0)
    H = H - 6 * ss(11.6, 13.0, rr)
    V = np.stack([X, Y, H], -1).reshape(-1, 3)
    a = np.arctan2(Y, X)
    puls = np.zeros_like(X)                             # after a wave the water runs off
    for tb, ba, arc, vm, am in BURSTS:
        q = t - tb - .5
        if 0 < q < 3.2:
            puls = np.maximum(puls, am * math.exp(-q / 1.3) * min(q / .3, 1) * np.exp(-(np.angle(np.exp(1j * (a - math.radians(ba)))) / 1.5)**2))
    run = np.clip(.42 + .75 * puls, 0, 1) * ss(5.6, 7.6, rr) * (1 - .4 * ss(9.5, 11, rr))
    if t > 6.0:
        run = np.maximum(run, .72 * float(ss(6.7, 7.4, t)) * ss(5.2, 7.5, rr))
    rc = np.stack([a * 17 + .5 * NA(X / 7, Y / 7, .8), (rr - 1.6 * t) * .45 + H * .3, np.full_like(X, t * .15)], -1).reshape(-1, 3)
    alg = 1 - ss(.3, 2.2, H)
    mesh_obj('rock', V, grid_faces(N, N), mat, True, dict(run=run.ravel(), rc=rc, algae=alg.ravel()))
    return


# ------------------------------------------------------------------ the sea mesh
def sea_mesh(mat, t):
    fl0 = [T.fields(t) for T in TILES]
    pr0 = Profile(t)
    cy = -60 + 12 * t / 11
    # rows: spacing follows the size of a pixel on the water
    s = S0 + DS * np.arange(NS - 4)
    s = np.concatenate([s[s > cy + 1.6], s[-1] + 1.4**np.arange(1, 24)])
    p, d, _ = pr0.at(np.zeros_like(s), s)
    dist = np.hypot(p[:, 0] - cy, p[:, 1] - 3)
    view = np.stack([p[:, 0] - cy, p[:, 1] - 3], -1) / dist[:, None]
    inc = np.abs(-view[:, 0] * d[:, 1] + view[:, 1] * d[:, 0])
    ds = .00185 * np.maximum(dist, 7) / np.clip(inc, .36, 1) * (1 + (dist / 420)**1.3)
    cnt = np.concatenate([[0], np.cumsum(np.diff(s) / ds[:-1])])
    rows = np.interp(np.arange(0, cnt[-1], 1.0), cnt, s)
    rows = np.append(rows, s[-1])
    prow, _, _ = pr0.at(np.zeros_like(rows), rows)
    w = np.maximum(np.hypot(prow[:, 0] - cy, np.minimum(prow[:, 1] - 3, 70)), 4) * .235 + 1.5
    # smooth the width along the rows so that columns stay continuous
    k = np.ones(41) / 41
    w = np.convolve(np.pad(w, 20, 'edge'), k, 'valid')
    g = np.linspace(-1, 1, 580)
    ext = np.array([1.15, 1.4, 1.9, 2.8, 4.5, 8])
    g = np.concatenate([-ext[::-1], g, ext])
    M, X = np.meshgrid(rows, g, indexing='ij')
    X = X * w[:, None]
    pos, dl, D = water(X, M, t, fl0, pr0)
    h = .012
    p1, _, _ = water(X, M, t + h, [T.fields(t + h) for T in TILES], Profile(t + h))
    vel = (p1 - pos) / h
    sp = np.linalg.norm(vel, axis=-1, keepdims=True)
    vel *= np.minimum(1, 60 / np.maximum(sp, 1e-3))
    # ---- foam cover
    y, z = pos[..., 1], pos[..., 2]
    f = TILES[0].sample(TILES[0].foam(t, .70, .40), X, M, False)[..., 0] * .95
    f = np.maximum(f, TILES[1].sample(TILES[1].foam(t, .62, .5), X, M, False)[..., 0] * .78)
    f = np.maximum(f, TILES[2].sample(TILES[2].foam(t, .55, .5), X, M, False)[..., 0] * .62)
    old = NA(X / 95 + .1, M / 95, t * .012) * .5 + NB(X / 33, M / 60, .3 + t * .02) * .35      # old foam, drifting in long bands
    f = np.maximum(f, .43 + .24 * old)
    big = ss(5, 22, prof_z(pr0, X, M))
    # big wave: long torn streaks that hang down the face
    sx = X + 2.6 * NA(X / 60, M / 45, .2) + 1.0 * NB(X / 17, M / 15, .4)
    ridge = lambda n, k: np.clip(1 - np.abs(n) * k, 0, 1)
    s1 = ridge(NB(sx / 46, M / 260, .15), 6.5) * ss(-.5, .9, NC(X / 40, M / 50, .3))
    s2 = ridge(NC(sx / 21, M / 150, .55), 4.5) * ss(-.2, 1.2, NA(X / 25, M / 34, .7))
    s3 = ridge(NA(sx / 33 + M / 190, M / 90, .85), 5.5) * ss(.0, 1.2, NB(X / 30, M / 30, .1))
    face = np.clip(.30 + .10 * old + .62 * s1 + .45 * s2 + .45 * s3, 0, .92)
    f = f * (1 - big) + np.maximum(face, f * .55) * big
    # crest: thick, with tongues that fall down the face
    on = float(ss(3.9, 5.6, t))
    tl = 5 + 11 * np.clip(NB(X / 23, .3, t * .05) + .5 * NC(X / 7, .6, t * .1), 0, 2.2) + 14 * float(ss(6.2, 7.2, t))
    cover = np.where(dl < 0, 1 - np.clip(-dl / tl, 0, 1)**.8, 1 - .75 * ss(3, 24, dl))
    f = np.maximum(f, on * cover * (.88 + .16 * NA(X / 8, M / 8, .6)))
    # broken water around the rock, and trails of it drifting to the camera
    rr = np.hypot(X, M * 1.06)
    ring = np.exp(-np.maximum(rr - 10.6, 0) / np.clip(4.4 + 1.6 * NA(X / 21, M / 21, t * .05), 1.2, 8)) * (.88 + .16 * NB(X / 9, M / 9, t * .1))
    trail = np.exp(-(X / 11)**2) * ss(-46, -10, M) * (M < 0) * (.55 + .16 * NC(X / 13, (M + 1.3 * t) / 20, .2))
    f = np.maximum(f, np.maximum(ring, trail) * (1 - big))
    # after the impact everything near the tower is white water
    if t > 6.7:
        e = float(ss(6.8, 7.6, t))
        f = np.maximum(f, e * (.80 + .12 * NB(X / 12, M / 12, t * .3) - .30 * ss(12, 42, np.abs(z - 4) + .2 * np.abs(X))) * ss(-14 - 40 * max(t - 7.4, 0), 2 - 30 * max(t - 7.4, 0), y))
    # thin lip that lets light through
    thin = np.exp(-((dl + 7) / 9.0)**2) * float(ss(4.3, 6.0, t)) * (.72 + .22 * NA(X / 30, M / 30, .9))
    thin = np.clip(thin + .16 * ss(.5, 1.7, D[..., 2]), 0, 1)
    nr, nc = X.shape
    mc = np.stack([X, M, np.zeros_like(X)], -1)
    print(f'  sea {nr}x{nc}  crest z={pos[..., 2].max():.1f}', flush=True)
    return mesh_obj('sea', pos.reshape(-1, 3), grid_faces(nr, nc)[:, ::-1], mat, True,
                    dict(mc=mc.reshape(-1, 3), foam=np.clip(f, 0, 1).ravel(), thin=thin.ravel(), lipf=thin.ravel() * 0, velocity=vel.reshape(-1, 3)))


def prof_z(pr, X, M):
    return pr.at(X, M)[0][..., 1]


# ------------------------------------------------------------------ rain
def rain(t):
    r = np.random.default_rng(SEED + 71)
    cam, _, _ = cam_state(t)
    bd, lv = beam_dir(t), lamp_level(t)
    V, Fc, C, n0 = [], [], [], 0
    for lo, hi, n, L, wd, al in (((-5, -57, 0), (5, -42, 14), 260, .30, .0022, .13),
                                 ((-13, -44, 0), (13, -14, 46), 2600, .42, .0075, .12),
                                 ((-19, -14, 0), (19, 22, 66), 5200, .55, .016, .11)):
        lo, hi = np.array(lo, float), np.array(hi, float)
        p0 = r.random((n, 3))
        vel = np.array([-3.4, -2.0, -10.5]) * r.uniform(.85, 1.15, (n, 1)) + r.normal(0, .25, (n, 3))
        p = lo + np.mod(p0 * (hi - lo) + vel * t, hi - lo)
        a = r.uniform(.3, 1, n) * al
        u = vel / np.linalg.norm(vel, axis=1, keepdims=True)
        LL = L * r.uniform(.6, 1.4, (n, 1))
        s = np.cross(u, p - cam); s /= np.linalg.norm(s, axis=1, keepdims=True)
        s *= wd * r.uniform(.6, 1.2, (n, 1))
        q = np.stack([p - s, p + s, p + s + u * LL, p - s + u * LL], 1)
        d = p - LAMP
        dl = np.linalg.norm(d, axis=1)
        inb = ss(math.cos(math.radians(9.5)), math.cos(math.radians(4)), d @ bd / dl) * lv / (1 + dl / 16)
        halo = lv * .9 / (1 + (dl / 2.5)**2)
        c = np.array([.17, .22, .25]) * (1 + 1 * flash_level(t)) + (inb * 2.4 + halo)[:, None] * WARM
        ok = np.hypot(p[:, 0], p[:, 1]) > tower_r(p[:, 2]) + .3
        q, c, a = q[ok], c[ok], np.clip(a + inb * .35, 0, .6)[ok]
        V.append(q.reshape(-1, 3)); C.append(np.repeat(np.concatenate([c * a[:, None], a[:, None]], 1), 4, 0))
        Fc.append(np.arange(len(q) * 4).reshape(-1, 4) + n0); n0 += len(q) * 4
    m, n = material('rain')
    tr = n.new('ShaderNodeBsdfTransparent')
    n.put(tr.inputs[0], n.comb(*[n.sub(1.0, n.attr('ra'))] * 3))
    n.out(n.adds(tr.outputs[0], n.emit(n.attr('rcol', 'Color'), 1.0)))
    C = np.concatenate(C)
    o = mesh_obj('rain', np.concatenate(V), np.concatenate(Fc), m, False,
                 dict(rcol=np.concatenate([C[:, :3], np.ones((len(C), 1))], 1), ra=C[:, 3]))
    for k in ('visible_shadow', 'visible_diffuse', 'visible_glossy', 'visible_transmission'):
        setattr(o, k, False)


def camera_only(o):
    for k in ('visible_shadow', 'visible_diffuse', 'visible_glossy', 'visible_transmission', 'visible_volume_scatter'):
        setattr(o, k, False)


# ------------------------------------------------------------------ foam and dark water over the lens
def lens_water(t, cam):
    if t < 9.3:
        return
    hh = .5 * math.tan(math.radians(29)) * 1.08
    hw = hh * RX / RY * 1.1
    m, n = material('lens water')
    uv = n.new('ShaderNodeTexCoord').outputs['Object']
    x, y, z = n.sep(uv)[0:3]
    q = t - 9.3
    p = n.comb(n.mul(x, 8.0), n.add(n.mul(y, 2.9), 1.6 * q + .5 * q * q), .55 * q)
    wp = n.vm('SCALE', n.vm('SUBTRACT', n.noise(p, 1.5, 4, .6, color=True), (.5, .5, .5)), scale=.42)
    p2 = n.vm('ADD', p, wp)
    a = n.noise(p2, 1.3, 6, .62)
    rd = n.sub(1.0, n.m('ABSOLUTE', n.mul(n.sub(n.noise(p2, 2.6, 6, .6), .5), 5.5)))
    fi = n.noise(p2, 14.0, 5, .7)
    v = n.m('DIVIDE', y, hh)                                   # -1 bottom, 1 top
    prog = float(np.interp(t, [9.3, 9.85], [-1.6, 1.7]))
    al = n.ss(-.12, .30, n.add(prog, n.mul(v, -.55), n.mul(n.sub(a, .5), 2.6), -.15))
    dk = float(ss(10.0, 10.9, t))
    lo = n.noise(n.vm('ADD', p, (3, 1, 5)), .7, 3, .5)          # broad light and dark masses behind the foam
    fo = n.ss(.30 + .40 * dk, 1.12 + .30 * dk, n.add(n.mul(rd, .20), n.mul(a, .62), n.mul(lo, .62), n.mul(n.sub(fi, .5), .85), -.13))
    c = n.mix(fo, (.010, .026, .028), (.25, .325, .345))
    c = n.mix(n.mul(n.ss(.35, .7, lo), .35), c, (.085, .125, .135))
    tr = n.new('ShaderNodeBsdfTransparent')
    n.out(n.mixs(al, tr.outputs[0], n.emit(c, 1.0 - .55 * dk)))
    o = mesh_obj('lens', [(-hw, -hh, 0), (hw, -hh, 0), (hw, hh, 0), (-hw, hh, 0)], [[0, 1, 2, 3]], m, False)
    from mathutils import Matrix
    o.parent = cam
    o.matrix_local = Matrix.Translation((0, 0, -.5))
    camera_only(o)


# ------------------------------------------------------------------ one frame
def setup_render(pct):
    sc = bpy.context.scene
    engines = [e.identifier for e in type(sc.render).bl_rna.properties['engine'].enum_items]
    try:
        sc.render.engine = 'CYCLES'
    except TypeError as e:
        raise RuntimeError(f'Cycles is not available, engines: {engines}') from e
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'METAL'
    prefs.get_devices()
    gpus = [d for d in prefs.devices if d.type == 'METAL']
    if not gpus:
        raise RuntimeError('No Metal GPU found')
    for d in prefs.devices:
        d.use = d.type == 'METAL'
    c = sc.cycles
    c.device = 'GPU'
    c.samples = 48
    c.use_adaptive_sampling = True
    c.adaptive_threshold = .03
    c.adaptive_min_samples = 24
    c.use_denoising = True
    c.denoiser = 'OPENIMAGEDENOISE'
    c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    c.denoising_prefilter = 'ACCURATE'
    c.denoising_use_gpu = True
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces = 4, 1, 3
    c.transmission_bounces, c.volume_bounces, c.transparent_max_bounces = 2, 0, 24
    c.caustics_reflective = c.caustics_refractive = False
    c.sample_clamp_indirect, c.sample_clamp_direct = 3, 0
    c.volume_biased = True
    c.volume_step_rate = 1.0
    c.volume_max_steps = 256
    c.seed = SEED
    c.use_auto_tile = False
    r = sc.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = RX, RY, pct
    r.pixel_aspect_x = r.pixel_aspect_y = 1
    r.fps, r.fps_base = FPS, 1
    r.use_motion_blur, r.motion_blur_shutter = True, .5
    r.motion_blur_position = 'CENTER'
    r.use_persistent_data = False
    r.image_settings.file_format = 'PNG'
    r.image_settings.color_mode = 'RGB'
    r.image_settings.color_depth = '8'
    r.use_stamp = False
    r.film_transparent = False
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.frame_start, sc.frame_end = 1, LAST


def compositor():
    """soft halo of the lamp in the wet air"""
    sc = bpy.context.scene
    ng = bpy.data.node_groups.new('post', 'CompositorNodeTree')
    ng.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    rl = ng.nodes.new('CompositorNodeRLayers')
    gl = ng.nodes.new('CompositorNodeGlare')
    gl.inputs['Type'].default_value = 'Bloom'
    gl.inputs['Threshold'].default_value = 1.0
    gl.inputs['Strength'].default_value = .55
    gl.inputs['Size'].default_value = .55
    out = ng.nodes.new('NodeGroupOutput')
    ng.links.new(rl.outputs['Image'], gl.inputs['Image'])
    ng.links.new(gl.outputs['Image'], out.inputs[0])
    sc.compositing_node_group = ng
    sc.render.use_compositing = True


def build(frame, tmp):
    from mathutils import Vector
    sc = bpy.context.scene
    t = (frame - 1) / FPS
    clear_datablocks()
    sc.frame_set(frame)
    world(t)
    cd = bpy.data.cameras.new('cam')
    cam = link(bpy.data.objects.new('cam', cd))
    cd.sensor_fit = 'VERTICAL'
    cd.angle_y = math.radians(58)
    cd.clip_start, cd.clip_end = .05, 20000
    cam.rotation_mode = 'QUATERNION'
    for f in (frame - 1, frame - .5, frame, frame + .5, frame + 1):
        cam.matrix_basis = cam_matrix((f - 1) / FPS)
        cam.keyframe_insert('location', frame=f); cam.keyframe_insert('rotation_quaternion', frame=f)
    sc.camera = cam
    sc.frame_set(frame)
    lv = lamp_level(t)
    # ---- lights
    sun = bpy.data.lights.new('sky key', 'SUN')            # broad cloud light from behind the camera, no visible sun
    sun.energy, sun.angle, sun.color = .42 * (1 + .4 * flash_level(t)), math.radians(70), (.70, .87, 1.0)
    so = link(bpy.data.objects.new('sky key', sun))
    so.rotation_mode = 'QUATERNION'
    so.rotation_quaternion = Vector((.45, .55, -1.0)).to_track_quat('-Z', 'Y')
    if lv > 0:
        sp = bpy.data.lights.new('beam', 'SPOT')
        sp.energy, sp.color, sp.shadow_soft_size = 75000 * lv, (1.0, .56, .22), .35
        sp.spot_size, sp.spot_blend = math.radians(25), 1.0
        o = link(bpy.data.objects.new('beam', sp))
        o.location = LAMP + beam_dir(t) * 2.3
        o.rotation_mode = 'QUATERNION'
        o.rotation_quaternion = Vector(beam_dir(t)).to_track_quat('-Z', 'Y')
        pl = bpy.data.lights.new('lamp', 'POINT')
        pl.energy, pl.color, pl.shadow_soft_size = 330 * lv, (1.0, .56, .22), .5
        link(bpy.data.objects.new('lamp', pl)).location = LAMP
    # ---- materials
    M = dict(dark=mat_simple('dark', (.010, .010, .011), .35), trim=mat_simple('trim', (.26, .25, .22), .55),
             iron=mat_simple('iron', (.050, .048, .045), .45), pale=mat_simple('pale', (.36, .37, .36), .42))
    m, n = material('glass')
    tr = n.new('ShaderNodeBsdfTransparent'); tr.inputs[0].default_value = (.86, .88, .86, 1)
    gls = n.new('ShaderNodeBsdfGlossy'); gls.inputs['Roughness'].default_value = .06
    n.out(n.adds(n.mixs(.10, tr.outputs[0], gls.outputs[0]), n.emit(tuple(WARM), .055 * lv)))
    M['glass'] = m
    m, n = material('lens')
    z = n.sep(n.new('ShaderNodeNewGeometry').outputs['Position'])[2]
    core = n.m('EXPONENT', n.mul(n.m('POWER', n.m('ABSOLUTE', n.m('DIVIDE', n.sub(z, float(LAMP[2])), .42)), 2.0), -1.0))
    rib = n.add(.7, n.mul(n.m('SINE', n.mul(z, 48.0)), .3))
    n.out(n.adds(n.emit((1.0, .62, .27), n.mul(n.add(.8, n.mul(core, 14.0)), rib, max(lv, .0))), n.bsdf((.05, .05, .05), .1)))
    M['lens'] = m
    # ---- objects
    tower_mesh(mat_vcol('stone'))
    tower_parts(M, t)
    rock_mesh(mat_rock(t), t)
    sea_mesh(mat_water(t), t)
    rain(t)
    if lv > 0:
        x = np.linspace(1.7, BEAM_LEN, 12)
        a = np.linspace(0, 2 * np.pi, 40, endpoint=False)
        R = (x * BEAM_TAN + .55) * 1.02
        V = np.stack([np.repeat(x[:, None], 40, 1), R[:, None] * np.cos(a), R[:, None] * np.sin(a)], -1).reshape(-1, 3)
        V = np.concatenate([V, [[x[0], 0, 0], [x[-1], 0, 0]]])
        f = grid_faces(12, 40, True)
        f = np.concatenate([np.stack([f[:, 0], f[:, 1], f[:, 2]], 1), np.stack([f[:, 0], f[:, 2], f[:, 3]], 1),
                            [[480, (i + 1) % 40, i] for i in range(40)], [[481, 440 + i, 440 + (i + 1) % 40] for i in range(40)]])
        o = mesh_obj('beam air', V, f, mat_beam(t), False)
        o.location = LAMP
        o.rotation_euler = (0, 0, math.radians(18 * t))
        camera_only(o)
    ww = white_water(t)
    pc = bpy.data.pointclouds.new('drops')
    pc.resize(len(ww['p']))
    attr(pc, 'position', 'FLOAT_VECTOR', 'POINT', ww['p'])
    attr(pc, 'radius', 'FLOAT', 'POINT', ww['r'])
    attr(pc, 'velocity', 'FLOAT_VECTOR', 'POINT', ww['v'])
    attr(pc, 'col', 'FLOAT_COLOR', 'POINT', np.concatenate([ww['col'], np.ones((len(ww['p']), 1))], 1))
    pc.materials.append(mat_white_water())
    o = link(bpy.data.objects.new('drops', pc))
    o.visible_diffuse = o.visible_shadow = False
    path = os.path.join(tmp, f'mist_{frame:04d}.vdb')
    grids = []
    for name in ('dens', 'lit', 'warm'):
        gr = openvdb.FloatGrid()
        a = ww[name] if name == 'dens' else np.where(ww['dens'] > .002, ww[name], 0)
        a = np.where(ww['dens'] > .002, a, 0).astype(F32)
        gr.copyFromArray(a, tolerance=0.0)
        gr.transform = openvdb.createLinearTransform([[ww['vox'], 0, 0, 0], [0, ww['vox'], 0, 0], [0, 0, ww['vox'], 0],
                                                      [*(float(q) + ww['vox'] / 2 for q in ww['lo']), 1]])
        gr.name = {'dens': 'density'}.get(name, name)
        gr.gridClass = openvdb.GridClass.FOG_VOLUME
        grids.append(gr)
    openvdb.write(path, grids=grids)
    vol = bpy.data.volumes.new('mist')
    vol.filepath = path
    vol.materials.append(mat_mist(t))
    vol.render.step_size = max(.42, ww['vox'] * 1.8)
    o = link(bpy.data.objects.new('mist', vol))
    camera_only(o)
    if not vol.grids.load():
        raise RuntimeError('mist volume failed to load: ' + vol.grids.error_message)
    lens_water(t, cam)
    sc.cycles.samples = 48 if t < 7.2 else 32       # dense spray is almost free of noise, spend less there
    print(f"  drops {len(ww['p'])}  mist {ww['dens'].shape} voxel {ww['vox']:.2f}", flush=True)
    # exposure: the picture darkens smoothly at the end
    sc.view_settings.exposure = EXPOSURE - 7.5 * min(max(t - 10.0, 0) / .79, 1)**2
    return path


EXPOSURE = .55


def main():
    if '--' not in sys.argv:
        raise RuntimeError('usage: blender --background --factory-startup --python scene.py -- START END')
    a = sys.argv[sys.argv.index('--') + 1:]
    if len(a) < 2:
        raise RuntimeError('give START and END frame numbers')
    start, end = int(a[0]), int(a[1])
    pct = int(a[2]) if len(a) > 2 else 100
    if not 1 <= start <= end <= LAST:
        raise RuntimeError(f'frames must satisfy 1 <= START <= END <= {LAST}')
    out = os.path.join(HERE, 'frames' if pct == 100 else 'frames_test')
    os.makedirs(out, exist_ok=True)
    setup_render(pct)
    compositor()
    with tempfile.TemporaryDirectory(prefix='lighthouse_') as tmp:
        for f in range(start, end + 1):
            path = os.path.join(out, f'{f:04d}.png')
            if os.path.exists(path):
                print(f'frame {f}: exists, skipped', flush=True)
                continue
            t0 = time.time()
            vdb = build(f, tmp)
            t1 = time.time()
            part = os.path.join(tmp, f'{f:04d}.png')
            bpy.context.scene.render.filepath = part
            res = bpy.ops.render.render(write_still=True)
            if 'FINISHED' not in res or not os.path.exists(part):
                raise RuntimeError(f'frame {f} did not render')
            with open(part, 'rb') as src, open(path + '.part', 'wb') as dst:
                dst.write(src.read())
            os.replace(path + '.part', path)
            os.remove(part); os.remove(vdb)
            print(f'frame {f}: build {t1 - t0:.1f}s render {time.time() - t1:.1f}s', flush=True)


if __name__ == '__main__':
    try:
        main()
    except BaseException as e:
        import traceback
        traceback.print_exc()
        print(f'ERROR: {e}', file=sys.stderr, flush=True)
        sys.stdout.flush()
        os._exit(1)
