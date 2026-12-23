"""Marble maps painted by code: no photos, no downloads. (theta, z) maps of the tower at 1 cm per pixel."""
import math, sys, time
import numpy as np
from PIL import Image
sys.path.insert(0, 'src')
from dims import *

W, HH = 4860, 5800            # 48.6 m around, 58 m up (z = -2 .. 56)
WHICH = sys.argv[1:] or ['wall', 'arcade', 'marble']      # parts are independent: run them in parallel
rng = np.random.default_rng(11)
t0 = time.time()


def fnoise(beta, lo=0, hi=1e9, shape=(HH, W), aniso=(1, 1), seed=0):
    """Tileable noise with a 1/f^beta spectrum between lo and hi cycles per metre, normalised to std 1."""
    r = np.random.default_rng(seed)
    F = np.fft.rfft2(r.standard_normal(shape).astype(np.float32))
    fy = np.fft.fftfreq(shape[0])[:, None] * 100 * aniso[0]
    fx = np.fft.rfftfreq(shape[1])[None, :] * 100 * aniso[1]
    f = np.sqrt(fx * fx + fy * fy)
    f[0, 0] = 1
    A = f ** (-beta) * (f > lo) * (f < hi)
    A[0, 0] = 0
    n = np.fft.irfft2(F * A.astype(np.float32), s=shape).astype(np.float32)
    return n / n.std()


def sstep(a, b, x):
    x = np.clip((x - a) / (b - a), 0, 1)
    return x * x * (3 - 2 * x)


z = ((np.arange(HH) + .5) / 100 - 2).astype(np.float32)          # row 0 = bottom
x = ((np.arange(W) + .5) / 100).astype(np.float32)
soft = fnoise(1.6, .05, 3, seed=1)
mid = fnoise(1.2, .6, 20, seed=2)
fine = fnoise(.6, 5, 50, seed=3)
warp = fnoise(2.0, .3, 6, seed=4)
vein = np.exp(-(abs(fnoise(1.9, .25, 14, aniso=(1.6, .7), seed=5) + .35 * warp) / .055) ** 1.0)
vein2 = np.exp(-(abs(fnoise(1.7, .8, 30, aniso=(1.3, .8), seed=6)) / .04))
run = fnoise(1.0, .25, 40, aniso=(25, 1), seed=7)               # long vertical runs
run2 = fnoise(.8, 1.2, 60, aniso=(14, 1), seed=8)
print('noise', time.time() - t0, flush=True)

WHITE = np.array([.80, .762, .710]); GREY = np.array([.33, .34, .355]); CREAM = np.array([.80, .715, .595])
BLUE = np.array([.66, .668, .682]); DIRT = np.array([.27, .238, .200]); BLACK = np.array([.13, .125, .115])


def save(alb, hgt, name):
    a = np.clip(alb, 0, 1)
    s = np.where(a < .0031308, a * 12.92, 1.055 * np.maximum(a, 1e-6) ** (1 / 2.4) - .055)
    Image.fromarray((s[::-1] * 255 + .5).astype(np.uint8)).save(f'tex/{name}_albedo.png', compress_level=1)
    h = np.clip(hgt, 0, 1)
    Image.fromarray((h[::-1] * 255 + .5).astype(np.uint8)).save(f'tex/{name}_height.png', compress_level=1)
    print(name, 'mean albedo', a.mean((0, 1)).round(3), round(time.time() - t0, 1), flush=True)


def lerp(a, b, m):
    m = np.asarray(m, np.float32)[..., None]
    return (a * (1 - m) + b * m).astype(np.float32)


# ---------------------------------------------------------------- wall: courses of blocks
if 'wall' in WHICH or 'cath' in WHICH:
    CATH = 'cath' in WHICH
    alb = np.empty((HH, W, 3), np.float32)
    hgt = np.full((HH, W), .6, np.float32)
    joint = np.zeros((HH, W), np.float32)
    blockrand = np.zeros((HH, W), np.float32)


    def course(z0, z1, kind, wmin=.55, wmax=1.7):
        r0, r1 = int(round((z0 + 2) * 100)), int(round((z1 + 2) * 100))
        r1 = min(r1, HH)
        if r1 <= r0:
            return
        n = max(3, int(48.6 / rng.uniform((wmin + wmax) / 2 * .8, (wmin + wmax) / 2 * 1.2)))
        cuts = np.sort((np.arange(n) + rng.uniform(-.32, .32, n)) / n * W + rng.uniform(0, W)) % W
        cuts = np.sort(cuts).astype(int)
        ident = np.searchsorted(cuts, np.arange(W), side='right') % n
        if kind == 'band':
            base = GREY * rng.uniform(.88, 1.14, n)[:, None]
        else:
            base = np.empty((n, 3))
            pick = rng.random(n)
            for i in range(n):
                c = WHITE if pick[i] < .48 else (CREAM if pick[i] < .70 else (BLUE * .88 if pick[i] < .93 else GREY * 1.5))
                base[i] = (c * .85 + WHITE * .15) * rng.normal(.96, .10)
        va = rng.uniform(.0, .55, n) * (rng.random(n) < .8)
        h = rng.normal(.6, .06, n)
        ox, oy = rng.integers(0, W, n), rng.integers(0, HH - 200, n)
        cc = (np.arange(W) + ox[ident]) % W
        yy = (np.arange(r1 - r0)[:, None] + oy[ident][None]) % HH
        v = vein[yy, cc] + .6 * vein2[yy, cc]
        s = soft[yy, cc]
        f = 1 - np.clip(v, 0, 1) * va[ident][None]
        alb[r0:r1] = base[ident][None] * (f * (1 + .035 * s))[..., None]
        hgt[r0:r1] = h[ident][None]
        blockrand[r0:r1] = rng.random(n)[ident][None]
        joint[r0:r0 + 1] = np.maximum(joint[r0:r0 + 1], rng.uniform(.45, 1))
        dk = rng.uniform(.25, 1, n)
        for c, k in zip(cuts, dk):
            joint[r0:r1, c] = np.maximum(joint[r0:r1, c], k)


    def courses(z0, z1, lo, hi, band_every=0, band_h=.15, stripes=False):
        zz, k = z0, 0
        nextband = rng.integers(3, 6) if band_every else 10 ** 9
        while zz < z1 - .02:
            if stripes:
                hh = .30 if k % 2 == 0 else .24
                kind = 'band' if k % 2 else 'w'
            elif k == nextband:
                hh, kind, nextband = band_h, 'band', k + rng.integers(band_every, band_every + 2)
            else:
                hh, kind = rng.uniform(lo, hi), 'w'
            if z1 - zz - hh < .12:
                hh = z1 - zz
            course(zz, zz + hh, kind)
            zz += hh
            k += 1


    if CATH:                                                   # cathedral: dark band after every 2 or 3 pale courses
        GREY = GREY * .80
        courses(-2, H, .36, .52, band_every=2, band_h=.34)
    else:
        courses(-2, Z_G, .30, .52, band_every=4, band_h=.16)
        for k in range(NG):
            courses(Z_F[k], Z_F[k + 1], .24, .42, band_every=6, band_h=.12)
        courses(B0, H, .3, .3, stripes=True)
    print('blocks', time.time() - t0, flush=True)

    jn = np.clip(joint * (1 + .5 * mid), 0, 1)
    jw = np.maximum(jn, .5 * np.maximum(np.roll(jn, 1, 0), np.roll(jn, 1, 1)))
    alb = lerp(alb, np.array([.36, .33, .285]), .75 * jw)
    hgt = hgt + .03 * mid + .025 * fine - .45 * jw
    pits = sstep(1.9, 2.6, fine + .5 * mid)
    alb = lerp(alb, DIRT, .35 * pits)
    hgt -= .15 * pits

    # weathering of the wall: lighter where rain washes, grey-brown runs, damp foot, sheltered soot near vaults
    w = np.zeros((HH, W), np.float32)
    zz = z[:, None]
    runs = sstep(.1, 1.9, run + .35 * run2)
    fall = np.exp(-np.clip(G_ENT - zz, 0, 99) / (1.1 + 1.6 * sstep(-1, 2, run2[:1]))) * (zz < G_ENT)
    w += .85 * runs * fall
    w += .18 * sstep(.2, 2, run) * (zz < G_ENT)
    w += .55 * np.exp(-np.clip(zz + 1.0, 0, 9) / .55) * (.7 + .3 * soft)
    for k in range(NG):
        a, b = Z_F[k], Z_F[k + 1]
        inside = (zz >= a) & (zz < b)
        w += inside * (.42 * np.exp(-np.clip(zz - a, 0, 99) / .35) * (.8 + .35 * soft)
                       + .46 * np.exp(-np.clip(a + Z_ENT - zz, 0, 9) / .8)
                       + .34 * sstep(.3, 2.0, run + .3 * soft))
    w += (zz > B0) * .45 * sstep(.1, 1.8, run + .3 * run2)
    w += .06 * np.clip(soft, 0, 3)
    w = np.clip(w * (1 + .22 * mid), 0, .85)
    alb = lerp(alb, DIRT * 1.25, w)
    warm = np.clip(.12 + .10 * soft, 0, .4)                         # warm patina
    alb = alb * (1 - warm[..., None] * np.array([.0, .09, .22], np.float32))
    save(alb * (1 + .018 * fine)[..., None], hgt, 'cath' if CATH else 'wall')
    if CATH:
        sys.exit()
    Image.fromarray((blockrand[::-1] * 255).astype(np.uint8)).save('tex/wall_rand.png', compress_level=1)

# ---------------------------------------------------------------- arcade: archivolts, spandrels, cornices
if 'arcade' in WHICH:
    rng = np.random.default_rng(12)
    runs = sstep(.1, 1.9, run + .35 * run2)
    zz = z[:, None]
    alb = np.empty((HH, W, 3), np.float32)
    alb[:] = WHITE
    alb *= (1 + .04 * soft - .16 * np.clip(vein + .5 * vein2, 0, 1))[..., None]
    hgt = np.full((HH, W), .6, np.float32)
    joint = np.zeros((HH, W), np.float32)
    th = (np.arange(W) + .5) / W * 2 * math.pi - math.pi


    def arcade(zc, nb, R, a, vw, nv, ztop, striped, tri, off=0.0):
        """Voussoirs around each arch and grey inlays in the spandrels, drawn in the (theta, z) map."""
        r0, r1 = int((zc - .02 + 2) * 100), int((ztop + 2) * 100)
        bay = 2 * math.pi / nb
        d = ((th - off + bay / 2) % bay) - bay / 2
        idb = np.floor((th - off + bay / 2) / bay).astype(int) % nb
        s = (d * R)[None]
        zl = z[r0:r1][:, None] - zc
        rho, ph = np.hypot(s, zl), np.arctan2(zl, s)
        inv = (rho < a + vw) & (zl >= -.02)
        q = ph / math.pi * nv
        iv = np.clip(np.floor(q).astype(int), 0, nv - 1)
        tone = rng.normal(.98, .11, (nb, nv))
        col = alb[r0:r1]
        col *= np.where(inv, tone[idb[None].repeat(r1 - r0, 0), iv], 1)[..., None]
        if striped:
            g = inv & (iv % 2 == 1)
            col[g] = col[g] * (GREY / WHITE)
        edge = (abs(q - np.round(q)) * math.pi / nv * rho < .008) & inv
        edge |= abs(rho - a - vw) < .007
        joint[r0:r1] = np.maximum(joint[r0:r1], edge * .8)
        if tri:
            hs = (bay * R / 2 - abs(s))                              # distance to the bay boundary
            zt = ztop - zc - .10
            zb = (a + vw) * .62
            half = (bay * R / 2) * .60 * np.clip((zl - zb) / (zt - zb), 0, 1)
            T = (hs < half) & (zl < zt) & (rho > a + vw + .035)
            col[T] = col[T] * (GREY * rng.uniform(.95, 1.1) / WHITE)
            half2 = half - .10
            T2 = (hs < half2) & (zl < zt - .07) & (rho > a + vw + .11) & (zl > zb + .2)
            col[T2] = WHITE * .97
        alb[r0:r1] = col


    arcade(G_SPR, 15, R_WALL0 + .2, G_A, .30, 17, G_ENT, False, True)
    for k in range(NG):
        arcade(Z_F[k] + SPR, 30, R_COL[k], ARC_A, .155, 11, Z_F[k] + Z_ENT, False, True, off=0)
    arcade(B_SPR, 12, RB_COL, B_A, .28, 17, B_ENT, True, False, off=math.pi / 12)
    # plain mouldings: vertical joints at random places
    for zc in [G_ENT] + [Z_F[k] + Z_ENT for k in range(NG)] + [B_ENT]:
        a, b = int((zc + 2) * 100), min(int((zc + .75 + 2) * 100), HH)
        c = np.sort(rng.integers(0, W, 40))
        joint[a:b, c] = .8
        ident = np.searchsorted(c, np.arange(W)) % 40
        alb[a:b] *= rng.normal(.97, .06, 40)[ident][None, :, None]
    jn = np.clip(joint * (1 + .5 * mid), 0, 1)
    alb = lerp(alb, np.array([.36, .33, .285]), .65 * jn)
    hgt += .035 * mid + .03 * fine - .3 * jn
    pits = sstep(1.7, 2.5, fine + .5 * mid)
    alb = lerp(alb, DIRT, .35 * pits)
    w = np.zeros((HH, W), np.float32)
    for zt in [G_ENT] + [Z_F[k] + Z_ENT for k in range(NG)] + [B_ENT]:
        dd = zt - zz
        w += (dd > 0) * .85 * runs * np.exp(-np.clip(dd, 0, 9) / (.35 + .5 * sstep(-1, 2, run2[:1])))
        up = zz - zt                                               # the cornice itself: black crust, washed runs
        w += (up >= 0) * (up < .85) * (.20 + .55 * sstep(-.3, 1.6, run2 + .4 * soft) + .30 * sstep(.3, .75, up))
    w += .10 * np.clip(soft + .3, 0, 3)
    w = np.clip(w * (1 + .3 * mid), 0, .85)
    alb = lerp(alb, DIRT * 1.1, w)
    warm = np.clip(.14 + .10 * soft, 0, .4)
    alb = alb * (1 - warm[..., None] * np.array([.0, .09, .22], np.float32))
    save(alb * (1 + .02 * fine)[..., None], hgt, 'arcade')

# ---------------------------------------------------------------- small tileable marble for loose pieces (4 x 4 m)
if 'marble' in WHICH:
    S = (1024, 1024)
    n1 = fnoise(1.7, .3, 6, S, seed=21); n2 = fnoise(1.2, 1, 40, S, seed=22)
    v = np.exp(-abs(fnoise(1.9, .4, 20, S, aniso=(.7, 1.6), seed=23)) / .06)
    a = WHITE * (1 + .05 * n1 + .025 * n2 - .28 * v)[..., None]
    save(a.astype(np.float32), .5 + .12 * n2, 'marble')
