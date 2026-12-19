"""The film's clock. Pure python (no bpy): every animated value in the scene and every number in
events.json is read from these functions, so the on-screen interface cannot drift from the picture."""
from math import sin, cos, pi, radians, exp, floor, ceil

FPS = 30
NF = 900
STAGES = [('00_skull', 0.0, 1.5), ('01_bones', 1.5, 7.0), ('02_blobs', 7.0, 10.5), ('03_forms', 10.5, 13.0),
          ('04_detail', 13.0, 14.2), ('05_fur', 14.2, 16.5), ('06_paint', 16.5, 19.0), ('07_alive', 19.0, 30.0)]
PAINT_LAYERS = ['base tawny', 'cream underside and muzzle', 'faint spots', 'dark ear backs and tail tip',
                'nose and lips', 'eyes', 'ivory tint on sabres and claws']
NPAINT = len(PAINT_LAYERS)

FOCUS_HEAD = (0.055, -0.72, 0.935)
FOCUS_PAW = (0.155, -0.23, 0.05)
BODY = (0.0, 0.06, 0.60)
SKULL_AIM = (0.03, -0.635, 0.950)      # FOCUS_head nudged so the whole skull and both sabres sit in frame


def fr(t): return int(round(t * FPS)) + 1          # frame number (1-based) of a time in seconds
def tm(f): return (f - 1) / FPS


def clamp(x, a=0.0, b=1.0): return min(max(x, a), b)


def smooth(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3 - 2 * t)


def stage_at(f):
    t = tm(f)
    for name, a, b in STAGES:
        if t < b: return name
    return STAGES[-1][0]


# ------------------------------------------------------------------ 01_bones / 02_blobs schedules
def bone_frame(order, n):
    """frame at which bone number `order` (film order) pops in"""
    if order <= 2: return 1                          # skull + the two sabres: there from the first frame
    if order == 3: return fr(1.6)                    # the mandible clicks on
    a, b = fr(1.95), fr(6.78)
    return int(round(a + (order - 4) * (b - a) / max(n - 5, 1)))


BONE_POP_Z = [0.30, 1.00, 1.30, 1.00, 0.90, 1.03, 1.00]
BONE_POP_XY = [0.50, 0.80, 0.90, 1.12, 1.06, 0.98, 1.00]


def blob_frame(i, n):
    """frame at which blob i lands (it starts falling 6 frames earlier)"""
    a, b = fr(7.3), fr(10.2)
    return int(round(a + i * (b - a) / max(n - 1, 1)))


BONES_HIDE = fr(12.8)          # skin has closed: bones and blobs are no longer rendered
BODY_SHOW = fr(10.5)


def grow(f): return smooth(10.55, 12.75, tm(f))                  # 03_forms spreading over the blobs


# ------------------------------------------------------------------ 04_detail / 05_fur shape keys
def detail(f): return smooth(13.05, 14.2, tm(f))


def fur(i, f):
    a = 14.2 + 0.44 * i
    return smooth(a, a + 0.52, tm(f))


def strokes(f, n_detail, n_fur):
    return int(round(n_detail * detail(f))) + sum(int(round(c * fur(i, f))) for i, c in enumerate(n_fur))


# ------------------------------------------------------------------ 06_paint
def paint_t(f): return NPAINT * clamp((tm(f) - 16.55) / 2.35)


def paint_layer(f): return int(min(NPAINT, ceil(paint_t(f) - 1e-9)))


# ------------------------------------------------------------------ 07_alive
def studio_fade(f): return smooth(19.1, 20.0, tm(f))             # base, rod, studio floor dissolve
def world_mix(f): return smooth(19.2, 20.6, tm(f))               # charcoal -> golden hour sky
def reveal(f): return smooth(19.3, 20.5, tm(f))                  # the landscape dissolves in
def walk_w(f): return smooth(19.5, 20.4, tm(f))                  # statue -> walking
STUDIO_HIDE = fr(20.05)
LAND_SHOW = fr(19.25)
WALK_START = fr(19.5)


def walk_tau(f, _cache={}):
    """seconds of walking done by frame f (integral of the walk weight)"""
    if not _cache:
        acc = 0.0
        for k in range(1, NF + 2):
            _cache[k] = acc; acc += walk_w(k) / FPS
    return _cache[f]


def xray_v(f):
    t = tm(f)
    return smooth(24.3, 24.56, t) * (1 - smooth(25.3, 25.56, t))


def xray(f): return xray_v(f) > 0.5
XRAY_BONES = (fr(24.25), fr(25.6))        # skeleton rendered again inside this window


def jaw_open(f): return radians(11) * smooth(28.4, 29.5, tm(f))
def blink(f): t = tm(f); return smooth(28.25, 28.5, t) * (1 - smooth(28.55, 28.85, t))
def head_yaw(f): return radians(9) * smooth(27.6, 29.2, tm(f))


def tail_flick(f):
    t = tm(f); v = 0.0
    for t0 in (22.4, 26.3, 29.0):
        v += radians(16) * sin(2 * pi * 3.0 * (t - t0)) * exp(-((t - t0 - 0.28) / 0.2) ** 2)
    return v


# ------------------------------------------------------------------ the one camera
def wide(az):
    """frame width [m] that makes the cat fill ~70 % of the frame width seen from azimuth az [deg]"""
    a = radians(az)
    return max((1.86 * abs(sin(a)) + 0.50 * abs(cos(a))) / 0.70, 1.55)


def _lerp3(a, b, t): return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


# t, az, elev, lens, target, frame width, f-stop
WAY = [
    (0.0, -60, 8, 70, SKULL_AIM, 0.70, 4.0),
    (1.5, -60, 8, 70, SKULL_AIM, 0.76, 4.0),
    (4.0, -34, 9, 55, _lerp3(FOCUS_HEAD, BODY, 0.7), 1.9, 8.0),
    (7.0, 0, 9, 50, BODY, wide(0), 8.0),
    (10.5, 30, 10, 50, BODY, wide(30), 8.0),
    (12.5, 55, 10, 50, BODY, wide(55), 8.0),
    (13.0, 60, 10, 58, _lerp3(BODY, FOCUS_HEAD, 0.35), 1.75, 5.6),
    (13.9, 52, 10, 85, FOCUS_HEAD, 0.52, 2.0),
    (16.5, 25, 9, 85, FOCUS_HEAD, 0.47, 2.0),
    (17.6, 28, 12, 65, (0.14, -0.22, 0.48), 1.05, 2.8),
    (19.0, 32, 14, 60, FOCUS_PAW, 0.62, 2.8),
    (21.0, 40, 6, 50, BODY, wide(40), 5.6),
]
for _k in range(1, 7):
    _az = 40 + 360 * _k / 7
    WAY.append((21.0 + _k, _az, 6 + 12 * _k / 7, 50, BODY, wide(_az), 5.6))
WAY += [
    (28.0, 400, 18, 50, BODY, wide(40), 5.6),
    (29.0, 400, 9, 50, (0.02, -0.10, 0.66), 1.95, 4.0),
    (30.0, 400, 4.5, 50, (0.03, -0.20, 0.70), 1.65, 4.0),
]
SENSOR_W = 36.0 * 1080 / 1350          # horizontal sensor size when the 36 mm sensor is fitted vertically


def _pchip(xs, ys):
    n = len(xs); h = [xs[i + 1] - xs[i] for i in range(n - 1)]; d = [(ys[i + 1] - ys[i]) / h[i] for i in range(n - 1)]
    m = [0.0] * n
    for i in range(1, n - 1):
        if d[i - 1] * d[i] > 0:
            w1 = 2 * h[i] + h[i - 1]; w2 = h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])

    def f(x):
        x = clamp(x, xs[0], xs[-1]); i = 0
        while i < n - 2 and x > xs[i + 1]: i += 1
        t = (x - xs[i]) / h[i]
        h00 = 2 * t ** 3 - 3 * t ** 2 + 1; h10 = t ** 3 - 2 * t ** 2 + t; h01 = -2 * t ** 3 + 3 * t ** 2; h11 = t ** 3 - t ** 2
        return h00 * ys[i] + h10 * h[i] * m[i] + h01 * ys[i + 1] + h11 * h[i] * m[i + 1]
    return f


_T = [w[0] for w in WAY]
_C = {'az': _pchip(_T, [w[1] for w in WAY]), 'el': _pchip(_T, [w[2] for w in WAY]), 'lens': _pchip(_T, [w[3] for w in WAY]),
      'tx': _pchip(_T, [w[4][0] for w in WAY]), 'ty': _pchip(_T, [w[4][1] for w in WAY]), 'tz': _pchip(_T, [w[4][2] for w in WAY]),
      'w': _pchip(_T, [w[5] for w in WAY]), 'fs': _pchip(_T, [w[6] for w in WAY])}


def camera(f):
    """-> dict(az, el, lens, target, dist, pos, fstop) for frame f. az 0 = in front (-Y), positive = CCW from above"""
    t = tm(f); az = _C['az'](t); el = _C['el'](t); lens = _C['lens'](t)
    tg = (_C['tx'](t), _C['ty'](t), _C['tz'](t)); dist = _C['w'](t) * lens / SENSOR_W
    a, e = radians(az), radians(el)
    pos = (tg[0] + dist * sin(a) * cos(e), tg[1] - dist * cos(a) * cos(e), tg[2] + dist * sin(e))
    return dict(az=az, el=el, lens=lens, target=tg, dist=dist, pos=pos, fstop=_C['fs'](t))


def slide(f, speed, _cache={}):
    """how far the ground has slid back (+Y) by frame f; arranged so the landscape sits at its designed place on the last frame"""
    if not _cache:
        acc = 0.0
        for k in range(1, NF + 2):
            _cache[k] = acc; acc += walk_w(k) / FPS
    return (_cache[f] - _cache[NF]) * speed
