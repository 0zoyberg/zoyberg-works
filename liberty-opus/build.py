"""Statue of Liberty on Liberty Island - fully procedural build for Blender 5.3 (headless).

    blender -b -P build.py                      # build + save liberty.blend
    blender -b -P build.py -- --render all      # build, save, render the stills
    blender -b -P build.py -- --parts head --test out.png   # quick partial test

1 unit = 1 m, Z up, statue axis at x=y=0, statue faces -Y, water at z=0.
Everything is generated here: no external assets, no image textures, no fonts.
"""
import bpy, bmesh, math, time, sys, os, json, argparse
import numpy as np
from mathutils import Vector, Matrix, Euler
from mathutils.bvhtree import BVHTree

T_START = time.time()
HERE = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument('--render', default='')        # comma list: hero_golden,hero_dusk,closeup_face,aerial,stages_grid or 'all'
ap.add_argument('--parts', default='all')
ap.add_argument('--test', default='')          # quick test renders: comma list of views -> scratch pngs
ap.add_argument('--testdir', default=os.path.join(HERE, '_test'))
ap.add_argument('--samples', type=int, default=64)
ap.add_argument('--res', type=float, default=1.0)
ap.add_argument('--nosave', action='store_true')
ARGS = ap.parse_args(argv)
PARTS = set(ARGS.parts.split(','))


def want(p):
    return 'all' in PARTS or p in PARTS


# ------------------------------------------------------------------ global layout (metres)
GROUND = 2.5          # island lawn level above water
FORT_TOP = 12.0       # top of Fort Wood walls / terrace
FOUND_TOP = 22.5      # top of the concrete foundation = pedestal base (20 m above ground)
PED_H = 27.1          # Hunt's pedestal
Z0 = FOUND_TOP + PED_H  # statue base (49.6) ; torch tip at Z0+46 = 95.6 (93.1 above ground)
HEAD_C = Vector((0.0, -0.45, Z0 + 32.7))   # head origin: head axis at eye level

STAGES = ['', '01_harbour_island', '02_fort_wood', '03_pedestal_core', '04_pedestal_details',
          '05_iron_armature', '06_copper_feet_chain', '07_copper_robe', '08_left_arm_tablet',
          '09_right_arm', '10_torch_flame', '11_head_face', '12_crown_rays', '13_environment',
          '14_materials_light']
STAGE_TIME = {}
ORDER = {}
COLL = {}
STATS = {'copper_panels': 0, 'crown_windows': 0}
rng = np.random.default_rng(1886)


def log(*a):
    print('[liberty %6.1fs]' % (time.time() - T_START), *a, flush=True)


# ------------------------------------------------------------------ scene setup
def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    for i, n in enumerate(STAGES):
        if not n:
            continue
        c = bpy.data.collections.new(n)
        sc.collection.children.link(c)
        COLL[i] = c
        ORDER[i] = 0


def add_obj(name, data, stage, mat=None, order=None, coll=None):
    ob = bpy.data.objects.new(name, data)
    (coll or COLL[stage]).objects.link(ob)
    ob['stage'] = stage
    if order is None:
        ORDER[stage] += 1
        order = ORDER[stage]
    ob['order'] = int(order)
    if mat is not None and data is not None and hasattr(data, 'materials'):
        if len(data.materials) == 0:
            data.materials.append(mat)
    return ob


def linked_dup(src, name, stage, loc=None, rot=None, scale=None, order=None):
    ob = add_obj(name, src.data, stage, order=order)
    ob.location = loc if loc is not None else src.location
    if rot is not None:
        ob.rotation_euler = rot
    if scale is not None:
        ob.scale = scale
    return ob


# ------------------------------------------------------------------ mesh helpers
def np_mesh(name, V, F, smooth=False, normals=None):
    """V (n,3) float, F (m,k) int uniform polygons or list of lists."""
    me = bpy.data.meshes.new(name)
    V = np.asarray(V, np.float32)
    if isinstance(F, np.ndarray) and F.ndim == 2:
        k = F.shape[1]
        nf = len(F)
        me.vertices.add(len(V))
        me.vertices.foreach_set('co', V.ravel())
        me.loops.add(nf * k)
        me.loops.foreach_set('vertex_index', F.astype(np.int32).ravel())
        me.polygons.add(nf)
        me.polygons.foreach_set('loop_start', np.arange(0, nf * k, k, dtype=np.int32))
        me.update(calc_edges=True)
    else:
        me.from_pydata(V.tolist(), [], [list(map(int, f)) for f in F])
        me.update()
    if smooth:
        me.shade_smooth()
    if normals is not None:
        me.normals_split_custom_set_from_vertices(np.asarray(normals, np.float32).tolist())
    return me


def vertex_normals(V, F):
    V = np.asarray(V, np.float64)
    N = np.zeros_like(V)
    k = F.shape[1]
    for a in range(k):
        p0 = V[F[:, a]]
        p1 = V[F[:, (a + 1) % k]]
        pm = V[F[:, (a - 1) % k]]
        fn = np.cross(p1 - p0, pm - p0)
        for c in range(3):
            N[:, c] += np.bincount(F[:, a], weights=fn[:, c], minlength=len(V))
    l = np.linalg.norm(N, axis=1, keepdims=True)
    l[l == 0] = 1
    return N / l


class MB:
    """Mesh builder: accumulate simple primitives into one mesh."""

    def __init__(self):
        self.V = []
        self.F = []
        self.n = 0

    def add(self, verts, faces):
        verts = [tuple(v) for v in verts]
        self.V.extend(verts)
        self.F.extend([[i + self.n for i in f] for f in faces])
        self.n += len(verts)

    def box(self, c, s, rotz=0.0, M=None):
        hx, hy, hz = s[0] / 2, s[1] / 2, s[2] / 2
        P = [(-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
             (-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)]
        cz, sz = math.cos(rotz), math.sin(rotz)
        out = []
        for x, y, z in P:
            v = Vector((x * cz - y * sz, x * sz + y * cz, z))
            if M is not None:
                v = M.to_3x3() @ v
            out.append(Vector(c) + v)
        self.add(out, [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]])

    def frustum(self, z0, z1, hx0, hy0, hx1, hy1, cx=0.0, cy=0.0, cap=True):
        P = [(cx - hx0, cy - hy0, z0), (cx + hx0, cy - hy0, z0), (cx + hx0, cy + hy0, z0), (cx - hx0, cy + hy0, z0),
             (cx - hx1, cy - hy1, z1), (cx + hx1, cy - hy1, z1), (cx + hx1, cy + hy1, z1), (cx - hx1, cy + hy1, z1)]
        F = [[0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]]
        if cap:
            F += [[0, 3, 2, 1], [4, 5, 6, 7]]
        self.add(P, F)

    def prism(self, poly_lo, poly_hi, cap=True):
        """two rings of equal length -> closed band"""
        n = len(poly_lo)
        V = list(poly_lo) + list(poly_hi)
        F = [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)]
        if cap:
            F.append(list(range(n))[::-1])
            F.append([n + i for i in range(n)])
        self.add(V, F)

    def lathe(self, prof, seg=32, c=(0, 0, 0), M=None, cap=False):
        """prof: list of (r, z). revolve around local z."""
        V = []
        for r, z in prof:
            for i in range(seg):
                a = 2 * math.pi * i / seg
                v = Vector((r * math.cos(a), r * math.sin(a), z))
                if M is not None:
                    v = M.to_3x3() @ v
                V.append(Vector(c) + v)
        F = []
        for j in range(len(prof) - 1):
            for i in range(seg):
                a, b = j * seg + i, j * seg + (i + 1) % seg
                F.append([a, b, b + seg, a + seg])
        self.add(V, F)

    def cyl(self, p0, p1, r, seg=8, r1=None):
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        L = d.length
        if L < 1e-6:
            return
        q = d.normalized().to_track_quat('Z', 'Y').to_matrix().to_4x4()
        self.lathe([(r, 0), (r1 if r1 is not None else r, L)], seg, c=p0, M=q)

    def beam(self, p0, p1, w=0.2, t=None):
        """square section bar"""
        t = t or w
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        if d.length < 1e-6:
            return
        z = d.normalized()
        x = z.cross(Vector((0, 0, 1)))
        if x.length < 1e-3:
            x = Vector((1, 0, 0))
        x.normalize()
        y = z.cross(x)
        P = []
        for p in (p0, p1):
            for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                P.append(p + x * sx * w / 2 + y * sy * t / 2)
        self.add(P, [[0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7], [0, 3, 2, 1], [4, 5, 6, 7]])

    def mesh(self, name, smooth=False):
        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple(v) for v in self.V], [], self.F)
        me.update()
        if smooth:
            me.shade_smooth()
        return me


# ------------------------------------------------------------------ SDF sculpting toolkit
def smin(a, b, k):
    if k <= 0:
        return np.minimum(a, b)
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


def smax(a, b, k):
    return -smin(-a, -b, k)


def _len(*c):
    s = c[0] * c[0]
    for x in c[1:]:
        s = s + x * x
    return np.sqrt(s)


def frame_from(u):
    u = Vector(u).normalized()
    a = Vector((0, 0, 1)) if abs(u.z) < 0.9 else Vector((1, 0, 0))
    v = u.cross(a).normalized()
    w = u.cross(v)
    return u, v, w


class P:
    """SDF primitive factories: each returns (fn(X,Y,Z), bbox_lo, bbox_hi)."""

    @staticmethod
    def ellipsoid(c, r, R=None):
        c = np.array(c, np.float32)
        r = np.array(r, np.float32)

        def f(X, Y, Z):
            x, y, z = X - c[0], Y - c[1], Z - c[2]
            if R is not None:
                x, y, z = (R[0][0] * x + R[1][0] * y + R[2][0] * z,
                           R[0][1] * x + R[1][1] * y + R[2][1] * z,
                           R[0][2] * x + R[1][2] * y + R[2][2] * z)
            k0 = _len(x / r[0], y / r[1], z / r[2])
            k1 = _len(x / r[0] ** 2, y / r[1] ** 2, z / r[2] ** 2)
            return k0 * (k0 - 1.0) / np.maximum(k1, 1e-6)
        m = float(r.max()) if R is not None else None
        lo = c - (m if m else r)
        hi = c + (m if m else r)
        return f, lo, hi

    @staticmethod
    def capsule(a, b, ra, rb=None):
        rb = ra if rb is None else rb
        a = np.array(a, np.float32)
        b = np.array(b, np.float32)
        ba = b - a
        bb = float(ba @ ba)

        def f(X, Y, Z):
            px, py, pz = X - a[0], Y - a[1], Z - a[2]
            t = np.clip((px * ba[0] + py * ba[1] + pz * ba[2]) / bb, 0, 1)
            dx, dy, dz = px - t * ba[0], py - t * ba[1], pz - t * ba[2]
            return _len(dx, dy, dz) - (ra + (rb - ra) * t)
        m = max(ra, rb)
        return f, np.minimum(a, b) - m, np.maximum(a, b) + m

    @staticmethod
    def rbox(c, half, axes=None, rr=0.0):
        c = np.array(c, np.float32)
        half = np.array(half, np.float32) - rr
        if axes is None:
            axes = np.eye(3, dtype=np.float32)
        A = np.array(axes, np.float32)

        def f(X, Y, Z):
            x, y, z = X - c[0], Y - c[1], Z - c[2]
            lx = np.abs(A[0][0] * x + A[0][1] * y + A[0][2] * z) - half[0]
            ly = np.abs(A[1][0] * x + A[1][1] * y + A[1][2] * z) - half[1]
            lz = np.abs(A[2][0] * x + A[2][1] * y + A[2][2] * z) - half[2]
            out = _len(np.maximum(lx, 0), np.maximum(ly, 0), np.maximum(lz, 0))
            inn = np.minimum(np.maximum(lx, np.maximum(ly, lz)), 0)
            return out + inn - rr
        m = float(np.linalg.norm(half + rr))
        return f, c - m, c + m

    @staticmethod
    def torus(c, axis, R, r):
        c = np.array(c, np.float32)
        u, v, w = frame_from(axis)

        def f(X, Y, Z):
            x, y, z = X - c[0], Y - c[1], Z - c[2]
            a = x * u[0] + y * u[1] + z * u[2]
            b = x * v[0] + y * v[1] + z * v[2]
            d = x * w[0] + y * w[1] + z * w[2]
            q = _len(b, d) - R
            return _len(q, a) - r
        m = R + r
        return f, c - m, c + m


class SDF:
    def __init__(self, lo, hi, h):
        self.lo = np.array(lo, np.float32)
        self.h = float(h)
        self.n = (np.ceil((np.array(hi, np.float32) - self.lo) / h).astype(int) + 1)
        self.ax = [(self.lo[i] + np.arange(self.n[i], dtype=np.float32) * h) for i in range(3)]
        self.D = np.full(tuple(self.n), 50.0, np.float32)

    def region(self, blo, bhi, pad=0.0):
        sl = []
        for i in range(3):
            i0 = int(max(0, math.floor((blo[i] - pad - self.lo[i]) / self.h)))
            i1 = int(min(self.n[i], math.ceil((bhi[i] + pad - self.lo[i]) / self.h) + 1))
            if i1 <= i0:
                return None
            sl.append(slice(i0, i1))
        X = self.ax[0][sl[0]][:, None, None]
        Y = self.ax[1][sl[1]][None, :, None]
        Z = self.ax[2][sl[2]][None, None, :]
        return tuple(sl), X, Y, Z

    def add(self, prim, k=0.0, mode='union', pad=None):
        f, blo, bhi = prim
        rg = self.region(blo, bhi, pad=(k + 2 * self.h) if pad is None else pad)
        if rg is None:
            return
        sl, X, Y, Z = rg
        d = np.broadcast_to(f(X, Y, Z), (len(X), Y.shape[1], Z.shape[2])).astype(np.float32)
        cur = self.D[sl]
        if mode == 'union':
            self.D[sl] = smin(cur, d, k)
        elif mode == 'sub':
            self.D[sl] = smax(cur, -d, k)
        elif mode == 'inter':
            self.D[sl] = smax(cur, d, k)

    def union(self, prim, k=0.0):
        self.add(prim, k, 'union')

    def sub(self, prim, k=0.0):
        self.add(prim, k, 'sub')

    def displace(self, fn, blo=None, bhi=None):
        blo = self.lo if blo is None else blo
        bhi = self.lo + (self.n - 1) * self.h if bhi is None else bhi
        rg = self.region(blo, bhi, 0)
        if rg is None:
            return
        sl, X, Y, Z = rg
        cur = self.D[sl]
        near = np.abs(cur) < 1.0
        add = np.broadcast_to(fn(X, Y, Z), cur.shape)
        self.D[sl] = np.where(near, cur + add, cur)

    def mesh(self, smooth_iters=3):
        V, F = surface_nets(self.D, self.lo, self.h)
        if smooth_iters:
            V = taubin(V, F, smooth_iters)
        return V, F


def surface_nets(D, lo, h):
    s = D < 0
    nx, ny, nz = D.shape
    cnt = np.zeros((nx - 1, ny - 1, nz - 1), np.uint8)
    corners = [(dx, dy, dz) for dx in (0, 1) for dy in (0, 1) for dz in (0, 1)]
    for dx, dy, dz in corners:
        cnt += s[dx:nx - 1 + dx, dy:ny - 1 + dy, dz:nz - 1 + dz]
    act = (cnt > 0) & (cnt < 8)
    del cnt
    ci, cj, ck = np.nonzero(act)
    K = len(ci)
    vals = np.stack([D[ci + dx, cj + dy, ck + dz] for dx, dy, dz in corners], 1)
    cor = np.array(corners, np.float32)
    edges = [(a, b) for a in range(8) for b in range(a + 1, 8) if np.abs(cor[a] - cor[b]).sum() == 1]
    acc = np.zeros((K, 3), np.float32)
    num = np.zeros(K, np.float32)
    for a, b in edges:
        va, vb = vals[:, a], vals[:, b]
        m = (va < 0) != (vb < 0)
        t = np.where(m, va / np.where(m, va - vb, 1.0), 0.0)
        acc += (cor[a][None, :] + t[:, None] * (cor[b] - cor[a])[None, :]) * m[:, None]
        num += m
    V = (np.stack([ci, cj, ck], 1).astype(np.float32) + acc / np.maximum(num, 1)[:, None]) * h + lo
    vid = np.full((nx - 1, ny - 1, nz - 1), -1, np.int32)
    vid[ci, cj, ck] = np.arange(K, dtype=np.int32)
    Fs = []
    # x edges
    e = s[:-1, 1:-1, 1:-1] != s[1:, 1:-1, 1:-1]
    i, j, k = np.nonzero(e)
    j += 1
    k += 1
    q = np.stack([vid[i, j - 1, k - 1], vid[i, j, k - 1], vid[i, j, k], vid[i, j - 1, k]], 1)
    fl = ~s[i, j, k]
    q[fl] = q[fl][:, ::-1]
    Fs.append(q)
    # y edges
    e = s[1:-1, :-1, 1:-1] != s[1:-1, 1:, 1:-1]
    i, j, k = np.nonzero(e)
    i += 1
    k += 1
    q = np.stack([vid[i - 1, j, k - 1], vid[i - 1, j, k], vid[i, j, k], vid[i, j, k - 1]], 1)
    fl = ~s[i, j, k]
    q[fl] = q[fl][:, ::-1]
    Fs.append(q)
    # z edges
    e = s[1:-1, 1:-1, :-1] != s[1:-1, 1:-1, 1:]
    i, j, k = np.nonzero(e)
    i += 1
    j += 1
    q = np.stack([vid[i - 1, j - 1, k], vid[i, j - 1, k], vid[i, j, k], vid[i - 1, j, k]], 1)
    fl = ~s[i, j, k]
    q[fl] = q[fl][:, ::-1]
    Fs.append(q)
    F = np.concatenate(Fs)
    F = F[(F >= 0).all(1)]
    return V, F


def taubin(V, F, iters=3, lam=0.55, mu=-0.58):
    V = V.astype(np.float64)
    k = F.shape[1]
    a = np.concatenate([F[:, i] for i in range(k)])
    b = np.concatenate([F[:, (i + 1) % k] for i in range(k)])
    E0 = np.concatenate([a, b])
    E1 = np.concatenate([b, a])
    deg = np.bincount(E0, minlength=len(V)).astype(np.float64)
    deg[deg == 0] = 1
    for _ in range(iters):
        for fct in (lam, mu):
            S = np.stack([np.bincount(E0, weights=V[E1, c], minlength=len(V)) for c in range(3)], 1)
            V = V + fct * (S / deg[:, None] - V)
    return V.astype(np.float32)


def split_panels(V, F, keys):
    """group faces by integer key -> list of (key, V, F, vertex_index_map)"""
    out = []
    order = np.argsort(keys, kind='stable')
    ks = keys[order]
    bounds = np.flatnonzero(np.diff(ks)) + 1
    for grp in np.split(order, bounds):
        if len(grp) == 0:
            continue
        sub = F[grp]
        used, inv = np.unique(sub.ravel(), return_inverse=True)
        out.append((int(keys[grp[0]]), V[used], inv.reshape(sub.shape).astype(np.int32), used))
    return out


def panelize(name, V, F, stage, mat, band_fn, nseg, center=(0, 0), seg_offset=0.0,
             min_faces=8, stage_fn=None, smooth_normals=True, count_copper=True):
    """Cut a finished skin into bands x angular segments, each panel its own object.
    band_fn(centroids)->int band ; segments by angle around (center) axis."""
    N = vertex_normals(V, F)
    C = V[F].mean(1)
    band = band_fn(C)
    ang = (np.arctan2(C[:, 0] - center[0], -(C[:, 1] - center[1])) + math.pi + seg_offset) % (2 * math.pi)
    seg = np.minimum((ang / (2 * math.pi) * nseg).astype(int), nseg - 1)
    keys = band * 1000 + seg
    objs = []
    for key, v, f, used in split_panels(V, F, keys):
        if len(f) < min_faces:
            pass
        b, sgi = key // 1000, key % 1000
        st = stage_fn(b) if stage_fn else stage
        me = np_mesh('%s_b%02d_s%02d' % (name, b, sgi), v, f, smooth=True,
                     normals=N[used] if smooth_normals else None)
        ob = add_obj(me.name, me, st, mat)
        ob['band'] = int(b)
        ob['segment'] = int(sgi)
        objs.append(ob)
        if count_copper:
            STATS['copper_panels'] += 1
    return objs


def place(V, offset):
    return V + np.array(offset, np.float32)[None, :]


# ------------------------------------------------------------------ periodic interpolation helper
def pinterp(theta_deg, table):
    """periodic linear interpolation; table = [(deg, val), ...] in [-180,180]"""
    xs = np.array([t[0] for t in table], np.float64)
    ys = np.array([t[1] for t in table], np.float64)
    xs = np.concatenate([xs - 360, xs, xs + 360])
    ys = np.concatenate([ys, ys, ys])
    return np.interp(theta_deg, xs, ys)


def sstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def gauss2(s, z, s0, z0, ws, wz):
    return np.exp(-((s - s0) / ws) ** 2 - ((z - z0) / wz) ** 2)


# =================================================================== 11  HEAD + FACE (SDF sculpt)
def head_sdf(h=0.026):
    S = SDF((-2.05, -2.55, -5.5), (2.05, 2.95, 2.95), h)
    U, SUB = S.union, S.sub
    # skull, face mass, jaw, chin, cheekbones
    U(P.ellipsoid((0, 0.25, 0.45), (1.42, 1.78, 1.95)))
    U(P.ellipsoid((0, -0.4, -1.0), (1.36, 1.12, 1.6)), 0.6)
    for sx in (-1, 1):
        U(P.ellipsoid((sx * 0.9, -0.2, -1.62), (0.55, 0.8, 0.72)), 0.55)
        U(P.ellipsoid((sx * 0.95, -0.7, -0.35), (0.45, 0.45, 0.4)), 0.6)
        U(P.ellipsoid((sx * 1.02, -0.2, 0.7), (0.5, 0.9, 0.8)), 0.4)    # temple / forehead width
    U(P.ellipsoid((0, -1.38, -2.18), (0.56, 0.4, 0.43)), 0.32)          # chin
    U(P.ellipsoid((0, -1.1, -1.55), (0.72, 0.42, 0.55)), 0.55)         # muzzle / dental arch
    # neck (leans slightly forward), sterno-mastoid hints
    U(P.capsule((0, 0.2, -1.4), (0, 0.42, -5.4), 1.02, 1.28), 0.55)
    for sx in (-1, 1):
        U(P.capsule((sx * 0.75, 0.35, -2.2), (sx * 0.28, -0.55, -4.7), 0.36, 0.34), 0.45)
    # brow ridge (strong classical brow), glabella, forehead
    for sx in (-1, 1):
        U(P.capsule((0, -1.47, 0.3), (sx * 1.05, -1.28, 0.34), 0.2, 0.17), 0.28)
    U(P.ellipsoid((0, -1.25, 0.85), (0.95, 0.3, 0.55)), 0.4)
    # eye sockets, eyeballs, lids (deep set under the brow)
    for sx in (-1, 1):
        ex = sx * 0.73
        SUB(P.ellipsoid((ex, -1.62, 0.0), (0.5, 0.42, 0.3)), 0.22)
        U(P.ellipsoid((ex, -0.99, -0.05), (0.38, 0.38, 0.29)), 0.05)
        U(P.ellipsoid((ex, -1.05, 0.06), (0.43, 0.38, 0.17)), 0.05)           # heavy upper lid
        U(P.ellipsoid((ex, -1.0, -0.21), (0.38, 0.35, 0.09)), 0.08)           # lower lid
        U(P.ellipsoid((sx * 0.72, -1.0, -0.78), (0.55, 0.45, 0.5)), 0.6)      # broad cheek plane
        SUB(P.ellipsoid((ex + sx * 0.02, -1.36, -0.07), (0.09, 0.05, 0.075)), 0.03)  # pupil hint
    # nose: straight greek nose continuing the brow line
    U(P.capsule((0, -1.55, 0.12), (0, -1.86, -0.98), 0.11, 0.16), 0.2)
    U(P.ellipsoid((0, -1.86, -1.06), (0.18, 0.17, 0.17)), 0.1)
    for sx in (-1, 1):
        U(P.ellipsoid((sx * 0.21, -1.66, -1.14), (0.15, 0.17, 0.14)), 0.1)
        SUB(P.ellipsoid((sx * 0.11, -1.77, -1.25), (0.07, 0.09, 0.04)), 0.03)
    # mouth: full lips on the dental arch, firm closed line, corners
    U(P.ellipsoid((0, -1.515, -1.54), (0.46, 0.165, 0.1)), 0.1)
    U(P.ellipsoid((0, -1.5, -1.695), (0.39, 0.16, 0.1)), 0.1)
    SUB(P.ellipsoid((0, -1.66, -1.615), (0.45, 0.06, 0.01)), 0.01)
    SUB(P.ellipsoid((0, -1.64, -1.96), (0.3, 0.1, 0.08)), 0.1)         # sulcus below lip
    SUB(P.ellipsoid((0, -1.72, -1.32), (0.06, 0.05, 0.09)), 0.05)       # philtrum

    # hair: wavy mass from a hairline, centre parting, bun, long side locks
    def hair(X, Y, Z):
        x, y, z = X, Y - 0.3, Z - 0.55
        r = (1.58, 1.95, 2.08)
        k0 = _len(x / r[0], y / r[1], z / r[2])
        k1 = _len(x / r[0] ** 2, y / r[1] ** 2, z / r[2] ** 2)
        d = k0 * (k0 - 1) / np.maximum(k1, 1e-6)
        phi = np.degrees(np.arctan2(X, -Y))
        ap = np.abs(phi)
        hl = np.interp(ap, [0, 8, 30, 55, 80, 100, 120, 145, 180], [0.92, 0.82, 0.78, 0.6, 0.45, -0.2, -0.9, -1.4, -1.7])
        d = smax(d, hl - Z, 0.14)
        pr = np.radians(phi)
        side = np.clip((ap - 20) / 40, 0, 1)
        wave = ((1 - side) * 0.06 * np.sin(24 * pr + 2.6 * np.sin(5 * Z))
                + side * 0.07 * np.sin(13 * Z + 2.0 * np.sin(4 * pr) + 1.5 * np.sin(2.5 * Y))
                + 0.02 * np.sin(31 * Z + 9 * pr))
        part = 0.0
        return d - wave + part
    S.union((hair, np.array((-1.7, -2.0, -2.0)), np.array((1.7, 2.6, 2.7))), 0.06)

    def bun(X, Y, Z):
        f, _, _ = P.ellipsoid((0, 1.98, -0.55), (0.88, 0.62, 0.8))
        a = np.arctan2(Z + 0.55, X)
        return f(X, Y, Z) - 0.05 * np.sin(7 * a + 6 * (Y - 2.0))
    S.union((bun, np.array((-1, 1.2, -1.5)), np.array((1, 2.8, 0.4))), 0.3)
    for sx in (-1, 1):
        a, b = np.array((sx * 1.18, 1.05, -0.55)), np.array((sx * 1.05, 1.45, -3.6))

        def lock(X, Y, Z, a=a, b=b):
            f, _, _ = P.capsule(a, b, 0.33, 0.2)
            ang = np.arctan2(Y - 0.6, X - a[0])
            return f(X, Y, Z) - 0.06 * np.sin(3 * ang + 7 * Z)
        S.union((lock, np.minimum(a, b) - 0.5, np.maximum(a, b) + 0.5), 0.25)
    return S


def build_head():
    t = time.time()
    S = head_sdf()
    V, F = S.mesh(smooth_iters=2)
    del S
    V = place(V, HEAD_C)
    log('head mesh', len(V), 'verts', len(F), 'faces', '%.1fs' % (time.time() - t))
    return V, F


# =================================================================== 14  MATERIALS
MATS = {}


def _nodes(mat):
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    return nt, nt.nodes, nt.links


def new_mat(name):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    return m


def node(nodes, kind, loc=(0, 0), **kw):
    n = nodes.new(kind)
    n.location = loc
    for k, v in kw.items():
        if k in n.inputs.keys() and not isinstance(v, str):
            n.inputs[k].default_value = v
        else:
            setattr(n, k, v)
    return n


def math_node(nodes, links, op, a, b=None, loc=(0, 0), clamp=False):
    n = nodes.new('ShaderNodeMath')
    n.operation = op
    n.location = loc
    n.use_clamp = clamp
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            links.new(v, n.inputs[i])
    return n.outputs[0]


def mix_rgb(nodes, links, fac, a, b, blend='MIX', loc=(0, 0)):
    n = nodes.new('ShaderNodeMix')
    n.data_type = 'RGBA'
    n.blend_type = blend
    n.location = loc
    for sock, v in ((n.inputs[0], fac), (n.inputs[6], a), (n.inputs[7], b)):
        if isinstance(v, (int, float)):
            sock.default_value = v
        elif isinstance(v, tuple):
            sock.default_value = v if len(v) == 4 else v + (1,)
        else:
            links.new(v, sock)
    return n.outputs[2]


def haze(nodes, links, color_out, dist=2500.0, haze_col=(0.62, 0.62, 0.66, 1)):
    """aerial perspective: blend toward haze with camera distance"""
    cam = nodes.new('ShaderNodeCameraData')
    d = math_node(nodes, links, 'DIVIDE', cam.outputs['View Distance'], dist)
    e = math_node(nodes, links, 'EXPONENT', math_node(nodes, links, 'MULTIPLY', d, -1.0))
    f = math_node(nodes, links, 'SUBTRACT', 1.0, e)
    return mix_rgb(nodes, links, f, color_out, haze_col)


def mat_copper(name='Copper', seam_scale=1.0):
    m = new_mat(name)
    nt, N, L = _nodes(m)
    out = node(N, 'ShaderNodeOutputMaterial', (1400, 0))
    bs = node(N, 'ShaderNodeBsdfPrincipled', (1100, 0))
    geo = node(N, 'ShaderNodeNewGeometry', (-1200, 0))
    oi = node(N, 'ShaderNodeObjectInfo', (-1200, -300))
    sep = node(N, 'ShaderNodeSeparateXYZ', (-1000, 0))
    L.new(geo.outputs['Position'], sep.inputs[0])
    # vertical streaks: noise stretched along z
    st_vec = node(N, 'ShaderNodeCombineXYZ', (-800, 200))
    L.new(math_node(N, L, 'MULTIPLY', sep.outputs[0], 2.2), st_vec.inputs[0])
    L.new(math_node(N, L, 'MULTIPLY', sep.outputs[1], 2.2), st_vec.inputs[1])
    L.new(math_node(N, L, 'MULTIPLY', sep.outputs[2], 0.08), st_vec.inputs[2])
    streak = node(N, 'ShaderNodeTexNoise', (-600, 200), **{'Scale': 1.0, 'Detail': 6.0, 'Roughness': 0.6})
    L.new(st_vec.outputs[0], streak.inputs['Vector'])
    mott = node(N, 'ShaderNodeTexNoise', (-600, -50), **{'Scale': 0.35, 'Detail': 8.0, 'Roughness': 0.65})
    L.new(geo.outputs['Position'], mott.inputs['Vector'])
    # panel seams: brick pattern on cylindrical (arc, z) coordinates
    ang = math_node(N, L, 'ARCTAN2', sep.outputs[0], sep.outputs[1])
    rad = math_node(N, L, 'SQRT', math_node(N, L, 'ADD', math_node(N, L, 'MULTIPLY', sep.outputs[0], sep.outputs[0]),
                                            math_node(N, L, 'MULTIPLY', sep.outputs[1], sep.outputs[1])))
    arc = math_node(N, L, 'MULTIPLY', ang, 5.0)
    bv = node(N, 'ShaderNodeCombineXYZ', (-600, -350))
    L.new(arc, bv.inputs[0])
    L.new(sep.outputs[2], bv.inputs[1])
    brick = node(N, 'ShaderNodeTexBrick', (-400, -350), **{'Scale': 1.0, 'Mortar Size': 0.007 * seam_scale,
                                                            'Brick Width': 1.9 * seam_scale, 'Row Height': 1.25 * seam_scale,
                                                            'Mortar Smooth': 0.3})
    brick.offset = 0.5
    L.new(bv.outputs[0], brick.inputs['Vector'])
    brick.inputs['Color1'].default_value = (1, 1, 1, 1)
    brick.inputs['Color2'].default_value = (1, 1, 1, 1)
    brick.inputs['Mortar'].default_value = (0, 0, 0, 1)
    # folds: ambient occlusion darkens to deep teal
    ao = node(N, 'ShaderNodeAmbientOcclusion', (-600, 500), **{'Distance': 1.6})
    ao.samples = 8
    ramp = node(N, 'ShaderNodeValToRGB', (-350, 500))
    ramp.color_ramp.elements[0].position = 0.15
    ramp.color_ramp.elements[0].color = (0.008, 0.04, 0.038, 1)
    ramp.color_ramp.elements[1].position = 0.92
    ramp.color_ramp.elements[1].color = (0.085, 0.24, 0.2, 1)
    L.new(ao.outputs['AO'], ramp.inputs[0])
    pale = (0.15, 0.34, 0.3, 1)
    c = mix_rgb(N, L, mott.outputs['Fac'], ramp.outputs[0], pale, 'OVERLAY', (-100, 400))
    sfac = math_node(N, L, 'MULTIPLY', math_node(N, L, 'SUBTRACT', streak.outputs['Fac'], 0.42), 1.4)
    c = mix_rgb(N, L, math_node(N, L, 'MINIMUM', math_node(N, L, 'MAXIMUM', sfac, 0.0), 0.6), c, (0.03, 0.12, 0.10, 1), 'MIX', (100, 400))
    # per-panel variation
    var = math_node(N, L, 'MULTIPLY', math_node(N, L, 'SUBTRACT', oi.outputs['Random'], 0.5), 0.12)
    hsv = node(N, 'ShaderNodeHueSaturation', (300, 400))
    L.new(c, hsv.inputs['Color'])
    L.new(math_node(N, L, 'ADD', 0.82, var), hsv.inputs['Value'])
    hsv.inputs['Saturation'].default_value = 0.68
    L.new(math_node(N, L, 'ADD', 0.5, math_node(N, L, 'MULTIPLY', var, 0.08)), hsv.inputs['Hue'])
    seamdark = mix_rgb(N, L, math_node(N, L, 'MULTIPLY', math_node(N, L, 'SUBTRACT', 1.0, brick.outputs['Color']), 0.4), hsv.outputs[0],
                       (0.02, 0.07, 0.06, 1), 'MIX', (500, 300))
    L.new(seamdark, bs.inputs['Base Color'])
    L.new(math_node(N, L, 'ADD', 0.45, math_node(N, L, 'MULTIPLY', mott.outputs['Fac'], 0.25)), bs.inputs['Roughness'])
    bs.inputs['Metallic'].default_value = 0.08
    bump = node(N, 'ShaderNodeBump', (800, -300), **{'Strength': 0.35, 'Distance': 0.02})
    bh = math_node(N, L, 'ADD', math_node(N, L, 'MULTIPLY', brick.outputs['Color'], 1.0),
                   math_node(N, L, 'MULTIPLY', mott.outputs['Fac'], 0.3))
    L.new(bh, bump.inputs['Height'])
    L.new(bump.outputs[0], bs.inputs['Normal'])
    L.new(bs.outputs[0], out.inputs[0])
    return m


def mat_simple(name, col, rough=0.6, metal=0.0, noise=0.0, nscale=2.0, bump=0.0, col2=None, hz=0.0, emit=None, spec=0.5):
    m = new_mat(name)
    nt, N, L = _nodes(m)
    out = node(N, 'ShaderNodeOutputMaterial', (900, 0))
    bs = node(N, 'ShaderNodeBsdfPrincipled', (600, 0))
    c = col + (1,) if len(col) == 3 else col
    cout = None
    if noise > 0:
        tx = node(N, 'ShaderNodeTexNoise', (-300, 0), **{'Scale': nscale, 'Detail': 6.0})
        geo = node(N, 'ShaderNodeNewGeometry', (-500, 0))
        L.new(geo.outputs['Position'], tx.inputs['Vector'])
        c2 = (col2 or tuple(v * 0.6 for v in col[:3])) + (1,)
        cout = mix_rgb(N, L, math_node(N, L, 'MULTIPLY', tx.outputs['Fac'], noise), c, c2)
        if bump > 0:
            b = node(N, 'ShaderNodeBump', (300, -300), **{'Strength': bump, 'Distance': 0.05})
            L.new(tx.outputs['Fac'], b.inputs['Height'])
            L.new(b.outputs[0], bs.inputs['Normal'])
    if hz > 0:
        cout = haze(N, L, cout if cout is not None else c, hz)
    if cout is not None:
        L.new(cout, bs.inputs['Base Color'])
    else:
        bs.inputs['Base Color'].default_value = c
    bs.inputs['Roughness'].default_value = rough
    bs.inputs['Metallic'].default_value = metal
    bs.inputs['Specular IOR Level'].default_value = spec
    if emit:
        bs.inputs['Emission Color'].default_value = emit[0] + (1,)
        bs.inputs['Emission Strength'].default_value = emit[1]
    L.new(bs.outputs[0], out.inputs[0])
    return m


def mat_stone(name, c1, c2, mortar, bw=1.6, rh=0.75, rough=0.8, mortar_size=0.025, hz=0.0, streaks=False):
    """granite / fort masonry: blocks with per-block colour variation and joints (world x+y, z)"""
    m = new_mat(name)
    nt, N, L = _nodes(m)
    out = node(N, 'ShaderNodeOutputMaterial', (1100, 0))
    bs = node(N, 'ShaderNodeBsdfPrincipled', (800, 0))
    geo = node(N, 'ShaderNodeNewGeometry', (-1000, 0))
    sep = node(N, 'ShaderNodeSeparateXYZ', (-800, 0))
    L.new(geo.outputs['Position'], sep.inputs[0])
    uv = node(N, 'ShaderNodeCombineXYZ', (-600, 0))
    L.new(math_node(N, L, 'ADD', sep.outputs[0], sep.outputs[1]), uv.inputs[0])
    L.new(sep.outputs[2], uv.inputs[1])
    br = node(N, 'ShaderNodeTexBrick', (-400, 0), **{'Scale': 1.0, 'Mortar Size': mortar_size, 'Brick Width': bw,
                                                       'Row Height': rh, 'Bias': 0.0, 'Mortar Smooth': 0.2})
    br.offset = 0.5
    br.squash_frequency = 2
    L.new(uv.outputs[0], br.inputs['Vector'])
    br.inputs['Color1'].default_value = c1 + (1,)
    br.inputs['Color2'].default_value = c2 + (1,)
    br.inputs['Mortar'].default_value = mortar + (1,)
    grain = node(N, 'ShaderNodeTexNoise', (-400, -300), **{'Scale': 9.0, 'Detail': 10.0, 'Roughness': 0.7})
    L.new(geo.outputs['Position'], grain.inputs['Vector'])
    big = node(N, 'ShaderNodeTexNoise', (-400, -500), **{'Scale': 0.08, 'Detail': 4.0})
    L.new(geo.outputs['Position'], big.inputs['Vector'])
    c = mix_rgb(N, L, 0.35, br.outputs['Color'], grain.outputs['Color'], 'OVERLAY')
    c = mix_rgb(N, L, math_node(N, L, 'MULTIPLY', big.outputs['Fac'], 0.5), c,
                tuple(v * 0.7 for v in c1) + (1,), 'MULTIPLY')
    if streaks:
        sv = node(N, 'ShaderNodeCombineXYZ', (-600, -700))
        L.new(math_node(N, L, 'MULTIPLY', sep.outputs[0], 1.3), sv.inputs[0])
        L.new(math_node(N, L, 'MULTIPLY', sep.outputs[1], 1.3), sv.inputs[1])
        L.new(math_node(N, L, 'MULTIPLY', sep.outputs[2], 0.12), sv.inputs[2])
        stx = node(N, 'ShaderNodeTexNoise', (-400, -700), **{'Scale': 1.0, 'Detail': 5.0, 'Roughness': 0.6})
        L.new(sv.outputs[0], stx.inputs['Vector'])
        sf = math_node(N, L, 'MULTIPLY', math_node(N, L, 'MAXIMUM', math_node(N, L, 'SUBTRACT', stx.outputs['Fac'], 0.45), 0.0), 1.8)
        c = mix_rgb(N, L, math_node(N, L, 'MINIMUM', sf, 0.6), c, tuple(v * 0.45 for v in c1) + (1,), 'MIX')
    if hz > 0:
        c = haze(N, L, c, hz)
    L.new(c, bs.inputs['Base Color'])
    bs.inputs['Roughness'].default_value = rough
    bmp = node(N, 'ShaderNodeBump', (500, -300), **{'Strength': 0.6, 'Distance': 0.05})
    L.new(math_node(N, L, 'ADD', br.outputs['Fac'], math_node(N, L, 'MULTIPLY', grain.outputs['Fac'], 0.35)), bmp.inputs['Height'])
    L.new(bmp.outputs[0], bs.inputs['Normal'])
    L.new(bs.outputs[0], out.inputs[0])
    return m


def mat_gold_flame(strength=0.45):
    m = new_mat('GoldFlame')
    nt, N, L = _nodes(m)
    out = node(N, 'ShaderNodeOutputMaterial', (900, 0))
    bs = node(N, 'ShaderNodeBsdfPrincipled', (400, 100))
    bs.inputs['Base Color'].default_value = (0.92, 0.5, 0.07, 1)
    bs.inputs['Metallic'].default_value = 1.0
    bs.inputs['Roughness'].default_value = 0.3
    tx = node(N, 'ShaderNodeTexNoise', (-300, 100), **{'Scale': 3.0, 'Detail': 8.0})
    b = node(N, 'ShaderNodeBump', (100, -100), **{'Strength': 0.25, 'Distance': 0.02})
    L.new(tx.outputs['Fac'], b.inputs['Height'])
    L.new(b.outputs[0], bs.inputs['Normal'])
    em = node(N, 'ShaderNodeEmission', (400, -200))
    em.label = 'TORCH_GLOW'
    em.name = 'TORCH_GLOW'
    em.inputs['Color'].default_value = (1.0, 0.38, 0.06, 1)
    em.inputs['Strength'].default_value = strength
    add = node(N, 'ShaderNodeAddShader', (650, 0))
    L.new(bs.outputs[0], add.inputs[0])
    L.new(em.outputs[0], add.inputs[1])
    L.new(add.outputs[0], out.inputs[0])
    return m


def mat_water():
    m = new_mat('Harbour')
    nt, N, L = _nodes(m)
    out = node(N, 'ShaderNodeOutputMaterial', (1000, 0))
    bs = node(N, 'ShaderNodeBsdfPrincipled', (700, 0))
    geo = node(N, 'ShaderNodeNewGeometry', (-900, 0))
    mp = node(N, 'ShaderNodeMapping', (-700, 0))
    mp.inputs['Scale'].default_value = (1.0, 2.2, 1.0)
    L.new(geo.outputs['Position'], mp.inputs['Vector'])
    w1 = node(N, 'ShaderNodeTexNoise', (-450, 100), **{'Scale': 0.35, 'Detail': 6.0, 'Roughness': 0.55})
    w2 = node(N, 'ShaderNodeTexWave', (-450, -150), **{'Scale': 0.06, 'Distortion': 6.0, 'Detail': 4.0})
    L.new(mp.outputs[0], w1.inputs['Vector'])
    L.new(mp.outputs[0], w2.inputs['Vector'])
    h = math_node(N, L, 'ADD', w1.outputs['Fac'], math_node(N, L, 'MULTIPLY', w2.outputs['Fac'], 0.5))
    b = node(N, 'ShaderNodeBump', (400, -250), **{'Strength': 0.35, 'Distance': 0.25})
    L.new(h, b.inputs['Height'])
    L.new(b.outputs[0], bs.inputs['Normal'])
    big = node(N, 'ShaderNodeTexNoise', (-300, 350), **{'Scale': 0.004, 'Detail': 3.0})
    L.new(geo.outputs['Position'], big.inputs['Vector'])
    c = mix_rgb(N, L, big.outputs['Fac'], (0.02, 0.045, 0.045, 1), (0.035, 0.065, 0.06, 1))
    c = haze(N, L, c, 4500.0, (0.45, 0.47, 0.5, 1))
    L.new(c, bs.inputs['Base Color'])
    bs.inputs['Roughness'].default_value = 0.12
    bs.inputs['Specular IOR Level'].default_value = 0.4
    L.new(bs.outputs[0], out.inputs[0])
    return m


def build_materials():
    MATS['copper'] = mat_copper()
    MATS['copper_fine'] = mat_copper('CopperFine', 0.45)
    MATS['gold'] = mat_gold_flame()
    MATS['granite'] = mat_stone('Granite', (0.2, 0.17, 0.14), (0.25, 0.21, 0.17), (0.1, 0.085, 0.07), 1.5, 0.7, streaks=True)
    MATS['granite_dark'] = mat_stone('GraniteDark', (0.17, 0.15, 0.125), (0.22, 0.19, 0.16), (0.09, 0.08, 0.065), 1.5, 0.7, streaks=True)
    MATS['fort'] = mat_stone('FortStone', (0.28, 0.28, 0.27), (0.34, 0.33, 0.31), (0.16, 0.16, 0.15), 1.8, 0.9, hz=6000)
    MATS['concrete'] = mat_stone('Foundation', (0.3, 0.28, 0.25), (0.33, 0.31, 0.28), (0.19, 0.18, 0.16), 3.0, 1.5, 0.85, 0.012, streaks=True)
    MATS['seawall'] = mat_stone('Seawall', (0.42, 0.41, 0.38), (0.5, 0.48, 0.44), (0.25, 0.25, 0.24), 1.2, 0.6, hz=6000)
    MATS['water'] = mat_water()
    MATS['seabed'] = mat_simple('Seabed', (0.12, 0.11, 0.08), 0.9)
    MATS['lawn'] = mat_simple('Lawn', (0.20, 0.30, 0.07), 0.9, noise=0.6, nscale=0.15, col2=(0.32, 0.33, 0.1), hz=6000)
    MATS['paving'] = mat_simple('Paving', (0.42, 0.29, 0.24), 0.8, noise=0.4, nscale=1.5, hz=6000)
    MATS['paving_light'] = mat_simple('PavingLight', (0.4, 0.38, 0.34), 0.8, noise=0.3, nscale=1.0, hz=6000)
    MATS['iron'] = mat_simple('Iron', (0.06, 0.06, 0.065), 0.55, 0.8)
    MATS['dark'] = mat_simple('Opening', (0.015, 0.015, 0.018), 0.9)
    MATS['glass'] = mat_simple('CrownGlass', (0.0, 0.0, 0.0), 1.0, 0.0, spec=0.0)
    MATS['leaf'] = mat_simple('Foliage', (0.035, 0.075, 0.02), 0.85, noise=0.8, nscale=1.2, col2=(0.07, 0.11, 0.03), bump=0.8)
    MATS['leaf2'] = mat_simple('Foliage2', (0.03, 0.06, 0.025), 0.85, noise=0.8, nscale=1.6, col2=(0.06, 0.09, 0.04), bump=0.8)
    MATS['bark'] = mat_simple('Bark', (0.12, 0.09, 0.07), 0.9)
    MATS['skyline'] = mat_stone('Skyline', (0.16, 0.16, 0.17), (0.2, 0.19, 0.18), (0.05, 0.055, 0.07), 3.2, 3.6, 0.6, 0.35, hz=3200)
    MATS['skyline2'] = mat_stone('SkylineGlass', (0.1, 0.12, 0.15), (0.13, 0.15, 0.17), (0.03, 0.035, 0.05), 3.0, 3.8, 0.3, 0.3, hz=3200)
    MATS['hull'] = mat_simple('FerryHull', (0.85, 0.86, 0.85), 0.4)
    MATS['hull_dark'] = mat_simple('FerryBand', (0.08, 0.15, 0.32), 0.5)
    MATS['white'] = mat_simple('PaintWhite', (0.7, 0.7, 0.68), 0.5)
    MATS['roof'] = mat_simple('RoofGreen', (0.2, 0.38, 0.3), 0.6)
    MATS['flag_r'] = mat_simple('FlagRed', (0.5, 0.04, 0.05), 0.7)
    MATS['flag_b'] = mat_simple('FlagBlue', (0.05, 0.07, 0.25), 0.7)
    MATS['skin_people'] = [mat_simple('People%d' % i, c, 0.7) for i, c in enumerate(
        [(0.6, 0.1, 0.1), (0.1, 0.2, 0.5), (0.85, 0.85, 0.8), (0.1, 0.1, 0.1), (0.7, 0.55, 0.2), (0.2, 0.4, 0.2)])]
    MATS['head_skin'] = mat_simple('PeopleHead', (0.45, 0.32, 0.25), 0.7)


# =================================================================== world, light, render
SUN_DIR = Vector((-0.74, -0.62, math.sin(math.radians(10)))).normalized()   # toward the sun: front-left, low


def setup_world(golden=True):
    sc = bpy.context.scene
    w = bpy.data.worlds.get('Sky') or bpy.data.worlds.new('Sky')
    sc.world = w
    try:
        w.use_nodes = True
    except Exception:
        pass
    nt, N, L = _nodes(w)
    out = node(N, 'ShaderNodeOutputWorld', (1200, 0))
    bg = node(N, 'ShaderNodeBackground', (1000, 0))
    sky = node(N, 'ShaderNodeTexSky', (0, 200))
    sky.sky_type = 'MULTIPLE_SCATTERING'
    sky.sun_disc = False
    sky.sun_elevation = math.asin(SUN_DIR.z)
    sky.sun_rotation = math.atan2(SUN_DIR.x, SUN_DIR.y) + math.pi / 2 * 0 
    sky.sun_rotation = (-math.atan2(SUN_DIR.y, SUN_DIR.x) + math.pi / 2) % (2 * math.pi)
    try:
        sky.altitude = 30
        sky.air_density = 1.4
        sky.aerosol_density = 2.2
    except Exception:
        pass
    # soft clouds: noise projected on a sky plane
    tc = node(N, 'ShaderNodeNewGeometry', (-900, -200))
    neg = node(N, 'ShaderNodeVectorMath', (-800, -200))
    neg.operation = 'SCALE'
    neg.inputs['Scale'].default_value = -1.0
    L.new(tc.outputs['Incoming'], neg.inputs[0])
    sep = node(N, 'ShaderNodeSeparateXYZ', (-700, -200))
    L.new(neg.outputs[0], sep.inputs[0])
    zz = math_node(N, L, 'ADD', math_node(N, L, 'MAXIMUM', sep.outputs[2], 0.0), 0.08)
    cv = node(N, 'ShaderNodeCombineXYZ', (-300, -200))
    L.new(math_node(N, L, 'DIVIDE', sep.outputs[0], zz), cv.inputs[0])
    L.new(math_node(N, L, 'DIVIDE', math_node(N, L, 'MULTIPLY', sep.outputs[1], 1.6), zz), cv.inputs[1])
    cn = node(N, 'ShaderNodeTexNoise', (-100, -200), **{'Scale': 0.55, 'Detail': 7.0, 'Roughness': 0.62})
    L.new(cv.outputs[0], cn.inputs['Vector'])
    ramp = node(N, 'ShaderNodeValToRGB', (150, -200))
    ramp.color_ramp.elements[0].position = 0.46
    ramp.color_ramp.elements[1].position = 0.7
    L.new(cn.outputs['Fac'], ramp.inputs[0])
    horizon = math_node(N, L, 'MINIMUM', math_node(N, L, 'MULTIPLY', sep.outputs[2], 4.0), 1.0)
    cl = math_node(N, L, 'MULTIPLY', math_node(N, L, 'MULTIPLY', ramp.outputs[0], math_node(N, L, 'MAXIMUM', horizon, 0.0)), 0.85)
    ccol = (1.0, 0.78, 0.6, 1) if golden else (0.9, 0.55, 0.45, 1)
    # cloud colour is the sky brightened and warmed (keeps exposure consistent)
    lum = math_node(N, L, 'MULTIPLY', sky.outputs[0], 1.0)
    cloudc = mix_rgb(N, L, 1.0, sky.outputs[0], (1.9, 1.55, 1.3, 1) if golden else (1.7, 1.0, 0.85, 1), 'MULTIPLY')
    cloudc = mix_rgb(N, L, 0.55, cloudc, lum, 'ADD')
    c = mix_rgb(N, L, cl, sky.outputs[0], cloudc)
    # below horizon: haze colour (never really seen: water covers)
    L.new(c, bg.inputs['Color'])
    if os.environ.get('SKYDBG'):
        L.new(cl, bg.inputs['Color'])
    bg.inputs['Strength'].default_value = 0.07 if golden else 0.03
    L.new(bg.outputs[0], out.inputs[0])
    return w


def setup_lights(stage=14):
    sc = bpy.context.scene
    sd = bpy.data.lights.new('SUN', 'SUN')
    sd.energy = 6.0
    sd.color = (1.0, 0.80, 0.58)
    sd.angle = math.radians(1.2)
    try:
        sd.shadow_maximum_resolution = 0.002
    except Exception:
        pass
    sun = bpy.data.objects.new('SUN', sd)
    COLL[14].objects.link(sun)
    sun.rotation_euler = SUN_DIR.to_track_quat('Z', 'Y').to_euler()
    sun['stage'] = 14
    sun['order'] = 1
    # torch light (rig boosts lights named *torch* at dusk)
    tl = bpy.data.lights.new('TORCH_light', 'POINT')
    tl.energy = 3000.0
    tl.color = (1.0, 0.62, 0.25)
    tl.shadow_soft_size = 1.2
    to = bpy.data.objects.new('TORCH_light', tl)
    COLL[14].objects.link(to)
    to.location = FOCUS['torch'] + Vector((0, -0.5, 0.3)) if 'torch' in FOCUS else Vector((-6.6, -0.6, Z0 + 44.5))
    to['stage'] = 14
    to['order'] = 2
    return sun, to


def setup_render(w=1080, h=1350, samples=64):
    sc = bpy.context.scene
    r = sc.render
    r.engine = 'BLENDER_EEVEE'
    r.resolution_x, r.resolution_y = int(w * ARGS.res), int(h * ARGS.res)
    r.resolution_percentage = 100
    e = sc.eevee
    e.taa_render_samples = samples
    e.use_shadows = True
    e.shadow_ray_count = 2
    e.shadow_step_count = 8
    try:
        e.use_raytracing = True
        e.ray_tracing_method = 'SCREEN'
        e.ray_tracing_options.resolution_scale = '2'
        e.use_fast_gi = True
        e.fast_gi_distance = 6.0
    except Exception as ex:
        log('eevee opt', ex)
    vs = sc.view_settings
    try:
        vs.view_transform = 'AgX'
        vs.look = 'AgX - Medium High Contrast'
    except Exception:
        try:
            vs.look = 'Medium High Contrast'
        except Exception:
            pass
    vs.exposure = 0.0
    r.film_transparent = False
    try:
        r.image_settings.media_type = 'IMAGE'
    except Exception:
        pass
    r.image_settings.file_format = 'PNG'


def make_camera(name, loc, target, lens=50, sensor=36):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.sensor_width = sensor
    cd.clip_start = 0.1
    cd.clip_end = 20000
    cam = bpy.data.objects.new(name, cd)
    bpy.context.scene.collection.objects.link(cam)
    cam.location = loc
    d = Vector(target) - Vector(loc)
    cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    return cam


def render_to(cam, path):
    sc = bpy.context.scene
    sc.camera = cam
    sc.render.filepath = path
    t = time.time()
    bpy.ops.render.render(write_still=True)
    log('rendered', os.path.basename(path), '%.1fs' % (time.time() - t))


def orbit_pos(target, az_deg, el_deg, dist):
    a, e = math.radians(az_deg), math.radians(el_deg)
    return Vector(target) + Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * dist


FOCUS = {}


def stage_head():
    V, F = build_head()
    rel = V - np.array(HEAD_C, np.float32)
    bvh = BVHTree.FromPolygons(V.tolist(), F.tolist())
    hit = bvh.ray_cast(HEAD_C + Vector((0, -6, -0.02)), Vector((0, 1, 0)))
    FOCUS['face'] = hit[0] if hit[0] is not None else HEAD_C + Vector((0, -1.55, 0))
    band = lambda C: np.clip(((C[:, 2] - HEAD_C.z + 5.6) / 1.4).astype(int), 0, 7)
    panelize('Head', V, F, 11, MATS['copper'], band, 6, center=(HEAD_C.x, HEAD_C.y), seg_offset=0.3)


TEST_VIEWS = {
    'face': lambda: (orbit_pos(HEAD_C + Vector((0, -1, 0.3)), -14, -3, 14), HEAD_C + Vector((0, -1, 0.3)), 85),
    'face_front': lambda: (orbit_pos(HEAD_C + Vector((0, -1, -0.5)), 0, 0, 30), HEAD_C + Vector((0, -1, 0)), 85),
    'face_side': lambda: (orbit_pos(HEAD_C + Vector((0, -0.5, -0.5)), -90, 0, 30), HEAD_C + Vector((0, -0.5, 0)), 85),
    'face_34': lambda: (orbit_pos(HEAD_C + Vector((0, -1, -0.5)), -35, 3, 30), HEAD_C + Vector((0, -1, 0)), 85),
    'front': lambda: (orbit_pos((0, 0, Z0 + 23), 0, 0, 110), (0, 0, Z0 + 23), 50),
    'side': lambda: (orbit_pos((0, 0, Z0 + 23), -90, 0, 110), (0, 0, Z0 + 23), 50),
    'side_r': lambda: (orbit_pos((0, 0, Z0 + 23), 90, 0, 110), (0, 0, Z0 + 23), 50),
    'back': lambda: (orbit_pos((0, 0, Z0 + 23), 180, 0, 110), (0, 0, Z0 + 23), 50),
    'q34': lambda: (orbit_pos((0, 0, Z0 + 23), -40, -8, 110), (0, 0, Z0 + 23), 50),
    'torch': lambda: (orbit_pos(FOCUS.get('torch', Vector((-6.5, -0.6, Z0 + 44))), 28, -12, 18),
                      FOCUS.get('torch', Vector((-6.5, -0.6, Z0 + 44))), 85),
    'upper': lambda: (orbit_pos((0, 0, Z0 + 33), -30, -5, 60), (-1, 0, Z0 + 33), 50),
    'hero': lambda: (orbit_pos((0, 0, 52), -38, 4, 210), (0, 0, 56), 50),
    'aerial': lambda: (orbit_pos((-20, 0, 0), -25, 38, 520), (-20, 0, 10), 35),
    'sky': lambda: (Vector((0, -300, 20)), Vector((-200, 200, 300)), 20),
    'skysun': lambda: (Vector((0, 0, 20)), Vector((-740, -620, 200)), 20),
    'low': lambda: (orbit_pos((0, 0, Z0 + 5), -30, 10, 45), (0, 0, Z0 + 4), 50),
}


def run_tests(views):
    os.makedirs(ARGS.testdir, exist_ok=True)
    setup_render(540, 675, 16)
    for v in views:
        loc, tgt, lens = TEST_VIEWS[v]()
        cam = make_camera('T_' + v, loc, tgt, lens)
        cam.data.sensor_fit = 'VERTICAL'
        cam.data.sensor_height = 24
        render_to(cam, os.path.join(ARGS.testdir, v + '.png'))




# =================================================================== 07  ROBE + CLOAK (lofted cross-sections)
#   statue-relative z; theta=0 front (-Y), +90 = her left (+X)
ROBE_Z = [0.42, 1.5, 4.0, 8.0, 11.0, 14.0, 17.0, 20.0, 22.5, 24.8, 26.5, 28.0, 29.0, 29.7, 30.3]
ROBE_A = [v * (1.13 if i < 12 else 1.06) for i, v in enumerate([4.45, 4.35, 4.25, 4.3, 4.4, 4.45, 4.55, 4.55, 4.5, 4.5, 4.45, 4.25, 3.3, 2.0, 1.0])]
ROBE_F = [v * (1.07 if i < 12 else 1.0) for i, v in enumerate([3.9, 3.7, 3.4, 3.35, 3.45, 3.2, 3.05, 3.0, 2.95, 3.0, 2.8, 2.5, 2.0, 1.45, 0.9])]
ROBE_B = [v * (1.07 if i < 12 else 1.0) for i, v in enumerate([3.75, 3.6, 3.5, 3.4, 3.3, 3.3, 3.3, 3.2, 3.1, 3.0, 2.9, 2.7, 2.2, 1.55, 1.0])]
ROBE_CX = [0.15, 0.15, 0.05, -0.05, -0.15, -0.3, -0.42, -0.45, -0.35, -0.2, -0.1, 0, 0, 0, 0]
ROBE_CY = [-0.2, -0.15, -0.05, 0, 0, 0.05, 0.1, 0.15, 0.2, 0.25, 0.28, 0.3, 0.3, 0.25, 0.2]
PALLA_UP = [(-180, 31.5), (-150, 31.5), (-125, 26.5), (-100, 21.2), (-75, 19.8), (-40, 22.4), (0, 25.0),
            (30, 27.4), (50, 29.3), (62, 31.5), (180, 31.5)]
PALLA_LO = [(-180, 4.2), (-150, 4.8), (-122, 9.0), (-100, 14.5), (-80, 16.8), (-60, 15.6), (-30, 12.6),
            (0, 9.8), (14, 7.6), (24, 5.6), (34, 7.4), (50, 9.0), (75, 8.2), (100, 6.0), (130, 4.6)]


def fold(t):
    """classical fold profile: rounded ridges, sharp narrow valleys. in [-1, 1]"""
    return 2.0 * np.abs(np.sin(t * 0.5)) ** 0.55 - 1.0


def robe_disp(T, Z):
    deg = np.degrees(T)
    s = T * 4.2
    ad = np.abs(deg)
    D = np.zeros_like(Z)
    # ---- stola: vertical folds down the legs (irregular spacing via phase warp), piling at the hem
    a_st = np.interp(Z, [0.42, 1.2, 4, 10, 16, 22, 31], [0.5, 0.42, 0.36, 0.3, 0.22, 0.13, 0.07])
    var = (0.62 + 0.38 * np.sin(0.61 * s + 1.3)) * (0.85 + 0.15 * np.sin(0.21 * Z + s))
    t_st = 2 * np.pi * s / 1.7 + 1.3 * np.sin(0.47 * s + 0.6) + 0.5 * np.sin(0.23 * Z + 0.4 * s)
    D += a_st * var * fold(t_st)
    D += 0.25 * a_st * fold(2 * np.pi * s / 0.8 + 2.0 * np.sin(0.9 * s) + 0.8 * np.sin(0.4 * Z))
    # ---- palla (cloak) band: thickness step + rolled hems + own folds
    zl0 = pinterp(deg, PALLA_LO)
    zl = zl0 + 0.35 * np.sin(2 * np.pi * s / 2.3 + 1.2 * np.sin(0.5 * s)) * sstep(130, 60, ad)
    zu = pinterp(deg, PALLA_UP)
    m_p = sstep(zl - 0.07, zl + 0.07, Z) * (1 - sstep(zu - 0.09, zu + 0.09, Z))
    wd = sstep(115, 70, ad) * sstep(zl + 0.3, zl + 3.5, Z)          # 1 = diagonal drape (front), 0 = hanging
    a_p = np.interp(Z - zl, [0, 1.5, 6, 14], [0.42, 0.4, 0.32, 0.24])
    a_p = a_p * (0.75 + 0.25 * np.sin(0.45 * s + 0.3 * Z)) * np.interp(zu - Z, [0, 1.0, 3], [0.3, 0.7, 1.0])
    psi = np.arctan2(Z - 30.0, s - 4.2)
    f_diag = 0.8 * fold(psi * 12.5 + 1.5 * np.sin(0.42 * _len(Z - 30.0, s - 4.2) + psi * 3) + 1.1 * np.sin(psi * 5)) \
        + 0.3 * fold(psi * 31.0 + 2.0 * np.sin(psi * 11 + 0.2 * Z))
    f_hang = fold(2 * np.pi * s / 1.9 + 1.2 * np.sin(0.5 * s + 0.15 * Z) + 0.3 * np.sin(0.4 * Z))
    pal = 0.34 + a_p * (wd * f_diag + (1 - wd) * f_hang)
    D = D * (1 - m_p) + m_p * pal
    D += 0.11 * np.exp(-((Z - zl - 0.1) / 0.11) ** 2)                 # rolled lower hem
    D += 0.14 * np.exp(-((Z - zu + 0.16) / 0.15) ** 2) * (zu < 31)    # rolled upper edge
    # ---- chest: chiton folds radiating from the raised right shoulder
    chest = (1 - m_p) * sstep(19, 22, Z) * sstep(110, 60, ad)
    D += chest * 0.08 * fold(2 * np.pi * (Z + 0.85 * s) / 1.3 + 1.2 * np.sin(0.7 * s))
    # ---- body forms under the cloth
    D += 0.55 * gauss2(deg, Z, 27, 24.9, 16, 1.5) + 0.5 * gauss2(deg, Z, -27, 24.7, 16, 1.4)    # bust
    D += 0.22 * gauss2(deg, Z, 0, 19.5, 35, 2.0)                       # belly
    D += 0.55 * gauss2(deg, Z, 17, 10.8, 22, 3.4)                      # left knee striding forward
    D += 0.30 * gauss2(deg, Z, 14, 4.5, 25, 3.0)                       # left shin
    D += 0.38 * gauss2(deg, Z, -165, 5.0, 30, 4.0)                     # right leg back
    D += 0.35 * gauss2(deg, Z, -82, 20.6, 18, 1.7)                     # bunched robe at right hip
    D += 0.22 * gauss2(ad, Z, 150, 26.2, 20, 1.8)                      # shoulder blades
    D += 0.35 * gauss2(deg, Z, -88, 28.2, 22, 1.1)                     # right shoulder (raised arm)
    D += 0.15 * sstep(0.9, 0.42, Z)                                    # hem flare
    D += 0.06 * np.sin(0.9 * s + 0.4 * Z) * np.sin(0.3 * Z + 2.1)
    D *= np.interp(Z, [28.5, 30.0], [1.0, 0.25])
    return D


def build_robe(NZ=400, NA=560):
    t = time.time()
    zs = np.linspace(ROBE_Z[0], ROBE_Z[-1], NZ)
    th = np.linspace(-np.pi, np.pi, NA, endpoint=False)
    Zg, Tg = np.meshgrid(zs, th, indexing='ij')
    a = np.interp(zs, ROBE_Z, ROBE_A)[:, None]
    f = np.interp(zs, ROBE_Z, ROBE_F)[:, None]
    b = np.interp(zs, ROBE_Z, ROBE_B)[:, None]
    cx = np.interp(zs, ROBE_Z, ROBE_CX)[:, None]
    cy = np.interp(zs, ROBE_Z, ROBE_CY)[:, None]
    n = 2.35
    st, ct = np.sin(Tg), np.cos(Tg)
    X = a * np.sign(st) * np.abs(st) ** (2 / n) + cx
    d = np.where(ct > 0, f, b)
    Y = -d * np.sign(ct) * np.abs(ct) ** (2 / n) + cy
    # 2D outward normals of each ring
    dX = np.roll(X, -1, 1) - np.roll(X, 1, 1)
    dY = np.roll(Y, -1, 1) - np.roll(Y, 1, 1)
    nx_, ny_ = dY, -dX
    ln = np.sqrt(nx_ ** 2 + ny_ ** 2) + 1e-9
    # orientation check: normal should point away from centre
    sgn = np.sign(((X - cx) * nx_ + (Y - cy) * ny_).sum())
    nx_, ny_ = sgn * nx_ / ln, sgn * ny_ / ln
    D = robe_disp(Tg, Zg)
    X = X + nx_ * D
    Y = Y + ny_ * D
    V = np.stack([X, Y, Zg], -1).reshape(-1, 3)
    idx = np.arange(NZ * NA).reshape(NZ, NA)
    q = np.stack([idx[:-1, :], idx[:-1, np.r_[1:NA, 0]], idx[1:, np.r_[1:NA, 0]], idx[1:, :]], -1).reshape(-1, 4)
    # caps: top fan (as quads of degenerate tris avoided: use a centre ring)
    top_c = len(V)
    V = np.vstack([V, [[0, 0.2, ROBE_Z[-1] + 0.15]], [[0.15, -0.05, ROBE_Z[0] - 0.02]]])
    tri_top = np.stack([idx[-1, :], idx[-1, np.r_[1:NA, 0]], np.full(NA, top_c), np.full(NA, top_c)], -1)
    tri_bot = np.stack([idx[0, np.r_[1:NA, 0]], idx[0, :], np.full(NA, top_c + 1), np.full(NA, top_c + 1)], -1)
    F = np.vstack([q, tri_top, tri_bot])
    # orientation: make quads face outward (check with a mid-height face)
    V = V.astype(np.float32)
    k = (NZ // 2) * (NA - 1)
    fc = V[F[k]].mean(0)
    fn = np.cross(V[F[k][1]] - V[F[k][0]], V[F[k][3]] - V[F[k][0]])
    if fn[0] * fc[0] + fn[1] * fc[1] < 0:
        F = F[:, ::-1]
    V[:, 2] += Z0
    log('robe', len(V), 'verts %.1fs' % (time.time() - t))
    return V, F


def tri_fix(F):
    """turn degenerate quads (last two equal) into triangles list"""
    return [list(f[:3]) if f[2] == f[3] else list(f) for f in F]


def stage_robe():
    V, F = build_robe()
    band = lambda C: np.clip(((C[:, 2] - Z0 - 0.42) / 2.15).astype(int), 0, 13)
    objs = panelize('Robe', V, F, 7, MATS['copper'], band, 12, seg_offset=0.15,
                    stage_fn=lambda b: 6 if b == 0 else 7)
    # stage-6 hem panels come after the feet in the reveal
    for o in objs:
        if o['stage'] == 6:
            o['order'] = 100 + o['order']


# =================================================================== statue anchor points (statue-relative)
def SR(x, y, z):
    return Vector((x, y, z + Z0))


R_SH, R_EL, R_WR = Vector((-4.35, 0.25, 28.0)), Vector((-5.4, -0.1, 34.0)), Vector((-6.3, -0.45, 38.6))
R_UF = (R_WR - R_EL).normalized()
R_HAND = R_WR + R_UF * 0.75
TORCH_U = Vector((-0.12, -0.04, 1.0)).normalized()
TAB_C = Vector((5.6, -0.95, 21.6))
TAB_L = Vector((0.15, 0.05, 1.0)).normalized()
_n0 = Vector((0.77, -0.64, 0.0))
TAB_N = (_n0 - TAB_L * _n0.dot(TAB_L)).normalized()
TAB_W = TAB_N.cross(TAB_L).normalized()          # across the slab
if TAB_W.x < 0:
    TAB_W = -TAB_W
TAB_HALF = (3.595, 2.07, 0.305)                  # 7.19 x 4.14 x 0.61 m


def arm_frame(a, b):
    u = (b - a).normalized()
    return frame_from(u)


def sleeve_prim(a, b, r0, r1, nf=7, amp=0.16, rings=2.5, droop=None):
    a, b = np.array(a, np.float32), np.array(b, np.float32)
    u, v, w = frame_from(Vector(b - a))
    L = float(np.linalg.norm(b - a))

    def f(X, Y, Z):
        px, py, pz = X - a[0], Y - a[1], Z - a[2]
        tt = (px * u[0] + py * u[1] + pz * u[2]) / L
        t = np.clip(tt, 0, 1)
        rx, ry, rz = px - tt * L * u[0], py - tt * L * u[1], pz - tt * L * u[2]
        dist = _len(rx, ry, rz)
        ang = np.arctan2(rx * w[0] + ry * w[1] + rz * w[2], rx * v[0] + ry * v[1] + rz * v[2])
        R = r0 + (r1 - r0) * t + amp * fold(ang * nf + 2.5 * t + 0.8 * np.sin(3 * ang)) \
            + 0.12 * np.sin(t * np.pi * 2 * rings) * (1 - t)
        d = np.where(tt < 0, _len(px, py, pz) - R, dist - R)
        return np.maximum(d, (tt - 1) * L)
    m = max(r0, r1) + amp + 0.2
    return f, np.minimum(a, b) - m, np.maximum(a, b) + m


# =================================================================== 09  RIGHT ARM + HAND (SDF)
def build_right_arm(h=0.04):
    S = SDF((-9.0, -2.9, Z0 + 24.6), (-2.1, 2.9, Z0 + 41.0), h)
    sh, el, wr = SR(*R_SH[:2], R_SH.z), SR(*R_EL[:2], R_EL.z), SR(*R_WR[:2], R_WR.z)
    U = S.union
    ua = (el - sh).normalized()
    # bare arm: deltoid, biceps, elbow, forearm (soft blends, no lumps)
    U(P.capsule(sh, el, 1.35, 1.05))
    U(P.ellipsoid(sh + ua * 3.0 + Vector((0.05, -0.25, 0)), (0.7, 0.62, 2.0),
                  R=np.array(arm_frame(sh, el)).T), 0.8)
    U(P.ellipsoid(el, (0.98, 0.98, 0.98)), 0.5)
    U(P.capsule(el, wr, 1.0, 0.64), 0.45)
    fa = (wr - el).normalized()
    U(P.ellipsoid(el + fa * 1.2, (0.55, 0.5, 1.4), R=np.array(arm_frame(el, wr)).T), 0.8)
    # sleeve: loose chiton sleeve slid down onto the shoulder, deep folds, drooping cuff
    s0 = sh - ua * 0.7 + Vector((0.2, 0.05, -0.3))
    s1 = sh + ua * 2.5
    U(sleeve_prim(s0, s1, 2.15, 1.65, nf=6, amp=0.24, rings=0.0), 0.4)
    cuff_axis = (s1 - s0).normalized() + Vector((0.25, 0.0, 0.0))
    U(P.torus(s1 + Vector((-0.15, 0, -0.15)), cuff_axis, 1.55, 0.17), 0.15)
    U(P.capsule(s0 + Vector((-0.6, 0.2, -0.4)), s0 + Vector((-0.7, 0.3, -3.0)), 0.9, 0.5), 0.6)   # hanging drape
    # ---- fist around the torch handle
    H = SR(*R_HAND[:2], R_HAND.z)
    ut = TORCH_U
    o = (Vector((-0.75, -0.66, 0)) - ut * Vector((-0.75, -0.66, 0)).dot(ut)).normalized()   # back of hand
    wv = ut.cross(o)
    rh = 0.5
    palm_c = H + o * (rh + 0.22) - ut * 0.05
    U(P.rbox(palm_c, (0.85, 0.26, 0.72), axes=[tuple(ut), tuple(o), tuple(wv)], rr=0.2), 0.3)
    U(P.capsule(wr, palm_c - ut * 0.5, 0.6, 0.55), 0.3)
    for i, (dt, rf) in enumerate(((-0.55, 0.2), (-0.17, 0.215), (0.2, 0.21), (0.55, 0.185))):
        pts = []
        for ang, rr in ((25, rh + 0.38), (95, rh + 0.21), (175, rh + 0.2), (245, rh + 0.21), (290, rh + 0.24)):
            a = math.radians(ang)
            pts.append(H + ut * dt + (o * math.cos(a) + wv * math.sin(a)) * rr)
        for p0, p1 in zip(pts[:-1], pts[1:]):
            U(P.capsule(p0, p1, rf, rf * 0.95), 0.06)
        U(P.ellipsoid(pts[0], (rf * 1.2, rf * 1.2, rf * 1.2)), 0.05)       # knuckle
    th = [H - ut * 0.55 + (o * math.cos(math.radians(a)) + wv * math.sin(math.radians(a))) * r
          for a, r in ((-35, rh + 0.4), (-85, rh + 0.3), (-130, rh + 0.25))]
    th[2] = th[2] + ut * 0.45
    U(P.capsule(th[0], th[1], 0.3, 0.26), 0.15)
    U(P.capsule(th[1], th[2], 0.26, 0.21), 0.06)
    # keep the handle hole clean
    S.sub(P.capsule(H - ut * 1.5, H + ut * 1.5, rh - 0.02), 0.04)
    V, F = S.mesh(2)
    return V, F


def stage_right_arm():
    V, F = build_right_arm()
    ax = np.array(R_SH + Vector((0, 0, Z0)), np.float32)
    u = np.array((R_HAND - R_SH).normalized(), np.float32)
    band = lambda C: np.clip((((C - ax) @ u) / 2.0 + 1).astype(int), 0, 7)
    # angular segments around the arm axis
    objs = panelize('RightArm', V, F, 9, MATS['copper'], band, 4, center=(-5.4, 0.0))
    for o in objs:
        o['order'] = o['band'] * 10 + o['segment']


# =================================================================== 08  LEFT ARM + TABLET
def build_left_arm(h=0.04):
    S = SDF((2.2, -3.8, Z0 + 12.0), (8.0, 3.2, Z0 + 29.6), h)
    U = S.union
    sh, el = SR(4.4, 0.35, 27.4), SR(5.3, 0.9, 20.0)
    hand = Z0v(TAB_C - TAB_L * 1.9 - TAB_W * 1.95 - TAB_N * 0.2)
    wr = hand + Vector((0.1, 0.9, -0.5))
    # upper arm under the cloak (palla over the left shoulder, heavy folds)
    U(sleeve_prim(sh + Vector((0, 0, 0.6)), el, 1.6, 1.35, nf=5, amp=0.22, rings=1.0), 0.4)
    U(P.capsule(el, wr, 1.0, 0.62), 0.4)
    # cloak cascade hanging from the forearm (seen beside the tablet)
    def cascade(X, Y, Z):
        c = np.array(Z0v(Vector((5.55, 0.1, 16.3))), np.float32)
        x, y, z = X - c[0], Y - c[1], Z - c[2]
        bot = -3.2 + 0.9 * np.abs(y - 0.3)           # pointed hem
        dz = np.maximum(bot - z, z - 3.4)
        wx = 0.42 + 0.22 * fold(2 * np.pi * y / 0.9 + 0.6 * np.sin(1.5 * z)) * np.clip((3.4 - z) / 3, 0.3, 1)
        dx = np.abs(x) - wx
        dy = np.abs(y) - 1.6
        return np.maximum(np.maximum(dx, dy), dz)
    U((cascade, np.array(Z0v(Vector((4.3, -2.2, 11.8)))), np.array(Z0v(Vector((6.8, 2.4, 20.5))))), 0.3)
    # hand: palm behind the slab, fingers curling over the inner edge onto the inscribed face
    tl, tw, tn = TAB_L, TAB_W, TAB_N
    U(P.rbox(hand - tn * 0.45 + tw * 0.4, (0.75, 0.75, 0.26), axes=[tuple(tl), tuple(tw), tuple(tn)], rr=0.2), 0.25)
    U(P.capsule(wr, hand - tn * 0.45, 0.62, 0.5), 0.3)
    edge = hand - tw * 0.18
    for i, dl in enumerate((-0.6, -0.2, 0.2, 0.58)):
        rf = 0.2 - 0.015 * abs(i - 1.5)
        p0 = edge - tn * 0.5 + tl * dl
        p1 = edge - tw * 0.25 + tn * 0.05 + tl * dl
        p2 = edge + tw * 0.35 + tn * (TAB_HALF[2] + 0.42 + 0.17) + tl * dl
        p3 = edge + tw * (1.05 + 0.15 * (i % 2)) + tn * (TAB_HALF[2] + rf - 0.03) + tl * dl
        U(P.capsule(p0, p1, rf, rf), 0.05)
        U(P.capsule(p1, p2, rf, rf * 0.95), 0.05)
        U(P.capsule(p2, p3, rf * 0.95, rf * 0.85), 0.05)
    # do not intersect the tablet slab
    S.sub(P.rbox(Z0v(TAB_C), (TAB_HALF[0] + 0.02, TAB_HALF[1] + 0.02, TAB_HALF[2] + 0.02),
                 axes=[tuple(TAB_L), tuple(TAB_W), tuple(TAB_N)], rr=0.08), 0.03)
    return S.mesh(2)


def Z0v(v):
    return Vector((v.x, v.y, v.z + Z0))


# ---- stroke-built Roman capitals (no font files): glyph = list of (polyline, weight)
def _arc(cx, cy, r, a0, a1, n=10):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


THICK, THIN = 0.15, 0.065
GLYPHS = {
    'I': (0.3, [([(0.15, 0), (0.15, 1)], THICK)]),
    'V': (0.72, [([(0.0, 1), (0.36, 0)], THICK), ([(0.36, 0), (0.72, 1)], THIN)]),
    'X': (0.68, [([(0.02, 1), (0.66, 0)], THICK), ([(0.02, 0), (0.66, 1)], THIN)]),
    'L': (0.58, [([(0.08, 1), (0.08, 0)], THICK), ([(0.08, 0.03), (0.58, 0.03)], THIN)]),
    'Y': (0.68, [([(0.0, 1), (0.34, 0.5)], THICK), ([(0.68, 1), (0.34, 0.5)], THIN), ([(0.34, 0.5), (0.34, 0)], THICK)]),
    'M': (0.9, [([(0.05, 0), (0.1, 1)], THIN), ([(0.1, 1), (0.45, 0)], THICK), ([(0.45, 0), (0.8, 1)], THIN),
                ([(0.8, 1), (0.85, 0)], THICK)]),
    'J': (0.45, [([(0.32, 1), (0.32, 0.22)] + _arc(0.17, 0.22, 0.15, 0, -170, 6), THICK)]),
    'U': (0.7, [([(0.08, 1), (0.08, 0.32)] + _arc(0.35, 0.32, 0.27, 180, 360, 10), THICK),
                ([(0.62, 0.32), (0.62, 1)], THIN)]),
    'C': (0.8, [(_arc(0.47, 0.5, 0.47, 50, 310, 16), THICK)]),
    'D': (0.82, [([(0.08, 0), (0.08, 1)], THICK), ([(0.08, 0.98), (0.32, 0.98)] + _arc(0.32, 0.5, 0.48, 90, -90, 14)
                                                    + [(0.08, 0.02)], THICK)]),
}
SERIF_ENDS = {'I': 2, 'V': 0, 'X': 0, 'L': 0, 'Y': 0, 'M': 0, 'J': 0, 'U': 0, 'C': 0, 'D': 0}


def text_mesh(lines, height, origin, ax_x, ax_y, ax_n, depth=0.07, spacing=0.14, line_gap=1.55):
    mb = MB()
    widths = [sum(GLYPHS[c][0] + spacing if c != ' ' else 0.45 for c in ln) - spacing for ln in lines]
    for li, ln in enumerate(lines):
        x = -widths[li] / 2
        yb = (len(lines) - 1) * line_gap / 2 - li * line_gap - 0.5
        for ch in ln:
            if ch == ' ':
                x += 0.45
                continue
            wdt, strokes = GLYPHS[ch]
            for poly, wgt in strokes:
                for (x0, y0), (x1, y1) in zip(poly[:-1], poly[1:]):
                    p0 = Vector((x + x0, yb + y0))
                    p1 = Vector((x + x1, yb + y1))
                    _glyph_seg(mb, p0, p1, wgt, height, origin, ax_x, ax_y, ax_n, depth)
                # serifs on stroke ends lying on base/cap line
                for (px, py) in (poly[0], poly[-1]):
                    if abs(py) < 0.05 or abs(py - 1) < 0.05:
                        yy = 0.0 if py < 0.5 else 1.0
                        _glyph_seg(mb, Vector((x + px - 0.13, yb + yy + (0.02 if yy == 0 else -0.02))),
                                   Vector((x + px + 0.13, yb + yy + (0.02 if yy == 0 else -0.02))), 0.045,
                                   height, origin, ax_x, ax_y, ax_n, depth)
            x += wdt + spacing
    return mb


def _glyph_seg(mb, p0, p1, wgt, H, O, ax, ay, an, depth):
    d = p1 - p0
    if d.length < 1e-6:
        return
    t = d.normalized()
    nrm = Vector((-t.y, t.x))
    pts = []
    for p in (p0 - t * wgt * 0.25, p1 + t * wgt * 0.25):
        for sgn in (-1, 1):
            q = p + nrm * sgn * wgt / 2
            pts.append(q)
    quad = [pts[0], pts[2], pts[3], pts[1]]
    V = []
    for zz in (0.0, depth):
        for q in quad:
            V.append(O + ax * (q.x * H) + ay * (q.y * H) + an * zz)
    mb.add(V, [[0, 1, 2, 3][::-1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]])


def stage_left_arm():
    V, F = build_left_arm()
    ax = np.array(SR(4.4, 0.35, 27.4), np.float32)
    band = lambda C: np.clip(((ax[2] - C[:, 2]) / 2.4).astype(int), 0, 6)
    objs = panelize('LeftArm', V, F, 8, MATS['copper'], band, 4, center=(5.5, 0.0))
    for o in objs:
        o['order'] = o['band'] * 10 + o['segment']
    # tablet slab with bevelled edges
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * 2 * TAB_HALF[1], v.co.y * 2 * TAB_HALF[2], v.co.z * 2 * TAB_HALF[0]))
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.09, segments=3, affect='EDGES')
    me = bpy.data.meshes.new('Tablet')
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = False
    tab = add_obj('Tablet', me, 8, MATS['copper'], order=200)
    M = Matrix((TAB_W, -TAB_N, TAB_L)).transposed()   # local x->W, y->-N (face at -y), z->L
    tab.matrix_world = Matrix.Translation(Z0v(TAB_C)) @ M.to_4x4()
    # raised border frame on the face + inscription JULY IV / MDCCLXXVI along the long axis
    face_o = Z0v(TAB_C) + TAB_N * TAB_HALF[2]
    mb = MB()
    for sgn in (-1, 1):
        mb.beam(face_o + TAB_W * sgn * 1.85 - TAB_L * 3.38 + TAB_N * 0.02, face_o + TAB_W * sgn * 1.85 + TAB_L * 3.38 + TAB_N * 0.02, 0.1, 0.1)
        mb.beam(face_o + TAB_L * sgn * 3.38 - TAB_W * 1.85 + TAB_N * 0.02, face_o + TAB_L * sgn * 3.38 + TAB_W * 1.85 + TAB_N * 0.02, 0.1, 0.1)
    add_obj('Tablet_frame', mb.mesh('Tablet_frame'), 8, MATS['copper'], order=201)
    tm = text_mesh(['JULY IV', 'MDCCLXXVI'], 0.62, face_o + TAB_W * 0.15, TAB_L, -TAB_W, TAB_N)
    add_obj('Tablet_inscription', tm.mesh('Tablet_inscription'), 8, MATS['copper'], order=202)
    FOCUS['tablet'] = face_o


# =================================================================== 06  FEET, SHACKLE, CHAIN, BASE
def build_feet(h=0.035):
    S = SDF((-3.6, -6.2, Z0 + 0.2), (3.4, 6.6, Z0 + 3.6), h)
    U = S.union
    # left foot forward (toes out from under the hem)
    U(P.ellipsoid(SR(1.6, -3.5, 0.95), (1.25, 2.3, 0.62)))
    U(P.rbox(SR(1.65, -4.15, 0.52), (1.4, 1.8, 0.1), rr=0.08), 0.1)
    for i, (x, ln, r) in enumerate(((0.85, 1.35, 0.34), (1.36, 1.3, 0.27), (1.8, 1.2, 0.25), (2.17, 1.05, 0.23), (2.48, 0.85, 0.21))):
        a = SR(x, -4.55, 0.75)
        b = SR(x + 0.08 * i, -4.55 - ln, 0.62 + r * 0.25)
        U(P.capsule(a, b, r, r * 0.92), 0.08)
        U(P.ellipsoid(b + Vector((0, 0.05, 0.02)), (r * 0.95, r * 0.8, r * 0.82)), 0.05)   # toe tip
    # right foot behind, heel raised
    U(P.capsule(SR(-1.85, 1.6, 0.7), SR(-2.1, 5.0, 1.85), 0.66, 0.56))
    U(P.ellipsoid(SR(-2.12, 5.3, 2.05), (0.6, 0.55, 0.55)), 0.3)
    U(P.capsule(SR(-1.95, 4.8, 2.4), SR(-1.9, 3.6, 3.6), 0.7, 0.85), 0.4)                    # ankle into the robe
    sole0, sole1 = SR(-1.85, 0.6, 0.48), SR(-2.15, 5.5, 1.45)
    U(P.capsule(sole0, sole1, 0.12, 0.12), 0.05)
    return S.mesh(2)


def chain_link(mb, c, d, up, L=0.95, R=0.3, r=0.1, seg=14, rs=6, broken=False):
    """oval chain link centred at c, long axis d, plane normal up"""
    d, up = Vector(d).normalized(), Vector(up).normalized()
    side = up.cross(d).normalized()
    ring = []
    n_seg = seg if not broken else seg - 3
    for i in range(n_seg + (1 if broken else 0)):
        a = 2 * math.pi * i / seg
        straight = (L / 2 - R)
        p = d * (math.cos(a) * R + math.copysign(straight, math.cos(a))) + side * math.sin(a) * R
        tan = (d * -math.sin(a) + side * math.cos(a)).normalized()
        nrm = tan.cross(up).normalized()
        ring.append([Vector(c) + p + (nrm * math.cos(b) + up * math.sin(b)) * r
                     for b in [2 * math.pi * j / rs for j in range(rs)]])
    V = [v for rg in ring for v in rg]
    F = []
    nr = len(ring)
    for i in range(nr if not broken else nr - 1):
        i2 = (i + 1) % nr
        for j in range(rs):
            F.append([i * rs + j, i * rs + (j + 1) % rs, i2 * rs + (j + 1) % rs, i2 * rs + j])
    mb.add(V, F)


def stage_feet():
    # copper base plate under the feet
    mb = MB()
    mb.frustum(Z0 - 0.02, Z0 + 0.42, 6.25, 6.25, 6.1, 6.1)
    add_obj('StatueBasePlate', mb.mesh('StatueBasePlate'), 6, MATS['copper'], order=1)
    V, F = build_feet()
    band = lambda C: np.zeros(len(C), int)
    objs = panelize('Feet', V, F, 6, MATS['copper'], band, 2, center=(0, 0))
    for o in objs:
        o['order'] = 10 + o['segment']
    # broken chain: emerges from under the hem between the feet and runs to the front-right
    mb = MB()
    path = [SR(-0.2, -3.6, 0.55), SR(-0.5, -4.4, 0.55), SR(-0.9, -5.1, 0.55), SR(-1.5, -5.6, 0.55),
            SR(-2.2, -5.8, 0.55), SR(-2.9, -5.6, 0.55)]
    for i, (p0, p1) in enumerate(zip(path[:-1], path[1:])):
        c = (p0 + p1) / 2
        up = Vector((0, 0, 1)) if i % 2 == 0 else (p1 - p0).cross(Vector((0, 0, 1))).normalized()
        chain_link(mb, c + Vector((0, 0, 0.0 if i % 2 == 0 else 0.22)), p1 - p0, up, L=1.0, R=0.3, r=0.1,
                   broken=(i == len(path) - 2))
    add_obj('Chain', mb.mesh('Chain', smooth=True), 6, MATS['copper'], order=20)
    FOCUS['feet'] = (path[1] + path[2]) / 2 + Vector((0, 0, 0.1))
    # broken shackle (open ring) beside the left foot
    mb = MB()
    chain_link(mb, SR(0.2, -5.5, 0.5), Vector((1, 0.3, 0)), Vector((0.15, -0.1, 1)), L=1.5, R=0.7, r=0.16,
               seg=20, rs=8, broken=True)
    add_obj('Shackle', mb.mesh('Shackle', smooth=True), 6, MATS['copper'], order=21)


# =================================================================== 10  TORCH + FLAME
def torch_frame():
    H = Z0v(R_HAND)
    u, v, w = frame_from(TORCH_U)
    M = Matrix((v, w, u)).transposed().to_4x4()
    return H, M


def build_flame(h=0.03):
    S = SDF((-1.8, -1.8, -0.4), (1.8, 1.8, 4.4), h)
    U = S.union
    U(P.ellipsoid((0, 0, 1.0), (1.1, 1.0, 1.25)))
    U(P.capsule((0, 0, 1.3), (0.25, -0.1, 2.5), 0.85, 0.5), 0.4)
    U(P.capsule((0.25, -0.1, 2.5), (0.05, 0.15, 3.75), 0.5, 0.06), 0.3)
    for k in range(7):
        a = 2 * math.pi * k / 7 + 0.4
        a2 = a + 0.5
        hgt = 1.9 + 0.45 * (k % 3)
        U(P.capsule((0.55 * math.cos(a), 0.55 * math.sin(a), 0.5),
                    (1.08 * math.cos(a2), 1.08 * math.sin(a2), hgt), 0.42, 0.05), 0.28)

    def ripples(X, Y, Z):
        a = np.arctan2(Y, X)
        return -0.06 * np.sin(5 * a + 2.5 * Z) - 0.03 * np.sin(11 * a - 4 * Z)
    S.displace(ripples)
    S.sub(P.ellipsoid((0, 0, -1.2), (3, 3, 1.25)), 0.1)
    return S.mesh(2)


def stage_torch():
    H, M = torch_frame()
    u = TORCH_U
    mb = MB()
    # fluted handle below and above the fist, ornamental knob at the bottom
    prof = [(0.12, -2.3), (0.38, -2.25), (0.55, -2.0), (0.62, -1.7), (0.5, -1.45), (0.58, -1.35), (0.5, -1.2),
            (0.46, -1.0), (0.46, 1.0), (0.52, 1.1), (0.52, 1.3), (0.46, 1.4), (0.5, 1.6)]
    V, F = _fluted_lathe(prof, 48, 16, 0.035)
    mb.add([H + M.to_3x3() @ Vector(v) for v in V], F)
    add_obj('Torch_handle', mb.mesh('Torch_handle', smooth=True), 10, MATS['copper'], order=1)
    # cup with decorative ring and ribs beneath, gallery floor
    mb = MB()
    prof = [(0.5, 1.55), (0.62, 1.6), (0.66, 1.72), (0.6, 1.82), (0.7, 1.9), (0.95, 2.1), (1.35, 2.35), (1.75, 2.55),
            (2.05, 2.72), (2.18, 2.82), (2.2, 2.98), (2.05, 3.02), (0.3, 3.0)]
    mb.lathe(prof, 64, c=H, M=M)
    for k in range(24):
        a = 2 * math.pi * k / 24
        d = Vector((math.cos(a), math.sin(a), 0))
        p0 = H + M.to_3x3() @ (d * 0.75 + Vector((0, 0, 1.95)))
        p1 = H + M.to_3x3() @ (d * 2.0 + Vector((0, 0, 2.74)))
        mb.beam(p0, p1, 0.08, 0.14)
    add_obj('Torch_cup', mb.mesh('Torch_cup', smooth=True), 10, MATS['copper'], order=2)
    # gallery railing: arched openwork, instanced segments
    seg_me = _rail_segment_mesh()
    nrail = 20
    rail = MB()
    sv = [Vector(v.co) for v in seg_me.vertices]
    sf = [list(p.vertices) for p in seg_me.polygons]
    for k in range(nrail):
        R = Matrix.Rotation(2 * math.pi * k / nrail, 4, 'Z')
        T = Matrix.Translation(H) @ M @ R @ Matrix.Translation((2.08, 0, 2.98))
        rail.add([T @ v for v in sv], sf)
    add_obj('Torch_railing', rail.mesh('Torch_railing'), 10, MATS['copper'], order=10)
    # gold flame
    V, F = build_flame()
    me = np_mesh('Torch_flame', [H + M.to_3x3() @ Vector(v) + M.to_3x3() @ Vector((0, 0, 2.9)) for v in V], F, smooth=True)
    add_obj('Torch_flame', me, 10, MATS['gold'], order=50)
    FOCUS['torch'] = H + M.to_3x3() @ Vector((0, 0, 4.5))


def _fluted_lathe(prof, seg, flutes, depth):
    V, F = [], []
    for j, (r, z) in enumerate(prof):
        for i in range(seg):
            a = 2 * math.pi * i / seg
            fl = depth * (abs(math.sin(a * flutes / 2)) ** 0.5) if abs(z) <= 1.05 else 0.0
            V.append(((r - fl) * math.cos(a), (r - fl) * math.sin(a), z))
    for j in range(len(prof) - 1):
        for i in range(seg):
            a, b = j * seg + i, j * seg + (i + 1) % seg
            F.append([a, b, b + seg, a + seg])
    return V, F


def _rail_segment_mesh():
    if 'TorchRailSeg' in bpy.data.meshes:
        return bpy.data.meshes['TorchRailSeg']
    mb = MB()
    w = 2 * math.pi * 2.08 / 20
    mb.box((0, 0, 0.42), (0.09, 0.09, 0.84))
    mb.box((0, 0, 0.84), (0.12, w + 0.02, 0.07))
    pts = _arc(0, 0.38, w / 2 - 0.05, 180, 0, 8)
    for (y0, z0), (y1, z1) in zip(pts[:-1], pts[1:]):
        mb.beam((0, y0 + 0, z0), (0, y1, z1), 0.05, 0.05)
    mb.beam((0, -w / 2, 0.16), (0, w / 2, 0.16), 0.05, 0.05)
    for (y0, z0), (y1, z1) in zip(_arc(0, 0.84, 0.2, 180, 360, 6)[:-1], _arc(0, 0.84, 0.2, 180, 360, 6)[1:]):
        mb.beam((0, y0, z0), (0, y1, z1), 0.04, 0.04)
    me = mb.mesh('TorchRailSeg')
    me.materials.append(MATS['copper'])
    return me


# =================================================================== 12  CROWN: band, 25 windows, 7 rays
CROWN_C = (0.0, 0.12)
CROWN_R = (1.74, 1.98)


def crown_pt(phi_deg, rad_off, z):
    a = math.radians(phi_deg)
    return HEAD_C + Vector((CROWN_C[0] + (CROWN_R[0] + rad_off) * math.sin(a),
                            CROWN_C[1] - (CROWN_R[1] + rad_off) * math.cos(a), z))


def stage_crown():
    # band (diadem): lower rim, recessed window zone, upper rim, cap
    prof = [(-0.32, 1.10), (0.0, 1.10), (0.1, 1.17), (0.06, 1.3), (-0.08, 1.35), (-0.08, 1.92), (0.06, 1.96),
            (0.14, 2.06), (0.12, 2.16), (-0.05, 2.22), (-0.4, 2.36), (-0.9, 2.5), (-1.5, 2.56)]
    seg = 96
    V, F = [], []
    for j, (ro, z) in enumerate(prof):
        for i in range(seg):
            phi = 360 * i / seg
            if j == len(prof) - 1:
                V.append(tuple(HEAD_C + Vector((CROWN_C[0] + 0.25 * math.sin(math.radians(phi)),
                                                 CROWN_C[1] - 0.3 * math.cos(math.radians(phi)), z))))
            else:
                V.append(tuple(crown_pt(phi, ro, z)))
    for j in range(len(prof) - 1):
        for i in range(seg):
            a, b = j * seg + i, j * seg + (i + 1) % seg
            F.append([a, a + seg, b + seg, b])
    me = np_mesh('Crown_band', V, F, smooth=True)
    add_obj('Crown_band', me, 12, MATS['copper'], order=1)
    # 25 windows (instanced glass) between 26 mullions (instanced) across the front
    span = (-104, 104)
    nwin = 25
    step = (span[1] - span[0]) / nwin
    gl = MB()
    gl.box((0, 0, 0), (0.36, 0.03, 0.5))
    pts = _arc(0, 0.25, 0.18, 0, 180, 6)
    gl.add([(x, 0, z) for x, z in pts] + [(x, 0.0, 0.23) for x, z in pts], [])
    glass_me = gl.mesh('CrownWindowGlass')
    glass_me.materials.append(MATS['glass'])
    mu = MB()
    mu.box((0, 0, 0), (0.07, 0.16, 0.56))
    mu.box((0, 0, 0.29), (0.12, 0.18, 0.05))
    mull_me = mu.mesh('CrownMullion')
    mull_me.materials.append(MATS['copper'])
    for k in range(nwin):
        phi = span[0] + step * (k + 0.5)
        p = crown_pt(phi, -0.05, 1.62)
        ob = add_obj('Crown_window_%02d' % k, glass_me, 12, None, order=10 + k)
        ob.location = p
        ob.rotation_euler = (0, 0, math.radians(phi) * -1 + 0)
        _face_out(ob, phi)
        STATS['crown_windows'] += 1
    ring = MB()
    mv = [Vector(v.co) for v in mull_me.vertices]
    mf = [list(p.vertices) for p in mull_me.polygons]
    for k in range(nwin + 1):
        phi = span[0] + step * k
        a_ = math.radians(phi)
        nrm = Vector((math.sin(a_) * CROWN_R[1], -math.cos(a_) * CROWN_R[0], 0)).normalized()
        R = Matrix.Rotation(math.atan2(nrm.y, nrm.x) + math.pi / 2, 3, 'Z')
        c = crown_pt(phi, -0.02, 1.62)
        ring.add([c + R @ v for v in mv], mf)
    add_obj('Crown_mullions', ring.mesh('Crown_mullions'), 12, MATS['copper'], order=40)
    # seven rays
    phis = [-98, -65, -32, 0, 32, 65, 98]
    elev = [15, 36, 53, 68, 53, 36, 15]
    lens = [2.3, 2.5, 2.65, 2.7, 2.65, 2.5, 2.3]
    for k, (ph, el, ln) in enumerate(zip(phis, elev, lens)):
        a, e = math.radians(ph), math.radians(el)
        d = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
        base = crown_pt(ph, -0.2, 2.02)
        me = _ray_mesh(base, d, ln)
        add_obj('Crown_ray_%d' % k, me, 12, MATS['copper'], order=80 + [3, 2, 4, 1, 5, 0, 6].index(k))
    FOCUS['crown'] = crown_pt(0, 0.08, 1.62)


def _face_out(ob, phi):
    a = math.radians(phi)
    nrm = Vector((math.sin(a) * CROWN_R[1], -math.cos(a) * CROWN_R[0], 0)).normalized()
    ob.rotation_euler = (0, 0, math.atan2(nrm.y, nrm.x) + math.pi / 2)


def _ray_mesh(base, d, L, w0=0.36, nseg=8):
    """tapered ray with a diamond section and a sharp central ridge"""
    u, v, w = frame_from(d)
    side = d.cross(Vector((0, 0, 1)))
    if side.length < 1e-3:
        side = Vector((1, 0, 0))
    side.normalize()
    up = side.cross(d).normalized()
    V, F = [], []
    for i in range(nseg + 1):
        t = i / nseg
        c = base + d * (L * t)
        hw = w0 * (1 - t) ** 0.9 + 0.012
        hh = 0.45 * hw
        V += [tuple(c + side * hw), tuple(c + up * hh), tuple(c - side * hw), tuple(c - up * hh)]
    for i in range(nseg):
        for j in range(4):
            a, b = i * 4 + j, i * 4 + (j + 1) % 4
            F.append([a, b, b + 4, a + 4])
    F.append([3, 2, 1, 0])
    tip = len(V)
    V.append(tuple(base + d * (L + 0.06)))
    for j in range(4):
        F.append([nseg * 4 + j, nseg * 4 + (j + 1) % 4, tip])
    me = bpy.data.meshes.new('Crown_ray')
    me.from_pydata(V, [], F)
    me.update()
    return me


# =================================================================== 2D polygon helpers
def catmull(pts, n=8):
    out = []
    m = len(pts)
    for i in range(m):
        p0, p1, p2, p3 = [np.array(pts[(i + k) % m], float) for k in (-1, 0, 1, 2)]
        for j in range(n):
            t = j / n
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    return np.array(out)


def poly_area(P):
    return 0.5 * np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1])


def offset_poly(P, d):
    """offset closed CCW polygon outward by d (negative = inward), mitred"""
    P = np.asarray(P, float)
    if poly_area(P) < 0:
        P = P[::-1]
    prv, nxt = np.roll(P, 1, 0), np.roll(P, -1, 0)
    e1 = P - prv
    e2 = nxt - P
    n1 = np.stack([e1[:, 1], -e1[:, 0]], 1)
    n2 = np.stack([e2[:, 1], -e2[:, 0]], 1)
    n1 /= np.linalg.norm(n1, axis=1, keepdims=True)
    n2 /= np.linalg.norm(n2, axis=1, keepdims=True)
    m = n1 + n2
    m /= np.linalg.norm(m, axis=1, keepdims=True)
    cosh = np.sum(m * n1, 1)
    return P + m * (d / np.maximum(cosh, 0.35))[:, None]


def poly_prism_mesh(name, P, z0, z1, top=True, bottom=True):
    P = np.asarray(P, float)
    if poly_area(P) < 0:
        P = P[::-1]
    n = len(P)
    V = [(x, y, z0) for x, y in P] + [(x, y, z1) for x, y in P]
    F = [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)]
    if bottom:
        F.append(list(range(n))[::-1])
    if top:
        F.append([n + i for i in range(n)])
    me = bpy.data.meshes.new(name)
    me.from_pydata(V, [], F)
    me.update()
    return me


def band_mesh(name, Pout, Pin, z, z_in=None):
    """flat ring between two polygons of equal vertex count"""
    n = len(Pout)
    z_in = z if z_in is None else z_in
    V = [(x, y, z) for x, y in Pout] + [(x, y, z_in) for x, y in Pin]
    F = [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(V, [], F)
    me.update()
    # make normals point up
    me.validate()
    for p in me.polygons:
        if p.normal.z < 0:
            p.flip()
    me.update()
    return me


ISLAND_CTRL = [(-185, -10), (-172, -52), (-125, -76), (-45, -80), (25, -77), (72, -64), (112, -38), (138, -6),
               (112, 30), (72, 60), (20, 84), (-50, 92), (-118, 86), (-163, 58), (-188, 22)]


def island_outline():
    return catmull(ISLAND_CTRL, 10)


def star_outline(r_out=50.0, r_in=37.0, npts=11, tip_half=3.2):
    pts = []
    for k in range(npts):
        a = -90 + 360 * k / npts
        for da in (-tip_half, tip_half):
            t = math.radians(a + da)
            pts.append((r_out * math.cos(t), r_out * math.sin(t)))
        t = math.radians(a + 180 / npts)
        pts.append((r_in * math.cos(t), r_in * math.sin(t)))
    return np.array(pts)


# =================================================================== 01  HARBOUR + ISLAND
def stage_island():
    mb = MB()
    n = 24
    S = 7000.0
    V = [(-S + 2 * S * i / n, -S + 2 * S * j / n, 0.0) for j in range(n + 1) for i in range(n + 1)]
    F = [[j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i] for j in range(n) for i in range(n)]
    add_obj('Harbour_water', np_mesh('Harbour_water', V, np.array(F)), 1, MATS['water'], order=1)
    sb = MB()
    sb.frustum(-14, -12, 2500, 2500, 2500, 2500)
    add_obj('Seabed', sb.mesh('Seabed'), 1, MATS['seabed'], order=2)
    P = island_outline()
    add_obj('Island_body', poly_prism_mesh('Island_body', offset_poly(P, -1.0), -12.0, GROUND), 1, MATS['paving_light'], order=3)
    # seawall: battered granite wall + parapet, in segments around the island
    Pout = offset_poly(P, 0.6)
    Pin = offset_poly(P, -1.2)
    m = len(P)
    nseg = 14
    for s_ in range(nseg):
        i0, i1 = s_ * m // nseg, (s_ + 1) * m // nseg
        idx = list(range(i0, i1 + 1))
        mbw = MB()
        for a, b in zip(idx[:-1], idx[1:]):
            a, b = a % m, b % m
            lo = [(Pout[a][0] + (Pout[a][0] - Pin[a][0]) * 0.8, Pout[a][1] + (Pout[a][1] - Pin[a][1]) * 0.8, -3.0),
                  (Pout[b][0] + (Pout[b][0] - Pin[b][0]) * 0.8, Pout[b][1] + (Pout[b][1] - Pin[b][1]) * 0.8, -3.0)]
            hi = [(Pout[a][0], Pout[a][1], GROUND + 0.9), (Pout[b][0], Pout[b][1], GROUND + 0.9)]
            inn = [(Pin[a][0], Pin[a][1], GROUND + 0.9), (Pin[b][0], Pin[b][1], GROUND + 0.9),
                   (Pin[a][0], Pin[a][1], GROUND), (Pin[b][0], Pin[b][1], GROUND)]
            mbw.add([lo[0], lo[1], hi[1], hi[0], inn[0], inn[1], inn[2], inn[3]],
                    [[0, 1, 2, 3], [3, 2, 5, 4], [4, 5, 7, 6]])
        add_obj('Seawall_%02d' % s_, mbw.mesh('Seawall_%02d' % s_), 1, MATS['seawall'], order=10 + s_)
    # promenade along the edge
    Pp = offset_poly(P, -1.2)
    Pq = offset_poly(P, -10.0)
    for h_ in range(2):
        sl = slice(h_ * m // 2, (h_ + 1) * m // 2 + 1)
        A, B = Pp[sl], Pq[sl]
        V = [(x, y, GROUND + 0.06) for x, y in A] + [(x, y, GROUND + 0.06) for x, y in B]
        k = len(A)
        F = [[i, i + 1, k + i + 1, k + i] for i in range(k - 1)]
        me = bpy.data.meshes.new('Promenade_%d' % h_)
        me.from_pydata(V, [], F)
        me.update()
        for p in me.polygons:
            if p.normal.z < 0:
                p.flip()
        add_obj('Promenade_%d' % h_, me, 1, MATS['paving'], order=40 + h_)


# =================================================================== 02  FORT WOOD (11-point star)
def stage_fort():
    Pst = star_outline()
    if poly_area(Pst) < 0:
        Pst = Pst[::-1]
    top_in = offset_poly(Pst, -1.3)          # batter
    inner = offset_poly(Pst, -7.5)
    n = len(Pst)
    zb, zt = GROUND - 0.6, FORT_TOP
    for i in range(n):
        j = (i + 1) % n
        mb = MB()
        V = [(Pst[i][0], Pst[i][1], zb), (Pst[j][0], Pst[j][1], zb), (top_in[j][0], top_in[j][1], zt), (top_in[i][0], top_in[i][1], zt),
             (inner[i][0], inner[i][1], zt), (inner[j][0], inner[j][1], zt), (inner[j][0], inner[j][1], zb), (inner[i][0], inner[i][1], zb)]
        F = [[0, 1, 2, 3], [3, 2, 5, 4], [4, 5, 6, 7], [7, 6, 1, 0], [0, 3, 4, 7], [1, 6, 5, 2]]
        mb.add(V, F)
        # coping course along the top
        c0, c1 = Vector((*top_in[i], zt)), Vector((*top_in[j], zt))
        o0, o1 = Vector((*offset_poly(Pst, -0.9)[i], zt)), Vector((*offset_poly(Pst, -0.9)[j], zt))
        mb.add([o0, o1, o1 + Vector((0, 0, 0.55)), o0 + Vector((0, 0, 0.55)),
                Vector((*offset_poly(Pst, -2.4)[i], zt + 0.55)), Vector((*offset_poly(Pst, -2.4)[j], zt + 0.55))],
               [[0, 1, 2, 3], [3, 2, 5, 4]])
        add_obj('Fort_wall_%02d' % i, mb.mesh('Fort_wall_%02d' % i), 2, MATS['fort'], order=i + 1)
    # terrace fill + paving inside the walls
    add_obj('Fort_terrace', poly_prism_mesh('Fort_terrace', offset_poly(Pst, -7.0), GROUND, FORT_TOP - 0.05),
            2, MATS['paving_light'], order=60)
    # lawn inside each star point
    lawns = MB()
    for k in range(11):
        a = math.radians(-90 + 360 * k / 11)
        tip = Vector((math.cos(a), math.sin(a)))
        side = Vector((-tip.y, tip.x))
        pts = [tip * 41.0 + side * 1.5, tip * 41.0 - side * 1.5, tip * 31.5 - side * 7.5, tip * 29.0, tip * 31.5 + side * 7.5]
        lawns.add([(p.x, p.y, FORT_TOP + 0.02) for p in pts][::-1], [list(range(5))])
    me = lawns.mesh('Fort_lawns')
    for p_ in me.polygons:
        if p_.normal.z < 0:
            p_.flip()
    add_obj('Fort_lawns', me, 2, MATS['lawn'], order=70)
    # sally port on the front point
    mb = MB()
    mb.box((0, -47.0, GROUND + 2.0), (3.2, 1.0, 4.0))
    add_obj('Fort_gate', mb.mesh('Fort_gate'), 2, MATS['dark'], order=90)


# =================================================================== 03  FOUNDATION + PEDESTAL CORE
PED = [  # (h0, h1, half-width bottom, half-width top)
    (0.0, 1.2, 9.7, 9.7), (1.2, 2.3, 9.5, 9.5), (2.3, 2.75, 9.75, 9.75), (2.75, 3.3, 9.55, 9.45),
    (3.3, 5.4, 9.3, 9.3), (5.4, 5.9, 9.55, 9.55), (5.9, 6.9, 9.3, 8.9), (6.9, 7.9, 8.85, 8.45),
    (7.9, 8.9, 8.4, 8.0), (8.9, 9.8, 7.95, 7.8), (9.8, 11.25, 7.7, 7.7), (11.25, 12.7, 7.7, 7.7),
    (12.7, 13.3, 7.95, 7.95), ('L', 13.3, 15.17), ('L', 15.17, 17.03), ('L', 17.03, 18.9),
    (18.9, 19.6, 7.75, 7.75), (19.6, 20.1, 7.9, 8.0), (20.1, 21.0, 8.1, 8.6),
    (21.0, 22.4, 6.6, 6.6), (22.4, 23.8, 6.6, 6.6), (23.8, 25.3, 6.6, 6.55),
    (25.3, 25.9, 6.95, 6.95), (25.9, 26.5, 7.1, 7.0), (26.5, 27.1, 6.45, 6.3)]
LOGGIA_IN, PIER, SHAFT = 6.2, 4.0, 7.7


def stage_pedestal_core():
    # stepped concrete/granite foundation rising out of the fort terrace
    tiers = [(FORT_TOP - 0.1, 13.6, 20.5, 20.2), (13.6, 15.3, 20.2, 19.9), (15.3, 17.0, 19.9, 19.6),
             (17.0, 18.8, 13.9, 13.7), (18.8, 20.6, 13.7, 13.5), (20.6, FOUND_TOP, 13.5, 13.3)]
    for i, (z0, z1, a, b) in enumerate(tiers):
        mb = MB()
        mb.frustum(z0, z1, a, a, b, b)
        add_obj('Foundation_%d' % i, mb.mesh('Foundation_%d' % i), 3, MATS['concrete'], order=i + 1)
    # grand stair on the front of the foundation
    mb = MB()
    for k in range(14):
        z = 17.0 + k * (FOUND_TOP - 17.0) / 14
        mb.box((0, -13.6 - (13 - k) * 0.45, z + 0.2), (7.0, 0.45, 0.4))
    mb.box((0, -16.6, 17.0 + 2.6), (7.6, 6.5, 5.4)) if False else None
    add_obj('Foundation_stair', mb.mesh('Foundation_stair'), 3, MATS['concrete'], order=8)
    for i, c in enumerate(PED):
        mb = MB()
        if c[0] == 'L':
            z0, z1 = FOUND_TOP + c[1], FOUND_TOP + c[2]
            mb.frustum(z0, z1, LOGGIA_IN, LOGGIA_IN, LOGGIA_IN, LOGGIA_IN)
            for sx in (-1, 1):
                for sy in (-1, 1):
                    cx, cy = sx * (PIER + SHAFT) / 2, sy * (PIER + SHAFT) / 2
                    hw = (SHAFT - PIER) / 2
                    mb.frustum(z0, z1, hw, hw, hw, hw, cx=cx, cy=cy)
        else:
            mb.frustum(FOUND_TOP + c[0], FOUND_TOP + c[1], c[2], c[2], c[3], c[3])
        mat = MATS['granite_dark'] if i < 13 else MATS['granite']
        add_obj('Pedestal_course_%02d' % i, mb.mesh('Pedestal_course_%02d' % i), 3, mat, order=20 + i)


# =================================================================== 04  PEDESTAL DETAILS
def _face_mats():
    """rotation matrices for the 4 pedestal faces (local -Y = outward)"""
    return [Matrix.Rotation(math.radians(a), 4, 'Z') for a in (0, 90, 180, 270)]


def stage_pedestal_details():
    st = 4
    # discs on the frieze: one shared mesh, many instances
    mb = MB()
    mb.lathe([(0.0, 0.0), (0.74, 0.0), (0.8, 0.1), (0.76, 0.28), (0.6, 0.34), (0.5, 0.3), (0.3, 0.38), (0.0, 0.42)], 32,
             M=Matrix.Rotation(math.radians(90), 4, 'X'))
    disc_me = mb.mesh('PedestalDisc', smooth=True)
    disc_me.materials.append(MATS['granite'])
    zc = FOUND_TOP + 4.35
    row = MB()
    dv = [tuple(v.co) for v in disc_me.vertices]
    dfc = [list(p.vertices) for p in disc_me.polygons]
    for d in range(10):
        row.add([(x + (-7.65 + d * 1.7), y - 9.3, z + zc) for x, y, z in dv], dfc)
    row_me = row.mesh('PedestalDiscRow', smooth=True)
    row_me.materials.append(MATS['granite'])
    for fi in range(4):
        ob = add_obj('Disc_row_%d' % fi, row_me, st, order=100 + fi)
        ob.rotation_euler = (0, 0, math.radians(90 * fi))
    # doors with pediments at the base
    mb = MB()
    mb.box((0, -9.75, FOUND_TOP + 1.7), (2.2, 0.3, 3.4))
    door_dark = mb.mesh('PedestalDoorOpening')
    door_dark.materials.append(MATS['dark'])
    mb = MB()
    mb.box((-1.45, -9.85, FOUND_TOP + 1.8), (0.6, 0.5, 3.6))
    mb.box((1.45, -9.85, FOUND_TOP + 1.8), (0.6, 0.5, 3.6))
    mb.box((0, -9.9, FOUND_TOP + 3.85), (3.9, 0.6, 0.5))
    mb.add([(-2.2, -10.15, FOUND_TOP + 4.1), (2.2, -10.15, FOUND_TOP + 4.1), (0, -10.15, FOUND_TOP + 5.2),
            (-2.2, -9.6, FOUND_TOP + 4.1), (2.2, -9.6, FOUND_TOP + 4.1), (0, -9.6, FOUND_TOP + 5.2)],
           [[0, 1, 2], [3, 5, 4], [0, 3, 4, 1], [1, 4, 5, 2], [2, 5, 3, 0]])
    door_frame = mb.mesh('PedestalDoorFrame')
    door_frame.materials.append(MATS['granite'])
    for fi, R in enumerate(_face_mats()):
        for me_, nm in ((door_dark, 'Door_open'), (door_frame, 'Door_frame')):
            ob = add_obj('%s_%d' % (nm, fi), me_, st, order=10 + fi * 2 + (nm == 'Door_frame'))
            ob.rotation_euler = (0, 0, math.radians(90 * fi))
    # rusticated quoins on the shaft corners (alternating long / short blocks)
    mb = MB()
    z = FOUND_TOP + 9.8
    i = 0
    while z < FOUND_TOP + 18.9 - 0.1:
        hgt = 0.76
        ln = 2.4 if i % 2 == 0 else 1.5
        mb.box((SHAFT - ln / 2 + 0.06, -SHAFT - 0.06 + 0.5, z + hgt / 2), (ln, 1.0, hgt - 0.08))
        mb.box((SHAFT + 0.06 - 0.5, -SHAFT + ln / 2 - 0.06, z + hgt / 2), (1.0, ln, hgt - 0.08))
        z += hgt
        i += 1
    quoin_me = mb.mesh('Quoins')
    quoin_me.materials.append(MATS['granite'])
    for fi in range(4):
        ob = add_obj('Quoins_%d' % fi, quoin_me, st, order=30 + fi)
        ob.rotation_euler = (0, 0, math.radians(90 * fi))
    # loggia: sill, columns, back-wall openings on each face
    mb = MB()
    zl = FOUND_TOP + 13.3
    prof = [(0.55, 0), (0.55, 0.25), (0.45, 0.35), (0.42, 0.5), (0.36, 4.35), (0.42, 4.5), (0.58, 4.65), (0.58, 5.0),
            (0.0, 5.0)]
    mb.lathe(prof, 20)
    col_me = mb.mesh('LoggiaColumn', smooth=False)
    col_me.materials.append(MATS['granite'])
    mb = MB()
    for x in (-2.52, 0.0, 2.52):
        mb.box((x, -LOGGIA_IN + 0.08, zl + 3.2), (2.0, 0.2, 4.6))
    mb.box((0, -LOGGIA_IN - 0.6, zl + 0.6), (8.0, 1.4, 1.2))     # balustrade / sill
    win_me = mb.mesh('LoggiaOpenings')
    win_me.materials.append(MATS['dark'])
    mb = MB()
    mb.box((0, -LOGGIA_IN - 0.6, zl + 1.15), (8.2, 1.5, 0.15))
    for x in np.linspace(-3.6, 3.6, 13):
        mb.cyl((x, -LOGGIA_IN - 1.05, zl + 0.0), (x, -LOGGIA_IN - 1.05, zl + 1.1), 0.12, 6, 0.08)
    mb.box((0, -LOGGIA_IN - 1.05, zl + 1.15), (8.0, 0.35, 0.15))
    rail_me = mb.mesh('LoggiaBalustrade')
    rail_me.materials.append(MATS['granite'])
    k = 0
    for fi, R in enumerate(_face_mats()):
        rot = (0, 0, math.radians(90 * fi))
        ob = add_obj('Loggia_openings_%d' % fi, win_me, st, order=40 + fi)
        ob.rotation_euler = rot
        ob = add_obj('Loggia_balustrade_%d' % fi, rail_me, st, order=44 + fi)
        ob.rotation_euler = rot
        for x in (-3.75, -1.3, 1.3, 3.75):
            ob = add_obj('Loggia_column_%d_%d' % (fi, k), col_me, st, order=50 + k)
            ob.location = R @ Vector((x, -LOGGIA_IN - 0.75, zl + 0.6))
            k += 1
    # balcony parapet with pier blocks + corbels under the cornice
    mb = MB()
    zb = FOUND_TOP + 21.0
    half = 8.45
    mb.box((0, -half + 0.3, zb + 0.6), (2 * half, 0.6, 1.2))
    for x in np.linspace(-half + 0.4, half - 0.4, 9):
        mb.box((x, -half + 0.3, zb + 0.75), (0.95, 0.8, 1.5))
    for x in np.linspace(-7.6, 7.6, 17):
        mb.box((x, -7.95, FOUND_TOP + 19.75), (0.45, 0.5, 0.7))
    par_me = mb.mesh('BalconyParapet')
    par_me.materials.append(MATS['granite'])
    for fi in range(4):
        ob = add_obj('Balcony_parapet_%d' % fi, par_me, st, order=80 + fi)
        ob.rotation_euler = (0, 0, math.radians(90 * fi))
    # attic windows (small dark openings) and pilasters
    mb = MB()
    for x in (-3.2, 0.0, 3.2):
        mb.box((x, -6.58, FOUND_TOP + 23.4), (1.0, 0.1, 1.8))
    att_me = mb.mesh('AtticWindows')
    att_me.materials.append(MATS['dark'])
    mb = MB()
    for x in (-4.8, -1.6, 1.6, 4.8):
        mb.box((x, -6.62, FOUND_TOP + 23.15), (0.7, 0.2, 4.3))
    pil_me = mb.mesh('AtticPilasters')
    pil_me.materials.append(MATS['granite'])
    for fi in range(4):
        for me_, nm, o in ((att_me, 'Attic_windows', 90), (pil_me, 'Attic_pilasters', 94)):
            ob = add_obj('%s_%d' % (nm, fi), me_, st, order=o + fi)
            ob.rotation_euler = (0, 0, math.radians(90 * fi))


# =================================================================== 05  EIFFEL'S IRON ARMATURE
def robe_ring(z, scale=0.9, n=16):
    a = np.interp(z, ROBE_Z, ROBE_A) * scale
    f = np.interp(z, ROBE_Z, ROBE_F) * scale
    b = np.interp(z, ROBE_Z, ROBE_B) * scale
    out = []
    for i in range(n):
        t = 2 * math.pi * i / n
        st, ct = math.sin(t), math.cos(t)
        x = a * math.copysign(abs(st) ** (2 / 2.35), st)
        y = -(f if ct > 0 else b) * math.copysign(abs(ct) ** (2 / 2.35), ct)
        out.append(Vector((x, y, z + Z0)))
    return out


def stage_armature():
    st = 5
    levels = np.arange(0.5, 28.2, 2.3)
    c0, c1 = 2.7, 1.1
    post = lambda z, sx, sy: Vector((sx * np.interp(z, [0, 28.0], [c0, c1]), sy * np.interp(z, [0, 28.0], [c0, c1]) + 0.25, z + Z0))
    corners = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    # central pylon in 4 lifts
    lifts = np.array_split(np.arange(len(levels) - 1), 4)
    for li, rng_ in enumerate(lifts):
        mb = MB()
        for k in rng_:
            z0, z1 = levels[k], levels[k + 1]
            for ci, (sx, sy) in enumerate(corners):
                sx2, sy2 = corners[(ci + 1) % 4]
                mb.beam(post(z0, sx, sy), post(z1, sx, sy), 0.32)
                mb.beam(post(z1, sx, sy), post(z1, sx2, sy2), 0.2)
                mb.beam(post(z0, sx, sy), post(z1, sx2, sy2), 0.12)
                mb.beam(post(z0, sx2, sy2), post(z1, sx, sy), 0.12)
        add_obj('Pylon_lift_%d' % li, mb.mesh('Pylon_lift_%d' % li), st, MATS['iron'], order=1 + li)
    # secondary frame: rings following the skin, struts to the pylon, verticals
    for k, z in enumerate(levels[1:-1:1]):
        mb = MB()
        ring = robe_ring(z, 0.86)
        for i in range(len(ring)):
            mb.beam(ring[i], ring[(i + 1) % len(ring)], 0.14)
            if i % 2 == 0:
                sx = 1 if ring[i].x > 0 else -1
                sy = 1 if ring[i].y > 0.2 else -1
                mb.beam(ring[i], post(z, sx, sy), 0.12)
        if k + 2 < len(levels):
            up = robe_ring(levels[k + 2], 0.86)
            for i in range(0, len(ring), 2):
                mb.beam(ring[i], up[i], 0.1)
        add_obj('Frame_ring_%02d' % k, mb.mesh('Frame_ring_%02d' % k), st, MATS['iron'], order=10 + k)
    # arm truss to the torch, head frame, tablet arm brace
    mb = MB()
    a = Z0v(R_SH) + Vector((0.6, 0, -1.0))
    b = Z0v(R_HAND) + TORCH_U * 1.6
    u, v, w = frame_from(b - a)
    pts = []
    for t in np.linspace(0, 1, 9):
        c = a.lerp(b, t)
        rr = 0.75 - 0.35 * t
        pts.append([c + (v * math.cos(q) + w * math.sin(q)) * rr for q in (0, math.pi / 2, math.pi, 1.5 * math.pi)])
    for i in range(len(pts) - 1):
        for j in range(4):
            mb.beam(pts[i][j], pts[i + 1][j], 0.12)
            mb.beam(pts[i][j], pts[i + 1][(j + 1) % 4], 0.07)
            mb.beam(pts[i][j], pts[i][(j + 1) % 4], 0.07)
    mb.beam(post(25.8, -1, 1), a, 0.25)
    mb.beam(post(25.8, -1, -1), a, 0.25)
    add_obj('Arm_truss', mb.mesh('Arm_truss'), st, MATS['iron'], order=40)
    mb = MB()
    hc = HEAD_C
    for z, rr in ((-3.8, 0.6), (-2.0, 0.65), (0.0, 0.9), (1.6, 0.9)):
        ring = [hc + Vector((0, 0.25, 0)) + Vector((rr * math.cos(q), rr * math.sin(q), z)) for q in np.linspace(0, 2 * math.pi, 9)[:-1]]
        for i in range(8):
            mb.beam(ring[i], ring[(i + 1) % 8], 0.1)
            mb.beam(ring[i], hc + Vector((0, 0, z)), 0.08)
    mb.beam(Z0v(Vector((0, 0.3, 29.0))), hc + Vector((0, 0.25, 1.6)), 0.2)
    mb.beam(Z0v(Vector((2.0, 0.3, 26.0))), Z0v(Vector((4.6, 0.6, 24.0))), 0.18)
    add_obj('Head_frame', mb.mesh('Head_frame'), st, MATS['iron'], order=41)


# =================================================================== 13  ENVIRONMENT
def point_in_poly(x, y, P):
    inside = False
    n = len(P)
    for i in range(n):
        x1, y1 = P[i]
        x2, y2 = P[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            inside = not inside
    return inside


def _tree_mesh(name, kind, rs):
    mb = MB()
    if kind == 'round':
        mb.cyl((0, 0, 0), (0, 0, 4.5), 0.35, 7, 0.25)
        bm = bmesh.new()
        for k in range(11):
            c = Vector((rs.normal() * 2.0, rs.normal() * 2.0, 6.0 + rs.random() * 4.0))
            rad = 1.5 + rs.random() * 1.1
            bmesh.ops.create_icosphere(bm, subdivisions=2, radius=rad, matrix=Matrix.Translation(c))
        for v in bm.verts:
            v.co.x += math.sin(v.co.z * 3.1 + v.co.y) * 0.35
            v.co.y += math.cos(v.co.x * 2.7 + v.co.z) * 0.35
            v.co.z += math.sin(v.co.x * 2.3) * 0.25
        me_c = bpy.data.meshes.new(name + '_c')
        bm.to_mesh(me_c)
        bm.free()
        V = [tuple(v.co) for v in me_c.vertices]
        F = [list(p.vertices) for p in me_c.polygons]
        bpy.data.meshes.remove(me_c)
    else:
        mb.cyl((0, 0, 0), (0, 0, 3.0), 0.3, 6, 0.2)
        V, F = [], []
        for k, (z, r) in enumerate(((2.5, 3.0), (5.0, 2.4), (7.3, 1.7), (9.4, 1.0))):
            base = len(V)
            ring = [(r * math.cos(2 * math.pi * i / 9), r * math.sin(2 * math.pi * i / 9), z) for i in range(9)]
            V += ring + [(0, 0, z + 3.0)]
            F += [[base + i, base + (i + 1) % 9, base + 9] for i in range(9)] + [list(range(base, base + 9))[::-1]]
    trunk = mb.mesh(name + '_t')
    me = bpy.data.meshes.new(name)
    allV = [tuple(v.co) for v in trunk.vertices]
    allF = [list(p.vertices) for p in trunk.polygons]
    nt = len(allF)
    off = len(allV)
    allV += V
    allF += [[i + off for i in f] for f in F]
    me.from_pydata(allV, [], allF)
    me.update()
    bpy.data.meshes.remove(trunk)
    me.materials.append(MATS['bark'])
    me.materials.append(MATS['leaf'] if kind != 'pine' else MATS['leaf2'])
    mi = [0] * nt + [1] * (len(allF) - nt)
    me.polygons.foreach_set('material_index', mi)
    for p in me.polygons:
        p.use_smooth = p.material_index == 1
    return me


def _person_mesh(name, mat):
    mb = MB()
    mb.cyl((0, 0, 0), (0, 0, 0.85), 0.13, 6, 0.17)       # legs
    mb.cyl((0, 0, 0.85), (0, 0, 1.45), 0.2, 6, 0.17)     # torso
    mb.lathe([(0.0, 1.47), (0.1, 1.52), (0.11, 1.62), (0.08, 1.72), (0.0, 1.75)], 6)
    me = mb.mesh(name)
    me.materials.append(mat)
    return me


def _ferry_mesh(name):
    mb = MB()
    L, W = 52.0, 12.0
    hull = []
    for z, s in ((-1.5, 0.82), (0.0, 0.96), (2.2, 1.0)):
        ring = []
        for i in range(24):
            t = 2 * math.pi * i / 24
            x = L / 2 * s * math.cos(t)
            y = W / 2 * s * math.sin(t) * (0.6 + 0.4 * (1 - max(0, math.cos(t)) ** 3))
            ring.append((x, y, z))
        hull.append(ring)
    V = [p for r in hull for p in r]
    F = [[j * 24 + i, j * 24 + (i + 1) % 24, (j + 1) * 24 + (i + 1) % 24, (j + 1) * 24 + i] for j in range(2) for i in range(24)]
    F.append(list(range(48, 72)))
    mb.add(V, F)
    mb.box((-3, 0, 3.6), (36, 10.4, 2.8))
    mb.box((-5, 0, 6.3), (28, 9.4, 2.6))
    mb.box((-2, 0, 8.6), (14, 7.0, 2.0))
    mb.cyl((-6, 0, 9.6), (-6, 0, 12.0), 0.6, 8)
    me = mb.mesh(name)
    me.materials.append(MATS['hull'])
    return me


def stage_environment():
    st = 13
    P = island_outline()
    Pst = star_outline()
    # lawns: island interior minus promenade (fort sits on top)
    lawn_poly = offset_poly(P, -10.5)
    me = poly_prism_mesh('Lawn', lawn_poly, GROUND - 0.1, GROUND + 0.04, bottom=False)
    add_obj('Lawn_main', me, st, MATS['lawn'], order=1)
    # ring path around the fort and the front path to the promenade
    ring_out = offset_poly(Pst, 8.0)
    ring_in = offset_poly(Pst, 1.0)
    add_obj('Path_fort_ring', band_mesh('Path_fort_ring', ring_out, ring_in, GROUND + 0.08), st, MATS['paving'], order=2)
    mb = MB()
    mb.box((0, -66, GROUND + 0.06), (4.5, 24, 0.12))
    mb.box((-60, -45, GROUND + 0.06), (4.0, 70, 0.12))
    mb.box((-110, -20, GROUND + 0.06), (120, 5.0, 0.12))
    add_obj('Paths', mb.mesh('Paths'), st, MATS['paving'], order=3)
    # island buildings (cafe / admin by the pier) + ferry pier
    mb = MB()
    mb.box((-140, -40, GROUND + 3.0), (38, 16, 6.0))
    mb.box((-125, 30, GROUND + 4.0), (30, 22, 8.0))
    mb.box((-160, 5, GROUND + 2.5), (16, 30, 5.0))
    add_obj('Island_buildings', mb.mesh('Island_buildings'), st, MATS['white'], order=4)
    mb = MB()
    mb.box((-140, -40, GROUND + 6.3), (39, 17, 0.6))
    mb.box((-125, 30, GROUND + 8.3), (31, 23, 0.6))
    mb.box((-160, 5, GROUND + 5.3), (17, 31, 0.6))
    add_obj('Island_roofs', mb.mesh('Island_roofs'), st, MATS['roof'], order=5)
    mb = MB()
    mb.box((-212, -58, GROUND + 0.2), (40, 9, 1.0))
    for x in np.linspace(-230, -194, 7):
        mb.box((x, -58, -2.0), (0.8, 8, 4.2))
    mb.box((-212, -60, GROUND + 3.4), (30, 5, 0.4))
    add_obj('Ferry_pier', mb.mesh('Ferry_pier'), st, MATS['roof'], order=6)
    # flagpole + flag on the front lawn
    mb = MB()
    mb.cyl((62, -58, GROUND), (62, -58, GROUND + 28), 0.25, 8, 0.08)
    mb.box((62, -58, GROUND + 0.6), (2.0, 2.0, 1.2))
    add_obj('Flagpole', mb.mesh('Flagpole'), st, MATS['white'], order=7)
    fx0, fz0, fw, fh = 62.2, GROUND + 22.6, 5.6, 3.0
    wave = lambda x: -58 + 0.3 * math.sin((x - fx0) * 1.2)
    mbr, mbw = MB(), MB()
    for k in range(13):
        z0 = fz0 + fh - (k + 1) * fh / 13
        xs = np.linspace(fx0, fx0 + fw, 10)
        V = [(x, wave(x), z0) for x in xs] + [(x, wave(x), z0 + fh / 13) for x in xs]
        (mbr if k % 2 == 0 else mbw).add(V, [[i, i + 1, 10 + i + 1, 10 + i] for i in range(9)])
    add_obj('Flag_red', mbr.mesh('Flag_red'), st, MATS['flag_r'], order=8)
    add_obj('Flag_white', mbw.mesh('Flag_white'), st, MATS['white'], order=8)
    mb = MB()
    xs = np.linspace(fx0, fx0 + fw * 0.4, 5)
    zc = fz0 + fh - 7 * fh / 13
    V = [(x, wave(x) - 0.03, zc) for x in xs] + [(x, wave(x) - 0.03, fz0 + fh) for x in xs]
    mb.add(V, [[i, i + 1, 5 + i + 1, 5 + i] for i in range(4)])
    add_obj('Flag_canton', mb.mesh('Flag_canton'), st, MATS['flag_b'], order=9)
    # trees: three instanced variants
    rs = np.random.default_rng(7)
    tmeshes = [_tree_mesh('Tree_round_a', 'round', rs), _tree_mesh('Tree_round_b', 'round', rs), _tree_mesh('Tree_pine', 'pine', rs)]
    inner = offset_poly(P, -14.0)
    placed = []
    tries = 0
    while len(placed) < 54 and tries < 6000:
        tries += 1
        x = rs.uniform(-185, 135)
        y = rs.uniform(-80, 95)
        r = math.hypot(x, y)
        if r < 62 or not point_in_poly(x, y, inner):
            continue
        if abs(x) < 8 and y < 0:
            continue
        if any(math.hypot(x - a, y - b) < 9 for a, b in placed):
            continue
        if -175 < x < -95 and -50 < y < 45:     # buildings area
            continue
        if y < -50 and abs(x - 62) < 12:
            continue
        placed.append((x, y))
    for i, (x, y) in enumerate(placed):
        me = tmeshes[2] if (y > 30 and rs.random() < 0.5) else tmeshes[i % 2]
        ob = add_obj('Tree_%02d' % i, me, st, order=20 + i)
        ob.location = (x, y, GROUND)
        s_ = 0.8 + rs.random() * 0.5
        ob.scale = (s_, s_, s_ * (0.9 + rs.random() * 0.3))
        ob.rotation_euler = (0, 0, rs.random() * 6.28)
    # visitors: on the promenade, fort terrace and pedestal balcony
    pm = [_person_mesh('Person_%d' % i, m) for i, m in enumerate(MATS['skin_people'])]
    prom = offset_poly(P, -5.5)
    spots = []
    for i in range(36):
        t = rs.uniform(0, len(prom) - 1)
        a, b = prom[int(t)], prom[(int(t) + 1) % len(prom)]
        f = t - int(t)
        if a[0] < -160:
            continue
        spots.append((a[0] + (b[0] - a[0]) * f + rs.normal() * 1.2, a[1] + (b[1] - a[1]) * f + rs.normal() * 1.2, GROUND + 0.08))
    for i in range(14):
        ang = rs.uniform(0, 2 * math.pi)
        r = rs.uniform(22, 32)
        spots.append((r * math.cos(ang), r * math.sin(ang), FORT_TOP))
    for i in range(10):
        side = i % 4
        x = rs.uniform(-7, 7)
        v = Matrix.Rotation(math.radians(90 * side), 3, 'Z') @ Vector((x, -7.7, FOUND_TOP + 21.0))
        spots.append(tuple(v))
    for i in range(8):
        spots.append((rs.uniform(-50, 50), rs.uniform(-62, -54) if i % 2 else rs.uniform(-78, -72), GROUND + 0.08))
    for i, sp in enumerate(spots):
        ob = add_obj('Visitor_%02d' % i, pm[i % len(pm)], st, order=100 + i)
        ob.location = sp
        ob.rotation_euler = (0, 0, rs.random() * 6.28)
    STATS['figures'] = len(spots)
    # ferries
    fm = _ferry_mesh('Ferry')
    for i, (x, y, rz) in enumerate(((-212, -74, 0.0), (-420, -330, 0.6), (380, -520, 2.4))):
        ob = add_obj('Ferry_%d' % i, fm, st, order=200 + i)
        ob.location = (x, y, 0.0)
        ob.rotation_euler = (0, 0, rz)
    # distant skyline: Lower Manhattan (NE = her left, +X), Jersey City (behind, +Y), Brooklyn, Bayonne
    clusters = [('Skyline_Manhattan', (2700, 350), (700, 900), 70, (60, 330), 'skyline2'),
                ('Skyline_JerseyCity', (300, 2300), (1400, 500), 60, (40, 180), 'skyline2'),
                ('Skyline_Brooklyn', (2600, -1600), (1300, 1100), 110, (12, 45), 'skyline'),
                ('Skyline_Bayonne', (-2200, -1700), (1800, 900), 90, (10, 35), 'skyline'),
                ('Skyline_Jersey_low', (-1600, 1700), (1800, 900), 110, (10, 30), 'skyline')]
    for ci, (nm, c, ext, nb, (hmin, hmax), mk) in enumerate(clusters):
        mb = MB()
        for k in range(nb):
            x = c[0] + rs.uniform(-ext[0] / 2, ext[0] / 2)
            y = c[1] + rs.uniform(-ext[1] / 2, ext[1] / 2)
            h = hmin + (hmax - hmin) * rs.random() ** 2.5
            w = rs.uniform(25, 60)
            mb.box((x, y, h / 2), (w, rs.uniform(25, 60), h), rotz=rs.uniform(-0.3, 0.3))
        if ci == 0:
            mb.box((2650, 420, 270), (60, 60, 540))     # tallest tower
            mb.cyl((2650, 420, 540), (2650, 420, 600), 1.5, 6)
        add_obj(nm, mb.mesh(nm), st, MATS[mk], order=300 + ci)
    # distant shore land masses
    for i, (c, s_) in enumerate((((3200, 400), (900, 3200)), ((0, 2900), (4200, 800)), ((-3000, -1500), (900, 3500)),
                                 ((2800, -2600), (1600, 1600)))):
        mb = MB()
        mb.frustum(-1, 6, s_[0] / 2, s_[1] / 2, s_[0] / 2 - 20, s_[1] / 2 - 20, cx=c[0], cy=c[1])
        add_obj('Shore_%d' % i, mb.mesh('Shore_%d' % i), st, MATS['lawn'], order=320 + i)


# =================================================================== final renders
def cam_hero():
    tgt = Vector((0, 0, 60))
    cam = make_camera('CAM_hero', orbit_pos(tgt, -24, -10.5, 300), tgt, 50, 36)
    cam.data.sensor_fit = 'VERTICAL'
    cam.data.sensor_height = 24
    cam.data.lens = 24 / (2 * math.tan(math.atan(47.0 / 300)))
    return cam


def set_dusk(on):
    sc = bpy.context.scene
    sun = bpy.data.objects['SUN']
    if on:
        d = Vector((SUN_DIR.x, SUN_DIR.y, math.sin(math.radians(2.5)))).normalized()
        sun.rotation_euler = d.to_track_quat('Z', 'Y').to_euler()
        sun.data.energy = 2.6
        sun.data.color = (1.0, 0.45, 0.22)
        setup_world(False)
        for n in sc.world.node_tree.nodes:
            if n.type == 'TEX_SKY':
                n.sun_elevation = math.radians(1.5)
            if n.type == 'BACKGROUND':
                n.inputs['Strength'].default_value = 0.09
        MATS['gold'].node_tree.nodes['TORCH_GLOW'].inputs['Strength'].default_value = 3.5
        bpy.data.objects['TORCH_light'].data.energy = 40000.0
    else:
        sun.rotation_euler = SUN_DIR.to_track_quat('Z', 'Y').to_euler()
        sun.data.energy = 6.0
        sun.data.color = (1.0, 0.80, 0.58)
        setup_world(True)
        MATS['gold'].node_tree.nodes['TORCH_GLOW'].inputs['Strength'].default_value = 0.45
        bpy.data.objects['TORCH_light'].data.energy = 3000.0


def show_stages(upto):
    for i, c in COLL.items():
        hide = i > upto and i < 14
        c.hide_render = hide
        c.hide_viewport = hide


def render_outputs(which):
    setup_render(1080, 1350, ARGS.samples)
    t_all = time.time()
    if 'hero_golden' in which or 'hero_dusk' in which:
        cam = cam_hero()
        cam.data.dof.use_dof = False
        if 'hero_golden' in which:
            set_dusk(False)
            render_to(cam, os.path.join(HERE, 'hero_golden.png'))
        if 'hero_dusk' in which:
            set_dusk(True)
            render_to(cam, os.path.join(HERE, 'hero_dusk.png'))
            set_dusk(False)
    if 'closeup_face' in which:
        tgt = FOCUS['face'] + Vector((-0.6, 0.3, 0.9))
        cam = make_camera('CAM_face', orbit_pos(tgt, -20, -7, 29), tgt, 85, 36)
        cam.data.sensor_fit = 'VERTICAL'
        cam.data.sensor_height = 24
        cam.data.dof.use_dof = True
        cam.data.dof.focus_object = bpy.data.objects['FOCUS_face']
        cam.data.dof.aperture_fstop = 5.6
        render_to(cam, os.path.join(HERE, 'closeup_face.png'))
    if 'aerial' in which:
        tgt = Vector((-20, 0, 26))
        cam = make_camera('CAM_aerial', orbit_pos(tgt, -10, 24, 400), tgt, 40, 36)
        cam.data.sensor_fit = 'VERTICAL'
        cam.data.sensor_height = 24
        cam.data.lens = 24 / (2 * math.tan(math.atan(118.0 / 400)))
        render_to(cam, os.path.join(HERE, 'aerial.png'))
    if 'stages_grid' in which:
        stage_grid()
    log('renders done %.1fs' % (time.time() - t_all))


GRID_STAGES = [(2, 'HARBOUR + FORT WOOD'), (4, 'PEDESTAL'), (5, "EIFFEL'S IRON FRAME"),
               (7, 'COPPER ROBE'), (10, 'ARMS, TABLET, TORCH'), (14, 'COMPLETE')]


def stage_grid():
    sc = bpy.context.scene
    tw, th = 360, 675
    sc.render.resolution_x, sc.render.resolution_y = int(tw * ARGS.res), int(th * ARGS.res)
    tgt = Vector((0, 0, 50))
    cam = make_camera('CAM_grid', orbit_pos(tgt, -35, 6, 300), tgt, 50, 36)
    cam.data.sensor_fit = 'VERTICAL'
    cam.data.sensor_height = 24
    cam.data.lens = 24 / (2 * math.tan(math.atan(62 / 300)))
    tiles = []
    for st, label in GRID_STAGES:
        show_stages(st)
        txt = bpy.data.curves.new('lbl', 'FONT')
        txt.body = '%02d  %s' % (st if st < 14 else 14, label)
        txt.size = 0.0125
        txt.align_x = 'CENTER'
        to = bpy.data.objects.new('lbl', txt)
        sc.collection.objects.link(to)
        to.parent = cam
        to.location = (0, -0.19, -1.0)
        lm = mat_simple('lblmat', (1, 1, 1), emit=((1, 1, 1), 2.0))
        txt.materials.append(lm)
        path = os.path.join(ARGS.testdir, 'grid_%02d.png' % st)
        os.makedirs(ARGS.testdir, exist_ok=True)
        render_to(cam, path)
        bpy.data.objects.remove(to)
        tiles.append(path)
    show_stages(14)
    W, H = int(tw * ARGS.res), int(th * ARGS.res)
    out = np.zeros((2 * H, 3 * W, 4), np.float32)
    for i, pth in enumerate(tiles):
        img = bpy.data.images.load(pth)
        px = np.array(img.pixels[:], np.float32).reshape(H, W, 4)
        r, c = i // 3, i % 3
        out[(1 - r) * H:(2 - r) * H, c * W:(c + 1) * W] = px
        bpy.data.images.remove(img)
    out[:, ::W][:, 1:] = 1.0
    res = bpy.data.images.new('grid', 3 * W, 2 * H, alpha=True)
    res.pixels[:] = out.ravel()
    res.filepath_raw = os.path.join(HERE, 'stages_grid.png')
    res.file_format = 'PNG'
    res.save()
    log('stages_grid saved')


def make_focus_empties():
    for k in ('face', 'torch', 'tablet', 'crown', 'feet'):
        e = bpy.data.objects.new('FOCUS_' + k, None)
        e.empty_display_type = 'PLAIN_AXES'
        e.empty_display_size = 1.0
        e.location = FOCUS[k]
        bpy.context.scene.collection.objects.link(e)


def scene_stats():
    objs = [o for o in bpy.context.scene.objects if 'stage' in o.keys() and o.type == 'MESH']
    polys = 0
    seen = set()
    inst_polys = 0
    for o in objs:
        n = len(o.data.polygons)
        inst_polys += n
        if o.data.name not in seen:
            seen.add(o.data.name)
            polys += n
    per_stage = {}
    for o in objs:
        per_stage[int(o['stage'])] = per_stage.get(int(o['stage']), 0) + 1
    return {'objects_total': len(bpy.context.scene.objects), 'revealable': len(objs), 'unique_polys': polys,
            'rendered_polys': inst_polys, 'per_stage': per_stage}


# =================================================================== MAIN
def main():
    reset_scene()
    build_materials()
    steps = [('island', 1, stage_island), ('fort', 2, stage_fort), ('pedestal', 3, stage_pedestal_core),
             ('peddet', 4, stage_pedestal_details), ('armature', 5, stage_armature), ('feet', 6, stage_feet), ('robe', 7, stage_robe), ('leftarm', 8, stage_left_arm),
             ('rightarm', 9, stage_right_arm), ('torch', 10, stage_torch), ('head', 11, stage_head),
             ('crown', 12, stage_crown), ('env', 13, stage_environment)]
    for key, st, fn in steps:
        if not want(key):
            continue
        t = time.time()
        fn()
        STAGE_TIME[STAGES[st]] = STAGE_TIME.get(STAGES[st], 0) + time.time() - t
        log('stage', key, '%.1fs' % (time.time() - t))
    setup_world(True)
    t = time.time()
    setup_lights()
    STAGE_TIME[STAGES[14]] = STAGE_TIME.get(STAGES[14], 0) + time.time() - t
    if all(k in FOCUS for k in ('face', 'torch', 'tablet', 'crown', 'feet')):
        make_focus_empties()
    st = scene_stats()
    st.update(STATS)
    st['stage_time_s'] = {k: round(v, 2) for k, v in STAGE_TIME.items()}
    st['build_time_s'] = round(time.time() - T_START, 1)
    log('stats', json.dumps(st))
    setup_render(1080, 1350, ARGS.samples)
    if not ARGS.nosave:
        with open(os.path.join(HERE, 'build_stats.json'), 'w') as fh:
            json.dump(st, fh, indent=1)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, 'liberty.blend'), compress=True)
        log('saved liberty.blend')
    if ARGS.test:
        run_tests(ARGS.test.split(','))
    if ARGS.render:
        which = ['hero_golden', 'hero_dusk', 'closeup_face', 'aerial', 'stages_grid'] if ARGS.render == 'all' else ARGS.render.split(',')
        render_outputs(which)


if __name__ == '__main__':
    main()
