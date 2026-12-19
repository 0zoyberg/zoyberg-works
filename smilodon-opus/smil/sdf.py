# sdf.py - signed-distance "clay" modelling on a voxel grid, meshed with OpenVDB
import numpy as np
import bpy
import openvdb as vdb
from mathutils import Matrix, Vector


def smin(a, b, k):
    if k <= 0:
        return np.minimum(a, b)
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b + (a - b) * h - k * h * (1.0 - h)


def smax(a, b, k):
    return -smin(-a, -b, k)


def rot_matrix(rx=0.0, ry=0.0, rz=0.0):
    """degrees, applied X then Y then Z; returns 3x3 numpy"""
    m = Matrix.Rotation(np.radians(rz), 3, 'Z') @ Matrix.Rotation(np.radians(ry), 3, 'Y') @ Matrix.Rotation(np.radians(rx), 3, 'X')
    return np.array(m, dtype=np.float32)


class Grid:
    def __init__(self, lo, hi, vs, init=1.0):
        self.lo = np.array(lo, np.float64)
        self.vs = float(vs)
        self.n = (np.ceil((np.array(hi, np.float64) - self.lo) / vs).astype(int) + 1)
        self.f = np.full(tuple(self.n), init, np.float32)

    def _slices(self, bmin, bmax):
        a = np.floor((np.array(bmin) - self.lo) / self.vs).astype(int)
        b = np.ceil((np.array(bmax) - self.lo) / self.vs).astype(int) + 1
        a = np.clip(a, 0, self.n); b = np.clip(b, 0, self.n)
        if np.any(b <= a):
            return None
        return tuple(slice(i, j) for i, j in zip(a, b))

    def coords(self, sl):
        X = (self.lo[0] + np.arange(sl[0].start, sl[0].stop) * self.vs).astype(np.float32)[:, None, None]
        Y = (self.lo[1] + np.arange(sl[1].start, sl[1].stop) * self.vs).astype(np.float32)[None, :, None]
        Z = (self.lo[2] + np.arange(sl[2].start, sl[2].stop) * self.vs).astype(np.float32)[None, None, :]
        return X, Y, Z

    def apply(self, bmin, bmax, func, op='union', k=0.0):
        sl = self._slices(bmin, bmax)
        if sl is None:
            return
        X, Y, Z = self.coords(sl)
        d = np.broadcast_to(func(X, Y, Z), tuple(s.stop - s.start for s in sl)).astype(np.float32)
        f = self.f[sl]
        if op == 'union':
            self.f[sl] = smin(f, d, k)
        elif op == 'sub':
            self.f[sl] = smax(f, -d, k)
        elif op == 'inter':
            self.f[sl] = smax(f, d, k)

    def all_coords(self):
        return self.coords(tuple(slice(0, n) for n in self.n))

    def mesh_arrays(self, iso=0.0):
        g = vdb.FloatGrid(float(self.f.max()))
        g.copyFromArray(np.ascontiguousarray(self.f))
        pts, quads = g.convertToQuads(isovalue=iso)
        pts = self.lo + pts.astype(np.float64) * self.vs
        return pts.astype(np.float32), quads.astype(np.int64)


# ---------------------------------------------------------------- primitives
# every primitive returns a function f(X,Y,Z) -> distance (approx SDF), plus its bounds

def _local(X, Y, Z, c, R):
    px, py, pz = X - c[0], Y - c[1], Z - c[2]
    if R is None:
        return px, py, pz
    # p_local = R^T p
    return (R[0, 0] * px + R[1, 0] * py + R[2, 0] * pz,
            R[0, 1] * px + R[1, 1] * py + R[2, 1] * pz,
            R[0, 2] * px + R[1, 2] * py + R[2, 2] * pz)


def ellipsoid(c, r, R=None):
    c = np.array(c, np.float32); r = np.array(r, np.float32)

    def f(X, Y, Z):
        x, y, z = _local(X, Y, Z, c, R)
        k0 = np.sqrt((x / r[0]) ** 2 + (y / r[1]) ** 2 + (z / r[2]) ** 2)
        k1 = np.sqrt((x / r[0] ** 2) ** 2 + (y / r[1] ** 2) ** 2 + (z / r[2] ** 2) ** 2) + 1e-9
        return k0 * (k0 - 1.0) / k1
    m = float(r.max()) * 1.05
    return f, c - m, c + m


def capsule(a, b, ra, rb=None, flat=None):
    """round cone from a (radius ra) to b (radius rb). flat=(axis_vec, scale) squashes across."""
    a = np.array(a, np.float32); b = np.array(b, np.float32)
    rb = ra if rb is None else rb
    ba = b - a; L2 = float(ba @ ba) + 1e-12

    def f(X, Y, Z):
        px, py, pz = X - a[0], Y - a[1], Z - a[2]
        if flat is not None:
            n = np.array(flat[0], np.float32); n /= np.linalg.norm(n); s = flat[1]
            # squash component along n (relative to segment) by 1/s
            d = px * n[0] + py * n[1] + pz * n[2]
            px = px + d * n[0] * (1 / s - 1); py = py + d * n[1] * (1 / s - 1); pz = pz + d * n[2] * (1 / s - 1)
        t = np.clip((px * ba[0] + py * ba[1] + pz * ba[2]) / L2, 0.0, 1.0)
        dx = px - ba[0] * t; dy = py - ba[1] * t; dz = pz - ba[2] * t
        return np.sqrt(dx * dx + dy * dy + dz * dz) - (ra + (rb - ra) * t)
    m = max(ra, rb) * 1.1
    lo = np.minimum(a, b) - m; hi = np.maximum(a, b) + m
    return f, lo, hi


def rbox(c, h, rr, R=None):
    """rounded box, half extents h, rounding rr"""
    c = np.array(c, np.float32); h = np.array(h, np.float32)

    def f(X, Y, Z):
        x, y, z = _local(X, Y, Z, c, R)
        qx = np.abs(x) - h[0] + rr; qy = np.abs(y) - h[1] + rr; qz = np.abs(z) - h[2] + rr
        out = np.sqrt(np.maximum(qx, 0) ** 2 + np.maximum(qy, 0) ** 2 + np.maximum(qz, 0) ** 2)
        return out + np.minimum(np.maximum(qx, np.maximum(qy, qz)), 0) - rr
    m = float(np.linalg.norm(h)) * 1.05
    return f, c - m, c + m


def polyline_tube(pts, radii, flat=None):
    """list of capsules along a polyline -> list of (f, lo, hi)"""
    out = []
    for i in range(len(pts) - 1):
        out.append(capsule(pts[i], pts[i + 1], radii[i], radii[i + 1], flat))
    return out


# ---------------------------------------------------------------- blender mesh helpers

def mesh_from_arrays(name, verts, faces, recalc=True):
    me = bpy.data.meshes.new(name)
    nv = len(verts); faces = np.asarray(faces)
    nf = len(faces); fs = faces.shape[1]
    me.vertices.add(nv)
    me.vertices.foreach_set('co', np.asarray(verts, np.float32).ravel())
    me.loops.add(nf * fs)
    me.loops.foreach_set('vertex_index', faces.astype(np.int32).ravel())
    me.polygons.add(nf)
    me.polygons.foreach_set('loop_start', (np.arange(nf) * fs).astype(np.int32))
    me.update(calc_edges=True)
    me.validate(clean_customdata=False)
    if recalc:
        import bmesh
        bm = bmesh.new(); bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me); bm.free()
    shade_smooth(me)
    return me


def apply_modifiers(obj, mods):
    """mods: list of (type, dict). Applies them through the depsgraph, returns obj with new mesh"""
    for t, kw in mods:
        m = obj.modifiers.new(t, t)
        for k, v in kw.items():
            setattr(m, k, v)
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    ev = obj.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=False, depsgraph=dg)
    old = obj.data
    obj.modifiers.clear()
    obj.data = me
    if old.users == 0:
        bpy.data.meshes.remove(old)
    return obj


def shade_smooth(me):
    me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), bool))
