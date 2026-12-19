# build.py -- Archelon ischyros, from skeleton to living animal, sculpted in plasticine.
# Blender 5.3 headless:   blender -b -P build.py -- [--quick] [--no-stills] [--film preview|full]
# Everything is procedural: geometry, materials, sculpt dabs, paint, animation.
import bpy, bmesh, sys, os, math, time, json, random
import numpy as np
from mathutils import Vector, Matrix, Euler, Quaternion, kdtree

HERE = os.path.dirname(os.path.abspath(__file__))
ARGV = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
T0 = time.time()
TIMES = {}


def log(*a):
    print("[archelon %7.1fs]" % (time.time() - T0), *a, flush=True)


# =====================================================================================
# 1. PROPORTIONS  (metres, turtle frame: +X = animal's left, -Y = head, +Z = up,
#    origin = centre of the carapace).  Measured from the four reference views and then
#    refined against the reference silhouettes by fit_proportions.py (see FITTED below).
# =====================================================================================
P = dict(
    # ---- body hull (carapace above the rim, plastron below) -------------------------
    body_L=2.97,
    body_s=[0.0, 0.06, 0.15, 0.28, 0.42, 0.56, 0.70, 0.84, 0.94, 1.0],
    body_top=[0.35, 0.547, 0.68, 0.745, 0.73, 0.665, 0.52, 0.31, 0.10, -0.03],
    body_rim=[0.20, 0.08, -0.08, -0.20, -0.25, -0.29, -0.27, -0.20, -0.11, -0.06],
    body_bot=[-0.40, -0.50, -0.62, -0.72, -0.745, -0.72, -0.65, -0.50, -0.30, -0.10],
    body_w=[0.55, 0.78, 1.00, 1.20, 1.26, 1.20, 1.02, 0.72, 0.40, 0.10],
    body_kl=0.93, body_lip=0.05, body_nl=2.6,
    # carapace cross-profile (height fraction vs lateral fraction), read off ref_front
    prof_x=[0.0, 0.084, 0.168, 0.25, 0.335, 0.42, 0.50, 0.586, 0.67, 0.754, 0.838, 0.92, 1.0],
    prof_h=[1.0, 0.96, 0.907, 0.88, 0.88, 0.813, 0.733, 0.667, 0.573, 0.467, 0.333, 0.147, 0.0],
    # ---- head + neck (one loft along Y) ------------------------------------------------
    head_y0=-2.72, head_L=1.57,
    head_t=[0.0, 0.04, 0.10, 0.20, 0.32, 0.45, 0.60, 0.80, 1.0],
    head_top=[0.0, 0.02, 0.11, 0.205, 0.27, 0.32, 0.32, 0.30, 0.28],
    head_bot=[-0.33, -0.375, -0.34, -0.395, -0.43, -0.455, -0.44, -0.44, -0.45],
    head_w=[0.05, 0.10, 0.15, 0.22, 0.29, 0.31, 0.30, 0.30, 0.32],
    head_n=2.4,
    # ---- front flipper (left; mirrored) --------------------------------------------------
    ff_root=[0.80, -1.22, -0.42], ff_tip=[2.38, -0.26, -1.45],
    ff_bend_c=0.20, ff_bend_n=0.0, ff_tw0=0.0, ff_tw1=0.0,
    ff_t=[0.0, 0.15, 0.35, 0.55, 0.75, 0.90, 1.0],
    ff_chord=[0.50, 0.45, 0.60, 0.72, 0.66, 0.48, 0.20],
    ff_thick=[0.42, 0.34, 0.22, 0.14, 0.10, 0.07, 0.04],
    ff_off=0.10,
    # ---- rear flipper (left; mirrored) ---------------------------------------------------
    rf_root=[0.55, 1.00, -0.45], rf_tip=[0.95, 1.85, -0.95],
    rf_bend_c=0.05, rf_tw0=40.0, rf_tw1=40.0,
    rf_t=[0.0, 0.30, 0.60, 0.85, 1.0],
    rf_chord=[0.35, 0.50, 0.62, 0.50, 0.20],
    rf_thick=[0.25, 0.15, 0.09, 0.06, 0.03],
    # ---- tail ------------------------------------------------------------------------------
    tail_root=[1.38, -0.10], tail_pitch=-35.0, tail_L=0.55, tail_r=0.10,
)

import copy as _copy
P0 = _copy.deepcopy(P)      # hand-measured starting table (kept for the fitter's regulariser)

# values refined by fit_proportions.py against ref_mask_*.png (pasted from fit_result.json)
FITTED = {}
_fit_path = os.path.join(HERE, "fit_result.json")
if os.path.exists(_fit_path):
    FITTED = json.load(open(_fit_path))
P.update(FITTED)

_LEN_KEYS = ('body_L', 'body_top', 'body_rim', 'body_bot', 'body_w', 'body_lip', 'head_y0', 'head_L',
             'head_top', 'head_bot', 'head_w', 'ff_root', 'ff_tip', 'ff_bend_c', 'ff_bend_n', 'ff_chord',
             'ff_thick', 'ff_off', 'rf_root', 'rf_tip', 'rf_bend_c', 'rf_chord', 'rf_thick', 'tail_root',
             'tail_L', 'tail_r')


def scale_params(p, k):
    q = _copy.deepcopy(p)
    for key in _LEN_KEYS:
        if key in q:
            q[key] = [float(v) * k for v in q[key]] if isinstance(q[key], (list, tuple)) else float(q[key]) * k
    return q


def tail_tip_y(p):
    return p['tail_root'][0] + p['tail_L'] * math.cos(math.radians(p['tail_pitch']))


TOTAL_LENGTH = 4.6
K_SCALE = TOTAL_LENGTH / (tail_tip_y(P) - P['head_y0'])
PM = scale_params(P, K_SCALE)          # the model actually built (metres, real scale)

Z_BODY = 1.6          # carapace centre height above the base
STROKES = {}          # pass name -> number of dabs applied


def pchip(xk, yk, x):
    """Monotone cubic interpolation (Fritsch-Carlson)."""
    xk = np.asarray(xk, float); yk = np.asarray(yk, float); x = np.asarray(x, float)
    h = np.diff(xk); d = np.diff(yk) / h
    m = np.zeros_like(yk)
    m[1:-1] = np.where(d[:-1] * d[1:] > 0, 2 * d[:-1] * d[1:] / (d[:-1] + d[1:] + 1e-12), 0.0)
    m[0] = d[0]; m[-1] = d[-1]
    i = np.clip(np.searchsorted(xk, x) - 1, 0, len(xk) - 2)
    t = (x - xk[i]) / h[i]
    t2, t3 = t * t, t * t * t
    return ((2 * t3 - 3 * t2 + 1) * yk[i] + (t3 - 2 * t2 + t) * h[i] * m[i]
            + (-2 * t3 + 3 * t2) * yk[i + 1] + (t3 - t2) * h[i] * m[i + 1])


def cap(u, eps):
    """Round end-cap factor: 0 at u=0 rising to 1 at u>=eps (quarter circle)."""
    v = np.clip(u / eps, 0.0, 1.0)
    return np.sqrt(np.clip(1.0 - (1.0 - v) ** 2, 0.0, 1.0))


def spow(c, e):
    return np.sign(c) * np.abs(c) ** e


def body_station(p, s):
    """Carapace/plastron hull parameters at normalised stations s (0=front, 1=rear)."""
    e = cap(s, 0.05) * cap(1.0 - s, 0.04)
    zt = pchip(p['body_s'], p['body_top'], s)
    zr = pchip(p['body_s'], p['body_rim'], s)
    zb = pchip(p['body_s'], p['body_bot'], s)
    w = pchip(p['body_s'], p['body_w'], s)
    zm = 0.5 * (zt + zb)
    zt = zm + (zt - zm) * e; zb = zm + (zb - zm) * e; zr = zm + (zr - zm) * e
    return w * e, zr, zt, zb


def part_body(p, ds=0.02):
    L = p['body_L']
    I = max(24, int(L / ds))
    u = np.linspace(0, 1, I)
    s = 0.5 - 0.5 * np.cos(np.pi * u)
    s = 0.6 * s + 0.4 * u                      # denser near the ends, never too sparse
    w, zr, zt, zb = body_station(p, s)
    Ju = max(24, int(2.9 / ds)); Jl = max(24, int(2.6 / ds)); Jr = max(2, int(0.14 / ds))
    xi = np.linspace(1, -1, Ju)
    prof = np.interp(np.abs(xi), p['prof_x'], p['prof_h'])
    xu = w[:, None] * xi[None, :]
    zu = zr[:, None] + (zt - zr)[:, None] * prof[None, :]
    th = np.linspace(np.pi, 2 * np.pi, Jl)
    n = p['body_nl']; kl = p['body_kl']
    lip = np.minimum(p['body_lip'], 0.5 * (zr - zb))
    xl = kl * w[:, None] * spow(np.cos(th), 2.0 / n)[None, :]
    zl = (zr - lip)[:, None] - (zr - lip - zb)[:, None] * (np.abs(np.sin(th)) ** (2.0 / n))[None, :]
    # short rim-underside bridges so the ring is evenly sampled
    f = np.linspace(0, 1, Jr + 2)[1:-1]
    xa = -w[:, None] * (1 - f) - kl * w[:, None] * f
    za = zr[:, None] * (1 - f) + (zr - lip)[:, None] * f
    xb = kl * w[:, None] * (1 - f) + w[:, None] * f
    zb2 = (zr - lip)[:, None] * (1 - f) + zr[:, None] * f
    X = np.concatenate([xu, xa, xl, xb], axis=1)
    Z = np.concatenate([zu, za, zl, zb2], axis=1)
    Y = (-0.5 * L + s * L)[:, None] * np.ones_like(X)
    a = np.concatenate([xi, -(1 - f) - kl * f, kl * spow(np.cos(th), 2.0 / n), kl * (1 - f) + f])
    b = np.concatenate([np.ones(Ju), -np.ones(Jr + Jl + Jr)])
    return np.stack([X, Y, Z], axis=2), s, a, b


def head_station(p, t):
    e = cap(t, 0.035)
    zt = pchip(p['head_t'], p['head_top'], t)
    zb = pchip(p['head_t'], p['head_bot'], t)
    w = pchip(p['head_t'], p['head_w'], t)
    zm = 0.5 * (zt + zb)
    return w * e, zm + (zt - zm) * e, zm + (zb - zm) * e


def part_head(p, ds=0.02):
    L = p['head_L']
    I = max(16, int(L / ds))
    u = np.linspace(0, 1, I)
    t = 0.5 * u + 0.5 * u * u                    # denser at the beak
    w, zt, zb = head_station(p, t)
    J = max(24, int(2.4 / ds))
    ph = np.linspace(0, 2 * np.pi, J, endpoint=False)
    n = p['head_n']
    cx = spow(np.cos(ph), 2.0 / n); sz = spow(np.sin(ph), 2.0 / n)
    zm = 0.5 * (zt + zb); hh = 0.5 * (zt - zb)
    X = w[:, None] * cx[None, :]
    Z = zm[:, None] + hh[:, None] * sz[None, :]
    Y = (p['head_y0'] + t * L)[:, None] * np.ones_like(X)
    return np.stack([X, Y, Z], axis=2), t, cx, sz


def _norm(v):
    return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-12)


def flipper_frames(root, tip, bend_c, bend_n, tw0, tw1, ref, t):
    """Spine (quadratic Bezier) + chord/normal frames of a paddle.  ref = chord reference."""
    root = np.asarray(root, float); tip = np.asarray(tip, float)
    d = _norm(tip - root)
    c0 = _norm(np.asarray(ref, float) - np.dot(ref, d) * d)
    n0 = np.cross(d, c0)
    p1 = 0.5 * (root + tip) - bend_c * c0 + bend_n * n0
    tt = t[:, None]
    C = (1 - tt) ** 2 * root + 2 * (1 - tt) * tt * p1 + tt ** 2 * tip
    T = _norm(2 * (1 - tt) * (p1 - root) + 2 * tt * (tip - p1))
    cc = _norm(c0[None, :] - np.sum(c0[None, :] * T, axis=1, keepdims=True) * T)
    nn = np.cross(T, cc)
    a = np.radians(tw0 + (tw1 - tw0) * t)[:, None]
    chord = cc * np.cos(a) + nn * np.sin(a)
    normal = np.cross(T, chord)
    return C, T, chord, normal


def part_flipper(p, pre, ds=0.02, ref=(0, 1, 0), tipcap=0.07, side=1.0):
    root, tip = np.array(p[pre + '_root'], float), np.array(p[pre + '_tip'], float)
    L = np.linalg.norm(tip - root)
    I = max(16, int(L * 1.15 / ds))
    u = np.linspace(0, 1, I)
    t = 1 - (1 - u) * (0.6 + 0.4 * (1 - u))       # denser toward the tip
    C, T, chord, normal = flipper_frames(root, tip, p.get(pre + '_bend_c', 0.0), p.get(pre + '_bend_n', 0.0),
                                         p[pre + '_tw0'], p[pre + '_tw1'], ref, t)
    e = cap(1 - t, tipcap)
    c = pchip(p[pre + '_t'], p[pre + '_chord'], t) * e
    th = pchip(p[pre + '_t'], p[pre + '_thick'], t) * np.sqrt(np.maximum(e, 1e-4))
    th = np.minimum(th, c)
    J = max(20, int(1.7 / ds))
    ph = np.linspace(0, 2 * np.pi, J, endpoint=False)
    cu = spow(np.cos(ph), 0.9); sv = spow(np.sin(ph), 1.15)       # lens-like, rounded edges
    off = p.get(pre + '_off', 0.0) * np.sin(np.pi * np.clip(t, 0, 1)) ** 1.0
    U = (0.5 * c[:, None] * cu[None, :]) + off[:, None]
    V = 0.5 * th[:, None] * sv[None, :]
    Pts = C[:, None, :] + U[:, :, None] * chord[:, None, :] + V[:, :, None] * normal[:, None, :]
    if side < 0:
        Pts = Pts * np.array([-1.0, 1.0, 1.0])
    return Pts, t, cu, sv


def part_tail(p, ds=0.02):
    y0, z0 = p['tail_root']
    a = math.radians(p['tail_pitch'])
    d = np.array([0.0, math.cos(a), math.sin(a)])
    up = np.array([0.0, -math.sin(a), math.cos(a)])
    L = p['tail_L']
    I = max(8, int(L / ds))
    t = np.linspace(0, 1, I)
    r = p['tail_r'] * (1.25 - 1.0 * t) * cap(1 - t, 0.12)
    J = max(12, int(0.7 / ds))
    ph = np.linspace(0, 2 * np.pi, J, endpoint=False)
    C = np.array([0.0, y0, z0])[None, :] + (t * L)[:, None] * d[None, :] - 0.25 * L * (1 - t)[:, None] * d[None, :]
    Pts = (C[:, None, :] + (r[:, None] * np.cos(ph)[None, :])[:, :, None] * np.array([1.0, 0, 0])
           + (1.15 * r[:, None] * np.sin(ph)[None, :])[:, :, None] * up[None, None, :])
    return Pts, t, np.cos(ph), np.sin(ph)


REAR_REF = (0.0, 0.0, 1.0)


def all_parts(p, ds=0.02):
    """Dictionary of closed lofts: name -> (I x J x 3 point grid, t[I], a[J], b[J])."""
    return {
        'body': part_body(p, ds),
        'head': part_head(p, ds),
        'ffL': part_flipper(p, 'ff', ds, (0, 1, 0)),
        'ffR': part_flipper(p, 'ff', ds, (0, 1, 0), side=-1.0),
        'rfL': part_flipper(p, 'rf', ds, REAR_REF, tipcap=0.16),
        'rfR': part_flipper(p, 'rf', ds, REAR_REF, tipcap=0.16, side=-1.0),
        'tail': part_tail(p, ds),
    }


# ---- silhouette metric (shared by the fitter and the per-pass accuracy) ------------
def crop_bbox(m):
    ys, xs = np.nonzero(m)
    return m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def resize_nn(m, W):
    h, w = m.shape
    H = max(1, int(round(h * W / w)))
    yi = np.minimum(((np.arange(H) + 0.5) * h / H).astype(int), h - 1)
    xi = np.minimum(((np.arange(W) + 0.5) * w / W).astype(int), w - 1)
    return m[yi][:, xi]


def aligned_pair(a, b, W=512):
    """Crop both masks to their bounding boxes, scale each uniformly to width W,
    align the box centres.  Returns the two aligned boolean images."""
    a = resize_nn(crop_bbox(a), W); b = resize_nn(crop_bbox(b), W)
    H = max(a.shape[0], b.shape[0])

    def pad(m):
        o = np.zeros((H, W), bool)
        t = (H - m.shape[0]) // 2
        o[t:t + m.shape[0]] = m
        return o
    return pad(a), pad(b)


def iou(a, b, W=512):
    a, b = aligned_pair(a, b, W)
    return float((a & b).sum()) / float(max(1, (a | b).sum()))


# =====================================================================================
# 2. BLENDER HELPERS
# =====================================================================================
QUICK = "--quick" in ARGV
FPS = 30
NFRAMES = 900
OFF = np.array([0.0, 0.0, Z_BODY])          # turtle frame -> world


def fr(sec):
    return int(round(sec * FPS))


# film schedule (frames)
F_BONES = (fr(1.0), fr(7.0))
F_BLOBS = (fr(7.0), fr(10.5))
F_FORMS = (fr(10.5), fr(13.0))
F_DETAIL = (fr(13.0), fr(15.0))
F_FINE = (fr(15.0), fr(16.5))
F_PAINT = (fr(16.5), fr(19.0))
F_ALIVE = (fr(19.0), NFRAMES)
F_XRAY = (fr(24.2), fr(24.5), fr(25.5), fr(25.8))      # fade in, hold, hold end, fade out
SWIM_PERIOD = 90


def new_collection(name, parent=None):
    c = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(c)
    return c


def mesh_from_arrays(name, verts, faces, smooth=True):
    """verts (N,3) float, faces (M,4) or (M,3) int arrays -> Mesh."""
    verts = np.asarray(verts, np.float32); faces = np.asarray(faces, np.int32)
    me = bpy.data.meshes.new(name)
    n, k = faces.shape
    me.vertices.add(len(verts)); me.loops.add(n * k); me.polygons.add(n)
    me.vertices.foreach_set("co", verts.ravel())
    me.loops.foreach_set("vertex_index", faces.ravel())
    me.polygons.foreach_set("loop_start", np.arange(0, n * k, k, dtype=np.int32))
    me.polygons.foreach_set("loop_total", np.full(n, k, dtype=np.int32))
    if smooth:
        me.polygons.foreach_set("use_smooth", np.ones(n, dtype=bool))
    me.update(calc_edges=True)
    return me


def grid_faces(I, J, base=0):
    i = np.arange(I - 1)[:, None]; j = np.arange(J)[None, :]
    a = base + i * J + j; b = base + i * J + (j + 1) % J
    c = base + (i + 1) * J + (j + 1) % J; d = base + (i + 1) * J + j
    return np.stack([a, b, c, d], axis=2).reshape(-1, 4)


def loft_arrays(P, closed_ends=True):
    """Closed tube from an (I,J,3) grid (+ end caps as fans of degenerate quads)."""
    I, J, _ = P.shape
    v = [P.reshape(-1, 3)]; f = [grid_faces(I, J)]
    if closed_ends:
        c0 = P[0].mean(axis=0); c1 = P[-1].mean(axis=0)
        v.append(np.stack([c0, c1]))
        n = I * J
        j = np.arange(J)
        f.append(np.stack([np.full(J, n), (j + 1) % J, j, np.full(J, n)], axis=1))
        f.append(np.stack([np.full(J, n + 1), (I - 1) * J + j, (I - 1) * J + (j + 1) % J, np.full(J, n + 1)], axis=1))
    return np.concatenate(v), np.concatenate(f)


def join_arrays(parts):
    vs, fs, base = [], [], 0
    for v, f in parts:
        vs.append(v); fs.append(f + base); base += len(v)
    return np.concatenate(vs), np.concatenate(fs)


def clean_degenerate(me):
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = True


def fcurves_of(idblock):
    ad = idblock.animation_data
    if not ad or not ad.action:
        return []
    act = ad.action
    out = []
    try:
        for layer in act.layers:
            for strip in layer.strips:
                cb = strip.channelbag(ad.action_slot)
                if cb:
                    out += list(cb.fcurves)
    except Exception:
        out = list(getattr(act, "fcurves", []))
    return out


def set_keys(idblock, path, keys, index=0, interp='LINEAR'):
    """Write keyframes straight into an F-curve (no per-key scene evaluation)."""
    ad = idblock.animation_data or idblock.animation_data_create()
    if ad.action is None:
        ad.action = bpy.data.actions.new(idblock.name + "_action")
    fc = ad.action.fcurve_ensure_for_datablock(idblock, path, index=index)
    n0 = len(fc.keyframe_points)
    fc.keyframe_points.add(len(keys))
    for i, (f, v) in enumerate(keys):
        kp = fc.keyframe_points[n0 + i]
        kp.co = (float(f), float(v)); kp.interpolation = interp
        if interp == 'BEZIER':
            kp.handle_left_type = 'AUTO_CLAMPED'; kp.handle_right_type = 'AUTO_CLAMPED'
    fc.update()
    return fc


def set_keys_vec(idblock, path, keys, interp='LINEAR'):
    """keys: [(frame, (x, y, z, ...)), ...]"""
    for i in range(len(keys[0][1])):
        set_keys(idblock, path, [(f, v[i]) for f, v in keys], i, interp)


def set_hidden(ob, keys):
    """keys: [(frame, hidden_bool), ...] for render + viewport visibility."""
    k = [(f, 1.0 if h else 0.0) for f, h in keys]
    set_keys(ob, "hide_render", k, 0, 'CONSTANT'); set_keys(ob, "hide_viewport", k, 0, 'CONSTANT')


def set_interp(idblock, interp='LINEAR', path=None):
    for fc in fcurves_of(idblock):
        if path and path not in fc.data_path:
            continue
        for k in fc.keyframe_points:
            k.interpolation = interp


def key(idblock, path, frame, value=None, index=-1):
    if value is not None:
        if index >= 0:
            getattr(idblock, path)[index] = value
        else:
            setattr(idblock, path, value)
    idblock.keyframe_insert(path, frame=frame, index=index)


def sstep(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


# ---- node helpers ---------------------------------------------------------------------
class NT:
    def __init__(self, tree):
        self.tree = tree; self.nodes = tree.nodes; self.links = tree.links

    def new(self, typ, **kw):
        n = self.nodes.new(typ)
        for k, v in kw.items():
            setattr(n, k, v)
        return n

    def link(self, a, b):
        self.links.new(a, b)

    def setin(self, node, name, v):
        sock = node.inputs[name]
        if hasattr(v, "is_linked") or hasattr(v, "links"):
            self.links.new(v, sock)
        else:
            sock.default_value = v

    def math(self, op, a, b=None, c=None, clamp=False):
        n = self.new('ShaderNodeMath', operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b, c)):
            if v is None:
                continue
            self.setin(n, i, v)
        return n.outputs[0]

    def vmath(self, op, a, b=None, scale=None):
        n = self.new('ShaderNodeVectorMath', operation=op)
        self.setin(n, 0, a)
        if b is not None:
            self.setin(n, 1, b)
        if scale is not None:
            self.setin(n, 'Scale', scale)
        return n.outputs['Value'] if op in ('DOT_PRODUCT', 'LENGTH', 'DISTANCE') else n.outputs[0]

    def mixc(self, fac, a, b, blend='MIX'):
        n = self.new('ShaderNodeMix', data_type='RGBA', blend_type=blend)
        self.setin(n, 0, fac); self.setin(n, 6, a); self.setin(n, 7, b)
        return n.outputs[2]

    def mixf(self, fac, a, b):
        n = self.new('ShaderNodeMix', data_type='FLOAT')
        self.setin(n, 0, fac); self.setin(n, 2, a); self.setin(n, 3, b)
        return n.outputs[0]

    def noise(self, vec, scale, detail=2.0, rough=0.5, dist=0.0):
        n = self.new('ShaderNodeTexNoise')
        self.setin(n, 'Vector', vec)
        n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough; n.inputs['Distortion'].default_value = dist
        return n.outputs['Fac'], n.outputs['Color']

    def value(self, v, label):
        n = self.new('ShaderNodeValue'); n.outputs[0].default_value = v; n.label = label; n.name = label
        return n

    def ramp(self, fac, stops):
        n = self.new('ShaderNodeValToRGB')
        self.setin(n, 0, fac)
        el = n.color_ramp.elements
        while len(el) < len(stops):
            el.new(0.5)
        for e, (pos, col) in zip(el, stops):
            e.position = pos; e.color = col if len(col) == 4 else (*col, 1)
        return n.outputs[0]


def clay_surface(nt, coord, base_color, bump_scale=1.0, rough=0.62, sss=0.28, finger=1.0):
    """Shared plasticine look: lumpy hand-pressed surface, fingerprint patches, tool
    scratches, soft subsurface and a slight sheen.  Returns the Principled node."""
    lump, _ = nt.noise(coord, 3.2, 3.0, 0.55)
    grain, _ = nt.noise(coord, 120.0, 2.0, 0.6)
    patch, _ = nt.noise(coord, 5.5, 1.0, 0.5, 0.3)
    wave = nt.new('ShaderNodeTexWave', wave_type='RINGS', wave_profile='SIN')
    nt.setin(wave, 'Vector', coord)
    wave.inputs['Scale'].default_value = 26.0; wave.inputs['Distortion'].default_value = 5.0
    wave.inputs['Detail'].default_value = 1.0; wave.inputs['Detail Scale'].default_value = 1.2
    pmask = nt.math('MULTIPLY', nt.math('SUBTRACT', patch, 0.58, clamp=True), 6.0 * finger, clamp=True)
    fing = nt.math('MULTIPLY', wave.outputs['Fac'], pmask)
    scr = nt.new('ShaderNodeTexNoise')
    stretch = nt.new('ShaderNodeMapping'); stretch.inputs['Scale'].default_value = (60.0, 4.0, 60.0)
    stretch.inputs['Rotation'].default_value = (0.3, 0.2, 0.5)
    nt.setin(stretch, 'Vector', coord); nt.link(stretch.outputs[0], scr.inputs['Vector'])
    scr.inputs['Scale'].default_value = 1.0; scr.inputs['Detail'].default_value = 1.0
    h = nt.math('ADD', nt.math('MULTIPLY', lump, 0.55), nt.math('MULTIPLY', fing, 0.05))
    h = nt.math('ADD', h, nt.math('MULTIPLY', grain, 0.018))
    h = nt.math('ADD', h, nt.math('MULTIPLY', scr.outputs['Fac'], 0.12))
    bump = nt.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.42 * bump_scale; bump.inputs['Distance'].default_value = 0.02
    nt.link(h, bump.inputs['Height'])
    # colour: slight uneven kneading
    var = nt.math('ADD', nt.math('MULTIPLY', lump, 0.22), 0.89)
    col = nt.mixc(1.0, base_color, var, 'MULTIPLY')
    bsdf = nt.new('ShaderNodeBsdfPrincipled')
    nt.link(col, bsdf.inputs['Base Color'])
    nt.setin(bsdf, 'Roughness', nt.math('ADD', nt.math('MULTIPLY', grain, 0.14), rough - 0.07))
    bsdf.inputs['Specular IOR Level'].default_value = 0.42
    bsdf.inputs['Subsurface Weight'].default_value = sss
    bsdf.inputs['Subsurface Radius'].default_value = (1.0, 0.55, 0.35)
    bsdf.inputs['Subsurface Scale'].default_value = 0.035
    bsdf.inputs['Sheen Weight'].default_value = 0.22
    bsdf.inputs['Sheen Roughness'].default_value = 0.45
    bsdf.inputs['Coat Weight'].default_value = 0.06
    bsdf.inputs['Coat Roughness'].default_value = 0.35
    nt.link(bump.outputs[0], bsdf.inputs['Normal'])
    return bsdf, col


def new_material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes.clear()
    nt = NT(m.node_tree)
    out = nt.new('ShaderNodeOutputMaterial')
    return m, nt, out


def obj_coord(nt, rnd=True):
    tc = nt.new('ShaderNodeTexCoord')
    if not rnd:
        return tc.outputs['Object']
    info = nt.new('ShaderNodeObjectInfo')
    off = nt.math('MULTIPLY', info.outputs['Random'], 37.0)
    comb = nt.new('ShaderNodeCombineXYZ')
    nt.link(off, comb.inputs[0]); nt.link(off, comb.inputs[1])
    return nt.vmath('ADD', tc.outputs['Object'], comb.outputs[0])


FADE = {}     # name -> Value node (animated) inside a shared node group


def fade_value(nt, name):
    """A shared animated scalar ('studio' / 'sea' / 'xray' ...) usable in any material."""
    if name not in FADE:
        g = bpy.data.node_groups.new("FADE_" + name, 'ShaderNodeTree')
        g.interface.new_socket("Value", in_out='OUTPUT', socket_type='NodeSocketFloat')
        v = g.nodes.new('ShaderNodeValue'); v.name = "val"; v.outputs[0].default_value = 1.0
        o = g.nodes.new('NodeGroupOutput')
        g.links.new(v.outputs[0], o.inputs[0])
        FADE[name] = g
    n = nt.new('ShaderNodeGroup'); n.node_tree = FADE[name]
    return n.outputs[0]


def key_fade(name, keys):
    set_keys(FADE[name], 'nodes["val"].outputs[0].default_value', keys)


def mat_clay(name, color, rough=0.62, sss=0.28, alpha_fade=None, emit_fade=None):
    m, nt, out = new_material(name)
    bsdf, col = clay_surface(nt, obj_coord(nt), (*color, 1.0), rough=rough, sss=sss)
    if alpha_fade:
        nt.link(fade_value(nt, alpha_fade), bsdf.inputs['Alpha'])
    if emit_fade:
        nt.link(col, bsdf.inputs['Emission Color'])
        nt.link(nt.math('MULTIPLY', fade_value(nt, emit_fade), 0.55), bsdf.inputs['Emission Strength'])
    nt.link(bsdf.outputs[0], out.inputs[0])
    return m


# =====================================================================================
# 3. ANATOMY EVALUATORS (points on / inside the fitted lofts)
# =====================================================================================
p = PM


def body_xyz(s, xi, upper=True, inset=0.0):
    """Point on the hull at station s, lateral fraction xi (-1..1); inset = depth below skin."""
    s = np.asarray(s, float); xi = np.asarray(xi, float)
    w, zr, zt, zb = body_station(p, s)
    y = -0.5 * p['body_L'] + s * p['body_L']
    if upper:
        prof = np.interp(np.abs(xi), p['prof_x'], p['prof_h'])
        h = np.maximum(zt - zr - inset, 0.01)
        x = np.maximum(w - inset, 0.01) * xi
        z = zr + h * prof
    else:
        n = p['body_nl']
        x = p['body_kl'] * np.maximum(w - inset, 0.01) * xi
        z = (zr - p['body_lip']) - np.maximum(zr - p['body_lip'] - zb - inset, 0.01) * (1 - np.abs(xi) ** n) ** (1.0 / n)
    return np.stack(np.broadcast_arrays(x, y, z), axis=-1)


def head_xyz(t, phi, inset=0.0):
    t = np.asarray(t, float); phi = np.asarray(phi, float)
    w, zt, zb = head_station(p, t)
    n = p['head_n']
    zm = 0.5 * (zt + zb); hh = np.maximum(0.5 * (zt - zb) - inset, 0.005); w = np.maximum(w - inset, 0.005)
    x = w * spow(np.cos(phi), 2.0 / n); z = zm + hh * spow(np.sin(phi), 2.0 / n)
    y = p['head_y0'] + t * p['head_L']
    return np.stack(np.broadcast_arrays(x, y, z), axis=-1)


FLIP = {'ff': dict(ref=(0, 1, 0), tipcap=0.07), 'rf': dict(ref=REAR_REF, tipcap=0.16)}


def flip_eval(pre, t):
    """Spine point, tangent, chord dir, normal dir, chord length, thickness, chord offset."""
    t = np.atleast_1d(np.asarray(t, float))
    C, T, chord, normal = flipper_frames(p[pre + '_root'], p[pre + '_tip'], p.get(pre + '_bend_c', 0.0),
                                         p.get(pre + '_bend_n', 0.0), p[pre + '_tw0'], p[pre + '_tw1'],
                                         FLIP[pre]['ref'], t)
    e = cap(1 - t, FLIP[pre]['tipcap'])
    c = pchip(p[pre + '_t'], p[pre + '_chord'], t) * e
    th = np.minimum(pchip(p[pre + '_t'], p[pre + '_thick'], t) * np.sqrt(np.maximum(e, 1e-4)), c)
    off = p.get(pre + '_off', 0.0) * np.sin(np.pi * np.clip(t, 0, 1))
    return C, T, chord, normal, c, th, off


def flip_xyz(pre, t, u, v=0.0, side=1.0):
    """Point in a flipper: t along, u across chord (-1 leading .. +1 trailing),
    v through thickness (-1 ventral .. +1 dorsal, 0 = mid plane)."""
    t = np.atleast_1d(np.asarray(t, float)); u = np.asarray(u, float) * np.ones_like(t); v = np.asarray(v, float) * np.ones_like(t)
    C, T, chord, normal, c, th, off = flip_eval(pre, t)
    lim = np.sqrt(np.clip(1 - np.abs(u) ** 2.2, 0, 1))
    P = C + ((0.5 * c * u + off)[:, None]) * chord + ((0.5 * th * v * lim)[:, None]) * normal
    return P * np.array([side, 1.0, 1.0])


def tail_xyz(t):
    y0, z0 = p['tail_root']; a = math.radians(p['tail_pitch'])
    d = np.array([0.0, math.cos(a), math.sin(a)])
    t = np.atleast_1d(np.asarray(t, float))
    return np.array([0.0, y0, z0])[None, :] + ((t - 0.25 * (1 - t)) * p['tail_L'])[:, None] * d[None, :]


EYE_T = 0.215


def eye_center(side=1.0):
    w, zt, zb = head_station(p, np.array([EYE_T]))
    return np.array([side * 0.93 * w[0], p['head_y0'] + EYE_T * p['head_L'], zb[0] + 0.69 * (zt[0] - zb[0])])


# =====================================================================================
# 4. PASS 01 -- SKELETON  (every bone its own object, ivory clay)
# =====================================================================================
BONES = []     # dicts: name, verts, faces, rig


def _frame_from(d, hint=(0, 0, 1)):
    d = d / (np.linalg.norm(d) + 1e-12)
    h = np.asarray(hint, float)
    if abs(np.dot(h, d)) > 0.95:
        h = np.array([1.0, 0, 0])
    u = np.cross(h, d); u /= np.linalg.norm(u)
    v = np.cross(d, u)
    return d, u, v


def long_bone(a, b, ra, rb, shaft=0.55, flat=1.0, hint=(0, 0, 1), I=10, J=10, bow=0.0):
    a = np.asarray(a, float); b = np.asarray(b, float)
    d, u, v = _frame_from(b - a, hint)
    t = np.linspace(0, 1, I)
    r = (ra + (rb - ra) * t) * (shaft + (1 - shaft) * np.abs(2 * t - 1) ** 1.6) * cap(t, 0.10) * cap(1 - t, 0.10)
    ph = np.linspace(0, 2 * np.pi, J, endpoint=False)
    C = a[None, :] + t[:, None] * (b - a)[None, :] + (bow * np.sin(np.pi * t))[:, None] * v[None, :]
    P = (C[:, None, :] + (r[:, None] * np.cos(ph)[None, :])[:, :, None] * u[None, None, :]
         + (flat * r[:, None] * np.sin(ph)[None, :])[:, :, None] * v[None, None, :])
    return loft_arrays(P)


def strap_bone(path, normals, width, thick, J=10, endcap=0.08):
    path = np.asarray(path, float); K = len(path)
    tang = np.gradient(path, axis=0); tang = _norm(tang)
    nrm = _norm(np.asarray(normals, float) - np.sum(normals * tang, axis=1, keepdims=True) * tang)
    bin_ = np.cross(tang, nrm)
    t = np.linspace(0, 1, K)
    e = cap(t, endcap) * cap(1 - t, endcap)
    ph = np.linspace(0, 2 * np.pi, J, endpoint=False)
    wd = (np.asarray(width) * np.ones(K)) * e; tk = (np.asarray(thick) * np.ones(K)) * np.sqrt(np.maximum(e, 1e-3))
    P = (path[:, None, :] + (0.5 * wd[:, None] * spow(np.cos(ph), 0.8)[None, :])[:, :, None] * bin_[:, None, :]
         + (0.5 * tk[:, None] * np.sin(ph)[None, :])[:, :, None] * nrm[:, None, :])
    return loft_arrays(P)


def ellipsoid(c, r, axes=None, I=7, J=10):
    c = np.asarray(c, float)
    A = np.eye(3) if axes is None else np.asarray(axes, float)
    th = np.linspace(0.12, np.pi - 0.12, I); ph = np.linspace(0, 2 * np.pi, J, endpoint=False)
    L = np.stack([np.sin(th)[:, None] * np.cos(ph)[None, :] * r[0], np.sin(th)[:, None] * np.sin(ph)[None, :] * r[1],
                  np.cos(th)[:, None] * np.ones(J)[None, :] * r[2]], axis=2)
    return loft_arrays(c[None, None, :] + L @ A)


def torus(c, R, r, axes, I=16, J=8):
    c = np.asarray(c, float); A = np.asarray(axes, float)
    th = np.linspace(0, 2 * np.pi, I, endpoint=False); ph = np.linspace(0, 2 * np.pi, J, endpoint=False)
    L = np.stack([(R + r * np.cos(ph))[None, :] * np.cos(th)[:, None], (R + r * np.cos(ph))[None, :] * np.sin(th)[:, None],
                  (r * np.sin(ph))[None, :] * np.ones(I)[:, None]], axis=2)
    P = c[None, None, :] + L @ A
    v = P.reshape(-1, 3)
    i = np.arange(I)[:, None]; j = np.arange(J)[None, :]
    f = np.stack([i * J + j, i * J + (j + 1) % J, ((i + 1) % I) * J + (j + 1) % J, ((i + 1) % I) * J + j], axis=2).reshape(-1, 4)
    return v, f


def star_plate(c, r_body, r_ray, n_rays, thick, rot=0.0, seed=0, sx=1.0, sy=1.0):
    """Plastron plate: a thick flat core with spiky rays radiating in the XY plane."""
    rng = np.random.default_rng(seed)
    parts = [ellipsoid(c, (r_body * sx, r_body * sy, thick * 0.5), I=6, J=12)]
    for k in range(n_rays):
        a = rot + 2 * np.pi * k / n_rays + rng.uniform(-0.18, 0.18)
        L = r_ray * rng.uniform(0.75, 1.25)
        d = np.array([np.cos(a) * sx, np.sin(a) * sy, 0.0])
        a0 = np.asarray(c) + d * r_body * 0.55; b0 = np.asarray(c) + d * (r_body * 0.8 + L)
        parts.append(long_bone(a0, b0, thick * 0.9, thick * 0.22, shaft=1.0, flat=0.45, hint=(0, 0, 1), I=6, J=8))
    return join_arrays(parts)


def add_bone(name, arrays, rig='root', mirror=False):
    v, f = arrays
    if mirror:
        v = v * np.array([-1.0, 1.0, 1.0]); f = f[:, ::-1]
    BONES.append(dict(name=name, v=v, f=f, rig=rig))


def build_skeleton_data():
    hl = p['head_L']; y0 = p['head_y0']
    K = K_SCALE

    def hy(t):
        return y0 + t * hl
    # ---------------- skull ----------------
    I, J = 26, 28
    t = np.linspace(0.075, 0.50, I); ph = np.linspace(0, 2 * np.pi, J, endpoint=False)
    w, zt, zb = head_station(p, t)
    zmouth = zb + 0.36 * (zt - zb)
    e = cap((t - t[0]) / (t[-1] - t[0]), 0.10) * cap(1 - (t - t[0]) / (t[-1] - t[0]), 0.16)
    zm = 0.5 * (zt + zmouth) - 0.01; hh = (0.5 * (zt - zmouth) - 0.035) * e; ww = (w - 0.04) * e
    X = ww[:, None] * spow(np.cos(ph), 0.8)[None, :]
    Z = zm[:, None] + hh[:, None] * spow(np.sin(ph), 0.85)[None, :]
    Y = hy(t)[:, None] * np.ones((1, J))
    S = np.stack([X, Y, Z], axis=2)
    for sd in (1.0, -1.0):            # press the orbits and the temporal hollows in
        ec = eye_center(sd)
        d = np.linalg.norm(S - ec[None, None, :], axis=2)
        S[:, :, 0] -= sd * 0.085 * K * np.exp(-(d / (0.085 * K)) ** 2)
        tc = ec + np.array([0.0, 0.23 * K, 0.02 * K])
        d = np.linalg.norm(S - tc[None, None, :], axis=2)
        S[:, :, 0] -= sd * 0.035 * K * np.exp(-(d / (0.10 * K)) ** 2)
    nar = np.array([0.0, hy(0.10), np.interp(0.10, t, zt) - 0.02])
    d = np.linalg.norm(S - nar[None, None, :], axis=2)
    S[:, :, 2] -= 0.04 * K * np.exp(-(d / (0.06 * K)) ** 2)
    add_bone("skull_cranium", loft_arrays(S), 'head')
    # hooked upper beak (premaxilla): arcs forward and down past the lower jaw
    wf, ztf, zbf = head_station(p, np.array([0.10, 0.04]))
    b0 = np.array([0.0, hy(0.13), 0.5 * (ztf[0] + zbf[0]) + 0.05 * K])
    b1 = np.array([0.0, hy(0.035), zbf[1] + 0.06 * K])
    tt = np.linspace(0, 1, 14)
    ctrl = np.array([0.0, hy(0.015), b0[2] + 0.02 * K])
    path = ((1 - tt) ** 2)[:, None] * b0 + (2 * (1 - tt) * tt)[:, None] * ctrl + (tt ** 2)[:, None] * b1
    nrm = np.tile(np.array([[1.0, 0, 0]]), (14, 1))
    wd = np.interp(tt, [0, 0.5, 1], [0.20, 0.14, 0.03]) * K
    tk = np.interp(tt, [0, 0.5, 1], [0.20, 0.13, 0.03]) * K
    add_bone("skull_beak", strap_bone(path, nrm, wd, tk, J=12, endcap=0.05), 'head')
    # lower jaw: U-shaped strap
    tj = np.concatenate([np.linspace(0.43, 0.075, 12), np.linspace(0.075, 0.43, 12)[1:]])
    sdj = np.concatenate([np.ones(12), -np.ones(11)])
    wj, ztj, zbj = head_station(p, tj)
    frac = np.clip((0.43 - tj) / 0.355, 0, 1)                       # 0 at joint, 1 at chin
    xj = sdj * (wj - 0.05 * K) * np.cos(frac * np.pi / 2) ** 0.7
    zj = zbj + (0.05 + 0.10 * (1 - frac)) * K * 1.0 + 0.02 * K
    pathj = np.stack([xj, hy(tj) + 0.0, zj], axis=1)
    nj = np.stack([sdj * np.cos(frac * np.pi / 2), -np.sin(frac * np.pi / 2), np.zeros_like(frac)], axis=1) + 1e-6
    add_bone("skull_mandible", strap_bone(pathj, nj, (0.075 + 0.05 * (1 - frac)) * K, 0.035 * K, J=10, endcap=0.03), 'head')
    for sd, nm in ((1.0, 'L'), (-1.0, 'R')):
        ec = eye_center(sd) - np.array([sd * 0.045 * K, 0, 0])
        add_bone(f"skull_sclerotic_ring.{nm}", torus(ec, 0.05 * K, 0.011 * K, [[0, 1, 0], [0, 0, 1], [1, 0, 0]]), 'head')
        wq, ztq, zbq = head_station(p, np.array([0.44]))
        q = np.array([sd * (wq[0] - 0.07 * K), hy(0.44), zbq[0] + 0.2 * (ztq[0] - zbq[0])])
        add_bone(f"skull_quadrate.{nm}", ellipsoid(q, (0.04 * K, 0.05 * K, 0.07 * K)), 'head')
        h0 = np.array([sd * 0.09 * K, hy(0.30), zbq[0] + 0.07 * K]); h1 = np.array([sd * 0.14 * K, hy(0.52), zbq[0] + 0.09 * K])
        add_bone(f"hyoid.{nm}", long_bone(h0, h1, 0.016 * K, 0.014 * K, bow=-0.02), 'head')
    wo, zto, zbo = head_station(p, np.array([0.50]))
    add_bone("skull_occipital", ellipsoid([0, hy(0.505), zbo[0] + 0.60 * (zto[0] - zbo[0])], (0.07 * K, 0.05 * K, 0.06 * K)), 'head')

    # ---------------- vertebral column ----------------
    def vertebra(c, d, r, lng, spine_h, proc_w):
        d, u, v = _frame_from(np.asarray(d, float), (0, 0, 1))
        parts = [long_bone(c - d * lng * 0.5, c + d * lng * 0.5, r, r, shaft=0.82, I=7, J=10)]
        if spine_h > 0:
            parts.append(long_bone(c + v * r * 0.5, c + v * (r + spine_h) - d * lng * 0.15, r * 0.55, r * 0.35, shaft=1.0, flat=0.5, hint=d, I=5, J=8))
        if proc_w > 0:
            for sd in (1, -1):
                parts.append(long_bone(c + sd * u * r * 0.6, c + sd * u * (r + proc_w), r * 0.4, r * 0.25, shaft=1.0, I=5, J=6))
        return join_arrays(parts)
    # neck: from the skull to under the front of the shell
    n_c = 8
    wn, ztn, zbn = head_station(p, np.array([0.53]))
    c_a = np.array([0, hy(0.53), zbn[0] + 0.58 * (ztn[0] - zbn[0])])
    bw, bzr, bzt, bzb = body_station(p, np.array([0.13]))
    c_b = np.array([0, -0.5 * p['body_L'] + 0.13 * p['body_L'], bzt[0] - 0.17 * K])
    for i in range(n_c):
        f0 = (i + 0.5) / n_c
        c = c_a + (c_b - c_a) * f0 + np.array([0, 0, -0.03 * K * np.sin(np.pi * f0)])
        add_bone(f"cervical_{i + 1:02d}", vertebra(c, c_b - c_a, 0.05 * K, np.linalg.norm(c_b - c_a) / n_c * 0.82, 0.035 * K, 0.04 * K),
                 'neck' if i < 6 else 'root')
    n_d = 10
    sd_ = np.linspace(0.17, 0.87, n_d)
    w_, zr_, zt_, zb_ = body_station(p, sd_)
    yd = -0.5 * p['body_L'] + sd_ * p['body_L']
    dz = np.gradient(zt_, yd)
    for i in range(n_d):
        c = np.array([0, yd[i], zt_[i] - 0.125 * K])
        add_bone(f"dorsal_{i + 1:02d}", vertebra(c, (0, 1, dz[i]), 0.05 * K, (yd[1] - yd[0]) * 0.8, 0.0, 0.05 * K), 'root')
    for i in range(n_d):          # neural plates on the midline
        c = np.array([0, yd[i], zt_[i] - 0.055 * K])
        ax = np.array([[1, 0, 0], [0, 1, dz[i]], [0, -dz[i], 1]], float); ax /= np.linalg.norm(ax, axis=1, keepdims=True)
        add_bone(f"neural_plate_{i + 1:02d}", ellipsoid(c, (0.075 * K, (yd[1] - yd[0]) * 0.40, 0.022 * K), ax), 'root')
    # ---------------- ribs: broad flat straps under the leathery carapace ----------------
    for i in range(n_d):
        xi = np.linspace(0.07, 0.90, 18)
        fan = (sd_[i] - 0.5) * 0.30 * K
        s_path = sd_[i] + fan * (xi ** 1.5) / p['body_L']
        for sdn, nm in ((1.0, 'L'), (-1.0, 'R')):
            pts = body_xyz(s_path, sdn * xi, True, inset=0.06 * K)
            pts[:, 2] -= 0.005
            n0 = np.zeros_like(pts); n0[:, 2] = 1.0; n0[:, 0] = sdn * 0.5 * xi
            wd = np.interp(xi, [0.07, 0.25, 0.7, 0.9], [0.09, 0.155, 0.10, 0.045]) * K * (0.85 + 0.3 * np.sin(np.pi * (i + 0.5) / n_d))
            add_bone(f"rib_{i + 1:02d}.{nm}", strap_bone(pts, n0, wd, 0.032 * K, J=10, endcap=0.05), 'root')
    # ---------------- peripheral ring (rim of the shell) ----------------
    n_p = 11
    edges = np.linspace(0.05, 0.955, n_p + 1)
    for k in range(n_p):
        ss = np.linspace(edges[k] + 0.006, edges[k + 1] - 0.006, 7)
        for sdn, nm in ((1.0, 'L'), (-1.0, 'R')):
            pts = body_xyz(ss, sdn * 0.955 * np.ones_like(ss), True, inset=0.05 * K)
            pts[:, 2] = body_station(p, ss)[1] + 0.012 * K
            n0 = np.zeros_like(pts); n0[:, 2] = 1.0
            add_bone(f"peripheral_{k + 1:02d}.{nm}", strap_bone(pts, n0, 0.085 * K, 0.04 * K, J=8, endcap=0.12), 'root')
    nu = body_xyz(np.array([0.045] * 7), np.linspace(-0.55, 0.55, 7), True, inset=0.05 * K)
    add_bone("nuchal", strap_bone(nu, np.tile([[0, -0.3, 1.0]], (7, 1)), 0.14 * K, 0.04 * K, J=8), 'root')
    py = body_xyz(np.array([0.955] * 5), np.linspace(-0.6, 0.6, 5), True, inset=0.035 * K)
    add_bone("pygal", strap_bone(py, np.tile([[0, 0.3, 1.0]], (5, 1)), 0.10 * K, 0.035 * K, J=8), 'root')
    # ---------------- plastron: star-shaped plates with open gaps ----------------
    def belly(s, xfrac):
        q = body_xyz(np.array([s]), np.array([xfrac]), False, inset=0.065 * K)[0]
        return q
    plates = [("epiplastron", 0.20, 0.17, 0.085, 0.10, 6, 0.9, 0.9), ("hyoplastron", 0.36, 0.30, 0.17, 0.17, 9, 1.0, 1.15),
              ("hypoplastron", 0.56, 0.31, 0.17, 0.17, 9, 1.0, 1.15), ("xiphiplastron", 0.735, 0.16, 0.085, 0.11, 6, 0.8, 1.3)]
    for k, (nm, s_, xf, rb, rr, nr, sx, sy) in enumerate(plates):
        for sdn, sn in ((1.0, 'L'), (-1.0, 'R')):
            c = belly(s_, sdn * xf)
            add_bone(f"{nm}.{sn}", star_plate(c, rb * K, rr * K, nr, 0.05 * K, rot=0.3 * sdn, seed=k * 2 + (sdn > 0), sx=sx, sy=sy), 'root')
    c = belly(0.265, 0.0)
    add_bone("entoplastron", join_arrays([long_bone(c + [-0.16 * K, 0, 0], c + [0.16 * K, 0, 0], 0.03 * K, 0.03 * K, flat=0.6),
                                          long_bone(c, c + [0, 0.30 * K, 0], 0.03 * K, 0.012 * K, flat=0.6)]), 'root')
    # ---------------- limbs ----------------
    def limb(pre, sd, sn, front):
        nm = 'front' if front else 'rear'
        rg = ('FL', 'RL')[0 if front else 1]

        def pt(t, u, v=0.0):
            return flip_xyz(pre, t, u, v, sd)[0]

        def nrm_at(t):
            return flip_eval(pre, t)[3][0] * np.array([sd, 1, 1])

        def th_at(t):
            return float(flip_eval(pre, t)[5][0])

        def rad(t, want):
            return min(want * K, 0.30 * th_at(t))
        tg = 0.035
        if front:
            seg = dict(hum=(0.04, 0.27), fore=(0.295, 0.47), carp=(0.495, 0.555), meta=(0.585, 0.70), dig0=0.715,
                       ends=[0.83, 0.925, 0.965, 0.94, 0.86], us=[-0.52, -0.27, -0.02, 0.24, 0.50])
        else:
            seg = dict(hum=(0.05, 0.30), fore=(0.325, 0.50), carp=(0.525, 0.585), meta=(0.61, 0.74), dig0=0.755,
                       ends=[0.86, 0.93, 0.955, 0.93, 0.85], us=[-0.55, -0.28, 0.0, 0.28, 0.55])
        a, b = seg['hum']
        add_bone(f"{'humerus' if front else 'femur'}.{sn}",
                 long_bone(pt(a, 0.0), pt(b, 0.0), rad(a, 0.085), rad(b, 0.095), shaft=0.5, flat=0.7, hint=nrm_at(a), I=12, J=12),
                 f"{rg}1.{sn}", False)
        a, b = seg['fore']
        for nm2, u0, u1 in ((('radius', 'ulna') if front else ('tibia', 'fibula'))[0], -0.22, -0.30), \
                           ((('radius', 'ulna') if front else ('tibia', 'fibula'))[1], 0.20, 0.26):
            add_bone(f"{nm2}.{sn}", long_bone(pt(a, u0), pt(b, u1), rad(a, 0.045), rad(b, 0.045), shaft=0.6, flat=0.75, hint=nrm_at(a)),
                     f"{rg}2.{sn}", False)
        a, b = seg['carp']
        rows = ((a, [-0.38, -0.12, 0.14, 0.38]), (b, [-0.42, -0.14, 0.14, 0.42])) if front else ((a, [-0.3, 0.0, 0.3]), (b, [-0.25, 0.25]))
        k = 0
        for tt_, us_ in rows:
            for u_ in us_:
                k += 1
                c = pt(tt_, u_)
                T_, ch_, n_ = (flip_eval(pre, tt_)[i][0] * np.array([sd, 1, 1]) for i in (1, 2, 3))
                r = rad(tt_, 0.036)
                add_bone(f"{'carpal' if front else 'tarsal'}_{k}.{sn}", ellipsoid(c, (r * 1.15, r * 1.15, r * 0.8), np.stack([T_, ch_, n_])),
                         f"{rg}2.{sn}", False)
        a, b = seg['meta']
        for d_ in range(5):
            u_ = seg['us'][d_]
            add_bone(f"{'metacarpal' if front else 'metatarsal'}_{d_ + 1}.{sn}",
                     long_bone(pt(a, u_ * 0.80), pt(b, u_ * 0.92), rad(a, 0.028), rad(b, 0.026), shaft=0.6, flat=0.8, hint=nrm_at(a), I=8, J=8),
                     f"{rg}3.{sn}" if front else f"{rg}2.{sn}", False)
        for d_, nph in enumerate([2, 3, 3, 3, 2]):
            u_ = seg['us'][d_]
            ts = np.linspace(seg['dig0'], seg['ends'][d_], nph + 1)
            for k in range(nph):
                ta, tb = ts[k] + 0.004, ts[k + 1] - 0.004
                ua = u_ * (0.94 - 0.10 * k / nph); ub = u_ * (0.94 - 0.10 * (k + 1) / nph)
                last = (k == nph - 1)
                add_bone(f"{nm}_digit{d_ + 1}_phalanx{k + 1}.{sn}",
                         long_bone(pt(ta, ua), pt(tb, ub), rad(ta, 0.022), rad(tb, 0.008 if last else 0.019), shaft=0.62, flat=0.8,
                                   hint=nrm_at(ta), I=7, J=8),
                         f"{rg}3.{sn}" if front else f"{rg}2.{sn}", False)

    def girdle(sd, sn):
        g = flip_xyz('ff', 0.035, 0.0, 0.0, sd)[0]
        sdors = 0.19
        top = body_xyz(np.array([sdors]), np.array([sd * 0.16]), True, inset=0.13 * K)[0]
        add_bone(f"scapula.{sn}", long_bone(g, top, 0.05 * K, 0.035 * K, shaft=0.7, bow=0.03), 'root')
        bel = body_xyz(np.array([0.19]), np.array([sd * 0.10]), False, inset=0.10 * K)[0]
        add_bone(f"acromion.{sn}", long_bone(g, bel, 0.045 * K, 0.03 * K, shaft=0.7), 'root')
        cor = body_xyz(np.array([0.36]), np.array([sd * 0.12]), False, inset=0.14 * K)[0]
        add_bone(f"coracoid.{sn}", long_bone(g, cor, 0.04 * K, 0.075 * K, shaft=0.6, flat=0.4, hint=(0, 0, 1)), 'root')

    def pelvis(sd, sn):
        hip = flip_xyz('rf', 0.045, 0.0, 0.0, sd)[0]
        top = body_xyz(np.array([0.80]), np.array([sd * 0.10]), True, inset=0.15 * K)[0]
        pub = body_xyz(np.array([0.70]), np.array([sd * 0.14]), False, inset=0.13 * K)[0]
        isc = body_xyz(np.array([0.86]), np.array([sd * 0.10]), False, inset=0.13 * K)[0]
        # the acetabulum sits inside the body, a little in from the root of the rear flipper, so the
        # three pelvic bones stay under the skin (a straight line from the flipper root would cut the belly)
        mid = 0.5 * (top + isc); mid[0] = 0.0
        a_ = hip + 0.42 * (mid - hip)
        add_bone(f"ilium.{sn}", long_bone(a_, top, 0.045 * K, 0.035 * K, shaft=0.7), 'root')
        add_bone(f"pubis.{sn}", long_bone(a_, pub, 0.04 * K, 0.07 * K, shaft=0.6, flat=0.4), 'root')
        add_bone(f"ischium.{sn}", long_bone(a_, isc, 0.04 * K, 0.05 * K, shaft=0.6, flat=0.45), 'root')
    for sd, sn in ((1.0, 'L'), (-1.0, 'R')):
        girdle(sd, sn)
    for sd, sn in ((1.0, 'L'), (-1.0, 'R')):
        limb('ff', sd, sn, True)
    for sd, sn in ((1.0, 'L'), (-1.0, 'R')):
        pelvis(sd, sn)
    for sd, sn in ((1.0, 'L'), (-1.0, 'R')):
        limb('rf', sd, sn, False)
    # ---------------- tail ----------------
    n_t = 10
    c0 = np.array([0, yd[-1] + (yd[1] - yd[0]) * 0.9, zt_[-1] - 0.14 * K])
    tp = tail_xyz(np.linspace(0.12, 0.93, n_t))
    for i in range(n_t):
        f0 = i / (n_t - 1)
        c = tp[i] if i >= 3 else c0 + (tp[3] - c0) * (i / 3.0)
        nxt = tp[min(i + 1, n_t - 1)] if i >= 2 else c0 + (tp[3] - c0) * ((i + 1) / 3.0)
        d = nxt - c if i < n_t - 1 else c - tp[i - 1]
        r = (0.042 - 0.028 * f0) * K
        add_bone(f"caudal_{i + 1:02d}", vertebra(c, d, r, max(np.linalg.norm(d), 0.03) * 0.8, r * 0.6, r * 0.8), 'tail' if i >= 3 else 'root')


def make_skeleton(coll, mat):
    build_skeleton_data()
    objs = []
    for i, b in enumerate(BONES):
        v = b['v'] + OFF
        c = v.mean(axis=0)
        me = mesh_from_arrays("bone_" + b['name'], v - c, b['f'])
        clean_degenerate(me)
        ob = bpy.data.objects.new("B_" + b['name'], me)
        ob.location = c
        ob["stage"] = 1; ob["order"] = i; ob["rig"] = b['rig']
        me.materials.append(mat)
        coll.objects.link(ob)
        objs.append(ob)
    return objs


# =====================================================================================
# 5. PASS 02 -- MUSCLE BLOBS  (terracotta clay balls)
# =====================================================================================
def blob_list():
    """(centre, radii(3), axes(3x3) or None, label) -- sized to sit inside the final skin."""
    K = K_SCALE
    out = []

    def add(c, r, axes=None, label=""):
        out.append((np.asarray(c, float), np.asarray(r, float) if np.ndim(r) else np.array([r, r, r], float), axes, label))
    # head and jaw
    hy = lambda t: p['head_y0'] + t * p['head_L']
    for t_, zf, r_, lab in ((0.13, 0.55, 0.115, "snout"), (0.28, 0.62, 0.20, "brow"), (0.40, 0.45, 0.24, "skull_back")):
        w, zt, zb = head_station(p, np.array([t_]))
        add([0, hy(t_), zb[0] + zf * (zt[0] - zb[0])], min(r_ * K, w[0] * 0.80), label=lab)
    for sd in (1, -1):
        w, zt, zb = head_station(p, np.array([0.38]))
        add([sd * w[0] * 0.50, hy(0.38), zb[0] + 0.42 * (zt[0] - zb[0])], 0.155 * K, label="jaw_muscle")
    w, zt, zb = head_station(p, np.array([0.30]))
    add([0, hy(0.30), zb[0] + 0.20 * (zt[0] - zb[0])], 0.12 * K, label="throat")
    for t_ in (0.53, 0.66, 0.80, 0.93):
        w, zt, zb = head_station(p, np.array([t_]))
        add([0, hy(t_), 0.5 * (zt[0] + zb[0])], [w[0] * 0.86, 0.14 * K, 0.42 * (zt[0] - zb[0])], label="neck")
    # body cavity: big central masses + flank fat
    for s_ in (0.16, 0.30, 0.44, 0.58, 0.72, 0.85):
        w, zr, zt, zb = body_station(p, np.array([s_]))
        y = -0.5 * p['body_L'] + s_ * p['body_L']
        add([0, y, 0.5 * (zt[0] + zb[0]) - 0.02], [w[0] * 0.50, 0.25 * K, 0.40 * (zt[0] - zb[0])], label="body_core")
        for sd in (1, -1):
            add([sd * w[0] * 0.56, y + 0.05, zr[0] + 0.10 * (zt[0] - zr[0]) - 0.03], [w[0] * 0.27, 0.22 * K, min(0.30 * (zt[0] - zb[0]), w[0] * 0.33)], label="flank")
    for s_ in (0.26, 0.50, 0.70):
        w, zr, zt, zb = body_station(p, np.array([s_]))
        y = -0.5 * p['body_L'] + s_ * p['body_L']
        add([0, y, zb[0] + 0.21 * (zt[0] - zb[0])], [w[0] * 0.45, 0.24 * K, 0.17 * (zt[0] - zb[0])], label="belly_fat")
    # flippers
    for pre, ts, lab in (('ff', (0.06, 0.20, 0.34, 0.48, 0.62, 0.76, 0.89), "flipper_muscle"), ('rf', (0.10, 0.34, 0.58, 0.80), "rear_flipper")):
        for sd in (1.0, -1.0):
            for t_ in ts:
                C, T, ch, nr, c, th, off = flip_eval(pre, t_)
                M = np.array([sd, 1.0, 1.0])
                cen = (C[0] + off[0] * ch[0]) * M
                L = np.linalg.norm(np.array(p[pre + '_tip']) - np.array(p[pre + '_root']))
                add(cen, [0.085 * L, 0.40 * c[0], 0.40 * th[0]], np.stack([T[0] * M, ch[0] * M, nr[0] * M]), lab)
    for sd in (1.0, -1.0):       # shoulder and hip masses
        g = flip_xyz('ff', 0.0, 0.0, 0.0, sd)[0]
        add(g + np.array([-sd * 0.16 * K, 0.10 * K, 0.10 * K]), 0.25 * K, label="shoulder")
        add(g + np.array([-sd * 0.30 * K, 0.28 * K, 0.02 * K]), 0.22 * K, label="pectoral")
        h = flip_xyz('rf', 0.0, 0.0, 0.0, sd)[0]
        add(h + np.array([-sd * 0.02 * K, -0.10 * K, 0.04 * K]), 0.17 * K, label="hip")
    tp = tail_xyz(np.array([0.05, 0.40, 0.72]))
    for q, r_ in zip(tp, (0.105, 0.075, 0.045)):
        add(q, r_ * K, label="tail")
    return out


def make_blobs(coll, mat):
    blobs = blob_list()
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
    me = bpy.data.meshes.new("blob_ball"); bm.to_mesh(me); bm.free()
    for poly in me.polygons:
        poly.use_smooth = True
    me.materials.append(mat)
    objs = []
    for i, (c, r, axes, label) in enumerate(blobs):
        ob = bpy.data.objects.new(f"M_{i:02d}_{label}", me)      # shared mesh = instanced
        ob.location = c + OFF
        ob.scale = r
        if axes is not None:
            R = Matrix(np.asarray(axes).T.tolist())
            if R.determinant() < 0:
                R = Matrix((np.asarray(axes) * np.array([[1], [1], [-1]])).T.tolist())
            ob.rotation_euler = R.to_euler()
        ob["stage"] = 2; ob["order"] = i
        coll.objects.link(ob)
        objs.append(ob)
    return objs, blobs


# =====================================================================================
# 6. STUDIO, LIGHTS, CAMERA, RENDER SETTINGS
# =====================================================================================
def setup_render(scene):
    r = scene.render
    try:
        r.engine = 'BLENDER_EEVEE'
    except Exception:
        r.engine = 'BLENDER_EEVEE_NEXT'
    r.resolution_x, r.resolution_y, r.resolution_percentage = 1080, 1350, 100
    r.fps = FPS
    scene.frame_start, scene.frame_end = 0, NFRAMES - 1
    r.image_settings.file_format = 'PNG'
    r.image_settings.color_mode = 'RGB'
    r.film_transparent = False
    ee = scene.eevee
    for k, v in dict(taa_render_samples=20, taa_samples=8, use_shadows=True, use_volumetric_shadows=True,
                     volumetric_tile_size='8', volumetric_samples=48, volumetric_start=0.5, volumetric_end=60.0,
                     volumetric_sample_distribution=0.7, use_raytracing=False, shadow_ray_count=2, shadow_step_count=6,
                     use_gtao=True, light_threshold=0.01).items():
        try:
            setattr(ee, k, v)
        except Exception as ex:
            log("eevee setting skipped:", k, ex)
    vs = scene.view_settings
    try:
        vs.view_transform = 'AgX'
        vs.look = 'AgX - Medium High Contrast'
    except Exception as ex:
        log("view transform:", ex)
    vs.exposure = 0.0


def add_light(coll, name, kind, loc, target, energy, color, size=1.0, spot=None):
    ld = bpy.data.lights.new(name, kind)
    ld.energy = energy; ld.color = color
    if kind == 'AREA':
        ld.shape = 'DISK'; ld.size = size
    elif kind == 'SPOT':
        ld.spot_size = math.radians(spot or 60); ld.spot_blend = 0.6; ld.shadow_soft_size = size
    elif kind == 'SUN':
        ld.angle = math.radians(size)
    ob = bpy.data.objects.new(name, ld)
    ob.location = loc
    d = Vector(target) - Vector(loc)
    ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    coll.objects.link(ob)
    return ob


def make_studio(coll):
    out = {}
    # ---- round dark wooden base ----
    prof = [(0.0, 0.0), (0.96, 0.0), (0.985, 0.012), (0.985, 0.075), (0.955, 0.10), (0.0, 0.10)]
    J = 96
    ph = np.linspace(0, 2 * np.pi, J, endpoint=False)
    v = np.array([[r * np.cos(a), r * np.sin(a), z] for (r, z) in prof[1:-1] for a in ph])
    f = grid_faces(len(prof) - 2, J)
    n = len(v)
    v = np.concatenate([v, [[0, 0, 0.0], [0, 0, 0.10]]])
    j = np.arange(J)
    caps = np.concatenate([np.stack([np.full(J, n), (j + 1) % J, j, np.full(J, n)], axis=1),
                           np.stack([np.full(J, n + 1), (len(prof) - 3) * J + j, (len(prof) - 3) * J + (j + 1) % J, np.full(J, n + 1)], axis=1)])
    me = mesh_from_arrays("base_disc", v, np.concatenate([f, caps]), smooth=False)
    clean_degenerate(me)
    for poly in me.polygons:
        poly.use_smooth = False
    base = bpy.data.objects.new("ARMATURE_base", me); coll.objects.link(base)
    m, nt, o = new_material("wood_dark")
    tc = nt.new('ShaderNodeTexCoord')
    mp = nt.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (1.0, 9.0, 1.0)
    nt.link(tc.outputs['Object'], mp.inputs['Vector'])
    grain, _ = nt.noise(mp.outputs[0], 7.0, 5.0, 0.6, 1.2)
    fine, _ = nt.noise(mp.outputs[0], 60.0, 2.0, 0.5)
    col = nt.ramp(grain, [(0.25, (0.030, 0.016, 0.009)), (0.75, (0.085, 0.044, 0.022))])
    bs = nt.new('ShaderNodeBsdfPrincipled')
    nt.link(col, bs.inputs['Base Color'])
    nt.setin(bs, 'Roughness', nt.math('ADD', nt.math('MULTIPLY', fine, 0.20), 0.56))
    bs.inputs['Coat Weight'].default_value = 0.0; bs.inputs['Specular IOR Level'].default_value = 0.22
    bmp = nt.new('ShaderNodeBump'); bmp.inputs['Strength'].default_value = 0.15
    nt.link(grain, bmp.inputs['Height']); nt.link(bmp.outputs[0], bs.inputs['Normal'])
    nt.link(fade_value(nt, 'studio'), bs.inputs['Alpha'])
    nt.link(bs.outputs[0], o.inputs[0])
    me.materials.append(m)
    # ---- black metal rod (+ collar) ----
    bw, bzr, bzt, bzb = body_station(p, np.array([0.5]))
    top = Z_BODY + float(bzt[0]) - 0.16 * K_SCALE
    parts = []
    for (r0, z0, z1) in ((0.028, 0.09, top), (0.075, 0.10, 0.16), (0.045, 0.16, 0.21)):
        ph = np.linspace(0, 2 * np.pi, 24, endpoint=False)
        P = np.array([[[r0 * np.cos(a), r0 * np.sin(a), z] for a in ph] for z in (z0, z1)])
        parts.append(loft_arrays(P))
    v, f = join_arrays(parts)
    me = mesh_from_arrays("rod", v, f); clean_degenerate(me)
    rod = bpy.data.objects.new("ARMATURE_rod", me); coll.objects.link(rod)
    m, nt, o = new_material("black_metal")
    bs = nt.new('ShaderNodeBsdfPrincipled')
    bs.inputs['Base Color'].default_value = (0.012, 0.012, 0.014, 1); bs.inputs['Metallic'].default_value = 1.0
    sc, _ = nt.noise(obj_coord(nt, False), 90.0, 2.0, 0.5)
    nt.setin(bs, 'Roughness', nt.math('ADD', nt.math('MULTIPLY', sc, 0.2), 0.27))
    nt.link(fade_value(nt, 'studio'), bs.inputs['Alpha'])
    nt.link(bs.outputs[0], o.inputs[0])
    me.materials.append(m)
    # ---- cyclorama (floor + curved wall), deep charcoal ----
    Rf, Rc, Hw = 15.0, 6.0, 16.0
    prof = [(0.0, 0.0)] + [(r, 0.0) for r in np.linspace(1.5, Rf, 10)]
    prof += [(Rf + Rc * np.sin(a), Rc - Rc * np.cos(a)) for a in np.linspace(0.08, np.pi / 2, 14)]
    prof += [(Rf + Rc, z) for z in np.linspace(Rc + 1.0, Hw, 6)]
    J = 96
    ph = np.linspace(0, 2 * np.pi, J, endpoint=False)
    v = np.array([[r * np.cos(a), r * np.sin(a), z] for (r, z) in prof[1:] for a in ph])
    f = grid_faces(len(prof) - 1, J)[:, ::-1]
    n = len(v); v = np.concatenate([v, [[0, 0, 0.0]]]); j = np.arange(J)
    f = np.concatenate([f, np.stack([np.full(J, n), j, (j + 1) % J, np.full(J, n)], axis=1)])
    me = mesh_from_arrays("cyc", v, f); clean_degenerate(me)
    cyc = bpy.data.objects.new("STUDIO_cyclorama", me); coll.objects.link(cyc)
    m, nt, o = new_material("charcoal_paper")
    bs = nt.new('ShaderNodeBsdfPrincipled')
    nz, _ = nt.noise(obj_coord(nt, False), 1.5, 3.0, 0.6)
    nt.link(nt.mixc(nz, (0.030, 0.030, 0.033, 1), (0.040, 0.040, 0.043, 1)), bs.inputs['Base Color'])
    bs.inputs['Roughness'].default_value = 1.0; bs.inputs['Specular IOR Level'].default_value = 0.0
    bs.inputs['Emission Color'].default_value = (0.05, 0.05, 0.056, 1); bs.inputs['Emission Strength'].default_value = 0.45
    nt.link(fade_value(nt, 'studio'), bs.inputs['Alpha'])
    nt.link(bs.outputs[0], o.inputs[0])
    me.materials.append(m)
    out.update(base=base, rod=rod, cyc=cyc)
    # ---- lights ----
    tgt = (0, 0, 1.45)
    out['key'] = add_light(coll, "LIGHT_key_warm", 'AREA', (-6.5, -7.5, 7.5), tgt, 2100, (1.0, 0.78, 0.56), size=5.0)
    out['rim'] = add_light(coll, "LIGHT_rim_cool", 'AREA', (6.0, 7.5, 5.5), tgt, 2400, (0.50, 0.72, 1.0), size=3.0)
    out['fill'] = add_light(coll, "LIGHT_fill", 'AREA', (6.0, -6.0, 4.0), tgt, 260, (0.85, 0.9, 1.0), size=8.0)
    out['wash'] = add_light(coll, "LIGHT_backdrop_wash", 'AREA', (0, 0, 15.0), (0, 0, 0), 1500, (1.0, 0.95, 0.9), size=30.0)
    out['wash'].data.specular_factor = 0.0
    return out


def make_world(scene):
    w = bpy.data.worlds.new("World"); scene.world = w
    w.use_nodes = True
    nt = NT(w.node_tree); nt.nodes.clear()
    out = nt.new('ShaderNodeOutputWorld')
    sea = nt.value(0.0, "sea")
    tc = nt.new('ShaderNodeTexCoord')
    sep = nt.new('ShaderNodeSeparateXYZ'); nt.link(tc.outputs['Generated'], sep.inputs[0])
    up = nt.math('ADD', nt.math('MULTIPLY', sep.outputs[2], 0.5), 0.5, clamp=True)
    grad = nt.ramp(up, [(0.15, (0.002, 0.018, 0.050)), (0.35, (0.006, 0.060, 0.130)), (0.50, (0.016, 0.135, 0.245)),
                        (0.66, (0.07, 0.36, 0.52)), (0.82, (0.40, 0.85, 0.98))])
    col = nt.mixc(sea.outputs[0], (0.016, 0.016, 0.018, 1), grad)
    bg = nt.new('ShaderNodeBackground'); nt.link(col, bg.inputs['Color']); bg.inputs['Strength'].default_value = 1.0
    nt.link(bg.outputs[0], out.inputs['Surface'])
    return w


CAM_KEYS = None


def camera_schedule(focus_head, focus_flip_a, focus_flip_b):
    """Per-frame camera state: one continuous move, no cuts."""
    C1 = np.array([0.0, -0.15, 1.30]); C2 = np.array([0.0, -0.20, Z_BODY - 0.25])
    D = 11.6
    keys = [  # t, az, el, dist, target, lens, fstop
        (0.0, -40, 15, D, C1, 50, 8.0), (1.0, -40, 15, D, C1, 50, 8.0), (7.0, 0, 15, D, C1, 50, 8.0),
        (10.5, 30, 12, D, C1, 50, 8.0), (13.0, 60, 10, D, C1, 50, 8.0),
        (14.4, 47, 6, 4.9, focus_head, 85, 2.4), (16.5, 25, 5, 4.4, focus_head, 85, 2.0),
        (17.7, 29, 15, 5.4, focus_flip_a, 62, 3.2), (19.0, 34, 17, 6.6, focus_flip_b, 50, 4.5),
        (20.0, 37.5, 12, 9.6, C2 + np.array([0.3, -0.3, 0.0]), 50, 5.6), (21.0, 40, 8, D, C2, 50, 6.3), (28.0, 400, 20, D, C2, 50, 6.3), (30.0, 400, 3.0, 10.2, C2 + np.array([0.15, -0.3, 0.1]), 50, 5.6),
    ]
    tk = np.array([k[0] for k in keys])
    f = np.arange(NFRAMES) / FPS
    cols = []
    for vals in (np.array([k[1] for k in keys], float), np.array([k[2] for k in keys], float), np.array([k[3] for k in keys], float),
                 np.array([k[4][0] for k in keys]), np.array([k[4][1] for k in keys]), np.array([k[4][2] for k in keys]),
                 np.array([k[5] for k in keys], float), np.array([k[6] for k in keys], float)):
        cols.append(np.interp(f, tk, vals))
    A = np.stack(cols, axis=1)
    # smooth every channel (C1 continuous motion); keeps the orbit at constant speed in its interior
    R = 9
    for _ in range(2):
        pad = np.concatenate([np.repeat(A[:1], R, 0), A, np.repeat(A[-1:], R, 0)])
        cs = np.cumsum(np.concatenate([np.zeros((1, A.shape[1])), pad]), axis=0)
        A = (cs[2 * R + 1:] - cs[:-(2 * R + 1)]) / (2 * R + 1)
    return A


def cam_pose(row):
    az, el, dist, tx, ty, tz, lens, fstop = row
    a = math.radians(az); e = math.radians(el)
    tgt = Vector((tx, ty, tz))
    loc = tgt + Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * dist
    rot = (tgt - loc).to_track_quat('-Z', 'Y').to_euler()
    return loc, rot


def make_camera(coll, sched):
    cd = bpy.data.cameras.new("CAM")
    cd.sensor_width = 36; cd.sensor_fit = 'VERTICAL'; cd.sensor_height = 36.0
    cd.clip_start = 0.1; cd.clip_end = 200
    cd.dof.use_dof = True
    cam = bpy.data.objects.new("CAM", cd); coll.objects.link(cam)
    cam.rotation_mode = 'XYZ'
    prev = None
    locs, rots = [], []
    for fi in range(NFRAMES):
        loc, rot = cam_pose(sched[fi])
        if prev is not None:          # keep euler continuous
            rot.make_compatible(prev)
        prev = rot.copy()
        locs.append((fi, tuple(loc))); rots.append((fi, tuple(rot)))
    set_keys_vec(cam, "location", locs); set_keys_vec(cam, "rotation_euler", rots)
    set_keys(cd, "lens", [(fi, sched[fi][6]) for fi in range(NFRAMES)])
    set_keys(cd, "dof.focus_distance", [(fi, sched[fi][2]) for fi in range(NFRAMES)])
    set_keys(cd, "dof.aperture_fstop", [(fi, sched[fi][7]) for fi in range(NFRAMES)])
    cam.location = locs[0][1]; cam.rotation_euler = rots[0][1]
    cd.lens = sched[0][6]; cd.dof.focus_distance = sched[0][2]; cd.dof.aperture_fstop = sched[0][7]
    return cam


def render_still(scene, path, frame=None, pct=100):
    if frame is not None:
        scene.frame_set(frame)
    scene.render.resolution_percentage = pct
    scene.render.filepath = path
    t = time.time()
    bpy.ops.render.render(write_still=True)
    scene.render.resolution_percentage = 100
    log("rendered", os.path.basename(path), "in %.1fs" % (time.time() - t))


# =====================================================================================
# 7. PASS 03 -- ONE CLAY MESH  (voxel remesh of blobs + hull), numpy sculpt engine
# =====================================================================================
PART_ID = {'body': 0, 'head': 1, 'ffL': 2, 'ffR': 3, 'rfL': 4, 'rfR': 5, 'tail': 6}


def voxel_union(arrays, voxel, name="union"):
    v, f = join_arrays(arrays)
    me = mesh_from_arrays(name + "_src", v, f)
    clean_degenerate(me)
    tmp = bpy.data.objects.new(name + "_tmp", me)
    bpy.context.scene.collection.objects.link(tmp)
    mod = tmp.modifiers.new("remesh", 'REMESH')
    mod.mode = 'VOXEL'; mod.voxel_size = voxel; mod.adaptivity = 0.0; mod.use_smooth_shade = True
    dg = bpy.context.evaluated_depsgraph_get()
    out = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp); bpy.data.meshes.remove(me)
    return out


def mesh_arrays(me):
    n = len(me.vertices)
    co = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", co)
    e = np.empty(len(me.edges) * 2, np.int32); me.edges.foreach_get("vertices", e)
    lt = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get("loop_total", lt)
    lv = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", lv)
    assert (lt == 4).all(), "voxel remesh is expected to give quads only"
    return co.reshape(-1, 3).astype(np.float64), e.reshape(-1, 2), lv.reshape(-1, 4)


def vnormals(co, quads):
    a, b, c, d = (co[quads[:, i]] for i in range(4))
    fn = np.cross(c - a, d - b)
    n = np.zeros_like(co)
    for i in range(4):
        for k in range(3):
            n[:, k] += np.bincount(quads[:, i], weights=fn[:, k], minlength=len(co))
    return n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-20)


def laplacian(co, e, iters, lam=0.5, w=None):
    n = len(co)
    deg = (np.bincount(e[:, 0], minlength=n) + np.bincount(e[:, 1], minlength=n)).astype(np.float64)
    deg[deg == 0] = 1
    co = co.copy()
    for _ in range(iters):
        acc = np.empty_like(co)
        for k in range(3):
            acc[:, k] = (np.bincount(e[:, 0], weights=co[e[:, 1], k], minlength=n)
                         + np.bincount(e[:, 1], weights=co[e[:, 0], k], minlength=n))
        d = acc / deg[:, None] - co
        co += (lam * d) if w is None else (lam * w[:, None] * d)
    return co


def smooth_scalar(val, e, iters, lam=0.5):
    n = len(val)
    deg = (np.bincount(e[:, 0], minlength=n) + np.bincount(e[:, 1], minlength=n)).astype(np.float64)
    deg[deg == 0] = 1
    v = val.astype(np.float64).copy()
    for _ in range(iters):
        acc = np.bincount(e[:, 0], weights=v[e[:, 1]], minlength=n) + np.bincount(e[:, 1], weights=v[e[:, 0]], minlength=n)
        v += lam * (acc / deg - v)
    return v


def vnoise(pts, scale, seed=0, octaves=3):
    """Fractal value noise in [0,1] (procedural, lattice hash + trilinear)."""
    out = np.zeros(len(pts)); amp = 1.0; tot = 0.0
    for o in range(octaves):
        q = pts * (scale * 2 ** o) + 31.7 * (seed + o)
        i = np.floor(q).astype(np.int64); f = q - i
        f = f * f * (3 - 2 * f)
        acc = np.zeros(len(pts))
        for dx in (0, 1):
            for dy in (0, 1):
                for dz in (0, 1):
                    h = ((i[:, 0] + dx) * 73856093) ^ ((i[:, 1] + dy) * 19349663) ^ ((i[:, 2] + dz) * 83492791) ^ (seed * 2654435761 + o * 97)
                    h = (h ^ (h >> 13)) * 1274126177
                    r = ((h ^ (h >> 16)) & 0xFFFF) / 65535.0
                    wgt = (f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1]) * (f[:, 2] if dz else 1 - f[:, 2])
                    acc += r * wgt
        out += amp * acc; tot += amp; amp *= 0.5
    return out / tot


class Sculptor:
    """Programmatic sculpt brush.  Every dab is a displacement stamp with a falloff that
    really moves the vertices inside its radius; dabs that touch no vertex are not counted."""

    def __init__(self, co, quads):
        self.co = co.copy(); self.quads = quads
        self.n = len(co)
        self.count = 0
        self.begin()

    def begin(self):
        self.base = self.co.copy()
        self.nrm = vnormals(self.base, self.quads)
        self.disp = np.zeros_like(self.co)
        self.scale_h = np.zeros(self.n); self.scale_g = np.zeros(self.n)
        self._grids = {}

    def commit(self):
        self.co = self.base + self.disp + (self.scale_h - self.scale_g)[:, None] * self.nrm
        self.begin()

    def _grid(self, h):
        key = round(h, 4)
        if key not in self._grids:
            org = self.base.min(axis=0) - 2 * h
            ci = np.floor((self.base - org) / h).astype(np.int64)
            k = (ci[:, 0] * 4096 + ci[:, 1]) * 4096 + ci[:, 2]
            order = np.argsort(k, kind='stable')
            self._grids[key] = (k[order], order, org)
        return self._grids[key]

    def _pairs(self, centers, radii):
        h = float(radii.max())
        keys, order, org = self._grid(h)
        ci = np.floor((centers - org) / h).astype(np.int64)
        D = len(centers)
        dl, vl = [], []
        ar = np.arange(D)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    k = ((ci[:, 0] + dx) * 4096 + (ci[:, 1] + dy)) * 4096 + (ci[:, 2] + dz)
                    lo = np.searchsorted(keys, k, 'left'); hi = np.searchsorted(keys, k, 'right')
                    cnt = hi - lo
                    tot = int(cnt.sum())
                    if tot == 0:
                        continue
                    di = np.repeat(ar, cnt)
                    start = np.repeat(lo - (np.cumsum(cnt) - cnt), cnt)
                    vi = order[np.arange(tot) + start]
                    d2 = np.einsum('ij,ij->i', self.base[vi] - centers[di], self.base[vi] - centers[di])
                    m = d2 < radii[di] ** 2
                    dl.append(di[m]); vl.append(vi[m])
        if not dl:
            return np.zeros(0, np.int64), np.zeros(0, np.int64)
        return np.concatenate(dl), np.concatenate(vl)

    def dabs(self, centers, radii, strengths, mode='draw', vec=None, chunk=6000, cn=None):
        centers = np.asarray(centers, float).reshape(-1, 3)
        D = len(centers)
        if D == 0:
            return 0
        radii = np.broadcast_to(np.asarray(radii, float), (D,)).copy()
        strengths = np.broadcast_to(np.asarray(strengths, float), (D,)).copy()
        touched = 0
        # process similar radii together so the hash grid stays tight
        order = np.argsort(radii)
        for a in range(0, D, chunk):
            idx = order[a:a + chunk]
            c, r, s = centers[idx], radii[idx], strengths[idx]
            di, vi = self._pairs(c, r)
            if len(di) == 0:
                continue
            rho = np.sqrt(np.einsum('ij,ij->i', self.base[vi] - c[di], self.base[vi] - c[di])) / r[di]
            if mode == 'draw':
                f = (1 - rho ** 2) ** 2
                dv = (s[di] * f)[:, None] * self.nrm[vi]
            elif mode == 'crease':
                f = (1 - rho) ** 2.2
                dv = (s[di] * f)[:, None] * self.nrm[vi]
                dv += (0.35 * np.abs(s[di]) * rho * (1 - rho) ** 2)[:, None] * (c[di] - self.base[vi]) / (r[di][:, None])
            elif mode == 'scale':
                # pressed scale: a flat-topped plate with a groove around it.  Overlapping stamps do not pile
                # up (max, not sum), so neighbours tile into plates with seams between them; only vertices
                # facing the same way as the stamp are moved (a stamp never punches through a thin flipper)
                if cn is not None:
                    ok = np.einsum('ij,ij->i', self.nrm[vi], np.asarray(cn)[idx][di]) > 0.25
                    di, vi, rho = di[ok], vi[ok], rho[ok]
                np.maximum.at(self.scale_h, vi, s[di] * 0.72 * sstep((0.82 - rho) / 0.32))
                np.maximum.at(self.scale_g, vi, s[di] * 0.28 * sstep((1.0 - rho) / 0.30))
                touched += int((np.bincount(di, minlength=len(idx)) > 0).sum())
                continue
            elif mode == 'flat':           # broad thumb press
                f = sstep(1 - rho)
                dv = (s[di] * f)[:, None] * self.nrm[vi]
            elif mode == 'grab':
                f = (1 - rho ** 2) ** 2
                dv = f[:, None] * np.asarray(vec, float).reshape(-1, 3)[idx][di]
            else:
                raise ValueError(mode)
            for k in range(3):
                self.disp[:, k] += np.bincount(vi, weights=dv[:, k], minlength=self.n)
            touched += int((np.bincount(di, minlength=len(idx)) > 0).sum())
        self.count += touched
        return touched

    def strokes(self, paths, radius, strength, mode='draw', spacing=0.3):
        """paths: list of (K,3) polylines.  Resampled into dabs every spacing*radius."""
        cs, rs, ss = [], [], []
        radius_l = radius if isinstance(radius, (list, np.ndarray)) else [radius] * len(paths)
        strength_l = strength if isinstance(strength, (list, np.ndarray)) else [strength] * len(paths)
        for path, r, s in zip(paths, radius_l, strength_l):
            path = np.asarray(path, float)
            seg = np.linalg.norm(np.diff(path, axis=0), axis=1)
            L = np.concatenate([[0], np.cumsum(seg)])
            if L[-1] < 1e-6:
                continue
            n = max(2, int(L[-1] / (spacing * r)) + 1)
            t = np.linspace(0, L[-1], n)
            c = np.stack([np.interp(t, L, path[:, k]) for k in range(3)], axis=1)
            cs.append(c); rs.append(np.full(n, r)); ss.append(np.full(n, s * spacing * 0.94))
        if not cs:
            return 0
        return self.dabs(np.concatenate(cs), np.concatenate(rs), np.concatenate(ss), mode)


def pick_spaced(co, mask, spacing, rng):
    """Roughly Poisson-spaced subset of the masked vertices (one per jittered lattice cell)."""
    idx = np.nonzero(mask)[0]
    if len(idx) == 0:
        return idx
    q = np.floor((co[idx] + rng.uniform(0, spacing, 3)) / spacing).astype(np.int64)
    k = (q[:, 0] * 8192 + q[:, 1]) * 8192 + q[:, 2]
    perm = rng.permutation(len(idx))
    _, first = np.unique(k[perm], return_index=True)
    return idx[perm[first]]


class Body:
    pass


def build_body(blobs, voxel):
    """Returns a Body with target positions, semantics, and the single clay mesh."""
    B = Body()
    t0 = time.time()
    K = K_SCALE
    parts = all_parts(p, 0.02 if not QUICK else 0.03)
    arrays = [loft_arrays(parts[k][0]) for k in parts]
    for (c, r, axes, label) in blobs:                       # the muscle blobs are part of the union
        arrays.append(ellipsoid(c, r * 0.97, axes, I=10, J=14))
    me = voxel_union(arrays, voxel, "body")
    co, e, quads = mesh_arrays(me)
    # the remesher can leave a few loose voxel specks inside the union: keep the one big skin only
    lab = np.arange(len(co))
    while True:
        m_ = np.minimum(lab[e[:, 0]], lab[e[:, 1]])
        new = lab.copy()
        np.minimum.at(new, e[:, 0], m_); np.minimum.at(new, e[:, 1], m_)
        new = new[new]
        if (new == lab).all():
            break
        lab = new
    u_, c_ = np.unique(lab, return_counts=True)
    if len(u_) > 1:
        keep = lab == u_[np.argmax(c_)]
        remap = np.cumsum(keep) - 1
        quads = remap[quads[keep[quads[:, 0]]]]
        co = co[keep]
        bpy.data.meshes.remove(me)
        me = mesh_from_arrays("body", co, quads)
        co, e, quads = mesh_arrays(me)
        log("removed %d loose voxel specks (%d vertices)" % (len(u_) - 1, int((~keep).sum())))
    log("voxel remesh: %d verts, %d quads (voxel %.4f) in %.1fs" % (len(co), len(quads), voxel, time.time() - t0))
    # ---- semantics from the nearest loft sample ----
    sem_pts, sem_part, sem_t, sem_a, sem_b = [], [], [], [], []
    for name, (Pg, t, a, b) in all_parts(p, 0.03).items():
        I, J, _ = Pg.shape
        sem_pts.append(Pg.reshape(-1, 3)); sem_part.append(np.full(I * J, PART_ID[name]))
        sem_t.append(np.repeat(t, J)); sem_a.append(np.tile(a, I)); sem_b.append(np.tile(b, I))
    sem_pts = np.concatenate(sem_pts); sem_part = np.concatenate(sem_part)
    sem_t = np.concatenate(sem_t); sem_a = np.concatenate(sem_a); sem_b = np.concatenate(sem_b)
    kd_all = kdtree.KDTree(len(sem_pts))
    for i, q in enumerate(sem_pts):
        kd_all.insert(q, i)
    kd_all.balance()
    isb = sem_part == 0
    kd_body = kdtree.KDTree(int(isb.sum())); kd_oth = kdtree.KDTree(int((~isb).sum()))
    for i, q in enumerate(sem_pts[isb]):
        kd_body.insert(q, i)
    for i, q in enumerate(sem_pts[~isb]):
        kd_oth.insert(q, i)
    kd_body.balance(); kd_oth.balance()
    n = len(co)
    near = np.empty(n, np.int64); dj = np.empty(n)
    find = kd_all.find; fb = kd_body.find; fo = kd_oth.find
    for i in range(n):
        q = co[i]
        near[i] = find(q)[1]
        dj[i] = (fo(q) if sem_part[near[i]] == 0 else fb(q))[2]
    B.part = sem_part[near]; B.t = sem_t[near]; B.a = sem_a[near]; B.b = sem_b[near]
    B.junction = np.clip(1.0 - dj / (0.13 * K), 0.0, 1.0)
    log("semantics in %.1fs" % (time.time() - t0))
    # ---- soften the voxel staircase everywhere, fillet the joints ----
    co = laplacian(co, e, 28 if not QUICK else 8, 0.5)
    co = co + vnormals(co, quads) * 0.004
    jw = smooth_scalar(B.junction, e, 6)
    co = laplacian(co, e, 30, 0.6, jw)
    B.co_target = co; B.edges = e; B.quads = quads; B.me = me; B.n = n
    B.junction = jw
    return B


def sculpt_forms(B):
    """Basis shape: big simple clay masses (heavily smoothed target) + hand-pressed lumps."""
    rng = np.random.default_rng(3)
    co = laplacian(B.co_target, B.edges, 150 if not QUICK else 30, 0.6)
    nr = vnormals(co, B.quads)
    co = co + nr * 0.010                       # give back the volume the smoothing ate
    S = Sculptor(co, B.quads)
    # clay-strip build-up: overlapping pressed pellets all over the surface
    n1 = 5200
    idx = pick_spaced(co, np.ones(B.n, bool), 0.075, rng)
    idx = idx[rng.permutation(len(idx))[:n1]]
    S.dabs(co[idx], rng.uniform(0.07, 0.15, len(idx)), rng.uniform(0.004, 0.012, len(idx)), 'flat')
    S.commit()
    idx = pick_spaced(S.co, np.ones(B.n, bool), 0.10, rng)
    S.dabs(S.co[idx], rng.uniform(0.05, 0.10, len(idx)), rng.uniform(-0.006, 0.003, len(idx)), 'draw')
    S.commit()
    STROKES['03_forms'] = S.count
    return S.co


def sculpt_detail(B):
    """04_detail: leathery carapace ridges, rib bumps, flipper shape, beak hook, eye sockets, neck folds."""
    K = K_SCALE
    S = Sculptor(B.co_target, B.quads)
    L = p['body_L']
    lin = np.linspace

    def bp(s, xi, up=True):
        return body_xyz(np.asarray(s, float), np.asarray(xi, float), up)
    P_draw, R_draw, A_draw = [], [], []
    P_cr, R_cr, A_cr = [], [], []

    def draw(path, r, a):
        P_draw.append(path); R_draw.append(r * K); A_draw.append(a * K)

    def crease(path, r, a):
        P_cr.append(path); R_cr.append(r * K); A_cr.append(-abs(a) * K)
    # ---- carapace: midline keel of seven knobs, lateral ridges, rib bumps ----
    draw(bp(lin(0.06, 0.94, 60), np.zeros(60)), 0.07, 0.012)
    for sk in lin(0.15, 0.86, 7):
        draw(bp(lin(sk - 0.035, sk + 0.035, 8), np.zeros(8)), 0.12, 0.040)
    for sk in lin(0.15, 0.86, 7)[:-1] + (0.71 / 6) / 2:
        crease(bp(np.full(6, sk), lin(-0.10, 0.10, 6)), 0.07, 0.010)
    for sd in (1, -1):
        draw(bp(lin(0.07, 0.92, 60), np.full(60, sd * 0.30)), 0.075, 0.020)
        draw(bp(lin(0.10, 0.90, 60), np.full(60, sd * 0.63)), 0.06, 0.010)
        for i, sk in enumerate(lin(0.15, 0.85, 9)):
            xi = lin(0.09, 0.93, 30)
            sweep = (sk - 0.45) * 0.10 * xi ** 1.5
            draw(bp(sk + sweep, sd * xi), 0.085, 0.022)
        for sk in lin(0.15, 0.85, 9)[:-1] + (0.70 / 8) / 2:
            xi = lin(0.14, 0.95, 30)
            sweep = (sk - 0.45) * 0.10 * xi ** 1.5
            crease(bp(sk + sweep, sd * xi), 0.05, 0.011)
        # rim: a rolled edge with scallops, undercut below
        draw(bp(lin(0.05, 0.95, 80), np.full(80, sd * 0.985)), 0.05, 0.012)
        crease(bp(lin(0.08, 0.93, 80), np.full(80, sd * 0.995), False), 0.06, 0.022)
        for sk in lin(0.09, 0.91, 12):
            draw(bp(lin(sk - 0.012, sk + 0.012, 3), np.full(3, sd * 0.97)), 0.085, 0.016)
    # ---- plastron: plates showing through, midline seam ----
    crease(bp(lin(0.14, 0.86, 50), np.zeros(50), False), 0.05, 0.012)
    for sk in (0.28, 0.46, 0.64):
        crease(bp(np.full(30, sk), lin(-0.72, 0.72, 30), False), 0.045, 0.009)
    for sk, xf in ((0.20, 0.2), (0.37, 0.33), (0.55, 0.33), (0.73, 0.2)):
        for sd in (1, -1):
            draw(bp(lin(sk - 0.03, sk + 0.03, 4), np.full(4, sd * xf), False), 0.24, 0.016)
    # ---- head ----
    S.strokes(P_draw, R_draw, A_draw, 'draw'); S.strokes(P_cr, R_cr, A_cr, 'crease')
    P_draw.clear(); R_draw.clear(); A_draw.clear(); P_cr.clear(); R_cr.clear(); A_cr.clear()
    S.commit()
    ph_m = 0.24
    for sd in (1, -1):
        ec = eye_center(sd)
        S.dabs([ec], 0.120 * K, -0.036 * K, 'draw')                       # socket
        S.dabs([ec + np.array([sd * 0.01 * K, 0, 0])], 0.060 * K, 0.040 * K, 'draw')   # eyeball
        ang = lin(0.15, np.pi - 0.15, 14)
        brow = ec[None, :] + np.stack([np.zeros(14), -0.085 * K * np.cos(ang), 0.075 * K * np.sin(ang)], axis=1)
        draw(brow, 0.045, 0.024)
        low = ec[None, :] + np.stack([np.zeros(10), -0.075 * K * np.cos(lin(0.3, np.pi - 0.3, 10)), -0.062 * K * np.sin(lin(0.3, np.pi - 0.3, 10))], axis=1)
        draw(low, 0.035, 0.012)
        # mouth line: from under the hook back along the jaw, turning down at the corner
        tm = lin(0.035, 0.37, 40)
        pm = np.where(sd > 0, -ph_m - 0.10 * sstep((tm - 0.26) / 0.12), np.pi + ph_m + 0.10 * sstep((tm - 0.26) / 0.12))
        crease(head_xyz(tm, pm), 0.034, 0.034)
        draw(head_xyz(lin(0.05, 0.30, 24), np.where(sd > 0, -ph_m + 0.17, np.pi + ph_m - 0.17) * np.ones(24)), 0.04, 0.012)  # upper lip
        S.dabs(head_xyz(np.array([0.40]), np.array([0.35 if sd > 0 else np.pi - 0.35])), 0.21 * K, 0.026 * K, 'draw')   # jaw muscle
        S.dabs(head_xyz(np.array([0.085]), np.array([np.pi / 2 - sd * 0.42])), 0.024 * K, -0.020 * K, 'draw')          # nostril
        crease(head_xyz(lin(0.42, 0.52, 8), (0.9 if sd > 0 else np.pi - 0.9) * np.ones(8)), 0.05, 0.012)              # temple
    draw(head_xyz(lin(0.03, 0.22, 20), np.full(20, np.pi / 2)), 0.06, 0.014)       # culmen
    ang = lin(0, 2 * np.pi, 48)
    for i, tn in enumerate(lin(0.56, 0.88, 5)):                                       # neck folds
        crease(head_xyz(np.full(48, tn) + 0.012 * np.sin(3 * ang + i), ang), 0.05, 0.020)
        draw(head_xyz(np.full(48, tn + 0.04), ang), 0.06, 0.010)
    S.strokes(P_draw, R_draw, A_draw, 'draw'); S.strokes(P_cr, R_cr, A_cr, 'crease')
    P_draw.clear(); R_draw.clear(); A_draw.clear(); P_cr.clear(); R_cr.clear(); A_cr.clear()
    S.commit()
    # ---- beak hook: pull the tip of the upper beak down and back, notch behind it ----
    tipc = head_xyz(np.array([0.045]), np.array([-np.pi / 2]))[0]
    n_g = 14
    S.dabs(np.tile(tipc, (n_g, 1)) + np.stack([np.zeros(n_g), np.zeros(n_g), lin(0.02, -0.04, n_g) * K], axis=1),
           0.13 * K, 0.0, 'grab', vec=np.tile([0.0, 0.0012 * K, -0.0062 * K], (n_g, 1)))
    S.commit()
    notch = head_xyz(lin(0.115, 0.20, 6), np.full(6, -np.pi / 2))
    S.strokes([notch], 0.075 * K, -0.034 * K, 'draw')
    S.strokes([head_xyz(lin(0.0, 0.05, 6), np.full(6, -np.pi / 2 + 0.0))], 0.05 * K, 0.012 * K, 'draw')
    S.commit()
    # ---- flippers ----
    for pre, front in (('ff', True), ('rf', False)):
        for sd in (1.0, -1.0):
            us = [-0.52, -0.27, -0.02, 0.24, 0.50] if front else [-0.55, -0.28, 0.0, 0.28, 0.55]
            ends = [0.83, 0.925, 0.965, 0.94, 0.86] if front else [0.86, 0.93, 0.955, 0.93, 0.85]
            for v in (1.0, -1.0):
                if front:
                    tt = lin(0.06, 0.50, 30)
                    draw(flip_xyz(pre, tt, -0.30, v, sd), 0.10, 0.016)                     # arm under the skin
                for d_ in range(5):
                    tt = lin(0.52 if front else 0.55, ends[d_], 26)
                    draw(flip_xyz(pre, tt, us[d_] * 0.92, v, sd), 0.045 if front else 0.035, 0.012)
                for d_ in range(4):
                    um = 0.5 * (us[d_] + us[d_ + 1]) * 0.92
                    tt = lin(0.60, min(ends[d_], ends[d_ + 1]) - 0.03, 22)
                    crease(flip_xyz(pre, tt, um, v, sd), 0.035, 0.007)
                for tr in ((0.10, 0.15, 0.21) if front else (0.14, 0.22)):               # folds at the base
                    uu = lin(-0.95, 0.95, 20)
                    crease(flip_xyz(pre, np.full(20, tr) + 0.01 * np.sin(uu * 5), uu, v, sd), 0.05, 0.018)
                if front:
                    uu = lin(-0.9, 0.9, 16)
                    crease(flip_xyz(pre, np.full(16, 0.30), uu, v, sd), 0.045, 0.010)   # elbow
            tt = lin(0.2, 0.96, 50)
            draw(flip_xyz(pre, tt, -0.97, 0.0, sd), 0.045, 0.008)                         # leading edge roll
            for tk in lin(0.45, 0.93, 9 if front else 5):                               # trailing edge scallops
                crease(flip_xyz(pre, lin(tk - 0.004, tk + 0.004, 3), 0.99, 0.0, sd), 0.055, 0.016)
            if front:
                S.dabs(flip_xyz(pre, np.array([0.60]), -1.0, 0.0, sd), 0.040 * K, 0.014 * K, 'draw')   # claw nub
    # ---- tail ----
    tp = tail_xyz(lin(0.2, 0.95, 12))
    draw(tp + np.array([0, 0, p['tail_r'] * 0.9]), 0.04, 0.008)
    S.strokes(P_draw, R_draw, A_draw, 'draw'); S.strokes(P_cr, R_cr, A_cr, 'crease')
    S.commit()
    STROKES['04_detail'] = S.count
    return S.co


def sculpt_fine(B, co_detail):
    """05_fine_detail: wrinkles, pebbly scales on head and flippers, shoulder folds, stick marks."""
    K = K_SCALE
    rng = np.random.default_rng(11)
    S = Sculptor(co_detail, B.quads)
    co = S.co; nr = S.nrm
    part, t, a, b = B.part, B.t, B.a, B.b
    dens = 1.0 if not QUICK else 0.35
    # ---- pebbly scales (stamped dabs) ----
    def stamp(mask, spacing, radius, strength, jitter=(1.0, 1.0), fade=None):
        """one stamp per lattice cell, separately for the upper and the lower face of thin parts"""
        for sidemask in (mask & (b > 0), mask & (b <= 0)):
            ii = pick_spaced(co, sidemask, spacing * K, rng)
            st = np.full(len(ii), strength * K)
            if fade is not None:
                st = st * fade[ii]
            ii = ii[st > 0.0004]; st = st[st > 0.0004]
            S.dabs(co[ii], radius * K * rng.uniform(jitter[0], jitter[1], len(ii)), st, 'scale', cn=nr[ii])
    head = (part == 1) & (t < 0.52)
    hfade = sstep((t - 0.10) / 0.08)
    stamp(head & (b > -0.45), 0.058, 0.040, 0.0052, (0.9, 1.15), hfade)             # big shields on top
    stamp(head & (b <= -0.45), 0.036, 0.025, 0.0036, (0.9, 1.1), sstep((t - 0.05) / 0.08))   # chin and cheeks
    fl = np.isin(part, (2, 3)) & (t > 0.015)
    ffade = sstep((t - 0.015) / 0.09)
    edge = fl & (np.abs(a) > 0.80)
    stamp(fl & ~edge, 0.046, 0.032, 0.0046, (0.85, 1.2), ffade)
    stamp(edge, 0.066, 0.046, 0.0060, (0.9, 1.1), ffade)                           # larger scales along the edges
    rl = np.isin(part, (4, 5)) & (t > 0.03)
    stamp(rl, 0.042, 0.029, 0.0042, (0.85, 1.15), sstep((t - 0.03) / 0.10))
    stamp(part == 6, 0.033, 0.022, 0.0034)
    n_scales = S.count
    S.commit()

    # ---- helper: short wiggly strokes that crawl over the surface from seed vertices ----
    def crawl(seeds, dirs, length, step, wiggle=0.25):
        """Walk each stroke along its (tangent) direction, re-projected by nearest-vertex snapping."""
        pts = [S.base[seeds].copy()]
        cur = S.base[seeds].copy(); d = dirs.copy()
        nsteps = int(length / step)
        nn = S.nrm[seeds]
        for _ in range(nsteps):
            d = d + wiggle * rng.normal(size=d.shape) * step * 8
            d -= np.sum(d * nn, axis=1, keepdims=True) * nn
            d /= (np.linalg.norm(d, axis=1, keepdims=True) + 1e-12)
            cur = cur + d * step
            pts.append(cur.copy())
        return np.stack(pts, axis=1)            # (n, steps+1, 3)

    def run_strokes(P3, r, s, mode):
        nS, Kp, _ = P3.shape
        # densify: dabs every 0.3 r
        seg = np.linalg.norm(P3[:, 1] - P3[:, 0], axis=1).mean()
        sub = max(1, int(np.ceil(seg / (0.3 * r))))
        f = np.linspace(0, 1, sub, endpoint=False)
        C = (P3[:, :-1, None, :] * (1 - f)[None, None, :, None] + P3[:, 1:, None, :] * f[None, None, :, None]).reshape(-1, 3)
        S.dabs(C, r, s * 0.3 * 0.94, mode)

    # ---- neck and throat wrinkles (around the neck) ----
    neck = (part == 1) & (t > 0.50) & (t < 0.97)
    seeds = pick_spaced(co, neck, 0.045 * K, rng)
    seeds = seeds[rng.permutation(len(seeds))[:int(900 * dens)]]
    ring = np.cross(nr[seeds], np.array([0.0, 1.0, 0.0])); ring /= (np.linalg.norm(ring, axis=1, keepdims=True) + 1e-12)
    ring *= rng.choice([-1.0, 1.0], (len(seeds), 1))
    run_strokes(crawl(seeds, ring, 0.26 * K, 0.02 * K, 0.35), 0.020 * K, -0.0075 * K, 'crease')
    # ---- skin folds where the limbs meet the body ----
    jn = (B.junction > 0.25)
    seeds = pick_spaced(co, jn, 0.04 * K, rng)
    seeds = seeds[rng.permutation(len(seeds))[:int(700 * dens)]]
    cen = np.zeros((len(seeds), 3))
    roots = {2: flip_xyz('ff', 0.08, 0, 0, 1.0)[0], 3: flip_xyz('ff', 0.08, 0, 0, -1.0)[0],
             4: flip_xyz('rf', 0.08, 0, 0, 1.0)[0], 5: flip_xyz('rf', 0.08, 0, 0, -1.0)[0],
             1: head_xyz(np.array([0.8]), np.array([0.0]))[0] * np.array([0, 1, 1]), 6: tail_xyz(np.array([0.2]))[0]}
    rk = np.array(list(roots.keys())); rp = np.array([roots[k] for k in rk])
    dd = np.linalg.norm(co[seeds][:, None, :] - rp[None, :, :], axis=2)
    cen = rp[np.argmin(dd, axis=1)]
    rad = co[seeds] - cen
    tang = np.cross(nr[seeds], rad); tang /= (np.linalg.norm(tang, axis=1, keepdims=True) + 1e-12)
    run_strokes(crawl(seeds, tang, 0.30 * K, 0.02 * K, 0.3), 0.022 * K, -0.008 * K, 'crease')
    # ---- leathery carapace: lengthwise stick marks + fine pebbling ----
    cara = (part == 0) & (b > 0)
    seeds = pick_spaced(co, cara, 0.045 * K, rng)
    seeds = seeds[rng.permutation(len(seeds))[:int(2400 * dens)]]
    lng = np.tile(np.array([0.0, 1.0, 0.0]), (len(seeds), 1)) + 0.35 * rng.normal(size=(len(seeds), 3))
    lng -= np.sum(lng * nr[seeds], axis=1, keepdims=True) * nr[seeds]
    lng /= (np.linalg.norm(lng, axis=1, keepdims=True) + 1e-12)
    run_strokes(crawl(seeds, lng, 0.22 * K, 0.022 * K, 0.2), 0.020 * K, -0.0055 * K, 'crease')
    pb = pick_spaced(co, cara, 0.030 * K, rng)
    pb = pb[rng.permutation(len(pb))[:int(9000 * dens)]]
    S.dabs(co[pb], 0.026 * K * rng.uniform(0.8, 1.3, len(pb)), 0.0032 * K * rng.uniform(0.5, 1.4, len(pb)), 'draw')
    # ---- plastron: scraped tool marks across the belly ----
    plas = (part == 0) & (b < 0)
    seeds = pick_spaced(co, plas, 0.06 * K, rng)
    seeds = seeds[rng.permutation(len(seeds))[:int(700 * dens)]]
    crs = np.tile(np.array([1.0, 0.25, 0.0]), (len(seeds), 1)) * rng.choice([-1.0, 1.0], (len(seeds), 1))
    crs -= np.sum(crs * nr[seeds], axis=1, keepdims=True) * nr[seeds]
    crs /= (np.linalg.norm(crs, axis=1, keepdims=True) + 1e-12)
    run_strokes(crawl(seeds, crs, 0.30 * K, 0.025 * K, 0.12), 0.022 * K, -0.005 * K, 'crease')
    # ---- wrinkles on the flipper skin between the scales (along the digits) ----
    seeds = pick_spaced(co, fl | rl, 0.07 * K, rng)
    seeds = seeds[rng.permutation(len(seeds))[:int(600 * dens)]]
    ax = np.where(np.isin(part[seeds], (2, 3))[:, None], np.array(p['ff_tip']) - np.array(p['ff_root']), np.array(p['rf_tip']) - np.array(p['rf_root']))
    ax = ax * np.where(np.isin(part[seeds], (3, 5)), -1.0, 1.0)[:, None] * np.array([1.0, 0, 0]) + ax * np.array([0, 1.0, 1.0])
    ax -= np.sum(ax * nr[seeds], axis=1, keepdims=True) * nr[seeds]
    ax /= (np.linalg.norm(ax, axis=1, keepdims=True) + 1e-12)
    run_strokes(crawl(seeds, ax, 0.24 * K, 0.022 * K, 0.15), 0.018 * K, -0.004 * K, 'crease')
    # ---- thumb presses everywhere (the hand of the sculptor) ----
    th = pick_spaced(co, np.ones(B.n, bool), 0.09 * K, rng)
    th = th[rng.permutation(len(th))[:int(2600 * dens)]]
    S.dabs(co[th], 0.075 * K * rng.uniform(0.7, 1.3, len(th)), 0.0028 * K * rng.choice([-1.0, 1.0], len(th)), 'flat')
    S.commit()
    STROKES['05_fine_detail'] = S.count
    log("fine pass: %d scale stamps, %d dabs total" % (n_scales, S.count))
    return S.co


# =====================================================================================
# 8. PASS 06 -- PAINT LAYERS (vertex colours on the clay) + BODY OBJECT / MATERIAL / RIG
# =====================================================================================
PAINT_NAMES = ["base slate-grey", "blotches", "pale underside + scale seams", "beak and claw tint", "eye"]
PAINT_FRAMES = [(495, 520), (515, 538), (533, 553), (549, 562), (560, 568)]


def paint_layers(B, co_t, co_d, co_f):
    K = K_SCALE
    nr = vnormals(co_f, B.quads)
    part, t, a, b = B.part, B.t, B.a, B.b
    n = B.n
    d_detail = np.einsum('ij,ij->i', co_d - co_t, nr)          # + on ridges, - in creases
    d_fine = np.einsum('ij,ij->i', co_f - co_d, nr)            # - in scale seams / stick marks
    up = sstep((nr[:, 2] + 0.15) / 0.6)                        # 1 = facing up
    down = sstep((-nr[:, 2] - 0.05) / 0.5)
    layers = []
    # 1 -- base coat: dark slate grey, a little uneven
    n1 = vnoise(co_f, 2.2, 1)
    rgb = np.array([0.048, 0.058, 0.074])[None, :] * (0.80 + 0.40 * n1)[:, None]
    layers.append(np.concatenate([rgb, np.ones((n, 1))], axis=1))
    # 2 -- blotches: lighter mottling above, darker hollows, dry-brushed ridges
    nl = vnoise(co_f, 1.5, 5); nd = vnoise(co_f, 3.1, 9)
    ml = sstep((nl - 0.52) / 0.14); md = sstep((nd - 0.60) / 0.12)
    region = np.where(part == 0, np.where(b > 0, 1.0, 0.0), np.where(part == 1, 0.8 * up, 0.75 * np.maximum(b, 0.0) ** 0.5 * 1.0))
    region = np.where(np.isin(part, (2, 3, 4, 5)), 0.50 * sstep((b + 0.1) / 0.5), region)
    light = np.array([0.115, 0.135, 0.158]); dark = np.array([0.020, 0.024, 0.031])
    dry = sstep(d_detail / (0.018 * K)) * 0.40
    al = np.maximum(ml * 0.45, dry) * region; ad = md * 0.75 * np.maximum(region, 0.4)
    use_l = al >= ad
    rgb = np.where(use_l[:, None], light[None, :], dark[None, :])
    layers.append(np.concatenate([rgb, np.where(use_l, al, ad)[:, None]], axis=1))
    # 3 -- pale cream underside, tan throat, pale seams between the scales
    cream = np.array([0.52, 0.44, 0.29]); tan = np.array([0.30, 0.24, 0.16]); seam = np.array([0.21, 0.21, 0.19])
    belly = np.where(part == 0, np.where(b < 0, 1.0, 0.0), 0.0)
    belly = np.maximum(belly, np.where(part == 1, down * sstep((t - 0.12) / 0.2), 0.0))
    belly = np.maximum(belly, np.where(np.isin(part, (2, 3, 4, 5)), 0.80 * sstep((-b - 0.05) / 0.5), 0.0))
    belly = np.maximum(belly, np.where(part == 6, down, 0.0))
    side = np.where(part == 1, sstep((t - 0.45) / 0.15) * (1 - up) * 0.5, 0.0) + 0.22 * B.junction * (1 - belly)
    scaled = (np.isin(part, (2, 3, 4, 5, 6)) | ((part == 1) & (t < 0.52)))
    sm = sstep(-d_fine / (0.0016 * K)) * 0.42 * scaled
    w_c, w_t, w_s = belly * (0.86 + 0.14 * n1), np.clip(side, 0, 0.75), sm
    wmax = np.maximum(np.maximum(w_c, w_t), w_s)
    rgb = np.where((w_c >= w_t)[:, None] & (w_c >= w_s)[:, None], cream[None, :], np.where((w_t >= w_s)[:, None], tan[None, :], seam[None, :]))
    layers.append(np.concatenate([rgb, wmax[:, None]], axis=1))
    # 4 -- horn-coloured beak, dark mouth line, pale claws
    horn = np.array([0.25, 0.205, 0.13]); horn_d = np.array([0.13, 0.095, 0.05]); claw = np.array([0.36, 0.31, 0.21])
    ishead = part == 1
    wb = np.where(ishead, 0.66 * sstep((0.115 - t) / 0.06), 0.0)
    tipw = np.where(ishead, sstep((0.07 - t) / 0.05) * sstep((-b + 0.2) / 0.6), 0.0)
    mouth = np.where(ishead & (t < 0.45), sstep((-d_detail - 0.010 * K) / (0.012 * K)) * 0.8, 0.0)
    rgb = horn[None, :] * (1 - tipw)[:, None] + horn_d[None, :] * tipw[:, None]
    al4 = wb
    use_m = mouth > al4
    rgb = np.where(use_m[:, None], np.array([0.022, 0.018, 0.016])[None, :], rgb); al4 = np.maximum(al4, mouth)
    for sd in (1.0, -1.0):
        cpos = flip_xyz('ff', 0.60, -1.0, 0.0, sd)[0]
        dcl = np.linalg.norm(co_f - cpos[None, :], axis=1)
        wc = sstep((0.055 * K - dcl) / (0.025 * K)) * 0.85
        rgb = np.where((wc > al4)[:, None], claw[None, :], rgb); al4 = np.maximum(al4, wc)
    layers.append(np.concatenate([rgb, al4[:, None]], axis=1))
    return layers


def grow_field(B, co, seeds):
    d = np.full(B.n, 1e9)
    for s in seeds:
        d = np.minimum(d, np.linalg.norm(co - np.asarray(s)[None, :], axis=1))
    g = d / d.max()
    g = 0.86 * g + 0.14 * vnoise(co, 5.0, 21)
    g = (g - g.min()) / (g.max() - g.min())
    return g


def mat_body(eyeL, eyeR, ymin, ymax, beak):
    m, nt, out = new_material("clay_slate_skin")
    rest = nt.new('ShaderNodeAttribute', attribute_name="rest").outputs['Vector']
    nz, _ = nt.noise(rest, 4.0, 2.0, 0.5)
    wob = nt.math('MULTIPLY', nt.math('SUBTRACT', nz, 0.5), 0.24)
    sep = nt.new('ShaderNodeSeparateXYZ'); nt.link(rest, sep.inputs[0])
    fields = [
        nt.math('DIVIDE', nt.math('SUBTRACT', sep.outputs[1], ymin), ymax - ymin),
        nt.math('DIVIDE', nt.vmath('DISTANCE', rest, (0.0, 0.2, 0.8)), 3.3),
        nt.math('DIVIDE', nt.vmath('DISTANCE', rest, (0.0, 0.0, -0.9)), 3.4),
        nt.math('DIVIDE', nt.vmath('DISTANCE', rest, tuple(beak)), 3.8),
    ]
    col = (0.125, 0.143, 0.170, 1.0)                              # raw slate-grey plasticine
    paintamt = None
    for i in range(4):
        at = nt.new('ShaderNodeAttribute', attribute_name=f"paint_{i + 1}")
        T = nt.value(-0.3, f"T{i + 1}")
        rev = nt.math('DIVIDE', nt.math('SUBTRACT', T.outputs[0], nt.math('ADD', fields[i], wob)), 0.035, clamp=True)
        fac = nt.math('MULTIPLY', at.outputs['Alpha'], rev)
        col = nt.mixc(fac, col, at.outputs['Color'])
        paintamt = rev if paintamt is None else nt.math('MAXIMUM', paintamt, rev)
    # 5 -- the eye, painted last: pupil, amber iris, dark lid line
    de = nt.math('MINIMUM', nt.vmath('DISTANCE', rest, tuple(eyeL)), nt.vmath('DISTANCE', rest, tuple(eyeR)))
    R = 0.064 * K_SCALE
    eyecol = nt.ramp(nt.math('DIVIDE', de, R), [(0.0, (0.003, 0.003, 0.004)), (0.40, (0.004, 0.004, 0.005)), (0.46, (0.20, 0.10, 0.025)),
                                                (0.70, (0.075, 0.04, 0.012)), (0.78, (0.012, 0.011, 0.011)), (1.0, (0.02, 0.02, 0.022))])
    T5 = nt.value(0.0, "T5")
    emask = nt.math('MULTIPLY', nt.math('DIVIDE', nt.math('SUBTRACT', R * 1.12, de), R * 0.14, clamp=True), T5.outputs[0])
    col = nt.mixc(emask, col, eyecol)
    bsdf, _ = clay_surface(nt, rest, col, bump_scale=0.85, rough=0.60, sss=0.20)
    # glossy wet eyeball
    gl = nt.math('MULTIPLY', nt.math('DIVIDE', nt.math('SUBTRACT', R * 0.80, de), R * 0.10, clamp=True), T5.outputs[0])
    rlink = bsdf.inputs['Roughness'].links[0].from_socket
    nt.link(nt.mixf(gl, rlink, 0.06), bsdf.inputs['Roughness'])
    nt.link(nt.mixf(gl, 0.06, 1.0), bsdf.inputs['Coat Weight'])
    nt.link(nt.mixf(gl, 0.20, 0.0), bsdf.inputs['Subsurface Weight'])
    # skin "grows" over the blobs (alpha cut-out by the grow attribute); X-ray makes it glassy
    grow = nt.new('ShaderNodeAttribute', attribute_name="grow").outputs['Fac']
    G = nt.value(2.0, "G")
    ag = nt.math('DIVIDE', nt.math('SUBTRACT', G.outputs[0], grow), 0.004, clamp=True)
    X = fade_value(nt, 'xray')
    lw = nt.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.35
    ax = nt.math('ADD', nt.math('MULTIPLY', nt.math('POWER', lw.outputs['Facing'], 1.6), 0.85), 0.07)
    nt.link(nt.math('MULTIPLY', ag, nt.mixf(X, 1.0, ax)), bsdf.inputs['Alpha'])
    bsdf.inputs['Emission Color'].default_value = (0.25, 0.70, 1.0, 1.0)
    nt.link(nt.math('MULTIPLY', nt.math('MULTIPLY', X, nt.math('POWER', lw.outputs['Facing'], 1.3)), 1.6), bsdf.inputs['Emission Strength'])
    nt.link(bsdf.outputs[0], out.inputs[0])
    m.surface_render_method = 'DITHERED'
    m.use_backface_culling = False
    try:
        m.use_transparent_shadow = True
    except Exception:
        pass
    return m


RIG_BONES = {}


def rig_layout():
    """name -> (head, tail, parent) in the turtle frame."""
    def hc(t):
        w, zt, zb = head_station(p, np.array([t]))
        return np.array([0.0, p['head_y0'] + t * p['head_L'], 0.5 * (zt[0] + zb[0])])
    L = {'root': (np.array([0, 0.35, 0.0]), np.array([0, -0.35, 0.0]), None),
         'neck': (hc(0.86), hc(0.52), 'root'), 'head': (hc(0.52), hc(0.05), 'neck'),
         'tail': (tail_xyz(np.array([0.15]))[0], tail_xyz(np.array([1.0]))[0], 'root')}
    for sd, sn in ((1.0, 'L'), (-1.0, 'R')):
        f = lambda t: flip_xyz('ff', t, 0, 0, sd)[0]
        r = lambda t: flip_xyz('rf', t, 0, 0, sd)[0]
        L[f'FL1.{sn}'] = (f(0.02), f(0.28), 'root'); L[f'FL2.{sn}'] = (f(0.28), f(0.52), f'FL1.{sn}')
        L[f'FL3.{sn}'] = (f(0.52), f(1.0), f'FL2.{sn}')
        L[f'RL1.{sn}'] = (r(0.03), r(0.45), 'root'); L[f'RL2.{sn}'] = (r(0.45), r(1.0), f'RL1.{sn}')
    return L


def rig_weights(B):
    part, t = B.part, B.t
    n = B.n
    rmp = lambda x, a, b: sstep((x - a) / (b - a))
    W = {k: np.zeros(n) for k in rig_layout()}
    hd = part == 1
    W['head'][hd] = 1 - rmp(t[hd], 0.47, 0.60)
    W['neck'][hd] = rmp(t[hd], 0.47, 0.60) * (1 - rmp(t[hd], 0.80, 0.97))
    for pid, sn in ((2, 'L'), (3, 'R')):
        m = part == pid; tt = t[m]
        r0 = rmp(tt, 0.03, 0.17)
        W[f'FL1.{sn}'][m] = r0 * (1 - rmp(tt, 0.22, 0.34))
        W[f'FL2.{sn}'][m] = r0 * rmp(tt, 0.22, 0.34) * (1 - rmp(tt, 0.46, 0.58))
        W[f'FL3.{sn}'][m] = rmp(tt, 0.46, 0.58)
    for pid, sn in ((4, 'L'), (5, 'R')):
        m = part == pid; tt = t[m]
        r0 = rmp(tt, 0.04, 0.20)
        W[f'RL1.{sn}'][m] = r0 * (1 - rmp(tt, 0.38, 0.52))
        W[f'RL2.{sn}'][m] = rmp(tt, 0.38, 0.52)
    m = part == 6
    W['tail'][m] = rmp(t[m], 0.15, 0.5)
    # soft skin of the shell around the limb sockets follows the limb a little
    bm_ = part == 0
    co = B.co_target
    for nm, pre, sd in (('FL1.L', 'ff', 1.0), ('FL1.R', 'ff', -1.0), ('RL1.L', 'rf', 1.0), ('RL1.R', 'rf', -1.0)):
        rp = flip_xyz(pre, 0.10, 0, 0, sd)[0]
        d = np.linalg.norm(co - rp[None, :], axis=1)
        W[nm][bm_] = (0.40 * B.junction * np.exp(-(d / (0.45 * K_SCALE)) ** 2))[bm_]
    tot = sum(W[k] for k in W if k != 'root')
    W['root'] = np.clip(1.0 - tot, 0.0, 1.0)
    return W


def make_rig(coll):
    ad = bpy.data.armatures.new("ArchelonRig")
    arm = bpy.data.objects.new("ArchelonRig", ad)
    coll.objects.link(arm)
    arm.location = OFF
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')
    lay = rig_layout()
    for name, (h, tl, par) in lay.items():
        eb = ad.edit_bones.new(name)
        eb.head = Vector(h); eb.tail = Vector(tl)
    for name, (h, tl, par) in lay.items():
        if par:
            ad.edit_bones[name].parent = ad.edit_bones[par]
    bpy.ops.object.mode_set(mode='OBJECT')
    for pb in arm.pose.bones:
        pb.rotation_mode = 'QUATERNION'
    ad.display_type = 'STICK'
    arm.hide_render = True
    return arm


def make_body_object(coll, B, basis, det, fine, layers, grow, mat, arm):
    me = B.me
    me.name = "Archelon_clay"
    me.vertices.foreach_set("co", basis.astype(np.float32).ravel())
    me.update()
    ob = bpy.data.objects.new("Archelon", me)
    coll.objects.link(ob)
    ob.location = OFF
    kb = ob.shape_key_add(name="03_forms", from_mix=False)
    k4 = ob.shape_key_add(name="04_detail", from_mix=False)
    k5 = ob.shape_key_add(name="05_fine_detail", from_mix=False)
    k4.data.foreach_set("co", det.astype(np.float32).ravel())
    k5.data.foreach_set("co", fine.astype(np.float32).ravel())
    k5.relative_key = k4
    kb.value = 0.0; k4.value = 0.0; k5.value = 0.0
    ob.active_shape_key_index = 0
    at = me.attributes.new("rest", 'FLOAT_VECTOR', 'POINT'); at.data.foreach_set("vector", fine.astype(np.float32).ravel())
    at = me.attributes.new("grow", 'FLOAT', 'POINT'); at.data.foreach_set("value", grow.astype(np.float32))
    for i, lay in enumerate(layers):
        ca = me.color_attributes.new(f"paint_{i + 1}", 'FLOAT_COLOR', 'POINT')
        ca.data.foreach_set("color", lay.astype(np.float32).ravel())
    me.materials.append(mat)
    for poly in me.polygons[:1]:
        pass
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), dtype=bool))
    # skin weights (quantised to 1/24 so vertex groups can be filled in bulk)
    W = rig_weights(B)
    for name, w in W.items():
        vg = ob.vertex_groups.new(name=name)
        q = np.round(w * 24).astype(np.int32)
        for lvl in range(1, 25):
            idx = np.nonzero(q == lvl)[0]
            if len(idx):
                vg.add(idx.tolist(), lvl / 24.0, 'REPLACE')
    mod = ob.modifiers.new("Armature", 'ARMATURE'); mod.object = arm
    ob["stage"] = 3
    return ob, k4, k5


def parent_to_bone(ob, arm, bone_name):
    mw = ob.matrix_world.copy()
    pb = arm.pose.bones[bone_name]
    ob.parent = arm; ob.parent_type = 'BONE'; ob.parent_bone = bone_name
    pm = arm.matrix_world @ pb.bone.matrix_local @ Matrix.Translation((0, pb.bone.length, 0))
    ob.matrix_parent_inverse = pm.inverted()
    ob.matrix_basis = mw


# =====================================================================================
# 9. ACCURACY  (real orthographic silhouette renders vs the reference masks)
# =====================================================================================
VIEWS = ('front', 'left', 'back', 'right')


def img_load(path):
    img = bpy.data.images.load(path, check_existing=False)
    w, h = img.size
    a = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    a = a.reshape(h, w, 4)[::-1].copy()
    bpy.data.images.remove(img)
    return a


def img_save(path, arr):
    h, w = arr.shape[:2]
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = arr if arr.ndim == 3 else arr[:, :, None]
    img = bpy.data.images.new("tmp_save", w, h, alpha=False)
    img.pixels.foreach_set(rgba[::-1].ravel())
    img.filepath_raw = path; img.file_format = 'PNG'
    img.save()
    bpy.data.images.remove(img)


REF_MASKS = {}


def ref_masks():
    if not REF_MASKS:
        for v in VIEWS:
            REF_MASKS[v] = img_load(os.path.join(HERE, f"ref_mask_{v}.png"))[:, :, 0] > 0.5
    return REF_MASKS


class Accuracy:
    def __init__(self, scene, coll):
        self.scene = scene
        cd = bpy.data.cameras.new("ACC_ortho"); cd.type = 'ORTHO'; cd.ortho_scale = 6.6
        cd.clip_start = 0.1; cd.clip_end = 100
        self.cam = bpy.data.objects.new("ACC_ortho", cd); coll.objects.link(self.cam)
        z = Z_BODY - 0.35
        self.poses = {'front': ((0, -30, z), (math.pi / 2, 0, 0)), 'back': ((0, 30, z), (math.pi / 2, 0, math.pi)),
                      'left': ((30, 0, z), (math.pi / 2, 0, math.pi / 2)), 'right': ((-30, 0, z), (math.pi / 2, 0, -math.pi / 2))}
        self.tmp = os.path.join(HERE, "_dbg"); os.makedirs(self.tmp, exist_ok=True)

    def measure(self, tag, visible, save_overlay=None):
        """visible: set of objects forming the turtle at this pass.  Returns (mean %, per view)."""
        sc = self.scene; r = sc.render
        keep = dict(engine=r.engine, cam=sc.camera, rx=r.resolution_x, ry=r.resolution_y, ft=r.film_transparent,
                    cm=r.image_settings.color_mode, pct=r.resolution_percentage)
        hidden = {o: o.hide_render for o in sc.objects}
        for o in sc.objects:
            o.hide_render = o not in visible
        r.engine = 'BLENDER_WORKBENCH'; r.resolution_x = 880; r.resolution_y = 560; r.resolution_percentage = 100
        r.film_transparent = True; r.image_settings.color_mode = 'RGBA'
        sc.display.shading.light = 'FLAT'; sc.display.shading.color_type = 'SINGLE'
        sc.camera = self.cam
        res, cells = {}, []
        for v in VIEWS:
            loc, rot = self.poses[v]
            self.cam.location = loc; self.cam.rotation_euler = rot
            path = os.path.join(self.tmp, f"sil_{tag}_{v}.png")
            r.filepath = path
            bpy.ops.render.render(write_still=True)
            m = img_load(path)[:, :, 3] > 0.5
            if m.sum() < 10:
                res[v] = 0.0; continue
            res[v] = iou(m, ref_masks()[v], 512)
            if save_overlay:
                a, bb = aligned_pair(m, ref_masks()[v], 512)
                cell = np.zeros((330, 512, 3), np.float32) + 0.07
                img = np.zeros(a.shape + (3,), np.float32) + 0.07
                img[a & bb] = (0.80, 0.80, 0.78); img[a & ~bb] = (0.92, 0.33, 0.20); img[~a & bb] = (0.20, 0.50, 0.95)
                h = min(330, img.shape[0]); t0 = (330 - h) // 2; s0 = (img.shape[0] - h) // 2
                cell[t0:t0 + h] = img[s0:s0 + h]
                cells.append(cell)
        for o, h in hidden.items():
            o.hide_render = h
        r.engine = keep['engine']; sc.camera = keep['cam']; r.resolution_x = keep['rx']; r.resolution_y = keep['ry']
        r.film_transparent = keep['ft']; r.image_settings.color_mode = keep['cm']; r.resolution_percentage = keep['pct']
        mean = 100.0 * sum(res.values()) / 4.0
        if save_overlay and len(cells) == 4:
            # layout: front | left  /  back | right   (grey = both, red = sculpt only, blue = reference only)
            grid = np.concatenate([np.concatenate([cells[0], cells[1]], axis=1), np.concatenate([cells[2], cells[3]], axis=1)], axis=0)
            img_save(save_overlay, grid)
        log("accuracy %-16s %.2f%%  %s" % (tag, mean, {k: round(100 * x, 1) for k, x in res.items()}))
        return mean, {k: round(100 * x, 2) for k, x in res.items()}


# =====================================================================================
# 10. 07_alive -- THE CRETACEOUS SEA
# =====================================================================================
def mat_sea_simple(name, color, rough=0.6, emit=0.0):
    m, nt, out = new_material(name)
    bs = nt.new('ShaderNodeBsdfPrincipled')
    nz, _ = nt.noise(obj_coord(nt), 6.0, 2.0, 0.5)
    nt.link(nt.mixc(nz, tuple(0.7 * c for c in color) + (1,), tuple(color) + (1,)), bs.inputs['Base Color'])
    bs.inputs['Roughness'].default_value = rough
    if emit:
        bs.inputs['Emission Color'].default_value = tuple(color) + (1,); bs.inputs['Emission Strength'].default_value = emit
    nt.link(fade_value(nt, 'sea'), bs.inputs['Alpha'])
    nt.link(bs.outputs[0], out.inputs[0])
    m.surface_render_method = 'DITHERED'
    return m


def ammonite_arrays(r_out=0.35):
    th = np.linspace(0.0, 5.3 * np.pi, 280)
    k = 0.165
    rc = np.exp(k * th); rc = rc / rc[-1] * r_out * 0.70
    rho = 0.44 * rc * (1 + 0.07 * np.sin(th * 21)) * cap((th[-1] - th) / th[-1] + 0.02, 0.02)
    ph = np.linspace(0, 2 * np.pi, 14, endpoint=False)
    er = np.stack([np.cos(th), np.zeros_like(th), np.sin(th)], axis=1)
    c = er * rc[:, None]
    P = c[:, None, :] + (rho[:, None] * np.cos(ph)[None, :])[:, :, None] * er[:, None, :] \
        + (0.85 * rho[:, None] * np.sin(ph)[None, :])[:, :, None] * np.array([0, 1.0, 0])[None, None, :]
    parts = [loft_arrays(P)]
    tang = np.array([-np.sin(th[-1]), 0, np.cos(th[-1])])
    rng = np.random.default_rng(4)
    for i in range(9):                                   # tentacles spilling from the aperture
        d = tang + 0.45 * rng.normal(size=3); d /= np.linalg.norm(d)
        a0 = c[-1] + 0.3 * rho[-1] * rng.normal(size=3)
        parts.append(long_bone(a0, a0 + d * r_out * rng.uniform(0.7, 1.2), 0.028 * r_out / 0.35, 0.006, shaft=1.0, I=7, J=6, bow=0.04))
    parts.append(ellipsoid(c[-1] + tang * 0.3 * rho[-1], (rho[-1] * 0.8,) * 3))
    return join_arrays(parts)


def fish_arrays(L=0.34):
    t = np.linspace(0, 1, 14)
    r = 0.115 * L * np.sin(np.pi * np.clip(t * 0.93 + 0.04, 0, 1)) ** 0.7 * (1 - 0.55 * t ** 3)
    ph = np.linspace(0, 2 * np.pi, 8, endpoint=False)
    P = np.stack([(0.45 * r[:, None] * np.cos(ph)[None, :]), (-0.5 * L + t * L)[:, None] * np.ones((1, 8)), r[:, None] * np.sin(ph)[None, :]], axis=2)
    tail = long_bone((0, 0.42 * L, 0), (0, 0.62 * L, 0), 0.02 * L, 0.13 * L, shaft=1.0, flat=0.12, hint=(1, 0, 0), I=5, J=8)
    return join_arrays([loft_arrays(P), tail])


def mosasaur_arrays(L=9.0):
    t = np.linspace(0, 1, 60)
    r = np.interp(t, [0, 0.03, 0.12, 0.22, 0.45, 0.62, 0.85, 1.0], [0.02, 0.16, 0.36, 0.52, 0.62, 0.45, 0.18, 0.05]) * L / 9.0
    ph = np.linspace(0, 2 * np.pi, 14, endpoint=False)
    yy = -0.5 * L + t * L
    zz = 0.12 * np.sin(t * 5.0) * (t > 0.5)
    P = np.stack([(0.8 * r[:, None] * np.cos(ph)[None, :]), yy[:, None] * np.ones((1, 14)), zz[:, None] + r[:, None] * np.sin(ph)[None, :]], axis=2)
    parts = [loft_arrays(P)]
    parts.append(long_bone((0, 0.36 * L, 0.0), (0, 0.52 * L, -0.75), 0.25, 0.30, shaft=1.0, flat=0.12, hint=(1, 0, 0), I=6, J=10))   # tail fluke
    for (y, sx, sc) in ((-0.22, 1, 1.0), (-0.22, -1, 1.0), (0.14, 1, 0.75), (0.14, -1, 0.75)):
        parts.append(long_bone((sx * 0.4, y * L, -0.25), (sx * 1.5 * sc, y * L + 0.9 * sc, -0.8 * sc), 0.2 * sc, 0.26 * sc, shaft=0.9, flat=0.18, hint=(0, 0, 1), I=6, J=8))
    return join_arrays(parts)


def make_sea(coll):
    rng = np.random.default_rng(8)
    out = dict(objs=[], movers=[])
    m_shell = mat_sea_simple("ammonite_shell", (0.62, 0.45, 0.28), 0.5)
    m_fish = mat_sea_simple("fish_silver", (0.42, 0.50, 0.55), 0.35)
    m_mosa = mat_sea_simple("mosasaur_dark", (0.020, 0.050, 0.075), 0.9)
    m_snow = mat_sea_simple("marine_snow", (0.55, 0.85, 1.0), 0.5, emit=0.3)

    def add(name, arrays, mat, loc, rot=(0, 0, 0), scale=1.0, me=None):
        if me is None:
            me = mesh_from_arrays(name, arrays[0], arrays[1]); clean_degenerate(me); me.materials.append(mat)
        ob = bpy.data.objects.new(name, me); coll.objects.link(ob)
        ob.location = loc; ob.rotation_euler = rot; ob.scale = (scale,) * 3
        out['objs'].append(ob)
        return ob
    amm = None
    for i, (loc, s, rz) in enumerate((((-4.6, -2.6, 5.4), 1.0, 0.4), ((4.9, 1.2, 5.9), 0.85, 2.6), ((-5.6, 3.8, 4.3), 0.6, 1.2), ((2.5, 6.5, 6.4), 0.7, 4.0))):
        o = add(f"SEA_ammonite_{i + 1}", ammonite_arrays(), m_shell, loc, (rng.uniform(-0.3, 0.3), rng.uniform(-0.4, 0.4), rz), s * 1.5, me=amm)
        amm = o.data
        out['movers'].append((o, np.array([0.0, 0.5, 0.12]) * rng.uniform(0.5, 1.0)))
    fish = None
    schools = [((-5.5, -2.0, -0.6), 12, (0.5, 0.0, -0.9), 0.3), ((5.0, 4.0, 0.2), 14, (-0.35, -0.2, 0.9), 0.2),
               ((1.0, 7.5, 4.8), 12, (0.3, 0.2, -1.0), -0.5), ((-3.0, -6.5, -1.4), 9, (0.6, 0.1, -0.8), 0.9)]
    for si, (c, n, vel, yaw) in enumerate(schools):
        par = bpy.data.objects.new(f"SEA_school_{si + 1}", None); coll.objects.link(par); par.location = c
        out['movers'].append((par, np.array(vel) * 0.55))
        for k in range(n):
            o = add(f"SEA_fish_{si + 1}_{k + 1:02d}", fish_arrays(), m_fish, rng.normal(size=3) * np.array([1.3, 1.6, 0.5]),
                    (rng.uniform(-0.1, 0.1), 0, math.atan2(-vel[0], vel[1]) + math.pi + rng.uniform(-0.2, 0.2)), rng.uniform(0.8, 1.5), me=fish)
            fish = o.data
            o.parent = par
    mo = add("SEA_mosasaur", mosasaur_arrays(), m_mosa, (-4.5, 9.5, -7.2), (0.05, 0.0, math.radians(110)), 1.0)
    out['movers'].append((mo, np.array([-0.35, 0.12, 0.0])))
    # marine snow: one mesh of tiny flakes
    vs, fs = [], []
    n_fl = 2000
    pos = np.stack([rng.uniform(-20, 20, n_fl), rng.uniform(-20, 20, n_fl), rng.uniform(-5, 9, n_fl)], axis=1)
    rxy = np.linalg.norm(pos[:, :2], axis=1)
    keep = (np.linalg.norm((pos - np.array([0, 0, 1.4])) * np.array([1, 0.8, 1.6]), axis=1) > 2.6) & ((rxy < 7.2) | (rxy > 16.5))
    pk = pos[keep]; nk = len(pk)
    rr = rng.uniform(0.005, 0.013, nk) * np.where(np.linalg.norm(pk[:, :2], axis=1) > 16, 2.2, 1.0)
    octa = np.array([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]], float)
    v = (pk[:, None, :] + rr[:, None, None] * octa[None, :, :]).reshape(-1, 3)
    tri = np.array([[0, 2, 4], [2, 1, 4], [1, 3, 4], [3, 0, 4], [2, 0, 5], [1, 2, 5], [3, 1, 5], [0, 3, 5]])
    f = (tri[None, :, :] + 6 * np.arange(nk)[:, None, None]).reshape(-1, 3)
    sme = mesh_from_arrays("marine_snow", v, f); sme.materials.append(m_snow)
    snow = add("SEA_marine_snow", None, m_snow, (0, 0, 0), me=sme)
    out['movers'].append((snow, np.array([0.0, 0.12, -0.04])))
    out['snow_count'] = int(keep.sum())
    # god rays: a sun through a broken "surface" gobo, scattered by a bounded block of water.  (A world
    # volume is infinite for a sun lamp and swallows it completely, so the water is a box around the scene.)
    sun_dir = np.array([0.22, -0.16, -1.0])
    sun = add_light(coll, "LIGHT_sun_rays", 'SUN', (0, 0, 20), tuple(np.array([0, 0, 20.0]) + sun_dir * 20), 0.0, (0.80, 0.97, 1.0), size=1.2)
    amb = add_light(coll, "LIGHT_sun_ambient", 'SUN', (0, 0, 21), tuple(np.array([0, 0, 21.0]) + sun_dir * 20), 0.0, (0.55, 0.85, 1.0), size=20.0)
    amb.data.use_shadow = False
    for l_, vf in ((sun, 3.2), (amb, 1.0)):
        try:
            l_.data.volume_factor = vf
        except Exception:
            pass
    G = 96; span = 52.0
    cx = (np.arange(G) + 0.5) / G * span - span / 2
    cells = np.stack(np.meshgrid(cx, cx, indexing='ij'), axis=-1).reshape(-1, 2)
    nz = vnoise(np.concatenate([cells, np.zeros((len(cells), 1))], axis=1), 0.36, 5, 2)
    thr = np.quantile(nz, 0.70)                       # 30 % of the surface lets the sun through
    h = span / G / 2
    blocked = cells[nz < thr]; nq = len(blocked)
    q = np.array([[-h, -h], [h, -h], [h, h], [-h, h]])
    gv = np.concatenate([(blocked[:, None, :] + q[None, :, :]).reshape(-1, 2), np.full((nq * 4, 1), 15.0)], axis=1)
    gf = np.arange(nq * 4).reshape(-1, 4)
    me = mesh_from_arrays("gobo", gv, gf, smooth=False)
    gobo = bpy.data.objects.new("SEA_surface_gobo", me); coll.objects.link(gobo)
    gobo.location = tuple(-sun_dir * 15.0 * np.array([1, 1, 0]))
    gm, nt, o = new_material("gobo_black")
    bs = nt.new('ShaderNodeBsdfDiffuse'); bs.inputs['Color'].default_value = (0, 0, 0, 1); nt.link(bs.outputs[0], o.inputs[0])
    me.materials.append(gm)
    gobo.visible_camera = False
    out['objs'].append(gobo)
    out['movers'].append((gobo, np.array([0.30, 0.12, 0.0])))
    # the water itself
    bx = np.array([[-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1], [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]], float)
    bf = np.array([[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]])
    wme = mesh_from_arrays("water", bx * np.array([18.0, 18.0, 11.5]) + np.array([0, 0, 2.5]), bf, smooth=False)
    water = bpy.data.objects.new("SEA_water_volume", wme); coll.objects.link(water)
    wm, nt, o = new_material("sea_water_volume")
    vsc = nt.new('ShaderNodeVolumeScatter')
    vsc.inputs['Color'].default_value = (0.065, 0.34, 0.74, 1); vsc.inputs['Anisotropy'].default_value = 0.45
    wd = nt.value(0.0, "D")
    nt.link(wd.outputs[0], vsc.inputs['Density'])
    nt.link(vsc.outputs[0], o.inputs['Volume'])
    wme.materials.append(wm)
    out['objs'].append(water)
    out['amb'] = amb; out['water'] = water; out['water_mat'] = wm
    out['sun'] = sun; out['gobo'] = gobo
    return out


# =====================================================================================
# 11. ANIMATION + EVENTS
# =====================================================================================
def ease(f, f0, f1):
    return float(sstep((f - f0) / float(f1 - f0)))


def swim_pose(f):
    """Flipper stroke (one stroke = SWIM_PERIOD frames), slight head/tail/body motion.
    Returns {bone: (quaternion in bone space)} and the root bob (bone space)."""
    env = ease(f, F_ALIVE[0], F_ALIVE[0] + 75)
    ph = 2 * math.pi * (f - F_ALIVE[0]) / SWIM_PERIOD
    rad = math.radians
    own = {}

    def R(axis, ang):
        return Matrix.Rotation(ang, 3, axis)
    lay = RIG_BONES
    for sd, sn in ((1.0, 'L'), (-1.0, 'R')):
        d1 = (lay[f'FL1.{sn}'][1] - lay[f'FL1.{sn}'][0]); d1 = Vector(d1 / np.linalg.norm(d1))
        d3 = (lay[f'FL3.{sn}'][1] - lay[f'FL3.{sn}'][0]); d3 = Vector(d3 / np.linalg.norm(d3))
        flap = rad(7 + 21 * math.sin(ph)) * env
        sweep = rad(9 * math.sin(ph + math.pi / 2)) * env
        twist = rad(15 * math.sin(ph - math.pi / 2)) * env
        own[f'FL1.{sn}'] = R('Y', -flap * sd) @ R('Z', -sweep * sd) @ R(d1, twist * sd)
        own[f'FL2.{sn}'] = R('Y', -rad(11 * math.sin(ph - 0.9)) * env * sd) @ R(d1, rad(7 * math.sin(ph - math.pi / 2 - 0.5)) * env * sd)
        own[f'FL3.{sn}'] = R('Y', -rad(15 * math.sin(ph - 1.7)) * env * sd) @ R(d3, rad(8 * math.sin(ph - math.pi / 2 - 1.0)) * env * sd)
        own[f'RL1.{sn}'] = R('Y', -rad(7 * math.sin(ph + math.pi)) * env * sd) @ R('Z', -rad(6 * math.sin(ph + 2.0)) * env * sd)
        own[f'RL2.{sn}'] = R('Y', -rad(7 * math.sin(ph + math.pi - 0.9)) * env * sd)
    own['neck'] = R('X', rad(2.2 * math.sin(ph + 0.4)) * env) @ R('Z', rad(1.6 * math.sin(ph * 0.5)) * env)
    own['head'] = R('X', rad(2.8 * math.sin(ph + 1.0)) * env) @ R('Z', rad(2.0 * math.sin(ph * 0.5 + 0.6)) * env)
    own['tail'] = R('X', rad(5 * math.sin(ph + 1.2)) * env) @ R('Z', rad(3 * math.sin(ph * 0.5)) * env)
    own['root'] = R('X', rad(1.6 * math.sin(ph - 0.5)) * env) @ R('Y', rad(0.8 * math.sin(ph * 0.5)) * env)
    return own, 0.055 * math.sin(ph - math.pi / 2 - 0.5) * env


def animate(scene, S):
    """S: namespace dict with everything built.  Creates all keyframes; returns timing info for events."""
    info = {}
    bones, blobs, body, arm = S['bones'], S['blobs'], S['body'], S['arm']
    # ---- 01 bones pop in, in order, with a squash-and-settle ----
    nb = len(bones)
    info['bone_frames'] = []
    f_hide = F_FORMS[1] - 2
    for i, ob in enumerate(bones):
        f0 = bone_frame(i, nb)
        info['bone_frames'].append(f0)
        set_keys_vec(ob, "scale", [(0, (0, 0, 0)), (f0 - 1, (0, 0, 0)), (f0 + 2, (1.16, 1.16, 0.84)), (f0 + 5, (0.95, 0.95, 1.07)),
                                   (f0 + 8, (1, 1, 1))], 'BEZIER')
        set_hidden(ob, [(0, True), (f0 - 1, False), (f_hide, True), (F_XRAY[0] - 2, False), (F_XRAY[3] + 2, True)])
    # ---- 02 blobs drop onto the bones and squash ----
    nbl = len(blobs)
    info['blob_frames'] = []
    for i, ob in enumerate(blobs):
        f0 = blob_frame(i, nbl) - 5
        info['blob_frames'].append(f0 + 5)
        z = ob.location[2]; s = tuple(ob.scale)
        set_keys(ob, "location", [(0, z + 0.9), (f0, z + 0.9), (f0 + 5, z)], 2, 'LINEAR')
        set_keys_vec(ob, "scale", [(f, (s[0] * c[0], s[1] * c[1], s[2] * c[2])) for f, c in
                                   ((0, (0, 0, 0)), (f0, (0.001, 0.001, 0.001)), (f0 + 1, (0.9, 0.9, 1.05)), (f0 + 5, (1.14, 1.14, 0.70)),
                                    (f0 + 8, (0.96, 0.96, 1.06)), (f0 + 11, (1, 1, 1)))], 'BEZIER')
        set_hidden(ob, [(0, True), (f0, False), (f_hide, True)])
    # ---- 03 skin grows; 04/05 shape-key morphs; 06 paint ----
    tree = S['mat_body'].node_tree

    def keyval(name, keys):
        set_keys(tree, 'nodes["%s"].outputs[0].default_value' % name, keys)
    g0, g1 = F_FORMS[0], F_FORMS[1] - 8
    info['grow'] = (g0, g1)
    keyval("G", [(0, -0.05), (g0, -0.05), (g1, 1.02), (g1 + 1, 2.0)])
    set_hidden(body, [(0, True), (g0, False)])
    sk = body.data.shape_keys
    set_keys(sk, 'key_blocks["04_detail"].value', [(0, 0.0)] + [(f, ease(f, *F_DETAIL)) for f in range(F_DETAIL[0], F_DETAIL[1] + 1)])
    set_keys(sk, 'key_blocks["05_fine_detail"].value', [(0, 0.0)] + [(f, ease(f, *F_FINE)) for f in range(F_FINE[0], F_FINE[1] + 1)])
    for i, (a, b) in enumerate(PAINT_FRAMES):
        lo, hi = (-0.3, 1.35) if i < 4 else (0.0, 1.0)
        keyval(f"T{i + 1}", [(0, lo), (a, lo), (b, hi)])
    # ---- 07 alive: studio dissolves into the sea ----
    a0 = F_ALIVE[0]
    key_fade('studio', [(0, 1.0), (a0, 1.0), (a0 + 28, 0.0)])
    key_fade('sea', [(0, 0.0), (a0 + 4, 0.0), (a0 + 60, 1.0)])
    key_fade('xray', [(0, 0.0), (F_XRAY[0], 0.0), (F_XRAY[1], 1.0), (F_XRAY[2], 1.0), (F_XRAY[3], 0.0)])
    st = S['studio']
    for nm in ('base', 'rod', 'cyc'):
        set_hidden(st[nm], [(0, False), (a0 + 29, True)])
    for nm, k_sea in (('key', 0.30), ('rim', 0.40), ('fill', 0.45), ('wash', 0.0)):
        ld = st[nm].data; e0 = ld.energy
        set_keys(ld, "energy", [(0, e0), (a0, e0), (a0 + 60, e0 * k_sea)])
    sea = S['sea']
    set_keys(sea['sun'].data, "energy", [(0, 0.0), (a0 + 2, 0.0), (a0 + 70, S['sun_energy'])])
    wt = scene.world.node_tree
    set_keys(wt, 'nodes["sea"].outputs[0].default_value', [(0, 0.0), (a0, 0.0), (a0 + 55, 1.0)])
    set_keys(sea['water_mat'].node_tree, 'nodes["D"].outputs[0].default_value', [(0, 0.0), (a0 + 3, 0.0), (a0 + 60, S['sea_density'])])
    set_keys(sea['amb'].data, "energy", [(0, 0.0), (a0 + 2, 0.0), (a0 + 70, S['amb_energy'])])
    for o in sea['objs']:
        set_hidden(o, [(0, True), (a0 + 3, False)])
    for o, vel in sea['movers']:
        base = np.array(o.location)
        set_keys_vec(o, "location", [(f, tuple(base + vel * ((f - a0) / FPS - 5.0))) for f in (a0, NFRAMES)])
    # ---- swimming ----
    frames = [0] + list(range(a0 - 2, NFRAMES + 1, 2))
    quats = {name: [] for name in RIG_BONES}
    bob = []
    Mroot = arm.pose.bones['root'].bone.matrix_local.to_3x3()
    for f in frames:
        own, dz = swim_pose(f)
        for name, Ro in own.items():
            M = arm.pose.bones[name].bone.matrix_local.to_3x3()
            q = (M.inverted() @ Ro @ M).to_quaternion()
            if quats[name] and Quaternion(quats[name][-1][1]).dot(q) < 0:
                q.negate()
            quats[name].append((f, tuple(q)))
        bob.append((f, tuple(Mroot.inverted() @ Vector((0.0, 0.0, dz)))))
    for name, ks in quats.items():
        set_keys_vec(arm, 'pose.bones["%s"].rotation_quaternion' % name, ks, 'BEZIER')
    set_keys_vec(arm, 'pose.bones["root"].location', bob, 'BEZIER')
    return info


def build_events(S, info, acc_pts):
    nb = len(S['bones'])
    bone_v = [len(o.data.vertices) for o in S['bones']]
    blob_v = len(S['blobs'][0].data.vertices)
    N = S['B'].n
    grow_sorted = np.sort(S['grow'])
    n3, n4, n5 = STROKES['03_forms'], STROKES['04_detail'], STROKES['05_fine_detail']
    stages = [("00_armature", 0, F_BONES[0]), ("01_bones", *F_BONES), ("02_blobs", *F_BLOBS), ("03_forms", *F_FORMS),
              ("04_detail", *F_DETAIL), ("05_fine_detail", *F_FINE), ("06_paint", *F_PAINT), ("07_alive", *F_ALIVE)]
    af = np.array([a[0] for a in acc_pts], float); av = np.array([a[1] for a in acc_pts], float)
    g0, g1 = info['grow']
    frames = []
    for f in range(NFRAMES):
        stage = [s for s in stages if s[1] <= f < s[2]][0][0]
        shown = sum(1 for bf in info['bone_frames'] if f >= bf)
        landed = sum(1 for bf in info['blob_frames'] if f >= bf)
        G = -0.05 + (1.02 + 0.05) * (f - g0) / float(g1 - g0) if g0 <= f <= g1 else (-0.05 if f < g0 else 2.0)
        revealed = int(np.searchsorted(grow_sorted, G, 'left'))
        v4 = ease(f, *F_DETAIL); v5 = ease(f, *F_FINE)
        strokes = int(round(n3 * revealed / float(N) + n4 * v4 + n5 * v5))
        on_armature = int(sum(bone_v[:shown])) + int(landed * blob_v)      # bones + blobs placed so far
        verts = max(on_armature, revealed)                                 # then the one clay mesh as it closes
        pl = sum(1 for (a, b) in PAINT_FRAMES if f >= a)
        frames.append(dict(frame=f, time=round(f / FPS, 4), stage=stage, strokes=strokes, bones=shown, blobs=landed,
                           vertices=verts, accuracy=round(float(np.interp(f, af, av)), 2), paint_layer=f"{pl}/{len(PAINT_FRAMES)}",
                           xray=bool(F_XRAY[0] <= f <= F_XRAY[3])))
    ev = dict(
        meta=dict(fps=FPS, frames=NFRAMES, resolution=[1080, 1350], total_length_m=TOTAL_LENGTH,
                  notes=dict(strokes="cumulative sculpt dabs; follows the grow reveal (03) and the shape-key values (04, 05) exactly",
                             vertices="vertices of the clay on the armature: bones shown + blobs landed (01, 02), then the single body mesh "
                                      "as its skin closes over them (03; never less than the bones + blobs it covers), constant from 04 on",
                             accuracy="mean IoU (%) of 4 orthographic silhouettes vs ref_mask_*.png; measured at the checkpoints listed in "
                                      "accuracy_checkpoints (real renders), linear in between; during 03 linear in revealed-vertex fraction; "
                                      "held at the final sculpt value while swimming",
                             paint_layer="layers started / total")),
        stages=[dict(name=s[0], start_frame=s[1], end_frame=s[2], start=round(s[1] / FPS, 3), end=round(s[2] / FPS, 3)) for s in stages],
        xray=dict(start_frame=F_XRAY[0], full_from=F_XRAY[1], full_to=F_XRAY[2], end_frame=F_XRAY[3]),
        paint_layers=[dict(n=i + 1, name=PAINT_NAMES[i], start_frame=a, end_frame=b) for i, (a, b) in enumerate(PAINT_FRAMES)],
        totals=dict(bones=nb, blobs=len(S['blobs']), strokes=n3 + n4 + n5, strokes_per_pass=dict(STROKES), vertices=N,
                    accuracy_per_pass=S['acc_pass'], accuracy_per_view=S['acc_views']),
        accuracy_checkpoints=[dict(frame=int(a), accuracy=round(float(b), 2)) for a, b in acc_pts],
        frames=frames)
    json.dump(ev, open(os.path.join(HERE, "events.json"), "w"), indent=1)
    return ev


# =====================================================================================
# 12. MAIN
# =====================================================================================
def bone_frame(i, nb):
    return F_BONES[0] + int(round((F_BONES[1] - F_BONES[0] - 12) * i / (nb - 1)))


def blob_frame(i, n):
    return F_BLOBS[0] + int(round((F_BLOBS[1] - F_BLOBS[0] - 14) * i / (n - 1))) + 5


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    setup_render(scene); make_world(scene)
    C = {n: new_collection(n) for n in ("00_armature_studio", "01_bones", "02_blobs", "03_forms", "04_detail",
                                        "05_fine_detail", "06_paint", "07_alive")}
    S = {}
    S['studio'] = make_studio(C["00_armature_studio"])
    ivory = mat_clay("clay_ivory_bone", (0.70, 0.60, 0.42), rough=0.60, sss=0.30, emit_fade='xray')
    terra = mat_clay("clay_terracotta_muscle", (0.235, 0.058, 0.034), rough=0.64, sss=0.12)
    # ---------- pass 01 ----------
    t = time.time()
    S['bones'] = make_skeleton(C["01_bones"], ivory)
    TIMES['01_bones'] = time.time() - t
    log("01_bones: %d bones, %d vertices" % (len(S['bones']), sum(len(o.data.vertices) for o in S['bones'])))
    # ---------- pass 02 ----------
    t = time.time()
    S['blobs'], blobs = make_blobs(C["02_blobs"], terra)
    TIMES['02_blobs'] = time.time() - t
    log("02_blobs: %d blobs" % len(blobs))
    # ---------- pass 03 ----------
    t = time.time()
    voxel = 0.016 if QUICK else 0.0078
    for a in ARGV:
        if a.startswith("--voxel="):
            voxel = float(a.split("=")[1])
    B = build_body(blobs, voxel)
    basis = sculpt_forms(B)
    TIMES['03_forms'] = time.time() - t
    t = time.time(); det = sculpt_detail(B); TIMES['04_detail'] = time.time() - t
    t = time.time(); fine = sculpt_fine(B, det); TIMES['05_fine_detail'] = time.time() - t
    log("strokes:", STROKES, "total", sum(STROKES.values()))
    # the animal is exactly 4.6 m from the tip of the beak to the tip of the tail (smoothing ate a little)
    L_raw = float(fine[B.part == 6, 1].max() - fine[B.part == 1, 1].min())
    kL = TOTAL_LENGTH / L_raw
    basis, det, fine = basis * kL, det * kL, fine * kL
    B.co_target = B.co_target * kL
    S['length_m'] = float(fine[B.part == 6, 1].max() - fine[B.part == 1, 1].min())
    log("beak tip -> tail tip: %.4f m sculpted, scaled by %.4f to %.4f m" % (L_raw, kL, S['length_m']))
    # ---------- pass 06 ----------
    t = time.time()
    layers = paint_layers(B, B.co_target, det, fine)
    seeds = [c for (c, r, ax, lab) in blobs if lab in ("body_core", "skull_back", "neck", "flipper_muscle", "rear_flipper", "tail")]
    grow = grow_field(B, basis, seeds)
    eyeL, eyeR = eye_center(1.0), eye_center(-1.0)
    # the painted eye sits on the sculpted eyeball surface
    for e_ in (eyeL, eyeR):
        i = int(np.argmin(np.linalg.norm(fine - e_[None, :], axis=1))); e_[:] = fine[i]
    beak = head_xyz(np.array([0.02]), np.array([0.0]))[0] * np.array([0, 1, 1])
    mbody = mat_body(eyeL, eyeR, float(fine[:, 1].min()), float(fine[:, 1].max()), beak)
    arm = make_rig(C["07_alive"])
    RIG_BONES.update(rig_layout())
    body, k4, k5 = make_body_object(C["03_forms"], B, basis, det, fine, layers, grow, mbody, arm)
    for cn in ("04_detail", "05_fine_detail", "06_paint"):
        C[cn].objects.link(body)                  # the same single mesh carries every later pass
    TIMES['06_paint'] = time.time() - t
    S.update(B=B, body=body, k4=k4, k5=k5, arm=arm, mat_body=mbody, grow=grow)
    for ob in S['bones']:
        parent_to_bone(ob, arm, ob["rig"])
    for nm, loc in (("FOCUS_head", np.array([0.10, p['head_y0'] + 0.17 * p['head_L'], 0.02 * K_SCALE]) + OFF),
                    ("FOCUS_flipper", flip_xyz('ff', 0.55, 0.0, 0.0, 1.0)[0] + OFF)):
        e = bpy.data.objects.new(nm, None); e.empty_display_size = 0.2; e.location = loc
        C["00_armature_studio"].objects.link(e); S[nm] = e
    bpy.context.view_layer.update()
    # ---------- do the bones fit inside the final skin? ----------
    from mathutils.bvhtree import BVHTree
    bvh = BVHTree.FromPolygons((fine + OFF).tolist(), B.quads.tolist())
    def bone_fit(fix):
        out_n, tot_n, worst, offenders = 0, 0, 0.0, {}
        for ob in S['bones']:
            mw = ob.matrix_world; mwi = mw.inverted()
            changed = False
            for v_ in ob.data.vertices:
                w = mw @ v_.co
                loc, nrm, idx, dist = bvh.find_nearest(w)
                tot_n += 1
                side = (w - loc).dot(nrm)
                if side > 0.002:
                    out_n += 1; worst = max(worst, dist)
                    offenders[ob.name] = max(offenders.get(ob.name, 0.0), dist)
                if fix and side > -0.006:              # the sculptor trims the bone back under the skin
                    v_.co = mwi @ (loc - nrm * 0.010); changed = True
            if changed:
                ob.data.update()
        return 100.0 * (1 - out_n / max(1, tot_n)), worst, offenders
    pct0, worst0, off0 = bone_fit(True)
    log("bones vs final skin before trimming: %.2f%% of vertices inside (worst protrusion %.1f mm)" % (pct0, worst0 * 1000))
    log("  trimmed:", sorted(((round(v * 1000), k) for k, v in off0.items()), reverse=True)[:25])
    S['bones_inside_pct'], worst, _ = bone_fit(False)
    S['bones_trimmed'] = len(off0)
    log("bones inside the final skin: %.2f%% of vertices (worst protrusion %.1f mm)" % (S['bones_inside_pct'], worst * 1000))
    # ---------- accuracy after every pass ----------
    t = time.time()
    acc = Accuracy(scene, C["00_armature_studio"])
    pts = [(F_BONES[0], 0.0)]
    acc_pass, acc_views = {}, {}
    nb, nbl = len(S['bones']), len(S['blobs'])
    steps_b = [nb // 6, nb // 3, nb // 2, 2 * nb // 3, 5 * nb // 6, nb] if not QUICK else [nb // 2, nb]
    for k in steps_b:
        last = k == nb
        m, pv = acc.measure("01_bones_%03d" % k, set(S['bones'][:k]), os.path.join(HERE, "accuracy_01_bones.png") if last else None)
        pts.append((bone_frame(k - 1, nb) + 8, m))
    acc_pass['01_bones'] = round(m, 2); acc_views['01_bones'] = pv
    pts.append((blob_frame(0, nbl) - 1, m))            # nothing changes until the first blob lands
    for k in ([nbl // 4, nbl // 2, 3 * nbl // 4, nbl] if not QUICK else [nbl]):
        last = k == nbl
        m, pv = acc.measure("02_blobs_%03d" % k, set(S['bones']) | set(S['blobs'][:k]), os.path.join(HERE, "accuracy_02_blobs.png") if last else None)
        pts.append((blob_frame(k - 1, nbl) + 6, m))
    acc_pass['02_blobs'] = round(m, 2); acc_views['02_blobs'] = pv
    m_blobs = m
    k4.value = 0.0; k5.value = 0.0
    m, pv = acc.measure("03_forms", {body}, os.path.join(HERE, "accuracy_03_forms.png"))
    acc_pass['03_forms'] = round(m, 2); acc_views['03_forms'] = pv
    pts.append((F_DETAIL[0], m))                       # held until the detail shape key starts to move
    g0, g1 = F_FORMS[0], F_FORMS[1] - 8
    gs = np.sort(grow)
    for f in np.linspace(g0, g1, 9):
        G = -0.05 + 1.07 * (f - g0) / float(g1 - g0)
        frac = np.searchsorted(gs, G) / float(B.n)
        pts.append((int(f), m_blobs + (m - m_blobs) * frac))
    for f in ([F_DETAIL[0] + 15, F_DETAIL[0] + 30, F_DETAIL[0] + 45, F_DETAIL[1]] if not QUICK else [F_DETAIL[1]]):
        k4.value = ease(f, *F_DETAIL)
        last = f == F_DETAIL[1]
        m, pv = acc.measure("04_detail_%03d" % f, {body}, os.path.join(HERE, "accuracy_04_detail.png") if last else None)
        pts.append((f, m))
    acc_pass['04_detail'] = round(m, 2); acc_views['04_detail'] = pv
    for f in ([F_FINE[0] + 22, F_FINE[1]] if not QUICK else [F_FINE[1]]):
        k5.value = ease(f, *F_FINE)
        last = f == F_FINE[1]
        m, pv = acc.measure("05_fine_%03d" % f, {body}, os.path.join(HERE, "accuracy_05_fine_detail.png") if last else None)
        pts.append((f, m))
    acc_pass['05_fine_detail'] = round(m, 2); acc_views['05_fine_detail'] = pv
    m, pv = acc.measure("06_paint", {body}, os.path.join(HERE, "accuracy_06_paint.png"))
    acc_pass['06_paint'] = round(m, 2); acc_views['06_paint'] = pv
    pts.append((F_PAINT[1], m)); pts.append((NFRAMES, m))
    pts.sort(key=lambda a: a[0])
    S['acc_pass'] = acc_pass; S['acc_views'] = acc_views
    TIMES['accuracy'] = time.time() - t
    # ---------- 07 alive ----------
    t = time.time()
    S['sea'] = make_sea(C["07_alive"]); log("sea built")
    S['sun_energy'] = 12.0; S['amb_energy'] = 2.1; S['sea_density'] = 0.018
    sched = camera_schedule(np.array(S["FOCUS_head"].location), flip_xyz('ff', 0.35, 0.0, 0.0, 1.0)[0] + OFF,
                            flip_xyz('ff', 0.78, 0.0, 0.0, 1.0)[0] + OFF)
    cam = make_camera(C["00_armature_studio"], sched); scene.camera = cam
    sd = bpy.data.cameras.new("STILL_cam"); sd.sensor_fit = 'VERTICAL'; sd.sensor_height = 36.0; sd.lens = 50; sd.clip_end = 200
    scam = bpy.data.objects.new("STILL_cam", sd); C["00_armature_studio"].objects.link(scam)
    loc, rot = cam_pose((-35, 14, 11.2, 0.0, -0.15, 1.30, 50, 8))
    scam.location = loc; scam.rotation_euler = rot
    log("camera built")
    info = animate(scene, S)
    log("animation built")
    TIMES['07_alive'] = time.time() - t
    ev = build_events(S, info, pts)
    scene.frame_set(0)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "archelon.blend"))
    log("saved archelon.blend")
    # ---------- stats ----------
    loc_n = sum(1 for _ in open(os.path.join(HERE, "build.py")))
    stats = dict(lines_of_code=loc_n, bones=nb, blobs=nbl, strokes=dict(STROKES), strokes_total=sum(STROKES.values()),
                 final_vertices=B.n, length_m=round(S['length_m'], 4), accuracy_per_pass=acc_pass, accuracy_per_view_final=acc_views['06_paint'],
                 time_per_pass_s={k: round(v, 1) for k, v in TIMES.items()}, build_seconds=round(time.time() - T0, 1),
                 bones_inside_pct=round(S['bones_inside_pct'], 2), bones_trimmed=S['bones_trimmed'], paint_layers=len(PAINT_FRAMES), voxel_size=voxel,
                 marine_snow=S['sea']['snow_count'])
    json.dump(stats, open(os.path.join(HERE, "build_stats.json"), "w"), indent=1)
    log("stats:", stats)
    # ---------- stills ----------
    if "--no-stills" not in ARGV:
        pct = 50 if QUICK else 100
        for name, f, c_ in (("still_bones", F_BLOBS[0] - 1, scam), ("still_blobs", F_FORMS[0] - 1, scam), ("still_clay", F_PAINT[0] - 1, scam),
                            ("closeup_head", F_PAINT[0] - 1, cam), ("still_painted", F_ALIVE[0] - 1, scam), ("still_alive", 880, cam)):
            scene.camera = c_
            render_still(scene, os.path.join(HERE, name + ".png"), f, pct)
        scene.camera = cam
    log("build done in %.1fs" % (time.time() - T0))


if __name__ == "__main__":
    main()
