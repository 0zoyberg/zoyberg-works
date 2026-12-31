#!/usr/bin/env python3
"""
STORM LIGHTHOUSE - an 11 second film made entirely in code (Blender 5.3).

    blender --background --factory-startup --python scene.py -- START END

Writes frames/0001.png ... frames/0264.png next to this file and skips frames
that already exist.  Every frame is a pure function of its number, so frames
can be rendered alone and in any order.

How one frame is made
  1. numpy builds the sea + giant wave as one continuous surface (FFT ocean and
     a breaking-wave profile), plus the running water on the rock and the sky.
  2. Cycles renders sea, wave, rock, tower and sky (Metal GPU, OpenImageDenoise,
     motion blur, shutter 0.5).
  3. Cycles renders a second, 1-sample distance picture at double resolution.
  4. Spray, mist, rain and the light beam are point-rendered in linear light:
     millions of ballistic drops, tested against the distance picture so that
     they are hidden correctly by tower, rock and water.
  5. Lens water, bloom and grain; AgX; PNG.

Optional environment variables, for tests only:
  SCENE_DEVICE=CPU    render on the CPU instead of Metal
  SCENE_SCALE=50      picture size in percent
  SCENE_SPP=32        Cycles samples
  SCENE_DROPS=0.3     fraction of the spray drops
"""
import math
import os
import sys
import tempfile
import time
import traceback

import bpy
import numpy as np

# ----------------------------------------------------------------------------
#  SETTINGS
# ----------------------------------------------------------------------------
FPS, N_FRAMES = 24, 264
RES_X, RES_Y = 540, 1350
VFOV = math.radians(58.0)
SHUTTER = 0.5
SEED = 7031

ENV = os.environ
SCALE = float(ENV.get("SCENE_SCALE", "100")) / 100.0
SPP = int(ENV.get("SCENE_SPP", "64"))
DROPS = float(ENV.get("SCENE_DROPS", "1.0"))
DEVICE = ENV.get("SCENE_DEVICE", "METAL").upper()
W, H = int(round(RES_X * SCALE)), int(round(RES_Y * SCALE))
FPX = (H / 2) / math.tan(VFOV / 2)              # focal length in pixels

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(HERE, "frames")

F32 = np.float32
FOOT = 3.4                                      # Z of the tower's foot on the rock
LAMP = np.array([0.0, 0.0, FOOT + 25.45], F32)  # centre of the lamp
WARM = np.array([1.0, 0.56, 0.22], F32)         # about 3000 K, linear Rec.709
FOG = np.array([0.046, 0.066, 0.083], F32)      # colour of distant air
FOG_DENS = 0.0021                               # per metre
WIND = np.array([-7.5, -5.0, 0.0], F32)         # m/s, for spray and rain


def frame_time(frame):
    return (frame - 1) / FPS


# ----------------------------------------------------------------------------
#  SMALL MATHS
# ----------------------------------------------------------------------------
def sstep(a, b, x):
    x = np.clip((x - a) / (b - a), 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


def lerp(a, b, k):
    return a + (b - a) * k


def key(t, times, values):
    """Smooth monotone interpolation of keyframes (PCHIP)."""
    x, y = np.asarray(times, float), np.asarray(values, float)
    h, d = np.diff(x), np.diff(y) / np.diff(x)
    m = np.zeros_like(y)
    for i in range(1, len(x) - 1):
        if d[i - 1] * d[i] > 0:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])
    m[0], m[-1] = d[0], d[-1]
    t = np.clip(t, x[0], x[-1])
    i = np.clip(np.searchsorted(x, t, side="right") - 1, 0, len(x) - 2)
    s = (t - x[i]) / h[i]
    return ((1 + 2 * s) * (1 - s) ** 2 * y[i] + s * (1 - s) ** 2 * h[i] * m[i]
            + s * s * (3 - 2 * s) * y[i + 1] + s * s * (s - 1) * h[i] * m[i + 1])


def spectral_noise(n, beta, seed, kmin=1.0, kmax=None, aniso=(1.0, 1.0)):
    """Tileable n x n noise with a power-law spectrum, mean 0, deviation 1."""
    rng = np.random.default_rng(seed)
    kx = np.fft.fftfreq(n, 1 / n)[None, :] * aniso[0]
    ky = np.fft.fftfreq(n, 1 / n)[:, None] * aniso[1]
    k = np.hypot(kx, ky)
    amp = np.where(k >= kmin, np.maximum(k, 1e-6) ** (-beta), 0.0)
    if kmax:
        amp *= np.exp(-(k / kmax) ** 2)
    f = np.fft.fft2(rng.standard_normal((n, n))) * amp
    r = np.fft.ifft2(f).real
    r -= r.mean()
    return (r / r.std()).astype(F32)


def samp(tile, u, v):
    """Bilinear, wrapping lookup. tile[row=v, col=u], one tile = 1 x 1."""
    n, m = tile.shape[0], tile.shape[1]
    x, y = np.asarray(u, F32) * m, np.asarray(v, F32) * n
    xf, yf = np.floor(x), np.floor(y)
    fx, fy = x - xf, y - yf
    ix, iy = xf.astype(np.int64) % m, yf.astype(np.int64) % n
    jx, jy = ix + 1, (iy + 1) % n
    jx[jx == m] = 0
    flat = tile.reshape((n * m,) + tile.shape[2:])
    if tile.ndim == 3:
        fx, fy = fx[..., None], fy[..., None]
    a = flat[iy * m + ix]
    b = flat[iy * m + jx]
    a = a + (b - a) * fx
    c = flat[jy * m + ix]
    d = flat[jy * m + jx]
    c = c + (d - c) * fx
    return a + (c - a) * fy


def equalize(a):
    """Rank-equalise to a uniform 0..1 distribution."""
    r = np.empty(a.size, F32)
    r[np.argsort(a, axis=None, kind="stable")] = np.linspace(0, 1, a.size, dtype=F32)
    return r.reshape(a.shape)


def worley(u, v, n, seed):
    """Tileable cellular noise with n x n cells: F1, F2 and the cell number."""
    rng = np.random.default_rng(seed)
    jx, jy = rng.random((n, n)).astype(F32), rng.random((n, n)).astype(F32)
    x, y = (u % 1.0) * n, (v % 1.0) * n
    cx, cy = np.floor(x).astype(np.int32), np.floor(y).astype(np.int32)
    f1 = np.full(x.shape, 9.0, F32)
    f2 = np.full(x.shape, 9.0, F32)
    ident = np.zeros(x.shape, np.int32)
    for oy in (-1, 0, 1):
        for ox in (-1, 0, 1):
            gx, gy = cx + ox, cy + oy
            wx, wy = gx % n, gy % n
            d = np.hypot(gx + jx[wy, wx] - x, gy + jy[wy, wx] - y)
            near = d < f1
            f2 = np.where(near, f1, np.minimum(f2, d))
            ident = np.where(near, wy * n + wx, ident)
            f1 = np.where(near, d, f1)
    return f1, f2, ident


def gauss_blur(img, sigma):
    """Gaussian blur of H x W (x C) with clean borders, by FFT."""
    if sigma < 0.3:
        return img
    p = int(sigma * 3) + 2
    pad = np.pad(img, ((p, p), (p, p)) + ((0, 0),) * (img.ndim - 2), mode="edge")
    fy = np.fft.fftfreq(pad.shape[0])[:, None]
    fx = np.fft.rfftfreq(pad.shape[1])[None, :]
    g = np.exp(-2 * (math.pi * sigma) ** 2 * (fx * fx + fy * fy)).astype(F32)
    if img.ndim == 3:
        g = g[..., None]
    f = np.fft.rfft2(pad.astype(F32), axes=(0, 1)) * g
    r = np.fft.irfft2(f, s=pad.shape[:2], axes=(0, 1)).astype(F32)
    return r[p:-p, p:-p]


# ----------------------------------------------------------------------------
#  CAMERA
# ----------------------------------------------------------------------------
def camera_pose(t):
    """Camera position and its right / up / forward axes."""
    k = t / 11.0
    y = -60.0 + 12.0 * k
    z = 3.0 + 0.27 * math.sin(2 * math.pi * t / 5.3 + 0.6) + 0.12 * math.sin(2 * math.pi * t / 3.1 + 2.0)
    pos = np.array([0.0, y, z])
    fwd = np.array([0.0, 0.0, 18.0]) - pos
    fwd /= np.linalg.norm(fwd)
    right = np.cross(fwd, [0, 0, 1.0])
    right /= np.linalg.norm(right)
    up = np.cross(right, fwd)
    roll = math.radians(1.05 * math.sin(2 * math.pi * t / 6.1 + 0.4) + 0.4 * math.sin(2 * math.pi * t / 3.7 + 1.0))
    yaw = pitch = 0.0
    q = t - 6.8
    if 0.0 <= q < 1.0:
        a = math.radians(0.95) * math.exp(-q / 0.30) * (1 - q) * min(1.0, q / 0.04)
        yaw = a * (0.8 * math.sin(41 * q) + 0.5 * math.sin(67 * q + 1.0))
        pitch = a * (1.0 * math.sin(47 * q + 0.7) + 0.5 * math.sin(73 * q + 2.0))
        roll += a * 0.8 * math.sin(37 * q + 2.1)
    fwd = fwd + right * yaw + up * pitch
    fwd /= np.linalg.norm(fwd)
    right = np.cross(fwd, up)
    right /= np.linalg.norm(right)
    up = np.cross(right, fwd)
    c, s = math.cos(roll), math.sin(roll)
    right, up = right * c + up * s, up * c - right * s
    return pos, right, up, fwd


def project(P, pose):
    """World points -> pixel x, pixel y (from the top), depth along the axis."""
    pos, r, u, f = pose
    d = P - pos.astype(F32)
    z = d @ f.astype(F32)
    iz = FPX / np.maximum(z, 0.05)
    return W / 2 + (d @ r.astype(F32)) * iz, H / 2 - (d @ u.astype(F32)) * iz, z


# ----------------------------------------------------------------------------
#  OCEAN (FFT, choppy waves)
# ----------------------------------------------------------------------------
class OceanTile:
    """One periodic patch of sea; its size does not divide the other patches."""

    def __init__(self, size, n, lam_max, lam_min, rms, chop, seed, spread=2.0, slope=4.0):
        rng = np.random.default_rng(seed)
        self.size, self.n, self.chop = size, n, chop
        k1 = 2 * math.pi * np.fft.fftfreq(n, size / n)
        self.kx, self.ky = np.meshgrid(k1, k1)
        k = np.hypot(self.kx, self.ky)
        k[0, 0] = 1.0
        kp = 2 * math.pi / (lam_max * 0.62)
        spec = k ** (-slope) * np.exp(-1.25 * (kp / k) ** 2)
        cosd = (-self.ky * 0.94 + self.kx * -0.34) / k         # storm runs to -Y, a little to -X
        spec *= 0.08 + np.clip(cosd, 0, 1) ** spread + 0.04 * np.clip(-cosd, 0, 1)
        spec[(k > 2 * math.pi / lam_min) | (k < 2 * math.pi / lam_max * 0.8)] = 0
        spec[0, 0] = 0
        g = rng.standard_normal((n, n)) + 1j * rng.standard_normal((n, n))
        self.h0 = g * np.sqrt(spec)
        self.om = np.sqrt(9.81 * k)
        self.k = k
        self.gain = 1.0
        self.gain = rms / self.height(0.0).std()

    def _h(self, t):
        e = np.exp(-1j * self.om * t)
        return self.h0 * e * self.gain

    def height(self, t):
        return (np.fft.ifft2(self._h(t)).real * self.n).astype(F32)

    def fields(self, t):
        """n x n x 3 displacement, and the Jacobian of the horizontal motion."""
        h = self._h(t)
        ik = 1j / self.k
        f = lambda a: np.fft.ifft2(a).real * self.n
        dx, dy = f(ik * self.kx * h), f(ik * self.ky * h)
        jxx = 1 - self.chop * f(self.kx * self.kx / self.k * h)
        jyy = 1 - self.chop * f(self.ky * self.ky / self.k * h)
        jxy = -self.chop * f(self.kx * self.ky / self.k * h)
        disp = np.stack([self.chop * dx, self.chop * dy, f(h)], -1).astype(F32)
        return disp, (jxx * jyy - jxy * jxy).astype(F32)

    def foam(self, t):
        """Foam that is born where the crests fold and fades over seconds."""
        acc = np.zeros((self.n, self.n), F32)
        for i, (dt, w) in enumerate(((0.0, 1.0), (0.45, 0.85), (1.0, 0.66), (1.8, 0.48), (2.8, 0.32), (4.2, 0.2))):
            _, j = self.fields(t - dt)
            acc = np.maximum(acc, w * np.clip((0.52 - j) * 1.9, 0, 1).astype(F32))
        return acc


# ----------------------------------------------------------------------------
#  THE GIANT WAVE
#  A cross-section y(xi), z(xi), blended through four stages:
#     A smooth swell -> B steep face -> C plunging lip -> D running white bore
#  xi is fixed to the surface, so every detail travels with the water.
# ----------------------------------------------------------------------------
L0 = 60.0
XI = np.array([-2.4, -1.35, -0.92, -0.66, -0.48, -0.36, -0.26, -0.18, -0.12, -0.075, -0.04, -0.015, 0.0, 0.2, 0.55, 1.1, 2.1])
PROF = {
    "A": (XI, np.array([0, 0.004, 0.02, 0.06, 0.15, 0.30, 0.49, 0.68, 0.83, 0.92, 0.97, 0.995, 1.0, 0.86, 0.50, 0.16, 0.0])),
    "B": (np.array([-2.4, -1.3, -0.82, -0.53, -0.35, -0.235, -0.16, -0.112, -0.083, -0.064, -0.045, -0.022, 0.0, 0.2, 0.55, 1.1, 2.1]),
          np.array([0, 0.0, -0.012, 0.015, 0.09, 0.22, 0.39, 0.56, 0.71, 0.83, 0.915, 0.973, 1.0, 0.93, 0.66, 0.28, 0.0])),
    "C": (np.array([-2.4, -1.25, -0.76, -0.44, -0.205, -0.07, 0.005, 0.03, -0.01, -0.12, -0.28, -0.19, -0.04, 0.2, 0.55, 1.1, 2.1]),
          np.array([0, -0.004, -0.03, -0.008, 0.055, 0.17, 0.345, 0.53, 0.70, 0.80, 0.70, 0.90, 1.0, 0.95, 0.72, 0.36, 0.02])),
    "D": (np.array([-2.4, -1.1, -0.62, -0.37, -0.30, -0.265, -0.24, -0.215, -0.185, -0.15, -0.105, -0.055, 0.0, 0.3, 0.7, 1.3, 2.2]),
          np.array([0, 0.0, 0.0, 0.03, 0.16, 0.33, 0.50, 0.65, 0.78, 0.875, 0.94, 0.98, 1.0, 0.97, 0.9, 0.75, 0.6])),
}


def _tables():
    q = np.linspace(XI[0], XI[-1], 6000)
    j = np.interp(q, XI, np.arange(len(XI)))
    tab = {}
    kern = np.hanning(521)
    kern /= kern.sum()
    for name, (py, pz) in PROF.items():
        out = []
        for a in (py, pz):
            # smooth in the index domain: rounds the corners of the polyline
            jj = np.linspace(0, len(XI) - 1, 6000)
            cj = np.interp(jj, np.arange(len(XI)), a)
            pad = np.pad(cj, 800, mode="reflect", reflect_type="odd")
            for _ in range(3):
                pad = np.convolve(pad, kern, mode="same")
            c = np.interp(j, jj, pad[800:-800])
            out.append(c.astype(F32))
        tab[name] = out
    seg = [np.hypot(np.diff(tab[k][0]), np.diff(tab[k][1])) for k in "BC"]        # length of the skin of the wave
    s = np.concatenate([[0], np.cumsum(0.45 * seg[0] + 0.55 * seg[1])]) * L0
    s -= np.interp(-0.66, q, s)
    return q, tab, s


Q, TAB, ARC = _tables()

CREST_T = [0.0, 3.0, 4.0, 5.0, 6.0, 6.4, 6.8, 7.3, 7.9, 8.5, 9.2, 9.9, 11.0]
CREST_Y = [235.0, 130.0, 94.0, 58.0, 25.0, 18.5, 14.5, 11.0, 5.0, -6.0, -18.0, -30.0, -34.0]
CREST_H = [2.6, 6.0, 26.0, 45.0, 60.0, 60.5, 58.0, 53.0, 38.0, 25.0, 19.0, 17.0, 16.0]
#          stage: 0 = A, 1 = B, 2 = C, 3 = D
STAGE_T = [0.0, 3.0, 4.6, 5.6, 6.1, 6.8, 7.2, 7.9, 8.4, 11.0]
STAGE_S = [0.0, 0.1, 0.72, 1.0, 1.28, 1.95, 2.05, 2.7, 3.0, 3.0]


def wave_state(x, t):
    """Crest position, height and stage along X: the crest is never straight."""
    x = np.asarray(x, F32)
    grow = float(sstep(3.0, 6.0, t))
    wob = np.sin(x * 0.10 + 0.5) * 0.7 + np.sin(x * 0.27 + 2.6) * 0.3 + np.sin(x * 0.61 + 0.3) * 0.12
    yc = float(key(t, CREST_T, CREST_Y)) + grow * 2.0 * wob
    part = float(sstep(6.6, 7.1, t) * (1 - sstep(7.7, 8.5, t)))
    yc = yc + part * 3.5 * np.exp(-(x / 8.0) ** 2)            # the tower splits the wave
    h = float(key(t, CREST_T, CREST_H)) * (1 + 0.045 * grow * (np.cos(x * 0.11 + 0.35) + 0.40 * np.sin(x * 0.37 + 1.0) + 0.2 * np.sin(x * 0.9 + 2.0)))
    lead = 0.22 * np.tanh((x - 3.0) / 10.0) + 0.09 * np.sin(x * 0.42 + 1.7)   # breaks first on the right
    active = float(sstep(4.2, 5.6, t) * (1 - sstep(7.6, 8.4, t)))
    st = np.clip(float(key(t, STAGE_T, STAGE_S)) + lead * active, 0, 3)
    return yc.astype(F32), h.astype(F32), st.astype(F32)


def wave_curve(xi, h, st):
    """Profile point (y relative to the crest, z) and its unit normal."""
    y = np.zeros(xi.shape, F32)
    z = np.zeros(xi.shape, F32)
    ty = np.zeros(xi.shape, F32)
    tz = np.zeros(xi.shape, F32)
    f = np.clip((xi - Q[0]) / (Q[1] - Q[0]), 0, len(Q) - 1.001).astype(F32)
    i = f.astype(np.int32)
    f -= i
    size = (0.45 + 0.55 * np.minimum(h / 60.0, 1.0)).astype(F32)      # a small wave is also shorter
    for s, name in enumerate("ABCD"):
        w = np.clip(1 - np.abs(st - s), 0, 1)
        if not np.any(w > 0):
            continue
        ay, az = TAB[name]
        y += w * (ay[i] + (ay[i + 1] - ay[i]) * f)
        z += w * (az[i] + (az[i + 1] - az[i]) * f)
        a, b = np.maximum(i - 14, 0), np.minimum(i + 14, len(Q) - 1)
        ty += w * (ay[b] - ay[a])
        tz += w * (az[b] - az[a])
    y = y * L0
    k = np.where(xi < -0.6, 1.0, 0.0)
    ty, tz = ty * L0 * size, tz * h
    ln = np.maximum(np.hypot(ty, tz), 1e-6)
    return y * size + xi * 0, z * h, -tz / ln, ty / ln, size


def suck_back(y, t):
    """The sea in front of the rock is pulled towards the wave before impact."""
    a = float(sstep(5.7, 6.65, t) * (1 - sstep(6.85, 7.25, t)))
    return -2.1 * a * np.exp(-((y + 13.0) / 13.0) ** 2)


class Sea:
    TILES = ((227.0, 512, 130.0, 9.0, 1.0, 1.25, 11), (41.0, 512, 9.0, 0.7, 0.125, 1.15, 12))

    def __init__(self):
        self.big = OceanTile(*self.TILES[0])
        self.small = OceanTile(*self.TILES[1], spread=1.2, slope=3.7)
        self.rip = OceanTile(7.9, 1024, 0.9, 0.035, 0.0125, 0.0, 13, spread=0.6, slope=3.5)
        self.soft = 1 - np.abs(spectral_noise(512, 1.9, SEED + 5, kmin=2, kmax=16))
        self.lump = spectral_noise(512, 1.9, SEED + 1, kmin=2, kmax=90)
        self.lump2 = spectral_noise(512, 1.9, SEED + 2, kmin=3, kmax=60)
        self.patch = spectral_noise(512, 1.35, SEED + 3, kmin=2)
        self.ridge = 1 - np.abs(spectral_noise(512, 1.9, SEED + 4, kmin=3, kmax=60))

    def prepare(self, t):
        self.t = t
        self.d_big, _ = self.big.fields(t)
        self.d_small, _ = self.small.fields(t)
        self.f_big = self.big.foam(t)
        self.f_small = self.small.foam(t)

    def position(self, x, y0, t, d_big, d_small, details=False):
        """World position of surface points with material coordinates (x, y0)."""
        yc, h, st = wave_state(x, t)
        size = 0.45 + 0.55 * np.minimum(h / 60.0, 1.0)
        xi = (y0 - yc) / (L0 * size)
        inside = np.clip(xi, Q[0], Q[-1])
        py, pz, ny, nz, _ = wave_curve(inside, h, st)
        py = py + (xi - inside) * L0 * size
        on = sstep(-0.95, -0.52, xi) * sstep(6.0, 22.0, h)            # 1 on the wave, 0 on the open sea
        cam_y = -60.0 + 12.0 * t / 11.0
        dist = np.hypot(x, yc + py - cam_y)
        calm = 0.42 + 0.58 * sstep(7.0, 30.0, dist)                    # the boat rides the nearest water
        a = samp(d_big, x / self.big.size, y0 / self.big.size)
        b = samp(d_small, x / self.small.size + 0.13, y0 / self.small.size)
        off = (1 - on) * calm
        P = np.empty(x.shape + (3,), F32)
        P[..., 0] = x + a[..., 0] * off + b[..., 0] * (1 - on)
        P[..., 1] = yc + py + a[..., 1] * off + b[..., 1] * (1 - on)
        P[..., 2] = pz + a[..., 2] * off + b[..., 2] * (1 - on) + suck_back(y0, t) * (1 - on)
        # relief of the wave itself, in coordinates that are carried by the water
        climb = 7.5 * (t - 3.0)
        s = np.interp(inside, Q, ARC).astype(F32)
        sw = s - climb
        big = float(np.clip(key(t, CREST_T, CREST_H) / 60.0, 0, 1))
        rough = np.clip(st - 2.0, 0, 1)
        n1 = samp(self.lump, x / 71.0 + 0.2, sw / 112.0)
        n2 = samp(self.lump2, x / 23.0 + 0.07 * n1, sw / 37.0 + 0.4)
        n3 = samp(self.ridge, x / 9.7, sw / 15.0 + 0.1)
        relief = big * (0.95 * n1 + 0.27 * n2 + 0.05 * n3)
        lipw = sstep(-0.10, -0.045, xi) * (1 - sstep(0.02, 0.16, xi))
        torn = lipw * np.clip(st - 0.6, 0, 1) * big
        c1 = samp(self.soft, x / 21.0 + 0.05 * n2, sw / 17.0 + 0.3)
        relief = relief + torn * (0.40 * n2 + 0.30 * c1)
        # boiling white water of the bore
        r1 = samp(self.soft, x / 41.0 + 0.3, (sw * 1.0 + 9 * t) / 44.0)
        r2 = samp(self.soft, x / 17.0 + 0.1 * r1, (sw + 11 * t) / 14.0)
        relief = relief + rough * (0.9 * r1 + 0.8 * r2 + 0.25 * n3 - 0.6)
        P[..., 0] += on * (0.35 * n2 * big)
        P[..., 1] += on * relief * ny
        P[..., 2] += on * relief * nz
        if not details:
            return P
        return P, dict(xi=xi, on=on, st=st, h=h, s=s, sw=sw, n1=n1, n2=n2, n3=n3, lip=lipw, rough=rough, r1=r1, r2=r2,
                       ny=ny, nz=nz)

    def rows(self, t):
        """Rows of the grid: about one per picture row, dense on the wave."""
        cam_y = -60.0 + 12.0 * t / 11.0
        d = np.concatenate([np.linspace(-45.0, 4.9, 4000), np.geomspace(5.0, 420.0, 60000), np.geomspace(421.0, 6000.0, 1500)])
        y0 = cam_y + d
        yc, h, st = wave_state(np.zeros(1), t)
        size = 0.45 + 0.55 * min(float(h[0]) / 60.0, 1.0)
        xi = (y0 - yc[0]) / (L0 * size)
        ins = np.clip(xi, Q[0], Q[-1]).astype(F32)
        py, pz, _, _, _ = wave_curve(ins, np.full(ins.shape, h[0], F32), np.full(ins.shape, st[0], F32))
        py = yc[0] + py + (xi - ins) * L0 * size
        near = py - cam_y > 5.0                                        # the wave pushes the sea ahead of it
        y0, xi, py, pz = y0[near], xi[near], py[near], pz[near]
        dep = np.maximum(py - cam_y, 4.0)
        sy = FPX / SCALE * (pz - 3.0) / dep
        seen = np.where(xi > 0.06, 0.12, 1.0)
        cost = np.abs(np.gradient(sy)) * 1.15 * seen + np.abs(np.gradient(np.log(dep))) * 215.0 * np.where(dep > 260, 0.35, 1.0) * np.where(xi > 0.3, 0.3, 1)
        c = np.cumsum(cost)
        n = int(min(max(c[-1], 700), 2000) * (0.35 + 0.65 * min(SCALE, 1.0)))
        q = np.linspace(c[0], c[-1], n)
        return np.interp(q, c, y0).astype(F32), np.interp(q, c, py).astype(F32), cam_y, float(yc[0])

    def build(self, t):
        self.prepare(t)
        rows, at, cam_y, yc0 = self.rows(t)
        cols = int(660 * (0.35 + 0.65 * min(SCALE, 1.0)))
        u = np.linspace(-1, 1, cols, dtype=F32)
        half = 0.285 * (np.where(rows > yc0 + 60, at, np.minimum(at, max(yc0, 60.0) + 40)) - cam_y) + 4.0
        half = np.maximum.accumulate(half)
        X = u[None, :] * half[:, None]
        Y0 = np.repeat(rows[:, None], cols, 1)
        yc, h, st = wave_state(X, t)
        w = np.exp(-((Y0 - yc0) / 55.0) ** 2) * sstep(0, 25, Y0 - cam_y)
        Y0 = (Y0 + (yc - yc0) * w).astype(F32)
        X = X.astype(F32)
        P, a = self.position(X, Y0, t, self.d_big, self.d_small, True)
        dt = 1.0 / 48
        big2, _ = self.big.fields(t + dt)
        V = (self.position(X, Y0, t + dt, big2, self.d_small) - P) / dt
        V *= (1 - 0.62 * a["on"])[..., None]        # the face climbs 20 m/s: full blur would wipe out its detail
        return X, Y0, P, V, a


# ----------------------------------------------------------------------------
#  FOAM PICTURES (made here, never loaded)
#    R: lace for the sea    G: fine lace    B: long torn streaks for the face
# ----------------------------------------------------------------------------
def make_foam_tile(n=2048):
    g = (np.arange(n, dtype=F32) + 0.5) / n
    u, v = np.meshgrid(g, g)
    # stir the pattern with an incompressible flow: this pulls foam into strings
    psi = spectral_noise(512, 2.1, SEED + 21, kmin=2, kmax=60)
    vx = (np.roll(psi, -1, 0) - np.roll(psi, 1, 0))
    vy = -(np.roll(psi, -1, 1) - np.roll(psi, 1, 1))
    vel = np.stack([vx, vy], -1)
    vel /= np.abs(vel).std()
    pu, pv = u.copy(), v.copy()
    for i in range(9):
        q = samp(vel, pu, pv)
        pu += q[..., 0] * 0.0021
        pv += q[..., 1] * 0.0021
    wob = samp(spectral_noise(512, 1.5, SEED + 22, kmin=8), u, v)
    wob2 = samp(spectral_noise(512, 1.5, SEED + 23, kmin=8), u, v)
    pu2, pv2 = pu + 0.0035 * wob, pv + 0.0035 * wob2
    lace = np.zeros((n, n), F32)
    big = samp(spectral_noise(512, 1.5, SEED + 24, kmin=2), u, v)
    mid = samp(spectral_noise(512, 1.2, SEED + 25, kmin=6), pu, pv)
    for cells, width, amp, sd in ((13, 0.085, 1.0, 1), (29, 0.11, 0.86, 2), (61, 0.14, 0.62, 3), (127, 0.2, 0.42, 4)):
        f1, f2, _ = worley(pu2, pv2, cells, SEED + 30 + sd)
        e = (f2 - f1) / (width * np.exp(0.55 * mid))
        lace = np.maximum(lace, amp * np.exp(-e) * (0.75 + 0.35 * np.tanh(mid + 0.4 * wob)))
    fine = samp(spectral_noise(1024, 0.75, SEED + 26, kmin=20), pu, pv)
    R = equalize(lace + 0.17 * big + 0.075 * fine)
    lace2 = np.zeros((n, n), F32)
    for cells, width, amp, sd in ((41, 0.12, 1.0, 5), (97, 0.17, 0.75, 6), (211, 0.24, 0.5, 7)):
        f1, f2, _ = worley(pu, pv, cells, SEED + 30 + sd)
        lace2 = np.maximum(lace2, amp * np.exp(-(f2 - f1) / width))
    G = equalize(lace2 + 0.25 * mid * 0.5 + 0.10 * fine + 0.1 * wob)
    # streaks: thin lines along v that wander, branch and break
    mean = samp(spectral_noise(512, 2.0, SEED + 27, kmin=1, kmax=14, aniso=(1.0, 1.0)), u, v)
    su = u + 0.030 * mean + 0.004 * wob
    line = np.zeros((n, n), F32)
    for cells, wdt, amp, sd in ((7, 0.03, 1.0, 1), (15, 0.035, 0.8, 2), (34, 0.05, 0.55, 3)):
        r = samp(spectral_noise(1024, 1.0, SEED + 40 + sd, kmin=cells * 0.7, kmax=cells * 1.6, aniso=(1.0, 5.0)), su, v)
        line = np.maximum(line, amp * np.exp(-np.abs(r) / (wdt * 6)))
    gate = samp(spectral_noise(512, 1.4, SEED + 44, kmin=2, aniso=(1.0, 0.6)), su, v)
    B = equalize(line * (0.55 + 0.45 * np.tanh(gate * 1.5)) + 0.45 * R * line + 0.02 * gate + 0.05 * G + 0.03 * fine)
    A = np.ones((n, n), F32)
    return np.stack([R, G, B, A], -1).astype(F32)


# ----------------------------------------------------------------------------
#  MESH HELPERS
# ----------------------------------------------------------------------------
def grid_faces(rows, cols, wrap=False):
    """Quads of a rows x cols grid."""
    r = np.arange(rows - 1, dtype=np.int32)[:, None]
    c = np.arange(cols if wrap else cols - 1, dtype=np.int32)[None, :]
    c2 = (c + 1) % cols
    a, b = r * cols + c, r * cols + c2
    return np.stack([a, b, b + cols, a + cols], -1).reshape(-1, 4)


def new_mesh(name, verts, quads, material, attrs=None, smooth=True):
    me = bpy.data.meshes.new(name)
    n, m = len(verts), len(quads)
    me.vertices.add(n)
    me.vertices.foreach_set("co", np.ascontiguousarray(verts, F32).ravel())
    me.loops.add(m * 4)
    me.loops.foreach_set("vertex_index", np.ascontiguousarray(quads, np.int32).ravel())
    me.polygons.add(m)
    me.polygons.foreach_set("loop_start", np.arange(0, m * 4, 4, dtype=np.int32))
    me.update(calc_edges=False)
    if smooth:
        me.shade_smooth()
    for key_, val in (attrs or {}).items():
        val = np.ascontiguousarray(val, F32)
        if val.ndim == 1 or val.shape[-1] == 1:
            at = me.attributes.new(key_, "FLOAT", "POINT")
            at.data.foreach_set("value", val.ravel())
        else:
            at = me.attributes.new(key_, "FLOAT_VECTOR", "POINT")
            at.data.foreach_set("vector", val.ravel())
    me.materials.append(material)
    return me


def add_object(name, mesh):
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    return ob


class Parts:
    """Collects simple solids with per-vertex colour (rgb) and surface (roughness, metal, wet)."""

    def __init__(self):
        self.v, self.f, self.c, self.s, self.n = [], [], [], [], 0

    def add(self, v, f, col, surf):
        v = np.asarray(v, F32).reshape(-1, 3)
        self.v.append(v)
        self.f.append(np.asarray(f, np.int32) + self.n)
        self.c.append(np.broadcast_to(np.asarray(col, F32), (len(v), 3)).copy())
        self.s.append(np.broadcast_to(np.asarray(surf, F32), (len(v), 3)).copy())
        self.n += len(v)

    def lathe(self, prof, seg, col, surf):
        """prof = [(radius, z), ...]; corners are kept sharp by doubling the points."""
        p = []
        for i, q in enumerate(prof):
            p += [q] if i in (0, len(prof) - 1) else [q, q]
        a = np.linspace(0, 2 * math.pi, seg, endpoint=False)
        r = np.array([q[0] for q in p])[:, None]
        z = np.array([q[1] for q in p])[:, None]
        v = np.stack([r * np.sin(a), -r * np.cos(a), np.broadcast_to(z, (len(p), seg))], -1)
        self.add(v, grid_faces(len(p), seg, True), col, surf)

    def tube(self, p0, p1, r, col, surf, seg=8):
        p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
        d = (p1 - p0) / np.linalg.norm(p1 - p0)
        a = np.cross(d, [0.31, 0.2, 0.93] if abs(d[2]) < 0.9 else [1, 0, 0])
        a /= np.linalg.norm(a)
        b = np.cross(d, a)
        q = np.linspace(0, 2 * math.pi, seg, endpoint=False)
        ring = (np.cos(q)[:, None] * a + np.sin(q)[:, None] * b) * r
        self.add(np.concatenate([p0 + ring, p1 + ring]), grid_faces(2, seg, True), col, surf)

    def ring(self, radius, z, r, col, surf, seg=96, sub=6):
        a = np.linspace(0, 2 * math.pi, seg, endpoint=False)[:, None]
        b = np.linspace(0, 2 * math.pi, sub, endpoint=False)[None, :]
        rr = radius + r * np.cos(b)
        v = np.stack([rr * np.sin(a), -rr * np.cos(a), z + r * np.sin(b) + 0 * a], -1)
        f = grid_faces(seg, sub, True)
        last = np.arange(sub)
        f2 = np.stack([(seg - 1) * sub + last, (seg - 1) * sub + (last + 1) % sub, (last + 1) % sub, last], -1)
        self.add(v, np.concatenate([f, f2]), col, surf)

    def box(self, cen, ax, ay, az, col, surf):
        """Box from a centre and three half-axes, with separate faces."""
        c, ax, ay, az = (np.asarray(q, float) for q in (cen, ax, ay, az))
        v, f = [], []
        for n, s, t in ((ax, ay, az), (-ax, az, ay), (ay, az, ax), (-ay, ax, az), (az, ax, ay), (-az, ay, ax)):
            k = len(v)
            v += [c + n - s - t, c + n + s - t, c + n + s + t, c + n - s + t]
            f.append([k, k + 1, k + 2, k + 3])
        self.add(v, f, col, surf)

    def mesh(self, name, mat, smooth=True):
        return new_mesh(name, np.concatenate(self.v), np.concatenate(self.f), mat,
                        {"col": np.concatenate(self.c), "surf": np.concatenate(self.s)}, smooth)


# ----------------------------------------------------------------------------
#  LIGHTHOUSE (heights are metres above its foot)
# ----------------------------------------------------------------------------
Z_PLINTH, Z_SHAFT, Z_DECK, Z_GLASS0, Z_GLASS1, Z_ROOF = 1.35, 21.9, 22.85, 23.95, 26.95, 30.0
BAND = (11.7, 16.7)
#            angle from the camera side (deg, + = right), height, half width, half height
WINDOWS = ((-33.0, 19.6, 0.30, 0.52), (34.0, 19.6, 0.30, 0.52), (-39.0, 14.9, 0.30, 0.52), (45.0, 9.3, 0.30, 0.55))
DOOR = (56.0, 2.75, 0.62, 1.35)


def tower_radius(z):
    """Radius of the shaft at a height above the foot: 8 m wide at the base, 5 m on top."""
    k = np.clip(1 - (np.asarray(z, float) - Z_PLINTH) / (Z_SHAFT - Z_PLINTH), 0, 1)
    return 2.5 + 1.5 * k ** 1.35


def masonry(phi, z, radius, course, length, seed):
    """Running-bond stone: joint depth, a random number per block, block edges."""
    rng = np.random.default_rng(seed)
    row = np.floor(z / course).astype(np.int32)
    fz = z / course - row
    n = np.maximum(np.round(2 * math.pi * radius / length), 6)
    off = rng.random(4000).astype(F32)
    u = phi / (2 * math.pi) * n + off[row % 4000]
    col = np.floor(u).astype(np.int32)
    fu = u - col
    rnd = rng.random(65536).astype(F32)[(row * 131 + (col % n.astype(np.int32)) * 17) % 65536]
    ez = np.minimum(fz, 1 - fz) * course
    eu = np.minimum(fu, 1 - fu) * 2 * math.pi * radius / n
    return np.minimum(ez, eu).astype(F32), rnd


def build_tower(mat, mat_glass, mat_lamp):
    n1 = spectral_noise(1024, 1.2, SEED + 51, kmin=3)
    n2 = spectral_noise(1024, 0.8, SEED + 52, kmin=16)
    n3 = spectral_noise(1024, 1.6, SEED + 53, kmin=2)
    # --- shaft: fine on the side that the camera sees, coarse behind -----------------
    fine, coarse = np.radians(np.linspace(-100, 100, 620)), np.radians(np.linspace(100, 260, 60))[1:-1]
    phi = np.concatenate([fine, coarse]).astype(F32)
    z = np.linspace(Z_PLINTH - 0.05, Z_SHAFT, 1000).astype(F32)
    PH, Z = np.meshgrid(phi, z)
    R0 = tower_radius(Z).astype(F32)
    edge, rnd = masonry(PH, Z, 3.3 * np.ones_like(R0), 0.56, 1.15, SEED + 54)
    arc = PH * 3.3
    a1, a2, a3 = samp(n1, arc / 9, Z / 9), samp(n2, arc / 6, Z / 6), samp(n3, arc / 14, Z / 14)
    joint = (1 - sstep(0.003, 0.028, edge + 0.008 * a2)) * sstep(-1.3, 0.8, a1 + 0.5 * a3)
    chip = sstep(0.9, 1.7, a1 + 0.35 * a2 + 0.8 * (rnd - 0.5))
    disp = -0.030 * joint + 0.030 * (rnd - 0.5) + 0.010 * a2 + 0.006 * a1 - 0.022 * chip
    # --- paint ------------------------------------------------------------------------
    white = np.array([0.60, 0.595, 0.55], F32)
    red = np.array([0.215, 0.014, 0.012], F32)
    stone = np.array([0.105, 0.098, 0.086], F32)
    be = 0.03 * a2 + 0.02 * a1
    inband = sstep(BAND[0] - 0.03, BAND[0] + 0.03, Z + be) * (1 - sstep(BAND[1] - 0.03, BAND[1] + 0.03, Z + be))
    col = white * (0.88 + 0.13 * rnd[..., None]) * (1 + 0.07 * a3[..., None])
    col = lerp(col, red * (0.75 + 0.45 * rnd[..., None]) * (1 + 0.10 * a3[..., None]), inband[..., None])
    low = 1 - sstep(2.0, 14.0, Z)                                    # more wear near the sea
    worn = sstep(0.95 - 0.75 * low, 1.75 - 0.6 * low, a1 + 0.55 * a2 + 0.5 * (rnd - 0.5))
    worn = np.maximum(worn * (1 - 0.45 * inband), 0.42 * joint)
    col = lerp(col, stone * (0.7 + 0.6 * rnd[..., None]), worn[..., None] * 0.88)
    grime = np.clip(0.30 + 0.24 * a3 + 0.10 * a1, 0, 1) * 0.55
    col = col * (1 - grime[..., None] * np.array([0.42, 0.45, 0.55], F32))
    # --- rust: streaks that start at iron and run down --------------------------------
    rust = np.zeros_like(Z)
    drip = samp(spectral_noise(1024, 0.65, SEED + 55, kmin=6, aniso=(1.0, 16.0)), arc / 11, Z / 40)
    drip2 = samp(spectral_noise(1024, 0.9, SEED + 56, kmin=3, aniso=(1.0, 9.0)), arc / 13, Z / 30)

    def run(top, length, strength, mask=1.0):
        d = top - Z
        return np.where(d > 0, np.exp(-d / (length * np.exp(0.7 * drip2))), 0) * sstep(-0.35, 1.0, drip + 0.5 * drip2) * strength * mask

    rust = np.maximum(rust, run(Z_SHAFT + 0.05, 3.4, 1.35))
    rust = np.maximum(rust, run(BAND[0], 2.4, 0.9))
    hole = np.zeros_like(Z)
    for ang, zc, hw, hh in WINDOWS + (DOOR,):
        dx = (PH - math.radians(ang)) * R0
        m = np.exp(-(dx / (hw * 1.25)) ** 4)
        rust = np.maximum(rust, run(zc - hh, 2.6, 1.5, m))
        inside = (np.abs(dx) < hw) & (np.abs(Z - zc) < hh)
        hole = np.maximum(hole, inside)
        frame = (np.abs(dx) < hw + 0.16) & (np.abs(Z - zc) < hh + 0.16) & ~inside
        disp = np.where(frame, 0.045 + 0.006 * a2, disp)
        col = np.where(frame[..., None], np.array([0.27, 0.26, 0.235], F32) * (1 + 0.12 * a2[..., None]), col)
    rust_c = lerp(np.array([0.20, 0.072, 0.020], F32), np.array([0.075, 0.026, 0.010], F32), sstep(-1, 1.2, a2)[..., None])
    col = lerp(col, rust_c, np.clip(rust, 0, 0.86)[..., None])
    # --- wet zone with algae -----------------------------------------------------------
    wetz = 1 - sstep(1.4, 5.4, Z + 0.9 * a3 + 0.5 * drip2)
    algae = lerp(np.array([0.018, 0.024, 0.011], F32), np.array([0.035, 0.034, 0.024], F32), sstep(-1, 1, a1)[..., None])
    col = lerp(col, algae, (wetz * 0.80)[..., None])
    is_door = np.abs((PH - math.radians(DOOR[0])) * R0) < DOOR[2]
    is_door &= np.abs(Z - DOOR[1]) < DOOR[3]
    disp = np.where(hole > 0, -0.34, disp)
    col = np.where(hole[..., None] > 0, np.array([0.006, 0.007, 0.008], F32), col)
    plank = 0.75 + 0.35 * samp(n2, arc / 3, Z / 40)
    col = np.where(is_door[..., None], np.array([0.040, 0.030, 0.022], F32) * plank[..., None], col)
    disp = np.where(is_door, -0.22 + 0.01 * np.sign(np.sin(arc * 24)), disp)
    R = R0 + disp
    V = np.stack([R * np.sin(PH), -R * np.cos(PH), Z], -1).reshape(-1, 3)
    rough = np.clip(0.44 + 0.13 * a2 + 0.18 * rust - 0.20 * wetz, 0.14, 0.9)
    surf = np.stack([rough, np.zeros_like(Z), 0.5 + 0.5 * wetz], -1).reshape(-1, 3)
    P = Parts()
    P.add(V, grid_faces(len(z), len(phi), True), np.clip(col, 0.002, 0.9).reshape(-1, 3), surf)

    # --- low dark stone base -----------------------------------------------------------
    phi = np.radians(np.linspace(0, 360, 700, endpoint=False)).astype(F32)
    s = np.linspace(0, 1, 150).astype(F32)
    prof_r = np.interp(s, [0, 0.80, 0.83, 1.0], [4.95, 4.72, 4.62, 3.9])
    prof_z = np.interp(s, [0, 0.80, 0.83, 1.0], [-2.4, Z_PLINTH - 0.06, Z_PLINTH, Z_PLINTH + 0.03])
    PH, RR = np.meshgrid(phi, prof_r.astype(F32))
    ZZ = np.repeat(prof_z[:, None], len(phi), 1).astype(F32)
    edge, rnd = masonry(PH, ZZ + 10.02, 4.8 * np.ones_like(RR), 0.62, 1.25, SEED + 57)
    a1, a2 = samp(n1, PH * 0.55, ZZ / 8), samp(n2, PH * 0.8, ZZ / 6)
    side = (s < 0.8)[:, None]
    disp = np.where(side, -0.055 * (1 - sstep(0.005, 0.05, edge + 0.008 * a2)) + 0.04 * (rnd - 0.5), 0) + 0.014 * a2
    c = lerp(np.array([0.030, 0.029, 0.026], F32), np.array([0.075, 0.068, 0.055], F32), np.clip(0.4 * rnd + 0.22 * a1 + 0.2, 0, 1)[..., None])
    c = lerp(c, np.array([0.016, 0.023, 0.009], F32), (sstep(-0.4, 1.3, a1) * 0.75)[..., None])
    R = RR + disp
    P.add(np.stack([R * np.sin(PH), -R * np.cos(PH), ZZ], -1).reshape(-1, 3), grid_faces(len(s), len(phi), True), c.reshape(-1, 3),
          np.stack([np.clip(0.26 + 0.09 * a2, 0.1, 0.6), 0 * ZZ, 0 * ZZ + 1], -1).reshape(-1, 3))
    # steps up to the door
    a = math.radians(DOOR[0])
    out, side_ = np.array([math.sin(a), -math.cos(a), 0]), np.array([math.cos(a), math.sin(a), 0])
    for i in range(6):
        top = Z_PLINTH - 0.02 - i * 0.29
        cen = out * (4.55 + 0.19 + i * 0.38) + np.array([0, 0, top - 1.2])
        tone = 0.040 + 0.012 * (i % 2)
        P.box(cen, out * 0.21, side_ * 1.05, np.array([0, 0, 1.2]), (tone, tone * 0.96, tone * 0.84), (0.25, 0, 1))

    # --- gallery, lantern, dome --------------------------------------------------------
    paint, iron, pale, dark = (0.40, 0.395, 0.36), (0.050, 0.030, 0.021), (0.33, 0.36, 0.37), (0.055, 0.058, 0.060)
    m_paint, m_iron, m_pale = (0.42, 0, 0.6), (0.50, 0.35, 0.6), (0.33, 0.25, 0.8)
    P.lathe([(2.52, 21.55), (2.60, 21.62), (2.60, 21.80), (2.72, 21.95), (2.95, 22.25), (3.12, 22.42), (3.12, 22.55)], 160, paint, m_paint)
    P.lathe([(3.12, 22.55), (3.30, 22.56), (3.32, 22.62), (3.32, 22.80), (3.28, Z_DECK), (2.0, Z_DECK)], 160, (0.25, 0.20, 0.155), m_iron)
    for i in range(24):
        b = 2 * math.pi * (i + 0.5) / 24
        o = np.array([math.sin(b), -math.cos(b), 0])
        P.box(o * 2.88 + [0, 0, 22.30], o * 0.24, np.cross(o, [0, 0, 1]) * 0.055, [0, 0, 0.24], (0.30, 0.28, 0.24), m_paint)
    posts = 26
    for i in range(posts):
        b = 2 * math.pi * (i + 0.5) / posts
        o = np.array([math.sin(b), -math.cos(b), 0]) * 3.20
        P.tube(o + [0, 0, Z_DECK - 0.02], o + [0, 0, Z_DECK + 1.16], 0.024, iron, m_iron)
    for hgt, r in ((0.40, 0.014), (0.78, 0.014), (1.15, 0.026)):
        P.ring(3.20, Z_DECK + hgt, r, iron, m_iron)
    P.lathe([(2.02, Z_DECK), (2.02, 23.80), (2.12, 23.84), (2.12, Z_GLASS0), (1.86, Z_GLASS0), (1.2, Z_GLASS0)], 128, paint, m_paint)
    bars = 14
    for i in range(bars):
        b = 2 * math.pi * (i + 0.5) / bars
        o = np.array([math.sin(b), -math.cos(b), 0]) * 1.98
        P.tube(o + [0, 0, Z_GLASS0 - 0.02], o + [0, 0, Z_GLASS1 + 0.05], 0.036, dark, m_iron)
    for zz, r in ((Z_GLASS0 + 0.05, 0.05), (Z_GLASS0 + 1.0, 0.022), (Z_GLASS0 + 2.0, 0.022), (Z_GLASS1, 0.05)):
        P.ring(1.98, zz, r, dark, m_iron)
    P.lathe([(1.7, Z_GLASS1 - 0.02), (2.10, Z_GLASS1), (2.26, 27.02), (2.28, 27.10), (2.20, 27.22), (2.02, 27.48), (1.66, 27.98),
             (1.18, 28.45), (0.66, 28.80), (0.36, 28.92), (0.33, 29.02), (0.33, 29.36), (0.42, 29.40), (0.36, 29.62), (0.14, 29.74), (0.0, 29.76)],
            128, pale, m_pale)
    for i in range(14):                                                # ribs of the dome
        b = 2 * math.pi * (i + 0.5) / 14
        o = np.array([math.sin(b), -math.cos(b), 0])
        for (r0, z0), (r1, z1) in (((2.20, 27.23), (2.02, 27.49)), ((2.02, 27.49), (1.66, 27.99)), ((1.66, 27.99), (1.18, 28.46)), ((1.18, 28.46), (0.66, 28.81))):
            P.tube(o * r0 + [0, 0, z0], o * r1 + [0, 0, z1], 0.026, (0.22, 0.23, 0.23), m_pale, 6)
    a = np.linspace(0, math.pi, 12)
    P.lathe([(0.20 * math.sin(q), 29.82 - 0.18 * math.cos(q)) for q in a], 24, pale, m_pale)
    P.tube([0, 0, 29.98], [0, 0, 31.7], 0.028, dark, m_iron)
    tower = add_object("tower", P.mesh("tower", mat))
    tower.location.z = FOOT
    tower.data.set_sharp_from_angle(angle=math.radians(38))

    G = Parts()
    G.lathe([(1.93, Z_GLASS0), (1.93, Z_GLASS1)], 14, (1, 1, 1), (0, 0, 0))
    glass = add_object("glass", G.mesh("glass", mat_glass, smooth=False))
    glass.location.z = FOOT
    glass.visible_shadow = False
    # the optic: a ribbed lens around the flame
    L = Parts()
    zc = float(LAMP[2]) - FOOT
    prof = []
    for q in np.linspace(-1, 1, 41):
        rib = 0.022 * abs(math.sin(q * 11 * math.pi))
        prof.append((max(0.50 * math.sqrt(max(1 - (q * 0.93) ** 2, 0)) + rib, 0.02), zc + q * 0.92))
    a = np.linspace(0, 2 * math.pi, 48, endpoint=False)
    r, zz = np.array([p[0] for p in prof])[:, None], np.array([p[1] for p in prof])[:, None]
    L.add(np.stack([r * np.sin(a), -r * np.cos(a), np.broadcast_to(zz, (len(prof), 48))], -1), grid_faces(len(prof), 48, True), (1, 1, 1), (0, 0, 0))
    lens = add_object("lens", L.mesh("lens", mat_lamp))
    lens.location.z = FOOT
    lens.visible_shadow = False
    return tower, glass, lens


# ----------------------------------------------------------------------------
#  ROCK
# ----------------------------------------------------------------------------
class Rock:
    def __init__(self):
        nx, ny = 640, 460
        x = np.linspace(-14.5, 14.5, nx).astype(F32)
        y = np.linspace(-13.5, 10.5, ny).astype(F32)
        X, Y = np.meshgrid(x, y)
        n1 = spectral_noise(512, 1.5, SEED + 61, kmin=2)
        n2 = spectral_noise(1024, 1.05, SEED + 62, kmin=6)
        n3 = spectral_noise(512, 1.8, SEED + 63, kmin=2)
        a1, a2, a3 = samp(n1, X / 24, Y / 24), samp(n2, X / 9, Y / 9), samp(n3, X / 31, Y / 31)
        r = (np.abs(X / (10.4 + 0.9 * a3)) ** 2.3 + np.abs((Y + 1.3) / (8.9 + 0.6 * a1)) ** 2.3) ** (1 / 2.3)
        env = 3.5 - 3.6 * sstep(0.42, 1.05, r) - 4.0 * sstep(0.80, 1.4, r)
        # rounded boulders of three sizes with deep cracks between them
        crack = np.zeros_like(X)
        h = env.copy()
        for cells, amp, width, sd in ((6, 1.9, 0.07, 1), (13, 0.75, 0.07, 2), (31, 0.17, 0.09, 3)):
            u, v = X / 29 + 0.012 * a1 + 0.31, Y / 29 * 1.12 + 0.012 * a3 + 0.17
            f1, f2, idn = worley(u, v, cells, SEED + 64 + sd)
            rng = np.random.default_rng(SEED + 70 + sd)
            lift = rng.random(cells * cells).astype(F32)[idn] - 0.5
            e = f2 - f1
            h += amp * (0.9 * lift + 0.62 * np.sqrt(np.clip(e, 0, 1)) - 0.30) * sstep(0.15, 0.55, r)
            c = np.exp(-e / width)
            crack = np.maximum(crack, c * (1.0 if sd < 3 else 0.6))
            h -= 0.42 * amp * c * sstep(0.2, 0.5, r)
        shelf = 1 - sstep(0.50, 0.66, np.hypot(X / 1.08, Y) / 9.5)
        h = lerp(h, FOOT - 0.12 + 0.10 * a2 + 0.16 * a1 - 0.2 * crack, shelf)
        h += 0.055 * a2 + 0.07 * a1 - 0.03 * np.abs(a2)
        h = np.minimum(h, 3.95)
        self.x, self.y, self.X, self.Y, self.h, self.crack, self.a1, self.a2, self.r = x, y, X, Y, h.astype(F32), crack, a1, a2, r
        self.flow_n = spectral_noise(1024, 0.85, SEED + 74, kmin=5, aniso=(1.0, 7.0))
        self.flow_n2 = spectral_noise(512, 1.3, SEED + 75, kmin=3, aniso=(1.0, 2.5))
        self.tri_a = spectral_noise(512, 1.6, SEED + 76, kmin=2)
        self.tri_b = spectral_noise(1024, 1.1, SEED + 77, kmin=5)
        self.object = None

    #            x     y     z    half sizes
    BOULDERS = ((-6.6, -3.4, 0.9, 3.7, 3.3, 2.75), (-3.0, -6.6, 0.4, 3.4, 3.0, 2.45), (1.4, -7.5, 0.0, 3.8, 3.1, 2.35),
                (5.3, -5.5, 0.4, 3.3, 3.1, 2.55), (8.3, -1.8, 0.1, 3.1, 3.3, 2.35), (-9.4, -0.4, -0.2, 2.4, 2.9, 2.0),
                (-7.0, 3.6, 0.5, 3.5, 3.3, 2.4), (6.7, 3.5, 0.6, 3.5, 3.3, 2.5), (0.2, -5.2, 1.4, 4.0, 2.3, 2.0),
                (-4.9, -4.9, 1.7, 2.1, 1.9, 1.75), (3.6, -5.3, 1.5, 1.9, 1.7, 1.6), (-0.6, -9.3, -0.7, 2.2, 1.9, 1.7),
                (4.6, -8.2, -0.7, 2.0, 1.8, 1.6), (-6.4, -7.2, -0.8, 2.2, 1.9, 1.7), (10.4, 0.6, -0.6, 1.9, 2.0, 1.5))

    def tri(self, tile, P, N, size):
        """Noise on a surface without stretching: three projections, blended."""
        w = np.abs(N) ** 3
        w /= w.sum(-1, keepdims=True)
        p = P / size
        return (samp(tile, p[..., 1] + 0.3, p[..., 2]) * w[..., 0] + samp(tile, p[..., 0] + 0.7, p[..., 2] + 0.2) * w[..., 1]
                + samp(tile, p[..., 0], p[..., 1] + 0.5) * w[..., 2])

    def boulder(self, c, size, seed, res):
        """A sea-worn block: a rounded polyhedron with cracks and pits."""
        rng = np.random.default_rng(seed)
        th = np.linspace(0.001, math.pi - 0.001, res)[:, None]
        ph = np.linspace(0, 2 * math.pi, 2 * res, endpoint=False)[None, :]
        D = np.stack([np.sin(th) * np.sin(ph), -np.sin(th) * np.cos(ph), np.cos(th) * np.ones_like(ph)], -1).astype(F32)
        n = rng.standard_normal((17, 3))
        n /= np.linalg.norm(n, axis=1)[:, None]
        n[0] = (0.12 * rng.standard_normal(), 0.12 * rng.standard_normal(), 1.0)
        off = rng.uniform(0.70, 1.02, 17)
        off[0] = 0.86
        acc = np.full(D.shape[:2], 1.12 ** -11.0)
        for q, o in zip(n, off):
            acc += (np.maximum(D @ q, 0) / o) ** 11
        rad = acc ** (-1 / 11.0)
        P = (D * rad[..., None] * np.asarray(size)).astype(F32)
        a = rng.uniform(0, 2 * math.pi)
        P[..., :2] = P[..., :2] @ np.array([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]]) if abs(size[0] - size[1]) < 0.35 else P[..., :2]
        P = P + np.asarray(c, F32)
        N = D / np.asarray(size, F32)
        N /= np.linalg.norm(N, axis=-1, keepdims=True)
        k = min(1.0, max(size) / 2.4)
        a1, a2 = self.tri(self.tri_a, P, N, 7.0), self.tri(self.tri_b, P, N, 4.0)
        a3 = self.tri(self.tri_a, P + 9.1, N, 11.0)
        crack = np.exp(-np.abs(a3 + 0.10 * a2) / 0.045) * sstep(-0.3, 0.5, a1) + 0.55 * np.exp(-np.abs(a1 - 0.4 + 0.1 * a2) / 0.05)
        crack = np.clip(crack, 0, 1)
        P += (N * (k * (0.13 * a1 + 0.045 * a2 - 0.03 * np.abs(a2) - 0.16 * crack))[..., None]).astype(F32)
        return P, grid_faces(res, 2 * res, True), crack.astype(F32), a1, a2, N[..., 2]

    def runoff(self, t):
        """White water running down the rock; strongest after each wave."""
        phase = 0.0
        for tb, k in ROCK_HITS:
            q = t - tb - 0.35
            if q > 0:
                phase += k * min(q / 0.35, 1.0) * math.exp(-q / 1.5)
        phase = 0.35 + 0.65 * min(phase, 1.2)
        X, Y, Z = self.P[:, 0], self.P[:, 1], self.P[:, 2]
        s = (4.2 - Z) * 1.5 + 0.35 * self.rr
        a_ = self.ang
        warp = 0.55 * samp(self.flow_n2, a_ / 17, (s - 1.4 * t) / 19)
        a = samp(self.flow_n, (a_ + warp) / 12.0, (s - 3.6 * t) / 21.0)
        b = samp(self.flow_n, (a_ + 0.7 * warp) / 5.3 + 0.37, (s - 4.6 * t) / 11.0)
        c = samp(self.flow_n2, a_ / 24.0 + 0.6, s / 60.0)
        f = 0.36 * a + 0.27 * b + 0.95 * c + 0.7 * self.crk - 0.35 * np.clip(Z - 2.6, 0, 9)
        thr = 1.62 - 0.80 * phase
        return (sstep(thr, thr + 0.65, f) * sstep(3.9, 3.2, Z) * (0.35 + 0.65 * sstep(-0.4, 0.8, a + 0.6 * b))).astype(F32)

    def build(self, mat):
        rng = np.random.default_rng(SEED + 78)
        V, F, C, T1, T2, NZ, count = [], [], [], [], [], [], 0

        def put(P, f, crack, a1, a2, nz):
            nonlocal count
            V.append(P.reshape(-1, 3))
            F.append(f + count)
            count += V[-1].shape[0]
            for lst, q in ((C, crack), (T1, a1), (T2, a2), (NZ, nz)):
                lst.append(np.asarray(q, F32).ravel())

        put(np.stack([self.X, self.Y, self.h], -1), grid_faces(*self.h.shape), np.clip(self.crack, 0, 1), self.a1, self.a2, np.full(self.h.shape, 0.7, F32))
        for i, b in enumerate(self.BOULDERS):
            put(*self.boulder(b[:3], b[3:], SEED + 300 + i, 190))
        for i in range(34):                                            # loose blocks along the water line
            a = rng.uniform(0, 2 * math.pi)
            r = rng.uniform(0.86, 1.08)
            s = rng.uniform(0.45, 1.25)
            put(*self.boulder((math.cos(a) * 10.6 * r, -1.9 + math.sin(a) * 8.6 * r, rng.uniform(-0.75, 0.35)),
                              (s * rng.uniform(0.9, 1.4), s * rng.uniform(0.9, 1.3), s * rng.uniform(0.6, 0.95)), SEED + 330 + i, 64))
        self.P, self.crk = np.concatenate(V).astype(F32), np.concatenate(C)
        a1, a2, nz = np.concatenate(T1), np.concatenate(T2), np.concatenate(NZ)
        self.ang = np.arctan2(self.P[:, 0], -(self.P[:, 1] - 1.0)) * 8.0
        self.rr = np.hypot(self.P[:, 0], self.P[:, 1])
        tone = np.clip(0.42 + 0.20 * a1 + 0.16 * a2 + 0.16 * nz, 0, 1)
        col = lerp(np.array([0.0065, 0.0068, 0.0074], F32), np.array([0.052, 0.045, 0.038], F32), (tone ** 1.7)[..., None])
        low = 1 - sstep(0.2, 1.7, self.P[:, 2] + 0.3 * a1)
        col = lerp(col, np.array([0.010, 0.014, 0.007], F32), (0.6 * low)[..., None])
        col *= (1 - 0.8 * self.crk)[..., None]
        me = new_mesh("rock", self.P, np.concatenate(F), mat, {"col": col, "flow": np.zeros(count, F32)})
        self.object = add_object("rock", me)

    def update(self, t):
        me = self.object.data
        me.attributes["flow"].data.foreach_set("value", self.runoff(t))
        me.update_tag()


# waves that break on the rock: (time of the hit, strength)
ROCK_HITS = ((-1.95, 0.8), (-0.42, 1.0), (0.95, 0.7), (1.9, 0.95), (3.15, 0.75), (4.1, 1.0), (5.0, 0.6), (5.45, 0.5))


# ----------------------------------------------------------------------------
#  SKY: layered storm clouds in front of one paler gap
# ----------------------------------------------------------------------------
class Sky:
    AZ, EL0, EL1 = math.radians(30.0), math.radians(-3.0), math.radians(64.0)

    def __init__(self):
        k = max(SCALE, 0.5)
        self.w, self.h = int(760 * k), int(1300 * k)
        self.a = spectral_noise(1024, 1.75, SEED + 81, kmin=2)
        self.b = spectral_noise(1024, 1.45, SEED + 82, kmin=3)
        c = spectral_noise(1024, 1.25, SEED + 83, kmin=3)
        self.c = np.abs(c) / np.abs(c).std()
        self.img = bpy.data.images.new("sky", self.w, self.h, float_buffer=True, alpha=False)
        self.img.colorspace_settings.name = "Linear Rec.709"

    @staticmethod
    def flash(t):
        """One soft flash of four frames at 5.8 s."""
        return float(np.interp(t, [5.735, 5.80, 5.845, 5.89, 5.98], [0.0, 1.0, 0.62, 0.80, 0.0]))

    def pixels(self, t):
        az = np.linspace(-self.AZ, self.AZ, self.w, dtype=F32)[None, :]
        el = np.linspace(self.EL0, self.EL1, self.h, dtype=F32)[:, None]
        s = np.sin(np.maximum(el, 0)) + 0.17
        X = np.sin(az) / s
        Y = np.cos(az) / s
        deg = np.degrees(el)
        adeg = np.degrees(az)
        dx, dy = 0.0052 * t, -0.0085 * t                      # wind carries the clouds over us
        w1 = samp(self.b, X * 0.11 + dx, Y * 0.11 + dy)
        n = samp(self.a, X * 0.115 + 0.028 * w1 + 0.62 + dx, Y * 0.10 + 0.02 * w1 + 0.12 + dy)
        m = samp(self.b, X * 0.26 + 0.03 * n + 1.3 * dx, Y * 0.21 + 0.03 * w1 + 0.4 + 1.3 * dy)
        f = samp(self.c, X * 0.52 + 0.015 * m + 1.5 * dx, Y * 0.42 + 0.012 * m + 1.5 * dy) - 0.8
        # thick masses with billows; thin places let the last light through
        gap = np.exp(-((adeg + 2.5) / 8.0) ** 2 - ((deg - 27.0) / 14.0) ** 2)
        gap2 = np.exp(-((adeg - 7.0) / 7.0) ** 2 - ((deg - 11.0) / 6.0) ** 2)
        dens = 0.62 * n + 0.42 * m - 0.13 * f + 0.30 - 0.85 * gap - 0.35 * gap2 + 0.75 * sstep(30, 50, deg)
        thick = np.log1p(np.exp(2.4 * dens)) / 2.4
        low = samp(self.a, X * 0.24 + 0.4 + 2.2 * dx, Y * 0.17 + 0.7 + 2.2 * dy) + 0.55 * samp(self.b, X * 0.55 + 2.2 * dx, Y * 0.4 + 2.2 * dy)
        scud = sstep(0.25, 1.7, low) * (1 - 0.6 * gap)              # ragged dark cloud below the main deck
        light = np.exp(-1.9 * thick)
        back = 0.036 + 0.155 * gap + 0.075 * gap2
        lum = back * light + 0.017 * (1 + 0.45 * np.tanh(-1.2 * f + 0.5 * m)) + 0.006
        lum = (lum * (1 - 0.72 * scud) + 0.009 * scud) * 0.88
        fl = self.flash(t)
        if fl > 0:
            g = np.exp(-((adeg + 4.0) / 11.0) ** 2 - ((deg - 24.0) / 13.0) ** 2)
            lum = lum + fl * g * (0.55 * np.exp(-0.95 * thick) + 0.10) * (1 - 0.45 * scud)
        tint = lerp(np.array([0.56, 0.90, 1.24], F32), np.array([0.74, 0.97, 1.16], F32), np.clip(lum * 6, 0, 1)[..., None])
        rgb = lum[..., None] * tint
        rgb = lerp(rgb, FOG * (0.85 + 0.12 * w1[..., None]), (np.exp(-np.maximum(deg, 0) / 4.6) * 0.93)[..., None])
        return rgb.astype(F32)

    def update(self, t):
        rgba = np.ones((self.h, self.w, 4), F32)
        rgba[..., :3] = self.pixels(t)
        self.img.pixels.foreach_set(rgba.ravel())
        self.img.update()


# ----------------------------------------------------------------------------
#  SHADERS
# ----------------------------------------------------------------------------
class Nodes:
    """A very small expression builder for shader nodes."""

    def __init__(self, tree):
        self.t = tree
        tree.nodes.clear()

    def new(self, kind, **props):
        n = self.t.nodes.new(kind)
        for k, v in props.items():
            setattr(n, k, v)
        return n

    def put(self, sock, v):
        if v is None:
            return
        if isinstance(v, bpy.types.NodeSocket):
            self.t.links.new(v, sock)
        elif isinstance(v, (tuple, list)) and len(v) == 3 and sock.type == "RGBA":
            sock.default_value = (*v, 1.0)
        else:
            sock.default_value = v

    def math(self, op, a, b=None, c=None, clamp=False):
        n = self.new("ShaderNodeMath", operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b, c)):
            self.put(n.inputs[i], v)
        return n.outputs[0]

    def mix(self, k, a, b):
        n = self.new("ShaderNodeMix", data_type="RGBA")
        self.put(n.inputs[0], k)
        self.put(n.inputs[6], a)
        self.put(n.inputs[7], b)
        return n.outputs[2]

    def remap(self, v, a, b, c=0.0, d=1.0, smooth=True):
        n = self.new("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP" if smooth else "LINEAR")
        for i, q in enumerate((v, a, b, c, d)):
            self.put(n.inputs[i], q)
        return n.outputs[0]

    def attr(self, name, out="Vector"):
        return self.new("ShaderNodeAttribute", attribute_name=name).outputs[out]

    def image(self, img, vec, interp="Linear", ext="REPEAT"):
        n = self.new("ShaderNodeTexImage", image=img, interpolation=interp, extension=ext)
        self.put(n.inputs[0], vec)
        s = self.new("ShaderNodeSeparateColor")
        self.t.links.new(n.outputs[0], s.inputs[0])
        return n.outputs[0], s.outputs

    def scale(self, vec, s, add=(0, 0, 0)):
        n = self.new("ShaderNodeMapping")
        self.put(n.inputs[0], vec)
        n.inputs["Location"].default_value = add
        n.inputs["Scale"].default_value = s if isinstance(s, tuple) else (s, s, s)
        return n.outputs[0]

    def bsdf(self, **kw):
        n = self.new("ShaderNodeBsdfPrincipled")
        for k, v in kw.items():
            self.put(n.inputs[k.replace("_", " ")], v)
        return n.outputs[0]

    def finish(self, shader, air=True):
        """Adds the wet air between the camera and the surface, then the output."""
        if air:
            d = self.new("ShaderNodeCameraData").outputs["View Distance"]
            k = self.math("SUBTRACT", 1.0, self.math("EXPONENT", self.math("MULTIPLY", d, -FOG_DENS)))
            k = self.math("MULTIPLY", k, self.new("ShaderNodeLightPath").outputs["Is Camera Ray"])
            e = self.new("ShaderNodeEmission")
            self.put(e.inputs[0], tuple(float(q) for q in FOG))
            m = self.new("ShaderNodeMixShader")
            self.put(m.inputs[0], k)
            self.put(m.inputs[1], shader)
            self.put(m.inputs[2], e.outputs[0])
            shader = m.outputs[0]
        out = self.new("ShaderNodeOutputMaterial")
        self.t.links.new(shader, out.inputs[0])


def material(name):
    m = bpy.data.materials.new(name)
    m.cycles.emission_sampling = "NONE"
    return m, Nodes(m.node_tree)


def data_image(name, arr):
    h, w = arr.shape[:2]
    im = bpy.data.images.new(name, w, h, float_buffer=True, alpha=False, is_data=True)
    im.pixels.foreach_set(np.ascontiguousarray(arr, F32).ravel())
    im.update()
    return im


def water_material(foam_img, rip_img, rip_size):
    m, n = material("water")
    uv = n.attr("uv")                                      # metres, carried by the water
    a = n.new("ShaderNodeSeparateXYZ")
    n.put(a.inputs[0], n.attr("cover"))                    # lace, streaks, thick foam
    lace_c, streak_c, thick_c = a.outputs
    b = n.new("ShaderNodeSeparateXYZ")
    n.put(b.inputs[0], n.attr("body"))                     # thin water, ripple strength, extra roughness
    thin, ripple, soft = b.outputs
    dist = n.new("ShaderNodeCameraData").outputs["View Distance"]
    _, t1 = n.image(foam_img, n.scale(uv, 1 / 15.0))
    _, t2 = n.image(foam_img, n.scale(uv, 1 / 4.7, (0.37, 0.11, 0)))
    _, t3 = n.image(foam_img, n.scale(n.attr("uvs"), 1.0))
    edge = n.math("ADD", 0.10, n.math("MULTIPLY", dist, 0.0009))
    big = n.math("ADD", n.math("MULTIPLY", t1[0], 0.68), n.math("MULTIPLY", t2[1], 0.32))

    def cut(tex, cover, wide):
        lo = n.math("SUBTRACT", 1.0, cover)
        return n.remap(tex, n.math("SUBTRACT", lo, wide), n.math("ADD", lo, n.math("ADD", wide, 0.05)))

    f1 = cut(big, n.math("MULTIPLY", lace_c, 1.0), edge)
    f2 = cut(n.math("ADD", n.math("MULTIPLY", t3[2], 0.80), n.math("MULTIPLY", t2[1], 0.20)), streak_c, edge)
    # thick foam keeps holes and strings: the fine lace always bites into it
    tk = n.math("ADD", n.math("MULTIPLY", t1[0], 0.42), n.math("MULTIPLY", t2[1], 0.58))
    f3 = cut(tk, thick_c, n.math("ADD", edge, 0.10))
    foam = n.math("MAXIMUM", n.math("MULTIPLY", f1, 0.86), n.math("MAXIMUM", n.math("MULTIPLY", f2, 0.80), f3))
    # relief: fine ripples (faded with distance, where they become roughness) and foam
    rc, _ = n.image(rip_img, n.scale(uv, 1 / rip_size))
    fade = n.math("DIVIDE", 1.0, n.math("ADD", 1.0, n.math("POWER", n.math("DIVIDE", dist, 42.0), 2.0)))
    bump = n.new("ShaderNodeBump")
    n.put(bump.inputs["Strength"], 1.0)
    n.put(bump.inputs["Distance"], 1.0)
    rh = n.math("MULTIPLY", rc, n.math("MULTIPLY", ripple, n.math("ADD", 0.25, n.math("MULTIPLY", fade, 0.75))))
    fh = n.math("MULTIPLY", foam, n.math("ADD", 0.005, n.math("MULTIPLY", tk, n.math("MULTIPLY", thick_c, 0.020))))
    n.put(bump.inputs["Height"], n.math("ADD", rh, fh))
    var = n.new("ShaderNodeTexNoise", noise_dimensions="2D")
    n.put(var.inputs["Vector"], uv)
    var.inputs["Scale"].default_value = 0.55
    var.inputs["Detail"].default_value = 4
    rough = n.math("ADD", n.math("MULTIPLY", var.outputs[0], 0.12), n.math("ADD", 0.045, n.math("SUBTRACT", 0.12, n.math("MULTIPLY", fade, 0.12))))
    rough = n.math("ADD", rough, soft)
    deep, green = (0.0088, 0.0265, 0.0275), (0.034, 0.092, 0.070)
    body = n.mix(thin, deep, green)
    body = n.mix(n.math("MULTIPLY", n.math("SUBTRACT", var.outputs[0], 0.35), 0.35, clamp=True), body, (0.015, 0.039, 0.037))
    # aerated water under and around the foam is paler and greener
    halo = n.remap(big, n.math("SUBTRACT", 0.62, lace_c), n.math("SUBTRACT", 1.10, lace_c))
    halo = n.math("MULTIPLY", halo, n.math("ADD", 0.16, n.math("MULTIPLY", thick_c, 0.55)), clamp=True)
    body = n.mix(halo, body, (0.050, 0.105, 0.098))
    white = n.mix(n.math("MULTIPLY", tk, 1.0), (0.50, 0.56, 0.57), (0.86, 0.88, 0.88))
    water = n.bsdf(Base_Color=body, Roughness=rough, IOR=1.333, Normal=bump.outputs[0],
                   Emission_Color=(0.16, 0.62, 0.45), Emission_Strength=n.math("MULTIPLY", thin, 0.030))
    fo = n.bsdf(Base_Color=white, Roughness=0.62, IOR=1.2, Normal=bump.outputs[0])
    mix = n.new("ShaderNodeMixShader")
    n.put(mix.inputs[0], foam)
    n.put(mix.inputs[1], water)
    n.put(mix.inputs[2], fo)
    n.finish(mix.outputs[0])
    return m


def tower_material():
    m, n = material("tower")
    s = n.new("ShaderNodeSeparateXYZ")
    n.put(s.inputs[0], n.attr("surf"))
    co = n.new("ShaderNodeTexCoord").outputs["Object"]
    no = n.new("ShaderNodeTexNoise")
    n.put(no.inputs["Vector"], co)
    no.inputs["Scale"].default_value = 9.0
    no.inputs["Detail"].default_value = 5.0
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.55
    bump.inputs["Distance"].default_value = 0.02
    n.put(bump.inputs["Height"], no.outputs[0])
    col = n.attr("col", "Color")
    col = n.mix(n.remap(no.outputs[0], 0.35, 0.75, 0.0, 0.45), col, n.mix(0.5, col, (0.03, 0.03, 0.028)))
    b = n.bsdf(Base_Color=col, Roughness=n.math("ADD", s.outputs[0], n.math("MULTIPLY", n.math("SUBTRACT", no.outputs[0], 0.5), 0.3)),
               Metallic=s.outputs[1], Normal=bump.outputs[0], Coat_Weight=n.math("MULTIPLY", s.outputs[2], 0.45), Coat_Roughness=0.16, Coat_IOR=1.333)
    n.finish(b)
    return m


def rock_material():
    m, n = material("rock")
    co = n.new("ShaderNodeTexCoord").outputs["Object"]
    no = n.new("ShaderNodeTexNoise")
    n.put(no.inputs["Vector"], co)
    no.inputs["Scale"].default_value = 3.1
    no.inputs["Detail"].default_value = 8.0
    no.inputs["Roughness"].default_value = 0.62
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.8
    bump.inputs["Distance"].default_value = 0.07
    n.put(bump.inputs["Height"], no.outputs[0])
    flow = n.attr("flow", "Fac")
    col = n.mix(flow, n.attr("col", "Color"), (0.62, 0.66, 0.67))
    b = n.bsdf(Base_Color=col, Roughness=n.math("ADD", 0.12, n.math("MULTIPLY", no.outputs[0], 0.36)), Normal=bump.outputs[0],
               Coat_Weight=0.6, Coat_Roughness=0.08, Coat_IOR=1.333)
    n.finish(b)
    return m


def glass_material():
    m, n = material("glass")
    tr = n.new("ShaderNodeBsdfTransparent")
    tr.inputs[0].default_value = (0.86, 0.90, 0.90, 1)
    gl = n.new("ShaderNodeBsdfGlossy")
    gl.inputs["Roughness"].default_value = 0.10
    fr = n.new("ShaderNodeFresnel")
    fr.inputs[0].default_value = 1.45
    mix = n.new("ShaderNodeMixShader")
    n.put(mix.inputs[0], fr.outputs[0])
    n.put(mix.inputs[1], tr.outputs[0])
    n.put(mix.inputs[2], gl.outputs[0])
    n.finish(mix.outputs[0], air=False)
    return m


def lamp_material():
    m, n = material("lamp")
    e = n.new("ShaderNodeEmission", name="lamp")
    lw = n.new("ShaderNodeLayerWeight")
    lw.inputs[0].default_value = 0.35
    c = n.mix(n.math("POWER", lw.outputs["Facing"], 0.8), (1.0, 0.74, 0.42), (1.0, 0.40, 0.11))
    n.put(e.inputs[0], c)
    out = n.new("ShaderNodeOutputMaterial")
    n.t.links.new(e.outputs[0], out.inputs[0])
    return m


def distance_material():
    """Used by the second picture: writes the distance along the view axis."""
    m, n = material("distance")
    e = n.new("ShaderNodeEmission")
    n.put(e.inputs[0], (1, 1, 1))
    n.put(e.inputs[1], n.new("ShaderNodeCameraData").outputs["View Z Depth"])
    out = n.new("ShaderNodeOutputMaterial")
    n.t.links.new(e.outputs[0], out.inputs[0])
    return m


def build_world(img):
    w = bpy.data.worlds.new("sky")
    bpy.context.scene.world = w
    n = Nodes(w.node_tree)
    s = n.new("ShaderNodeSeparateXYZ")
    n.put(s.inputs[0], n.new("ShaderNodeTexCoord").outputs["Generated"])
    az = n.math("ARCTAN2", s.outputs[0], s.outputs[1])
    el = n.math("ARCSINE", s.outputs[2])
    c = n.new("ShaderNodeCombineXYZ")
    n.put(c.inputs[0], n.math("ADD", 0.5, n.math("DIVIDE", az, 2 * Sky.AZ)))
    n.put(c.inputs[1], n.math("DIVIDE", n.math("SUBTRACT", el, Sky.EL0), Sky.EL1 - Sky.EL0))
    tex, _ = n.image(img, c.outputs[0], ext="MIRROR")
    bg = n.new("ShaderNodeBackground")
    n.put(bg.inputs[0], tex)
    # the sky behind the camera is the brighter half: it lifts the tower out of the dark
    n.put(bg.inputs[1], n.remap(s.outputs[1], 0.35, -0.55, 1.0, 5.0))
    out = n.new("ShaderNodeOutputWorld")
    n.t.links.new(bg.outputs[0], out.inputs[0])
    w.cycles.sampling_method = "NONE"
    return w


# ----------------------------------------------------------------------------
#  LAMP AND BEAM
# ----------------------------------------------------------------------------
BEAM_HALF = math.radians(8.6)
BEAM_TILT = math.radians(-2.2)


def beam_axis(t):
    """+X at 0 s, then 18 degrees per second towards +Y."""
    a = math.radians(18.0 * t)
    return np.array([math.cos(a) * math.cos(BEAM_TILT), math.sin(a) * math.cos(BEAM_TILT), math.sin(BEAM_TILT)])


def lamp_level(t):
    """1 while it burns; flickers under water from 7.0 s and is dead at 8.0 s."""
    if t >= 8.0:
        return 0.0
    if t < 7.0:
        return 1.0
    return float(np.interp(t, [7.0, 7.12, 7.2, 7.33, 7.42, 7.5, 7.58, 7.7, 7.75, 7.83, 7.9, 8.0],
                        [1.0, 0.85, 0.35, 0.95, 0.80, 0.22, 0.75, 0.55, 0.12, 0.5, 0.18, 0.0]))


# ----------------------------------------------------------------------------
#  SCENE
# ----------------------------------------------------------------------------
def setup_device(scene):
    if DEVICE == "CPU":
        scene.cycles.device = "CPU"
        print("[scene] SCENE_DEVICE=CPU: rendering on the processor")
        return
    prefs = bpy.context.preferences.addons["cycles"].preferences
    try:
        prefs.compute_device_type = "METAL"
    except TypeError as err:
        raise RuntimeError("Cycles has no Metal support in this Blender build. This film is set up for a Mac with "
                           "Apple silicon. To test on another machine set SCENE_DEVICE=CPU.") from err
    prefs.refresh_devices()
    gpus = [d for d in prefs.devices if d.type == "METAL"]
    if not gpus:
        raise RuntimeError("No Metal GPU was found. To test without a GPU set SCENE_DEVICE=CPU.")
    for d in prefs.devices:
        d.use = d.type == "METAL"
    scene.cycles.device = "GPU"
    print("[scene] Metal:", ", ".join(d.name for d in gpus))


EXPOSURE = 1.0


def setup_render(scene):
    r, c = scene.render, scene.cycles
    r.engine = "CYCLES"
    setup_device(scene)
    r.resolution_x, r.resolution_y, r.resolution_percentage = W, H, 100
    r.pixel_aspect_x = r.pixel_aspect_y = 1.0
    r.fps, r.fps_base = FPS, 1.0
    scene.frame_start, scene.frame_end = 1, N_FRAMES
    r.film_transparent = False
    r.use_motion_blur = True
    r.motion_blur_shutter = SHUTTER
    r.motion_blur_position = "CENTER"
    r.use_persistent_data = False
    r.use_compositing = r.use_sequencer = False
    r.use_file_extension = True
    c.samples = SPP
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.02
    c.adaptive_min_samples = max(16, SPP // 4)
    c.use_denoising = True
    c.denoiser = "OPENIMAGEDENOISE"
    c.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    c.denoising_prefilter = "ACCURATE"
    c.denoising_quality = "HIGH"
    c.seed = SEED
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces = 3, 1, 2
    c.transmission_bounces, c.transparent_max_bounces, c.volume_bounces = 2, 6, 0
    c.caustics_reflective = c.caustics_refractive = False
    c.sample_clamp_indirect, c.sample_clamp_direct = 1.5, 6.0
    c.blur_glossy = 1.0
    scene.display_settings.display_device = "sRGB"
    v = scene.view_settings
    v.view_transform = "AgX"
    v.look = "AgX - Medium High Contrast"
    v.exposure, v.gamma = EXPOSURE, 1.0


class World:
    """Everything that is in the 3D scene."""

    def __init__(self):
        for coll in (bpy.data.objects, bpy.data.meshes, bpy.data.materials, bpy.data.lights, bpy.data.cameras):
            for x in list(coll):
                coll.remove(x)
        scene = self.scene = bpy.context.scene
        setup_render(scene)
        cam = bpy.data.cameras.new("camera")
        cam.sensor_fit = "VERTICAL"
        cam.angle_y = VFOV
        cam.clip_start, cam.clip_end = 0.1, 20000
        self.cam = bpy.data.objects.new("camera", cam)
        self.cam.rotation_mode = "QUATERNION"
        scene.collection.objects.link(self.cam)
        scene.camera = self.cam

        t0 = time.time()
        self.sea = Sea()
        self.rock = Rock()
        self.sky = Sky()
        self.foam = make_foam_tile(2048)
        foam = data_image("foam", self.foam)
        self.rip_img = data_image("ripples", np.zeros((self.sea.rip.n, self.sea.rip.n, 4), F32))
        build_world(self.sky.img)
        self.m_water = water_material(foam, self.rip_img, self.sea.rip.size)
        self.m_lamp = lamp_material()
        self.m_dist = distance_material()
        self.rock.build(rock_material())
        self.tower, self.glass, self.lens = build_tower(tower_material(), glass_material(), self.m_lamp)
        # one lamp: a narrow turning beam, and the glow that leaks from the lantern
        sp = self.spot = bpy.data.lights.new("beam", "SPOT")
        sp.color, sp.spot_size, sp.spot_blend, sp.shadow_soft_size = (1.0, 0.47, 0.13), 2 * BEAM_HALF * 1.6, 1.0, 0.25
        self.spot_ob = bpy.data.objects.new("beam", sp)
        self.spot_ob.rotation_mode = "QUATERNION"
        scene.collection.objects.link(self.spot_ob)
        pt = self.glow = bpy.data.lights.new("glow", "POINT")
        pt.color, pt.shadow_soft_size, pt.specular_factor = tuple(WARM), 0.35, 0.15
        ob = bpy.data.objects.new("glow", pt)
        ob.location = LAMP
        scene.collection.objects.link(ob)
        self.sea_ob = None
        print(f"[scene] built in {time.time() - t0:.1f} s")

    def place_camera(self, frame):
        from mathutils import Matrix
        self.cam.animation_data_clear()
        for f in (frame - 1, frame, frame + 1):
            pos, r, u, fw = camera_pose(frame_time(f))
            m = Matrix((r, u, -fw)).transposed()
            self.cam.location = pos
            q = m.to_quaternion()
            if f > frame - 1 and q.dot(last) < 0:
                q.negate()
            last = q
            self.cam.rotation_quaternion = q
            self.cam.keyframe_insert("location", frame=f)
            self.cam.keyframe_insert("rotation_quaternion", frame=f)
        self.scene.frame_set(frame)

    def update(self, frame):
        from mathutils import Vector
        t = frame_time(frame)
        self.place_camera(frame)
        self.sky.update(t)
        self.rock.update(t)
        rip = np.repeat(self.sea.rip.height(t)[..., None], 4, -1)
        self.rip_img.pixels.foreach_set(rip.ravel())
        self.rip_img.update()
        # lamp
        k = lamp_level(t)
        ax = beam_axis(t)
        self.spot_ob.location = Vector(LAMP) + Vector(ax) * 2.35
        self.spot_ob.rotation_quaternion = Vector(ax).to_track_quat("-Z", "Y")
        # a lens keeps the beam together: its light on the water does not fall with the square of the distance
        yc = float(wave_state(np.zeros(1), t)[0][0])
        reach = min(max((yc - 7.0) / max(ax[1], 0.2), 22.0), 110.0)
        self.spot.energy = 95.0 * reach ** 2 * k
        self.glow.energy = 260.0 * k
        self.m_lamp.node_tree.nodes["lamp"].inputs[1].default_value = 26.0 * k + 0.02
        # sea and wave
        X, Y0, P, V, a = self.sea.build(t)
        attrs = self.water_attributes(X, Y0, P, a, t)
        attrs["velocity"] = V.reshape(-1, 3)
        me = new_mesh("sea", P.reshape(-1, 3), grid_faces(*X.shape), self.m_water, attrs)
        if self.sea_ob is None:
            self.sea_ob = add_object("sea", me)
            self.sea_ob.cycles.use_motion_blur = True
        else:
            old = self.sea_ob.data
            self.sea_ob.data = me
            bpy.data.meshes.remove(old)

    def water_attributes(self, X, Y0, P, a, t):
        s = self.sea
        xi, on, st, h = a["xi"], a["on"], a["st"], a["h"]
        big = np.clip(h / 60.0, 0, 1)
        # texture coordinates in metres: still water <-> water that climbs the face
        near = sstep(-0.70, -0.40, xi) * sstep(6.0, 22.0, h)
        uv = np.zeros(X.shape + (3,), F32)
        uv[..., 0] = X
        uv[..., 1] = lerp(Y0, a["sw"] * 0.62 + 40.0, sstep(0.45, 0.55, near))
        uvs = np.zeros(X.shape + (3,), F32)
        bend = 3.2 * samp(s.lump, X / 160.0, a["sw"] / 170.0)
        uvs[..., 0] = (X + bend + 0.10 * a["s"]) / 33.0
        uvs[..., 1] = a["sw"] / 74.0
        # open sea
        fold = samp(s.f_big, X / s.big.size, Y0 / s.big.size)
        fold2 = samp(s.f_small, X / s.small.size + 0.13, Y0 / s.small.size)
        n = samp(s.patch, X / 61.0, Y0 / 47.0)
        n2 = samp(s.patch, X / 17.0 + 0.3, Y0 / 15.0)
        crest = sstep(0.5, 2.2, P[..., 2])
        lace = 0.20 + 0.085 * n + 0.05 * n2 + 0.42 * fold + 0.16 * fold2 + 0.10 * crest
        thick = 0.80 * sstep(0.30, 0.95, fold + 0.12 * n2) + 0.22 * fold2 * crest
        # white water around the rock, renewed by every hit
        rr = np.sqrt((X / 11.0) ** 2 + ((P[..., 1] + 0.3) / 8.0) ** 2)
        wash = 0.0
        for tb, k in ROCK_HITS:
            q = t - tb
            if q > -0.2:
                front = 1.0 + 0.55 * max(q, 0) ** 0.7
                wash = wash + k * math.exp(-max(q, 0) / 1.7) * min(1, (q + 0.2) / 0.3) * np.exp(-((rr - front * 0.95) / (0.22 + 0.12 * max(q, 0))) ** 2)
        ring = np.exp(-np.clip(rr - 0.95, 0, 9) / 0.42)
        lace = lace + 0.34 * ring + 0.35 * np.clip(wash, 0, 1.3)
        thick = thick + 0.34 * ring * (1 + 0.5 * n2) + 0.42 * np.clip(wash, 0, 1.3) * (0.8 + 0.3 * n)
        surge = float(sstep(6.9, 7.8, t))
        lace = lace + 0.35 * surge
        thick = thick + surge * (0.46 + 0.2 * n2)
        # the giant wave
        w = sstep(0.0, 1.0, near)
        up = sstep(-0.45, -0.02, xi)
        streak = big * (0.075 + 0.05 * a["n1"] + 0.03 * a["n2"] + 0.07 * up)
        lip = a["lip"] * np.clip(0.35 + 0.65 * (st - 0.4), 0, 1.25)
        crest_foam = lip * (0.60 + 0.20 * a["n2"] + 0.10 * a["n3"]) + 0.55 * np.exp(-((xi + 0.012) / 0.028) ** 2) * big * np.clip(st, 0, 1)
        lace_w = 0.05 * big + 0.05 * a["n2"] + 0.25 * crest_foam
        foot = np.exp(-((xi + 0.55) / 0.10) ** 2) * big
        lace_w = lace_w + 0.25 * foot
        rough = a["rough"]
        boil = np.clip(0.88 + 0.13 * a["r1"] + 0.10 * a["r2"] + 0.08 * a["n2"], 0, 0.97) * sstep(-0.74, -0.60, xi)
        thick_w = lerp(crest_foam, np.maximum(boil, crest_foam), rough)
        cover = np.stack([np.clip(lerp(lace, lace_w, w), 0, 0.93), np.clip(streak * w, 0, 0.8), np.clip(lerp(thick, thick_w, w), 0, 0.97)], -1)
        cover[..., 2] = np.where(cover[..., 2] < 0.03, -0.3, cover[..., 2])
        # thin water: the lip, and the tops of steep little waves
        thin_w = sstep(-0.21, -0.035, xi) * (1 - sstep(0.02, 0.10, xi)) * sstep(0.35, 1.3, st) * big * (0.55 + 0.18 * a["n2"])
        thin_s = 0.13 * sstep(0.9, 2.6, P[..., 2]) + 0.10 * fold
        thin = np.clip(lerp(thin_s, thin_w * (1 - rough), w), 0, 1)
        ripple = lerp(1.0, 1.5, w)
        soft = 0.10 * w * (1 - 0.5 * up) + 0.05 * sstep(100, 500, P[..., 1])
        body = np.stack([thin, ripple, soft], -1)
        return {"uv": uv.reshape(-1, 3), "uvs": uvs.reshape(-1, 3), "cover": cover.reshape(-1, 3), "body": body.reshape(-1, 3)}


def read_exr(path):
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    buf = np.empty(w * h * img.channels, F32)
    img.pixels.foreach_get(buf)
    a = buf.reshape(h, w, img.channels)[::-1, :, :3].copy()
    bpy.data.images.remove(img)
    os.remove(path)
    return a


def render_to_array(scene, tmp, name):
    s = scene.render.image_settings
    s.media_type = "IMAGE"
    s.file_format, s.color_mode, s.color_depth, s.exr_codec = "OPEN_EXR", "RGB", "32", "NONE"
    path = os.path.join(tmp, name + ".exr")
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    if not os.path.isfile(path):
        raise RuntimeError(f"Cycles did not write {path}")
    return read_exr(path)


def render_beauty(world, tmp):
    return render_to_array(world.scene, tmp, "beauty")


def render_distance(world, tmp):
    """Distance along the view axis at twice the picture size, one sample."""
    sc = world.scene
    r, c = sc.render, sc.cycles
    keep = (c.samples, c.use_adaptive_sampling, c.use_denoising, r.use_motion_blur, c.pixel_filter_type, c.sample_clamp_direct, sc.world)
    r.resolution_x, r.resolution_y = 2 * W, 2 * H
    c.samples, c.use_adaptive_sampling, c.use_denoising, r.use_motion_blur, c.pixel_filter_type = 1, False, False, False, "BOX"
    c.sample_clamp_direct = 0.0                                       # distances must not be clipped
    layer = bpy.context.view_layer
    layer.material_override = world.m_dist
    sc.world = None
    world.glass.hide_render = True
    try:
        d = render_to_array(sc, tmp, "distance")[..., 0]
    finally:
        world.glass.hide_render = False
        layer.material_override = None
        r.resolution_x, r.resolution_y = W, H
        c.samples, c.use_adaptive_sampling, c.use_denoising, r.use_motion_blur, c.pixel_filter_type, c.sample_clamp_direct, sc.world = keep
    return np.where(d <= 0.01, 1e6, d).astype(F32)


# ----------------------------------------------------------------------------
#  SPRAY
#  Drops are thrown in jets -> strings -> drops.  Each one follows the exact
#  solution of gravity + linear air drag in the wind, so any time can be asked
#  for directly.  Big drops fly far, small ones stop quickly and drift as mist.
# ----------------------------------------------------------------------------
G = 9.81


class Spray:
    def __init__(self, rng, n_jets, strings, drops, sizes=(0.0025, 0.05), kbase=(0.7, 2.2), string_len=0.10):
        """Sets the hierarchy up; the caller fills jet and string launch data."""
        self.nj, self.ns = n_jets, strings
        self.n = max(int(n_jets * strings * drops * DROPS), 1000)
        self.rng = rng
        self.js = np.repeat(np.arange(n_jets), strings)              # string -> jet
        ns = n_jets * strings
        self.sd = rng.integers(0, ns, self.n).astype(np.int32)       # drop -> string
        # radius: many small, few large
        u = rng.random(self.n).astype(F32)
        lo, hi = sizes
        p = -1.1
        self.r = ((lo ** p + u * (hi ** p - lo ** p)) ** (1 / p)).astype(F32)
        ks = np.exp(rng.uniform(np.log(kbase[0]), np.log(kbase[1]), ns)).astype(F32)
        self.k = np.clip(ks[self.sd] * (0.012 / self.r) ** 0.30 * np.exp(rng.normal(0, 0.10, self.n)), 0.25, 7.0).astype(F32)
        self.du = (rng.random(self.n) ** 1.5 * string_len).astype(F32)

    def launch(self, tb, p0, v0, jitter_p=0.10, jitter_v=0.05):
        """tb, p0, v0 per string."""
        rng = self.rng
        sp = np.linalg.norm(v0, axis=1)
        s = self.sd
        self.tb = tb.astype(F32)[s] + self.du
        self.p0 = (p0[s] + rng.normal(0, jitter_p, (self.n, 3))).astype(F32)
        self.v0 = (v0[s] * (1 + rng.normal(0, 0.05, self.n))[:, None] + rng.normal(0, 1, (self.n, 3)) * (jitter_v * sp[s] + 0.12)[:, None]).astype(F32)
        o = np.argsort(self.tb)
        for name in ("tb", "p0", "v0", "k", "r"):
            setattr(self, name, getattr(self, name)[o])
        del self.sd, self.du, self.js
        self.gain = 1.0
        self.life = 3.0
        return self

    def at(self, t):
        """Positions, velocities, radii and ages of the drops alive at time t."""
        i0, i1 = np.searchsorted(self.tb, [t - self.life, t])
        if i1 - i0 < 1:
            return None
        s = slice(i0, i1)
        a = (t - self.tb[s])[:, None]
        k = self.k[s][:, None]
        vt = np.repeat(WIND[None, :], i1 - i0, 0)
        vt[:, 2] -= (G / k[:, 0])
        e = np.exp(-k * a)
        d = self.v0[s] - vt
        return self.p0[s] + vt * a + d * (1 - e) / k, vt + d * e, self.r[s], a[:, 0], k[:, 0]


def smooth_random(rng, x, scale, octaves=3):
    """1D noise that makes neighbouring strings fly together."""
    out = np.zeros_like(x)
    for o in range(octaves):
        f = 2 ** o / scale
        tab = rng.standard_normal(4096)
        q = x * f + 1000.0
        i = np.floor(q).astype(int)
        w = q - i
        w = w * w * (3 - 2 * w)
        out += (tab[i % 4096] * (1 - w) + tab[(i + 1) % 4096] * w) / 1.6 ** o
    return out


def make_rock_spray():
    out = []
    for i, (tb, power) in enumerate(ROCK_HITS):
        rng = np.random.default_rng(SEED + 200 + i)
        s = Spray(rng, 150, 40, 75, string_len=0.13, kbase=(0.35, 1.5))
        j = s.js
        n = len(j)
        # around the back and the sides of the rock, strongest left and right
        side = np.where(rng.random(150) < 0.5, -1.0, 1.0)
        ang = np.radians(np.where(rng.random(150) < 0.80, rng.normal(28, 24, 150), rng.uniform(40, 90, 150)))
        ang = np.clip(ang, -0.5, 1.6)
        lift = np.exp(0.38 * smooth_random(rng, side * (ang * 6 + 3), 1.2))
        a = ang[j] + rng.normal(0, 0.035, n)
        sd = side[j]
        p0 = np.stack([sd * np.cos(a) * 10.4, -0.3 + np.sin(a) * 8.6, np.full(n, 0.4)], 1) + rng.normal(0, 0.25, (n, 3))
        up = (6.4 + 3.4 * rng.random(150))[j] * lift[j] * power * rng.uniform(0.5, 1.12, n)
        up = np.minimum(up, 13.2)
        out_ = (2.2 + 2.6 * rng.random(150))[j] * rng.uniform(0.3, 1.2, n)
        v0 = np.stack([sd * np.cos(a) * out_ * 1.2, np.sin(a) * out_ * 0.5 - 1.6 - 1.4 * rng.random(n), up], 1)
        t0 = tb + 0.16 * np.abs(sd * 0.5 + rng.normal(0, 0.5, 150)[j]) + rng.random(n) ** 1.6 * 0.55
        s.launch(t0, p0, v0, 0.12, 0.05)
        s.life, s.gain = 2.6, 1.25
        out.append(s)
    # a low, continuous lap of white water along the water line
    rng = np.random.default_rng(SEED + 230)
    s = Spray(rng, 420, 24, 45, string_len=0.12, kbase=(0.5, 1.8))
    j = s.js
    n = len(j)
    a = rng.uniform(0, 2 * math.pi, 420)[j] + rng.normal(0, 0.03, n)
    p0 = np.stack([np.cos(a) * 10.8, -1.1 + np.sin(a) * 9.6, np.full(n, 0.0)], 1) + rng.normal(0, 0.2, (n, 3))
    v0 = np.stack([np.cos(a) * 1.4, np.sin(a) * 0.8 - 0.8, rng.uniform(1.2, 5.2, 420)[j] * rng.uniform(0.5, 1.1, n)], 1)
    s.launch(rng.uniform(-1.2, 7.2, 420)[j] + rng.random(n) * 0.3, p0, v0, 0.10, 0.08)
    s.life, s.gain = 1.4, 0.8
    out.append(s)
    return out


def wave_points(x, xi, tb):
    """Points on the giant wave (without its relief) at individual times."""
    P = np.empty((len(x), 3), F32)
    edges = np.linspace(tb.min(), tb.max() + 1e-6, 61)
    which = np.clip(np.searchsorted(edges, tb, side="right") - 1, 0, 59)
    for b in range(60):
        m = which == b
        if not m.any():
            continue
        # interpolate between the two edges of the time slot
        q = []
        for t in (edges[b], edges[b + 1]):
            yc, h, st = wave_state(x[m], t)
            py, pz, _, _, _ = wave_curve(xi[m].astype(F32), h, st)
            q.append(np.stack([x[m], yc + py, pz], 1))
        k = ((tb[m] - edges[b]) / (edges[b + 1] - edges[b]))[:, None]
        P[m] = q[0] + (q[1] - q[0]) * k
    return P


def make_crest_spray():
    """Wind tears spray off the crest; it is left behind and drops slowly."""
    rng = np.random.default_rng(SEED + 240)
    s = Spray(rng, 1500, 26, 48, string_len=0.09, kbase=(1.0, 3.6), sizes=(0.0025, 0.03))
    j = s.js
    n = len(j)
    x = rng.uniform(-27, 27, 1500)
    tb = 4.0 + 3.5 * rng.random(1500) ** 0.75
    gust = np.exp(0.75 * smooth_random(rng, x + 9 * tb, 3.2))
    xs = x[j] + rng.normal(0, 0.45, n)
    ts = tb[j] + rng.random(n) * 0.16
    xi = rng.uniform(-0.055, 0.02, n)
    p0 = wave_points(xs, xi, ts)
    p1 = wave_points(xs, xi, ts + 0.05)
    vel = (p1 - p0) / 0.05
    v0 = vel * np.array([0, 0.62, 0.85]) + np.stack([rng.normal(-2, 2.0, n), rng.normal(1, 2, n), (2.0 + 5.0 * rng.random(1500))[j] * gust[j] * rng.uniform(0.4, 1.2, n)], 1)
    s.launch(ts, p0, v0, 0.22, 0.06)
    s.life, s.gain = 2.3, 1.8
    # water that falls from the edge of the lip
    rng = np.random.default_rng(SEED + 241)
    q = Spray(rng, 900, 26, 46, string_len=0.10, kbase=(0.25, 1.1))
    j = q.js
    n = len(j)
    x = rng.uniform(-26, 26, 900)
    tb = rng.uniform(5.75, 7.55, 900)
    keep = np.exp(0.8 * smooth_random(rng, x, 2.4))
    xs = x[j] + rng.normal(0, 0.35, n)
    ts = tb[j] + rng.random(n) * 0.12
    xi = rng.uniform(-0.115, -0.055, n)
    p0 = wave_points(xs, xi, ts)
    vel = (wave_points(xs, xi, ts + 0.05) - p0) / 0.05
    v0 = vel * np.array([0, 0.9, 0.6]) + np.stack([rng.normal(0, 1.2, n), -(3 + 7 * rng.random(900))[j] * np.minimum(keep[j], 2.2), rng.normal(1.5, 2.2, n)], 1)
    q.launch(ts, p0, v0, 0.25, 0.05)
    q.life, q.gain = 1.9, 1.15
    return [s, q]


def make_impact_spray():
    """The wave strikes tower and rock: up, around both sides and forward."""
    out = []
    #  jets, strings, drops, first, last, kind
    for i, (nj, ns, nd, t0, t1, kind) in enumerate(((620, 40, 62, 6.74, 7.75, "side"), (300, 36, 60, 6.86, 8.0, "wrap"),
                                                    (260, 34, 50, 6.80, 7.7, "top"), (420, 34, 58, 6.72, 8.3, "low"))):
        rng = np.random.default_rng(SEED + 250 + i)
        s = Spray(rng, nj, ns, nd, string_len=0.085, kbase=(0.9, 2.5) if kind != "low" else (0.6, 1.9))
        j = s.js
        n = len(j)
        side = np.where(rng.random(nj) < 0.5, -1.0, 1.0)
        tb = t0 + (t1 - t0) * rng.random(nj) ** 1.7
        late = (tb - t0) / (t1 - t0)
        if kind == "side":
            z = 1.5 + 30 * rng.random(nj) ** 1.15
            elev = np.radians(np.clip(rng.normal(50, 21, nj), 4, 88))
            speed = (24 + 42 * rng.random(nj) ** 1.2) * (1 - 0.35 * late) * np.exp(0.24 * smooth_random(rng, side * (elev * 9 + 20), 1.3))
            fwd = -(3 + 15 * rng.random(nj))
            p = np.stack([side * (3.4 + 1.5 * rng.random(nj)), 2.2 + 2.6 * rng.random(nj), z], 1)
            v = np.stack([side * np.cos(elev) * speed, fwd, np.sin(elev) * speed], 1)
        elif kind == "wrap":                                          # closes in front of the tower
            z = 3 + 27 * rng.random(nj)
            p = np.stack([side * (4.6 + 1.0 * rng.random(nj)), 0.5 - 2 * rng.random(nj), z], 1)
            v = np.stack([-side * (2 + 9 * rng.random(nj)), -(9 + 13 * rng.random(nj)), 5 + 17 * rng.random(nj)], 1)
        elif kind == "top":                                           # thrown over the lantern
            p = np.stack([rng.uniform(-4.5, 4.5, nj), 2.5 + 2 * rng.random(nj), 27 + 9 * rng.random(nj)], 1)
            v = np.stack([rng.normal(0, 13, nj), -(4 + 15 * rng.random(nj)), 9 + 28 * rng.random(nj)], 1)
        else:                                                         # the rock
            a = rng.uniform(-0.35, 1.5, nj)
            p = np.stack([side * np.cos(a) * 9.5, np.sin(a) * 7.5 - 1, 0.6 + 2.5 * rng.random(nj)], 1)
            v = np.stack([side * (4 + 17 * rng.random(nj)), -(4 + 13 * rng.random(nj)), 7 + 21 * rng.random(nj)], 1)
        spread = 0.040 * np.linalg.norm(v, axis=1)[j][:, None]
        v0 = v[j] * rng.uniform(0.18, 1.12, n)[:, None] + rng.normal(0, 1, (n, 3)) * spread
        s.launch(tb[j] + rng.random(n) * 0.17, p[j] + rng.normal(0, 0.45, (n, 3)), v0, 0.16, 0.045)
        s.life, s.gain = 3.0, {"side": 1.0, "wrap": 0.75, "top": 0.8, "low": 1.0}[kind]
        out.append(s)
    return out


def bore_front(t):
    """Y of the front of the white water that runs from the tower to the camera."""
    return key(t, [7.3, 7.8, 8.5, 9.2, 9.8, 10.3, 11.0], [0.0, -6.0, -18.0, -32.0, -43.0, -48.0, -50.0])


def make_bore_spray():
    """The wall of foam: a tumbling front that keeps throwing water ahead."""
    rng = np.random.default_rng(SEED + 260)
    nj = 2600
    s = Spray(rng, nj, 36, 48, string_len=0.13, kbase=(0.5, 2.0), sizes=(0.0025, 0.03))
    j = s.js
    n = len(j)
    tb = 7.45 + 2.75 * rng.random(nj)
    x = rng.uniform(-1, 1, nj) * (0.27 * (bore_front(tb) + 50) + 6.5)
    lift = np.exp(0.30 * smooth_random(rng, x + 11 * tb, 3.0))
    top = 15.5 + 3.0 * smooth_random(rng, x + 40, 7.0)
    z = top * rng.random(nj) ** 1.1
    p = np.stack([x, bore_front(tb) + 5.5 * (z / 15) + rng.uniform(0, 5.0, nj), z], 1)
    sp = -(bore_front(tb + 0.05) - bore_front(tb)) / 0.05
    v = np.stack([rng.normal(0, 3.2, nj), -sp * rng.uniform(0.7, 1.35, nj), (3 + 9.5 * rng.random(nj)) * lift], 1)
    v0 = v[j] * rng.uniform(0.6, 1.15, n)[:, None] + rng.normal(0, 1.3, (n, 3))
    s.launch(tb[j] + rng.random(n) * 0.22, p[j] + rng.normal(0, 0.5, (n, 3)), v0, 0.14, 0.06)
    s.life, s.gain = 1.9, 5.5
    return [s]


class Air:
    """Point-renders spray, mist, rain, beam and lens water over the Cycles picture."""

    #          x0     x1     y0     y1    z0    z1   cell
    GRID = (-34.0, 34.0, -56.0, 112.0, -2.0, 82.0, 2.0)

    def __init__(self):
        t0 = time.time()
        self.groups = make_rock_spray() + make_crest_spray() + make_impact_spray() + make_bore_spray()
        self.turb = np.stack([spectral_noise(256, 1.7, SEED + 270 + i, kmin=2) for i in range(3)], -1)
        self.fog_n = spectral_noise(512, 1.6, SEED + 280, kmin=2)
        self.fog_f = spectral_noise(512, 1.1, SEED + 281, kmin=4)
        self.foam = None                                               # set in main(): shared with the sea
        rng = np.random.default_rng(SEED + 290)
        self.rain = []
        for near, far, count in ((2.6, 9.0, 1500), (9.0, 28.0, 16000), (28.0, 75.0, 38000)):
            self.rain.append((near, far, rng.random((count, 3)).astype(F32), rng.uniform(0.8, 1.15, count).astype(F32), rng.uniform(0.4, 1.0, count).astype(F32)))
        self.lens = rng.random((9, 4))
        total = sum(g.n for g in self.groups)
        print(f"[scene] {total / 1e6:.1f} million drops prepared in {time.time() - t0:.1f} s")

    # -- lighting ---------------------------------------------------------------
    def cells(self, P):
        x0, x1, y0, y1, z0, z1, c = self.GRID
        shape = (int((x1 - x0) / c), int((y1 - y0) / c), int((z1 - z0) / c))
        i = np.clip(((P[:, 0] - x0) / c).astype(np.int32), 0, shape[0] - 1)
        j = np.clip(((P[:, 1] - y0) / c).astype(np.int32), 0, shape[1] - 1)
        k = np.clip(((P[:, 2] - z0) / c).astype(np.int32), 0, shape[2] - 1)
        return (i * shape[1] + j) * shape[2] + k, shape

    def light_grid(self, P, area, t):
        """Sky light and lamp light that reach each cell through the spray."""
        idx, shape = self.cells(P)
        x0, _, y0, _, z0, _, c = self.GRID
        tau = np.bincount(idx, area, minlength=shape[0] * shape[1] * shape[2]).reshape(shape).astype(F32) / (c * c)
        for ax in range(3):                                            # soften the cells
            tau = (np.roll(tau, 1, ax) + 2 * tau + np.roll(tau, -1, ax)) / 4
        above = np.cumsum(tau[:, :, ::-1], 2)[:, :, ::-1] - 0.5 * tau
        front = np.cumsum(tau, 1) - 0.5 * tau
        left, right = np.cumsum(tau, 0) - 0.5 * tau, np.cumsum(tau[::-1], 0)[::-1] - 0.5 * tau
        q = 0.75
        sky = 0.05 + 0.45 * np.exp(-q * above) + 0.30 * np.exp(-q * front) + 0.10 * np.exp(-q * left) + 0.10 * np.exp(-q * right)
        gx = x0 + (np.arange(shape[0]) + 0.5) * c
        gy = y0 + (np.arange(shape[1]) + 0.5) * c
        gz = z0 + (np.arange(shape[2]) + 0.5) * c
        D = np.stack(np.meshgrid(gx, gy, gz, indexing="ij"), -1).astype(F32) - LAMP
        lamp_tau = np.zeros(shape, F32)
        dist = np.linalg.norm(D, axis=-1)
        steps = 10
        for s in range(steps):
            q_ = (LAMP + D * ((s + 0.5) / steps)).reshape(-1, 3)
            lamp_tau += tau.ravel()[self.cells(q_)[0]].reshape(shape)
        lamp_tau *= dist / steps / c
        return idx, sky.ravel(), np.exp(-0.45 * lamp_tau).ravel()

    @staticmethod
    def beam_factor(D, t):
        """Relative brightness inside the beam for points D (relative to the lamp)."""
        ax = beam_axis(t).astype(F32)
        a = D @ ax
        r2 = np.einsum("...i,...i->...", D, D)
        off = np.sqrt(np.maximum(r2 - a * a, 0))
        w = np.maximum(a, 0.1) * math.tan(BEAM_HALF)
        return np.where(a > 1.6, np.exp(-(off / (w * 0.78 + 0.30)) ** 2 * 1.1), 0), np.maximum(a, 1.0)

    # -- splatting ----------------------------------------------------------------
    BINS = (0.0, 7.0, 16.0, 30.0, None, 72.0, 105.0, 1e5)               # None = the tower's axis

    def spray(self, img, dist2, t, frame):
        pose0 = camera_pose(t)
        rng = np.random.default_rng(SEED * 1000 + frame)
        parts = []
        for g in self.groups:
            q = g.at(t)
            if q is None:
                continue
            P, V, r, age, k = q
            # slow swirl of the air: only the small drops follow it
            sw = samp(self.turb, P[:, 0] / 19 + 0.1 * t, (P[:, 2] * 0.8 + P[:, 1] * 0.6) / 19) * (0.55 * np.minimum(age, 2.0) * np.minimum(k / 2.5, 1.0))[:, None]
            P += sw
            self.keep_out_of_tower(P, V)
            px, py, z = project(P, pose0)
            m = (px > -40) & (px < W + 40) & (py > -40) & (py < H + 40) & (z > 0.5) & (P[:, 2] > -1.5)
            fade = np.clip((g.life - age) / (0.35 * g.life), 0, 1) * np.clip(age / 0.03, 0.2, 1)
            # one splat stands for a small family of drops of that size
            area = (4.2 * g.gain * (math.pi * r * r) ** 0.62 * 0.034 * fade / max(DROPS, 1e-3) * sstep(3.0, 9.0, z)).astype(F32)      # nothing large right at the lens
            parts.append((P[m], V[m], r[m], area[m]))
        if not parts:
            return img, None
        P, V, r, area = (np.concatenate([p[i] for p in parts]) for i in range(4))
        idx, sky, lamp = self.light_grid(P, area, t)
        D = P - LAMP
        d2 = np.einsum("ij,ij->i", D, D)
        lv = lamp_level(t)
        warm = np.zeros(len(P), F32)
        if lv > 0:
            b, along = self.beam_factor(D, t)
            warm = lv * lamp[idx] * (5.5 / (d2 + 5.0) + 26.0 * b / (along * along + 25.0) * 6.0)
        cool = sky[idx]
        bins = [pose_depth(np.zeros(3), pose0) if b is None else b for b in self.BINS]
        nb = len(bins) - 1
        buf = {}
        dt = SHUTTER / FPS
        speed_px = np.linalg.norm(V, axis=1) * dt * FPX / np.maximum((P - pose0[0].astype(F32)) @ pose0[3].astype(F32), 0.5)
        rad0 = np.sqrt(area / math.pi) * FPX / np.maximum((P - pose0[0].astype(F32)) @ pose0[3].astype(F32), 0.5)
        fast = (speed_px > 3.0) | (rad0 > 1.0)
        jobs = []
        for sel, steps in ((~fast, 3), (fast, 11)):
            if sel.any():
                jobs += [(sel, s, steps) for s in range(steps)]
        whole = (P, V, area, warm, cool)
        for sel, s, steps in jobs:
            if s == 0:
                P, V, area, warm, cool = (q[sel] for q in whole)
            o = ((s + rng.random(len(P), dtype=F32)) / steps - 0.5) * dt
            Q = P + V * o[:, None]
            px, py, z = project(Q, camera_pose(t + (s + 0.5 - steps / 2) / steps * dt))
            rad = np.sqrt(area / math.pi) * FPX / np.maximum(z, 0.3)
            if steps > 3:                                              # a clump is never a round dot
                px += rng.standard_normal(len(P), dtype=F32) * rad * 1.9
                py += rng.standard_normal(len(P), dtype=F32) * rad * 1.9
                rad = rad * 0.42
            level = np.clip(np.ceil(np.log2(np.maximum(rad, 1e-3) / 1.6)), 0, 5).astype(np.int32)
            ix, iy = (px * 2).astype(np.int32), (py * 2).astype(np.int32)
            ok = (ix >= 0) & (ix < 2 * W) & (iy >= 0) & (iy < 2 * H) & (z > 0.4)
            hidden = np.zeros(len(P), bool)
            hidden[ok] = dist2[iy[ok], ix[ok]] < z[ok] - 0.05
            ok = (z > 0.4) & ~hidden
            layer = np.searchsorted(np.asarray(bins[1:-1]), z)
            for L in range(6):
                f = 2 ** L
                w, h = W // f + 3, H // f + 3
                m = np.nonzero(ok & (level == L))[0]
                if len(m) == 0:
                    continue
                jx = np.floor(px[m] / f + rng.random(len(m), dtype=F32) + 0.5).astype(np.int32)
                jy = np.floor(py[m] / f + rng.random(len(m), dtype=F32) + 0.5).astype(np.int32)
                good = (jx >= 0) & (jx < w) & (jy >= 0) & (jy < h)
                m, jx, jy = m[good], jx[good], jy[good]
                at = (layer[m] * h + jy) * w + jx
                a = area[m] * (FPX / z[m] / f) ** 2 / steps
                key_ = L
                if key_ not in buf:
                    buf[key_] = np.zeros((3, nb, h, w), F32)
                n_ = nb * h * w
                buf[key_][0] += np.bincount(at, a, minlength=n_).reshape(nb, h, w)
                buf[key_][1] += np.bincount(at, a * cool[m], minlength=n_).reshape(nb, h, w)
                if lv > 0:
                    buf[key_][2] += np.bincount(at, a * warm[m], minlength=n_).reshape(nb, h, w)
        full = np.zeros((3, nb, H, W), F32)
        yy, xx = np.arange(H, dtype=F32) + 0.5, np.arange(W, dtype=F32) + 0.5
        for L, b in buf.items():
            f = 2 ** L
            full += bilinear_grid(b, yy / f + 0.5 + (0.0), xx / f + 0.5)
        sky_c = SPRAY_SKY * (1.0 + 2.2 * Sky.flash(t))
        for b in range(nb - 1, -1, -1):
            tau = full[0, b]
            if tau.max() <= 0:
                continue
            cl, wm = full[1, b], full[2, b]
            # part of the water is too fine to resolve: a soft volume that moves with it
            out = []
            for a in (tau, cl, wm):
                if a.max() <= 0:
                    out.append(a)
                    continue
                out.append(0.80 * a + 0.12 * gauss_blur(a, 3.0 * SCALE) + 0.09 * gauss_blur(a, 11 * SCALE) + 0.05 * gauss_blur(a, 30 * SCALE))
            tau, cl, wm = out
            inv = 1 / np.maximum(tau, 1e-6)
            c = (cl * inv)[..., None] * sky_c + (wm * inv)[..., None] * WARM * 1.0
            zc = 0.5 * (bins[b] + min(bins[b + 1], 130.0))
            air = math.exp(-FOG_DENS * zc)
            c = c * air + FOG * (1 - air)
            al = (1 - np.exp(-tau))[..., None]
            img = img * (1 - al) + c * al
        return img, full[0]

    @staticmethod
    def keep_out_of_tower(P, V):
        z = P[:, 2] - FOOT
        near = np.nonzero((np.abs(P[:, 0]) < 5.6) & (np.abs(P[:, 1]) < 5.6) & (z < Z_ROOF) & (z > -4))[0]
        if len(near) == 0:
            return
        zz = z[near]
        R = np.where(zz < Z_PLINTH, 5.0, np.where(zz < 22.0, tower_radius(zz), np.where(zz < Z_DECK + 1.2, 3.35, np.where(zz < 27.2, 2.3, 2.3 * np.sqrt(np.clip(1 - (zz - 27.2) / 2.8, 0, 1)))))) + 0.12
        r = np.maximum(np.hypot(P[near, 0], P[near, 1]), 1e-3)
        inn = r < R
        n = near[inn]
        s = (R[inn] / r[inn]) * (1 + 0.10 * np.modf(np.abs(P[n, 2]) * 7.31)[0])
        nx, ny = P[n, 0] / r[inn], P[n, 1] / r[inn]
        P[n, 0] *= s
        P[n, 1] *= s
        vn = np.minimum(V[n, 0] * nx + V[n, 1] * ny, 0)              # slides along the wall
        V[n, 0] -= vn * nx
        V[n, 1] -= vn * ny

    # -- beam ---------------------------------------------------------------------
    def beam(self, img, dist2, t):
        lv = lamp_level(t)
        if lv <= 0:
            return img
        h, w = H // 2, W // 2
        pos, r, u, f = camera_pose(t)
        x = (np.arange(w, dtype=F32) + 0.5) * W / w
        y = (np.arange(h, dtype=F32) + 0.5) * H / h
        xx, yy = np.meshgrid((x - W / 2) / FPX, (H / 2 - y) / FPX)
        d = (f[None, None] + xx[..., None] * r + yy[..., None] * u).astype(F32)    # unit depth
        ax = beam_axis(t).astype(F32)
        o = (pos - LAMP).astype(F32)
        c2 = math.cos(BEAM_HALF * 2.3) ** 2
        dv, ov = d @ ax, float(o @ ax)
        A = dv * dv - c2 * np.einsum("...i,...i->...", d, d)
        B = 2 * (dv * ov - c2 * (d @ o))
        C = ov * ov - c2 * float(o @ o)
        disc = B * B - 4 * A * C
        sq = np.sqrt(np.maximum(disc, 0))
        A = np.where(np.abs(A) < 1e-7, 1e-7, A)
        s1, s2 = (-B - sq) / (2 * A), (-B + sq) / (2 * A)
        s0, s1 = np.minimum(s1, s2), np.maximum(s1, s2)
        f0, f1 = ov + s0 * dv > 0, ov + s1 * dv > 0                    # only the forward nappe
        lo = np.where(f0 & f1, s0, np.where(f0, 0.0, s1))
        hi = np.where(f0 & f1, s1, np.where(f0, s0, 400.0))
        # wall of water behind: stop there
        block = dist2[: 4 * h, : 4 * w].reshape(h, 4, w, 4).max((1, 3))
        axis_depth = pose_depth(LAMP, (pos, r, u, f))
        hi = np.where(block > axis_depth + 1.5, np.minimum(hi, block), hi)
        m = (disc > 0) & (f0 | f1) & (hi > lo)
        acc = np.zeros((h, w), F32)
        if m.any():
            n = 26
            dm, l0, l1 = d[m], np.maximum(lo[m], 0.5), hi[m]
            tot = np.zeros(len(l0), F32)
            for i in range(n):
                s = l0 + (l1 - l0) * (i + 0.5) / n
                D = o + dm * s[:, None]
                b, along = self.beam_factor(D, t)
                side = (D @ np.cross(ax, [0, 0, 1.0]).astype(F32)) / along
                mist = 1 + 0.42 * samp(self.fog_n, (along + 9 * t) / 31, D[:, 2] / 23 + side * 0.4) + 0.22 * samp(self.fog_f, (along + 14 * t) / 17, D[:, 2] / 11 + 0.3 * t)
                # fine shafts from the ribs of the optic
                ray = 1 + 0.10 * np.sin(D[:, 2] / along * 130) + 0.05 * np.sin(D[:, 2] / along * 310 + 1)
                tot += b * np.clip(mist, 0.15, 3) * ray * np.exp(-along / 75) / (along + 1.2) ** 2 * (l1 - l0) / n
            acc[m] = tot
        full = bilinear_grid(acc[None, None], (np.arange(H, dtype=F32) + 0.5) * h / H - 0.5, (np.arange(W, dtype=F32) + 0.5) * w / W - 0.5)[0, 0]
        free = (dist2 > axis_depth - 0.6).reshape(H, 2, W, 2).mean((1, 3), dtype=F32)
        return img + (full * free * lv * BEAM_GAIN)[..., None] * WARM

    # -- low mist over the sea ----------------------------------------------------
    def low_mist(self, img, dist2, t):
        pos, r, u, f = camera_pose(t)
        d = np.minimum(dist2, 900.0)
        d = d.reshape(H, 2, W, 2)
        out = np.zeros((H, W), F32)
        for i in range(2):
            for j in range(2):
                dd = d[:, i, :, j]
                x = (np.arange(W, dtype=F32) + 0.25 + 0.5 * j - W / 2) / FPX
                y = (H / 2 - (np.arange(H, dtype=F32) + 0.25 + 0.5 * i)) / FPX
                dirz = f[2] + y * u[2]
                z1 = pos[2] + dd * dirz[:, None].astype(F32)
                X = dd * x[None, :]
                hh = 7.0
                q = np.clip((z1 - pos[2]) / hh, -3, 30)
                q = np.where(np.abs(q) < 1e-3, 1e-3, q)
                col = dd * (1 - np.exp(-q)) / q * math.exp(-pos[2] / hh)
                n = samp(self.fog_n, (X + 6 * t) / 95 + dd / 400, z1 / 60 + dd / 260)
                out += col * np.clip(1 + 0.55 * n, 0.1, 3) * 0.25
        dens = 0.0014 + 0.0024 * float(sstep(4.5, 7.0, t))
        al = 1 - np.exp(-dens * out)
        glow = FOG * 1.25 * (1 + 1.5 * Sky.flash(t))
        return img * (1 - al[..., None]) + glow * al[..., None]

    # -- rain ---------------------------------------------------------------------
    def draw_rain(self, img, dist2, t):
        pose = camera_pose(t)
        cam = pose[0]
        vel = np.array([WIND[0] * 0.62, WIND[1] * 0.75, -9.8], F32)
        cool, warm = np.zeros(H * W, F32), np.zeros(H * W, F32)
        lv = lamp_level(t)
        dt = SHUTTER / FPS
        for near, far, seed, sp, br in self.rain:
            box = np.array([far * 0.62 + 6, far - near, far * 1.25 + 6], F32)
            v = vel * sp[:, None]
            P = np.mod(seed * box + v * t, box)
            P[:, 0] += -box[0] / 2
            P[:, 1] += cam[1] + near
            P[:, 2] += 3.0 - 0.32 * far
            a = P - v * dt * 0.5
            b = P + v * dt * 0.5
            ax, ay, az = project(a, pose)
            bx, by, bz = project(b, pose)
            ok = (az > 0.6) & (bz > 0.6) & (np.maximum(ax, bx) > 0) & (np.minimum(ax, bx) < W) & (np.maximum(ay, by) > 0) & (np.minimum(ay, by) < H)
            i = np.nonzero(ok)[0]
            if len(i) == 0:
                continue
            length = np.hypot(bx[i] - ax[i], by[i] - ay[i])
            count = np.clip((length * 1.6).astype(np.int32) + 2, 2, 260)
            own = np.repeat(np.arange(len(i)), count)
            first = np.repeat(np.cumsum(count) - count, count)
            k = ((np.arange(len(own)) - first + 0.5) / count[own]).astype(F32)
            ii = i[own]
            x = ax[ii] + (bx[ii] - ax[ii]) * k
            y = ay[ii] + (by[ii] - ay[ii]) * k
            z = az[ii] + (bz[ii] - az[ii]) * k
            gx, gy = (x * 2).astype(np.int32), (y * 2).astype(np.int32)
            m = (gx >= 0) & (gx < 2 * W - 2) & (gy >= 0) & (gy < 2 * H - 2)
            m[m] = dist2[gy[m], gx[m]] > z[m]
            x, y, z, ii, k, own = x[m], y[m], z[m], ii[m], k[m], own[m]
            # a drop is thinner than a picture point: it only covers part of it
            cover = np.minimum(0.0021 * FPX / z, 1.1 * max(SCALE, 0.5)) * br[ii] * np.sin(math.pi * k) ** 0.5
            cover *= (length[own] / count[own]) * 0.55
            fade = np.exp(-z / 60)
            glow = np.zeros(len(x), F32)
            if lv > 0:
                D = a[ii] + (b[ii] - a[ii]) * k[:, None] - LAMP
                bf, along = self.beam_factor(D, t)
                glow = lv * (70 * bf / (along ** 2 + 30) + 3.0 / (np.einsum("ij,ij->i", D, D) + 6))
            fx, fy = x - 0.5, y - 0.5
            jx, jy = np.floor(fx).astype(np.int32), np.floor(fy).astype(np.int32)
            fx, fy = fx - jx, fy - jy
            for oy, wy in ((0, 1 - fy), (1, fy)):
                for ox, wx in ((0, 1 - fx), (1, fx)):
                    xi, yi = np.clip(jx + ox, 0, W - 1), np.clip(jy + oy, 0, H - 1)
                    w = cover * wx * wy
                    cool += np.bincount(yi * W + xi, w * fade, minlength=H * W).astype(F32)
                    warm += np.bincount(yi * W + xi, w * glow, minlength=H * W).astype(F32)
        cool, warm = cool.reshape(H, W, 1), warm.reshape(H, W, 1)
        dim = 1 - float(sstep(9.6, 10.2, t))
        al = 1 - np.exp(-0.30 * cool * dim)
        rain_c = np.array([0.125, 0.15, 0.172], F32) * (1 + 1.6 * Sky.flash(t))
        return img * (1 - al * 0.75) + rain_c * al + warm * WARM * 0.32 * dim

    # -- water on the lens -----------------------------------------------------------
    def lens_water(self, img, t):
        """A few drops and a thin wet smear; they stay away from the tower."""
        yy, xx = np.mgrid[0:H, 0:W].astype(F32)
        dx, dy = np.zeros((H, W), F32), np.zeros((H, W), F32)
        shade = np.ones((H, W), F32)
        for cx, cy, sz, q in self.lens:
            cx = (0.02 + 0.24 * cx) if q < 0.5 else (0.74 + 0.24 * cx)
            cx, cy = cx * W, (0.03 + 0.94 * cy) * H
            rad = (4.0 + 9.0 * sz ** 2) * W / 540.0
            x0, x1, y0, y1 = int(max(cx - 3 * rad, 0)), int(min(cx + 3 * rad, W)), int(max(cy - 3 * rad, 0)), int(min(cy + 3 * rad, H))
            if x1 <= x0 or y1 <= y0:
                continue
            X, Y = (xx[y0:y1, x0:x1] - cx) / rad, (yy[y0:y1, x0:x1] - cy) / rad
            th = np.arctan2(Y, X)
            r = np.hypot(X, Y * 0.88) * (1 + 0.10 * np.sin(2 * th + 9 * q) + 0.06 * np.sin(3 * th + 20 * sz))
            m = 1 - sstep(0.80, 1.12, r)
            dx[y0:y1, x0:x1] += -X * m * rad * 2.4
            dy[y0:y1, x0:x1] += -Y * m * rad * 3.0
            shade[y0:y1, x0:x1] *= 1 - 0.20 * m * sstep(0.45, 1.0, r) * sstep(-0.3, 0.9, -Y)
        smear = np.exp(-((xx / W - 0.10) / 0.10) ** 2 - ((yy / H - 0.62) / 0.16) ** 2) + 0.8 * np.exp(-((xx / W - 0.93) / 0.08) ** 2 - ((yy / H - 0.25) / 0.13) ** 2)
        n = samp(self.fog_f, xx / W * 0.8, (yy / H * 0.9 - 0.012 * t))
        dx += smear * n * 5.0 * W / 540
        dy += smear * samp(self.fog_f, xx / W * 0.8 + 0.4, yy / H * 0.9 - 0.012 * t) * 9.0 * W / 540
        out = pick(img, xx + dx, yy + dy)
        k = (0.35 * np.clip(smear, 0, 1))[..., None]
        return (out * (1 - k) + gauss_blur(img, 3.0 * SCALE + 0.3) * k) * shade[..., None]

    def flood(self, img, t):
        """10 to 11 s: foam and dark water run over the lens, then darkness."""
        a = float(sstep(9.55, 10.12, t))
        if a <= 0:
            return img
        yy, xx = np.mgrid[0:H, 0:W].astype(F32)
        u, v = xx / W - 0.5, yy / H - 0.5
        q = t - 9.5
        w1 = samp(self.fog_n, u * 0.45 + 0.1, v * 0.8 - 0.35 * q)
        w2 = samp(self.fog_n, u * 0.5 + 0.6, v * 0.7 - 0.30 * q)
        w3 = samp(self.fog_f, u * 0.9, v * 1.1 - 0.8 * q)
        foam = np.zeros((H, W), F32)
        thick = np.zeros((H, W), F32)
        n = 7
        for i in range(n):                                              # blur along the flow
            s = q + (i / (n - 1) - 0.5) * 0.030
            U = u * 0.50 * (1 + 0.10 * s) + 0.045 * w1
            Vv = v * 1.15 - 0.95 * s + 0.055 * w2 - 0.10 * np.abs(u)
            f1 = samp(self.foam, U * 0.80 + 0.2, Vv * 0.62)
            f2 = samp(self.foam, U * 1.9 + 0.5, Vv * 1.35 - 0.25 * s)
            foam += (0.55 * f1[..., 0] + 0.45 * f2[..., 1]) / n
            thick += (0.6 * f1[..., 0] + 0.4 * f1[..., 2]) / n
        cov = 0.66 - 0.40 * float(sstep(10.0, 10.75, t)) + 0.10 * w1 + 0.07 * w3
        white = sstep(1 - cov - 0.10, 1 - cov + 0.32, foam)
        depth = np.clip(0.55 + 0.30 * w2 + 0.2 * thick, 0, 1.2)
        water = np.array([0.011, 0.024, 0.029], F32) * (0.5 + depth[..., None])
        sheet = water + white[..., None] * np.array([0.170, 0.183, 0.192], F32) * (0.35 + 0.85 * foam[..., None])
        # glints where the sheet is bent
        gy = np.gradient(gauss_blur(foam, 1.6 * SCALE + 0.2), axis=0)
        sheet += np.clip(gy * 1.6 / SCALE, 0, 1)[..., None] * np.array([0.05, 0.062, 0.068], F32)
        behind = pick(img, xx + 16 * w1 * W / 540, yy + 26 * w2 * W / 540)
        clear = 0.35 * (1 - white) * (1 - float(sstep(9.9, 10.5, t)))
        sheet = sheet * (1 - clear[..., None]) + behind * clear[..., None]
        edge = sstep(1 - 1.25 * a, 1.25 - 1.25 * a, 0.5 + 0.23 * w1 + 0.10 * w3 + 0.45 * v)
        img = img * (1 - edge[..., None]) + sheet * edge[..., None]
        return img

    def finish(self, img, t, frame):
        img = np.maximum(img, 0)
        b = 0.86 * img
        for sig, w in ((2.0, 0.07), (8.0, 0.040), (28.0, 0.022), (90.0, 0.008)):
            b += w * gauss_blur(img, sig * SCALE)
        img = b
        yy, xx = np.mgrid[0:H, 0:W].astype(F32)
        r2 = ((xx / W - 0.5) / 0.5) ** 2 * 0.35 + ((yy / H - 0.5) / 0.5) ** 2 * 0.65
        img = img * (1 - 0.26 * r2 ** 1.4)[..., None]
        rng = np.random.default_rng(SEED * 7 + frame)
        g = rng.standard_normal((H, W, 1)).astype(F32) * 0.8 + rng.standard_normal((H, W, 3)).astype(F32) * 0.25
        g = gauss_blur(g, 0.55) * 1.6
        img = np.maximum(img * (1 + 0.030 * g) + 0.0006 * g, 0)
        fade = float(np.interp(t, [9.75, 10.2, 10.5, 10.78, 11.0], [1.0, 0.72, 0.30, 0.016, 0.006]))
        return img * fade


SPRAY_SKY = np.array([0.36, 0.43, 0.47], F32)
BEAM_GAIN = 16.0


def pose_depth(p, pose):
    return float((np.asarray(p, float) - pose[0]) @ pose[3])


def bilinear_grid(b, y, x):
    """Resample the last two axes of b at the outer grid of rows y and columns x."""
    h, w = b.shape[-2:]
    y, x = np.clip(y, 0, h - 1.001), np.clip(x, 0, w - 1.001)
    iy, ix = y.astype(np.int32), x.astype(np.int32)
    fy, fx = (y - iy).astype(F32), (x - ix).astype(F32)
    r = b[..., iy, :] * (1 - fy)[:, None] + b[..., np.minimum(iy + 1, h - 1), :] * fy[:, None]
    return r[..., ix] * (1 - fx) + r[..., np.minimum(ix + 1, w - 1)] * fx


def pick(img, x, y):
    """Bilinear lookup with clamped borders."""
    x, y = np.clip(x, 0, W - 1.001), np.clip(y, 0, H - 1.001)
    ix, iy = x.astype(np.int32), y.astype(np.int32)
    fx, fy = (x - ix)[..., None], (y - iy)[..., None]
    a = img[iy, ix] * (1 - fx) + img[iy, ix + 1] * fx
    b = img[iy + 1, ix] * (1 - fx) + img[iy + 1, ix + 1] * fx
    return a * (1 - fy) + b * fy


def composite(air, beauty, dist2, t, frame):
    img = beauty.astype(F32)
    img = air.low_mist(img, dist2, t)
    img = air.beam(img, dist2, t)
    img, _ = air.spray(img, dist2, t, frame)
    img = air.draw_rain(img, dist2, t)
    img = air.lens_water(img, t)
    img = air.flood(img, t)
    return air.finish(img, t, frame)


def write_png(scene, rgb, path):
    """Through AgX to an 8 bit PNG; the file appears only when it is complete."""
    if not np.isfinite(rgb).all():
        raise RuntimeError(f"The picture for {os.path.basename(path)} contains invalid numbers")
    img = bpy.data.images.new("frame", W, H, float_buffer=True, alpha=False)
    img.colorspace_settings.name = "Linear Rec.709"
    a = np.ones((H, W, 4), F32)
    a[..., :3] = rgb[::-1]
    img.pixels.foreach_set(a.ravel())
    s = scene.render.image_settings
    s.media_type = "IMAGE"
    s.file_format, s.color_mode, s.color_depth, s.compression = "PNG", "RGB", "8", 30
    part = path + ".part.png"
    img.save_render(part, scene=scene)
    bpy.data.images.remove(img)
    if not os.path.isfile(part) or os.path.getsize(part) == 0:
        raise RuntimeError(f"Could not write {path}")
    os.replace(part, path)


# ----------------------------------------------------------------------------
#  MAIN
# ----------------------------------------------------------------------------
def frame_range():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if len(args) != 2:
        raise SystemExit("Usage: blender --background --factory-startup --python scene.py -- START END")
    try:
        a, b = int(args[0]), int(args[1])
    except ValueError:
        raise SystemExit(f"START and END must be whole numbers, not {args[0]!r} and {args[1]!r}")
    if not 1 <= a <= b <= N_FRAMES:
        raise SystemExit(f"START and END must satisfy 1 <= START <= END <= {N_FRAMES}")
    return a, b


def main():
    if bpy.app.version < (5, 3, 0):
        raise RuntimeError(f"This film needs Blender 5.3 or newer, this is {bpy.app.version_string}")
    first, last = frame_range()
    os.makedirs(OUT_DIR, exist_ok=True)
    path = lambda f: os.path.join(OUT_DIR, f"{f:04d}.png")
    todo = [f for f in range(first, last + 1) if not os.path.exists(path(f))]
    print(f"[scene] frames {first}-{last}: {len(todo)} to render, {last - first + 1 - len(todo)} already there")
    if not todo:
        return
    world = World()
    air = Air()
    air.foam = world.foam
    with tempfile.TemporaryDirectory(prefix="storm_") as tmp:
        for i, f in enumerate(todo):
            t0 = time.time()
            world.update(f)
            beauty = render_beauty(world, tmp)
            dist2 = render_distance(world, tmp)
            write_png(world.scene, composite(air, beauty, dist2, frame_time(f), f), path(f))
            print(f"[scene] frame {f} finished in {time.time() - t0:.1f} s ({i + 1}/{len(todo)})", flush=True)


if __name__ == "__main__":
    try:
        main()
    except SystemExit as stop:
        if stop.code not in (None, 0):
            print(f"\n[scene] ERROR: {stop.code}", file=sys.stderr, flush=True)
            sys.stdout.flush()
            os._exit(2)
        raise
    except BaseException as err:
        traceback.print_exc()
        print(f"\n[scene] ERROR: {err}", file=sys.stderr, flush=True)
        sys.stdout.flush()
        os._exit(1)                                  # a plain exception would leave Blender with exit code 0
