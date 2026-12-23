"""Small numpy mesh builder: every piece of geometry in the film goes through here."""
import math
import numpy as np

TAU = 2 * math.pi


def polar(theta, r, z):
    """theta=0 faces the camera (-Y), theta>0 goes to +X (right)."""
    theta, r, z = np.broadcast_arrays(theta, r, z)
    return np.stack([r * np.sin(theta), -r * np.cos(theta), z], -1)


class MB:
    def __init__(self):
        self.v, self.uv, self.tone, self.q, self.t = [], [], [], [], []
        self.qm, self.tm, self.n = [], [], 0

    def add(self, P, quads=None, tris=None, mat=0, tone=0.5, uv=None):
        P = np.asarray(P, float).reshape(-1, 3)
        k = len(P)
        if uv is None:
            uv = np.stack([np.arctan2(P[:, 0], -P[:, 1]) / TAU + .5, (P[:, 2] + 2) / 58], -1)
        self.v.append(P)
        self.uv.append(np.asarray(uv, float).reshape(-1, 2))
        self.tone.append(np.broadcast_to(np.asarray(tone, float).reshape(-1), (k,)))
        if quads is not None and len(quads):
            q = np.asarray(quads, int).reshape(-1, 4) + self.n
            self.q.append(q)
            self.qm.append(np.broadcast_to(np.asarray(mat), (len(q),)))
        if tris is not None and len(tris):
            t = np.asarray(tris, int).reshape(-1, 3) + self.n
            self.t.append(t)
            self.tm.append(np.broadcast_to(np.asarray(mat), (len(t),)))
        self.n += k

    def grid(self, P, mat=0, tone=0.5, uv=None, closed=False, keep=None):
        """P[nu, nv, 3]; closed joins the last u row to the first. keep = mask of cells."""
        nu, nv = P.shape[:2]
        i = np.arange(nu * nv).reshape(nu, nv)
        a = i if closed else i[:-1]
        b = np.roll(i, -1, 0) if closed else i[1:]
        q = np.stack([a[:, :-1], b[:, :-1], b[:, 1:], a[:, 1:]], -1)
        if keep is not None:
            q = q[keep]
        self.add(P.reshape(-1, 3), quads=q.reshape(-1, 4), mat=mat, tone=tone, uv=uv)

    def lathe(self, prof, n=48, center=(0, 0), mat=0, tone=0.5, mod=None, cap=False):
        """Closed lathe around z through center. prof = [(r, z)...]."""
        prof = np.asarray(prof, float)
        th = np.linspace(0, TAU, n, endpoint=False)
        r = np.broadcast_to(prof[None, :, 0], (n, len(prof))).copy()
        z = np.broadcast_to(prof[None, :, 1], r.shape)
        if mod is not None:
            r = r + mod(th[:, None], np.arange(len(prof))[None, :])
        P = polar(th[:, None], r, z) + np.array([center[0], center[1], 0])
        self.grid(P, mat, tone, closed=True)
        if cap:
            for j in (0, -1):
                c = P[:, j].mean(0)
                k = np.arange(n)
                self.add(np.vstack([P[:, j], c]), tris=np.stack([k, (k + 1) % n, np.full(n, n)], -1),
                         mat=mat, tone=tone)

    def ring(self, prof, n=360, mat=0, tone=0.5, mod=None):
        """Lathe around the tower axis with an open seam at the back, so (theta, z) maps stay clean."""
        prof = np.asarray(prof, float)
        th = np.linspace(-math.pi, math.pi, n + 1)
        r = np.broadcast_to(prof[None, :, 0], (n + 1, len(prof))).copy()
        z = np.broadcast_to(prof[None, :, 1], r.shape)
        if mod is not None:
            r = r + mod(th[:, None], np.arange(len(prof))[None, :])
        P = polar(th[:, None], r, z)
        uv = np.stack([np.broadcast_to(th[:, None] / TAU + .5, r.shape), (z + 2) / 58], -1)
        self.grid(P, mat, tone, uv=uv)

    def box(self, lo, hi, bevel=0.01, mat=0, tone=0.5, M=None, uv=None):
        """Chamfered box. M maps an (n,3) array of local points to world."""
        lo, hi = np.asarray(lo, float), np.asarray(hi, float)
        P, q, t = _chamfer_box(lo, hi, min(bevel, .45 * float((hi - lo).min())))
        if M is not None:
            P = M(P)
        self.add(P, quads=q, tris=t, mat=mat, tone=tone, uv=uv)

    def tube(self, pts, rad, n=10, mat=0, tone=0.5, cap=True):
        """Round tube along a polyline; rad can be scalar or per point."""
        pts = np.asarray(pts, float)
        rad = np.broadcast_to(np.asarray(rad, float), (len(pts),))
        T = np.gradient(pts, axis=0)
        T /= np.linalg.norm(T, axis=1)[:, None] + 1e-12
        ref = np.array([0, 1., 0]) if abs(T[0, 1]) < .9 else np.array([1., 0, 0])
        N = np.cross(T, ref)
        N /= np.linalg.norm(N, axis=1)[:, None] + 1e-12
        B = np.cross(T, N)
        a = np.linspace(0, TAU, n, endpoint=False)
        P = pts[None] + rad[None, :, None] * (np.cos(a)[:, None, None] * N[None] + np.sin(a)[:, None, None] * B[None])
        self.grid(P, mat, tone, closed=True)
        if cap:
            k = np.arange(n)
            for j in (0, -1):
                self.add(np.vstack([P[:, j], pts[j]]), tris=np.stack([k, (k + 1) % n, np.full(n, n)], -1),
                         mat=mat, tone=tone)

    def merge(self, other, M=None):
        for P, uv, tone in zip(other.v, other.uv, other.tone):
            self.v.append(M(P) if M else P)
            self.uv.append(uv)
            self.tone.append(tone)
        self.q += [q + self.n for q in other.q]
        self.t += [t + self.n for t in other.t]
        self.qm += other.qm
        self.tm += other.tm
        self.n += other.n

    def arrays(self):
        v = np.vstack(self.v)
        q = np.vstack(self.q) if self.q else np.zeros((0, 4), int)
        t = np.vstack(self.t) if self.t else np.zeros((0, 3), int)
        qm = np.concatenate(self.qm) if self.qm else np.zeros(0, int)
        tm = np.concatenate(self.tm) if self.tm else np.zeros(0, int)
        return v, q, t, qm, tm, np.vstack(self.uv), np.concatenate(self.tone)

    def to_object(self, name, mats, coll=None, smooth_deg=32):
        import bpy
        v, q, t, qm, tm, uv, tone = self.arrays()
        me = bpy.data.meshes.new(name)
        me.vertices.add(len(v))
        me.vertices.foreach_set("co", v.astype(np.float32).ravel())
        nl = 4 * len(q) + 3 * len(t)
        me.loops.add(nl)
        me.loops.foreach_set("vertex_index", np.concatenate([q.ravel(), t.ravel()]).astype(np.int32))
        me.polygons.add(len(q) + len(t))
        starts = np.concatenate([np.arange(len(q)) * 4, 4 * len(q) + np.arange(len(t)) * 3])
        me.polygons.foreach_set("loop_start", starts.astype(np.int32))
        me.polygons.foreach_set("material_index", np.concatenate([qm, tm]).astype(np.int32))
        me.update(calc_edges=True)
        me.validate()
        for m in mats:
            me.materials.append(m)
        a = me.attributes.new("rest", 'FLOAT_VECTOR', 'POINT')
        a.data.foreach_set("vector", v.astype(np.float32).ravel())
        a = me.attributes.new("tone", 'FLOAT', 'POINT')
        a.data.foreach_set("value", tone.astype(np.float32))
        a = me.attributes.new("uvp", 'FLOAT2', 'POINT')
        a.data.foreach_set("vector", uv.astype(np.float32).ravel())
        me.shade_smooth()
        me.set_sharp_from_angle(angle=math.radians(smooth_deg))
        ob = bpy.data.objects.new(name, me)
        (coll or bpy.context.scene.collection).objects.link(ob)
        return ob


def _chamfer_box(lo, hi, b):
    P, idx = [], {}
    for cx in (0, 1):
        for cy in (0, 1):
            for cz in (0, 1):
                c = [cx, cy, cz]
                base = np.array([hi[k] if c[k] else lo[k] for k in range(3)])
                inn = np.array([-b if c[k] else b for k in range(3)])
                for ax in range(3):         # vertex that lies on the face normal to ax
                    p = base.copy()
                    for k in range(3):
                        if k != ax:
                            p[k] += inn[k]
                    idx[(cx, cy, cz, ax)] = len(P)
                    P.append(p)
    q, t = [], []
    for ax in range(3):
        o = [k for k in range(3) if k != ax]
        for s in (0, 1):
            f = []
            for u, w in ((0, 0), (1, 0), (1, 1), (0, 1)):
                c = [0, 0, 0]
                c[ax], c[o[0]], c[o[1]] = s, u, w
                f.append(idx[(*c, ax)])
            q.append(f)
        for u in (0, 1):
            for w in (0, 1):
                c0, c1 = [0, 0, 0], [0, 0, 0]
                c0[ax], c1[ax] = 0, 1
                for c in (c0, c1):
                    c[o[0]], c[o[1]] = u, w
                q.append([idx[(*c0, o[0])], idx[(*c1, o[0])], idx[(*c1, o[1])], idx[(*c0, o[1])]])
    for cx in (0, 1):
        for cy in (0, 1):
            for cz in (0, 1):
                t.append([idx[(cx, cy, cz, a)] for a in range(3)])
    return np.array(P), q, t


def fillet(prof, d=0.012):
    """Replace every corner of a profile by two points, so the edge catches light."""
    prof = np.asarray(prof, float)
    out = [prof[0]]
    for a, b, c in zip(prof[:-2], prof[1:-1], prof[2:]):
        u, w = a - b, c - b
        lu, lw = np.linalg.norm(u), np.linalg.norm(w)
        out += [b + u / lu * min(d, .4 * lu), b + w / lw * min(d, .4 * lw)]
    out.append(prof[-1])
    return np.array(out)


def frame(theta, r, z=0.0):
    """Local (s tangent, d outward, z up) -> world, rigid frame at angle theta, radius r."""
    c, s = math.cos(theta), math.sin(theta)

    def M(P):
        P = np.asarray(P, float)
        x = s * (r + P[..., 1]) + c * P[..., 0]
        y = -c * (r + P[..., 1]) + s * P[..., 0]
        return np.stack([x, y, P[..., 2] + z], -1)
    return M


def bent(theta, rref):
    """Local (s, d, z) -> world, wrapped around the tower: s is arc length at rref."""
    def M(P):
        P = np.asarray(P, float)
        return polar(theta + P[..., 0] / rref, rref + P[..., 1], P[..., 2])
    return M


def arch_bay(mb, M, hw, a, zs, ztop, d0, d1, prof, z0=None, na=20, nb=3, mat=0, mat_v=None, tone=.5,
             nleg=4, back=True, bottom=True, sofmat=None):
    """Wall panel |s|<hw, z0..ztop with an arched opening (radius a, springing zs), from depth d0 (back) to
    d1 (front). prof = archivolt profile [(offset from the opening edge, extra depth)...]."""
    mat_v = mat if mat_v is None else mat_v
    sofmat = mat if sofmat is None else sofmat
    ph = np.linspace(0, math.pi, 2 * na + 1)
    crn = math.atan2(ztop - zs, hw)                      # keep the panel corners exact
    ph[np.argmin(abs(ph - crn))] = crn
    ph[np.argmin(abs(ph - (math.pi - crn)))] = math.pi - crn
    cx, sn = np.cos(ph), np.sin(ph)
    with np.errstate(divide='ignore'):
        k = np.minimum(hw / np.maximum(abs(cx), 1e-9), (ztop - zs) / np.maximum(sn, 1e-9))

    def path(off):
        s, z = (a + off) * cx, zs + (a + off) * sn
        if z0 is not None:
            zl = np.linspace(z0, zs, nleg, endpoint=False)
            s = np.concatenate([np.full(nleg, a + off), s, np.full(nleg, -a - off)])
            z = np.concatenate([zl, z, zl[::-1]])
        return s, z
    so, zo = k * cx, zs + k * sn
    fade = np.ones_like(ph)
    if z0 is not None:
        zl = np.linspace(z0, zs, nleg, endpoint=False)
        so = np.concatenate([np.full(nleg, hw), so, np.full(nleg, -hw)])
        zo = np.concatenate([zl, zo, zl[::-1]])
        fade = np.concatenate([np.zeros(nleg), fade, np.zeros(nleg)])
    rows = []
    for off, dd in prof:
        s, z = path(off)
        rows.append(np.stack([s, d1 + dd * fade, z], -1))
    mb.grid(M(np.stack(rows, 1)), mat_v, tone)
    s, z = path(prof[-1][0])
    R = [np.stack([s * (1 - q) + so * q, np.full_like(s, d1), z * (1 - q) + zo * q], -1)
         for q in np.linspace(0, 1, nb + 1)]
    mb.grid(M(np.stack(R, 1)), mat, tone)
    s, z = path(0)
    mb.grid(M(np.stack([np.stack([s, np.full_like(s, d), z], -1) for d in np.linspace(d1, d0, 3)], 1)), sofmat, tone)
    if back:
        R = [np.stack([s * (1 - q) + so * q, np.full_like(s, d0), z * (1 - q) + zo * q], -1)
             for q in np.linspace(0, 1, nb + 2)]
        mb.grid(M(np.stack(R, 1)), sofmat, tone)
    if bottom:
        zb = zs if z0 is None else z0
        for sg in (1, -1):
            ss = np.linspace(a, hw, 3) * sg
            mb.grid(M(np.stack([np.stack([ss, np.full(3, d), np.full(3, zb)], -1) for d in (d0, d1)], 1)), sofmat, tone)
