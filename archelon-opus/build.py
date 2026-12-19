"""
ARCHELON ISCHYROS - sculpted from skeleton to living animal in procedural plasticine.
Blender 5.3, headless:

    blender -b -P build.py                  -> everything (model, accuracy, stills, events, preview, film)
    blender -b -P build.py -- model         -> only one step: masks | model | accuracy | events | stills | preview | film | stats

No external assets.  1 unit = 1 m, Z up, the turtle swims toward -Y, its left side is +X.
"""
import bpy, bmesh, sys, os, json, time, math, subprocess
import numpy as np
from mathutils import Vector, Matrix, Quaternion, Euler
from mathutils.kdtree import KDTree

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache"); os.makedirs(CACHE, exist_ok=True)
FILM = os.path.join(HERE, "film"); os.makedirs(FILM, exist_ok=True)
BLEND = os.path.join(HERE, "archelon.blend")
RNG = np.random.default_rng(75)
FPS, NFRAMES, RX, RY = 30, 900, 1080, 1350
VIEWS = ("front", "left", "back", "right")
TIMES = {}


def log(*a):
    print("[archelon]", *a, flush=True)


# =====================================================================================
# 1. REFERENCE MASKS  (traced by hand on a 4x upscale, origin shifted by 110 px in y)
# =====================================================================================
TRACE = {
"front": [(772,74),(800,90),(850,112),(915,116),(960,158),(1040,235),(1090,300),(1148,375),(1128,395),(1118,405),(1190,455),
  (1290,535),(1370,590),(1440,640),(1480,680),(1494,714),(1460,720),(1400,705),(1318,672),(1300,662),(1200,605),(1110,550),
  (1060,520),(1040,498),(1060,535),(1072,565),(1040,550),(1000,515),(960,518),(880,530),(780,538),(680,530),(600,520),(555,512),
  (540,520),(500,550),(470,565),(478,535),(505,500),(480,510),(440,535),(340,590),(240,650),(232,672),(222,665),(110,712),
  (60,720),(45,710),(60,680),(130,625),(240,540),(350,450),(420,410),(400,395),(392,370),(430,330),(480,245),(540,185),
  (630,116),(690,112),(740,90)],
"left": [(80,330),(85,312),(105,285),(150,258),(240,220),(320,207),(400,212),(455,210),(462,175),(480,158),(505,155),(545,120),
  (600,100),(700,82),(800,82),(880,90),(950,98),(1030,122),(1130,160),(1200,205),(1270,255),(1348,322),(1320,340),(1345,360),
  (1455,405),(1458,415),(1435,424),(1370,417),(1420,455),(1465,530),(1450,550),(1440,585),(1400,588),(1330,578),(1310,580),
  (1290,560),(1210,520),(1165,485),(1120,483),(1000,498),(860,518),(740,524),(750,550),(785,590),(770,605),(725,612),(735,640),
  (770,665),(805,695),(815,725),(840,765),(855,800),(780,798),(700,785),(620,750),(560,710),(530,705),(515,690),(512,665),
  (490,635),(440,565),(412,505),(410,460),(418,430),(340,434),(270,428),(180,418),(130,405),(105,398),(100,415),(88,395),(78,360)],
"back": [(770,72),(800,88),(850,108),(920,113),(930,130),(990,175),(1050,230),(1100,300),(1140,350),(1165,395),(1250,450),
  (1340,525),(1430,590),(1485,645),(1494,662),(1440,658),(1350,610),(1262,558),(1250,550),(1110,450),(1080,465),(1048,480),
  (1075,540),(1120,600),(1140,650),(1125,688),(1085,665),(1045,640),(1010,610),(965,570),(940,545),(938,530),(810,542),(800,570),
  (772,595),(745,575),(735,543),(605,535),(600,555),(570,580),(540,605),(500,645),(460,665),(420,688),(400,650),(405,610),
  (470,550),(482,480),(440,455),(425,450),(290,555),(280,555),(200,605),(100,660),(60,668),(50,655),(100,610),(200,530),
  (300,460),(385,400),(380,385),(410,335),(460,250),(530,180),(615,113),(690,108),(745,85)],
"right": [(80,412),(160,375),(225,340),(195,322),(235,300),(300,235),(370,187),(430,155),(520,115),(600,90),(700,78),(750,72),
  (850,75),(960,93),(1030,125),(1085,165),(1090,205),(1200,200),(1290,207),(1360,235),(1435,275),(1462,315),(1468,350),
  (1455,380),(1450,402),(1440,398),(1365,413),(1300,422),(1210,432),(1120,425),(1135,460),(1130,510),(1100,570),(1055,620),
  (1030,665),(1025,690),(1005,695),(950,720),(880,760),(800,790),(720,797),(692,785),(695,760),(740,690),(800,645),(822,605),
  (770,605),(762,590),(800,545),(815,515),(720,508),(560,490),(410,475),(340,520),(240,565),(225,575),(210,565),(150,583),
  (95,580),(80,530),(110,490),(125,455),(200,415),(80,418)],
}


def raster_poly(poly, w, h, ss=1):
    """even-odd scanline fill, numpy only"""
    xs = (np.arange(w) + .5); ys = (np.arange(h) + .5)
    m = np.zeros((h, w), bool)
    p = np.asarray(poly, float); q = np.roll(p, -1, 0)
    for j, y in enumerate(ys):
        c = (p[:, 1] <= y) != (q[:, 1] <= y)
        if not c.any(): continue
        a, b = p[c], q[c]
        xi = np.sort(a[:, 0] + (y - a[:, 1]) / (b[:, 1] - a[:, 1]) * (b[:, 0] - a[:, 0]))
        m[j] = (np.searchsorted(xi, xs) % 2) == 1
    return m


def save_png(path, arr):
    """arr: h,w,3|4 float 0-1 (display values), row 0 = top"""
    h, w = arr.shape[:2]
    if arr.ndim == 2: arr = np.repeat(arr[..., None], 3, 2)
    if arr.shape[2] == 3: arr = np.concatenate([arr, np.ones((h, w, 1))], 2)
    im = bpy.data.images.new("tmp_save", w, h, alpha=True)
    im.pixels.foreach_set(arr[::-1].astype(np.float32).ravel())
    im.filepath_raw = path; im.file_format = 'PNG'; im.save(); bpy.data.images.remove(im)


def load_img(path):
    im = bpy.data.images.load(path, check_existing=False)
    w, h = im.size; a = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    return a.reshape(h, w, 4)[::-1].copy()


def reference_masks():
    out = {}
    for v in VIEWS:
        out[v] = raster_poly([(x, y + 440) for x, y in TRACE[v]], 1540, 1540)
    return out


def step_masks():
    M = reference_masks(); rows = []
    for v in VIEWS:
        m = M[v]; small = m.reshape(385, 4, 385, 4).mean((1, 3))
        save_png(os.path.join(HERE, f"ref_mask_{v}.png"), (small > .5).astype(float))
        ref = load_img(os.path.join(HERE, f"ref_{v}_v2.jpg"))[..., :3]
        ref = np.clip(np.repeat(np.repeat(ref, 4, 0), 4, 1) ** .7 * 1.4, 0, 1)
        edge = m ^ (np.roll(m, 2, 0) & np.roll(m, -2, 0) & np.roll(m, 2, 1) & np.roll(m, -2, 1) & m)
        ref[edge] = (1, .15, .1); ref[~m] *= .55
        rows.append(ref[440:1300])
    save_png(os.path.join(CACHE, "mask_check.png"),
             np.concatenate([np.concatenate(rows[:2], 1), np.concatenate(rows[2:], 1)], 0)[::2, ::2])
    return M


def crop_norm(m, W=900, pad_h=700):
    """bounding-box crop, uniform scale to width W, box centred on a W x pad_h canvas"""
    ys, xs = np.where(m.any(1))[0], np.where(m.any(0))[0]
    out = np.zeros((pad_h, W), bool)
    if len(ys) == 0: return out
    y0, y1, x0, x1 = ys[0], ys[-1] + 1, xs[0], xs[-1] + 1
    s = (x1 - x0) / W
    yy = ((np.arange(pad_h) + .5 - pad_h / 2) * s + (y0 + y1) / 2)
    xx = ((np.arange(W) + .5) * s + x0)
    yi = np.floor(yy).astype(int); xi = np.clip(np.floor(xx).astype(int), x0, x1 - 1)
    ok = (yi >= y0) & (yi < y1)
    out[ok] = m[np.ix_(yi[ok], xi)]
    return out


def iou(a, b):
    return float((a & b).sum() / max(1, (a | b).sum()))


# =====================================================================================
# 2. IMPLICIT BODY - profiles read off the reference views
#    side-view trace pixel -> metres:  y = (px-904)/300 ,  z = 1.6 + (300-py)/300
# =====================================================================================
def PY(px): return (np.asarray(px, float) - 904) / 300.
def PZ(py): return 1.6 + (300 - np.asarray(py, float)) / 300.


def pchip(x, y, n=2000):
    """monotone cubic through control points, resampled to a dense table -> returns f(q)"""
    x = np.asarray(x, float); y = np.asarray(y, float)
    h = np.diff(x); d = np.diff(y) / h
    m = np.zeros_like(y); m[0], m[-1] = d[0], d[-1]
    w1, w2 = 2 * h[1:] + h[:-1], h[1:] + 2 * h[:-1]
    ok = d[:-1] * d[1:] > 0
    with np.errstate(divide='ignore', invalid='ignore'):
        mm = (w1 + w2) / (w1 / d[:-1] + w2 / d[1:])
    m[1:-1] = np.where(ok, mm, 0)
    q = np.linspace(x[0], x[-1], n); i = np.clip(np.searchsorted(x, q) - 1, 0, len(x) - 2)
    t = (q - x[i]) / h[i]; t2, t3 = t * t, t * t * t
    v = (2*t3-3*t2+1)*y[i] + (t3-2*t2+t)*h[i]*m[i] + (-2*t3+3*t2)*y[i+1] + (t3-t2)*h[i]*m[i+1]
    return lambda s: np.interp(s, q, v)


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def smin(a, b, k):
    h = np.clip(.5 + .5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


def smax(a, b, k): return -smin(-a, -b, k)


# ---- shell + trunk ------------------------------------------------------------------
_px = [452, 462, 480, 505, 545, 600, 700, 800, 880, 950, 1030, 1130, 1200, 1270, 1330, 1352]
S_top = pchip(PY(_px), PZ([215, 182, 160, 147, 121, 101, 84, 82, 88, 98, 121, 160, 205, 255, 308, 326]))
S_rim = pchip(PY([452, 480, 540, 600, 660, 720, 800, 900, 1040, 1120, 1200, 1280, 1352]),
              PZ([232, 245, 275, 312, 350, 378, 390, 395, 394, 382, 362, 343, 330]))
S_w = pchip(PY([450, 456, 470, 500, 560, 640, 740, 860, 980, 1080, 1180, 1260, 1320, 1345, 1354]),
            [0.0, .30, .48, .70, .91, 1.07, 1.17, 1.20, 1.17, 1.07, .86, .57, .27, .12, 0.0])
S_bot = pchip(PY([450, 480, 560, 650, 740, 860, 1000, 1120, 1200, 1280, 1330, 1354]),
              PZ([400, 440, 490, 513, 522, 518, 499, 479, 450, 405, 365, 340]))
Y0, Y1 = PY(450), PY(1354)
# cross-section tables: radius over angle in normalised (u=x/w , v=(z-rim)/(top-rim)) space
_u = np.array([0, .12, .24, .378, .5, .62, .71, .84, .93, 1.0]); _v = np.array([1, .955, .91, .86, .72, .585, .46, .25, .115, 0])
_phi = np.arctan2(_v, _u)[::-1]; _r = np.hypot(_u, _v)[::-1]
TOP_R = pchip(_phi, _r)
_us = np.array([0, .12, .24, .378, .5, .62, .71, .84, .93, 1.0]); _vs = np.array([.985, .965, .925, .835, .725, .59, .47, .255, .12, 0])
TOP_S = pchip(np.arctan2(_vs, _us)[::-1], np.hypot(_us, _vs)[::-1])
_ub = np.array([0, .3, .5, .62, .74, .86, .94, 1.0]); _vb = np.array([1, .97, .88, .74, .50, .24, .09, 0])
BOT_R = pchip(np.arctan2(_vb, _ub)[::-1], np.hypot(_ub, _vb)[::-1])


def ridge_x(y):
    """x of the lateral lengthwise ridge (reads off front/back views)"""
    return np.minimum(.40 * S_w(y), .46) * (1 - .25 * sstep(.2, 1.2, y))


def d_shell(P, detail):
    x = np.sqrt(P[:, 0] ** 2 + (0 if detail else .0009)); y = P[:, 1]; z = P[:, 2]
    yc = np.clip(y, Y0 + .004, Y1 - .004)
    w = np.maximum(S_w(yc) * PRM['w'], .02); zr = S_rim(yc); env = np.sqrt(np.clip(S_w(yc) / 1.2, 0, 1))
    ht = np.maximum(S_top(yc) + PRM['top'] * env - zr, .02); hb = np.maximum(zr - bot_y(yc), .02)
    up = z >= zr
    h = np.where(up, ht, hb)
    u = x / w; v = np.abs(z - zr) / h
    r = np.hypot(u, v) + 1e-9; phi = np.arctan2(v, u)
    R = np.where(up, (TOP_R if detail else TOP_S)(phi), BOT_R(phi))
    g = np.hypot(u / w, v / h) / r
    d = (r - R) / np.maximum(g, 1e-6) * .9
    d = np.hypot(np.maximum(d, 0), y - yc) + np.minimum(d, 0)
    return d


# ---- head + neck --------------------------------------------------------------------
H_px = [76, 80, 88, 105, 130, 150, 190, 240, 280, 320, 400, 460, 560, 640]
H_top = pchip(PY(H_px), PZ([342, 324, 306, 285, 267, 257, 239, 221, 211, 207, 211, 209, 222, 240]))
H_bot = pchip(PY([76, 80, 88, 100, 115, 150, 190, 240, 280, 320, 400, 460, 560, 640]),
              PZ([360, 378, 394, 398, 402, 410, 418, 425, 430, 434, 432, 430, 440, 450]))
H_w = pchip(PY([75, 80, 92, 112, 140, 180, 240, 300, 360, 420, 480, 560, 640]),
            [.0, .050, .098, .145, .188, .235, .300, .342, .335, .335, .40, .52, .6])
HY0, HY1 = PY(75), PY(640)


def d_head(P, detail):
    x = np.abs(P[:, 0]); y = P[:, 1]; z = P[:, 2]
    yc = np.clip(y, HY0 + .003, HY1 - .02)
    t, b, w = H_top(yc), H_bot(yc), np.maximum(H_w(yc), .01)
    h = np.maximum((t - b) / 2, .01); zc = (t + b) / 2
    # narrower crown and chin, widest at cheek height a little below the middle
    v = (z - (zc - .06 * h)) / h; v = np.where(v > 0, v / 1.06, v / .94)
    u = x / w
    p = 2.25
    r = (u ** p + np.abs(v) ** p) ** (1 / p) + 1e-9
    g = np.hypot(u / w, v / h) / np.maximum(np.hypot(u, v), 1e-9)
    d = (r - 1) / np.maximum(g, 1e-6) * .9
    return np.hypot(np.maximum(d, 0), y - yc) + np.minimum(d, 0)


# ---- limbs as swept aerofoils ---------------------------------------------------------
def catmull(P, n):
    P = np.asarray(P, float); Q = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []; m = len(P) - 1
    for s in np.linspace(0, m, n):
        i = min(int(s), m - 1); t = s - i; a, b, c, d = Q[i:i + 4]
        out.append(.5 * ((2*b) + (-a + c)*t + (2*a - 5*b + 4*c - d)*t*t + (-a + 3*b - 3*c + d)*t**3))
    return np.array(out)


class Limb:
    """ctrl rows: x y z  chord_lead chord_trail thickness ; chord direction points to the trailing edge"""
    def __init__(s, ctrl, chord_dirs, n=72, tip=False):
        ctrl = np.asarray(ctrl, float); C = catmull(np.hstack([ctrl, np.asarray(chord_dirs, float)]), n)
        s.C = C[:, :3]; q_ = np.linspace(0, 1, n); cap_ = np.sqrt(np.clip(1 - (np.maximum(q_ - .90, 0) / .1008) ** 2, 0, 1)) if tip else 1.
        C[:, 3:6] *= np.reshape(cap_, (-1, 1)) if tip else 1.; s.le, s.tr, s.th = np.maximum(C[:, 3], .008), np.maximum(C[:, 4], .008), np.maximum(C[:, 5], .006)
        T = np.gradient(s.C, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True)
        c = C[:, 6:9]; c = c - (c * T).sum(1, keepdims=True) * T; c /= np.linalg.norm(c, axis=1, keepdims=True)
        s.T, s.c, s.n = T, c, np.cross(T, c); s.N = n
        s.n *= np.sign(s.n[:, 2:3].mean())           # dorsal side up
        seg = np.linalg.norm(np.diff(s.C, axis=0), axis=1); s.L = np.r_[0, np.cumsum(seg)]
        s.lo = s.C.min(0) - .75; s.hi = s.C.max(0) + .75

    def param(s, P):
        """nearest centre-line sample (refined) -> t in 0..1, chord coord a, normal coord b, axial overshoot e"""
        P = P.astype(np.float32); C = s.C.astype(np.float32)
        i = np.empty(len(P), int)
        for k in range(0, len(P), 200000):
            i[k:k + 200000] = ((P[k:k + 200000, None] - C[None]) ** 2).sum(2).argmin(1)
        step = s.L[-1] / (s.N - 1); fi = i.astype(float)
        for it in range(5):                                        # slide to the true foot point, otherwise the limb shows steps
            j = np.minimum(fi.astype(int), s.N - 2); f = (fi - j)[:, None]
            lerp = lambda A: (A[j].T * (1 - f[:, 0]) + A[j + 1].T * f[:, 0]).T
            fi = np.clip(fi + np.clip(((P - lerp(s.C)) * lerp(s.T)).sum(1) / step, -1.5, 1.5) * .7, 0, s.N - 1)
        j = np.minimum(fi.astype(int), s.N - 2); f = (fi - j)[:, None]; lerp = lambda A: (A[j].T * (1 - f[:, 0]) + A[j + 1].T * f[:, 0]).T
        D = P - lerp(s.C); a = (D * lerp(s.c)).sum(1); b = (D * lerp(s.n)).sum(1); e = np.abs((D * lerp(s.T)).sum(1))
        return fi / (s.N - 1), a, b, e, lerp(s.le), lerp(s.tr), lerp(s.th)

    def dist(s, P, detail, scallop=0.):
        t, a, b, e, le, tr, th = s.param(P)
        if detail and scallop:
            ph = t * 9.0
            tr = tr * (1 + scallop * (np.abs(np.sin(np.pi * ph)) ** .6 - .6) * sstep(.25, .45, t))
        u = np.where(a > 0, a / tr, -a / le); v = np.abs(b) / th
        # aerofoil: thick rounded leading side, thin trailing side
        v = v * np.where(a > 0, 1 + (.9 if detail else .5) * np.clip(u, 0, 1) ** 1.5, 1)
        r = np.hypot(u, v) + 1e-9
        g = np.hypot(u / np.where(a > 0, tr, le), v / th) / r
        d = (r - 1) / np.maximum(g, 1e-6) * .85
        return np.hypot(np.maximum(d, 0), e) + np.minimum(d, 0), t, a, b


FF0 = np.array([[.55, -1.06, 1.36, .24, .26, .20],
           [.82, -1.22, 1.27, .27, .28, .19],
           [1.10, -1.24, 1.02, .29, .33, .145],
           [1.40, -1.05, .76, .28, .34, .105],
           [1.70, -.80, .52, .25, .30, .078],
           [1.98, -.54, .34, .20, .23, .058],
           [2.20, -.27, .20, .11, .11, .040],
           [2.31, -.08, .12, .035, .03, .020]])
RF0 = np.array([[.45, .72, 1.28, .15, .16, .13],
           [.66, 1.00, 1.13, .17, .18, .115],
           [.82, 1.30, .98, .20, .20, .080],
           [.93, 1.58, .85, .23, .22, .056],
           [1.00, 1.76, .77, .20, .18, .040],
           [1.04, 1.87, .72, .07, .06, .020]])
# fitted to the four reference silhouettes by coordinate search (see fit_params)
PRM = dict(f_dz=-.12, f_dzm=-.0343, f_dy=-.1127, f_dym=-.0682, f_sx=1.112, f_le=1.174, f_tr=1.1807, f_th=1.45, f_cx=-.245,
           r_dz=.0535, r_dx=.0025, r_dy=-.06, r_le=1.1699, r_tr=1.2909, r_cx=.1875, r_th=1.5688, w=1.026, top=-.0091, bot=-.2233, t_dz=-.0273)


def apply_params(p):
    global FF, RF, TAIL_A, TAIL_B, PRM
    PRM = p; t = np.linspace(0, 1, 8); bump = np.sin(np.pi * np.clip(t * 1.05, 0, 1))
    F = FF0.copy(); F[:, 0] = F[0, 0] + (F[:, 0] - F[0, 0]) * p['f_sx']
    F[:, 1] += p['f_dy'] * t ** 1.5 + p['f_dym'] * bump; F[:, 2] += p['f_dz'] * t ** 1.5 + p['f_dzm'] * bump
    F[:, 3] *= p['f_le']; F[:, 4] *= p['f_tr']; F[:, 5] *= p['f_th']
    FF = Limb(F, [[p['f_cx'], .62, .6]] * 8, n=150, tip=True)
    R = RF0.copy(); t = np.linspace(0, 1, 6)
    R[:, 0] += p['r_dx'] * t; R[:, 1] += p['r_dy'] * t; R[:, 2] += p['r_dz'] * t; R[:, 3] *= p['r_le']; R[:, 4] *= p['r_tr']; R[:, 5] *= p['r_th']
    RF = Limb(R, [[p['r_cx'], .35, .82]] * 6, n=110, tip=True)
    TAIL_A = np.array([0, 1.20, 1.43]); TAIL_B = np.array([0, 1.823, 1.225 + p['t_dz']])


apply_params(PRM)


def d_tail(P, detail):
    ab = TAIL_B - TAIL_A; t = np.clip(((P - TAIL_A) @ ab) / (ab @ ab), 0, 1)
    r = .125 * (1 - t) ** .8 + .012
    return np.linalg.norm(P - (TAIL_A + t[:, None] * ab), axis=1) - r


BIG = 1.0


def sdf(P, detail=False, parts=False):
    """approximate signed distance of the whole animal (mirror-symmetric in x)"""
    P = np.asarray(P, np.float64).copy(); P[:, 0] = np.abs(P[:, 0])
    ds = np.full(len(P), BIG); dh, df, dr, dt = ds.copy(), ds.copy(), ds.copy(), ds.copy()
    tf = np.zeros(len(P)); af = tf.copy(); bf = tf.copy(); tr_ = tf.copy(); ar = tf.copy()
    def sel(lo, hi): return np.where(((P > lo) & (P < hi)).all(1))[0]
    i = sel([-1, Y0 - .5, .3], [1.8, Y1 + .5, 2.8]); ds[i] = d_shell(P[i], detail)
    i = sel([-1, HY0 - .4, .7], [1.1, HY1 + .3, 2.3]); dh[i] = d_head(P[i], detail)
    i = sel(FF.lo, FF.hi); df[i], tf[i], af[i], bf[i] = FF.dist(P[i], detail, .16)
    i = sel(RF.lo, RF.hi); dr[i], tr_[i], ar[i], _ = RF.dist(P[i], detail, .12)
    i = sel([-1, .9, .9], [.7, 2.3, 1.9]); dt[i] = d_tail(P[i], detail)
    kf = .10
    # soft parts join each other first; the shell rim then overhangs them with a tight crease
    soft = smin(dh, df, .16); soft = smin(soft, dt, .05); soft = smin(soft, dr, .10)
    d = smin(ds, soft, .035 if detail else .11)
    if detail: d = head_features(P, d)
    d = beak_hook(P, d, detail)
    if parts: return d, dict(shell=ds, head=dh, ff=df, rf=dr, tail=dt, tf=tf, af=af, bf=bf, tr=tr_, ar=ar)
    return d


# ---- carved features of the head ---------------------------------------------------------
EYE = np.array([.212, PY(192), PZ(288)]); EYE_R = .062
EYE_N = np.array([.90, -.40, .14]); EYE_N /= np.linalg.norm(EYE_N)
MOUTH = pchip(PY([70, 92, 106, 122, 150, 200, 240, 285, 330]), PZ([396, 394, 380, 373, 374, 370, 360, 361, 372]))
NOSTRIL = np.array([.047, PY(104), PZ(296)])


def beak_hook(P, d, detail):
    """down-curving horn hook on the upper jaw; the rough form already has its mass, the detail pass sharpens it"""
    m = P[:, 1] < PY(170)
    if not m.any(): return d
    Q = P[m]; A = np.array([0, PY(100), PZ(335)]); B = np.array([0, PY(101), PZ(417)]); ab = B - A
    t = np.clip(((Q - A) @ ab) / (ab @ ab), 0, 1); C = A + t[:, None] * ab; C[:, 1] -= .020 * np.sin(t * 2.5); q = Q - C; q[:, 0] *= .74
    r = .076 * (1 - t ** 1.7) + (.011 if detail else .015)
    out = d.copy(); out[m] = smin(d[m], np.linalg.norm(q, axis=1) - r, .045); return out


def head_features(P, d):
    m = P[:, 1] < PY(420)
    if not m.any(): return d
    Q = P[m]; e = d[m]; x, y, z = Q.T
    # beak ridge between the nostrils and the hook
    # mouth slit
    zm = MOUTH(y); slit = np.hypot(z - zm, np.maximum(y - PY(318), 0) * .9)
    zone = sstep(PY(340), PY(310), y)
    e = smax(e, -(slit - .0085 * zone) - (1 - zone) * .10, .012)
    # lower jaw sits back under the upper beak
    under = sstep(zm + .022, zm - .022, z) * sstep(PY(150), PY(92), y)
    e = e + .030 * under
    # upper jaw lip overhang
    e = e - .010 * np.exp(-((z - zm - .028) / .02) ** 2) * sstep(PY(330), PY(260), y)
    # socket, eyeball, lids, brow
    de = np.linalg.norm(Q - EYE, axis=1)
    c = Q - (EYE + EYE_N * .050); dsock = np.linalg.norm(c, axis=1) - .074
    e = smax(e, -dsock, .022)
    ball = de - EYE_R
    rel = Q - EYE; lidz = rel[:, 2] * .97 + rel[:, 1] * .18
    opening = np.abs(lidz + .004) - .040 * np.sqrt(np.clip(1 - (rel[:, 1] / .066) ** 2, 0, 1))
    lids = smax(np.abs(de - (EYE_R + .006)) - .0085, -(opening), .006)
    e = smin(e, ball, .004); e = smin(e, lids, .010)
    brow = Q - (EYE + np.array([-.040, .030, .074])); brow = brow / np.array([.060, .125, .030])
    e = smin(e, (np.linalg.norm(brow, axis=1) - 1) * .028, .035)
    # nostrils
    n = (Q - NOSTRIL) / np.array([.022, .030, .021])
    e = smax(e, -(np.linalg.norm(n, axis=1) - 1) * .022, .008)
    # swollen jaw muscle behind the eye
    j = (Q - np.array([.245, PY(300), PZ(335)])) / np.array([.10, .20, .17])
    e = smin(e, (np.linalg.norm(j, axis=1) - 1) * .10, .06)
    out = d.copy(); out[m] = e
    return out


def sdf_grad(P, detail=False, h=.004):
    f0 = sdf(P, detail); G = np.empty((len(P), 3))
    for k in range(3):
        Q = P.copy(); Q[:, k] += h; G[:, k] = (sdf(Q, detail) - f0) / h
    return f0, G


def project(P, detail=False, it=3, maxstep=.05):
    P = P.copy()
    for _ in range(it):
        f, G = sdf_grad(P, detail); g2 = np.maximum((G * G).sum(1), .05)
        step = -(f / g2)[:, None] * G; l = np.linalg.norm(step, axis=1, keepdims=True)
        P += step * np.minimum(1, maxstep / np.maximum(l, 1e-9))
    return P


# =====================================================================================
# 3. VOXEL MESHING (surface nets) + numpy mesh helpers
# =====================================================================================
def raymarch(P, N, lift=.055, depth=.16):
    """walk from outside along the smoothed normal until the detailed surface is hit: a height field, so eyelids and lips cannot fold"""
    N = N / np.linalg.norm(N, axis=1, keepdims=True); t = np.zeros(len(P)); O = P + N * lift
    for _ in range(46):
        d = sdf(O - N * t[:, None], True); t = np.clip(t + .62 * d, 0, depth)
    return O - N * t[:, None]


def surface_nets(F, org, h):
    """F: 3-D scalar grid, inside < 0  ->  verts (n,3), quads (m,4)"""
    S = F < 0; nx, ny, nz = F.shape
    c = np.zeros((nx - 1, ny - 1, nz - 1), np.uint8)
    for a in (0, 1):
        for b in (0, 1):
            for d in (0, 1): c += S[a:nx - 1 + a, b:ny - 1 + b, d:nz - 1 + d]
    act = (c > 0) & (c < 8); I, J, K = np.where(act); idx = np.full(act.shape, -1, np.int64); idx[act] = np.arange(len(I))
    acc = np.zeros((len(I), 3)); cnt = np.zeros(len(I))
    base = np.stack([I, J, K], 1)
    cr = [(a, b, d) for a in (0, 1) for b in (0, 1) for d in (0, 1)]
    for p in cr:
        for ax in range(3):
            if p[ax]: continue
            q = list(p); q[ax] = 1
            f0 = F[I + p[0], J + p[1], K + p[2]]; f1 = F[I + q[0], J + q[1], K + q[2]]
            x = (f0 < 0) != (f1 < 0); t = np.where(x, f0 / np.where(f0 == f1, 1, f0 - f1), 0)
            v = np.tile(np.array(p, float), (len(I), 1)); v[:, ax] = t
            acc[x] += v[x]; cnt[x] += 1
    V = (base + acc / cnt[:, None]) * h + np.asarray(org); Q = []
    for ax in range(3):
        sl0 = [slice(None)] * 3; sl1 = [slice(None)] * 3; sl0[ax] = slice(0, -1); sl1[ax] = slice(1, None)
        e = S[tuple(sl0)] != S[tuple(sl1)]; b1, b2 = (ax + 1) % 3, (ax + 2) % 3
        ii = np.stack(np.where(e), 1); ii = ii[(ii[:, b1] > 0) & (ii[:, b2] > 0) & (ii[:, b1] < F.shape[b1] - 1) & (ii[:, b2] < F.shape[b2] - 1)]
        def cell(o1, o2):
            k = ii.copy(); k[:, b1] += o1; k[:, b2] += o2; return idx[k[:, 0], k[:, 1], k[:, 2]]
        q = np.stack([cell(-1, -1), cell(0, -1), cell(0, 0), cell(-1, 0)], 1)
        fl = ~S[ii[:, 0], ii[:, 1], ii[:, 2]]; q[fl] = q[fl][:, ::-1]; Q.append(q)
    return V, np.concatenate(Q)


def sdf_mesh(fn, lo, hi, h):
    lo = np.asarray(lo, float) - 2.5 * h; hi = np.asarray(hi, float) + 2.5 * h
    ax = [np.arange(lo[k], hi[k] + h, h) for k in range(3)]
    G = np.stack(np.meshgrid(*ax, indexing='ij'), -1); sh = G.shape[:3]
    return surface_nets(fn(G.reshape(-1, 3)).reshape(sh), lo, h)


def body_grid(h, detail=False):
    ax = [np.arange(h / 2, 2.64, h), np.arange(-2.86, 2.02, h), np.arange(-.02, 2.44, h)]
    out = np.empty([len(a) for a in ax], np.float32)
    yz = np.stack(np.meshgrid(ax[1], ax[2], indexing='ij'), -1).reshape(-1, 2)
    for i0 in range(0, len(ax[0]), 12):
        xs = ax[0][i0:i0 + 12]
        P = np.concatenate([np.repeat(xs, len(yz))[:, None], np.tile(yz, (len(xs), 1))], 1)
        out[i0:i0 + 12] = sdf(P, detail).reshape(len(xs), len(ax[1]), len(ax[2]))
    F = np.concatenate([out[::-1], out], 0)
    return surface_nets(F, (-ax[0][-1], ax[1][0], ax[2][0]), h)


# ---- fast point-splat silhouette used only while fitting -----------------------------------
def quick_sil(V, Q, view, px=.013):
    P = np.concatenate([V, V[Q].mean(1), (V[Q[:, 0]] + V[Q[:, 1]]) / 2, (V[Q[:, 1]] + V[Q[:, 2]]) / 2])
    a = {"front": P[:, 0], "left": P[:, 1], "back": -P[:, 0], "right": -P[:, 1]}[view]; b = -P[:, 2]
    ia = ((a - a.min()) / px).astype(int); ib = ((b - b.min()) / px).astype(int)
    m = np.zeros((ib.max() + 1, ia.max() + 1), bool); m[ib, ia] = True
    return m


def quick_accuracy(V, Q, M=None, save=None, px=.013):
    M = M or reference_masks(); r = {}; tiles = []
    for v in VIEWS:
        a, b = crop_norm(M[v]), crop_norm(quick_sil(V, Q, v, px)); r[v] = iou(a, b)
        t = np.zeros(a.shape + (3,)); t[a & b] = (.75, .75, .72); t[a & ~b] = (.9, .25, .15); t[b & ~a] = (.15, .5, .95); tiles.append(t)
    if save: save_png(save, np.concatenate([np.concatenate(tiles[:2], 1), np.concatenate(tiles[2:], 1)], 0))
    return r, float(np.mean(list(r.values())))


def fit_params(rounds=5, h=.036):
    M = reference_masks(); p = dict(PRM)
    steps = dict(f_dz=.06, f_dzm=.05, f_dy=.06, f_dym=.06, f_sx=.03, f_le=.12, f_tr=.12, f_th=.15, f_cx=.15, r_dz=.08, r_dx=.05, r_dy=.04,
                 r_le=.15, r_tr=.15, r_cx=.25, r_th=.2, w=.02, top=.02, bot=.02, t_dz=.04)
    lim = dict(r_th=(.9, 1.6), r_cx=(-1.6, .2), f_th=(.8, 1.45), r_le=(.7, 1.6), r_tr=(.7, 1.6), f_le=(.7, 1.6), f_tr=(.6, 1.5), f_dz=(-.12, .2), t_dz=(-.10, .08))
    def score(q):
        apply_params(q); V, Q = body_grid(h, False)
        r, a = quick_accuracy(V, Q, M, px=.6 * h); L = V[:, 1].max() - V[:, 1].min()
        return a
    best = score(p)
    for k in range(rounds):
        for n in steps:
            for s in (1, -1):
                improved = False
                while True:
                    q = dict(p); q[n] = round(q[n] + s * steps[n], 4)
                    if n in lim and not lim[n][0] <= q[n] <= lim[n][1]: break
                    a = score(q)
                    if a > best + 1e-5: best, p, improved = a, q, True
                    else: break
                if improved: break
        log("fit round", k, round(best, 4), p)
        steps = {n: s * .55 for n, s in steps.items()}
    apply_params(p); return p


# =====================================================================================
# 4. SKELETON - every bone is a small SDF, meshed on its own
# =====================================================================================
BOT_V = pchip(_ub, _vb); TOP_V = pchip(_u, _v)


def bot_y(y):
    """belly line; the chest is deepest between the front flippers"""
    return S_bot(y) + PRM['bot'] * np.sqrt(np.clip(S_w(y) / 1.2, 0, 1)) * (.30 + .70 * np.exp(-((y - PY(680)) / .42) ** 2))


def top_z(x, y):
    zr = S_rim(y); u = np.clip(np.abs(x) / np.maximum(S_w(y) * PRM['w'], .02), 0, 1); return zr + (S_top(y) - zr) * TOP_V(u)


def bot_z(x, y):
    zr = S_rim(y); u = np.clip(np.abs(x) / np.maximum(S_w(y) * PRM['w'], .02), 0, 1); return zr - (zr - bot_y(y)) * BOT_V(u)


def unit(v): v = np.asarray(v, float); return v / np.linalg.norm(v)


def s_cap(P, a, b, ra, rb, bulge=0., flat=1., nrm=None):
    """tapered capsule; bulge>0 pinches the shaft so the ends swell like a long bone; flat squashes along nrm"""
    a, b = np.asarray(a, float), np.asarray(b, float); ab = b - a
    t = np.clip(((P - a) @ ab) / (ab @ ab), 0, 1); q = P - (a + t[:, None] * ab)
    if nrm is not None: n = unit(nrm); k = q @ n; q = q + (k * (1 / flat - 1))[:, None] * n
    r = ra + (rb - ra) * t; r = r * (1 - bulge * np.sin(np.pi * np.clip(t, 0, 1)) ** .7)
    return np.linalg.norm(q, axis=1) - r


def s_ell(P, c, r, R=None):
    q = P - np.asarray(c, float)
    if R is not None: q = q @ np.asarray(R).T
    q = q / np.asarray(r, float); k = np.linalg.norm(q, axis=1) + 1e-9
    return (k - 1) * k / np.maximum(np.linalg.norm(q / np.asarray(r, float), axis=1), 1e-6)


def frame(t, n):
    t = unit(t); n = np.asarray(n, float); n = unit(n - (n @ t) * t); return np.stack([t, np.cross(n, t), n])


def skull_sdf(P):
    e = d_head(P, False) + .040; x, y, z = np.abs(P[:, 0]), P[:, 1], P[:, 2]; Q = P.copy(); Q[:, 0] = x
    inner = d_head(P, False) + .078
    A, B = (0, PY(94), PZ(345)), (0, PY(99), PZ(422))
    e = smin(e, s_cap(Q * [.8, 1, 1], A, B, .046, .010), .03)
    e = smax(e, MOUTH(y) + .012 - z, .015)                                         # palate edge
    e = smax(e, -s_ell(Q, (0, PY(215), PZ(372)), (.16, .26, .05)), .02)              # hollow palate
    crest = s_cap(Q, (0, PY(262), PZ(236)), (0, PY(338), PZ(236)), .012, .020)
    back = y - PY(330) + (z - PZ(290)) * .25
    e = smax(e, back, .03); e = smin(e, crest, .04)
    e = smax(e, -s_ell(Q, EYE + [.02, 0, .005], (.17, .092, .084)), .012)     # orbit
    rim = np.abs(np.linalg.norm((Q - EYE)[:, 1:] / [.104, .096], axis=1) - 1) * .1; e = e - .010 * np.exp(-(rim / .016) ** 2) * (x > .12)
    e = smax(e, -s_ell(Q, (.16, PY(325), PZ(262)), (.13, .135, .085)), .02)           # upper temporal notch
    e = smax(e, -s_ell(Q, (.30, PY(302), PZ(338)), (.12, .085, .075)), .02)           # cheek notch
    e = smax(e, -s_ell(Q, (.036, PY(98), PZ(298)), (.030, .06, .034)), .012)          # nostrils
    e = smax(e, -np.where(y > PY(150), smax(inner, PZ(395) - z, .02), 1.), .02)
    e = smin(e, s_ell(Q, (0, PY(328), PZ(312)), (.055, .07, .05)), .03)              # occipital condyle
    sut = np.minimum(np.abs(x - .07 - .02 * np.sin(y * 40)) + (z < PZ(262)) * 1., np.abs(y - PY(240) - .015 * np.sin(z * 60 + x * 30)) + (z < PZ(300)) * 1.)
    return e + .006 * np.exp(-(sut / .006) ** 2)


def jaw_sdf(P):
    x, y, z = np.abs(P[:, 0]), P[:, 1], P[:, 2]
    dh = d_head(P, False); e = dh + .024
    e = smax(e, z - (MOUTH(y) - .012), .012); e = smax(e, y - PY(318), .03)
    Q = np.stack([x, y, z], 1); e = smax(e, -(dh + .074), .015)
    e = smax(e, -s_ell(Q, (0, PY(300), PZ(400)), (.19, .40, .25)), .02)
    ram = s_cap(np.stack([x, y, z], 1), (.255, PY(285), PZ(385)), (.245, PY(318), PZ(350)), .045, .03, 0, .5, (1, 0, 0))
    return smin(e, ram, .03)


def star_sdf(c, r_in, r_out, n, seed, stretch=(1, 1), th=.028):
    ph0 = seed * 1.7
    def f(P):
        x, y = np.abs(P[:, 0]) if c[0] == 0 else P[:, 0], P[:, 1]
        dx, dy = (x - c[0]) / stretch[0], (y - c[1]) / stretch[1]; r = np.hypot(dx, dy); a = np.arctan2(dy, dx)
        sp = np.abs(np.cos(n * a / 2 + ph0)) ** 2.2
        R = r_in + (r_out - r_in) * sp * (.8 + .2 * np.sin(3 * a + seed * 2.1))
        zc = bot_z(P[:, 0], P[:, 1]) + .060
        t = th * (1 - .55 * np.clip(r / r_out, 0, 1))
        return smax(np.abs(P[:, 2] - zc) - t, (r - R) * .55, .02)
    return f


def sweep_sdf(ctrl, chord, n=26):
    L = Limb(ctrl, chord, n=n)
    return lambda P: L.dist(P, False)[0]


def arm_pos(limb, t, a, b=0.):
    """point in limb space: t along, a in -1(leading)..1(trailing)"""
    i = np.clip(t, 0, 1) * (limb.N - 1); j = min(int(i), limb.N - 2); f = i - j
    L = lambda A: A[j] * (1 - f) + A[j + 1] * f
    return L(limb.C) + L(limb.c) * a * (L(limb.tr) if a > 0 else L(limb.le)) * .82 + L(limb.n) * b, unit(L(limb.n)), unit(L(limb.T)), unit(L(limb.c))


def bone_specs():
    """list of dict(name, order-group, sdf, lo, hi, h)"""
    B = []
    def add(name, grp, fn, pts, r, h=.011):
        pts = np.atleast_2d(np.asarray(pts, float)); B.append(dict(name=name, grp=grp, fn=fn, lo=pts.min(0) - r, hi=pts.max(0) + r, h=h))
    add("skull", 0, skull_sdf, [[-.32, PY(78), PZ(410)], [.32, PY(345), PZ(205)]], .03, .0085)
    add("mandible", 0, jaw_sdf, [[-.32, PY(85), PZ(432)], [.32, PY(325), PZ(340)]], .03, .0085)
    for s, n in ((1, "L"), (-1, "R")):
        a, b = (s * .07, PY(270), PZ(405)), (s * .16, PY(372), PZ(392))
        add(f"hyoid_{n}", 0, lambda P, a=a, b=b: s_cap(P, a, b, .017, .013, .25), [a, b], .03, .006)
    # ---- spine
    def vertebra(name, grp, y, z, L, r, spine, trans, tilt=0., rb=0.):
        def f(P):
            d = s_cap(P, (0, y - L * .33, z), (0, y + L * .33, z), r, r * .94, .22)
            if spine > 0:
                q = np.abs(P - [0, y + L * .06, z + (spine + r) * .5]); q[:, 1] = np.abs(P[:, 1] - y - L * .06 - tilt * (P[:, 2] - z) / spine)
                rd = np.array([max(.012, L * .13), L * .40, (spine + r * .2) * .5 + .004]); d = smin(d, (((q / rd) ** 3).sum(1) ** (1 / 3) - 1) * rd[0] * 1.2, r * .4)
            for s in (1, -1):
                if trans > 0: d = smin(d, s_cap(P, (s * r * .5, y, z + r * .25), (s * trans, y + rb, z + r * .2), r * .5, r * .32, .2, .65, (0, 0, 1)), r * .45)
                d = smin(d, s_cap(P, (s * r * .55, y + L * .12, z + r * .75), (s * r * .7, y + L * .52, z + r * .9), r * .30, r * .22), r * .35)
            return d
        add(name, grp, f, [[-trans - r, y - L, z - r * 1.2], [trans + r, y + L + abs(tilt), z + max(spine, r) + .05]], .03, max(.0065, r * .12))
    yn = np.linspace(PY(352), PY(512), 8); zn = np.interp(yn, [yn[0], yn[-1]], [PZ(312), PZ(268)]) - .02 * np.sin(np.linspace(0, np.pi, 8))
    for i in range(8): vertebra(f"cervical_{i+1}", 1, yn[i], zn[i], .075, .060 + .004 * i, .105 + .012 * i, .115 + .006 * i, .015)
    yd = np.linspace(PY(545), PY(1165), 10)
    for i, y in enumerate(yd):
        zt = S_top(y); vertebra(f"dorsal_{i+1}", 1, y, zt - .185, .205, .068 - .0015 * i, .118, .105, .02)
    for i, y in enumerate((PY(1206), PY(1240))): vertebra(f"sacral_{i+1}", 1, y, S_top(y) - .17, .115, .055 - .004 * i, .10, .15, .02)
    # ---- nuchal, ribs, rim (peripherals), plastron
    xs = np.array([-.60, -.42, -.2, 0, .2, .42, .60]); yy = PY(500) + .32 * np.abs(xs) ** 1.6
    z = np.array([top_z(x, y) for x, y in zip(xs, yy)]) - .075
    C = np.c_[xs, yy, z, np.r_[.03, .05, .065, .075, .065, .05, .03], np.r_[.03, .05, .075, .10, .075, .05, .03], np.full(7, .022)]
    add("nuchal", 2, sweep_sdf(C, [[0, 1, .25]] * 7), C[:, :3], .11)
    yr = np.linspace(PY(560), PY(1225), 10); sw = np.linspace(-.02, .34, 10)
    for i in range(10):
        for s, n in ((1, "L"), (-1, "R")):
            row = []
            for u in (.075, .20, .36, .52, .68, .82, .915):
                y = yr[i] + sw[i] * u ** 1.5 + .05 * np.sin(u * 2.6) * (1 - i / 9) * 0
                y = min(y, PY(1300)); w = S_w(y) * PRM['w']; x = u * w
                z = S_rim(y) + (S_top(y) - S_rim(y)) * float(TOP_V(u)) - .064 - .045 * (u < .1)
                wd = np.interp(u, [.07, .2, .45, .75, .92], [.070, .116, .104, .074, .040]) * (1 - .026 * i)
                row.append([s * x, y, z, wd, wd, .025])
            C = np.array(row); ch = [[0, 1, 0]] * len(C)
            add(f"rib_{i+1}_{n}", 2, sweep_sdf(C, ch, 60), C[:, :3], .13, .010)
    ring = np.linspace(PY(555), PY(1336), 12)
    for s, n in ((1, "L"), (-1, "R")):
        for i in range(11):
            row = []
            for y in np.linspace(ring[i] + .008, ring[i + 1] - .008, 5):
                w = S_w(y) * PRM['w']; row.append([s * (w - .085) if w > .16 else s * w * .5, y, S_rim(y) + .028])
            C = np.array(row); k = .055 if i < 9 else .045
            C = np.c_[C, np.full(5, k), np.full(5, k * .8), np.full(5, .026)]
            add(f"peripheral_{i+1}_{n}", 2, sweep_sdf(C, [[-s, 0, .35]] * 5, 14), C[:, :3], .09)
    pl = [("epiplastron", 650, .24, .10, .23, 9, (1, .8)), ("hyoplastron", 775, .44, .20, .42, 13, (.95, .72)),
          ("hypoplastron", 930, .43, .20, .41, 13, (.95, .72)), ("xiphiplastron", 1080, .25, .10, .30, 9, (.7, 1.05))]
    for k, (nm, px, x, ri, ro, sp, st) in enumerate(pl):
        for s, n in ((1, "L"), (-1, "R")):
            c = (s * x, PY(px)); f0 = star_sdf((x, PY(px)), ri, ro, sp, k + 1, st)
            f = (lambda P, f0=f0, s=s: f0(P * [s, 1, 1]))
            zz = [bot_z(0, PY(px)) - .02, bot_z(x + ro * .9, PY(px)) + .2]
            add(f"{nm}_{n}", 2, f, [[s * x - ro, PY(px) - ro, zz[0]], [s * x + ro, PY(px) + ro, zz[1]]], .02, .011)
    yc = PY(600); zc = bot_z(0, yc) + .06
    add("entoplastron", 2, lambda P: smin(s_cap(P, (-.16, yc, zc), (.16, yc, zc), .03, .03), s_cap(P, (0, yc, zc), (0, yc + .26, bot_z(0, yc + .26) + .06), .04, .015), .03),
        [[-.17, yc, zc - .1], [.17, yc + .27, zc + .05]], .05, .009)
    # ---- girdles
    for s, n in ((1, "L"), (-1, "R")):
        m = np.array([s, 1, 1.]); J = FF.C[0] * [1, 1, 1] + [.02, -.02, 0]
        up = np.array([.22, J[1] + .12, top_z(.22, J[1] + .12) - .16]); ac = np.array([.10, J[1] - .02, J[2] - .30]); co = np.array([.30, J[1] + .62, bot_z(.3, J[1] + .62) + .15])
        add(f"scapula_{n}", 3, lambda P, a=J * m, b=up * m: s_cap(P, a, b, .068, .040, .30), [J * m, up * m], .08)
        add(f"acromion_{n}", 3, lambda P, a=J * m, b=ac * m: s_cap(P, a, b, .052, .046, .35), [J * m, ac * m], .07)
        add(f"coracoid_{n}", 3, lambda P, a=J * m, b=co * m: s_cap(P, a, b, .045, .095, .25, .4, (0, 0, 1)), [J * m, co * m], .11)
        H = RF.C[0] + [.0, .02, 0.]
        il = np.array([.13, PY(1215), S_top(PY(1215)) - .24]); pu = np.array([.12, H[1] - .30, H[2] - .22]); isc = np.array([.11, H[1] + .22, H[2] - .16])
        add(f"ilium_{n}", 3, lambda P, a=H * m, b=il * m: s_cap(P, a, b, .055, .045, .3), [H * m, il * m], .07)
        add(f"pubis_{n}", 3, lambda P, a=H * m, b=pu * m: s_cap(P, a, b, .045, .10, .15, .4, (0, 0, 1)), [H * m, pu * m], .12)
        add(f"ischium_{n}", 3, lambda P, a=H * m, b=isc * m: s_cap(P, a, b, .042, .065, .2, .45, (0, 0, 1)), [H * m, isc * m], .08)
    # ---- limbs
    def limb(nm, L, names, tj, spans, digit_end, spread, counts, carp, r0, s, n):
        m = np.array([s, 1, 1.])
        def seg(name, t0, a0, t1, a1, ra, rb, bulge, flat=.75, h=.009):
            p, nn, _, _ = arm_pos(L, t0, a0); q, _, _, _ = arm_pos(L, t1, a1); p, q, nn = p * m, q * m, nn * m
            add(f"{name}_{n}", 3, lambda P: s_cap(P, p, q, ra, rb, bulge, flat, nn), [p, q], max(ra, rb) * 1.1, h)
        p, nn, T, c = arm_pos(L, tj[0], 0); q, _, _, _ = arm_pos(L, tj[1] - .015, 0); w_, _, _, _ = arm_pos(L, tj[0] + .05, -.55)
        p, q, nn, w_ = p * m, q * m, nn * m, w_ * m
        add(f"{names[0]}_{n}", 3, lambda P: smin(s_cap(P, p, q, r0, r0 * 1.12, .42, .72, nn), s_cap(P, p + (q - p) * .12, w_, r0 * .6, r0 * .45), .04), [p, q, w_], r0 * 1.3)
        seg(names[1], tj[1] + .012, -.30, tj[2] - .012, -.40, r0 * .66, r0 * .60, .42)
        seg(names[2], tj[1] + .015, .34, tj[2] - .015, .34, r0 * .58, r0 * .58, .42)
        k = 0
        for (t, aa) in carp:
            for a in aa:
                k += 1; c0, nn2, T2, c2 = arm_pos(L, t, a); R = np.stack([T2 * m, c2 * m, nn2 * m]); c0 = c0 * m
                rr = r0 * (.58 + .05 * math.sin(k * 2.3)); rad = np.array([rr * .80, rr, rr * .55])
                def f(P, c0=c0, R=R, rad=rad, k=k):
                    q_ = np.abs((P - c0) @ R.T) / rad; return ((q_ ** 3.2).sum(1) ** (1 / 3.2) - 1) * rad.min()
                add(f"{names[3]}_{k}_{n}", 3, f, c0, rr * 1.2, .0065)
        for d in range(5):
            t0 = tj[3] + spans[d]; t1 = digit_end[d]; N = counts[d] + 1
            wts = np.array([1.35, 1.15, .95, .75, .6][:N]); e = np.r_[0, np.cumsum(wts) / wts.sum()]
            a0, a1 = spread[d]; rb = r0 * [.46, .49, .51, .46, .40][d]
            for j in range(N):
                u0, u1 = e[j], e[j + 1]; tt = lambda u: t0 + (t1 - t0) * u; g = .0035
                A = lambda u: a0 + (a1 - a0) * u
                fal = 1 - .5 * u0; fa2 = 1 - .5 * u1
                nm2 = f"{names[4]}_{d+1}" if j == 0 else f"{names[5]}_{d+1}_{j}"
                last = j == N - 1
                seg(nm2, tt(u0) + g, A(u0), tt(u1) - g, A(u1), rb * fal, rb * fa2 * (.5 if last else 1), .40 if not last else .15, .7, .0068)
    for s, n in ((1, "L"), (-1, "R")):
        limb("f", FF, ("humerus", "radius", "ulna", "carpal", "metacarpal", "f_phalanx"), (.06, .30, .455, .555), (0, .0, .0, .0, -.01),
             (.76, .92, .985, .93, .80), ((-.72, -.88), (-.42, -.50), (-.08, .02), (.28, .48), (.60, .82)), (2, 3, 3, 3, 2),
             ((.474, (-.50, -.02, .46)), (.505, (-.62, -.22, .20, .60)), (.535, (-.35, .20))), .088, s, n)
    for s, n in ((1, "L"), (-1, "R")):
        limb("r", RF, ("femur", "tibia", "fibula", "tarsal", "metatarsal", "r_phalanx"), (.04, .31, .50, .585), (0, 0, 0, 0, 0),
             (.84, .95, .985, .95, .86), ((-.62, -.80), (-.34, -.46), (-.04, -.02), (.28, .42), (.58, .80)), (2, 3, 3, 3, 2),
             ((.520, (-.45, .0, .42)), (.555, (-.5, 0., .48))), .062, s, n)
    # ---- tail
    ty = np.linspace(PY(1272), 1.83, 12)
    for i, y in enumerate(ty):
        f = i / 11; a = np.array([0, PY(1272), S_top(PY(1272)) - .155]); zt = np.interp(y, [a[1], 1.40, TAIL_B[1]], [a[2], 1.375 + PRM['t_dz'] * .3, TAIL_B[2] + .0])
        r = .046 * (1 - f) ** .9 + .007; vertebra(f"caudal_{i+1}", 4, y, zt, .046, r, r * 1.7 * (1 - f * .5), r * 2.0 * (1 - .6 * f), .006)
    return B


def lap_smooth(V, Q, it=2, k=.5):
    n = len(V); e = np.concatenate([Q[:, [0, 1]], Q[:, [1, 2]], Q[:, [2, 3]], Q[:, [3, 0]]])
    for _ in range(it):
        S = np.stack([np.bincount(e[:, 0], V[e[:, 1], c], n) + np.bincount(e[:, 1], V[e[:, 0], c], n) for c in range(3)], 1)
        C = np.bincount(e.ravel(), minlength=n)[:, None]; V = V + k * (S / np.maximum(C, 1) - V)
    return V


def vnormals(V, Q):
    n = np.cross(V[Q[:, 2]] - V[Q[:, 0]], V[Q[:, 3]] - V[Q[:, 1]]); N = np.stack([np.bincount(Q.ravel(), np.repeat(n[:, c], 4), len(V)) for c in range(3)], 1)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)


def drop_islands(V, Q):
    """keep the largest connected piece"""
    lab = np.arange(len(V)); e = np.concatenate([Q[:, [0, 1]], Q[:, [1, 2]], Q[:, [2, 3]]])
    while True:
        m = np.minimum(lab[e[:, 0]], lab[e[:, 1]]); new = lab.copy(); np.minimum.at(new, e[:, 0], m); np.minimum.at(new, e[:, 1], m); new = new[new]
        if (new == lab).all(): break
        lab = new
    keep = lab == np.bincount(lab).argmax(); ix = np.cumsum(keep) - 1; return V[keep], ix[Q[keep[Q[:, 0]]]]


def thumb_dabs(V, Q, n, r, amp, rng):
    """hand pressing: n dabs, each pushes the clay in (or leaves a small lump); returns (V, strokes that moved something)"""
    N = vnormals(V, Q); kd = KDTree(len(V)); D = np.zeros(len(V)); c = 0
    for i, v in enumerate(V): kd.insert(v, i)
    kd.balance()
    for i in rng.integers(0, len(V), n):
        hit = kd.find_range(V[i], r)
        ix = np.array([h[1] for h in hit]); d = np.array([h[2] for h in hit]) / r
        f = (1 - d * d) ** 2; same = N[ix] @ N[i] > .2
        D[ix] += amp * rng.choice([-1.2, -.7, .8]) * f * same; c += 1
    return V + N * np.clip(D, -2.2 * amp, 2.2 * amp)[:, None], c


def make_mesh(name, V, Q, smooth=True):
    me = bpy.data.meshes.new(name); me.vertices.add(len(V)); me.vertices.foreach_set("co", np.asarray(V, np.float32).ravel())
    if isinstance(Q, np.ndarray): tot = np.full(len(Q), Q.shape[1]); loops = Q.ravel()
    else: tot = np.array([len(q) for q in Q]); loops = np.concatenate([np.asarray(q) for q in Q])
    me.loops.add(len(loops)); me.loops.foreach_set("vertex_index", loops.astype(np.int32))
    me.polygons.add(len(tot)); me.polygons.foreach_set("loop_start", np.r_[0, np.cumsum(tot)[:-1]].astype(np.int32))
    if smooth: me.polygons.foreach_set("use_smooth", np.ones(len(tot), bool))
    me.update(calc_edges=True); me.validate(); return me


def step_bones_geometry():
    t0 = time.time(); rng = np.random.default_rng(1); out = []; strokes = 0
    for b in bone_specs():
        V, Q = sdf_mesh(b['fn'], b['lo'], b['hi'], b['h'])
        if len(V) == 0: raise RuntimeError("empty bone " + b['name'])
        V, Q = drop_islands(V, Q); V = lap_smooth(V, Q, 2)
        ext = (V.max(0) - V.min(0)); n = int(np.clip(len(V) / 45, 14, 260))
        rad = np.clip(np.sort(ext)[1] * .30, .02, .05); V, c = thumb_dabs(V, Q, n, rad, rad * .030, rng); strokes += c
        # every bone has to sit inside the living animal: pull offenders under the skin
        for _ in range(4):
            f, G = sdf_grad(V, True); bad = f > -.011
            if not bad.any(): break
            s = (f + .013) / np.maximum((G * G).sum(1), .2); V = V - np.where(bad, np.minimum(s, .04), 0)[:, None] * G
        V = lap_smooth(V, Q, 1, .3)
        out.append(dict(name=b['name'], grp=b['grp'], V=V, Q=Q, strokes=c))
    log("bones", len(out), "verts", sum(len(b['V']) for b in out), "strokes", strokes, "sec", round(time.time() - t0, 1))
    return out


# =====================================================================================
# 5. MUSCLE BLOBS
# =====================================================================================
def blob_specs():
    """terracotta balls, size taken from the real depth under the skin at each spot"""
    B = []
    def add(name, c, k=1., sq=(1, 1, 1), R=None, rmax=.5, mirror=True):
        for s in ((1, -1) if mirror else (1,)):
            p = np.array(c, float) * [s, 1, 1]; r = float(np.clip(-sdf(p[None])[0] * 1.02, .02, rmax)) * k
            RR = None if R is None else np.asarray(R) * [s, 1, 1]
            B.append(dict(name=name + ("_L" if s == 1 else "_R") * mirror, c=p, r=r, rad=np.array(sq) * r, R=RR))
    add("snout", (0, PY(122), PZ(335)), 1.0, mirror=False); add("chin", (0, PY(175), PZ(395)), 1., mirror=False, rmax=.10)
    add("crown", (0, PY(235), PZ(285)), 1., (1.15, 1.2, .9), mirror=False)
    add("jaw", (.17, PY(285), PZ(345)), 1.1, (.95, 1.25, 1)); add("temporal", (.13, PY(310), PZ(262)), 1.1, (1, 1.3, .9))
    add("throat", (0, PY(330), PZ(385)), 1.05, (1.5, 1.3, 1), mirror=False)
    add("neck_upper", (.10, PY(395), PZ(285)), 1., (1, 1.25, 1)); add("neck_lower", (.13, PY(410), PZ(365)), 1., (1, 1.2, 1))
    add("neck_base", (.22, PY(480), PZ(325)), 1., (1, 1.2, 1)); add("trapezius", (.20, PY(545), PZ(215)), 1.05, (1.2, 1.4, .9), rmax=.3)
    for limb, nm, ts in ((FF, "flipper", (.10, .20, .30, .40, .50, .60, .70, .80, .90)), (RF, "hind", (.14, .34, .52, .70, .87))):
        for k, t in enumerate(ts):
            p, n, T, c = arm_pos(limb, t, .03); i = min(int(t * (limb.N - 1)), limb.N - 1)
            ch = (limb.le[i] + limb.tr[i]) / 2; th = limb.th[i]; R = np.stack([T, c, n])
            half = limb.L[-1] * (ts[1] - ts[0]) * .72
            for s, sn in ((1, "L"), (-1, "R")):
                B.append(dict(name=f"{nm}_{k+1}_{sn}", c=p * [s, 1, 1], r=ch, rad=np.array([half, ch * .88, th * .95]), R=R * [s, 1, 1]))
    for k, (px, x) in enumerate(((600, .50), (720, .58), (845, .60), (970, .58), (1090, .46), (1195, .28))):
        y = PY(px); z = (S_rim(y) * .35 + .65 * (S_top(y) + S_bot(y)) / 2); add(f"body_{k+1}", (x, y, z), 1.0, (1.25, 1.0, 1.0), rmax=.46)
    for k, px in enumerate((640, 800, 960, 1110)): add(f"core_{k+1}", (0, PY(px), (S_top(PY(px)) + S_bot(PY(px))) / 2), 1., mirror=False, rmax=.52)
    add("pectoral", (.42, PY(640), S_bot(PY(640)) + .24), 1., (1.2, 1.2, .9)); add("tail_base", (0, 1.32, TAIL_A[2] - .02), 1.05, (1, 1.6, 1), mirror=False)
    add("tail_mid", (0, 1.52, 1.33), 1., (1, 2.2, 1), mirror=False)
    return B


def d_blobs(P, blobs):
    d = np.full(len(P), 1.)
    for b in blobs:
        m = np.where((np.abs(P - b['c']) < b['rad'].max() + .12).all(1))[0]
        if len(m): d[m] = np.minimum(d[m], s_ell(P[m], b['c'], b['rad'], b['R']))
    return d


# =====================================================================================
# 6. BODY MESH + SCULPT PASSES (shape keys made of real dabs)
# =====================================================================================
class Poly:
    """polygon mesh as loops + sizes, numpy only"""
    def __init__(s, V, Q=None, L=None, S=None):
        s.V = V; s.L = Q.ravel() if L is None else L; s.S = np.full(len(Q), 4) if S is None else S; s.topo()
    def topo(s):
        s.st = np.r_[0, np.cumsum(s.S)[:-1]]; s.f = np.repeat(np.arange(len(s.S)), s.S)
        nx = np.arange(len(s.L)) + 1; last = s.st + s.S - 1; nx[last] = s.st; s.nx = nx
        a, b = s.L, s.L[nx]; s.key = np.minimum(a, b) * len(s.V) + np.maximum(a, b)
        u = np.unique(s.key); s.E = np.stack([u // len(s.V), u % len(s.V)], 1); s.deg = np.bincount(s.E.ravel(), minlength=len(s.V))
    def centers(s): return np.stack([np.bincount(s.f, s.V[s.L, c]) for c in range(3)], 1) / s.S[:, None]
    def normals(s, V=None):
        V = s.V if V is None else V; c = np.stack([np.bincount(s.f, V[s.L, k]) for k in range(3)], 1) / s.S[:, None]
        n = np.cross(V[s.L] - c[s.f], V[s.L[s.nx]] - c[s.f])
        n = np.stack([np.bincount(s.f, n[:, k]) for k in range(3)], 1)
        N = np.stack([np.bincount(s.L, n[s.f, k], len(V)) for k in range(3)], 1)
        return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
    def smooth(s, A, it=1, k=.5):
        one = A.ndim == 1; A = A[:, None] if one else A; a, b = s.E.T
        for _ in range(it):
            M = np.stack([np.bincount(a, A[b, c], len(A)) + np.bincount(b, A[a, c], len(A)) for c in range(A.shape[1])], 1) / np.maximum(s.deg, 1)[:, None]
            A = A + k * (M - A)
        return A[:, 0] if one else A
    def refine(s, sel):
        sel = sel & (s.S == 4); n = len(s.V); ls = sel[s.f]; sk = np.unique(s.key[ls])
        pos = np.searchsorted(sk, s.key); pos[pos == len(sk)] = 0; split = sk[pos] == s.key; mid = np.where(split, n + pos, -1)
        Vm = (s.V[sk // n] + s.V[sk % n]) / 2; fs = np.where(sel)[0]; q = s.L[s.st[fs][:, None] + np.arange(4)]; m = mid[s.st[fs][:, None] + np.arange(4)]
        c = n + len(sk) + np.arange(len(fs)); Vc = s.V[q].mean(1)
        nq = np.concatenate([np.stack([q[:, i], m[:, i], c, m[:, i - 1]], 1) for i in range(4)])
        ks = ~ls; two = np.stack([s.L[ks], mid[ks]], 1).ravel(); fa = np.repeat(s.f[ks], 2); ok = two >= 0
        oldS = np.bincount(fa[ok], minlength=len(s.S))[~sel]
        return Poly(np.concatenate([s.V, Vm, Vc]), L=np.concatenate([two[ok], nq.ravel()]), S=np.concatenate([oldS, np.full(len(nq), 4)]))


def vnoise(P, freq, seed=0):
    """smooth 3-D value noise in -1..1"""
    Q = np.asarray(P) * freq + seed * 17.31; i = np.floor(Q).astype(np.int64); f = Q - i; f = f * f * (3 - 2 * f); out = np.zeros(len(Q))
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1):
                h = (i[:, 0] + a) * 374761393 + (i[:, 1] + b) * 668265263 + (i[:, 2] + c) * 2147483647 + seed * 974634777
                h = (h ^ (h >> 13)) * 1274126177; h = (h ^ (h >> 16)) & 0xFFFFFF
                out += h / 0xFFFFFF * np.where(a, f[:, 0], 1 - f[:, 0]) * np.where(b, f[:, 1], 1 - f[:, 1]) * np.where(c, f[:, 2], 1 - f[:, 2])
    return out * 2 - 1


def rib_index(x, y):
    u = np.clip(np.abs(x) / np.maximum(S_w(y) * PRM['w'], .02), 0, 1); k = u ** 1.5
    y0, dy = PY(560), (PY(1225) - PY(560)) / 9; return (y - y0 + .02 * k) / (dy + .04 * k), u


def detail_relief(P, N, R):
    """relief that follows the skeleton: ribs, ridges, midline bumps, rim, plastron sutures, neck folds -> offset along the normal"""
    x, y, z = np.abs(P[:, 0]), P[:, 1], P[:, 2]; h = np.zeros(len(P))
    onshell = sstep(.035, .0, np.abs(R['shell'])) * (R['shell'] < R['ff']) * (R['shell'] < R['head'] + .01); top = onshell * sstep(-.03, .03, z - S_rim(y))
    ri, u = rib_index(P[:, 0], y); edge = sstep(PY(470), PY(540), y) * sstep(PY(1335), PY(1250), y)
    wav = np.abs(np.cos(np.pi * ri)) ** .75
    xr = ridge_x(y); band = sstep(-.02, .10, x - xr) * sstep(.90, .80, u)
    h += top * band * edge * (.034 * wav - .018)
    # midline row of seven long low bumps, lateral ridges with small beads
    m7 = np.abs(np.cos(np.pi * (y - PY(500)) / ((PY(1320) - PY(500)) / 7))) ** 1.4
    h += top * np.exp(-(x / .055) ** 2) * (.032 * m7 - .004)
    h += top * np.exp(-((x - xr) / .035) ** 2) * edge * (.016 + .010 * np.abs(np.cos(np.pi * ri)))
    h += top * np.exp(-((x - xr * 1.75) / .03) ** 2) * edge * .006
    # marginal band: groove line + cross cuts + raised lip
    ug = .905 + .010 * np.cos(2 * np.pi * ri * 1.0)
    g = np.exp(-((u - ug) / .011) ** 2); ncut = np.abs(((ri * 1.15) % 1) - .5); cut = np.exp(-(ncut / .035) ** 2) * sstep(ug, ug + .02, u)
    h -= top * edge * (.011 * g + .008 * cut); h += top * .012 * sstep(.955, .99, u)
    # plastron: soft seams
    bel = onshell * sstep(.02, -.08, z - S_rim(y)) * sstep(.95, .8, u)
    s = np.minimum(np.abs(x) / 1., np.abs(((y - PY(560)) / .42 + .06 * np.sin(x * 7)) % 1 - .5) * .42)
    h -= bel * .010 * np.exp(-(s / .014) ** 2); h -= bel * .008 * np.exp(-((u - .62) / .02) ** 2)
    # neck folds, deeper under the throat
    neck = sstep(PY(318), PY(370), y) * sstep(.03, 0, R['head']) * sstep(-.02, .05, R['shell'])
    w = y * 1. + .05 * vnoise(P, 3.0, 3) + .025 * vnoise(P, 9.0, 4); f = np.abs(np.sin(w * 33)) ** .5
    h += neck * (.016 * f - .011) * (.7 + .5 * sstep(PZ(310), PZ(400), z))
    # shoulder + hip folds run round the limb root
    for t, d in ((R['tf'], R['ff']), (R['tr'], R['rf'])):
        m = sstep(.30, .14, t) * sstep(.02, .0, np.abs(d)) * sstep(0., .06, R['shell']); w = t * 1. + .03 * vnoise(P, 4.0, 7)
        h += m * (.009 * np.abs(np.sin(w * 42)) ** .6 - .006)
    # finger bones showing through the paddles
    for d in (-.45, -.05, .38):
        L = np.where(R['af'] > 0, R['af'] / .30, R['af'] / .26)
        h += .007 * np.exp(-((L - d * (.6 + .6 * R['tf'])) / .16) ** 2) * sstep(.45, .6, R['tf']) * sstep(.98, .85, R['tf']) * sstep(.02, 0, np.abs(R['ff']))
    return h


class Sculptor:
    """programmatic brush: every dab finds its vertices and displaces them; dabs that move nothing are not counted"""
    def __init__(s, P, N, poly):
        s.P, s.N, s.poly = P, N, poly; s.kd = KDTree(len(P))
        for i, v in enumerate(P): s.kd.insert(v, i)
        s.kd.balance(); s.D = np.zeros_like(P); s.W = np.zeros(len(P)); s.strokes = 0
    def near(s, c, r):
        h = s.kd.find_range(c, r)
        return np.fromiter((x[1] for x in h), int, len(h)), np.fromiter((x[2] for x in h), float, len(h)) / r
    def toward(s, i, r, tl, k):
        """press toward a target; pressure adds up per vertex, displacement = target * (1 - exp(-5 pressure))"""
        ix, d = s.near(s.P[i], r); f = (1 - d * d) ** 2 * k
        if len(ix) and (tl[ix] * np.exp(-5. * s.W[ix]) * f).max() > 1e-7: s.strokes += 1
        s.W[ix] += f
    def push(s, c, n, r, a, sharp=2.):
        ix, d = s.near(c, r)
        if len(ix) == 0: return
        f = (1 - d * d) ** sharp * np.clip(s.N[ix] @ n, 0, 1); dv = (a * f)[:, None] * s.N[ix]
        if np.abs(dv).max() > 1e-7: s.D[ix] += dv; s.strokes += 1
    def path(s, i, dirfn, n, step, r, a, rng, wob=.25, taper=True):
        """drag the tool over the surface -> list of (point, normal, radius, depth) dabs"""
        out = []; p = s.P[i].copy(); j = i; d = None
        for k in range(n):
            nn = s.N[j]; t = dirfn(s.P[j], nn) if d is None else d
            t = t + wob * rng.normal(size=3) * .4; t = t - (t @ nn) * nn; l = np.linalg.norm(t)
            if l < 1e-6: break
            t /= l; g = dirfn(s.P[j], nn); g = g * np.sign(g @ t); d = t * .75 + g * .25
            e = math.sin(math.pi * (k + .7) / (n + .4)) ** .6 if taper else 1; out.append((s.P[j].copy(), nn, r * (.75 + .25 * e), a * e))
            _, j, _ = s.kd.find(s.P[j] + t * step)
        return out


def poisson_seeds(E, r, cand, rng):
    cell = float(r[cand].max()); grid = {}; out = []
    K = np.floor(E / cell).astype(int)
    off = [(a, b, c) for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1)]
    for i in cand:
        k = K[i]; e = E[i]; ok = True; ri = r[i] ** 2
        for o in off:
            for j in grid.get((k[0] + o[0], k[1] + o[1], k[2] + o[2]), ()):
                q = E[j]
                if (e[0]-q[0])**2 + (e[1]-q[1])**2 + (e[2]-q[2])**2 < ri: ok = False; break
            if not ok: break
        if ok: grid.setdefault(tuple(k), []).append(i); out.append(i)
    return np.array(out)


MORTON = {}
def coverage_dabs(rng, mask, weight, n, P=None):
    """n dab centres spread evenly over the masked surface: systematic sampling along a space-filling curve"""
    if P is not None:
        q = np.clip((P - P.min(0)) / .010, 0, 1023).astype(np.int64); code = np.zeros(len(P), np.int64)
        for b in range(10):
            for c in range(3): code |= ((q[:, c] >> b) & 1) << (3 * b + c)
        MORTON['o'] = np.argsort(code, kind='stable'); return
    o = MORTON['o']; w = np.where(mask, weight, 0.)[o]; c = np.cumsum(w); u = (np.arange(n) + rng.random(n)) / n * c[-1]
    return rng.permutation(o[np.minimum(np.searchsorted(c, u), len(o) - 1)])


def step_body_geometry(blobs):
    t0 = time.time(); rng = np.random.default_rng(4); ST = {}
    def forms(P): return sdf(P) - .013 * sstep(.045, -.02, d_blobs(P, blobs))           # blobs stay readable as soft swellings
    def proj(P, it=2):
        for _ in range(it):
            f = forms(P); G = np.empty_like(P)
            for k in range(3): Q = P.copy(); Q[:, k] += .004; G[:, k] = (forms(Q) - f) / .004
            s = -(f / np.maximum((G * G).sum(1), .1))[:, None] * G; l = np.linalg.norm(s, axis=1, keepdims=True); P = P + s * np.minimum(1, .02 / np.maximum(l, 1e-9))
        return P
    # --- 03 forms: voxel-mesh of (hull following the ribs + blobs), then refined where detail will live
    V, Q = body_grid(.0195); V, Q = drop_islands(V, Q); M = Poly(V, Q); M.V = proj(M.smooth(M.V, 3)); M.V = M.smooth(M.V, 1)
    M = M.refine(np.ones(len(M.S), bool)); M.V = M.smooth(M.V, 2)
    d, R = sdf(M.V, False, True); vm = ((M.V[:, 1] < PY(415)) | ((R['ff'] < .03) & (R['tf'] > .12) & (R['shell'] > .02)) | ((R['rf'] < .02) & (R['tr'] > .35)))
    M = M.refine(np.minimum.reduceat(vm[M.L].astype(int), M.st) > 0); M.V = M.smooth(M.V, 2)
    ev = M.V * [1, 1, 1]; ev[:, 0] = np.abs(ev[:, 0]); vm = M.V[:, 1] < PY(335)
    M = M.refine(np.minimum.reduceat(vm[M.L].astype(int), M.st) > 0); M.V = M.smooth(M.V, 2)
    P0 = proj(M.V, 1); N0 = M.normals(P0); area = np.bincount(M.L, .25 * np.ones(len(M.L)))
    # vertex area for even dab distribution
    e = M.E; el = np.linalg.norm(P0[e[:, 0]] - P0[e[:, 1]], axis=1); ml = (np.bincount(e[:, 0], el, len(P0)) + np.bincount(e[:, 1], el, len(P0))) / M.deg; area = ml ** 2
    log("body verts", len(P0), "faces", len(M.S), "area", round(area.sum(), 2), "t", round(time.time() - t0, 1))
    S = Sculptor(P0, N0, M); coverage_dabs(rng, None, None, 0, P0)
    for i in coverage_dabs(rng, np.ones(len(P0), bool), area, 15000):                        # big soft hand presses
        r = rng.uniform(.035, .085) * (.55 if P0[i, 1] < PY(400) else 1); S.push(P0[i], N0[i], r, rng.choice([-1, -1, 1]) * r * rng.uniform(.008, .022))
    ST['forms'] = S.strokes; TT = {'03_forms': time.time() - t0}; P3 = P0 + S.D; log("forms strokes", S.strokes, round(time.time() - t0, 1))
    seed = -N0 * (.045 + .02 * vnoise(P0, 5., 2)[:, None])
    # --- 04 detail: dabs pull the clay toward the anatomical target
    PT = project(P0, True, 5, .012); e0 = np.linalg.norm(np.c_[np.abs(P0[:, 0]), P0[:, 1:]] - EYE, axis=1); n0 = np.linalg.norm(np.c_[np.abs(P0[:, 0]), P0[:, 1:]] - NOSTRIL, axis=1); hd_ = (e0 < .20) | (n0 < .07); we = np.maximum(sstep(.195, .145, e0[hd_]), sstep(.065, .045, n0[hd_]))[:, None]
    PT[hd_] = PT[hd_] * (1 - we) + we * raymarch(P0[hd_], M.smooth(N0, 25)[hd_]); zm_ = MOUTH(P0[:, 1]); w_ = np.exp(-((P0[:, 2] - zm_) / .035) ** 2) * sstep(PY(314), PY(332), P0[:, 1]) * sstep(PY(440), PY(410), P0[:, 1])
    w_ = np.maximum(w_, sstep(.055, .03, np.linalg.norm(P0 - [0, PY(101), PZ(417)], axis=1)))[:, None]; PT = PT * (1 - w_) + w_ * M.smooth(PT, 14)      # relax mouth corner and hook tip
    NT = M.normals(PT); d, R = sdf(PT, True, True); rel = detail_relief(PT, NT, R)
    T = PT + NT * rel[:, None] - P3; T = M.smooth(T, 1, .4)
    S4 = Sculptor(P3, M.normals(P3), M); S4.D[:] = 0; head = P0[:, 1] < PY(405); fine = P0[:, 1] < PY(338)
    limb = (R['ff'] < .03) & (R['tf'] > .15); rest = ~(head | limb)
    jobs = [(i, .0175) for i in coverage_dabs(rng, fine, area, 17000)] + [(i, .019) for i in coverage_dabs(rng, head & ~fine, area, 11000)] + \
           [(i, .032) for i in coverage_dabs(rng, limb, area, 15000)] + [(i, .040) for i in coverage_dabs(rng, rest, area, 21000)]
    def order(jobs, pos): k = np.array([pos(j) for j in jobs]); return [jobs[q] for q in np.argsort(k + rng.normal(0, .25, len(k)), kind='stable')]
    jobs = order(jobs, lambda j: P0[j[0], 1]); TL = np.linalg.norm(T, axis=1); K4 = []; n4 = []; nk = 5; last = 0
    for c in range(nk):
        for i, r in jobs[len(jobs) * c // nk: len(jobs) * (c + 1) // nk]: S4.toward(i, r, TL, .62)
        S4.D = T * (1 - np.exp(-5. * M.smooth(S4.W, 10)))[:, None]
        K4.append(S4.D.astype(np.float32).copy()); n4.append(S4.strokes - last); last = S4.strokes
    ST['detail'] = S4.strokes; TT['04_detail'] = time.time() - t0 - sum(TT.values()); P4 = P3 + S4.D; log("detail strokes", S4.strokes, "left to target (mm)", round(float(np.linalg.norm(T - S4.D, axis=1).mean() * 1000), 2), round(time.time() - t0, 1))
    # --- 05 fine detail
    N4 = M.normals(P4); d, R = sdf(P4, True, True); x = np.abs(P4[:, 0]); y, z = P4[:, 1], P4[:, 2]; side = np.sign(P4[:, 0])
    S5 = Sculptor(P4, N4, M)
    AP = P4.copy(); AP[:, 0] = x; deye = np.linalg.norm(AP - EYE, axis=1)
    beak = sstep(PY(150), PY(118), y + .25 * (z - PZ(330)))                                   # smooth horn
    ball = deye < EYE_R + .0025
    m_head = (R['head'] < .03) & (y < PY(345)) & ~ball & (beak < .6) & (R['shell'] > .02); m_ff = (R['ff'] < .03) & (R['tf'] > .17) & (R['shell'] > .03); m_rf = (R['rf'] < .03) & (R['tr'] > .28) & (R['shell'] > .02) & ~m_ff
    m_tail = (R['tail'] < .02) & (y > 1.36) & ~m_rf & (R['shell'] > .01)
    EMB = P4.copy(); rr = np.full(len(P4), .03)
    EMB[m_ff] = np.stack([R['tf'] * FF.L[-1] * .66 + 50 * side, R['af'], R['bf'] * 1.6], 1)[m_ff]
    i_ = m_rf; EMB[i_] = np.stack([R['tr'] * RF.L[-1] * .7 + 90 * side, R['ar'], z * .4], 1)[i_]; EMB[m_tail, 1] += 130
    lead = np.where(R['af'] < 0, -R['af'] / .28, 0)
    rr[m_ff] = (.022 + .026 * sstep(.25, .6, R['tf']) + .014 * lead)[m_ff]; rr[m_rf] = .026; rr[m_tail] = .020
    rr[m_head] = np.clip(.026 + .034 * sstep(.02, .20, z - PZ(330)) * sstep(PY(150), PY(230), y) - .020 * sstep(.17, .08, deye), .0095, .07)[m_head]
    m_sc = m_head | m_ff | m_rf | m_tail; cand = rng.permutation(np.where(m_sc)[0]); extra = cand[:260000]
    seeds = poisson_seeds(EMB, rr * 1.15, extra, rng); kd = KDTree(len(seeds))
    for k, i in enumerate(seeds): kd.insert(EMB[i], k)
    kd.balance(); idx = np.where(m_sc)[0]; c1 = np.empty(len(idx), int); eb = np.empty(len(idx)); d1 = np.empty(len(idx))
    for q, i in enumerate(idx):
        h = kd.find_n(EMB[i], 2); c1[q] = h[0][1]; d1[q] = h[0][2]; L = (h[0][0] - h[1][0]).length; eb[q] = (h[1][2] ** 2 - h[0][2] ** 2) / (2 * max(L, 1e-6))
    fade = np.ones(len(idx)); fade *= np.where(m_head[idx], sstep(PY(345), PY(315), y[idx]) * (1 - sstep(.1, .6, beak[idx])) * sstep(EYE_R + .003, EYE_R + .014, deye[idx]), 1)
    fade *= np.where(m_ff[idx], sstep(.17, .28, R['tf'][idx]) * sstep(.03, .08, R['shell'][idx]), 1); fade *= np.where(m_rf[idx], sstep(.28, .42, R['tr'][idx]), 1)
    rs = rr[seeds][c1]; gw = np.clip(rs * .30, .0035, .010); amp = np.where(m_head[idx], .0040, .0062) * np.clip(rs / .03, .45, 1.25)
    hs = amp * (sstep(0, 1, eb / gw) - .75 + .45 * np.clip(1 - (d1 / (rs * 1.2)) ** 2, 0, 1)) * fade
    groove = np.zeros(len(P4)); groove[idx] = (1 - sstep(0, 1, eb / (gw * 1.15))) * fade; cellr = np.full(len(P4), .5); cellr[idx] = rng.random(len(seeds))[c1]
    sc_y = P4[seeds, 1]; moved = np.zeros(len(seeds), bool); np.logical_or.at(moved, c1, np.abs(hs) > 1e-6)
    sc = [dict(kind=1, k=k, y=sc_y[k]) for k in np.where(moved)[0]]; order_ix = np.argsort(c1, kind='stable'); starts = np.searchsorted(c1[order_ix], np.arange(len(seeds) + 1))
    log("scales", len(sc), round(time.time() - t0, 1))
    dabs = []
    up = np.array([0, 0, 1.])
    neckm = ((R['head'] < .05) & (y > PY(305)) & (R['shell'] > .0)); rootm = ((R['ff'] < .05) & (R['tf'] < .30) & (R['shell'] > .01)) | ((R['rf'] < .05) & (R['tr'] < .34) & (R['shell'] > .01))
    shellm = (np.abs(R['shell']) < .05) & ~neckm & ~rootm & ~m_ff & ~m_rf & (z > S_rim(y) - .02); bellym = (np.abs(R['shell']) < .05) & ~shellm & ~neckm & ~rootm & ~m_ff & ~m_rf
    def ring(axis): return lambda p, n: np.cross(n, axis) + .12 * rng.normal(size=3)
    for i in coverage_dabs(rng, neckm, area, 620): dabs += S5.path(i, ring(np.array([0, 1, 0.])), int(rng.integers(14, 40)), .008, rng.uniform(.009, .014), -rng.uniform(.002, .0042), rng)
    for i in coverage_dabs(rng, rootm, area, 480):
        ax = np.array([.6 * side[i], -.1, -.5]); dabs += S5.path(i, ring(ax), int(rng.integers(12, 32)), .010, rng.uniform(.012, .017), -rng.uniform(.0025, .005), rng)
    face = m_head & (z < PZ(345)) & (beak < .3)
    for i in coverage_dabs(rng, face, area, 130): dabs += S5.path(i, lambda p, n: np.array([0, 1, .25]), int(rng.integers(8, 20)), .005, rng.uniform(.005, .008), -rng.uniform(.001, .002), rng)
    for i in coverage_dabs(rng, shellm, area, 900):                                          # sculpting-stick marks on the shell
        a = rng.normal(0, .35); dabs += S5.path(i, lambda p, n, a=a: np.array([a, 1., 0]), int(rng.integers(10, 34)), .012, rng.uniform(.013, .021), rng.choice([-1, -1, .6]) * rng.uniform(.0018, .0040), rng, .15)
    for i in coverage_dabs(rng, bellym, area, 260): dabs += S5.path(i, lambda p, n: np.array([1., .3, 0]), int(rng.integers(10, 26)), .012, rng.uniform(.013, .02), -rng.uniform(.001, .0026), rng, .2)
    for i in coverage_dabs(rng, beak > .5, area, 60): dabs += S5.path(i, lambda p, n: np.array([0, .25, -1.]), int(rng.integers(8, 18)), .004, .006, -.0009, rng, .08)
    npath = len(dabs)
    skin = (m_head | m_ff | m_rf | m_tail | neckm | rootm) & ~ball & (beak < .5)
    for i in coverage_dabs(rng, skin, np.where(y < PY(420), area * 3.2, area), 26000):       # pebbles pressed in one by one
        r = max(.0055, 2.4 * ml[i]) * rng.uniform(.9, 1.3); dabs.append((P4[i], N4[i], r, r * rng.uniform(.10, .20) * rng.choice([1, 1, -1])))
    for i in coverage_dabs(rng, shellm | bellym, area, 12000):
        r = rng.uniform(.018, .030); dabs.append((P4[i], N4[i], r, r * rng.uniform(.03, .07) * rng.choice([-1, 1])))
    ky = np.array([q[0][1] for q in dabs] + [s['y'] for s in sc]) + rng.normal(0, .12, len(dabs) + len(sc))
    od = np.argsort(ky); K5 = []; n5 = []; nk = 8; nd = len(dabs); last = 0; nsc = 0
    for c in range(nk):
        for q in od[len(od) * c // nk: len(od) * (c + 1) // nk]:
            if q < nd: p, n, r, a = dabs[q]; S5.push(p, n, r, a)
            else:
                k = sc[q - nd]['k']; w = order_ix[starts[k]:starts[k + 1]]; S5.D[idx[w]] += hs[w][:, None] * N4[idx[w]]; nsc += 1
        tot = S5.strokes + nsc; K5.append(S5.D.astype(np.float32).copy()); n5.append(tot - last); last = tot
    ST['fine'] = S5.strokes + nsc; ST['scales'] = nsc; TT['05_fine_detail'] = time.time() - t0 - sum(TT.values()); P5 = P4 + S5.D; log("fine strokes", ST['fine'], "t", round(time.time() - t0, 1))
    # --- fields for paint / rig
    N5 = M.normals(P5); ri, u = rib_index(P4[:, 0], y); top = shellm & (z > S_rim(y) - .01)
    ang = np.where(ball, np.arccos(np.clip(((AP - EYE) / np.maximum(deye, 1e-6)[:, None]) @ EYE_N, -1, 1)), 3.); below = S_rim(y) - z
    N4s = M.smooth(N4, 12)
    under = sstep(.05, -.50, N4s[:, 2]); trunk = (np.abs(R['shell']) < .05) & (below > .015); pale = np.maximum(under * np.where(m_ff | m_rf, .55, 1), trunk * sstep(.03, .24, below + .04 * vnoise(P4, 6., 22)))
    hd = (R['head'] < .04) & (y < PY(470)) & (R['shell'] > .0); pale = np.where(hd, np.maximum(pale, sstep(PZ(335), PZ(385), z + .02 * vnoise(P4, 9., 21)) * .95), pale); pale = np.where(top, 0, pale)
    pale = M.smooth(pale, 14)
    worn = np.zeros(len(P4)); xr = ridge_x(y)
    worn += top * (.9 * np.exp(-(x / .035) ** 2) + .8 * np.exp(-((x - xr) / .022) ** 2) + .45 * np.exp(-((np.abs(np.cos(np.pi * ri)) - 1) / .05) ** 2) * sstep(0, .08, x - xr) * (u < .88) + .8 * sstep(.955, .99, u))
    claw = np.zeros(len(P4))
    for L, t, d in ((FF, R['tf'], .60), (RF, R['tr'], .62)):
        c = CLAWS[0 if L is FF else 1]; claw = np.maximum(claw, sstep(.070, .045, np.linalg.norm(AP - c, axis=1)))
    cav = M.smooth(((M.smooth(P5, 6) - P5) * N5).sum(1), 1)
    attrs = dict(pale=pale, groove=groove, cell=cellr, worn=worn, beak=beak * (R['head'] < .05), claw=claw, eye=ang, shell=M.smooth(top.astype(float), 3), cavity=np.clip(cav / .004, -1, 1), eyeskin=sstep(.12, .065, deye) * ~ball)
    W = rig_weights(P4); W = {k: M.smooth(v, 10) for k, v in W.items()}; s = sum(W.values()); W = {k: v / s for k, v in W.items()}
    log("body done", round(time.time() - t0, 1))
    TT['06_paint_fields_and_rig'] = time.time() - t0 - sum(TT.values())
    return dict(times=TT, P3=P3.astype(np.float32), seed=seed.astype(np.float32), K4=K4, K5=K5, n4=n4, n5=n5, L=M.L, S=M.S, attrs=attrs, W=W, strokes=ST)


CLAWS = [None, None]
def set_claws():
    for k, (L, t) in enumerate(((FF, .60), (RF, .62))):
        p, n, T, c = arm_pos(L, t, -1.); CLAWS[k] = p - c * .055 + T * .02


# ---- skinning: one position -> weight rule shared by skin and skeleton -------------------------
RIG = ("root", "neck", "head", "ff1.L", "ff2.L", "ff3.L", "ff1.R", "ff2.R", "ff3.R", "rf1.L", "rf2.L", "rf1.R", "rf2.R", "tail")


def rig_weights(P):
    P = np.atleast_2d(P); d, R = sdf(P, False, True); x, y, z = P.T; L = x >= 0; W = {k: np.zeros(len(P)) for k in RIG}
    car = sstep(-.03, .03, z - S_rim(y)) * sstep(.05, .0, R['shell'])
    out = sstep(-.12, .05, R['shell']) * (1 - car)
    mf = sstep(.04, .26, R['tf']) * sstep(.12, .0, R['ff']) * out; mr = sstep(.05, .32, R['tr']) * sstep(.10, .0, R['rf']) * out * (1 - mf)
    a, b = sstep(.30, .48, R['tf']), sstep(.58, .78, R['tf']); c = sstep(.42, .68, R['tr'])
    for s, m in (("L", L), ("R", ~L)):
        W["ff1." + s] = mf * (1 - a) * m; W["ff2." + s] = mf * (a - b) * m; W["ff3." + s] = mf * b * m; W["rf1." + s] = mr * (1 - c) * m; W["rf2." + s] = mr * c * m
    rest = 1 - mf - mr; hd = sstep(PY(400), PY(310), y); nk = sstep(PY(530), PY(410), y) * (1 - car); W["head"] = rest * hd; W["neck"] = rest * np.clip(nk - hd, 0, 1)
    W["tail"] = rest * (1 - np.clip(nk, 0, 1)) * sstep(1.35, 1.75, y) * sstep(.05, 0, R['tail']); W["root"] = np.clip(1 - sum(W.values()), 0, 1)
    return W


# =====================================================================================
# 7. TIMELINE (single source of truth for animation, camera and events.json)
# =====================================================================================
STAGES = [("00_armature", 0., 1.), ("01_bones", 1., 7.), ("02_blobs", 7., 10.5), ("03_forms", 10.5, 13.), ("04_detail", 13., 14.5),
          ("05_fine_detail", 14.5, 16.5), ("06_paint", 16.5, 19.), ("07_alive", 19., 30.)]
PAINT = ("base slate-grey", "dark blotches", "pale underside", "scale edges and worn ridges", "beak and claw tint", "eye")
def F(t): return 1 + t * FPS                      # seconds -> frame (frame 1 = 0.0 s)
def ramp(f, a, b): return float(np.clip((f - a) / (b - a), 0, 1))
def bone_start(i, n): return F(1.) + i * (F(7.) - F(1.) - 9) / max(1, n - 1)
def blob_start(i, n): return F(7.) + i * (F(10.5) - F(7.) - 10) / max(1, n - 1)
BLOB_FALL = 5
GROW = (F(10.5) + 1, F(13.) - 5)
K4F = (F(13.), F(14.5)); K5F = (F(14.5), F(16.4)); PNT = (F(16.5) + 2, F(19.) - 5)
SEA = (F(19.1), F(20.9)); XRAY = (F(24.0), F(25.0)); XR = 5
def key_val(f, rng_, c, n):
    """value of sub-key c of n while the pass runs: chunks follow each other with a small overlap"""
    p_ = ramp(f, *rng_) * n; return float(sstep(0, 1.6, p_ - c * (n - 1.6) / (n - 1)))


# =====================================================================================
# 8. MATERIALS - procedural plasticine
# =====================================================================================
def lin(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]; return tuple(x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c)


class NG:
    def __init__(s, nt): s.t = nt; nt.nodes.clear()
    def n(s, ty, inp=None, **props):
        n = s.t.nodes.new(ty)
        for k, v in props.items(): setattr(n, k, v)
        for k, v in (inp or {}).items(): s.put(n.inputs[k], v)
        return n
    def put(s, sock, v):
        if isinstance(v, bpy.types.NodeSocket): s.t.links.new(v, sock)
        elif v is not None:
            if hasattr(sock.default_value, '__len__') and not hasattr(v, '__len__'): v = [v] * len(sock.default_value)
            if hasattr(sock.default_value, '__len__') and len(v) == 3 and len(sock.default_value) == 4: v = (*v, 1)
            sock.default_value = v
    def m(s, op, a, b=None, c=None, clamp=False):
        n = s.t.nodes.new("ShaderNodeMath"); n.operation = op; n.use_clamp = clamp
        for i, v in enumerate((a, b, c)):
            if v is not None: s.put(n.inputs[i], v)
        return n.outputs[0]
    def vm(s, op, a, b=None, scale=None):
        n = s.t.nodes.new("ShaderNodeVectorMath"); n.operation = op; s.put(n.inputs[0], a)
        if b is not None: s.put(n.inputs[1], b)
        if scale is not None: s.put(n.inputs["Scale"], scale)
        return n.outputs["Value"] if op in ("LENGTH", "DOT_PRODUCT", "DISTANCE") else n.outputs["Vector"]
    def mix(s, f, a, b, mode='MIX'):
        n = s.t.nodes.new("ShaderNodeMix"); n.data_type = 'RGBA'; n.blend_type = mode; s.put(n.inputs[0], f); s.put(n.inputs[6], a); s.put(n.inputs[7], b); return n.outputs[2]
    def ss(s, x, a, b, lo=0., hi=1.):
        n = s.t.nodes.new("ShaderNodeMapRange"); n.interpolation_type = 'SMOOTHSTEP'
        for k, v in zip((0, 1, 2, 3, 4), (x, a, b, lo, hi)): s.put(n.inputs[k], v)
        return n.outputs[0]
    def noise(s, v, scale, detail=2., rough=.5, dist=0., dim='3D', w=None):
        n = s.t.nodes.new("ShaderNodeTexNoise"); n.noise_dimensions = dim
        s.put(n.inputs["Vector"], v); s.put(n.inputs["Scale"], scale); s.put(n.inputs["Detail"], detail); s.put(n.inputs["Roughness"], rough); s.put(n.inputs["Distortion"], dist)
        if w is not None: s.put(n.inputs["W"], w)
        return n.outputs[0]
    def attr(s, name, kind='GEOMETRY'): return s.n("ShaderNodeAttribute", attribute_name=name, attribute_type=kind)
    def value(s, name, v=0.):
        n = s.t.nodes.new("ShaderNodeValue"); n.name = n.label = name; n.outputs[0].default_value = v; return n.outputs[0]


def clay_height(g, co, k=1., prints=1., fine=1.):
    """soft lumps + grain + stretched stick marks + fingerprint whorls, height in metres"""
    h = g.m('MULTIPLY', g.noise(co, 11, 2), .0050 * k)
    h = g.m('ADD', h, g.m('MULTIPLY', g.noise(co, 60, 3, .6), .0011 * k))
    h = g.m('ADD', h, g.m('MULTIPLY', g.noise(co, 420, 2, .6), .00022 * fine))
    st = g.noise(g.vm('MULTIPLY', co, (70, 9, 70)), 1., 2, .5, .4)                                     # combed by the stick
    sm = g.ss(g.noise(co, 4.2, 1), .50, .62); h = g.m('ADD', h, g.m('MULTIPLY', g.m('MULTIPLY', g.ss(st, .30, .62), sm), .0011 * k))
    if prints:
        v = g.n("ShaderNodeTexVoronoi", {"Vector": co, "Scale": 8.5, "Randomness": 1.}, feature='F1')
        loc = g.vm('SUBTRACT', g.vm('SCALE', co, scale=8.5), g.vm('SCALE', v.outputs["Position"], scale=8.5))
        warp = g.vm('ADD', g.vm('MULTIPLY', loc, (1.0, .72, 1.0)), g.vm('SCALE', g.n("ShaderNodeTexNoise", {"Vector": co, "Scale": 14.}).outputs[1], scale=.22))
        d = g.vm('LENGTH', warp); ring = g.m('SINE', g.m('MULTIPLY', d, 165.))
        pat = g.m('MULTIPLY', g.ss(v.outputs["Distance"], .44, .26), g.ss(g.noise(co, 3.1, 1), .50, .57))
        h = g.m('ADD', h, g.m('MULTIPLY', g.m('MULTIPLY', ring, pat), .00030 * prints))
        h = g.m('SUBTRACT', h, g.m('MULTIPLY', pat, .0012 * k))
    return h


def clay_bsdf(g, color, height, rough=.56, sss=.16, sss_r=(.05, .03, .02), sheen=.25, spec=.35, strength=1.):
    b = g.n("ShaderNodeBump", {"Height": height, "Distance": 1., "Strength": strength})
    p = g.n("ShaderNodeBsdfPrincipled", {"Base Color": color, "Roughness": rough, "Subsurface Weight": sss, "Subsurface Radius": sss_r, "Subsurface Scale": 1.,
            "Sheen Weight": sheen, "Sheen Roughness": .45, "Specular IOR Level": spec, "Normal": b.outputs[0]})
    return p


def new_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; return m, NG(m.node_tree)


def mat_clay(name, light, dark, deep, sss_r, emis=False):
    m, g = new_mat(name); tc = g.n("ShaderNodeTexCoord"); oi = g.n("ShaderNodeObjectInfo")
    co = g.vm('ADD', tc.outputs["Object"], g.vm('SCALE', g.vm('ADD', oi.outputs["Random"], (.1, .37, .71)), scale=37.))
    c = g.mix(g.ss(g.noise(co, 7, 3), .34, .66), dark, light)
    c = g.mix(g.ss(g.noise(co, 30, 2), .62, .75, 0, .35), c, deep)
    c = g.mix(g.m('MULTIPLY', oi.outputs["Random"], .25), c, dark)
    geo = g.n("ShaderNodeNewGeometry"); pt = g.ss(geo.outputs["Pointiness"], .44, .52); c = g.mix(pt, g.mix(.5, c, deep), c)
    p = clay_bsdf(g, c, clay_height(g, co, .8), sss=.22, sss_r=sss_r)
    out = p.outputs[0]
    if emis:
        x = g.value("xglow"); e = g.n("ShaderNodeEmission", {"Color": (.95, .86, .62), "Strength": g.m('MULTIPLY', x, .30)}); out = g.n("ShaderNodeAddShader", {0: out, 1: e.outputs[0]}).outputs[0]
    g.n("ShaderNodeOutputMaterial", {"Surface": out}); return m


def caustic(g, pos, t):
    """two drifting ridged noises crossed: bright web of light"""
    q = g.vm('MULTIPLY', pos, (1, 1, .3)); sh = g.n("ShaderNodeCombineXYZ", {0: g.m('MULTIPLY', t, .25), 1: g.m('MULTIPLY', t, -.2), 2: g.m('MULTIPLY', t, .9)}).outputs[0]
    r = lambda n: g.m('SUBTRACT', 1., g.m('MULTIPLY', g.m('ABSOLUTE', g.m('SUBTRACT', n, .5)), 5.5), clamp=True)
    a = r(g.noise(g.vm('ADD', q, sh), 2.3, 1., .5, .5)); b = r(g.noise(g.vm('SUBTRACT', q, sh), 3.1, 0.))
    return g.m('POWER', g.m('MAXIMUM', g.m('MULTIPLY', a, b), g.m('MULTIPLY', a, .45)), 1.8)


def skin_fields(P):
    """low-frequency clay noise baked per vertex (the shader only adds what needs pixel detail)"""
    fb = lambda f, o, sd: .5 + .5 * np.clip(sum(vnoise(P, f * 2 ** k, sd + k) * .55 ** k for k in range(o)) / sum(.55 ** k for k in range(o)) * 1.25, -1, 1)
    Q = P * 8.5; I = np.floor(Q).astype(np.int64); best = np.full(len(P), 9.); loc = np.zeros_like(P)
    h = lambda C, k: (((C[:, 0] * 73856093) ^ (C[:, 1] * 19349663) ^ (C[:, 2] * 83492791 + k * 2654435761)) * 1103515245 + 12345 >> 8 & 0xFFFF) / 65535.
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            for c in (-1, 0, 1):
                C = I + [a, b, c]; d = Q - (C + np.stack([h(C, 1), h(C, 2), h(C, 3)], 1)); r = (d * d).sum(1); m = r < best; best[m] = r[m]; loc[m] = d[m]
    w = np.stack([vnoise(P, 14., 31 + k) for k in range(3)], 1) * .11; dist = np.linalg.norm(loc * [1, .72, 1] + w, axis=1); mask = sstep(.44, .26, np.sqrt(best)) * sstep(.50, .60, fb(3.1, 2, 41))
    y = sstep(-2.8, 1.9, P[:, 1]); z = sstep(-.1, 2.4, P[:, 2])
    f1 = np.stack([fb(11, 2, 51), fb(5, 3, 55), fb(26, 2, 59), sstep(.48, .62, fb(4.2, 2, 63))], 1)
    f2 = np.stack([dist, mask, y * .62 + .50 * fb(4, 4, 67), z * .62 + .70 * fb(2.6, 4, 71)], 1); return f1.astype(np.float32), f2.astype(np.float32)


def mat_skin(glass=False):
    """glass=True adds the growth front and the X-ray transparency; the plain version is opaque and much faster"""
    m, g = new_mat("skin_clay_glass" if glass else "skin_clay"); co = g.attr("rest").outputs["Vector"]; paint = g.value("paint"); sea = g.value("sea"); tm = g.value("time")
    cav = g.attr("cavity").outputs["Fac"]; f1 = g.attr("field_1"); f2 = g.attr("field_2"); a1 = g.n("ShaderNodeSeparateColor", {0: f1.outputs["Color"]}).outputs; a2 = g.n("ShaderNodeSeparateColor", {0: f2.outputs["Color"]}).outputs
    fine = g.noise(co, 66, 2, .62); st = g.noise(g.vm('MULTIPLY', co, (70, 9, 70)), 1., 1., .5)
    # raw slate clay, slightly uneven, darker in the cuts
    c = g.mix(g.ss(a1[1], .35, .65), lin("#434d54"), lin("#5b676e")); c = g.mix(g.ss(a1[2], .40, .95, 0, .22), c, lin("#6c777d"))
    c = g.mix(g.ss(cav, .1, 1., 0, .55), c, lin("#20262a")); c = g.mix(g.ss(cav, -.1, -1., 0, .35), c, lin("#87929a"))
    order = a2[2]
    for i in range(6):
        a = g.attr(f"paint_{i+1}"); lv = g.m('SUBTRACT', paint, float(i)); rv = g.ss(g.m('SUBTRACT', g.m('MULTIPLY', lv, 1.25), order), 0., .07)
        col = a.outputs["Color"]
        if i < 4: col = g.mix(g.ss(fine, .3, .7, .0, .28), col, g.mix(1., col, (.55, .55, .55), 'MULTIPLY'))
        al = a.outputs["Alpha"]
        if i == 1: al = g.m('MULTIPLY', al, g.ss(g.m('ADD', g.m('MULTIPLY', fine, .5), g.m('MULTIPLY', a1[2], .5)), .28, .64))
        if i == 5:
            e = g.attr("eye").outputs["Fac"]
            col = g.mix(g.ss(e, .30, .36), (.002, .002, .002), g.mix(g.ss(fine, .3, .7), lin("#2a1b0f"), lin("#64491f"))); col = g.mix(g.ss(e, .66, .80), col, lin("#15110e")); al = g.ss(e, 2.0, 1.9)
        c = g.mix(g.m('MULTIPLY', al, rv, clamp=True), c, col)
        if i == 5: eye_f = g.m('MULTIPLY', al, rv)
    c = g.mix(g.m('MULTIPLY', g.ss(paint, .0, 1.), g.ss(cav, .15, 1., 0, .45)), c, (.015, .015, .014))
    h = g.m('ADD', g.m('MULTIPLY', a1[0], .0028), g.m('MULTIPLY', fine, .0008)); h = g.m('ADD', h, g.m('MULTIPLY', g.noise(co, 420, 1, .6), .00022)); h = g.m('ADD', h, g.m('MULTIPLY', g.m('MULTIPLY', g.ss(st, .30, .62), f1.outputs["Alpha"]), .0007))
    h = g.m('ADD', h, g.m('MULTIPLY', a2[1], g.m('SUBTRACT', g.m('MULTIPLY', g.m('SINE', g.m('MULTIPLY', a2[0], 165.)), .00028), .0007)))
    if glass:
        grow = g.value("grow", 1.); xray = g.value("xray"); grow_e = g.m('SUBTRACT', g.m('MULTIPLY', grow, 1.45), f2.outputs["Alpha"]); lip = g.ss(grow_e, .10, .0); c = g.mix(g.m('MULTIPLY', lip, .7), c, lin("#8f9aa0")); h = g.m('ADD', h, g.m('MULTIPLY', lip, .02))
    rough = g.mix(eye_f, g.ss(a1[2], .3, .7, .48, .62), .07)
    p = clay_bsdf(g, c, h, rough, .10, (.035, .025, .02), .18, .34); g.put(p.inputs["Coat Weight"], eye_f); g.put(p.inputs["Coat Roughness"], .03)
    geo = g.n("ShaderNodeNewGeometry"); nz = g.n("ShaderNodeSeparateXYZ", {0: geo.outputs["Normal"]}).outputs[2]
    ca = g.m('MULTIPLY', g.m('MULTIPLY', caustic(g, geo.outputs["Position"], tm), g.ss(nz, .0, .85)), g.m('MULTIPLY', sea, 1.05))
    em = g.mix(1., g.mix(.35, c, (.30, .42, .45)), (.55, 1., 1.05), 'MULTIPLY'); g.put(p.inputs["Emission Color"], em); g.put(p.inputs["Emission Strength"], ca); out = p.outputs[0]
    if glass:
        lw = g.n("ShaderNodeLayerWeight", {"Blend": .35}); op = g.m('ADD', .07, g.m('MULTIPLY', g.m('POWER', lw.outputs["Facing"], 2.2), .55))
        alpha = g.m('MULTIPLY', g.mix(xray, (1, 1, 1), op), g.m('GREATER_THAN', grow_e, 0.)); out = g.n("ShaderNodeMixShader", {0: alpha, 1: g.n("ShaderNodeBsdfTransparent").outputs[0], 2: out}).outputs[0]
    g.n("ShaderNodeOutputMaterial", {"Surface": out}); m.surface_render_method = 'DITHERED'; m.use_transparent_shadow = False; return m      # transparent shadows cost minutes per frame on this mesh


def mat_fade(name, color_fn, rough=.45, metal=0., height=None, spec=.5):
    """studio props that dissolve when value 'sea' goes 0 -> 1"""
    m, g = new_mat(name); tc = g.n("ShaderNodeTexCoord"); co = tc.outputs["Object"]; sea = g.value("sea")
    p = g.n("ShaderNodeBsdfPrincipled", {"Base Color": color_fn(g, co), "Roughness": rough, "Metallic": metal, "Specular IOR Level": spec})
    if height: g.put(p.inputs["Normal"], g.n("ShaderNodeBump", {"Height": height(g, co), "Distance": 1., "Strength": 1.}).outputs[0])
    vis = g.m('GREATER_THAN', g.m('SUBTRACT', g.m('ADD', g.noise(co, 9, 4), .12), g.m('MULTIPLY', sea, 1.25)), 0.)
    return m, g, p, vis


def finish_fade(m, g, p, vis):
    ms = g.n("ShaderNodeMixShader", {0: vis, 1: g.n("ShaderNodeBsdfTransparent").outputs[0], 2: p.outputs[0]}); g.n("ShaderNodeOutputMaterial", {"Surface": ms.outputs[0]}); m.surface_render_method = 'DITHERED'; return m


def mat_simple(name, fn, rough=.5, emis=0., spec=.4):
    m, g = new_mat(name); tc = g.n("ShaderNodeTexCoord"); c = fn(g, tc.outputs["Object"])
    p = g.n("ShaderNodeBsdfPrincipled", {"Base Color": c, "Roughness": rough, "Specular IOR Level": spec, "Emission Color": c, "Emission Strength": emis, "Subsurface Weight": .1})
    g.n("ShaderNodeOutputMaterial", {"Surface": p.outputs[0]}); return m


# ---- per-vertex paint -------------------------------------------------------------------------
def paint_layers(P, A):
    """six RGBA vertex-colour layers computed from the sculpted surface"""
    n = len(P); y, z = P[:, 1], P[:, 2]; mix = lambda a, b, t: a + (b - a) * t[:, None]; L = []
    C = lambda h: np.tile(np.array(lin(h)), (n, 1))
    n1, n2, n3 = vnoise(P, 2.3, 11), vnoise(P, 7., 12), vnoise(P, 19., 13)
    shell = A['shell']; cell = A['cell'][:]; limb = 1 - shell
    base = mix(C("#3f474c"), C("#6d7676"), np.clip(.35 + .45 * n1 + .35 * n2 + .15 * n3, 0, 1)); base = mix(base, mix(C("#2f363a"), C("#565d5d"), np.clip(cell * .9 + .2 * n2, 0, 1)), limb * .85)
    L.append((base, np.ones(n)))
    bl = np.clip(sstep(.02, .42, n1 * .6 + n2 * .7 + .12), 0, 1) * .75; bl = np.where(shell > .5, bl, np.clip(.42 + (cell - .45) * 1.1, .1, .88)) * (1 - .9 * A['pale'])
    L.append((C("#23282c"), bl))
    cream = mix(C("#b9b39d"), C("#8f8a78"), np.clip(.4 + .6 * n2, 0, 1)); head = sstep(PY(430), PY(330), y); cream = mix(cream, C("#94845f"), head * .55)
    L.append((cream, np.clip(A['pale'] * (.95 + .25 * n3), 0, .92)))
    ed = np.clip(A['groove'] * .34 * (1 - .4 * A['pale']) + A['worn'] * .62, 0, .85); L.append((mix(C("#938f7c"), C("#77756a"), np.clip(.5 + n2, 0, 1)), ed))
    horn = mix(mix(C("#89754f"), C("#4b4842"), np.clip(sstep(PZ(362), PZ(318), z) * .85 + .3 * n3, 0, 1)), C("#3d3225"), np.clip(sstep(PZ(378), PZ(415), z) * .9, 0, 1))
    L.append((horn, np.clip(np.maximum(A['beak'] * .92, A['claw'] * .85), 0, 1)))
    L.append((C("#1a130c"), (A['eye'] < 1.9).astype(float)))
    return [np.concatenate([c, a[:, None]], 1).astype(np.float32) for c, a in L]


# =====================================================================================
# 9. SCENE ASSEMBLY
# =====================================================================================
def col(name):
    c = bpy.data.collections.get(name)
    if not c: c = bpy.data.collections.new(name); bpy.context.scene.collection.children.link(c)
    return c


def obj(name, data, collection, mat=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, data); col(collection).objects.link(o); o.location = loc
    if mat and hasattr(data, 'materials'): data.materials.append(mat)
    return o


def fcurves(idb):
    ad = idb.animation_data
    if not ad or not ad.action: return []
    out = []
    for la in ad.action.layers:
        for st in la.strips:
            for cb in st.channelbags: out += list(cb.fcurves)
    return out


def key(idb, path, frames, values, interp='LINEAR', index=-1):
    owner = idb
    for f, v in zip(frames, values):
        if index >= 0: getattr(owner, path)[index] = v
        else: setattr(owner, path, v)
        owner.keyframe_insert(path, index=index, frame=f)


def set_interp(idb, kind, paths=None):
    for fc in fcurves(idb):
        if paths and not any(p in fc.data_path for p in paths): continue
        k = fc.keyframe_points; e = bpy.types.Keyframe.bl_rna.properties['interpolation'].enum_items[kind].value; k.foreach_set('interpolation', np.full(len(k), e, np.int32)); fc.update()


def key_value(mat_or_world, name, frames, values, interp='LINEAR'):
    nt = mat_or_world.node_tree; s = nt.nodes[name].outputs[0]
    for f, v in zip(frames, values): s.default_value = v; s.keyframe_insert('default_value', frame=f)
    set_interp(nt, interp, [f'nodes["{name}"]'])


def lathe(profile, n=64, ridges=0., k=0):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False); P = np.asarray(profile, float); m = len(P)
    V = np.stack([np.outer(P[:, 0], np.cos(a)), np.outer(P[:, 0], np.sin(a)), np.repeat(P[:, 1:2], n, 1)], -1).reshape(-1, 3)
    i, j = np.meshgrid(np.arange(m - 1), np.arange(n), indexing='ij'); j2 = (j + 1) % n
    return V, np.stack([i * n + j, i * n + j2, (i + 1) * n + j2, (i + 1) * n + j], -1).reshape(-1, 4)


def tube(path, rad, n=14, ref=(0, 0, 1.)):
    P = np.asarray(path, float); T = np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True); u = np.cross(T, ref) + 1e-5; u /= np.linalg.norm(u, axis=1, keepdims=True); w = np.cross(T, u)
    a = np.linspace(0, 2 * np.pi, n, endpoint=False); r = np.broadcast_to(np.asarray(rad, float), (len(P),))
    V = (P[:, None] + r[:, None, None] * (np.cos(a)[None, :, None] * u[:, None] + np.sin(a)[None, :, None] * w[:, None])).reshape(-1, 3)
    i, j = np.meshgrid(np.arange(len(P) - 1), np.arange(n), indexing='ij'); j2 = (j + 1) % n
    return V, np.stack([i * n + j, (i + 1) * n + j, (i + 1) * n + j2, i * n + j2], -1).reshape(-1, 4)


def join_vq(parts):
    V, Q, n = [], [], 0
    for v, q in parts: V.append(v); Q.append(q + n); n += len(v)
    return np.concatenate(V), np.concatenate(Q)


def build_studio():
    wood = lambda g, co: g.mix(g.ss(g.m('ADD', g.m('MULTIPLY', g.noise(g.vm('MULTIPLY', co, (1.4, 22, 4)), 1., 4, .6, .8), 1.), 0.), .3, .7), lin("#1c100a"), lin("#4a2c19"))
    m, g, p, v = mat_fade("dark_wood", wood, .55, spec=.2, height=lambda g, co: g.m('MULTIPLY', g.noise(g.vm('MULTIPLY', co, (2, 60, 4)), 1., 3), .0008)); finish_fade(m, g, p, v)
    V, Q = lathe([(0, 0), (.70, 0), (.735, -.006), (.75, -.022), (.75, -.07), (.765, -.085), (.80, -.095), (.80, -.14), (0, -.14)], 96)
    base = obj("base_disc", make_mesh("base_disc", V, Q), "00_armature", m)
    mr, g, p, v = mat_fade("black_metal", lambda g, co: (.012, .012, .013), .34, 1.); g.put(p.inputs["Base Color"], (.035, .035, .038)); finish_fade(mr, g, p, v)
    rod = lathe([(0, 1.60), (.020, 1.60), (.024, 1.595), (.024, .06), (.040, .05), (.062, .035), (.075, .012), (.075, 0), (0, 0)], 32)
    obj("rod", make_mesh("rod", *rod), "00_armature", mr)
    # thin aluminium wires that carry head and limbs, as in a real sculptor's armature
    parts = []; top = np.array([0, 0, 1.60])
    def wire(pts, r=.0075): parts.append(tube(catmull(pts, 40), r, 10))
    ny = np.linspace(PY(512), PY(352), 4); parts_neck = [top, (0, -.5, 1.72), (0, PY(545), PZ(232)), (0, ny[0], PZ(272)), (0, ny[3], PZ(316)), (0, PY(250), PZ(318))]; wire(parts_neck, .011)
    wire([top, (0, .5, 1.78), (0, PY(1165), S_top(PY(1165)) - .22), (0, PY(1272), S_top(PY(1272)) - .17), (0, 1.55, 1.33)], .010)
    for s in (1, -1):
        wire([top] + [tuple(arm_pos(FF, t, .04)[0] * [s, 1, 1]) for t in (.03, .2, .4, .6, .8)]); wire([top + [0, .25, .05]] + [tuple(arm_pos(RF, t, .04)[0] * [s, 1, 1]) for t in (.03, .3, .55, .78)])
    ma, g, p, v = mat_fade("alu_wire", lambda g, co: (.30, .30, .31), .38, 1.); finish_fade(ma, g, p, v)
    obj("wires", make_mesh("wires", *join_vq(parts)), "00_armature", ma)
    # floor: a soft pool of light that fades into the charcoal backdrop
    mf, g, p, v = mat_fade("floor", lambda g, co: g.mix(g.ss(g.noise(co, .9, 3), .3, .7), (.020, .020, .021), (.028, .028, .029)), .70, spec=.15)
    r = g.vm('LENGTH', g.n("ShaderNodeTexCoord").outputs["Object"]); a = g.m('MULTIPLY', g.ss(r, 2.2, 7.5, 1., 0.), g.ss(g.t.nodes["sea"].outputs[0], 0., .8, 1., 0.)); finish_fade(mf, g, p, a)
    bpy.ops.mesh.primitive_circle_add(vertices=96, radius=9, fill_type='NGON', location=(0, 0, -.14)); o = bpy.context.object; o.name = "floor"
    for c in list(o.users_collection): c.objects.unlink(o)
    col("00_armature").objects.link(o); o.data.materials.append(mf)
    for m_ in (m, mr, ma, mf): key_value(m_, "sea", *sea_curve())
    for o in col("00_armature").objects:
        o.hide_render = False; o.keyframe_insert("hide_render", frame=1); o.hide_render = True; o.keyframe_insert("hide_render", frame=int(SEA[1]) + 6)


def sea_curve():
    fr = np.linspace(SEA[0], SEA[1], 13); return np.r_[1, fr], np.r_[0, sstep(SEA[0], SEA[1], fr)]


def area(name, loc, tgt, size, power, color):
    l = bpy.data.lights.new(name, 'AREA'); l.shape = 'DISK'; l.size = size; l.energy = power; l.color = color; o = obj(name, l, "lights", loc=loc)
    o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o


def build_lights(cam):
    fr, se = sea_curve(); C = (0, -.3, 1.3)
    L = [(area("key_warm", (3.6, -4.8, 5.2), C, 2.2, 1150, (1., .85, .68)), 1150, 0), (area("rim_cool", (-4.2, 4.6, 4.2), C, 1.8, 820, (.50, .70, 1.)), 820, 120),
         (area("fill_soft", (-5.5, -5.0, 2.2), C, 4., 130, (.72, .80, 1.)), 130, 0), (area("kicker", (4.8, 3.6, 1.2), C, 2.5, 120, (1., .72, .50)), 120, 0)]
    L[1][0].data.specular_factor = .35
    for o, a, b in L: key(o.data, "energy", fr, a + (b - a) * se)
    s = bpy.data.lights.new("sea_sun", 'SUN'); s.color = (.82, .97, 1.); s.angle = .10; o = obj("sea_sun", s, "07_alive", loc=(0, 0, 8)); o.rotation_euler = (math.radians(-16), math.radians(14), 0); key(s, "energy", fr, 6.6 * se)
    h = bpy.data.lights.new("sea_cam_fill", 'AREA'); h.shape = 'DISK'; h.size = 5; h.color = (.86, .95, 1.); o = obj("sea_cam_fill", h, "07_alive", loc=(-1.8, 1.4, 0)); o.parent = cam; key(h, "energy", fr, 250 * se)


def build_world():
    w = bpy.data.worlds.new("world"); bpy.context.scene.world = w; w.use_nodes = True; g = NG(w.node_tree); sea = g.value("sea")
    tc = g.n("ShaderNodeTexCoord"); win = g.vm('SUBTRACT', tc.outputs["Window"], (.5, .56, 0)); r = g.vm('LENGTH', g.vm('MULTIPLY', win, (1., 1.1, 0)))
    st = g.mix(g.ss(r, .0, .72), (.060, .060, .064), (.012, .012, .0135)); dz = g.n("ShaderNodeSeparateXYZ", {0: tc.outputs["Generated"]}).outputs[2]
    wt = g.mix(g.ss(dz, -.50, .50), (.0004, .005, .024), (.010, .110, .195)); lp = g.n("ShaderNodeLightPath").outputs["Is Camera Ray"]
    amb = g.mix(sea, (.020, .021, .025), g.mix(g.ss(dz, -.6, .8), (.010, .050, .085), (.060, .25, .32)))
    b = g.n("ShaderNodeBackground", {"Color": g.mix(lp, amb, g.mix(sea, st, wt)), "Strength": 1.}); g.n("ShaderNodeOutputWorld", {"Surface": b.outputs[0]}); key_value(w, "sea", *sea_curve())


def mosa_color(g, co):
    nz = g.n("ShaderNodeSeparateXYZ", {0: g.n("ShaderNodeNewGeometry").outputs["Normal"]}).outputs[2]; x = g.n("ShaderNodeSeparateXYZ", {0: co}); y, z = x.outputs[1], x.outputs[2]
    back = g.mix(g.ss(g.noise(g.vm('MULTIPLY', co, (2, 3.2, 1.)), 1.6, 3), .42, .58), lin("#4d626a"), lin("#22323a")); c = g.mix(g.ss(g.m('ADD', nz, g.m('MULTIPLY', g.noise(co, 5, 2), .3)), -.45, .05), lin("#a9b8b4"), back)
    mouth = g.m('MULTIPLY', g.ss(g.m('ABSOLUTE', g.m('ADD', z, .035)), .022, .010), g.ss(y, -2.35, -2.5)); c = g.mix(mouth, c, (.004, .006, .008))
    eye = g.ss(g.vm('LENGTH', g.vm('SUBTRACT', g.n("ShaderNodeCombineXYZ", {1: y, 2: z}).outputs[0], (0, -2.52, .10))), .045, .035); return g.mix(eye, c, (.003, .003, .003))


# ---- sea ---------------------------------------------------------------------------------------
SUN_P = (-4.6, 6.2, 13.)       # behind the turtle as seen by the closing hero camera


def build_sea(rng, campos):
    C7 = "07_alive"; on = int(SEA[0]) - 1
    # water body: absorption + emission fog with light shafts radiating from the sun patch
    m = bpy.data.materials.new("sea_volume"); m.use_nodes = True; g = NG(m.node_tree); sea, tm = g.value("sea"), g.value("time"); P = g.n("ShaderNodeNewGeometry").outputs["Position"]
    x = g.n("ShaderNodeSeparateXYZ", {0: P}); z = x.outputs[2]; den = g.m('SUBTRACT', SUN_P[2], z)
    cx = g.n("ShaderNodeCombineXYZ", {0: g.m('DIVIDE', g.m('SUBTRACT', x.outputs[0], SUN_P[0]), den), 1: g.m('DIVIDE', g.m('SUBTRACT', x.outputs[1], SUN_P[1]), den), 2: g.m('MULTIPLY', tm, .06)}).outputs[0]
    ray = g.m('MULTIPLY', g.ss(g.noise(cx, 7.5, 2, .55), .50, .74), g.ss(g.noise(cx, 2.4, 1), .34, .62)); rr = g.vm('LENGTH', g.vm('MULTIPLY', cx, (1, 1, 0)))
    ray = g.m('MULTIPLY', ray, g.m('MULTIPLY', g.ss(z, -5., 6., .05, 1.), g.ss(rr, 1.5, .15)))
    fog = g.mix(g.ss(z, -5.5, 7.), (.0004, .006, .030), (.014, .150, .250)); sg = .034
    em = g.vm('ADD', g.vm('SCALE', fog, scale=sg), g.vm('SCALE', (.20, .62, .70), scale=g.m('MULTIPLY', ray, .150)))
    ab = g.n("ShaderNodeVolumeAbsorption", {"Color": (.0, .0, .0), "Density": g.m('MULTIPLY', sea, sg)}); e = g.n("ShaderNodeEmission", {"Color": em, "Strength": sea})
    ad = g.n("ShaderNodeAddShader", {0: ab.outputs[0], 1: e.outputs[0]}); g.n("ShaderNodeOutputMaterial", {"Volume": ad.outputs[0]}); key_value(m, "sea", *sea_curve()); key_value(m, "time", (1, NFRAMES), (0, NFRAMES / FPS))
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, -1.6)); o = bpy.context.object; o.name = "sea_volume"; o.scale = (64, 64, 16.6); [c.objects.unlink(o) for c in list(o.users_collection)]; col(C7).objects.link(o); o.data.materials.append(m)
    # surface seen from below
    m, g = new_mat("sea_surface"); sea, tm = g.value("sea"), g.value("time"); P = g.n("ShaderNodeNewGeometry").outputs["Position"]
    n = g.noise(g.vm('ADD', g.vm('MULTIPLY', P, (1., .55, 1.)), g.n("ShaderNodeCombineXYZ", {2: tm}).outputs[0]), .85, 5, .62, 1.6); n2 = g.noise(g.vm('MULTIPLY', P, (1, .6, 1)), 3.2, 3, .6, 1.)
    d = g.vm('LENGTH', g.vm('MULTIPLY', g.vm('SUBTRACT', P, SUN_P), (1, 1, 0))); glow = g.ss(d, 16., .5)
    rip = g.m('POWER', g.ss(g.m('ADD', g.m('MULTIPLY', n, .75), g.m('MULTIPLY', n2, .25)), .46, .66), 2.); c = g.mix(rip, (.008, .075, .13), (.50, .92, 1.))
    st = g.m('ADD', .55, g.m('MULTIPLY', g.m('POWER', glow, 2.), g.m('ADD', .5, g.m('MULTIPLY', rip, 5.5)))); e = g.n("ShaderNodeEmission", {"Color": c, "Strength": g.m('MULTIPLY', st, sea)})
    ms = g.n("ShaderNodeMixShader", {0: g.ss(sea, 0., 1.), 1: g.n("ShaderNodeBsdfTransparent").outputs[0], 2: e.outputs[0]}); g.n("ShaderNodeOutputMaterial", {"Surface": ms.outputs[0]}); m.surface_render_method = 'DITHERED'
    key_value(m, "sea", *sea_curve()); key_value(m, "time", (1, NFRAMES), (0, NFRAMES / FPS * .8))
    bpy.ops.mesh.primitive_plane_add(size=62, location=(0, 0, 6.6)); o = bpy.context.object; o.name = "sea_surface"; [c.objects.unlink(o) for c in list(o.users_collection)]; col(C7).objects.link(o); o.data.materials.append(m); o.visible_shadow = False
    # drifting particles (one mesh of tiny octahedra)
    N = 2200; c = rng.uniform((-9, -11, -4), (9, 14, 6.2), (N, 3)); r = np.minimum(rng.gamma(2., .0020, N) + .002, .011)
    near = np.full(N, 99.)
    for f in range(on, NFRAMES, 5): u_ = (f - on) / (NFRAMES - on); near = np.minimum(near, np.linalg.norm(c + [.15 * u_, -1.2 + 3.8 * u_, .1 - .25 * u_] - campos[f], axis=1))
    c, r = c[near > 2.4], r[near > 2.4]; N = len(c)                                         # nothing may float right in front of the lens
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.); oct_ = np.array([v.co[:] for v in bm.verts]); ff = np.array([[v.index for v in f.verts] for f in bm.faces]); bm.free(); nv = len(oct_)
    V = (c[:, None] + oct_[None] * r[:, None, None]).reshape(-1, 3); T = (ff[None] + nv * np.arange(N)[:, None, None]).reshape(-1, 3)
    mp = mat_simple("plankton", lambda g, co: (.55, .85, .9), .6, .22); o = obj("particles", make_mesh("particles", V, T), C7, mp); key(o, "location", (on, NFRAMES), ((0, -1.2, .1), (.15, 2.6, -.15))); set_interp(o, 'LINEAR')
    # ammonites
    def ammonite():
        a = np.linspace(0, 2 * np.pi * 3.1, 190); rad = .022 * np.exp(.168 * a); tr = rad * .46; P_ = np.c_[np.zeros_like(a), -rad * np.cos(a), rad * np.sin(a)]; rib = 1 + .10 * np.abs(np.sin(a * 7.5)); V, Q = tube(P_, tr * rib, 18, (1., 0, 0)); V[:, 0] *= .85
        parts = [(V, Q)]; e = P_[-1]; tdir = unit(P_[-1] - P_[-3]); nn = unit(np.cross(tdir, [1, 0, 0])); R0 = tr[-1]
        hd = catmull([e - tdir * .02, e + tdir * .05, e + tdir * .11, e + tdir * .15], 14); parts.append(tube(hd, R0 * np.array([.8 + .12 * math.sin(i / 13 * 3) - .35 * (i / 13) ** 2 for i in range(14)]), 16)); h = len(V)
        for k in range(10):
            ph = 2 * np.pi * k / 10; off = (np.array([1, 0, 0]) * math.cos(ph) + nn * math.sin(ph)) * R0 * .42; l = .20 + .05 * math.sin(k * 2.1)
            parts.append(tube(catmull([hd[-3] + off, hd[-1] + off * 1.2 + tdir * l * .35, hd[-1] + off * 1.7 + tdir * l * .7 + nn * .03 * math.sin(k), hd[-1] + off * 1.9 + tdir * l + nn * .05 * math.cos(k * 1.7)], 12), np.linspace(.0085, .002, 12), 6))
        V, Q = join_vq(parts); me = make_mesh("ammonite", V, Q); at = me.attributes.new("soft", 'FLOAT', 'POINT'); at.data.foreach_set("value", (np.arange(len(V)) >= h).astype(np.float32)); return me
    me = ammonite(); ma, g = new_mat("ammonite"); co = g.n("ShaderNodeTexCoord").outputs["Object"]; sf = g.attr("soft").outputs["Fac"]; sx = g.n("ShaderNodeSeparateXYZ", {0: co}); ang = g.m('ARCTAN2', sx.outputs[2], sx.outputs[1])
    band = g.ss(g.m('SINE', g.m('ADD', g.m('MULTIPLY', ang, 15.), g.m('MULTIPLY', g.noise(co, 9), 5.))), -.2, .6); c = g.mix(sf, g.mix(band, lin("#7a4a2c"), lin("#dcc7a0")), lin("#c58b78"))
    p = clay_bsdf(g, c, clay_height(g, co, .25, 0), .5, .15); g.n("ShaderNodeOutputMaterial", {"Surface": p.outputs[0]}); me.materials.append(ma)
    hero = np.array([math.sin(math.radians(40)), -math.cos(math.radians(40))]); right = np.array([math.cos(math.radians(40)), math.sin(math.radians(40))])
    def at(side, depth, z): q = right * side - hero * depth; return np.array([q[0], q[1], z])     # placed in the frame of the hero camera
    amm = [(at(-2.0, 1.6, 3.55), .85, -28), (at(2.25, 2.4, 3.45), .95, 108), (at(-4.4, 10.6, 3.9), 1.35, -62), (at(2.7, -.6, 4.5), .55, 120), (at(5.6, 10.2, -.2), 1.5, 125)]
    for k, (q, s, yaw) in enumerate(amm):
        o = obj(f"ammonite_{k+1}", me, C7); o.scale = (s * .62,) * 3; fr = np.arange(on, NFRAMES + 1, 15)
        for f in fr: t = f / FPS; o.location = q + np.array([.10 * math.sin(t * .5 + k), .12 * math.sin(t * .4 + 2 * k), .10 * math.sin(t * .9 + k)]); o.rotation_euler = (-1.35 + .15 * math.sin(t * .7 + k), .1 * math.sin(t * .6 + k), math.radians(yaw) + .12 * math.sin(t * .35 + k)); o.keyframe_insert("location", frame=f); o.keyframe_insert("rotation_euler", frame=f)
    # small fish, swimming along -Y, body wave via two shape keys
    def fish():
        s = np.linspace(0, 1, 26); h = .055 * np.sin(np.pi * np.clip(s * 1.04 + .03, 0, 1)) ** .75 * (1 - .35 * s) + .003; P_ = np.c_[np.zeros(26), -.20 + .34 * s, np.zeros(26)]; V, Q = tube(P_, h, 14); V[:, 0] *= .42; parts = [(V, Q)]
        def fin(pts): p = np.array(pts, float); v = np.concatenate([p + [.002, 0, 0], p - [.002, 0, 0]]); return v, np.array([[0, 1, 2, 3], [7, 6, 5, 4]])
        parts += [fin([(0, .13, 0), (0, .215, .075), (0, .185, .0), (0, .185, 0)]), fin([(0, .13, 0), (0, .185, 0), (0, .185, 0), (0, .215, -.075)]), fin([(0, -.05, .05), (0, .02, .085), (0, .05, .035), (0, .0, .04)]), fin([(0, .0, -.04), (0, .05, -.035), (0, .04, -.07), (0, .02, -.06)])]
        return join_vq(parts)
    V, Q = fish(); mf, g = new_mat("fish"); co = g.n("ShaderNodeTexCoord").outputs["Object"]; sx = g.n("ShaderNodeSeparateXYZ", {0: co}); c = g.mix(g.ss(sx.outputs[2], -.02, .03), lin("#c9d2cc"), lin("#4d6b70")); c = g.mix(g.m('MULTIPLY', g.ss(g.noise(g.vm('MULTIPLY', co, (1, 40, 8)), 1., 2), .5, .6), .4), c, lin("#26383c"))
    p = g.n("ShaderNodeBsdfPrincipled", {"Base Color": c, "Roughness": .35, "Specular IOR Level": .6}); g.n("ShaderNodeOutputMaterial", {"Surface": p.outputs[0]})
    protos = []
    for k in range(3):
        me = make_mesh(f"fish_{k}", V, Q); me.materials.append(mf); protos.append(me)
    schools = [(at(-3.4, 3.4, .95), 9, 1.), (at(2.5, 4.2, 2.8), 8, .8), (at(-2.2, -.6, -.75), 4, 1.6), (at(3.6, 4.6, -.6), 6, 1.), (np.array([3.5, 1.5, 1.2]), 7, .9), (np.array([-3.2, -3.6, 2.4]), 6, .9), (np.array([.5, 5., 3.6]), 8, 1.)]
    k = 0
    for c0, n, s in schools:
        for i in range(n):
            q = c0 + rng.normal(0, 1, 3) * [.55, .5, .24]; o = obj(f"fish_{k+1}", protos[k % 3], C7); sc = s * rng.uniform(.75, 1.15); o.scale = (sc,) * 3; ph = rng.uniform(0, 6); sp = rng.uniform(.05, .16)
            for f in range(on, NFRAMES + 1, 4):
                t = f / FPS; o.location = q + np.array([.05 * math.sin(t * .8 + ph), -sp * (t - 29), .05 * math.sin(t * 1.1 + ph)]); o.rotation_euler = (.04 * math.sin(t + ph), 0, .20 * math.sin(t * 9 + ph) + .1 * math.sin(t * .5 + ph)); o.keyframe_insert("location", frame=f); o.keyframe_insert("rotation_euler", frame=f)
            k += 1
    # mosasaur, a faint shape far below
    s = np.linspace(0, 1, 70); w = np.interp(s, [0, .05, .12, .16, .30, .45, .62, .8, 1.], [.06, .15, .25, .24, .52, .50, .30, .15, .04]); P_ = np.c_[.35 * np.sin(s * 5.2) * s, -3.4 + 7.2 * s, .12 * np.sin(s * 4)]; V, Q = tube(P_, w, 20); V[:, 2] = P_[np.repeat(np.arange(70), 20), 2] + (V[:, 2] - P_[np.repeat(np.arange(70), 20), 2]) * .85; parts = [(V, Q)]
    for yy, l, zz in ((-1.35, .95, -.15), (1.0, .62, -.12)):
        for sd in (1, -1): L = Limb([[sd * .3, yy, zz, .16, .16, .05], [sd * (.3 + l * .5), yy + .28, zz - .2, .17, .17, .035], [sd * (.3 + l), yy + .75, zz - .34, .04, .04, .015]], [[0, 1, 0]] * 3, 16); v, q = tube(L.C, .16 * np.sin(np.linspace(.5, 3.0, 16)) + .01, 12); v = L.C[np.repeat(np.arange(16), 12)] + (v - L.C[np.repeat(np.arange(16), 12)]) * [.9, 1., .28]; parts.append((v, q))
    tl = P_[-1]
    for pts, rr in (([[0, -.45, 0], [0, .10, .20], [0, .50, .50], [0, .78, .74]], .15), ([[0, -.45, 0], [0, .12, -.22], [0, .48, -.60], [0, .70, -.95]], .17)):      # two tail-fin lobes
        c_ = catmull([tl + q_ for q_ in pts], 18); v, q = tube(c_, rr * np.sin(np.linspace(.35, 3.05, 18)) + .012, 12, (1., 0, 0)); m_ = c_[np.repeat(np.arange(18), 12)]; parts.append((m_ + (v - m_) * [.18, 1, 1], q))
    mm = mat_simple("mosasaur", lambda g, co: mosa_color(g, co), .5, .05, .4); o = obj("mosasaur", make_mesh("mosasaur", *join_vq(parts)), C7, mm); o.scale = (.92,) * 3
    q = at(.7, 6.5, -2.75); yaw = math.radians(-58)
    for f, u in ((on, 0.), (NFRAMES, 1.)): d_ = np.array([math.sin(yaw) * 1., -math.cos(yaw), 0]); o.location = q + d_ * (u - .9) * 3.; o.rotation_euler = (0, 0, yaw); o.keyframe_insert("location", frame=f); o.keyframe_insert("rotation_euler", frame=f)
    set_interp(o, 'LINEAR')
    for o in col(C7).objects:
        if o.type != 'MESH': continue
        late = not o.name.startswith("sea_"); a_ = SEA[0] + (SEA[1] - SEA[0]) * (.42 + (.22 * rng.random() if o.name.startswith("fish") else 0)); f0 = int(a_) if late else on      # creatures arrive once the water is there
        o.hide_render = True; o.keyframe_insert("hide_render", frame=1); o.hide_render = False; o.keyframe_insert("hide_render", frame=f0)
        if late and o.name != "particles":
            for k_, v_ in ((0, .02), (6, .55), (12, .94), (18, 1.)): o.delta_scale = (v_,) * 3; o.keyframe_insert("delta_scale", frame=f0 + k_)


# ---- rig and swim --------------------------------------------------------------------------------
def build_rig():
    a = bpy.data.armatures.new("swim_rig"); o = obj("swim_rig", a, "rig"); bpy.context.view_layer.objects.active = o; bpy.ops.object.mode_set(mode='EDIT'); E = a.edit_bones
    def b(n, h, t, par=None): e = E.new(n); e.head = h; e.tail = t; e.parent = E[par] if par else None
    b("root", (0, 0, 1.6), (0, .6, 1.6)); nk = (0, PY(485), PZ(315)); hd = (0, PY(352), PZ(318)); b("neck", nk, hd, "root"); b("head", hd, (0, PY(100), PZ(330)), "neck")
    for s, n in ((1, "L"), (-1, "R")):
        p = lambda L, t: Vector(arm_pos(L, t, 0)[0] * [s, 1, 1])
        b("ff1." + n, p(FF, .08), p(FF, .38), "root"); b("ff2." + n, p(FF, .38), p(FF, .68), "ff1." + n); b("ff3." + n, p(FF, .68), p(FF, 1.), "ff2." + n); b("rf1." + n, p(RF, .08), p(RF, .55), "root"); b("rf2." + n, p(RF, .55), p(RF, 1.), "rf1." + n)
    b("tail", (0, 1.38, 1.37), tuple(TAIL_B), "root"); bpy.ops.object.mode_set(mode='OBJECT'); rest = {p.name: p.bone.matrix_local.to_quaternion() for p in o.pose.bones}
    for p in o.pose.bones: p.rotation_mode = 'QUATERNION'
    X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1)); D = math.radians; s0 = int(F(19.4)); pb = o.pose.bones
    def rot(n, *ar):
        q = Quaternion()
        for ax, an in ar: q = Quaternion(ax, an) @ q
        pb[n].rotation_quaternion = rest[n].inverted() @ q @ rest[n]; pb[n].keyframe_insert("rotation_quaternion", frame=f)
    for f in [1, s0] + list(range(s0 + 3, NFRAMES + 1, 3)):
        A = float(sstep(s0, s0 + 45, f)); ph = 2 * math.pi * (f - 615) / 90.; S_, C_ = math.sin, math.cos
        for s, n in ((1, "L"), (-1, "R")):
            ax = unit(FF.C[-1] - FF.C[0]) * [s, 1, 1]; ax = Vector(ax)
            rot("ff1." + n, (ax, s * A * D(13) * C_(ph)), (Y, -s * A * D(13 + 23 * S_(ph))), (Z, s * A * D(4 + 11 * C_(ph))))
            rot("ff2." + n, (ax, s * A * D(7) * C_(ph - .4)), (Y, -s * A * D(2 + 13 * S_(ph - .75)))); rot("ff3." + n, (Y, -s * A * D(2 + 15 * S_(ph - 1.35))))
            rot("rf1." + n, (Y, -s * A * D(7 * S_(ph * .5 + (0 if s > 0 else math.pi)))), (Z, -s * A * D(5 * S_(ph + .6)))); rot("rf2." + n, (X, A * D(9 * S_(ph - .8))))
        rot("neck", (X, A * D(2.5 * S_(ph + .9))), (Z, A * D(3.5 * S_(ph * .37)))); rot("head", (X, A * D(-3. * S_(ph + .5))), (Z, A * D(4.5 * S_(ph * .37 - .5)))); rot("tail", (Z, A * D(7 * S_(ph * .5))), (X, A * D(4 * S_(ph))))
        rot("root", (X, A * D(1.8 * C_(ph)))); r = pb["root"]; v = Vector((0, -.10 * float(sstep(F(28), F(30), f)) * 3 + .03 * A * C_(ph), -.055 * A * S_(ph - .3))); r.location = rest["root"].inverted() @ v; r.keyframe_insert("location", frame=f)
    return o


# ---- camera --------------------------------------------------------------------------------------
def gauss(a, s):
    r = int(s * 3); k = np.exp(-.5 * (np.arange(-r, r + 1) / s) ** 2); k /= k.sum(); return np.convolve(np.pad(a, r, mode='edge'), k, 'valid')


def camera_path(hull):
    t = np.arange(NFRAMES) / FPS
    k = lambda T, V: pchip(T, V, 6000)(t)
    az = k([0, 1, 7, 10.5, 13, 14.6, 16.5, 18., 19.2, 21], [-40, -38.6, 0, 30, 60, 44, 25, 44, 45, 40]); lin_ = 40 + 360 * (t - 21) / 7; az = np.where(t > 21, np.minimum(lin_, 400), az)
    el = k([0, 1, 7, 10.5, 13, 14.4, 16.5, 17.7, 19, 21, 28, 29.1, 30], [15, 15, 13, 12, 10, 8, 4, 17, 14, 8, 20, 4.5, 4])
    fh, ff = np.array([.06, PY(205), PZ(318)]), arm_pos(FF, .52, 0)[0]; mid = np.array([0, -.42, 1.22]); sea_c = np.array([0, -.40, 1.42]); hero = np.array([.12, -.52, 1.60])
    tg = np.stack([k([0, 11.6, 13, 14.4, 16.5, 17.7, 19.4, 21, 28, 29.3, 30], [mid[i], mid[i], mid[i] * .75 + fh[i] * .25, fh[i], fh[i], ff[i], mid[i], sea_c[i], sea_c[i], hero[i], hero[i]]) for i in range(3)], 1)
    ext = []
    for a in np.radians(az): p = hull[:, 0] * math.cos(a) + hull[:, 1] * math.sin(a); ext.append(p.max() - p.min())
    ext = np.array(ext); W = .62 * ext / .70 + .38 * 6.1; W = gauss(W, 12); w2 = k([0, 11.8, 14.4, 16.5, 17.7, 19.15, 30], [0, 0, 1, 1, 1, 0, 0]); close = k([0, 13, 14.4, 16.5, 17.7, 30], [1.75, 1.75, 1.30, 1.08, 2.3, 2.3]); W = np.exp(np.log(W) * (1 - w2) + np.log(close) * w2)
    W *= k([0, 28, 30], [1, 1, .93]); lens = 50 + 35 * k([0, 11.8, 14.2, 16.5, 18.6, 30], [0, 0, 1, 1, 0, 0])
    s = 4.; az, el, W, lens = (gauss(q, s) for q in (az, el, W, lens)); tg = np.stack([gauss(tg[:, i], s) for i in range(3)], 1); D = W * lens / 36.
    a, e = np.radians(az), np.radians(el); d = np.stack([np.sin(a) * np.cos(e), -np.cos(a) * np.cos(e), np.sin(e)], 1)
    fs = 8 - 4.6 * k([0, 12.5, 14.2, 16.6, 18.8, 30], [0, 0, 1, 1, 0, 0]); return dict(pos=tg + d * D[:, None], dir=d, tgt=tg, lens=lens, D=D, az=az, el=el, fstop=fs, w2=w2)


def build_camera(hull):
    c = bpy.data.cameras.new("film_cam"); c.sensor_fit = 'HORIZONTAL'; c.sensor_width = 36; o = obj("film_cam", c, "camera"); o.rotation_mode = 'QUATERNION'; bpy.context.scene.camera = o; p = camera_path(hull); prev = None
    c.dof.use_dof = True; c.clip_start = .05; c.clip_end = 120
    fe = bpy.data.objects["FOCUS_head"].location
    for i in range(NFRAMES):
        f = i + 1; q = Vector(-p['dir'][i]).to_track_quat('-Z', 'Y')
        if prev and prev.dot(q) < 0: q.negate()
        prev = q; o.location = p['pos'][i]; o.rotation_quaternion = q; c.lens = p['lens'][i]; fd = p['D'][i]
        if p['w2'][i] > 0 and i < 17.2 * FPS: near = (Vector(p['pos'][i]) - Vector(fe)).dot(Vector(p['dir'][i])); fd = fd + (near - fd) * p['w2'][i]
        c.dof.focus_distance = fd; c.dof.aperture_fstop = p['fstop'][i]
        o.keyframe_insert("location", frame=f); o.keyframe_insert("rotation_quaternion", frame=f); c.keyframe_insert("lens", frame=f); c.keyframe_insert("dof.focus_distance", frame=f); c.keyframe_insert("dof.aperture_fstop", frame=f)
    set_interp(o, 'LINEAR'); set_interp(c, 'LINEAR'); return o


def set_groups(o, W, n, levels=1500):
    for k, w in W.items():
        w = np.broadcast_to(w, (n,)); q = np.round(w * levels).astype(int)
        if q.max() == 0: continue
        g = o.vertex_groups.new(name=k); od = np.argsort(q, kind='stable'); qs = q[od]; cut = np.where(np.diff(qs))[0] + 1
        for ix in np.split(od, cut):
            v = q[ix[0]]
            if v > 0: g.add(ix.tolist(), v / levels, 'REPLACE')


def setup_render(sc, samples=32):
    sc.render.engine = 'BLENDER_EEVEE'; sc.render.resolution_x, sc.render.resolution_y = RX, RY; sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NFRAMES; sc.render.resolution_percentage = 100
    e = sc.eevee; e.taa_render_samples = samples; e.volumetric_tile_size = '8'; e.volumetric_samples = 72; e.volumetric_start = .5; e.volumetric_end = 45; e.use_volumetric_shadows = False
    e.use_raytracing = False; e.shadow_ray_count = 2; e.shadow_step_count = 6; sc.render.film_transparent = False; sc.view_settings.view_transform = 'AgX'
    try: sc.view_settings.look = 'AgX - Medium High Contrast'
    except Exception as ex: log("look", ex)
    sc.view_settings.exposure = 0.; sc.render.use_persistent_data = True


def cached(name, fn, reuse):
    import pickle; p = os.path.join(CACHE, name + '.pkl')
    if reuse and os.path.exists(p): return pickle.load(open(p, 'rb'))
    r = fn(); pickle.dump(r, open(p, 'wb'), 4); return r                                       # full builds always sculpt again


def step_remodel(): step_model(True)      # rebuild scene and materials, keep the sculpted geometry


def step_model(reuse=False):
    t00 = time.time(); bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; set_claws(); rng = np.random.default_rng(9)
    for n in ("00_armature", "01_bones", "02_blobs", "03_forms", "04_detail", "05_fine_detail", "06_paint", "07_alive", "lights", "camera", "rig"): col(n)
    for n, l in (("FOCUS_head", (.13, PY(150), PZ(320))), ("FOCUS_flipper", arm_pos(FF, .52, 0)[0])): o = obj(n, None, "camera", loc=l); o.empty_display_size = .15
    info = {}; rig = build_rig()
    # 01 bones
    t = time.time(); mb = mat_clay("ivory_clay", lin("#e9dcbc"), lin("#d3c19a"), lin("#8d7650"), (.06, .035, .02), True); bones = cached('bones', step_bones_geometry, reuse); nb = len(bones)
    key_value(mb, "xglow", (1, XRAY[0] - XR, XRAY[0], XRAY[1], XRAY[1] + XR), (0, 0, 1, 1, 0))
    for i, b in enumerate(bones):
        c = (b['V'].min(0) + b['V'].max(0)) / 2; me = make_mesh(b['name'], b['V'] - c, b['Q']); o = obj(b['name'], me, "01_bones", mb, c); o["stage"] = 1; o["order"] = i; o["strokes"] = b['strokes']
        w = {k: float(v[0]) for k, v in rig_weights(b['V'].mean(0)[None]).items()}; s = sum(w.values()); set_groups(o, {k: v / s for k, v in w.items()}, len(b['V'])); md = o.modifiers.new("swim", 'ARMATURE'); md.object = rig
        f0 = int(round(bone_start(i, nb)))
        for f, v in ((f0, .02), (f0 + 3, 1.16), (f0 + 5, .93), (f0 + 7, 1.03), (f0 + 9, 1.)):
            sq = (1 + (v - 1) * 1.4) if v != .02 else v; o.scale = (v, v, sq); o.keyframe_insert("scale", frame=f)
        for f, v in ((1, True), (f0, False), (int(F(13.)) - 3, True), (int(XRAY[0]) - XR - 1, False), (int(XRAY[1]) + XR + 1, True)): o.hide_render = v; o.keyframe_insert("hide_render", frame=f)
    info['bones'] = nb; info['bone_verts'] = [len(b['V']) for b in bones]; info['bone_strokes'] = [b['strokes'] for b in bones]; TIMES['01_bones'] = time.time() - t
    # 02 blobs
    t = time.time(); mt = mat_clay("terracotta_clay", lin("#a35a41"), lin("#84422f"), lin("#45201a"), (.045, .018, .012)); blobs = blob_specs(); nk = len(blobs); bs, bv = [], []
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5, radius=1); u = bpy.context.object; U = np.empty(len(u.data.vertices) * 3, np.float32); u.data.vertices.foreach_get("co", U); U = U.reshape(-1, 3).astype(float); T = np.empty(len(u.data.polygons) * 3, np.int32); u.data.polygons.foreach_get("vertices", T); T = T.reshape(-1, 3); bpy.data.objects.remove(u)
    def bkey(b): return ((0 if b['c'][1] < -1.5 else 1 if abs(b['c'][0]) < 1.0 and 'flipper' not in b['name'] and 'hind' not in b['name'] else 2 if 'flipper' in b['name'] else 3), b['c'][1] if abs(b['c'][0]) < .9 else abs(b['c'][0]) * 1.)
    blobs.sort(key=bkey)
    for i, b in enumerate(blobs):
        V = U * b['rad']; V = V @ np.asarray(b['R']) if b['R'] is not None else V; n_ = len(V); r = b['rad'].mean(); c = 0; N = U / b['rad']; N = N if b['R'] is None else N @ np.asarray(b['R']); N /= np.linalg.norm(N, axis=1, keepdims=True); kd = KDTree(n_); [kd.insert(v, j) for j, v in enumerate(V)]; kd.balance(); D = np.zeros(n_)
        for j in rng.integers(0, n_, 46):
            h = kd.find_range(V[j], r * rng.uniform(.28, .5))
            ix = np.array([x[1] for x in h]); d = np.array([x[2] for x in h]); d = d / max(d.max(), 1e-6); D[ix] += r * rng.choice([-.035, -.025, .02]) * (1 - d * d) ** 2; c += 1
        V = V + N * np.clip(D, -.06 * r, .04 * r)[:, None]; T_ = T if np.linalg.det(np.asarray(b['R']) if b['R'] is not None else np.eye(3)) > 0 else T
        Vw = V + b['c']
        for _ in range(4):
            fs_, G_ = sdf_grad(Vw); bad = fs_ > -.006; Vw = Vw - np.where(bad, np.minimum((fs_ + .008) / np.maximum((G_ * G_).sum(1), .2), .06), 0)[:, None] * G_
        V = Vw - b['c']
        me = make_mesh("blob_" + b['name'], V, T_); o = obj("blob_" + b['name'], me, "02_blobs", mt, b['c']); o["stage"] = 2; o["order"] = i; o["strokes"] = c; bs.append(c); bv.append(n_)
        f0 = int(round(blob_start(i, nk))); L = f0 + BLOB_FALL
        for f, z, sx, sz in ((f0, .85, .92, 1.14), (L, 0, 1.04, .95), (L + 2, 0, 1.15, .74), (L + 4, 0, .95, 1.08), (L + 6, 0, 1.02, .98), (L + 8, 0, 1, 1)):
            o.location = b['c'] + np.array([0, 0, z]); o.scale = (sx, sx, sz); o.keyframe_insert("location", frame=f); o.keyframe_insert("scale", frame=f)
        for fc in fcurves(o):
            if fc.data_path == "location":
                for kp in fc.keyframe_points: kp.interpolation = 'QUAD' if kp.co[0] < L else 'LINEAR'; kp.easing = 'EASE_IN'
        for f, v in ((1, True), (f0, False), (int(F(13.)) - 3, True)): o.hide_render = v; o.keyframe_insert("hide_render", frame=f)
    info['blobs'] = nk; info['blob_strokes'] = bs; info['blob_verts'] = bv; TIMES['02_blobs'] = time.time() - t
    # 03-06 body
    t = time.time(); B = cached('body', lambda: step_body_geometry(blobs), reuse); P3 = B['P3'].astype(float); n = len(P3); me = bpy.data.meshes.new("archelon"); me.vertices.add(n); me.vertices.foreach_set("co", B['P3'].ravel()); me.loops.add(len(B['L'])); me.loops.foreach_set("vertex_index", B['L'].astype(np.int32)); me.polygons.add(len(B['S'])); me.polygons.foreach_set("loop_start", np.r_[0, np.cumsum(B['S'])[:-1]].astype(np.int32)); me.polygons.foreach_set("use_smooth", np.ones(len(B['S']), bool)); me.update(calc_edges=True)
    final = P3 + B['K4'][-1] + B['K5'][-1]; A = B['attrs']
    def at(name, ty, data, field="value"): a = me.attributes.new(name, ty, 'POINT'); a.data.foreach_set(field, np.asarray(data, np.float32).ravel())
    at("rest", 'FLOAT_VECTOR', final, "vector"); at("cavity", 'FLOAT', A['cavity']); at("eye", 'FLOAT', A['eye']); f1_, f2_ = skin_fields(final); at("field_1", 'FLOAT_COLOR', f1_, "color"); at("field_2", 'FLOAT_COLOR', f2_, "color")
    for i, c in enumerate(paint_layers(final, A)): at(f"paint_{i+1}", 'FLOAT_COLOR', c, "color")
    body = obj("archelon", me, "03_forms"); ms = mat_skin(); mg = mat_skin(True); me.materials.append(ms); [col(c).objects.link(body) for c in ("04_detail", "05_fine_detail", "06_paint")]
    body.shape_key_add(name="03_forms", from_mix=False); sk = me.shape_keys
    def add_key(name, delta): k = body.shape_key_add(name=name, from_mix=False); k.data.foreach_set("co", (B['P3'] + delta).astype(np.float32).ravel()); k.value = 0.; k.slider_max = 1.; return k
    k0 = add_key("02_closing_skin", B['seed']); K4 = B['K4']; K5 = B['K5']; s4, s5 = [], []
    for i, d in enumerate(K4): s4.append(add_key(f"04_detail.{i+1:02d}", d - (K4[i - 1] if i else 0)))
    for i, d in enumerate(K5): s5.append(add_key(f"05_fine_detail.{i+1:02d}", d - (K5[i - 1] if i else 0)))
    k4 = add_key("04_detail", K4[-1]); k5 = add_key("05_fine_detail", K5[-1])
    def kk(k, f, v): k.value = v; k.keyframe_insert("value", frame=f)
    for f in np.arange(GROW[0], GROW[1] + 4, 4): kk(k0, f, 1 - float(sstep(.25, 1., ramp(f, GROW[0], GROW[1]))))
    for ks, rg, full in ((s4, K4F, k4), (s5, K5F, k5)):
        e = int(round(rg[1])); kk(full, 1, 0.); kk(full, e, 0.); kk(full, e + 1, 1.)
        for c, k in enumerate(ks):
            for f in range(int(rg[0]), e + 1): kk(k, f, key_val(f, rg, c, len(ks)))
            kk(k, e + 1, 0.)
    set_interp(sk, 'LINEAR'); set_groups(body, B['W'], n); md = body.modifiers.new("swim", 'ARMATURE'); md.object = rig
    # same mesh data shown through a second object whose material can be transparent (growth front, X-ray)
    glass = bpy.data.objects.new("archelon_glass", me); col("03_forms").objects.link(glass); glass.material_slots[0].link = 'OBJECT'; glass.material_slots[0].material = mg
    md = glass.modifiers.new("swim", 'ARMATURE'); md.object = rig
    key_value(mg, "grow", (1, GROW[0], GROW[1]), (0, 0, 1)); key_value(mg, "xray", (1, XRAY[0] - XR, XRAY[0], XRAY[1], XRAY[1] + XR), (0, 0, 1, 1, 0))
    for m_ in (ms, mg): key_value(m_, "paint", (1, PNT[0], PNT[1]), (0, 0, 6)); key_value(m_, "sea", *sea_curve()); key_value(m_, "time", (1, NFRAMES), (0, NFRAMES / FPS * .55))
    g0, g1, x0, x1 = int(GROW[0]), int(GROW[1]) + 1, int(XRAY[0]) - XR, int(XRAY[1]) + XR + 1
    for o_, sched in ((body, ((1, True), (g1, False), (x0, True), (x1, False))), (glass, ((1, True), (g0, False), (g1, True), (x0, False), (x1, True)))):
        for f, v in sched: o_.hide_render = v; o_.keyframe_insert("hide_render", frame=f)
    for f, v in ((1, False), (int(GROW[1]) - 8, True), (x0 + 3, False), (x1 - 3, True)): glass.visible_shadow = v; glass.keyframe_insert("visible_shadow", frame=f)
    info.update(body_verts=n, n4=B['n4'], n5=B['n5'], strokes=B['strokes'], extent=[float(final[:, i].max() - final[:, i].min()) for i in range(3)], beak_tail=float(final[np.abs(final[:, 0]) < .1, 1].max() - final[:, 1].min()))
    TIMES.update(B['times']); TIMES['03-06_mesh_keys_materials'] = time.time() - t - (0 if reuse else sum(B['times'].values())); t = time.time()
    build_studio(); hull = final[::97]; cam = build_camera(hull); build_lights(cam); build_world(); build_sea(rng, camera_path(hull)['pos']); setup_render(sc); sc.frame_set(1)
    TIMES['studio_sea_camera'] = time.time() - t; info['times'] = {k: round(v, 1) for k, v in TIMES.items()}; info['model_seconds'] = round(time.time() - t00, 1)
    json.dump(info, open(os.path.join(CACHE, "info.json"), "w"), indent=1); bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True); log("model saved", info['model_seconds'], "s", info['times'], "extent", info['extent'], "beak-tail", info['beak_tail'])


# =====================================================================================
# 10. ACCURACY, EVENTS, STILLS, FILM
# =====================================================================================
def info(): return json.load(open(os.path.join(CACHE, "info.json")))


class Silhouette:
    """orthographic EEVEE alpha renders of the turtle only, from the four reference directions"""
    def __init__(s, res=560):
        sc = bpy.context.scene; s.sc = sc; s.M = {v: crop_norm(m) for v, m in reference_masks().items()}; s.state = [(o, o.hide_render) for o in bpy.data.objects]
        c = bpy.data.cameras.new("sil"); c.type = 'ORTHO'; c.ortho_scale = 5.5; s.cam = bpy.data.objects.new("sil", c); sc.collection.objects.link(s.cam); sc.camera = s.cam
        sc.render.resolution_x = sc.render.resolution_y = res; sc.render.film_transparent = True; sc.eevee.taa_render_samples = 1; sc.eevee.volumetric_samples = 1; sc.view_settings.view_transform = 'Standard'
        for n in ("00_armature", "07_alive", "lights"):
            for lc in bpy.context.view_layer.layer_collection.children:
                if lc.name == n: lc.exclude = True
        sc.world = None; sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'RGBA'; s.tmp = os.path.join(CACHE, "sil.png")
    def mask(s, v):
        d = {"front": (0, -1), "left": (1, 0), "back": (0, 1), "right": (-1, 0)}[v]; d = Vector((d[0], d[1], 0)); s.cam.location = Vector((0, 0, 1.2)) + d * 10; s.cam.rotation_euler = (-d).to_track_quat('-Z', 'Z' if False else 'Y').to_euler()
        s.sc.render.filepath = s.tmp; bpy.ops.render.render(write_still=True); return load_img(s.tmp)[..., 3] > .5
    def measure(s, frame, save=None):
        bl = sorted((o for o in bpy.data.objects if o.name.startswith("blob_")), key=lambda o: o["order"])
        for i, o in enumerate(bl): o.delta_location.z = 0 if int(round(blob_start(i, len(bl)))) + BLOB_FALL <= frame else 500      # clay still in the air is not the turtle yet
        s.sc.frame_set(frame); r, tiles = {}, []
        for v in VIEWS:
            a, b = s.M[v], crop_norm(s.mask(v)); r[v] = iou(a, b)
            if save: t = np.full(a.shape + (3,), .06); t[a & b] = (.78, .77, .72); t[a & ~b] = (.90, .28, .16); t[b & ~a] = (.18, .52, .95); tiles.append(t[60:-60])
        if save: save_png(save, np.concatenate([np.concatenate(tiles[:2], 1), np.concatenate(tiles[2:], 1)], 0))
        return r


PASS_FRAME = {"01_bones": int(F(7.)) - 1, "02_blobs": int(F(10.5)), "03_forms": int(F(13.)), "04_detail": int(F(14.5)), "05_fine_detail": int(F(16.5)), "06_paint": int(F(19.))}


def step_accuracy():
    t = time.time(); bpy.ops.wm.open_mainfile(filepath=BLEND); S = Silhouette(); out = {}
    for n, f in PASS_FRAME.items(): out[n] = S.measure(f, os.path.join(HERE, f"accuracy_{n}.png")); out[n]['mean'] = float(np.mean(list(out[n].values()))); log(n, {k: round(v, 4) for k, v in out[n].items()})
    per = {}
    for f in list(range(int(F(1.)), int(F(13.)) + 1, 2)) + list(range(int(F(13.)) + 3, int(F(16.5)) + 1, 6)) + list(PASS_FRAME.values()): per[f] = float(np.mean(list(S.measure(f).values())))
    json.dump(dict(passes=out, frames=per, seconds=time.time() - t), open(os.path.join(CACHE, "accuracy.json"), "w"), indent=1); log("accuracy done", round(time.time() - t))


def step_events():
    I = info(); A = json.load(open(os.path.join(CACHE, "accuracy.json"))); fr = sorted((int(k), v) for k, v in A['frames'].items()); fx, fy = np.array(fr).T
    nb, nk = I['bones'], I['blobs']; bs = [int(round(bone_start(i, nb))) for i in range(nb)]; ks = [int(round(blob_start(i, nk))) + BLOB_FALL for i in range(nk)]; bsv, bst = np.r_[0, np.cumsum(I['bone_verts'])], np.r_[0, np.cumsum(I['bone_strokes'])]; kv, kst = np.r_[0, np.cumsum(I['blob_verts'])], np.r_[0, np.cumsum(I['blob_strokes'])]
    out = []; s1, s2, s3 = int(bst[-1]), int(kst[-1]), I['strokes']['forms']
    for f in range(1, NFRAMES + 1):
        t = (f - 1) / FPS; st = [n for n, a, b in STAGES if t >= a - 1e-9][-1]; b = sum(x <= f for x in bs); k = sum(x <= f for x in ks); kstart = sum(x - BLOB_FALL <= f for x in ks)
        S = int(bst[b]) + int(kst[k]) + int(round(s3 * ramp(f, *GROW)))
        S += int(round(sum(n * key_val(f, K4F, c, len(I['n4'])) for c, n in enumerate(I['n4'])))) if f >= K4F[0] else 0; S += int(round(sum(n * key_val(f, K5F, c, len(I['n5'])) for c, n in enumerate(I['n5'])))) if f >= K5F[0] else 0
        v = I['body_verts'] if f >= GROW[0] else int(bsv[b]) + int(kv[kstart]); p = 6 * ramp(f, *PNT); pl = min(6, int(math.floor(p)) + 1) if f > PNT[0] else 0
        acc = 0. if f < fx[0] else float(np.interp(f, fx, fy)) * 100
        out.append(dict(frame=f, time=round(t, 4), stage=st, strokes=S, bones=b, blobs=k, vertices=v, accuracy=round(acc, 2), paint_layer=f"{pl}/6", paint_layer_name=PAINT[pl - 1] if pl else "", xray=round(1 - max(ramp(f, XRAY[1], XRAY[1] + XR), 1 - ramp(f, XRAY[0] - XR, XRAY[0])), 2)))
    stages = [dict(name=n, start=a, end=b, start_frame=int(F(a)), end_frame=int(F(b)) - 1, strokes_end=out[min(NFRAMES, int(F(b)) - 1) - 1]['strokes'], accuracy_end=out[min(NFRAMES, int(F(b)) - 1) - 1]['accuracy']) for n, a, b in STAGES]
    json.dump(dict(fps=FPS, frames_total=NFRAMES, resolution=[RX, RY], frame_numbering="frame 1 = time 0.0 s; film frame n is the n-th picture of film.mp4", totals=dict(bones=nb, blobs=nk, strokes=out[-1]['strokes'], vertices=I['body_verts'], accuracy=out[-1]['accuracy'], paint_layers=6),
        accuracy_per_pass={k: round(v['mean'] * 100, 2) for k, v in A['passes'].items()}, accuracy_per_view={k: {a: round(b * 100, 2) for a, b in v.items() if a != 'mean'} for k, v in A['passes'].items()}, paint_layers=list(PAINT), xray=dict(start=24.0, end=25.0), stages=stages, frames=out), open(os.path.join(HERE, "events.json"), "w"), indent=1)
    log("events", out[-1])


STILLS = {"still_bones": int(F(7.)) - 1, "still_blobs": int(F(10.5)), "still_clay": int(F(16.5)), "still_painted": int(F(19.)) - 1, "still_alive": 876, "closeup_head": int(F(16.5))}


def wide_cam(az, el, tgt, W, lens=50., fstop=8.):
    """a still camera (never used by the film)"""
    sc = bpy.context.scene; c = bpy.data.objects.get("still_cam") or bpy.data.objects.new("still_cam", bpy.data.cameras.new("still_cam"))
    if c.name not in sc.collection.all_objects: sc.collection.objects.link(c)
    a, e = math.radians(az), math.radians(el); d = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))); D = W * lens / 36; c.location = Vector(tgt) + d * D; c.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
    c.data.sensor_fit = 'HORIZONTAL'; c.data.lens = lens; c.data.dof.use_dof = True; c.data.dof.focus_distance = D; c.data.dof.aperture_fstop = fstop; c.data.clip_end = 120; sc.camera = c


def step_stills(only=None, samples=64, pct=100):
    bpy.ops.wm.open_mainfile(filepath=BLEND); sc = bpy.context.scene; sc.eevee.taa_render_samples = samples; sc.render.resolution_percentage = pct; sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'RGB'; film = bpy.data.objects["film_cam"]
    for n, f in STILLS.items():
        if only and n not in only: continue
        t = time.time(); sc.frame_set(f); mid = (0, -.42, 1.22)
        if n in ("still_bones", "still_blobs", "still_clay", "still_painted"): wide_cam(*{"still_bones": (38, 16, mid, 5.9), "still_blobs": (38, 14, mid, 5.9), "still_clay": (40, 12, mid, 5.9), "still_painted": (40, 12, mid, 5.9)}[n])
        elif n == "closeup_head": sc.frame_set(int(F(19.)) - 1); wide_cam(52, 5, (.06, PY(215), PZ(322)), 1.30, 85, 4.5)
        else: sc.camera = film
        sc.render.filepath = os.path.join(HERE, n + ".png"); bpy.ops.render.render(write_still=True); log(n, round(time.time() - t, 1), "s")


def step_frames(frames, folder, pct=100, samples=32):
    bpy.ops.wm.open_mainfile(filepath=BLEND); sc = bpy.context.scene; sc.render.resolution_percentage = pct; sc.eevee.taa_render_samples = samples; sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'RGB'; sc.render.image_settings.compression = 20; os.makedirs(folder, exist_ok=True); t0 = time.time(); done = 0
    for f in frames:
        p = os.path.join(folder, f"f_{f:04d}.png")
        if os.path.exists(p) and os.path.getsize(p) > 1000: continue
        sc.frame_set(f); sc.render.filepath = p + ".tmp.png"; bpy.ops.render.render(write_still=True); os.replace(p + ".tmp.png", p); done += 1
        if done % 10 == 1: log("frame", f, "avg", round((time.time() - t0) / done, 2), "s/frame")


def encode(folder, out, fps=FPS, pattern="f_%04d.png", glob=False):
    ff = next((p for p in ("/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg", "ffmpeg") if p == "ffmpeg" or os.path.exists(p))); src = ["-pattern_type", "glob", "-i", os.path.join(folder, "f_????.png")] if glob else ["-i", os.path.join(folder, pattern)]
    subprocess.run([ff, "-y", "-v", "error", "-framerate", str(fps), *src, "-c:v", "libx264", "-crf", "15", "-preset", "slow", "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-movflags", "+faststart", out], check=True); log("wrote", out)


def step_film():
    fd = os.path.join(CACHE, "frames"); step_frames(range(1, NFRAMES + 1), fd); encode(fd, os.path.join(FILM, "film.mp4"))


def step_preview():
    fd = os.path.join(CACHE, "preview"); step_frames(range(1, NFRAMES + 1, 3), fd, 50, 16); encode(fd, os.path.join(CACHE, "preview.mp4"), 10, glob=True)


def note_time(name, sec):
    p = os.path.join(CACHE, "step_times.json"); d = json.load(open(p)) if os.path.exists(p) else {}; d[name] = round(sec, 1); json.dump(d, open(p, "w"), indent=1)


def step_stats():
    """stats.md: every number is read back from what the build really produced"""
    import datetime as dt
    I = info(); E = json.load(open(os.path.join(HERE, "events.json"))); T = json.load(open(os.path.join(CACHE, "step_times.json"))); st = I['strokes']; A = E['accuracy_per_view']; M = E['accuracy_per_pass']
    code = open(os.path.join(HERE, "build.py")).read().split("\n"); loc = sum(1 for l in code if l.strip() and not l.strip().startswith("#")); hm = lambda s: f"{int(s // 3600)} h {int(s % 3600 // 60):02d} min" if s >= 3600 else f"{int(s // 60)} min {int(s % 60):02d} s"
    L = ["# Archelon ischyros: build stats", "", "| what | value |", "|---|---|", f"| lines of code (`build.py`) | {len(code)} total, {loc} without blanks and comments |", f"| bones | {I['bones']} |", f"| blobs | {I['blobs']} |",
         f"| strokes, total | {E['totals']['strokes']:,} |", f"| ... bones / blobs | {sum(I['bone_strokes']):,} / {sum(I['blob_strokes']):,} |", f"| ... forms / detail / fine detail | {st['forms']:,} / {st['detail']:,} / {st['fine']:,} |", f"| final vertices (body mesh) | {I['body_verts']:,} |", f"| length, beak tip to tail tip | {I['beak_tail']:.2f} m |", "",
         "## Accuracy per pass (silhouette IoU against the four reference views, %)", "", "| pass | front | left | back | right | mean |", "|---|---|---|---|---|---|"]
    L += [f"| {k} | " + " | ".join(f"{A[k][v]:.1f}" for v in VIEWS) + f" | **{M[k]:.1f}** |" for k in M]
    L += ["", "The reference back view is drawn in strong perspective (hind flippers and tail hang below the shell), while the model is measured in orthographic projection, so that view stays far below the other three.", "",
          "## Time per pass (last full build)", "", "| pass | time |", "|---|---|"] + [f"| {k} | {v:.1f} s |" for k, v in I['times'].items()] + [f"| step `{k}` | {hm(v)} |" for k, v in T.items() if k != 'film']
    w = os.path.join(CACHE, "work_end.txt"); s0 = dt.datetime.strptime(" ".join(open(os.path.join(HERE, "start_time.txt")).read().strip().split("\n")[0].split(":", 0)[0].split()[-6:]).replace("EST ", ""), "%a %b %d %H:%M:%S %Y")
    if os.path.exists(w): s1 = dt.datetime.fromisoformat(open(w).read().strip()); L += ["", "## Wall-clock", "", f"* start {s0:%Y-%m-%d %H:%M:%S}, last modelling and measuring work done {s1:%Y-%m-%d %H:%M:%S}", f"* **total excluding the final film render: {hm((s1 - s0).total_seconds())}** (writing code, all test renders, reviews and the preview included)"]
    if 'film' in T: L += [f"* final film render and encode (not counted above): {hm(T['film'])}"]
    open(os.path.join(HERE, "stats.md"), "w").write("\n".join(L) + "\n"); log("stats.md written")


# === MAIN ===
if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    steps = args or ["masks", "model", "accuracy", "events", "stills", "preview", "film", "stats"]
    for a in steps:
        n, _, opt = a.partition("="); log("=== step", n, opt); t_ = time.time()
        if n == "frames": step_frames([int(x) for x in opt.split(",")], os.path.join(CACHE, "test"), 60, 24)
        elif n == "stills" and opt: step_stills(opt.split(","))
        else: globals()["step_" + n]()
        if n not in ("frames", "stats", "remodel"): note_time(n, time.time() - t_)
