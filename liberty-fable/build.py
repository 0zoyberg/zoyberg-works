"""build.py - Statue of Liberty on Liberty Island. 100% procedural, Blender 5.3, headless.

Run:  blender -b -P build.py            (build + save liberty.blend + renders + stats.md)
      blender -b -P build.py -- --no-render | --quick | --t0 <epoch of work start>

Contract: 1 unit = 1 m, Z up, statue axis x=0,y=0, she faces -Y, water z=0.
"""
import bpy, sys, os, math, time, random
import numpy as np
from mathutils import Vector, Matrix

T_BUILD0 = time.time()
HERE = os.path.dirname(os.path.abspath(__file__))
ARGV = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
NO_RENDER = '--no-render' in ARGV
QUICK = '--quick' in ARGV
T0_WORK = float(ARGV[ARGV.index('--t0') + 1]) if '--t0' in ARGV else None
rng = np.random.default_rng(1886)
random.seed(1886)
pi = math.pi

GROUND = 2.0            # island ground above water
FORT_TOP = 10.0         # terreplein of the star fort
PED0 = 22.0             # top of foundation = bottom of pedestal (20 m above ground)
PED_H = 27.0
ZS = PED0 + PED_H       # 49.0 statue base; torch tip at ZS + 46

STAGES = {1: '01_harbour_island', 2: '02_fort_wood', 3: '03_pedestal_core', 4: '04_pedestal_details',
          5: '05_iron_armature', 6: '06_copper_feet_chain', 7: '07_copper_robe', 8: '08_left_arm_tablet',
          9: '09_right_arm', 10: '10_torch_flame', 11: '11_head_face', 12: '12_crown_rays',
          13: '13_environment', 14: '14_materials_light'}
COLL, ORDER, STAGE_TIME, MAT, FOCUS, INFO = {}, {}, {}, {}, {}, {}

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
for k, nm in STAGES.items():
    c = bpy.data.collections.new(nm)
    scene.collection.children.link(c)
    COLL[k] = c
    ORDER[k] = 0


# ============================================================ math helpers
def smoothstep(x, a, b):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def pleat(ph, sharp=0.6):
    """Cloth pipe-fold profile: 0 in the narrow crease, 1 on the rounded crown."""
    return np.abs(np.sin(ph * 0.5)) ** sharp


def gauss(x, z, x0, z0, sx, sz):
    return np.exp(-((x - x0) / sx) ** 2 - ((z - z0) / sz) ** 2)


def gblur(A, sigma, axis, wrap=False):
    if sigma <= 0:
        return A
    r = max(1, int(3 * sigma + 0.5))
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    out = np.zeros_like(A, dtype=float)
    if wrap:
        for i, w in zip(range(-r, r + 1), k):
            out += w * np.roll(A, i, axis)
        return out
    pad = [(0, 0)] * A.ndim
    pad[axis] = (r, r)
    Ap = np.pad(A, pad, mode='edge')
    n = A.shape[axis]
    for i, w in enumerate(k):
        sl = [slice(None)] * A.ndim
        sl[axis] = slice(i, i + n)
        out += w * Ap[tuple(sl)]
    return out


def smooth_tab(z, zk, vk, sigma=0.08):
    """Piecewise-linear table, softly rounded (sigma in table units)."""
    zz = np.linspace(zk[0], zk[-1], 2000)
    v = np.interp(zz, zk, vk)
    v = gblur(v, sigma / (zz[1] - zz[0]), 0)
    return np.interp(z, zz, v)


def per_interp(th, deg, vals):
    return np.interp(th, np.radians(deg), vals, period=2 * pi)


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


def catmull(pts, n):
    """Resample a polyline as a smooth Catmull-Rom curve with n points."""
    p = np.asarray(pts, float)
    p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    segs = len(p) - 3
    t = np.linspace(0, segs, n)
    i = np.minimum(t.astype(int), segs - 1)
    u = (t - i)[:, None]
    p0, p1, p2, p3 = p[i], p[i + 1], p[i + 2], p[i + 3]
    return 0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u
                  + (-p0 + 3 * p1 - 3 * p2 + p3) * u ** 3)


def path_frames(path, ref=(1, 0, 0)):
    T = np.gradient(path, axis=0)
    T /= np.linalg.norm(T, axis=1)[:, None]
    Nn = np.zeros_like(path)
    r = np.asarray(ref, float)
    n = r - T[0] * np.dot(r, T[0])
    n /= np.linalg.norm(n)
    for i in range(len(path)):
        n = n - T[i] * np.dot(n, T[i])
        n /= np.linalg.norm(n)
        Nn[i] = n
    B = np.cross(T, Nn)
    return T, Nn, B


def sweep(path, R, ref=(1, 0, 0)):
    """Tube: path (nv,3), R (nv,nu) radius per row/angle -> grid P (nv,nu,3), wraps in u."""
    nv, nu = R.shape
    T, Nn, B = path_frames(path, ref)
    ang = np.linspace(0, 2 * pi, nu, endpoint=False)
    return (path[:, None, :] + R[:, :, None] * (np.cos(ang)[None, :, None] * Nn[:, None, :]
                                                 + np.sin(ang)[None, :, None] * B[:, None, :]))


def cap_profile(nv, c0=0.0, c1=0.0):
    """Radius multiplier along a tube with rounded end caps (c0,c1 = cap fraction)."""
    t = np.linspace(0, 1, nv)
    m = np.ones(nv)
    if c0 > 0:
        k = t < c0
        m[k] = np.sqrt(np.clip(1 - (1 - t[k] / c0) ** 2, 0, 1))
    if c1 > 0:
        k = t > 1 - c1
        m[k] = np.sqrt(np.clip(1 - (1 - (1 - t[k]) / c1) ** 2, 0, 1))
    return np.maximum(m, 0.02)


# ============================================================ mesh helpers
def grid_quads(nv, nu, wrap):
    i = np.arange(nv - 1)[:, None]
    j = np.arange(nu if wrap else nu - 1)[None, :]
    j1 = (j + 1) % nu
    return np.stack([i * nu + j, i * nu + j1, (i + 1) * nu + j1, (i + 1) * nu + j], -1).reshape(-1, 4)


def grid_normals(P, wrap):
    du = (np.roll(P, -1, 1) - np.roll(P, 1, 1)) if wrap else np.gradient(P, axis=1)
    dv = np.gradient(P, axis=0)
    n = np.cross(du, dv)
    ln = np.linalg.norm(n, axis=2, keepdims=True)
    n = np.where(ln > 1e-9, n / np.maximum(ln, 1e-9), np.array([0, 0, 1.0]))
    return n


def grid_cavity(P, N, wrap, s=3.0, scale=0.10):
    B = gblur(gblur(P, s, 1, wrap), s, 0, False)
    return np.clip(np.einsum('ijk,ijk->ij', B - P, N) / scale, -1, 1)


def mk_mesh(name, V, Q=None, T=None, mq=None, mt=None, col=None, smooth=False, normals=None):
    me = bpy.data.meshes.new(name)
    V = np.ascontiguousarray(V, dtype=np.float32).reshape(-1, 3)
    Q = np.zeros((0, 4), np.int32) if Q is None else np.asarray(Q, np.int32).reshape(-1, 4)
    T = np.zeros((0, 3), np.int32) if T is None else np.asarray(T, np.int32).reshape(-1, 3)
    nq, nt = len(Q), len(T)
    me.vertices.add(len(V))
    me.vertices.foreach_set('co', V.ravel())
    loops = np.concatenate([Q.ravel(), T.ravel()]).astype(np.int32)
    me.loops.add(len(loops))
    me.loops.foreach_set('vertex_index', loops)
    me.polygons.add(nq + nt)
    me.polygons.foreach_set('loop_start', np.concatenate([np.arange(nq) * 4, nq * 4 + np.arange(nt) * 3]).astype(np.int32))
    if mq is not None or mt is not None:
        mi = np.concatenate([np.zeros(nq, np.int32) if mq is None else np.asarray(mq, np.int32),
                             np.zeros(nt, np.int32) if mt is None else np.asarray(mt, np.int32)])
        me.polygons.foreach_set('material_index', mi)
    me.polygons.foreach_set('use_smooth', np.full(nq + nt, bool(smooth)))
    me.update(calc_edges=True)
    if col is not None:
        ca = me.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT')
        rgba = np.ones((len(V), 4), np.float32)
        rgba[:, :3] = np.asarray(col, np.float32).reshape(-1, 3)
        ca.data.foreach_set('color', rgba.ravel())
    if normals is not None:
        me.normals_split_custom_set_from_vertices(np.asarray(normals, float).reshape(-1, 3).tolist())
    return me


class Geo:
    """Accumulates quads/tris with per-face material index and per-vertex colour."""

    def __init__(self):
        self.V, self.Q, self.T, self.mq, self.mt, self.C, self.n = [], [], [], [], [], [], 0

    def add(self, V, Q=None, T=None, mat=0, col=None):
        V = np.asarray(V, float).reshape(-1, 3)
        if Q is not None and len(Q):
            Q = np.asarray(Q, int).reshape(-1, 4)
            self.Q.append(Q + self.n)
            self.mq.append(np.full(len(Q), mat))
        if T is not None and len(T):
            T = np.asarray(T, int).reshape(-1, 3)
            self.T.append(T + self.n)
            self.mt.append(np.full(len(T), mat))
        c = np.zeros((len(V), 3)) if col is None else np.broadcast_to(np.asarray(col, float), (len(V), 3))
        self.V.append(V)
        self.C.append(c)
        self.n += len(V)
        return self

    def grid(self, P, wrap, mat=0, col=None, flip=False):
        nv, nu = P.shape[:2]
        Q = grid_quads(nv, nu, wrap)
        if flip:
            Q = Q[:, ::-1]
        return self.add(P.reshape(-1, 3), Q, mat=mat, col=col)

    def xform(self, M):
        M = np.asarray(M, float)
        self.V = [v @ M[:3, :3].T + M[:3, 3] for v in self.V]
        return self

    def mesh(self, name, smooth=False):
        cat = lambda L, w: np.concatenate(L) if L else np.zeros((0, w), int)
        return mk_mesh(name, np.concatenate(self.V), cat(self.Q, 4), cat(self.T, 3),
                       np.concatenate(self.mq) if self.mq else None, np.concatenate(self.mt) if self.mt else None,
                       col=np.concatenate(self.C), smooth=smooth)


def mk_obj(name, me, stage, mats=None, matrix=None, tag=None):
    ob = bpy.data.objects.new(name, me)
    if mats is not None and me is not None and len(me.materials) == 0:
        for m in ([mats] if isinstance(mats, str) else mats):
            me.materials.append(MAT[m])
    COLL[stage].objects.link(ob)
    ob['stage'] = stage
    ob['order'] = ORDER[stage]
    ORDER[stage] += 1
    if matrix is not None:
        ob.matrix_world = Matrix(np.asarray(matrix).tolist())
    if tag:
        ob[tag] = 1
    return ob


def box_vq(c, s, R=None):
    """Box centre c, full size s, optional 3x3 rotation."""
    c = np.asarray(c, float)
    h = np.asarray(s, float) / 2
    v = np.array([[-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1], [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]], float) * h
    if R is not None:
        v = v @ np.asarray(R, float).T
    q = np.array([[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]])
    return v + c, q


def beam_vq(p0, p1, w):
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    d = p1 - p0
    L = np.linalg.norm(d)
    z = d / L
    x = np.cross(z, [0, 0, 1.0]) if abs(z[2]) < 0.95 else np.cross(z, [1.0, 0, 0])
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    return box_vq((p0 + p1) / 2, (w, w, L), np.stack([x, y, z], 1))


def ellipsoid_P(c, r, nu=20, nv=12, R=None):
    v = np.linspace(-pi / 2 + 0.02, pi / 2 - 0.02, nv)[:, None]
    u = np.linspace(0, 2 * pi, nu, endpoint=False)[None, :]
    P = np.stack([np.cos(v) * np.cos(u) * r[0], np.cos(v) * np.sin(u) * r[1], np.sin(v) * r[2] + 0 * u], -1)
    if R is not None:
        P = P @ np.asarray(R, float).T
    return P + np.asarray(c, float)


def revolve_P(prof, nu, origin=(0, 0, 0), axis=(0, 0, 1), flute=None):
    """prof: (n,2) of (radius, height along axis). flute(h, ang) -> radius multiplier."""
    prof = np.asarray(prof, float)
    A = unit(axis)
    X = np.cross(A, [0, 1.0, 0] if abs(A[1]) < 0.9 else [1.0, 0, 0])
    X /= np.linalg.norm(X)
    Y = np.cross(A, X)
    ang = np.linspace(0, 2 * pi, nu, endpoint=False)[None, :]
    r = prof[:, 0][:, None] * np.ones_like(ang)
    if flute is not None:
        r = r * flute(prof[:, 1][:, None], ang)
    return (np.asarray(origin, float) + prof[:, 1][:, None, None] * A
            + r[:, :, None] * (np.cos(ang)[:, :, None] * X + np.sin(ang)[:, :, None] * Y))


def rotz(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])


def mat4(R=None, t=(0, 0, 0)):
    M = np.eye(4)
    if R is not None:
        M[:3, :3] = R
    M[:3, 3] = t
    return M


def panels_from_grid(prefix, P, wrap, row_edges, col_edges, jitter=0.010, cav_scale=0.10, extra=None, keep=None, cav_s=(3.0,)):
    """Cut a finished skin grid into (band x segment) copper sheets.
    Returns [(zmin, name, mesh)]. Normals come from the whole skin so the sheets shade as one surface;
    vertex colour R = fold cavity, G = sheet seam, B = extra mask."""
    nv, nu = P.shape[:2]
    N = grid_normals(P, wrap)
    cav = grid_cavity(P, N, wrap, cav_s[0] * 1.3, cav_scale * 0.75)
    for s2 in cav_s[1:]:
        cav = np.maximum(cav, 0.85 * grid_cavity(P, N, wrap, s2, cav_scale * 2.5))
    out = []
    for bi in range(len(row_edges) - 1):
        i0, i1 = row_edges[bi], row_edges[bi + 1]
        for si in range(len(col_edges) - 1):
            j0, j1 = col_edges[si], col_edges[si + 1]
            cols = np.arange(j0, j1 + 1) % nu if wrap else np.arange(j0, min(j1, nu - 1) + 1)
            if keep is not None and not keep[i0:i1 + 1][:, cols].any():
                continue
            sub = P[i0:i1 + 1][:, cols]
            sn = N[i0:i1 + 1][:, cols]
            sc = np.zeros(sub.shape)
            sc[..., 0] = np.clip(cav[i0:i1 + 1][:, cols], 0, 1)
            sc[..., 2] = np.clip(-cav[i0:i1 + 1][:, cols], 0, 1) if extra is None else extra[i0:i1 + 1][:, cols]
            sc[0, :, 1] = sc[-1, :, 1] = 1
            sc[:, 0, 1] = sc[:, -1, 1] = 1
            off = sn.reshape(-1, 3).mean(0)
            ln = np.linalg.norm(off)
            sub = sub + (off / ln if ln > 1e-6 else 0) * rng.uniform(0, jitter)
            name = f'{prefix}_b{bi:02d}_s{si:02d}'
            me = mk_mesh(name, sub.reshape(-1, 3), grid_quads(sub.shape[0], sub.shape[1], False),
                         col=sc.reshape(-1, 3), smooth=True, normals=sn.reshape(-1, 3))
            out.append((float(sub[..., 2].min()), name, me))
    return out


def edges_n(n_total, n_parts):
    return [int(round(v)) for v in np.linspace(0, n_total, n_parts + 1)]


# ============================================================ materials (procedural only)
def _mat(name):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = m.node_tree
    nt.nodes.clear()
    MAT[name] = m
    return m, nt


def _n(nt, typ, label=None, **kw):
    nd = nt.nodes.new(typ)
    if label:
        nd.label = label
        nd.name = label
    for k, v in kw.items():
        if k == 'inp':
            for ik, iv in v.items():
                nd.inputs[ik].default_value = iv
        else:
            setattr(nd, k, v)
    return nd


def _mix(nt, fac, a, b, blend='MIX'):
    """RGBA mix. fac/a/b are sockets or constants."""
    nd = nt.nodes.new('ShaderNodeMix')
    nd.data_type = 'RGBA'
    nd.blend_type = blend
    for idx, v in ((0, fac), (6, a), (7, b)):
        if isinstance(v, bpy.types.NodeSocket):
            nt.links.new(v, nd.inputs[idx])
        elif idx == 0:
            nd.inputs[0].default_value = v
        else:
            nd.inputs[idx].default_value = (*v, 1) if len(v) == 3 else v
    return nd.outputs[2]


def _math(nt, op, a, b=None, clamp=False):
    nd = nt.nodes.new('ShaderNodeMath')
    nd.operation = op
    nd.use_clamp = clamp
    for idx, v in ((0, a), (1, b)):
        if v is None:
            continue
        if isinstance(v, bpy.types.NodeSocket):
            nt.links.new(v, nd.inputs[idx])
        else:
            nd.inputs[idx].default_value = v
    return nd.outputs[0]


def _noise(nt, vec, scale, detail=3.0, rough=0.55):
    nd = _n(nt, 'ShaderNodeTexNoise', inp={'Scale': scale, 'Detail': detail, 'Roughness': rough})
    if vec is not None:
        nt.links.new(vec, nd.inputs['Vector'])
    return nd.outputs[0]


def _objco(nt, scale=(1, 1, 1)):
    tc = _n(nt, 'ShaderNodeTexCoord')
    mp = _n(nt, 'ShaderNodeMapping')
    mp.inputs['Scale'].default_value = scale
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
    return mp.outputs[0]


def _principled(nt, base, rough=0.6, metal=0.0, bump=None, bump_strength=0.2, bump_dist=0.05, spec=None):
    out = _n(nt, 'ShaderNodeOutputMaterial')
    bs = _n(nt, 'ShaderNodeBsdfPrincipled')
    if isinstance(base, bpy.types.NodeSocket):
        nt.links.new(base, bs.inputs['Base Color'])
    else:
        bs.inputs['Base Color'].default_value = (*base, 1)
    for k, v in (('Roughness', rough), ('Metallic', metal)):
        if isinstance(v, bpy.types.NodeSocket):
            nt.links.new(v, bs.inputs[k])
        else:
            bs.inputs[k].default_value = v
    if spec is not None:
        try:
            bs.inputs['Specular IOR Level'].default_value = spec
        except KeyError:
            pass
    if bump is not None:
        bp = _n(nt, 'ShaderNodeBump', inp={'Strength': bump_strength, 'Distance': bump_dist})
        nt.links.new(bump, bp.inputs['Height'])
        nt.links.new(bp.outputs[0], bs.inputs['Normal'])
    nt.links.new(bs.outputs[0], out.inputs['Surface'])
    return bs, out


def _attr_rgb(nt, name='Col'):
    at = _n(nt, 'ShaderNodeAttribute', attribute_name=name)
    sp = _n(nt, 'ShaderNodeSeparateColor')
    nt.links.new(at.outputs['Color'], sp.inputs[0])
    return sp.outputs[0], sp.outputs[1], sp.outputs[2]


def _obj_random(nt):
    return _n(nt, 'ShaderNodeObjectInfo').outputs['Random']


def make_materials():
    # ---- copper with verdigris patina
    for nm, tint in (('Copper', 1.0), ('CopperTorch', 0.82)):
        m, nt = _mat(nm)
        cav, seam, ridge = _attr_rgb(nt)
        streak = _noise(nt, _objco(nt, (1.6, 1.6, 0.07)), 1.0, 5.0, 0.6)
        mott = _noise(nt, _objco(nt, (0.5, 0.5, 0.5)), 0.6, 4.0, 0.6)
        fine = _noise(nt, _objco(nt), 7.0, 3.0, 0.6)
        rnd = _obj_random(nt)
        pale = tuple(v * tint for v in (0.20, 0.50, 0.40))
        mid = tuple(v * tint for v in (0.10, 0.34, 0.275))
        dark = tuple(v * tint for v in (0.012, 0.085, 0.078))
        soot = (0.02, 0.045, 0.04)
        c = _mix(nt, _math(nt, 'MULTIPLY', mott, 0.9, True), pale, mid)
        c = _mix(nt, _math(nt, 'MULTIPLY', ridge, 0.35, True), c, (0.30, 0.60, 0.48))
        s1 = _math(nt, 'MULTIPLY', _math(nt, 'SUBTRACT', streak, 0.48, True), 2.2, True)
        c = _mix(nt, _math(nt, 'MULTIPLY', s1, 0.55), c, dark)
        cv = _math(nt, 'MULTIPLY', _math(nt, 'POWER', _math(nt, 'MULTIPLY', cav, 1.7, True), 0.75), 0.96, True)
        c = _mix(nt, cv, c, dark)
        s2 = _math(nt, 'MULTIPLY', _math(nt, 'SUBTRACT', streak, 0.66, True), 5.0, True)
        c = _mix(nt, _math(nt, 'MULTIPLY', _math(nt, 'MULTIPLY', s2, cav), 0.8, True), c, soot)
        c = _mix(nt, _math(nt, 'MULTIPLY', seam, 0.22), c, dark)
        v = _math(nt, 'ADD', _math(nt, 'MULTIPLY', rnd, 0.20), 0.90)
        hs = _n(nt, 'ShaderNodeHueSaturation', inp={'Hue': 0.5, 'Saturation': 1.0})
        nt.links.new(v, hs.inputs['Value'])
        nt.links.new(_math(nt, 'ADD', _math(nt, 'MULTIPLY', rnd, 0.025), 0.4875), hs.inputs['Hue'])
        nt.links.new(c, hs.inputs['Color'])
        ao = _n(nt, 'ShaderNodeAmbientOcclusion', inp={'Distance': 2.2})
        ao.samples = 8
        aof = _math(nt, 'POWER', ao.outputs['AO'], 1.6)
        cfin = _mix(nt, aof, tuple(v * 0.25 for v in dark), hs.outputs[0])
        hs = type('o', (), {'outputs': [cfin]})
        _principled(nt, hs.outputs[0], rough=0.72, metal=0.0, bump=fine, bump_strength=0.10, bump_dist=0.03, spec=0.35)

    # ---- granite (pedestal): warm grey-beige, block variation from vertex colour R
    m, nt = _mat('Granite')
    blk, _, _ = _attr_rgb(nt)
    co = _objco(nt)
    sp = _noise(nt, co, 9.0, 4.0, 0.7)
    big = _noise(nt, co, 0.35, 3.0, 0.5)
    c = _mix(nt, blk, (0.40, 0.325, 0.25), (0.25, 0.205, 0.16))
    c = _mix(nt, _math(nt, 'MULTIPLY', sp, 0.45), c, (0.52, 0.45, 0.37))
    c = _mix(nt, _math(nt, 'MULTIPLY', _math(nt, 'SUBTRACT', big, 0.5, True), 1.2, True), c, (0.20, 0.17, 0.14))
    _principled(nt, c, rough=0.88, bump=sp, bump_strength=0.55, bump_dist=0.06)
    m, nt = _mat('GraniteJoint')
    _principled(nt, (0.085, 0.07, 0.058), rough=0.95)
    m, nt = _mat('DarkVoid')
    _principled(nt, (0.012, 0.011, 0.010), rough=0.9)

    # ---- fort / seawall stone: coursed blocks from polar coords (no UVs needed)
    for nm, c1, c2, mort, sx in (('FortStone', (0.30, 0.285, 0.26), (0.215, 0.205, 0.19), (0.085, 0.08, 0.075), 0.72),
                                 ('SeawallStone', (0.30, 0.29, 0.275), (0.19, 0.185, 0.18), (0.07, 0.07, 0.07), 1.0),
                                 ('Paving', (0.36, 0.25, 0.22), (0.27, 0.19, 0.17), (0.15, 0.12, 0.11), 3.0)):
        m, nt = _mat(nm)
        tc = _n(nt, 'ShaderNodeTexCoord')
        sep = _n(nt, 'ShaderNodeSeparateXYZ')
        nt.links.new(tc.outputs['Object'], sep.inputs[0])
        cmb = _n(nt, 'ShaderNodeCombineXYZ')
        if nm == 'Paving':
            nt.links.new(sep.outputs[0], cmb.inputs[0])
            nt.links.new(sep.outputs[1], cmb.inputs[1])
        else:
            ang = _math(nt, 'ARCTAN2', sep.outputs[1], sep.outputs[0])
            nt.links.new(_math(nt, 'MULTIPLY', ang, 42.0), cmb.inputs[0])
            nt.links.new(sep.outputs[2], cmb.inputs[1])
        br = _n(nt, 'ShaderNodeTexBrick', inp={'Scale': sx, 'Mortar Size': 0.035, 'Brick Width': 1.7, 'Row Height': 0.62,
                                               'Color1': (*c1, 1), 'Color2': (*c2, 1), 'Mortar': (*mort, 1)})
        nt.links.new(cmb.outputs[0], br.inputs['Vector'])
        sp = _noise(nt, _objco(nt), 5.0, 4.0, 0.7)
        c = _mix(nt, _math(nt, 'MULTIPLY', sp, 0.35), br.outputs['Color'], tuple(v * 1.25 for v in c1))
        _principled(nt, c, rough=0.9, bump=_math(nt, 'ADD', br.outputs['Fac'], _math(nt, 'MULTIPLY', sp, -0.3)),
                    bump_strength=0.6, bump_dist=-0.06)

    m, nt = _mat('Concrete')
    sp = _noise(nt, _objco(nt), 2.0, 4.0, 0.6)
    _principled(nt, _mix(nt, sp, (0.40, 0.375, 0.33), (0.29, 0.275, 0.25)), rough=0.9)
    m, nt = _mat('Earth')
    _principled(nt, (0.16, 0.13, 0.09), rough=1.0)
    m, nt = _mat('Lawn')
    g1 = _noise(nt, _objco(nt), 0.08, 4.0, 0.6)
    g2 = _noise(nt, _objco(nt), 3.0, 2.0, 0.6)
    c = _mix(nt, g1, (0.10, 0.20, 0.035), (0.22, 0.30, 0.06))
    c = _mix(nt, _math(nt, 'MULTIPLY', g2, 0.4), c, (0.06, 0.13, 0.02))
    _principled(nt, c, rough=0.95, bump=g2, bump_strength=0.3, bump_dist=0.05)
    m, nt = _mat('Seabed')
    _principled(nt, (0.05, 0.06, 0.05), rough=1.0)

    # ---- harbour water
    m, nt = _mat('Water')
    co = _objco(nt)
    w1 = _noise(nt, _objco(nt, (0.35, 0.22, 1)), 1.0, 4.0, 0.62)
    w2 = _noise(nt, co, 0.02, 3.0, 0.5)
    w3 = _noise(nt, _objco(nt, (1.3, 1.0, 1)), 1.0, 2.0, 0.5)
    h = _math(nt, 'ADD', _math(nt, 'ADD', w1, _math(nt, 'MULTIPLY', w2, 1.5)), _math(nt, 'MULTIPLY', w3, 0.35))
    c = _mix(nt, w2, (0.016, 0.050, 0.055), (0.035, 0.075, 0.070))
    _principled(nt, c, rough=0.07, bump=h, bump_strength=0.45, bump_dist=0.5, spec=0.6)

    # ---- metals
    m, nt = _mat('Iron')
    r = _noise(nt, _objco(nt), 3.0, 3.0, 0.6)
    _principled(nt, _mix(nt, r, (0.035, 0.030, 0.028), (0.13, 0.05, 0.03)), rough=0.6, metal=0.7)
    m, nt = _mat('GoldFlame')
    out = _n(nt, 'ShaderNodeOutputMaterial')
    bs = _n(nt, 'ShaderNodeBsdfPrincipled', inp={'Base Color': (1.0, 0.70, 0.22, 1), 'Metallic': 1.0, 'Roughness': 0.24})
    fl = _noise(nt, _objco(nt), 2.5, 3.0, 0.6)
    bp = _n(nt, 'ShaderNodeBump', inp={'Strength': 0.25, 'Distance': 0.05})
    nt.links.new(fl, bp.inputs['Height'])
    nt.links.new(bp.outputs[0], bs.inputs['Normal'])
    em = _n(nt, 'ShaderNodeEmission', label='TORCH_GLOW', inp={'Color': (1.0, 0.56, 0.16, 1), 'Strength': 0.35})
    add = _n(nt, 'ShaderNodeAddShader')
    nt.links.new(bs.outputs[0], add.inputs[0])
    nt.links.new(em.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], out.inputs['Surface'])
    m, nt = _mat('Glass')
    _principled(nt, (0.015, 0.03, 0.035), rough=0.08, spec=0.8)

    # ---- environment
    m, nt = _mat('Leaves')
    rnd = _obj_random(nt)
    lf = _noise(nt, _objco(nt), 1.6, 3.0, 0.6)
    c = _mix(nt, rnd, (0.07, 0.17, 0.035), (0.20, 0.25, 0.05))
    c = _mix(nt, _math(nt, 'MULTIPLY', lf, 0.6), c, (0.03, 0.09, 0.02))
    _principled(nt, c, rough=0.9, bump=lf, bump_strength=0.6, bump_dist=0.3)
    m, nt = _mat('Bark')
    _principled(nt, (0.09, 0.065, 0.045), rough=0.95)
    m, nt = _mat('Figure')
    rnd = _obj_random(nt)
    ramp = _n(nt, 'ShaderNodeValToRGB')
    cr = ramp.color_ramp
    cr.interpolation = 'CONSTANT'
    cols = [(0.6, 0.08, 0.06), (0.08, 0.15, 0.5), (0.85, 0.8, 0.7), (0.9, 0.6, 0.1), (0.1, 0.1, 0.12), (0.2, 0.45, 0.25), (0.75, 0.75, 0.8)]
    cr.elements[0].position = 0.0
    cr.elements[0].color = (*cols[0], 1)
    cr.elements[1].position = 1 / len(cols)
    cr.elements[1].color = (*cols[1], 1)
    for i in range(2, len(cols)):
        e = cr.elements.new(i / len(cols))
        e.color = (*cols[i], 1)
    nt.links.new(rnd, ramp.inputs[0])
    _principled(nt, ramp.outputs[0], rough=0.8)
    m, nt = _mat('White')
    _principled(nt, (0.80, 0.80, 0.77), rough=0.5)
    m, nt = _mat('BoatDark')
    _principled(nt, (0.03, 0.05, 0.10), rough=0.5)
    m, nt = _mat('Wood')
    _principled(nt, (0.22, 0.16, 0.10), rough=0.85)
    m, nt = _mat('RoofGreen')
    _principled(nt, (0.20, 0.42, 0.34), rough=0.6)
    m, nt = _mat('FlagRed')
    _principled(nt, (0.55, 0.03, 0.04), rough=0.7)
    m, nt = _mat('FlagBlue')
    _principled(nt, (0.02, 0.04, 0.25), rough=0.7)
    # distant skyline: hazy silhouette (aerial perspective baked into the shader)
    for nm, col, e in (('Skyline', (0.13, 0.16, 0.22), 0.55), ('SkylineFar', (0.17, 0.20, 0.26), 0.8),
                       ('Shore', (0.07, 0.10, 0.08), 0.3)):
        m, nt = _mat(nm)
        out = _n(nt, 'ShaderNodeOutputMaterial')
        bs = _n(nt, 'ShaderNodeBsdfPrincipled', inp={'Base Color': (*col, 1), 'Roughness': 1.0})
        em = _n(nt, 'ShaderNodeEmission', inp={'Color': (0.62, 0.50, 0.46, 1), 'Strength': e * 0.22})
        add = _n(nt, 'ShaderNodeAddShader')
        nt.links.new(bs.outputs[0], add.inputs[0])
        nt.links.new(em.outputs[0], add.inputs[1])
        nt.links.new(add.outputs[0], out.inputs['Surface'])


# ============================================================ STAGE 1: harbour + island
IS_C = np.array([0.0, 72.0])


def island_outline(n=176, inset=0.0):
    t = np.linspace(0, 2 * pi, n, endpoint=False)
    c, s = np.cos(t), np.sin(t)
    x = 90 * np.sign(c) * np.abs(c) ** 0.85 * (1 - 0.20 * s) + 5 * np.sin(3 * t + 1.0)
    y = 150 * np.sign(s) * np.abs(s) ** 0.9 + 4 * np.sin(2 * t + 0.5)
    p = np.stack([x, y], 1)
    if inset:
        r = np.linalg.norm(p, axis=1, keepdims=True)
        p = p * (1 - inset / r)
    return p + IS_C


def loop3(p2, z):
    return np.concatenate([p2, np.full((len(p2), 1), z)], 1)


def inside_island(x, y, inset):
    p = island_outline(360, inset) - IS_C
    ang = np.arctan2(p[:, 1], p[:, 0])
    rad = np.linalg.norm(p, axis=1)
    o = np.argsort(ang)
    a = np.arctan2(y - IS_C[1], x - IS_C[0])
    return np.hypot(x - IS_C[0], y - IS_C[1]) < np.interp(a, ang[o], rad[o], period=2 * pi)


def stage1():
    g = Geo()
    v, q = box_vq((0, 0, -0.005), (14000, 14000, 0.01))
    g.add(v, q[1:2])
    mk_obj('water', g.mesh('water'), 1, 'Water')
    g = Geo()
    v, q = box_vq((0, 60, -7.0), (2400, 2400, 0.1))
    g.add(v, q[1:2])
    mk_obj('seabed', g.mesh('seabed'), 1, 'Seabed')
    n = 176
    # island body (earth) : top fan + skirt
    top = loop3(island_outline(n, 1.0), GROUND)
    bot = loop3(island_outline(n, -1.0), -7.0)
    g = Geo()
    V = np.vstack([top, [[IS_C[0], IS_C[1], GROUND]]])
    T = [[i, (i + 1) % n, n] for i in range(n)]
    g.add(V, T=T)
    g.grid(np.stack([bot, top]), True)
    mk_obj('island_body', g.mesh('island_body'), 1, 'Earth')
    # seawall, in 8 segments (battered outer face, coping, inner face)
    prof = [(-1.6, -7.0), (0.0, 2.75), (1.3, 2.75), (1.3, GROUND)]
    rings = np.stack([loop3(island_outline(n, d), z) for d, z in prof])   # (4, n, 3)
    ne = n // 8
    for k in range(8):
        idx = np.arange(k * ne, (k + 1) * ne + 1) % n
        g = Geo()
        g.grid(rings[:, idx], False)
        mk_obj(f'seawall_{k:02d}', g.mesh(f'seawall_{k:02d}'), 1, 'SeawallStone')
    # promenade, 4 segments
    pr = np.stack([loop3(island_outline(n, 1.3), GROUND + 0.09), loop3(island_outline(n, 9.5), GROUND + 0.09)])
    ne = n // 4
    for k in range(4):
        idx = np.arange(k * ne, (k + 1) * ne + 1) % n
        g = Geo()
        g.grid(pr[:, idx], False)
        mk_obj(f'promenade_{k}', g.mesh(f'promenade_{k}'), 1, 'Paving')


# ============================================================ STAGE 2: Fort Wood (11-point star)
STAR_RO, STAR_RI, STAR_N = 52.0, 37.0, 11


def star_pts(scale=1.0):
    k = np.arange(2 * STAR_N)
    a = pi / 2 + k * pi / STAR_N
    r = np.where(k % 2 == 0, STAR_RO, STAR_RI) * scale
    return np.stack([r * np.cos(a), r * np.sin(a)], 1)


def star_offset(d):
    """Star polygon offset outward by d (mitred)."""
    p = star_pts()
    n = len(p)
    out = np.zeros_like(p)
    for i in range(n):
        e0 = unit(p[i] - p[i - 1])
        e1 = unit(p[(i + 1) % n] - p[i])
        n0 = np.array([e0[1], -e0[0]])
        n1 = np.array([e1[1], -e1[0]])
        b = n0 + n1
        b = b / np.dot(b, n0)
        out[i] = p[i] + b * d
    return out


def sq_ring_geo(g, z0, z1, hw0, hw1, mat=0, top=True, col=None, bottom=False):
    """Square battered wall ring (4 faces) + optional top cap."""
    c = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]], float)
    lo = np.concatenate([c * hw0, np.full((4, 1), z0)], 1)
    hi = np.concatenate([c * hw1, np.full((4, 1), z1)], 1)
    g.grid(np.stack([lo, hi]), True, mat=mat, col=col)
    if top:
        g.add(hi, [[0, 1, 2, 3]], mat=mat, col=col)
    if bottom:
        g.add(lo, [[3, 2, 1, 0]], mat=mat, col=col)


def steps_geo(g, y0, z0, y1, z1, hw, n):
    """Stair flight rising from (y0,z0) to (y1,z1) along +Y, half width hw."""
    for i in range(n):
        ya = y0 + (y1 - y0) * i / n
        zb = z0 + (z1 - z0) * (i + 1) / n
        v, q = box_vq((0, (ya + y1) / 2, (z0 + zb) / 2), (2 * hw, abs(y1 - ya), zb - z0))
        g.add(v, q)


def stage2():
    prof = [(1.25, GROUND - 0.4), (0.05, FORT_TOP + 0.55), (0.32, FORT_TOP + 0.55), (0.32, FORT_TOP + 1.0),
            (-0.85, FORT_TOP + 1.0), (-0.85, FORT_TOP)]
    rings = np.stack([loop3(star_offset(d), z) for d, z in prof])      # (6, 22, 3)
    n = 2 * STAR_N
    order = sorted(range(n), key=lambda i: (abs(((i + 0.5) / n * 360 + 90 - 270 + 180) % 360 - 180)))
    for cnt, i in enumerate(order):                                     # front walls first, working round to the back
        g = Geo()
        g.grid(rings[:, [i, (i + 1) % n]], False)
        ends = rings[:, i], rings[:, (i + 1) % n]
        mk_obj(f'fort_wall_{cnt:02d}', g.mesh(f'fort_wall_{cnt:02d}'), 2, 'FortStone')
    # terreplein kites + lawn in each star point
    sp = star_offset(-0.85)
    for kpt in range(STAR_N):
        i = 2 * kpt
        a, b, c = sp[(i - 1) % n], sp[i], sp[(i + 1) % n]
        g = Geo()
        V = np.array([[*a, FORT_TOP], [*b, FORT_TOP], [*c, FORT_TOP], [0, 0, FORT_TOP]])
        g.add(V, [[0, 1, 2, 3]])
        cen = (a + b + c) / 3
        tri = np.array([cen + (p - cen) * 0.62 for p in (a, b, c)])
        g.add(np.concatenate([tri, np.full((3, 1), FORT_TOP + 0.06)], 1), T=[[0, 1, 2]], mat=1)   # lawn inside the star point
        mk_obj(f'fort_terreplein_{kpt:02d}', g.mesh(f'fort_terreplein_{kpt:02d}'), 2, ['Concrete', 'Lawn'])
    # stepped terraces + foundation mass under the pedestal
    tiers = [('fort_terrace_1', FORT_TOP, 14.5, 24.6, 24.0), ('fort_terrace_2', 14.5, 18.5, 17.5, 17.0),
             ('foundation', 18.5, PED0, 12.4, 12.0)]
    for nm, z0, z1, h0, h1 in tiers:
        for side in range(4):
            g = Geo()
            c = np.array([[-1, -1], [1, -1]], float)
            lo = np.concatenate([c * h0, np.full((2, 1), z0)], 1)
            hi = np.concatenate([c * h1, np.full((2, 1), z1 + 0.0)], 1)
            cop = np.concatenate([c * np.array([h1 + 0.2, h1 + 0.2]), np.full((2, 1), z1 + 0.0)], 1)
            cop2 = cop + np.array([0, 0, 0.9])
            cop3 = np.concatenate([c * np.array([h1 - 0.7, h1 - 0.7]), np.full((2, 1), z1 + 0.9)], 1)
            cop4 = cop3 - np.array([0, 0, 0.9])
            g.grid(np.stack([lo, hi, cop, cop2, cop3, cop4]), False)
            g.xform(mat4(rotz(side * pi / 2)))
            mk_obj(f'{nm}_wall_{side}', g.mesh(f'{nm}_wall_{side}'), 2, 'FortStone')
        g = Geo()
        c = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]], float) * h1
        g.add(np.concatenate([c, np.full((4, 1), z1)], 1), [[0, 1, 2, 3]])
        mk_obj(f'{nm}_deck', g.mesh(f'{nm}_deck'), 2, 'Concrete')
    # stairs (front) and the sally-port gate
    for k, (y0, z0, y1, z1) in enumerate([(-29.5, FORT_TOP, -24.3, 14.5), (-21.6, 14.5, -17.2, 18.5), (-15.2, 18.5, -12.1, PED0)]):
        g = Geo()
        steps_geo(g, y0, z0, y1, z1, 3.0, 12)
        mk_obj(f'fort_stairs_{k}', g.mesh(f'fort_stairs_{k}'), 2, 'Concrete')
    g = Geo()
    yg = -STAR_RI * math.cos(pi / STAR_N) / math.cos(pi / STAR_N) + 0.0
    for (c, s, mat) in [((0, -38.6, 5.2), (7.0, 3.2, 6.6), 0), ((0, -40.25, 4.2), (2.6, 0.2, 4.4), 1), ((0, -38.6, 8.9), (8.0, 3.6, 0.8), 0)]:
        v, q = box_vq(c, s)
        g.add(v, q, mat=mat)
    mk_obj('fort_gate', g.mesh('fort_gate'), 2, ['FortStone', 'DarkVoid'])


# ============================================================ STAGE 3 + 4: pedestal
PED_SECTIONS = [  # z0, z1 (relative), hw0, hw1, style, courses
    (0.0, 2.9, 9.1, 9.1, 'rustic', 3),
    (2.9, 4.6, 9.05, 8.5, 'ashlar', 2),
    (4.6, 6.7, 8.5, 8.5, 'ashlar', 2),
    (6.7, 8.8, 8.5, 7.8, 'ashlar', 2),
    (8.8, 12.5, 7.8, 7.3, 'rustic', 4),
    (12.5, 13.4, 7.48, 7.48, 'ashlar', 1),
    (13.4, 14.9, 7.05, 7.05, 'rustic', 2),
    (14.9, 19.3, 7.05, 7.05, 'loggia', 5),
    (19.3, 20.9, 7.05, 7.05, 'ashlar', 2),
    (20.9, 22.3, 7.2, 7.2, 'ashlar', 2),
    (22.3, 23.4, 7.2, 7.2, 'ashlar', 1),
    (23.4, 27.0, 6.0, 6.0, 'ashlar', 4),
]
PIER_W = 2.7
LOG_CORE = 5.4


def side_xf(P, side):
    """Side-local (u, out, z) -> world for pedestal face `side` (0 = front, facing -Y)."""
    P = np.asarray(P, float)
    W = np.stack([P[..., 0], -P[..., 1], P[..., 2]], -1)
    return W @ rotz(side * pi / 2).T


def course_geo(g, z0, z1, hw0, hw1, style, parity):
    spans = [(-1.0, 1.0)] if style != 'loggia' else [(-1.0, -1.0 + PIER_W / hw0), (1.0 - PIER_W / hw0, 1.0)]
    gap = 0.022
    for side in range(4):
        for (fa, fb) in spans:
            L = (fb - fa) * hw0
            nb = max(1, int(round(L / 1.9)))
            ed = np.linspace(fa, fb, nb + 1)
            if nb > 1:
                ed[1:-1] += rng.uniform(-0.18, 0.18, nb - 1) / hw0 + (0.45 / hw0 if parity else -0.45 / hw0) * (1 if style != 'loggia' else 0.3)
            for b in range(nb):
                f0, f1 = ed[b], ed[b + 1]
                d = rng.uniform(0.10, 0.20) if style in ('rustic', 'loggia') else rng.uniform(0.035, 0.055)
                ch = 0.09 if style in ('rustic', 'loggia') else 0.03
                cv = rng.uniform(0, 1)
                bk = np.array([[f0 * hw0 + gap, hw0, z0 + gap], [f1 * hw0 - gap, hw0, z0 + gap],
                               [f1 * hw1 - gap, hw1, z1 - gap], [f0 * hw1 + gap, hw1, z1 - gap]])
                fr = np.array([[f0 * hw0 + gap + ch, hw0 + d, z0 + gap + ch], [f1 * hw0 - gap - ch, hw0 + d, z0 + gap + ch],
                               [f1 * hw1 - gap - ch, hw1 + d, z1 - gap - ch], [f0 * hw1 + gap + ch, hw1 + d, z1 - gap - ch]])
                if style in ('rustic', 'loggia'):
                    fr[:, 1] += rng.uniform(-0.03, 0.03, 4)
                V = side_xf(np.vstack([bk, fr]), side)
                Q = [[4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]]
                g.add(V, Q, mat=0, col=(cv, 0, 0))
        if style == 'loggia':   # pier return walls facing the opening
            for sgn in (-1, 1):
                u = sgn * (hw0 - PIER_W)
                V = side_xf([[u, LOG_CORE, z0], [u, hw0, z0], [u, hw0, z1], [u, LOG_CORE, z1]], side)
                g.add(V, [[0, 1, 2, 3]] if sgn < 0 else [[3, 2, 1, 0]], col=(0.6, 0, 0))
    core0 = (LOG_CORE if style == 'loggia' else hw0 - 0.01)
    core1 = (LOG_CORE if style == 'loggia' else hw1 - 0.01)
    sq_ring_geo(g, z0, z1, core0, core1, mat=(2 if style == 'loggia' else 1), top=True, bottom=True)


def stage3():
    k = 0
    for (a, b, h0, h1, style, nc) in PED_SECTIONS:
        for c in range(nc):
            za = a + (b - a) * c / nc
            zb = a + (b - a) * (c + 1) / nc
            ha = h0 + (h1 - h0) * c / nc
            hb = h0 + (h1 - h0) * (c + 1) / nc
            g = Geo()
            course_geo(g, PED0 + za, PED0 + zb, ha, hb, style, k % 2)
            mk_obj(f'pedestal_course_{k:02d}', g.mesh(f'pedestal_course_{k:02d}'), 3, ['Granite', 'GraniteJoint', 'DarkVoid'])
            k += 1


def stage4():
    Z = PED0
    # door + pediment on each face of the base plinth
    g = Geo()
    for (c, s, mat) in [((0, -0.20, 1.25), (1.7, 0.5, 2.5), 1), ((-1.2, -0.1, 1.3), (0.5, 0.7, 2.6), 0), ((1.2, -0.1, 1.3), (0.5, 0.7, 2.6), 0),
                        ((0, -0.15, 2.75), (3.5, 0.9, 0.35), 0)]:
        v, q = box_vq(c, s)
        g.add(v, q, mat=mat, col=(0.3, 0, 0))
    ped = np.array([[-1.9, -0.6, 2.92], [1.9, -0.6, 2.92], [0, -0.6, 3.75], [-1.9, 0.3, 2.92], [1.9, 0.3, 2.92], [0, 0.3, 3.75]])
    g.add(ped, [[0, 1, 4, 3], [1, 2, 5, 4], [2, 0, 3, 5]], T=[[0, 2, 1]], col=(0.2, 0, 0))
    door_me = g.mesh('pedestal_door')
    for side in range(4):
        mk_obj(f'pedestal_door_{side}', door_me, 4, ['Granite', 'DarkVoid'],
               matrix=mat4(rotz(side * pi / 2), rotz(side * pi / 2) @ np.array([0, -9.2, Z])))
    # mouldings
    def band(name, z0, z1, hw_in, hw0, hw1, cv=0.25):
        g = Geo()
        c = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]], float)
        loops = [np.concatenate([c * h, np.full((4, 1), Z + z)], 1) for h, z in ((hw_in, z0), (hw0, z0), (hw1, z1), (hw_in, z1))]
        g.grid(np.stack(loops), True, col=(cv, 0, 0))
        return mk_obj(name, g.mesh(name), 4, 'Granite')
    band('pedestal_plinth_cap', 2.88, 3.2, 8.9, 9.3, 9.22)
    band('pedestal_disc_band_lower', 4.5, 4.75, 8.4, 8.72, 8.66)
    # 40 round shield discs (10 per face), one shared mesh
    prof = [(0.0, 0.0), (0.74, 0.0), (0.74, 0.16), (0.62, 0.20), (0.56, 0.16), (0.30, 0.24), (0.02, 0.27)]
    P = revolve_P(prof, 28, axis=(0, -1, 0))
    g = Geo()
    g.grid(P, True, col=(0.15, 0, 0))
    disc_me = g.mesh('pedestal_disc', smooth=True)
    for side in range(4):
        for i in range(10):
            R = rotz(side * pi / 2)
            mk_obj(f'pedestal_disc_{side}_{i}', disc_me, 4, 'Granite', matrix=mat4(R, R @ np.array([(i - 4.5) * 1.66, -8.52, Z + 5.72])))
    band('pedestal_disc_band_upper', 6.6, 6.9, 8.3, 8.66, 8.72)
    band('pedestal_belt', 12.45, 12.75, 7.3, 7.62, 7.7, 0.1)
    # loggia: floor ledge, pillars, balustrade, lintel (per face)
    zl0, zl1 = 14.9, 19.3
    g = Geo()
    for (c, s) in [((0, 0, (zl1 - zl0) / 2), (1.2, 1.2, zl1 - zl0)), ((0, 0, 0.2), (1.5, 1.5, 0.4)),
                   ((0, 0, zl1 - zl0 - 0.5), (1.4, 1.4, 0.22)), ((0, 0, zl1 - zl0 - 0.2), (1.62, 1.62, 0.4))]:
        v, q = box_vq(c, s)
        g.add(v, q, col=(0.2, 0, 0))
    pil_me = g.mesh('pedestal_pillar')
    for side in range(4):
        R = rotz(side * pi / 2)
        for i, u in enumerate((-3.75, -1.25, 1.25, 3.75)):
            mk_obj(f'pedestal_pillar_{side}_{i}', pil_me, 4, 'Granite', matrix=mat4(R, R @ np.array([u, -(7.05 - 0.72), Z + zl0])))
    for side in range(4):
        g = Geo()
        v, q = box_vq((0, 6.55, zl0 + 0.55), (8.7, 0.45, 1.1))
        g.add(side_xf(v, side), q[:, ::-1], col=(0.35, 0, 0))
        v, q = box_vq((0, 6.6, zl0 + 1.16), (8.7, 0.62, 0.14))
        g.add(side_xf(v, side), q[:, ::-1], col=(0.15, 0, 0))
        g.xform(mat4(None, (0, 0, Z)))
        mk_obj(f'pedestal_balustrade_{side}', g.mesh(f'pedestal_balustrade_{side}'), 4, 'Granite')
    band('pedestal_architrave', 20.75, 21.05, 7.0, 7.3, 7.36, 0.1)
    # balcony: corbelled cornice, floor, parapet with posts
    g = Geo()
    c = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]], float)
    prof = [(7.1, 22.3), (7.35, 22.3), (7.45, 22.75), (7.8, 22.85), (7.95, 23.25), (8.05, 23.3), (8.05, 23.5), (5.9, 23.5)]
    g.grid(np.stack([np.concatenate([c * h, np.full((4, 1), Z + z)], 1) for h, z in prof]), True, col=(0.2, 0, 0))
    mk_obj('pedestal_balcony_cornice', g.mesh('pedestal_balcony_cornice'), 4, 'Granite')
    for side in range(4):
        g = Geo()
        v, q = box_vq((0, 7.83, 24.1), (16.1, 0.42, 1.2))
        g.add(side_xf(v, side), q[:, ::-1], col=(0.3, 0, 0))
        v, q = box_vq((0, 7.83, 24.76), (16.3, 0.6, 0.14))
        g.add(side_xf(v, side), q[:, ::-1], col=(0.1, 0, 0))
        for u in np.linspace(-7.83, 7.83, 7):
            v, q = box_vq((u, 7.83, 24.2), (0.7, 0.62, 1.45))
            g.add(side_xf(v, side), q[:, ::-1], col=(0.5, 0, 0))
        g.xform(mat4(None, (0, 0, Z)))
        mk_obj(f'pedestal_parapet_{side}', g.mesh(f'pedestal_parapet_{side}'), 4, 'Granite')
    band('pedestal_top_cornice', 26.35, 27.0, 5.9, 6.12, 6.3, 0.1)


# ============================================================ STAGE 5: Eiffel's iron armature
AX = np.array([0.0, 0.3])          # body axis (statue-local x,y)
ARM_PATH = np.array([[-4.65, 0.55, 26.8], [-5.5, 0.95, 30.0], [-6.2, 1.0, 32.9], [-6.75, 0.75, 35.6], [-7.05, 0.45, 37.6]])
TORCH_G0 = np.array([-7.35, -0.35, 36.4])        # bottom of the torch pommel
TORCH_AX = unit([-0.05, -0.01, 1.0])


def stage5(base_r, zr, TH):
    def pyl(z):  # pylon half width
        return float(np.interp(z, [0.6, 26.0, 28.0], [2.4, 1.0, 0.7]))
    levels = np.arange(0.6, 27.0, 2.4)
    for li in range(len(levels)):
        za, zb = levels[li], min(levels[li] + 2.4, 27.6)
        g = Geo()
        ha, hb = pyl(za), pyl(zb)
        ca = [np.array([AX[0] + sx * ha, AX[1] + sy * ha, za]) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        cb = [np.array([AX[0] + sx * hb, AX[1] + sy * hb, zb]) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for i in range(4):
            j = (i + 1) % 4
            g.add(*beam_vq(ca[i], cb[i], 0.26))
            g.add(*beam_vq(cb[i], cb[j], 0.16))
            g.add(*beam_vq(ca[i], cb[j], 0.11))
            g.add(*beam_vq(ca[j], cb[i], 0.11))
        g.xform(mat4(None, (0, 0, ZS)))
        mk_obj(f'pylon_level_{li:02d}', g.mesh(f'pylon_level_{li:02d}'), 5, 'Iron')
        # secondary frame: ring of flat bars just under the skin + struts back to the pylon
        zc = zb - 0.4
        if zc < 26.2:
            ir = int(np.argmin(np.abs(zr - zc)))
            g = Geo()
            pts = []
            for j in range(0, len(TH), 20):
                r = base_r[ir, j] - 0.55
                pts.append(np.array([AX[0] + r * math.sin(TH[j]), AX[1] - r * math.cos(TH[j]), zc]))
            for i in range(len(pts)):
                g.add(*beam_vq(pts[i], pts[(i + 1) % len(pts)], 0.10))
                if i % 3 == 0:
                    cc = cb[int(np.argmin([np.linalg.norm(c[:2] - pts[i][:2]) for c in cb]))]
                    g.add(*beam_vq(pts[i], cc, 0.08))
            if li > 0:
                for i in range(0, len(pts), 2):   # vertical flat bars down to the ring below
                    ir0 = int(np.argmin(np.abs(zr - (zc - 2.4))))
                    j = i * 20
                    r0 = base_r[ir0, j] - 0.55
                    g.add(*beam_vq(pts[i], [AX[0] + r0 * math.sin(TH[j]), AX[1] - r0 * math.cos(TH[j]), zc - 2.4], 0.06))
            g.xform(mat4(None, (0, 0, ZS)))
            mk_obj(f'frame_ring_{li:02d}', g.mesh(f'frame_ring_{li:02d}'), 5, 'Iron')
    # head frame
    g = Geo()
    for z in (27.6, 29.2, 30.8):
        h = 0.7
        cs = [np.array([sx * h, 0.3 + sy * h, z]) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for i in range(4):
            g.add(*beam_vq(cs[i], cs[(i + 1) % 4], 0.12))
            g.add(*beam_vq(cs[i], cs[i] + np.array([0, 0, 1.6]), 0.16))
            g.add(*beam_vq(cs[i], cs[(i + 1) % 4] + np.array([0, 0, 1.6]), 0.08))
    g.xform(mat4(None, (0, 0, ZS)))
    mk_obj('head_frame', g.mesh('head_frame'), 5, 'Iron')
    # torch-arm truss: from the pylon shoulder up the arm to the torch
    path = np.vstack([[-0.9, 0.4, 24.4], [-2.6, 0.5, 26.0], [-4.3, 0.6, 27.5], ARM_PATH[1:], TORCH_G0 + TORCH_AX * 2.4, TORCH_G0 + TORCH_AX * 5.0])
    path = catmull(path, 26)
    T, Nn, B = path_frames(path, (0, 1, 0))
    hw = np.interp(np.arange(len(path)), [0, 8, 20, 25], [0.55, 0.5, 0.3, 0.16])
    for k in range(5):
        g = Geo()
        for i in range(k * 5, k * 5 + 5):
            c0 = [path[i] + hw[i] * (a * Nn[i] + b * B[i]) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            c1 = [path[i + 1] + hw[i + 1] * (a * Nn[i + 1] + b * B[i + 1]) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            for c in range(4):
                g.add(*beam_vq(c0[c], c1[c], 0.11))
                g.add(*beam_vq(c1[c], c1[(c + 1) % 4], 0.07))
                g.add(*beam_vq(c0[c], c1[(c + 1) % 4], 0.06))
        g.xform(mat4(None, (0, 0, ZS)))
        mk_obj(f'arm_truss_{k}', g.mesh(f'arm_truss_{k}'), 5, 'Iron')


# ============================================================ THE FIGURE (statue-local coords, z=0 at statue base)
def to_world(P):
    return np.asarray(P, float) + np.array([0, 0, ZS])


def robe_fields():
    """Body from primitives -> cloth drape envelope -> stola + palla surfaces. Returns dict of grids."""
    NT = 360
    TH = np.linspace(-pi, pi, NT, endpoint=False)          # 0 = front (-Y), +90deg = her left (+X)
    zr = np.concatenate([np.arange(0.8, 25.6, 0.1), np.arange(25.6, 28.1001, 0.05)])
    NZ = len(zr)
    th = TH[None, :]
    ux, uy = np.sin(th), -np.cos(th)

    def circ(cx, cy, rad):
        cx = cx - AX[0]
        cy = cy - AX[1]
        b = cx * ux + cy * uy
        disc = rad ** 2 - (cx ** 2 + cy ** 2) + b ** 2
        r = b + np.sqrt(np.maximum(disc, 0))
        return np.where((disc > 0) & (r > 0), r, 0.0)

    def ell(cx, cy, a, b):
        cx = cx - AX[0]
        cy = cy - AX[1]
        A = ux ** 2 / a ** 2 + uy ** 2 / b ** 2
        B = cx * ux / a ** 2 + cy * uy / b ** 2
        C = cx ** 2 / a ** 2 + cy ** 2 / b ** 2 - 1
        disc = B * B - A * C
        r = (B + np.sqrt(np.maximum(disc, 0))) / A
        return np.where((disc > 0) & (r > 0), r, 0.0)

    col = lambda zk, vk: np.interp(zr, zk, vk)[:, None]
    # legs: left (+x) forward and straight, right (-x) knee bent forward, foot back with raised heel
    zl = [0.8, 2.0, 9.8, 17.5]
    legL = circ(col(zl, [1.9, 1.9, 2.0, 2.1]), col(zl, [-2.3, -1.9, -1.3, 0.4]), col(zl, [1.0, 0.95, 1.5, 2.3]))
    zl2 = [0.8, 4.0, 10.2, 17.5]
    legR = circ(col(zl2, [-2.3, -2.3, -2.2, -2.1]), col(zl2, [3.2, 3.9, -1.9, 0.4]), col(zl2, [0.9, 0.95, 1.55, 2.3]))
    legmask = (zr <= 17.5)[:, None]
    zt = [15.5, 17.5, 19.5, 21.5, 23.5, 25.0, 25.8, 26.6, 27.2, 27.65, 28.1]
    torso = ell(0.0, col(zt, [0.5, 0.5, 0.5, 0.5, 0.4, 0.3, 0.4, 0.5, 0.5, 0.5, 0.45]),
                col(zt, [4.0, 4.7, 4.6, 4.2, 4.4, 4.7, 4.85, 4.9, 3.9, 2.6, 1.65]),
                col(zt, [2.5, 2.9, 2.8, 2.5, 2.7, 2.9, 2.7, 2.3, 2.0, 1.75, 1.5]))
    torso = np.where((zr >= 15.5)[:, None], torso, 0.0)
    br = np.sqrt(np.maximum(1.25 ** 2 - (zr - 24.7) ** 2, 0))[:, None]
    breasts = np.maximum(circ(1.75, -1.75, np.maximum(br, 1e-3)), circ(-1.75, -1.75, np.maximum(br, 1e-3)))
    breasts = np.where(br > 0.05, breasts, 0.0)
    rb = np.maximum.reduce([legL * legmask, legR * legmask, torso, breasts, np.full((NZ, NT), 0.6)])
    # cloth: hangs from every protrusion above it (drape envelope), then spans between limbs (blur)
    t_cloth = 0.30
    env = rb + t_cloth
    for i in range(NZ - 2, -1, -1):
        k = 0.22 if zr[i] > 21.5 else 0.022
        env[i] = np.maximum(env[i], env[i + 1] - k * (zr[i + 1] - zr[i]))
    env = env + (0.55 * np.exp(-(zr - 0.8) / 2.6))[:, None]
    base = gblur(gblur(env, 6.0, 1, True), 2.5, 0, False)
    slack = smoothstep(base - (rb + t_cloth), 0.0, 0.9)
    slack = gblur(gblur(slack, 4.0, 1, True), 3.0, 0, False)          # body primitives have hard edges; cloth tension does not
    Z = zr[:, None] + 0 * th

    # ---- palla edges (lower hem zh, upper edge zt) as functions of theta
    zh0 = per_interp(TH, [-180, -130, -90, -45, -14, 0, 14, 45, 80, 100, 118, 140, 180],
                     [6.6, 7.0, 8.6, 9.6, 8.3, 7.5, 8.5, 11.6, 15.2, 15.0, 9.2, 7.0, 6.6])
    zh0 = gblur(zh0, 5.0, 0, True)
    ztop = per_interp(TH, [-180, -150, -120, -90, -60, -30, 0, 30, 50, 90, 140, 165, 180],
                      [26.8, 25.2, 23.6, 22.7, 23.3, 24.6, 25.8, 26.9, 27.6, 27.75, 27.7, 27.4, 26.8])
    ztop = gblur(ztop, 5.0, 0, True)

    # ---- stola folds
    thw = th + 0.10 * np.sin(2 * th + 0.7) + 0.05 * np.sin(5 * th + 2.1)
    ph1 = 26 * thw + 0.55 * np.sin(0.45 * Z + 2 * th)
    ph2 = 43 * thw + 1.7 + 0.8 * np.sin(0.3 * Z + 3 * th)
    f_low = (0.34 * pleat(ph1, 0.55) + 0.10 * pleat(ph2, 0.7)) * (0.30 + 0.70 * slack) * (0.85 + 0.4 * np.exp(-(Z - 0.8) / 4.0))
    s_un = 4.2 * th
    al = np.arctan2(s_un - 4.2 * (-pi / 2), np.maximum(27.1 - Z, 0.05))      # fan from the raised right shoulder
    f_up = 0.26 * pleat(24 * al + 0.7 * np.sin(1.1 * Z), 0.6)
    w_up = smoothstep(Z, 19.5, 22.5)
    fold = f_low * (1 - w_up) + f_up * w_up
    hidden = smoothstep(Z - zh0[None, :], 0.2, 1.2) * smoothstep(ztop[None, :] - Z, 0.2, 1.2)
    fold = (fold - 0.19) * (1 - 0.85 * hidden)
    r_st = base + fold
    r_st = np.maximum(r_st, 0.5)
    P_st = np.stack([AX[0] + r_st * ux, AX[1] + r_st * uy, Z], -1)
    # collar lip (cloth thickness at the neckline)
    lip = [np.stack([AX[0] + (r_st[-1] - d) * ux[0], AX[1] + (r_st[-1] - d) * uy[0], np.full(NT, 28.6 - dz)], -1)
           for d, dz in ((0.12, 0.48), (0.22, 0.62))]
    hem = [np.stack([AX[0] + (r_st[0] - d) * ux[0], AX[1] + (r_st[0] - d) * uy[0], np.full(NT, 0.8 + dz)], -1)
           for d, dz in ((0.35, 0.25), (0.15, 0.0))]
    P_st = np.concatenate([np.stack(hem), P_st, np.stack(lip)], 0)
    vis_st = (Z < zh0[None, :] + 0.6) | (Z > ztop[None, :] - 0.6)
    vis_st = np.concatenate([vis_st[:1], vis_st[:1], vis_st, vis_st[-1:], vis_st[-1:]], 0)

    # ---- palla (cloak) shell, a real second layer with free edges
    NV = 230
    v = np.linspace(0, 1, NV)[:, None]
    s2 = 4.5 * th

    def palla_phase(zq):
        diag = 2 * pi / 1.95 * (zq - 0.62 * s2) + 0.8 * np.sin(0.42 * zq + 0.33 * s2) + 0.3 * np.sin(1.1 * zq - 0.7 * s2 + 2.0)
        alG = np.arctan2(4.5 * 1.55 - s2, np.maximum(18.3 - zq, 0.05))
        fan = 17 * alG + 0.5 * np.sin(1.3 * zq)
        sb = 4.5 * ((th - math.radians(128) + pi) % (2 * pi) - pi)
        alB = np.arctan2(sb, np.maximum(28.3 - zq, 0.05))
        back = 30 * alB + 0.5 * np.sin(0.8 * zq)
        return diag, fan, back

    def palla_fold(zq):
        diag, fan, back = palla_phase(zq)
        w_ap = 1 - smoothstep(zq, 14.5, 19.0)
        w_bk = smoothstep(np.abs(th), math.radians(98), math.radians(128))
        mod = 0.55 + 0.45 * np.sin(0.7 * zq + 0.9 * s2 + 1.0)
        dg = 0.32 * mod * pleat(diag, 0.5) + 0.09 * pleat(2.3 * diag + 1.3, 0.6)
        mod2 = 0.6 + 0.4 * np.sin(1.9 * s2 + 0.3 * zq)
        front = dg * (1 - w_ap) + 0.34 * mod2 * pleat(fan, 0.5) * w_ap
        return front * (1 - w_bk) + 0.34 * (0.6 + 0.4 * np.sin(1.3 * s2 + 0.5)) * pleat(back, 0.5) * w_bk

    zz = zh0[None, :] + 0.5 * (palla_fold(zh0[None, :]) / 0.35 - 0.5)       # zig-zag cascade along the hem
    zhem = gblur(zz[0], 1.0, 0, True)
    Zp = zhem[None, :] + v * (ztop[None, :] - zhem[None, :])
    fi = np.interp(Zp, zr, np.arange(NZ))
    i0 = np.clip(fi.astype(int), 0, NZ - 2)
    fr = fi - i0
    jj = np.broadcast_to(np.arange(NT)[None, :], Zp.shape)
    r_un = base[i0, jj] * (1 - fr) + base[i0 + 1, jj] * fr
    hgt = ztop[None, :] - zhem[None, :]
    bulge = 0.95 * np.exp(-((th + math.radians(74)) / math.radians(30)) ** 2 - ((Zp - 20.4) / 2.7) ** 2)
    roll = 0.30 * np.exp(-(((1 - v) * hgt) / 0.8) ** 2) + 0.12 * np.exp(-((v * hgt) / 0.5) ** 2)
    shoulder_fade = 1 - 0.6 * smoothstep(Zp, 26.5, 27.7)
    r_p = r_un + 0.46 + bulge + roll * shoulder_fade + (palla_fold(Zp) - 0.14) * shoulder_fade
    P_pa = np.stack([AX[0] + r_p * ux, AX[1] + r_p * uy, Zp], -1)

    def rim(row, d, dz):
        return np.stack([AX[0] + (r_p[row] - d) * ux[0], AX[1] + (r_p[row] - d) * uy[0], Zp[row] + dz], -1)
    P_pa = np.concatenate([np.stack([rim(0, 0.34, 0.45), rim(0, 0.17, 0.0)]), P_pa,
                           np.stack([rim(-1, 0.20, 0.03), rim(-1, 0.36, -0.30)])], 0)
    return dict(TH=TH, zr=zr, base=base, P_st=P_st, vis_st=vis_st, P_pa=P_pa, zhem=zhem, ztop=ztop)


def tube_geo(g, path, rad, nu=14, caps=(0.12, 0.12), ref=(1, 0, 0), mat=0, col=None, nv=None):
    path = catmull(path, nv or max(8, len(path) * 5))
    R = np.asarray(rad if np.ndim(rad) else [rad, rad], float)
    R = np.interp(np.linspace(0, 1, len(path)), np.linspace(0, 1, len(R)), R) * cap_profile(len(path), *caps)
    g.grid(sweep(path, R[:, None] * np.ones((1, nu)), ref), True, mat=mat, col=col)


def foot_geo(g, toe_dir=(0, -1, 0), pitch=0.0):
    """Foot in local coords: heel at origin, toes toward -Y, sole at z=0. Sandal sole included."""
    ys = np.linspace(0.25, -4.4, 26)
    t = (0.25 - ys) / 4.65
    hw = np.interp(t, [0, 0.12, 0.45, 0.8, 1.0], [0.55, 0.95, 1.05, 1.28, 1.15])
    hh = np.interp(t, [0, 0.10, 0.30, 0.55, 0.85, 1.0], [0.9, 2.3, 2.5, 1.5, 0.75, 0.55])
    ang = np.linspace(0, 2 * pi, 24, endpoint=False)
    c, s = np.cos(ang), np.sin(ang)
    P = np.stack([hw[:, None] * c[None, :], ys[:, None] + 0 * c[None, :], 0.22 + hh[:, None] * (0.5 + 0.5 * s[None, :]) ** 0.8], -1)
    g.grid(P, True, col=(0.15, 0, 0))
    for i, (x, L, r) in enumerate([(-0.78, 1.05, 0.34), (-0.26, 1.0, 0.27), (0.18, 0.92, 0.25), (0.58, 0.8, 0.23), (0.95, 0.62, 0.2)]):
        g.grid(ellipsoid_P((x, -4.35 - L * 0.45, 0.22 + r * 0.95), (r, L * 0.62, r * 0.95), 14, 9), True, col=(0.1, 0, 0))
    out = np.stack([np.concatenate([hw * 1.12, -hw[::-1] * 1.12]), np.concatenate([ys - 0.25 * t, (ys - 0.25 * t)[::-1]])], 1)
    out[len(hw) - 1, 1] -= 0.9
    out[len(hw), 1] -= 0.9
    n = len(out)
    lo = np.concatenate([out, np.zeros((n, 1))], 1)
    hi = np.concatenate([out, np.full((n, 1), 0.24)], 1)
    g.grid(np.stack([lo, hi]), True, flip=True, col=(0.5, 0, 0))
    g.add(np.vstack([hi, [[0, -2.2, 0.24]]]), T=[[i, n, (i + 1) % n] for i in range(n)], col=(0.5, 0, 0))
    for (ya, yb) in ((-3.3, -3.5), (-1.6, -2.2)):
        pts = [(-1.3, ya, 0.25), (-0.7, (ya + yb) / 2, 1.2), (0, yb, 1.55 if ya < -3 else 2.2), (0.7, (ya + yb) / 2, 1.2), (1.3, ya, 0.25)]
        tube_geo(g, pts, [0.13, 0.13], 8, caps=(0, 0), col=(0.6, 0, 0))


def link_geo(g, c, d, up, L=0.62, W=0.36, r=0.075):
    """One elongated chain link centred c, long axis d, plane normal up."""
    d = unit(d)
    up = unit(up - d * np.dot(up, d))
    w = np.cross(up, d)
    t = np.linspace(0, 2 * pi, 20, endpoint=False)
    path = c + np.outer(np.sign(np.cos(t)) * np.abs(np.cos(t)) ** 0.6 * L / 2, d) + np.outer(np.sign(np.sin(t)) * np.abs(np.sin(t)) ** 0.8 * W / 2, w)
    path = np.vstack([path, path[:2]])
    T, Nn, B = path_frames(path, up)
    ang = np.linspace(0, 2 * pi, 8, endpoint=False)
    P = path[:, None, :] + r * (np.cos(ang)[None, :, None] * Nn[:, None, :] + np.sin(ang)[None, :, None] * B[:, None, :])
    g.grid(P[:-1], True, col=(0.3, 0, 0))


def build_figure_lower(F):
    """Stage 6: copper plinth, feet, broken shackle + chain, robe hem. Stage 7: stola + palla sheets."""
    t0 = time.time()
    # plinth
    g = Geo()
    c = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]], float)
    prof = [(6.25, 0.0), (6.25, 0.25), (6.05, 0.42), (6.05, 0.8), (0.0, 0.8)]
    g.grid(np.stack([np.concatenate([c * max(h, 0.01), np.full((4, 1), z)], 1) for h, z in prof]), True, col=(0.25, 0, 0))
    g.xform(mat4(None, (0, 0, ZS)))
    mk_obj('copper_plinth', g.mesh('copper_plinth'), 6, 'Copper', tag='copper_panel')
    # feet
    g = Geo()
    foot_geo(g)
    g.xform(mat4(None, (1.95, -0.25, 0.8 + ZS)))
    mk_obj('foot_left', g.mesh('foot_left', smooth=True), 6, 'Copper')
    g = Geo()
    foot_geo(g)
    a = math.radians(40)                                              # heel raised: pitch about the toes
    Rx = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    M = mat4(Rx)
    M[:3, 3] = np.array([-2.35, 1.6 + 4.6 * math.cos(a), 0.8 + ZS + 0.25 + 4.6 * math.sin(a)])
    g.xform(M)
    mk_obj('foot_right_heel_raised', g.mesh('foot_right', smooth=True), 6, 'Copper')
    # broken shackle + chain on the plinth
    zc = 0.8 + 0.09
    g = Geo()
    t = np.linspace(math.radians(25), math.radians(325), 24)
    ring = np.stack([-0.55 + 0.62 * np.cos(t), -5.0 + 0.5 * np.sin(t), np.full_like(t, zc + 0.12) + 0.10 * np.cos(t)], 1)
    tube_geo(g, ring, [0.15, 0.17, 0.15], 10, caps=(0.03, 0.03), col=(0.3, 0, 0), nv=40)
    g.xform(mat4(None, (0, 0, ZS)))
    mk_obj('shackle_broken', g.mesh('shackle_broken', smooth=True), 6, 'Copper')
    cpts = catmull([(0.15, -4.95, zc), (1.0, -5.25, zc), (2.6, -5.2, zc), (3.9, -4.6, zc), (4.7, -3.3, zc), (5.0, -1.6, zc)], 60)
    seg = np.linalg.norm(np.diff(cpts, axis=0), axis=1)
    sl = np.concatenate([[0], np.cumsum(seg)])
    nl = int(sl[-1] / 0.47)
    for part in range(3):
        g = Geo()
        for k in range(part * nl // 3, (part + 1) * nl // 3):
            s = (k + 0.5) * 0.47
            p = np.array([np.interp(s, sl, cpts[:, i]) for i in range(3)])
            p2 = np.array([np.interp(s + 0.1, sl, cpts[:, i]) for i in range(3)])
            up = np.array([0, 0, 1.0]) if k % 2 == 0 else np.cross(unit(p2 - p), [0, 0, 1.0]) + np.array([0, 0, 0.35])
            link_geo(g, p + np.array([0, 0, 0.08 if k % 2 else 0.0]), p2 - p, up)
        g.xform(mat4(None, (0, 0, ZS)))
        mk_obj(f'chain_{part}', g.mesh(f'chain_{part}', smooth=True), 6, 'Copper')
    g = Geo()
    t = np.linspace(math.radians(200), math.radians(410), 18)
    ring = np.stack([-3.6 + 0.6 * np.cos(t), 4.9 + 0.5 * np.sin(t), np.full_like(t, zc + 0.1)], 1)
    tube_geo(g, ring, [0.15, 0.16, 0.15], 10, caps=(0.03, 0.03), col=(0.3, 0, 0), nv=30)
    link_geo(g, np.array([-4.3, 4.7, zc]), (1, 0.4, 0), (0, 0, 1))
    link_geo(g, np.array([-4.75, 4.45, zc + 0.08]), (1, 0.6, 0), (0.4, -0.6, 0.5))
    g.xform(mat4(None, (0, 0, ZS)))
    mk_obj('shackle_half_rear', g.mesh('shackle_half_rear', smooth=True), 6, 'Copper')
    FOCUS['FOCUS_feet'] = (0.15, -4.95, ZS + zc + 0.08)

    # ---- skin sheets
    P_st, P_pa = to_world(F['P_st']), to_world(F['P_pa'])
    nv_st = P_st.shape[0]
    re = [0, 16] + [int(v) for v in np.linspace(16, nv_st - 1, 12)][1:]          # hem band + 11 bands
    ce = edges_n(360, 9)
    sheets = panels_from_grid('robe_stola', P_st, True, re, ce, keep=F['vis_st'])
    hem_sheets = [s for s in sheets if '_b00_' in s[1]]
    rest = [s for s in sheets if '_b00_' not in s[1]]
    for zmin, name, me in sorted(hem_sheets, key=lambda s: s[1]):
        mk_obj(name.replace('robe_stola_b00', 'robe_hem'), me, 6, 'Copper', tag='copper_panel')
    STAGE_TIME[6] = time.time() - t0
    t0 = time.time()
    ce2 = [int(v) + 15 for v in np.linspace(0, 360, 11)]
    sheets2 = panels_from_grid('robe_palla', P_pa, True, edges_n(P_pa.shape[0] - 1, 7), ce2, jitter=0.012)
    for zmin, name, me in sorted(rest + sheets2, key=lambda s: (round(s[0] / 1.2), s[1])):
        mk_obj(name, me, 7, 'Copper', tag='copper_panel')
    STAGE_TIME[7] = time.time() - t0


# ---------------------------------------------------------------- left arm + tablet (stage 8)
TAB_C = np.array([6.55, -1.45, 21.7])
TAB_N = unit([0.80, -0.58, 0.16])                 # outer face looks out to her left and forward
TAB_L = np.array([0.20, -0.22, 0.95])              # long axis (top leans out + forward)
TAB_L = unit(TAB_L - TAB_N * np.dot(TAB_L, TAB_N))
TAB_W = np.cross(TAB_L, TAB_N)                     # width axis, so that N = W x L


def build_left_arm():
    t0 = time.time()
    # cloak over the bent left arm (folds run along the arm)
    path = catmull([(4.1, 0.5, 26.3), (4.9, 0.9, 24.8), (5.35, 1.6, 22.8), (5.35, 1.7, 21.3), (5.05, 0.5, 20.6), (4.75, -1.3, 20.7), (4.65, -2.5, 21.1)], 130)
    nv, nu = len(path), 120
    t = np.linspace(0, 1, nv)[:, None]
    ang = np.linspace(0, 2 * pi, nu, endpoint=False)[None, :]
    r0 = np.interp(t, [0, 0.25, 0.55, 0.8, 1.0], [1.7, 1.95, 1.8, 1.45, 1.1])
    f_arm = 0.26 * (0.6 + 0.4 * np.sin(2 * ang + 3 * t)) * pleat(8 * ang + 2.2 * np.sin(2 * pi * t * 1.5) + 5 * t, 1.0)
    f_el = 0.20 * pleat(2 * pi * t * 9 + 2 * np.sin(2 * ang), 1.0) * gauss(t, 0 * ang, 0.6, 0, 0.14, 1)   # bunching at the elbow
    R = r0 + f_arm + f_el - 0.14
    R[-6:] *= np.linspace(1, 0.85, 6)[:, None]
    sheets = panels_from_grid('left_sleeve', to_world(sweep(path, R, (1, 0, 0))), True, edges_n(nv - 1, 4), edges_n(nu, 2))
    # the cascade hanging from the forearm: a pleated curtain loop with a zig-zag hem
    nv, nu = 90, 180
    phi = np.linspace(0, 2 * pi, nu, endpoint=False)[None, :]
    tt = np.linspace(1, 0, nv)[:, None]                              # 1 = hem, 0 = top (inside the sleeve)
    d = unit([0.164, 0.986])
    nn = np.array([-d[1], d[0]])
    al = 2.75 * (1 - 0.10 * tt)
    aw = 1.40 * (1 - 0.22 * tt)
    ph = 13 * phi + 0.8 * np.sin(3 * phi) + 0.5 * np.sin(4 * tt)
    rr = 1 / np.sqrt((np.cos(phi) / al) ** 2 + (np.sin(phi) / aw) ** 2) + 0.30 * (0.5 + 0.5 * tt) * pleat(ph, 0.8) - 0.12
    rr = rr * (0.45 + 0.55 * smoothstep(tt, 0.0, 0.22))
    zb = 14.7 + 0.75 * pleat(13 * phi + 0.8 * np.sin(3 * phi), 0.8) + 1.1 * (0.5 + 0.5 * np.cos(phi - 0.4))
    zz = 21.5 + (zb - 21.5) * tt
    Pd = np.stack([5.0 + rr * (np.cos(phi) * d[0] + np.sin(phi) * nn[0]), -0.3 + rr * (np.cos(phi) * d[1] + np.sin(phi) * nn[1]), zz], -1)
    lip = Pd[0].copy()
    c0 = np.array([5.0, -0.3, 0.0])
    l1 = c0 + (lip - c0) * np.array([0.93, 0.93, 1.0])
    l2 = c0 + (lip - c0) * np.array([0.85, 0.85, 1.0]) + np.array([0, 0, 0.35])
    Pd = np.concatenate([l2[None], l1[None], Pd], 0)
    sheets += panels_from_grid('left_cascade', to_world(Pd), True, edges_n(Pd.shape[0] - 1, 3), edges_n(nu, 2))
    for zmin, name, me in sorted(sheets, key=lambda s: -s[0]):
        mk_obj(name, me, 8, 'Copper', tag='copper_panel')
    # tablet (keystone-shaped tabula ansata), 7.19 x 4.14 x 0.61
    g = Geo()
    hl, hwd, ht = 7.19 / 2, 4.14 / 2, 0.61 / 2
    R = np.stack([TAB_W, TAB_L, TAB_N], 1)
    v, q = box_vq((0, 0, 0), (2 * hwd, 2 * hl, 2 * ht))
    g.add(v, q, col=(0.2, 0, 0))
    for sy in (-1, 1):                                              # raised border on the face
        v, q = box_vq((0, sy * (hl - 0.14), ht + 0.03), (2 * hwd, 0.28, 0.06))
        g.add(v, q, col=(0.05, 0, 0))
    for sx in (-1, 1):
        v, q = box_vq((sx * (hwd - 0.14), 0, ht + 0.03), (0.28, 2 * hl - 0.56, 0.06))
        g.add(v, q, col=(0.05, 0, 0))
        v, q = box_vq((sx * (hwd + 0.2), 0, 0), (0.4, 1.5, 2 * ht))       # the two side tabs (ansae)
        g.add(v, q, col=(0.3, 0, 0))
    M = mat4(R, TAB_C + np.array([0, 0, ZS]))
    g.xform(M)
    mk_obj('tablet', g.mesh('tablet'), 8, 'Copper', tag='copper_panel')
    # inscription: real text geometry, embossed
    try:
        for i, (txt, yy, size) in enumerate((('JULY', 1.6, 0.95), ('IV', 0.15, 0.95), ('MDCCLXXVI', -1.3, 0.56))):
            cu = bpy.data.curves.new(f'txt_{i}', 'FONT')
            cu.body = txt
            cu.align_x = 'CENTER'
            cu.align_y = 'CENTER'
            cu.size = size
            cu.extrude = 0.05
            cu.space_character = 1.04
            tmp = bpy.data.objects.new('tmp_txt', cu)
            scene.collection.objects.link(tmp)
            bpy.context.view_layer.update()
            me = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
            bpy.data.objects.remove(tmp)
            me.name = f'tablet_text_{txt}'
            Mt = M @ mat4(None, (0.12, yy, ht + 0.045))
            ob = mk_obj(f'tablet_text_{txt}', me, 8, 'CopperTorch', matrix=Mt)
    except Exception as e:
        print('[build] text failed', e)
    FOCUS['FOCUS_tablet'] = tuple(TAB_C + TAB_N * ht + np.array([0, 0, ZS]))
    # left hand: palm under/behind the front edge, fingers curled over onto the face
    g = Geo()
    edge = TAB_C - TAB_W * 0 + 0
    fw = TAB_W if TAB_W[1] < 0 else -TAB_W                           # width direction pointing to the front (-Y)
    front_edge = TAB_C + fw * hwd
    for k in range(4):
        base = front_edge + TAB_L * (-1.75 + 0.56 * k) - TAB_N * (ht + 0.25) + fw * 0.15
        pts = [base - fw * 0.9, base + fw * 0.1, base + fw * 0.42 + TAB_N * 0.45,
               base + fw * 0.30 + TAB_N * (2 * ht + 0.55), base - fw * 0.75 + TAB_N * (2 * ht + 0.62)]
        tube_geo(g, pts, [0.27, 0.27, 0.25, 0.23, 0.19], 12, caps=(0.05, 0.14), col=(0.12, 0, 0))
    palm = front_edge - TAB_N * (ht + 0.55) - fw * 1.3 - TAB_L * 0.9
    g.grid(ellipsoid_P(palm, (1.25, 0.6, 1.25), 18, 10, R=np.stack([fw, TAB_N, TAB_L], 1)), True, col=(0.1, 0, 0))
    thumb = [palm + TAB_L * 0.9, palm + TAB_L * 1.5 + fw * 0.6, front_edge + TAB_L * 1.75 + fw * 0.1 + TAB_N * 0.1]
    tube_geo(g, thumb, [0.33, 0.3, 0.24], 12, caps=(0.05, 0.15), col=(0.12, 0, 0))
    wrist = [np.array([5.0, -2.4, 21.1]), palm]
    tube_geo(g, wrist, [1.0, 0.85], 14, caps=(0.05, 0.05), col=(0.15, 0, 0))
    g.xform(mat4(None, (0, 0, ZS)))
    mk_obj('left_hand', g.mesh('left_hand', smooth=True), 8, 'Copper')
    STAGE_TIME[8] = time.time() - t0


# ---------------------------------------------------------------- right arm (stage 9) + torch (stage 10)
def build_right_arm():
    t0 = time.time()
    # bunched sleeve at the shoulder
    path = catmull([(-3.3, 0.5, 24.9), (-4.1, 0.55, 26.1), (-4.75, 0.6, 27.2), (-5.25, 0.85, 29.0), (-5.5, 0.95, 29.9)], 110)
    nv, nu = len(path), 132
    t = np.linspace(0, 1, nv)[:, None]
    ang = np.linspace(0, 2 * pi, nu, endpoint=False)[None, :]
    r0 = np.interp(t, [0, 0.3, 0.6, 0.9, 1.0], [2.6, 2.45, 2.15, 1.9, 1.84])
    fol = 0.30 * (0.6 + 0.4 * np.sin(3 * ang + 2)) * pleat(9 * ang + 5.0 * t + 1.3 * np.sin(2 * pi * t * 1.6 + 2 * ang), 1.0) \
        + 0.20 * pleat(2 * pi * t * 3.6 + 1.5 * np.sin(3 * ang + 1), 1.0) * smoothstep(t, 0.45, 0.85)
    R = r0 + (fol - 0.16) * smoothstep(t, 0.0, 0.25)
    R[-5:] -= np.array([0.0, 0.03, 0.12, 0.24, 0.36])[:, None]      # cuff rolls in toward the arm
    cuff = 0.55 * smoothstep(t, 0.6, 1.0) * (0.5 + 0.5 * np.cos(ang - 2.6))   # cuff droops on the outer side
    Pw = sweep(path, R, (1, 0, 0))
    Pw[..., 2] -= cuff
    Pw = to_world(Pw)
    sh = panels_from_grid('right_sleeve', Pw, True, edges_n(nv - 1, 3), edges_n(nu, 4))
    # bare arm
    path = catmull(np.vstack([[-4.95, 0.75, 28.0], ARM_PATH[1:], [-7.15, 0.3, 38.3]]), 150)
    nv, nu = len(path), 64
    t = np.linspace(0, 1, nv)[:, None]
    ang = np.linspace(0, 2 * pi, nu, endpoint=False)[None, :]
    r0 = np.interp(t, [0, 0.18, 0.40, 0.50, 0.66, 0.86, 0.96, 1.0], [1.62, 1.66, 1.42, 1.30, 1.40, 1.02, 0.86, 0.92])
    R = r0 * (1 + 0.07 * np.cos(2 * ang + 0.6)) + 0.10 * gauss(t, ang, 0.2, 1.2, 0.13, 0.9) + 0.09 * gauss(t, ang, 0.66, 4.2, 0.1, 0.9)
    Pw2 = to_world(sweep(path, R, (1, 0, 0)))
    ar = panels_from_grid('right_arm', Pw2, True, edges_n(nv - 1, 5), edges_n(nu, 3), cav_scale=0.05)
    for zmin, name, me in sorted(sh + ar, key=lambda s: s[0]):
        mk_obj(name, me, 9, 'Copper', tag='copper_panel')
    # hand gripping the torch handle
    g = Geo()
    A = TORCH_AX
    X = unit(np.cross(A, [0, 1.0, 0]))
    Y = np.cross(A, X)
    palm_dir = unit(np.array([0.2, 0.75, 0.0]))                       # palm sits behind the handle (toward +Y)
    pa = math.atan2(np.dot(palm_dir, Y), np.dot(palm_dir, X))
    for k in range(4):
        h = 1.45 + 0.50 * k
        c0 = TORCH_G0 + A * h
        rr = 0.50 + 0.26
        aa = pa + np.linspace(math.radians(-55), math.radians(215), 16)
        pts = [c0 + rr * (math.cos(a) * X + math.sin(a) * Y) + A * 0.10 * math.sin(i / 15 * pi) for i, a in enumerate(aa)]
        tube_geo(g, pts, [0.30, 0.29, 0.27, 0.25, 0.21], 12, caps=(0.04, 0.10), col=(0.12, 0, 0), nv=44)
    pc = TORCH_G0 + A * 2.2 + palm_dir * 0.95
    g.grid(ellipsoid_P(pc, (1.05, 0.62, 1.35), 20, 12, R=np.stack([np.cross(palm_dir, A), palm_dir, A], 1)), True, col=(0.1, 0, 0))
    aa = pa + np.linspace(math.radians(40), math.radians(-150), 14)
    pts = [TORCH_G0 + A * (1.15 + 0.5 * i / 13) + 0.74 * (math.cos(a) * X + math.sin(a) * Y) for i, a in enumerate(aa)]
    tube_geo(g, pts, [0.36, 0.33, 0.28, 0.24], 12, caps=(0.04, 0.12), col=(0.12, 0, 0), nv=40)
    tube_geo(g, [np.array([-7.12, 0.33, 37.9]), pc - A * 0.3], [0.95, 1.0], 16, caps=(0.03, 0.03), col=(0.15, 0, 0))
    g.xform(mat4(None, (0, 0, ZS)))
    mk_obj('right_hand', g.mesh('right_hand', smooth=True), 9, 'Copper')
    STAGE_TIME[9] = time.time() - t0

    # ---- torch
    t0 = time.time()
    O = TORCH_G0 + np.array([0, 0, ZS])
    def rev(name, prof, nu=48, flute=None, mat='CopperTorch', smooth=True):
        P = revolve_P(prof, nu, O, A, flute)
        g = Geo()
        N = grid_normals(P, True)
        cav = np.clip(grid_cavity(P, N, True, 1.5, 0.03), 0, 1)
        c = np.zeros(P.shape)
        c[..., 0] = cav
        return mk_obj(name, mk_mesh(name, P.reshape(-1, 3), grid_quads(P.shape[0], P.shape[1], True), col=c.reshape(-1, 3), smooth=smooth), 10, mat)
    hs = np.linspace(1.05, 3.75, 40)
    rev('torch_pommel', [(0.02, 0.0), (0.2, 0.05), (0.34, 0.22), (0.42, 0.42), (0.36, 0.62), (0.28, 0.7), (0.5, 0.78), (0.54, 0.9), (0.4, 1.0), (0.38, 1.06)], 40,
        flute=lambda h, a: 1 + 0.07 * np.cos(10 * a) * ((h > 0.1) & (h < 0.68)))
    rev('torch_handle', [(np.interp(h, [1.05, 3.75], [0.40, 0.50]), h) for h in hs], 60,
        flute=lambda h, a: 1 - 0.07 * np.abs(np.cos(8 * a)) ** 2.5)
    rev('torch_collar', [(0.5, 3.72), (0.66, 3.8), (0.7, 3.95), (0.58, 4.05), (0.56, 4.3), (0.7, 4.42), (0.74, 4.55), (0.62, 4.62)], 40)
    bs = np.linspace(0, 1, 16)
    rev('torch_bowl', [(0.6, 4.6)] + [(0.62 + 1.33 * b ** 0.75, 4.62 + 0.85 * b ** 1.6) for b in bs[1:]] + [(1.98, 5.5), (2.0, 5.62), (1.9, 5.66), (0.05, 5.66)], 64,
        flute=lambda h, a: 1 + 0.035 * np.cos(24 * a) * ((h > 4.7) & (h < 5.4)))
    # gallery railing: top ring, posts, ornamental arcs, leaf finials
    g = Geo()
    Xw = unit(np.cross(A, [0, 1.0, 0]))
    Yw = np.cross(A, Xw)
    pt = lambda r, a, h: O + A * h + r * (math.cos(a) * Xw + math.sin(a) * Yw)
    tt = np.linspace(0, 2 * pi, 49)
    for (rr, hh, w) in ((1.9, 6.42, 0.065), (1.9, 5.78, 0.045)):
        P = np.array([pt(rr, a, hh) for a in tt])
        Tn, Nn, B = path_frames(P, A)
        ang = np.linspace(0, 2 * pi, 8, endpoint=False)
        g.grid((P[:, None, :] + w * (np.cos(ang)[None, :, None] * Nn[:, None, :] + np.sin(ang)[None, :, None] * B[:, None, :]))[:-1], True, col=(0.2, 0, 0))
    for i in range(16):
        a = i * 2 * pi / 16
        g.add(*beam_vq(pt(1.9, a, 5.66), pt(1.9, a, 6.46), 0.085), col=(0.3, 0, 0))
        arc = [pt(1.9, a + (j / 8) * 2 * pi / 16, 5.8 + 0.56 * math.sin(j / 8 * pi)) for j in range(9)]
        tube_geo(g, arc, [0.04, 0.04], 6, caps=(0, 0), col=(0.3, 0, 0), nv=14)
        arc2 = [pt(1.9, a + (0.25 + j / 16) * 2 * pi / 16, 5.8 + 0.30 * math.sin(j / 8 * pi)) for j in range(9)]
        tube_geo(g, arc2, [0.03, 0.03], 6, caps=(0, 0), col=(0.3, 0, 0), nv=10)
        g.grid(ellipsoid_P(pt(1.96, a, 6.56), (0.09, 0.09, 0.16), 8, 6), True, col=(0.1, 0, 0))
        g.grid(ellipsoid_P(pt(2.02, a + pi / 16, 6.46), (0.14, 0.05, 0.11), 8, 5, R=rotz(a + pi / 16) @ np.eye(3)), True, col=(0.1, 0, 0))
    mk_obj('torch_gallery_railing', g.mesh('torch_gallery_railing', smooth=True), 10, 'CopperTorch')
    rev('torch_flame_base', [(0.05, 5.66), (1.0, 5.66), (0.98, 5.9), (0.8, 6.02), (0.74, 6.2), (0.05, 6.22)], 40)
    # flame: gold leaf, sculpted tongues curling to one side
    nv, nu = 90, 72
    t = np.linspace(0, 1, nv)[:, None]
    ang = np.linspace(0, 2 * pi, nu, endpoint=False)[None, :]
    Rf = np.interp(t, [0, 0.08, 0.25, 0.45, 0.7, 0.9, 1.0], [0.55, 0.92, 1.12, 0.98, 0.62, 0.26, 0.02])
    Rf = Rf * (1 + (0.20 * np.sin(3 * ang + 5.0 * t) + 0.13 * np.sin(5 * ang - 7 * t + 1.0) + 0.06 * np.sin(11 * ang + 9 * t)) * smoothstep(t, 0.0, 0.2))
    Rf = np.maximum(Rf, 0.015)
    cl = O + A * (6.1 + 3.55 * t) + (Xw * 0.55 + Yw * 0.3) * (t ** 2.2) + Xw * 0.12 * np.sin(6 * t)
    P = cl[:, None, :] + Rf[:, :, None] * (np.cos(ang)[:, :, None] * Xw + np.sin(ang)[:, :, None] * Yw)
    fl = mk_obj('torch_flame', mk_mesh('torch_flame', P.reshape(-1, 3), grid_quads(nv, nu, True), smooth=True), 10, 'GoldFlame')
    FOCUS['FOCUS_torch'] = tuple(O + A * (6.1 + 3.55 * 0.42))
    FOCUS['_flame_top'] = tuple(cl[-1])
    STAGE_TIME[10] = time.time() - t0


# ---------------------------------------------------------------- head + face (stage 11)
EYE_Z = 31.95
HEAD_YC = 0.25


def face_relief(X, zl):
    """Sculpted relief (metres, toward -Y) over the face. X = left/right, zl = height above the eye line."""
    ax = np.abs(X)
    # nose: straight Greek profile running into the brow, tip, wings, crisp underside
    tn = np.clip((0.45 - zl) / 1.35, 0, 1)
    nose = (0.20 + 0.50 * tn ** 1.1) * np.exp(-(ax / (0.165 + 0.10 * tn)) ** 2.2)
    nose *= (1 - smoothstep(zl, 0.40, 0.95)) * smoothstep(zl, -1.07, -0.93)
    nose += 0.07 * gauss(X, zl, 0, -0.84, 0.20, 0.15)
    nose += 0.25 * gauss(ax, zl, 0.31, -0.87, 0.15, 0.14) * smoothstep(zl, -1.06, -0.96)
    nose -= 0.05 * gauss(ax, zl, 0.20, -1.0, 0.09, 0.05)                 # nostrils
    # brow ridge + eye sockets
    zb = 0.40 - 0.10 * ((ax - 0.7) / 0.6) ** 2
    brow = 0.19 * np.exp(-((zl - zb) / 0.17) ** 2) * smoothstep(ax, 0.10, 0.30) * (1 - smoothstep(ax, 1.15, 1.5))
    sock = -0.24 * gauss(ax, zl, 0.72, 0.06, 0.44, 0.25) - 0.10 * gauss(ax, zl, 0.37, 0.10, 0.13, 0.22)
    # eyeball under the lids, lid margins, crease above the upper lid
    e = (ax - 0.74) / 0.44
    inside = np.clip(1 - e ** 2, 0, 1)
    ball = 0.15 * gauss(ax, zl, 0.74, 0.02, 0.34, 0.17)
    zu = 0.185 - 0.23 * e ** 2
    zlw = -0.135 + 0.13 * e ** 2
    lids = (0.050 * np.exp(-((zl - zu) / 0.034) ** 2) + 0.032 * np.exp(-((zl - zlw) / 0.030) ** 2)) * inside ** 0.5
    crease = -0.035 * np.exp(-((zl - (zu + 0.10)) / 0.035) ** 2) * inside ** 0.5
    aperture = -0.028 * smoothstep(zl, zlw, zlw + 0.04) * (1 - smoothstep(zl, zu - 0.04, zu)) * inside
    iris = 0.012 * np.exp(-(((ax - 0.74) ** 2 + (zl - 0.035) ** 2) ** 0.5 - 0.10) ** 2 / 0.012 ** 2) * inside
    # cheeks, muzzle, lips, chin
    cheek = 0.08 * gauss(ax, zl, 0.95, -0.55, 0.45, 0.5) - 0.035 * gauss(ax, zl, 0.62, -1.15, 0.16, 0.35)
    muzzle = 0.10 * gauss(X, zl, 0, -1.5, 0.75, 0.55)
    zul = -1.425 - 0.06 * (X / 0.6) ** 2 - 0.035 * np.exp(-(X / 0.11) ** 2)
    lip_u = 0.125 * np.exp(-((zl - zul) / 0.10) ** 2) * (1 - smoothstep(ax, 0.46, 0.74))
    lip_l = 0.16 * np.exp(-((zl + 1.715) / 0.115) ** 2) * (1 - smoothstep(ax, 0.34, 0.62))
    zm = -1.565 - 0.055 * (X / 0.70) ** 2
    mouth = -0.11 * np.exp(-((zl - zm) / 0.034) ** 2) * (1 - smoothstep(ax, 0.62, 0.80)) - 0.06 * gauss(ax, zl, 0.74, -1.64, 0.09, 0.09)
    phil = -0.03 * gauss(X, zl, 0, -1.2, 0.065, 0.16) + 0.014 * gauss(ax, zl, 0.11, -1.2, 0.04, 0.16)
    chin = 0.15 * gauss(X, zl, 0, -2.25, 0.50, 0.25) - 0.07 * gauss(X, zl, 0, -1.965, 0.46, 0.10)
    fore = 0.03 * gauss(X, zl, 0, 0.95, 0.9, 0.4)
    return nose + brow + sock + ball + lids + crease + aperture + iris + cheek + muzzle + lip_u + lip_l + mouth + phil + chin + fore


def build_head():
    t0 = time.time()
    zrows = np.concatenate([np.linspace(27.4, 29.19, 26), np.linspace(29.20, 29.46, 24), np.linspace(29.475, 33.4, 264),
                            33.4 + 1.26 * np.sin(np.linspace(0, pi / 2, 64))[1:]])
    zrows[-1] -= 0.003
    Zt = [27.4, 28.6, 29.20, 29.30, 29.38, 29.46, 29.75, 30.05, 30.45, 31.0, 31.95, 32.4, 33.0, 33.4]
    a_t = [1.40, 1.22, 1.22, 1.22, 1.16, 1.10, 1.17, 1.33, 1.48, 1.59, 1.63, 1.63, 1.62, 1.58]
    yf_t = [-0.80, -0.88, -0.95, -1.35, -1.80, -1.98, -2.08, -2.03, -2.07, -2.07, -2.03, -2.09, -2.04, -1.97]
    yb_t = [1.85, 1.62, 1.60, 1.70, 1.78, 1.82, 1.95, 2.10, 2.25, 2.40, 2.52, 2.52, 2.47, 2.40]
    p_t = [2.0, 2.0, 2.0, 1.8, 1.65, 1.6, 1.62, 1.7, 1.8, 1.9, 1.95, 2.0, 2.05, 2.1]
    yc_t = [0.45, 0.33, 0.25, 0.25, 0.25, 0.25, 0.25, 0.25, 0.25, 0.25, 0.25, 0.25, 0.25, 0.25]
    zc = np.minimum(zrows, 33.4)
    a = smooth_tab(zc, Zt, a_t, 0.06)
    yf = smooth_tab(zc, Zt, yf_t, 0.035)
    yb = smooth_tab(zc, Zt, yb_t, 0.06)
    p = smooth_tab(zc, Zt, p_t, 0.06)
    yc = smooth_tab(zc, Zt, yc_t, 0.06)
    q = np.sqrt(np.clip(1 - (np.maximum(zrows - 33.4, 0) / 1.26) ** 2, 0, 1))
    a = a * q
    yf = yc + (yf - yc) * q
    yb = yc + (yb - yc) * q
    AZ = np.concatenate([np.linspace(-pi, -1.25, 100, endpoint=False), np.linspace(-1.25, 1.25, 300, endpoint=False),
                         np.linspace(1.25, pi, 100, endpoint=False)])
    az = AZ[None, :]
    Z = zrows[:, None] + 0 * az
    sa, ca = np.sin(az), np.cos(az)
    b = np.where(ca > 0, (yc - yf)[:, None], (yb - yc)[:, None])
    aa = np.maximum(a, 1e-3)[:, None]
    pp = p[:, None]
    r = (np.abs(sa) ** pp / aa ** pp + np.abs(ca) ** pp / np.maximum(b, 1e-3) ** pp) ** (-1 / pp)
    # hair: wavy strands swept back from a centre parting, thick roll framing the face
    aaz = np.abs(az)
    zhl = 33.38 - 0.55 * (np.minimum(aaz, 0.85) / 0.85) ** 1.6 - 1.60 * smoothstep(aaz, 0.85, 1.30) - 1.05 * smoothstep(aaz, 1.75, 2.35)
    hm = smoothstep(Z - zhl, -0.04, 0.10)
    ph = 2 * pi * (Z + 1.5 * aaz ** 1.25) / 0.36 + 1.9 * np.sin(3.2 * (Z - 31.0) + 2.0 * aaz) + 0.5 * np.sin(7 * az + 3 * Z)
    top_fade = smoothstep(34.66 - Z, 0.0, 0.3)
    hair = (hm * (0.16 + 0.10 * pleat(ph, 0.6)) + 0.13 * np.exp(-((Z - zhl - 0.20) / 0.17) ** 2)) * top_fade
    hair -= 0.10 * hm * np.exp(-(az / 0.045) ** 2) * top_fade                # centre parting
    hair += 0.10 * gauss(aaz, Z, 1.66, 31.55, 0.16, 0.40)                # ear under the hair
    r = r + hair
    X = r * sa
    Y = yc[:, None] - r * ca
    wf = smoothstep(ca, 0.05, 0.45)
    Y = Y - face_relief(X, Z - EYE_Z) * wf * (1 - hm)
    P = np.stack([X, Y, Z], -1)
    Pw = to_world(P)
    rows = [int(np.argmin(np.abs(zrows - v))) for v in (27.4, 29.2, 31.5, 33.2, 34.1)] + [len(zrows) - 1]
    cols = [0] + [int(np.searchsorted(AZ, v)) for v in (-2.0, -0.62, 0.62, 2.0)] + [len(AZ)]
    sheets = panels_from_grid('head', Pw, True, rows, cols, jitter=0.0, cav_scale=0.028, cav_s=(2.5, 9.0), extra=np.broadcast_to(hm, Z.shape))
    for zmin, name, me in sorted(sheets, key=lambda s: (round(s[0], 1), s[1])):
        mk_obj(name, me, 11, 'Copper', tag='copper_panel')
    j0 = int(np.argmin(np.abs(AZ)))
    i0 = int(np.argmin(np.abs(zrows - (EYE_Z + 0.06))))
    FOCUS['FOCUS_face'] = tuple(Pw[i0, j0])
    # hair rolls hanging behind the ears + chignon at the back
    for sx in (-1, 1):
        for k, (dy, rr) in enumerate(((0.0, 0.44), (0.75, 0.36))):
            path = catmull([(sx * 1.42, 0.75 + dy, 31.5), (sx * 1.62, 0.95 + dy, 30.6), (sx * 1.56, 1.1 + dy, 29.7), (sx * 1.38, 1.2 + dy, 28.7), (sx * 1.3, 1.2 + dy, 28.2)], 70)
            t = np.linspace(0, 1, 70)[:, None]
            ang = np.linspace(0, 2 * pi, 28, endpoint=False)[None, :]
            R = rr * cap_profile(70, 0.08, 0.12)[:, None] * (1 + 0.20 * np.sin(3 * ang + sx * 16 * t)) * (1 + 0.10 * np.sin(2 * pi * t * 5))
            Pr = to_world(sweep(path, R, (0, 1, 0)))
            N = grid_normals(Pr, True)
            c = np.zeros(Pr.shape)
            c[..., 0] = np.clip(grid_cavity(Pr, N, True, 1.5, 0.03), 0, 1)
            mk_obj(f'hair_roll_{"R" if sx < 0 else "L"}{k}', mk_mesh('hair_roll', Pr.reshape(-1, 3), grid_quads(70, 28, True), col=c.reshape(-1, 3), smooth=True), 11, 'Copper')
    v = np.linspace(-pi / 2 + 0.03, pi / 2 - 0.03, 40)[:, None]
    u = np.linspace(0, 2 * pi, 64, endpoint=False)[None, :]
    rr = 1 + 0.08 * pleat(14 * u + 5 * v + 2 * np.sin(3 * v), 0.7)
    Pb = np.stack([1.25 * rr * np.cos(v) * np.cos(u), 2.55 + 0.85 * rr * np.cos(v) * np.sin(u), 31.25 + 1.05 * rr * np.sin(v) + 0 * u], -1)
    Pb = to_world(Pb)
    N = grid_normals(Pb, True)
    c = np.zeros(Pb.shape)
    c[..., 0] = np.clip(grid_cavity(Pb, N, True, 1.5, 0.03), 0, 1)
    mk_obj('hair_chignon', mk_mesh('hair_chignon', Pb.reshape(-1, 3), grid_quads(40, 64, True), col=c.reshape(-1, 3), smooth=True), 11, 'Copper')
    STAGE_TIME[11] = time.time() - t0


# ---------------------------------------------------------------- crown: band with 25 windows + 7 rays (stage 12)
def build_crown():
    t0 = time.time()
    tau = math.radians(22)
    e1 = np.array([1.0, 0, 0])
    e2 = np.array([0, math.sin(tau), math.cos(tau)])
    nrm = np.array([0, -math.cos(tau), math.sin(tau)])
    Ct = np.array([0, -1.10, 32.85 + ZS])
    rho0 = lambda w: 1.70 + 0.28 * np.sin(w) ** 2

    def pt(w, d, off=0.0):
        """Point on the diadem: angle w, radial distance d beyond the scalp line, offset along the band normal."""
        rr = rho0(w) + d
        tilt = 0.10 - 0.30 * d                      # the band leans back as it rises (conical)
        return Ct + rr * (math.cos(w) * e1 + math.sin(w) * e2) + (off + tilt) * nrm
    NW = 25
    w0, w1 = math.radians(-9), math.radians(189)
    pitch = (w1 - w0) / NW
    D0, D1, D2, D3 = 0.0, 0.22, 0.60, 0.80          # inner edge, window sill, window head, outer edge
    g = Geo()
    ws = np.linspace(w0, w1, NW * 4 + 1)
    for (da, db) in ((D0, D1), (D3 - 0.07, D3)):                      # lower rail, top rail
        for off, flip in ((0.0, False), (-0.12, True)):
            P = np.array([[pt(w, da, off) for w in ws], [pt(w, db, off) for w in ws]])
            g.grid(P, False, col=(0.15, 0, 0), flip=flip)
    for (d, a, b) in ((D0, 0.0, -0.12), (D3, -0.12, 0.0)):            # inner + outer edge thickness
        P = np.array([[pt(w, d, a) for w in ws], [pt(w, d, b) for w in ws]])
        g.grid(P, False, col=(0.3, 0, 0))
    lower = mk_obj('crown_band_rails', g.mesh('crown_band_rails'), 12, 'Copper', tag='copper_panel')
    # mullions + arched window heads, built per window cell
    g = Geo()
    hwid = pitch * 0.33
    for i in range(NW):
        wc = w0 + (i + 0.5) * pitch
        for off, flip in ((0.0, False), (-0.12, True)):
            for sgn in (-1, 1):                                       # half mullion each side
                wa, wb = wc + sgn * pitch / 2, wc + sgn * hwid
                P = np.array([[pt(wa, D1, off), pt(wb, D1, off)], [pt(wa, D2 - 0.12, off), pt(wb, D2 - 0.12, off)], [pt(wa, D3 - 0.07, off), pt(wa, D3 - 0.07, off)]])
                g.grid(P[:2], False, col=(0.2, 0, 0), flip=(flip != (sgn > 0)))
            arc = [(wc + hwid * math.cos(f), D2 - 0.12 + 0.12 * math.sin(f)) for f in np.linspace(0, pi, 9)]
            Pa = np.array([[pt(w, d, off) for (w, d) in arc], [pt(w, D3 - 0.07, off) for (w, d) in arc]])
            g.grid(Pa, False, col=(0.2, 0, 0), flip=not flip)
            Pc = np.array([[pt(wc + s * pitch / 2, D2 - 0.12, off), pt(wc + s * hwid, D2 - 0.12, off)] for s in (-1, 1)])
            for s_i, s in enumerate((-1, 1)):
                Pq = np.array([[pt(wc + s * pitch / 2, D2 - 0.12, off), pt(wc + s * hwid, D2 - 0.12, off)],
                               [pt(wc + s * pitch / 2, D3 - 0.07, off), pt(wc + s * hwid, D3 - 0.07, off)]])
                g.grid(Pq, False, col=(0.2, 0, 0), flip=(flip != (s > 0)))
        # reveals (window depth)
        outline = [(wc - hwid, D1), (wc + hwid, D1)] + [(wc + hwid * math.cos(f), D2 - 0.12 + 0.12 * math.sin(f)) for f in np.linspace(0, pi, 9)] + [(wc - hwid, D1)]
        Pr = np.array([[pt(w, d, 0.0) for (w, d) in outline], [pt(w, d, -0.12) for (w, d) in outline]])
        g.grid(Pr, False, col=(0.7, 0, 0))
    mk_obj('crown_band_mullions', g.mesh('crown_band_mullions'), 12, 'Copper', tag='copper_panel')
    # 25 window panes: one shared mesh, instanced with a matrix each
    pane = np.array([[-0.16, -0.24, 0], [0.16, -0.24, 0], [0.16, 0.2, 0], [-0.16, 0.2, 0]]) * np.array([1.0, 1.0, 1.0])
    pane[:, 0] *= (rho0(pi / 2) + 0.4) * hwid / 0.16 * 1.25
    pane_me = mk_mesh('crown_window', pane, [[0, 1, 2, 3]])
    for i in range(NW):
        wc = w0 + (i + 0.5) * pitch
        rad = math.cos(wc) * e1 + math.sin(wc) * e2
        tan = -math.sin(wc) * e1 + math.cos(wc) * e2
        M = mat4(np.stack([tan, rad, np.cross(tan, rad)], 1), pt(wc, 0.42, -0.10))
        mk_obj(f'crown_window_{i:02d}', pane_me, 12, 'Glass', matrix=M, tag='crown_window')
    # cap behind the band so the head does not show through the gaps
    g = Geo()
    P = np.array([[pt(w, D0 + 0.02, -0.16) for w in ws], [pt(w, D3 - 0.02, -0.16) for w in ws]])
    g.grid(P, False, flip=True, mat=0)
    P2 = np.array([[pt(w, D0 + 0.0, -0.20) for w in ws], [pt(w, D3 - 0.0, -0.20) for w in ws]])
    g.grid(P2, False, flip=True, mat=1, col=(0.2, 0, 0))
    mk_obj('crown_band_backing', g.mesh('crown_band_backing'), 12, ['DarkVoid', 'Copper'])
    # 7 rays: tapered, diamond section, one shared mesh
    L = 2.75
    ray = np.array([[-0.30, 0, 0], [0, 0, 0.12], [0.30, 0, 0], [0, 0, -0.12], [0, L, 0],
                    [-0.33, -0.5, 0], [0, -0.5, 0.13], [0.33, -0.5, 0], [0, -0.5, -0.13]])
    rq = [[5, 6, 1, 0], [6, 7, 2, 1], [7, 8, 3, 2], [8, 5, 0, 3]]
    rt = [[0, 1, 4], [1, 2, 4], [2, 3, 4], [3, 0, 4]]
    ray_me = mk_mesh('crown_ray', ray, rq, rt, col=np.tile([[0.1, 0, 0]], (9, 1)))
    for k in range(7):
        w = math.radians(90 + (k - 3) * 27.0)
        rad = math.cos(w) * e1 + math.sin(w) * e2
        tan = -math.sin(w) * e1 + math.cos(w) * e2
        M = mat4(np.stack([tan, rad, np.cross(tan, rad)], 1), pt(w, 0.52, -0.22))
        mk_obj(f'crown_ray_{k}', ray_me, 12, 'Copper', matrix=M, tag='copper_panel')
    FOCUS['FOCUS_crown'] = tuple(pt(pi / 2, 0.40, 0.0))
    STAGE_TIME[12] = time.time() - t0


# ============================================================ STAGE 13: environment
def gn_scatter(name, proto, smin, smax):
    ng = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    ng.interface.new_socket(name='Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    n_in = ng.nodes.new('NodeGroupInput')
    n_out = ng.nodes.new('NodeGroupOutput')
    oi = ng.nodes.new('GeometryNodeObjectInfo')
    oi.inputs['Object'].default_value = proto
    oi.inputs['As Instance'].default_value = True
    iop = ng.nodes.new('GeometryNodeInstanceOnPoints')
    rv = ng.nodes.new('FunctionNodeRandomValue')
    rv.data_type = 'FLOAT_VECTOR'
    rs = ng.nodes.new('FunctionNodeRandomValue')
    rs.data_type = 'FLOAT'

    def sock(node, name, typ, val=None, out=False):
        for i in (node.outputs if out else node.inputs):
            if i.name == name and i.type == typ and i.enabled:
                if val is not None:
                    i.default_value = val
                return i
        raise KeyError(name)
    sock(rv, 'Min', 'VECTOR', (0, 0, 0))
    sock(rv, 'Max', 'VECTOR', (0, 0, 6.283))
    sock(rs, 'Min', 'VALUE', smin)
    sock(rs, 'Max', 'VALUE', smax)
    ng.links.new(n_in.outputs[0], iop.inputs['Points'])
    ng.links.new(oi.outputs['Geometry'], iop.inputs['Instance'])
    ng.links.new(sock(rv, 'Value', 'VECTOR', out=True), iop.inputs['Rotation'])
    ng.links.new(sock(rs, 'Value', 'VALUE', out=True), iop.inputs['Scale'])
    ng.links.new(iop.outputs[0], n_out.inputs[0])
    return ng


def scatter_obj(name, pts, proto, ng, mats):
    """One object = one cluster: a point mesh whose points instance the prototype (GN Instance on Points)."""
    me = mk_mesh(name, np.asarray(pts, float))
    ob = mk_obj(name, me, 13, mats)
    md = ob.modifiers.new('scatter', 'NODES')
    md.node_group = ng
    return ob


def stage13():
    Zg = GROUND
    n = 176
    out = island_outline(n, 9.5)
    for k, (i0, i1) in enumerate(((0, n // 2), (n // 2, n))):            # lawns
        idx = np.arange(i0, i1 + 1) % n
        V = np.vstack([loop3(out[idx], Zg + 0.05), [[IS_C[0], IS_C[1], Zg + 0.05]]])
        m = len(idx)
        g = Geo()
        g.add(V, T=[[i, i + 1, m] for i in range(m - 1)])
        mk_obj(f'lawn_{k}', g.mesh(f'lawn_{k}'), 13, 'Lawn')
    # paths: ring walk round the fort, mall + plaza behind, front approach
    def flat(name, pts, mat='Paving', z=0.11):
        g = Geo()
        pts = np.asarray(pts, float)
        g.add(loop3(pts, Zg + z), [[0, 1, 2, 3]])
        return mk_obj(name, g.mesh(name), 13, mat)
    for k in range(2):
        t = np.linspace(k * pi, (k + 1) * pi, 40)
        P = np.stack([np.stack([r * np.cos(t), r * np.sin(t), np.full_like(t, Zg + 0.10)], 1) for r in (57.0, 61.5)])
        g = Geo()
        g.grid(P, False, flip=True)
        mk_obj(f'path_ring_{k}', g.mesh(f'path_ring_{k}'), 13, 'Paving')
    flat('path_mall', [(-5, 61), (5, 61), (5, 150), (-5, 150)])
    flat('path_plaza', [(-34, 150), (34, 150), (30, 196), (-30, 196)], z=0.12)
    flat('path_front', [(-3, -70), (3, -70), (3, -61), (-3, -61)])
    flat('path_dock', [(-80, 142), (-34, 152), (-34, 160), (-80, 150)])
    # buildings at the back of the island
    for k, (c, s) in enumerate([((-48, 172, Zg + 3), (26, 14, 6)), ((44, 176, Zg + 2.5), (22, 16, 5)), ((0, 208, Zg + 2), (18, 9, 4))]):
        g = Geo()
        v, q = box_vq(c, s)
        g.add(v, q, mat=0)
        v, q = box_vq((c[0], c[1], c[2] + s[2] / 2 + 0.25), (s[0] + 1.5, s[1] + 1.5, 0.5))
        g.add(v, q, mat=1)
        mk_obj(f'building_{k}', g.mesh(f'building_{k}'), 13, ['White', 'RoofGreen'])
    # flagpole + flag
    g = Geo()
    g.add(*beam_vq((0, 132, Zg), (0, 132, Zg + 24), 0.3), mat=0)
    fu = np.linspace(0, 7.5, 16)[None, :]
    fv = np.linspace(0, 4.2, 14)[:, None]
    Pf = np.stack([0.15 + fu + 0 * fv, 132 + 0.35 * np.sin(fu * 1.3 + fv * 0.4) * (fu / 7.5), Zg + 19.6 + fv + 0 * fu], -1)
    Q = grid_quads(14, 16, False)
    ii = (np.arange(len(Q)) // 15)
    jj = (np.arange(len(Q)) % 15)
    mi = np.where((ii >= 6) & (jj < 6), 2, np.where((ii % 2) == 0, 1, 0))
    for mval in (0, 1, 2):
        g.add(Pf.reshape(-1, 3), Q[mi == mval], mat=mval)
    mk_obj('flagpole', g.mesh('flagpole'), 13, ['White', 'FlagRed', 'FlagBlue'])
    # pier + ferries
    g = Geo()
    v, q = box_vq((-110, 146, 1.7), (62, 9, 0.5))
    g.add(v, q)
    for x in np.arange(-138, -80, 7.0):
        for y in (142.3, 149.7):
            g.add(*beam_vq((x, y, -6), (x, y, 2.4), 0.5))
    v, q = box_vq((-112, 146, 5.4), (30, 8, 0.4))
    g.add(v, q, mat=1)
    for x in (-126, -112, -98):
        g.add(*beam_vq((x, 142.5, 1.9), (x, 142.5, 5.3), 0.3))
        g.add(*beam_vq((x, 149.5, 1.9), (x, 149.5, 5.3), 0.3))
    mk_obj('pier', g.mesh('pier'), 13, ['Wood', 'RoofGreen'])

    def ferry(name, pos, heading):
        g = Geo()
        xs = np.linspace(-23, 23, 24)
        hw = 5.2 * (1 - np.abs(xs / 23) ** 3.2) ** 0.6 + 0.05
        prof = [(0.55, -1.2), (1.0, 1.6), (1.0, 2.0)]
        P = np.stack([np.concatenate([np.stack([xs, hw * f, np.full_like(xs, z)], 1), np.stack([xs[::-1], -hw[::-1] * f, np.full_like(xs, z)], 1)]) for f, z in prof])
        g.grid(P, True, mat=1, flip=True)
        g.add(np.vstack([P[-1], [[0, 0, 2.0]]]), T=[[i, (i + 1) % 48, 48] for i in range(48)], mat=0)
        for (c, s, m) in [((-1, 0, 3.4), (34, 8.6, 2.8), 0), ((-1, 0, 6.0), (27, 7.6, 2.4), 0), ((-1, 0, 4.0), (34.2, 8.7, 0.9), 2),
                          ((-1, 0, 6.6), (27.2, 7.7, 0.8), 2), ((5, 0, 8.3), (7, 5, 2.2), 0), ((-6, 0, 8.4), (2.0, 2.0, 3.4), 1), ((-1, 0, 7.3), (29, 8.4, 0.2), 0)]:
            v, q = box_vq(c, s)
            g.add(v, q, mat=m)
        g.xform(mat4(rotz(heading), pos))
        return mk_obj(name, g.mesh(name), 13, ['White', 'BoatDark', 'Glass'])
    ferry('ferry_docked', (-112, 135.5, 0), 0.0)
    ferry('ferry_harbour', (250, 60, 0), 1.9)

    # trees: one prototype tree, clusters are GN instances of it
    g = Geo()
    tube_geo(g, [(0, 0, 0), (0.1, 0, 3), (0, 0.1, 6.5)], [0.42, 0.3, 0.2], 8, caps=(0, 0), mat=0)
    for (c, r) in [((0, 0, 9.5), (4.2, 4.0, 3.6)), ((2.2, 1.0, 7.6), (2.8, 2.6, 2.2)), ((-2.0, -1.2, 7.9), (3.0, 2.7, 2.3)),
                   ((0.5, -2.0, 11.2), (2.6, 2.6, 2.3)), ((-0.8, 2.1, 10.6), (2.7, 2.5, 2.2))]:
        P = ellipsoid_P((0, 0, 0), (1, 1, 1), 12, 8)
        P = P * (1 + 0.16 * np.sin(5 * P[..., :1] + 3 * P[..., 1:2]) * np.cos(4 * P[..., 2:3])) * np.array(r) + np.array(c)
        g.grid(P, True, mat=1)
    tree_me = g.mesh('tree_proto', smooth=True)
    cand = np.stack([rng.uniform(-95, 95, 4000), rng.uniform(-80, 225, 4000)], 1)
    ok = inside_island(cand[:, 0], cand[:, 1], 15.0) & (np.hypot(cand[:, 0], cand[:, 1]) > 68) & (cand[:, 1] > -12)
    ok &= ~((np.abs(cand[:, 0]) < 9) & (cand[:, 1] > 55) & (cand[:, 1] < 152))
    ok &= ~((np.abs(cand[:, 0]) < 38) & (cand[:, 1] > 145))
    ok &= ~((cand[:, 0] < -30) & (cand[:, 1] > 138) & (cand[:, 1] < 165))
    cand = cand[ok]
    pts = []
    for p in cand:                                                     # poisson-ish thinning
        if all(np.hypot(*(p - q)) > 8.5 for q in pts):
            pts.append(p)
        if len(pts) >= 121:
            break
    pts = np.array(pts)
    proto = mk_obj('tree_00', tree_me, 13, ['Bark', 'Leaves'], matrix=mat4(None, (pts[0, 0], pts[0, 1], Zg)))
    rest = pts[1:]
    rest = rest[np.argsort(np.arctan2(rest[:, 1] - 72, rest[:, 0]))]
    try:
        ng = gn_scatter('GN_trees', proto, 0.75, 1.35)
        for k in range(8):
            sub = rest[k * 15:(k + 1) * 15]
            scatter_obj(f'tree_cluster_{k:02d}', loop3(sub, Zg), proto, ng, None)
    except Exception as e:
        print('[build] GN scatter failed, falling back to linked duplicates:', e)
        for k, p in enumerate(rest):
            mk_obj(f'tree_{k + 1:03d}', tree_me, 13, None, matrix=mat4(rotz(k * 1.7) * rng.uniform(0.8, 1.3), (p[0], p[1], Zg)))
    # tiny figures for scale (1.75 m)
    g = Geo()
    tube_geo(g, [(0, 0, 0.05), (0, 0, 0.8), (0, 0, 1.45)], [0.14, 0.2, 0.17], 6, caps=(0.1, 0.2))
    g.grid(ellipsoid_P((0, 0, 1.62), (0.11, 0.11, 0.13), 6, 5), True)
    fig_me = g.mesh('figure_proto', smooth=True)
    groups = []
    t = rng.uniform(0, 2 * pi, 26)
    prom = island_outline(360, 5.0)
    groups.append(('promenade_front', [(*prom[int(a / (2 * pi) * 360) % 360] + rng.uniform(-2.5, 2.5, 2), Zg + 0.1) for a in t[:9]]))
    groups.append(('promenade_side', [(*prom[int(a / (2 * pi) * 360) % 360] + rng.uniform(-2.5, 2.5, 2), Zg + 0.1) for a in t[9:18]]))
    groups.append(('promenade_back', [(*prom[int(a / (2 * pi) * 360) % 360] + rng.uniform(-2.5, 2.5, 2), Zg + 0.1) for a in t[18:]]))
    groups.append(('fort_terreplein', [(r * math.cos(a), r * math.sin(a), FORT_TOP + 0.02) for r, a in zip(rng.uniform(27, 34, 9), rng.uniform(0, 2 * pi, 9))]))
    groups.append(('terrace', [(x, -rng.uniform(18.5, 22.5), 14.52) for x in rng.uniform(-20, 20, 7)]))
    groups.append(('pedestal_balcony', [(x, -7.1, PED0 + 23.52) for x in rng.uniform(-6.5, 6.5, 5)] + [(7.1, y, PED0 + 23.52) for y in rng.uniform(-6, 6, 3)]))
    groups.append(('mall', [(rng.uniform(-4, 4), y, Zg + 0.12) for y in rng.uniform(64, 148, 8)]))
    groups.append(('plaza', [(rng.uniform(-26, 26), rng.uniform(152, 190), Zg + 0.13) for _ in range(9)]))
    p0 = groups[0][1][0]
    fproto = mk_obj('figure_00', fig_me, 13, 'Figure', matrix=mat4(None, p0))
    nfig = 1
    try:
        ngf = gn_scatter('GN_figures', fproto, 0.92, 1.1)
        for gi, (nm, pl) in enumerate(groups):
            pl = pl[1:] if gi == 0 else pl
            scatter_obj(f'figures_{nm}', np.array(pl, float), fproto, ngf, None)
            nfig += len(pl)
    except Exception as e:
        print('[build] GN figure scatter failed:', e)
    INFO['figures'] = nfig
    INFO['trees'] = len(pts)
    # distant low-poly skyline silhouettes + shores
    def city(name, x0, x1, y0, y1, nb, hmin, hmax, mat, towers=()):
        g = Geo()
        for i in range(nb):
            x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
            w, d = rng.uniform(35, 85), rng.uniform(35, 85)
            h = hmin + (hmax - hmin) * rng.uniform(0, 1) ** 2.2
            v, q = box_vq((x, y, h / 2), (w, d, h))
            g.add(v, q)
            if rng.uniform() < 0.3:
                v, q = box_vq((x, y, h + h * 0.08), (w * 0.5, d * 0.5, h * 0.16))
                g.add(v, q)
        for (x, y, w, h) in towers:
            v, q = box_vq((x, y, h / 2), (w, w, h))
            g.add(v, q)
            g.add(np.array([[x - w / 2, y - w / 2, h], [x + w / 2, y - w / 2, h], [x + w / 2, y + w / 2, h], [x - w / 2, y + w / 2, h], [x, y, h * 1.22]]),
                  T=[[0, 1, 4], [1, 2, 4], [2, 3, 4], [3, 0, 4]])
        return mk_obj(name, g.mesh(name), 13, mat)
    city('skyline_manhattan', 2300, 3500, 500, 2600, 110, 50, 300, 'Skyline', towers=[(2550, 1050, 70, 440), (2900, 1900, 60, 330), (2700, 1500, 55, 300)])
    city('skyline_jersey_city', -1500, 900, 2700, 3500, 60, 25, 190, 'Skyline', towers=[(-450, 2900, 55, 230)])
    city('skyline_brooklyn', 2600, 5200, -3200, -400, 70, 15, 110, 'SkylineFar')
    city('skyline_jersey_far', -4200, -1200, 900, 3800, 60, 12, 70, 'SkylineFar')
    g = Geo()
    for (c, s) in [((-600, 2900, 0.8), (5200, 3800, 1.6)), ((-2700, 300, 0.8), (1700, 3400, 1.6)), ((3600, 1700, 0.8), (3000, 4200, 1.6)),
                   ((4200, -2400, 0.8), (4200, 3600, 1.6)), ((1750, -700, 0.8), (500, 800, 1.6)), ((-220, 880, 0.8), (330, 240, 1.6))]:
        v, q = box_vq(c, s)
        g.add(v, q)
    mk_obj('shores', g.mesh('shores'), 13, 'Shore')


# ============================================================ STAGE 14: world, light, cameras, focus empties
SUN_AZ, SUN_EL = -62.0, 20.0          # azimuth as in the camera rig: 0 = in front of her (-Y), negative = her right (image left)


def dir_from(az, el):
    a, e = math.radians(az), math.radians(el)
    return Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))


def make_world():
    w = bpy.data.worlds.new('HarbourSky')
    scene.world = w
    try:
        w.use_nodes = True
    except Exception:
        pass
    nt = w.node_tree
    nt.nodes.clear()
    tc = _n(nt, 'ShaderNodeTexCoord')
    nrm = _n(nt, 'ShaderNodeVectorMath', operation='NORMALIZE')
    nt.links.new(tc.outputs['Generated'], nrm.inputs[0])
    sep = _n(nt, 'ShaderNodeSeparateXYZ')
    nt.links.new(nrm.outputs[0], sep.inputs[0])
    up = _math(nt, 'MAXIMUM', sep.outputs[2], 0.0)

    def ramp(cols):
        r = _n(nt, 'ShaderNodeValToRGB')
        cr = r.color_ramp
        cr.elements[0].position, cr.elements[0].color = cols[0][0], (*cols[0][1], 1)
        cr.elements[1].position, cr.elements[1].color = cols[1][0], (*cols[1][1], 1)
        for p, c in cols[2:]:
            e = cr.elements.new(p)
            e.color = (*c, 1)
        nt.links.new(up, r.inputs[0])
        return r.outputs[0]
    day = ramp([(0.0, (0.95, 0.58, 0.30)), (0.07, (0.78, 0.60, 0.46)), (0.24, (0.34, 0.45, 0.66)), (1.0, (0.08, 0.19, 0.46))])
    dusk = ramp([(0.0, (0.95, 0.33, 0.10)), (0.08, (0.62, 0.26, 0.22)), (0.25, (0.16, 0.14, 0.30)), (1.0, (0.015, 0.025, 0.09))])
    dv = _n(nt, 'ShaderNodeValue', label='DUSK')
    dv.outputs[0].default_value = 0.0
    sky = _mix(nt, dv.outputs[0], day, dusk)
    # warm glow toward the sun
    sd = dir_from(SUN_AZ, SUN_EL)
    dot = _n(nt, 'ShaderNodeVectorMath', operation='DOT_PRODUCT')
    nt.links.new(nrm.outputs[0], dot.inputs[0])
    dot.inputs[1].default_value = (sd.x, sd.y, sd.z)
    glow = _math(nt, 'POWER', _math(nt, 'MAXIMUM', dot.outputs['Value'], 0.0), 5.0)
    sky = _mix(nt, _math(nt, 'MULTIPLY', glow, 0.55), sky, (1.0, 0.72, 0.42))
    # soft clouds
    mp = _n(nt, 'ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (1.0, 1.0, 4.5)
    nt.links.new(nrm.outputs[0], mp.inputs['Vector'])
    cn = _noise(nt, mp.outputs[0], 2.3, 7.0, 0.58)
    cm = _math(nt, 'MULTIPLY', smooth_node(nt, cn, 0.50, 0.72), smooth_node(nt, sep.outputs[2], 0.015, 0.22))
    cloud_col = _mix(nt, dv.outputs[0], (1.0, 0.78, 0.58), (0.75, 0.30, 0.22))
    sky = _mix(nt, _math(nt, 'MULTIPLY', cm, 0.8), sky, cloud_col)
    bg = _n(nt, 'ShaderNodeBackground')
    bg.inputs['Strength'].default_value = 0.62
    nt.links.new(sky, bg.inputs['Color'])
    out = _n(nt, 'ShaderNodeOutputWorld')
    nt.links.new(bg.outputs[0], out.inputs['Surface'])
    return dv, bg


def smooth_node(nt, v, a, b):
    mr = _n(nt, 'ShaderNodeMapRange')
    mr.interpolation_type = 'SMOOTHSTEP'
    mr.inputs['From Min'].default_value = a
    mr.inputs['From Max'].default_value = b
    nt.links.new(v, mr.inputs['Value'])
    return mr.outputs[0]


def add_cam(name, pos, target, lens, order_stage=14):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.sensor_fit = 'VERTICAL'
    cd.sensor_height = 24
    cd.clip_start = 0.5
    cd.clip_end = 30000
    ob = bpy.data.objects.new(name, cd)
    COLL[14].objects.link(ob)
    ob['stage'] = 14
    ob['order'] = ORDER[14]
    ORDER[14] += 1
    ob.location = pos
    d = Vector(target) - Vector(pos)
    ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    return ob


def orbit_pos(target, az, el, dist):
    return Vector(target) + dir_from(az, el) * dist


def stage14():
    sd = bpy.data.lights.new('SUN', 'SUN')
    sd.energy = 7.0
    sd.color = (1.0, 0.71, 0.44)
    sd.angle = math.radians(2.5)
    for k, v in (('use_shadow_jitter', True), ('shadow_jitter_overblur', 12.0), ('shadow_filter_radius', 1.5), ('shadow_maximum_resolution', 0.02)):
        try:
            setattr(sd, k, v)
        except Exception as e:
            print('[build] sun', k, e)
    sun = bpy.data.objects.new('SUN', sd)
    COLL[14].objects.link(sun)
    sun['stage'], sun['order'] = 14, 0
    sun.rotation_euler = dir_from(SUN_AZ, SUN_EL).to_track_quat('Z', 'Y').to_euler()
    sun.location = (-200, -200, 200)
    ORDER[14] = 1
    ft = Vector(FOCUS['FOCUS_torch'])
    td = bpy.data.lights.new('TORCH_LIGHT', 'POINT')
    td.energy = 220
    td.color = (1.0, 0.55, 0.2)
    td.shadow_soft_size = 1.2
    td.use_shadow = False
    tl = bpy.data.objects.new('TORCH_LIGHT', td)
    COLL[14].objects.link(tl)
    tl['stage'], tl['order'] = 14, 1
    tl.location = ft + Vector((0, -0.2, -0.4))
    ORDER[14] = 2
    for o in scene.objects:                                           # huge far objects stay out of the sun's shadow maps
        if o.name in ('water', 'seabed', 'shores') or o.name.startswith('skyline'):
            o.visible_shadow = False
    for nm in ('FOCUS_face', 'FOCUS_torch', 'FOCUS_tablet', 'FOCUS_crown', 'FOCUS_feet'):
        e = bpy.data.objects.new(nm, None)
        e.empty_display_type = 'PLAIN_AXES'
        e.empty_display_size = 0.5
        e.location = FOCUS[nm]
        COLL[14].objects.link(e)
        e['stage'], e['order'] = 14, ORDER[14]
        ORDER[14] += 1
    face = Vector(FOCUS['FOCUS_face'])
    crown = Vector(FOCUS['FOCUS_crown'])
    cams = {}
    cams['hero'] = add_cam('CAM_hero', orbit_pos((0, 0, 52), -30, -15.0, 165), (0.3, 0, 64.0), 56)
    cams['face'] = add_cam('CAM_closeup_face', orbit_pos((face + crown) / 2 + Vector((0, 0, -0.6)), -22, -9, 33), (face + crown) / 2 + Vector((-0.2, 0, -0.75)), 72)
    cams['aerial'] = add_cam('CAM_aerial', orbit_pos((0, 30, 20), -40, 25, 400), (0, 60, 48), 34)
    cams['stages'] = add_cam('CAM_stages', orbit_pos((0, 0, 50), -36, 7, 250), (0, 0, 50), 60)
    scene.camera = cams['hero']
    return sun, tl, cams


def setup_render():
    r = scene.render
    r.engine = 'BLENDER_EEVEE'
    r.resolution_x, r.resolution_y, r.resolution_percentage = 1080, 1350, 100
    try:
        r.image_settings.media_type = 'IMAGE'
    except Exception:
        pass
    r.image_settings.file_format = 'PNG'
    ee = scene.eevee
    for k, v in (('taa_render_samples', 16 if QUICK else 64), ('use_shadows', True), ('shadow_ray_count', 2), ('shadow_step_count', 6),
                 ('use_raytracing', False), ('shadow_pool_size', '1024'), ('shadow_resolution_scale', 1.0)):
        try:
            setattr(ee, k, v)
        except Exception as e:
            print('[build] eevee', k, e)
    for k, v in (('view_transform', 'AgX'), ('look', 'AgX - Medium High Contrast'), ('exposure', 0.0)):
        try:
            setattr(scene.view_settings, k, v)
        except Exception as e:
            print('[build] view', k, e)


def render_to(path, cam, res=(1080, 1350)):
    t0 = time.time()
    scene.camera = cam
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print(f'[build] rendered {os.path.basename(path)} in {time.time() - t0:.1f}s')


def set_dusk(on, sun, tl, dusk_val, bg):
    glow = MAT['GoldFlame'].node_tree.nodes['TORCH_GLOW'].inputs['Strength']
    if on:
        sun.data.energy, sun.data.color = 1.1, (1.0, 0.42, 0.22)
        sun.rotation_euler = dir_from(SUN_AZ - 8, 5.0).to_track_quat('Z', 'Y').to_euler()
        dusk_val.outputs[0].default_value = 1.0
        bg.inputs['Strength'].default_value = 0.55
        glow.default_value = 1.9
        tl.data.energy = 16000
    else:
        sun.data.energy, sun.data.color = 7.0, (1.0, 0.71, 0.44)
        sun.rotation_euler = dir_from(SUN_AZ, SUN_EL).to_track_quat('Z', 'Y').to_euler()
        dusk_val.outputs[0].default_value = 0.0
        bg.inputs['Strength'].default_value = 0.62
        glow.default_value = 0.35
        tl.data.energy = 220


def stages_grid(cam, path):
    """2 x 3 contact sheet of six cumulative build stages."""
    steps = [2, 4, 5, 7, 10, 14]
    tiles = []
    objs = [o for o in scene.objects if 'stage' in o.keys() and o.type not in ('CAMERA', 'LIGHT', 'EMPTY')]
    tw, th = 540, 450
    for k, smax in enumerate(steps):
        for o in objs:
            o.hide_render = int(o['stage']) > max(smax, 1) and not (int(o['stage']) == 14)
        p = os.path.join(HERE, f'_stage_tile_{k}.png')
        render_to(p, cam, (tw, th))
        img = bpy.data.images.load(p)
        px = np.array(img.pixels[:], dtype=np.float32).reshape(th, tw, 4)
        tiles.append(px)
        bpy.data.images.remove(img)
        os.remove(p)
    for o in objs:
        o.hide_render = False
    rows = [np.concatenate(tiles[i * 2:i * 2 + 2], axis=1) for i in range(3)]
    sheet = np.concatenate(rows[::-1], axis=0)          # image rows are bottom-up
    sheet[th - 2:th + 2, :, :3] = 0.9
    sheet[2 * th - 2:2 * th + 2, :, :3] = 0.9
    sheet[:, tw - 2:tw + 2, :3] = 0.9
    out = bpy.data.images.new('stages_grid', tw * 2, th * 3, alpha=False)
    out.pixels.foreach_set(sheet.ravel())
    out.filepath_raw = path
    out.file_format = 'PNG'
    out.save()
    bpy.data.images.remove(out)


def write_stats(render_times):
    loc = sum(1 for _ in open(os.path.join(HERE, 'build.py'), encoding='utf-8'))
    objs = list(scene.objects)
    reveal = [o for o in objs if 'stage' in o.keys() and o.type not in ('CAMERA', 'LIGHT', 'LIGHT_PROBE')]
    polys = sum(len(o.data.polygons) for o in objs if o.type == 'MESH')
    uniq = sum(len(m.polygons) for m in bpy.data.meshes if m.users > 0)
    deps = bpy.context.evaluated_depsgraph_get()
    inst_polys = 0
    for inst in deps.object_instances:
        ob = inst.object
        if ob.type == 'MESH' and ob.data is not None:
            inst_polys += len(ob.data.polygons)
    panels = sum(1 for o in objs if o.get('copper_panel'))
    windows = sum(1 for o in objs if o.get('crown_window'))
    per_stage = {k: sum(1 for o in reveal if int(o['stage']) == k) for k in STAGES}
    lines = ['# Statue of Liberty - build stats', '',
             f'- Lines of code (`build.py`): **{loc}**',
             f'- Objects in scene: **{len(objs)}**',
             f'- Revealable pieces (objects with `stage`/`order`, no cameras/lights): **{len(reveal)}**',
             f'- Polygons: **{polys:,}** summed over objects ({uniq:,} in unique meshes, {inst_polys:,} rendered incl. instances)',
             f'- Copper sheets (skin panels + plinth, tablet, rays, crown band): **{panels}**',
             f'- Crown windows: **{windows}**, crown rays: **7**',
             f'- Trees: {INFO.get("trees", 0)} (1 prototype, GN-instanced clusters), scale figures: {INFO.get("figures", 0)} (GN-instanced)',
             f'- Statue: base z = {ZS:.1f} m, torch tip z = {FOCUS["_flame_top"][2]:.1f} m (ground at z = {GROUND:.1f} m)', '',
             '## Build time per stage', '', '| stage | pieces | seconds |', '|---|---|---|']
    for k, nm in STAGES.items():
        lines.append(f'| `{nm}` | {per_stage[k]} | {STAGE_TIME.get(k, 0):.2f} |')
    lines += ['', f'- Geometry + materials build: **{sum(STAGE_TIME.values()):.1f} s**']
    if render_times:
        lines.append('- Renders (EEVEE, 1080x1350): ' + ', '.join(f'{k} {v:.0f}s' for k, v in render_times.items()))
    lines.append(f'- `build.py` total run time: **{time.time() - T_BUILD0:.0f} s**')
    if T0_WORK:
        el = time.time() - T0_WORK
        lines.append(f'- Total wall-clock time of the work so far (start to this stats file, cinematic render excluded): **{el / 60:.0f} min**')
    lines += ['', '## FOCUS empties', '']
    for k, v in FOCUS.items():
        if not k.startswith('_'):
            lines.append(f'- `{k}`: ({v[0]:.2f}, {v[1]:.2f}, {v[2]:.2f})')
    with open(os.path.join(HERE, 'stats.md'), 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(lines) + '\n')
    print('\n'.join(lines))


def timed(k, fn, *a):
    t0 = time.time()
    r = fn(*a)
    STAGE_TIME[k] = STAGE_TIME.get(k, 0) + time.time() - t0
    return r


def main():
    timed(14, make_materials)
    dusk_val, bg = timed(14, make_world)
    timed(1, stage1)
    timed(2, stage2)
    timed(3, stage3)
    timed(4, stage4)
    t0 = time.time()
    F = robe_fields()
    t_fields = time.time() - t0
    timed(5, stage5, F['base'], F['zr'], F['TH'])
    build_figure_lower(F)
    STAGE_TIME[7] += t_fields
    build_left_arm()
    build_right_arm()
    build_head()
    build_crown()
    timed(13, stage13)
    sun, tl, cams = timed(14, stage14)
    setup_render()
    for k in sorted(STAGE_TIME):
        print(f'[build] stage {k:2d} {STAGES[k]:24s} {STAGE_TIME[k]:.2f}s  pieces={ORDER[k]}')
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, 'liberty.blend'))
    print(f'[build] saved liberty.blend  ({time.time() - T_BUILD0:.1f}s)')
    rt = {}
    if not NO_RENDER:
        for nm, cam in (('hero_golden', cams['hero']), ('closeup_face', cams['face']), ('aerial', cams['aerial'])):
            t0 = time.time()
            render_to(os.path.join(HERE, nm + '.png'), cam)
            rt[nm] = time.time() - t0
        t0 = time.time()
        set_dusk(True, sun, tl, dusk_val, bg)
        render_to(os.path.join(HERE, 'hero_dusk.png'), cams['hero'])
        set_dusk(False, sun, tl, dusk_val, bg)
        rt['hero_dusk'] = time.time() - t0
        t0 = time.time()
        stages_grid(cams['stages'], os.path.join(HERE, 'stages_grid.png'))
        rt['stages_grid'] = time.time() - t0
        scene.camera = cams['hero']
        scene.render.resolution_x, scene.render.resolution_y = 1080, 1350
        scene.render.filepath = '//render'
    write_stats(rt)


main()
