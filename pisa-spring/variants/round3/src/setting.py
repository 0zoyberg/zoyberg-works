"""Everything around the tower: trench and railing, lawn, cathedral, houses, trees, hills, people."""
import math
import numpy as np
from meshlib import MB, TAU, polar, fillet, frame, bent, arch_bay

R_TR = 12.0                                    # radius of the sunken walkway
CAM = np.array([-2.0, -120.0, 1.7])


def flat(x0, y0, ang=0.0):
    """Local (s, d outward, z) on a flat facade whose outward normal is -Y turned by ang."""
    c, s = math.cos(ang), math.sin(ang)

    def M(P):
        P = np.asarray(P, float)
        return np.stack([x0 + c * P[..., 0] + s * P[..., 1], y0 + s * P[..., 0] - c * P[..., 1], P[..., 2]], -1)
    return M


class Facade:
    """Adds flat pieces with planar uv, so the wall map tiles over them."""
    def __init__(self, mb, M):
        self.mb, self.M = mb, M

    def quad(self, s0, s1, z0, z1, d=0.0, mat=0, top=None):
        P = np.array([[s0, d, z0], [s1, d, z0], [s1, d, z1 if top is None else top[1]], [s0, d, z1 if top is None else top[0]]])
        self.mb.add(self.M(P), quads=[[0, 1, 2, 3]], mat=mat, uv=np.stack([P[:, 0] / 48.6, (P[:, 2] + 2) / 58], -1))

    def box(self, lo, hi, mat=0, bevel=.02):
        self.mb.box(lo, hi, bevel, mat, .5, self.M)

    def window(self, c, z0, zs, a, dep=.30):
        """Round-headed window: deep moulded frame with a dark back."""
        q = MB()
        arch_bay(q, lambda P: self.M(np.asarray(P, float) + np.array([c, 0, 0])), a + .30, a, zs, zs + a + .28, 0, dep,
                 [(0, 0), (.03, .04), (.14, .04), (.16, 0)], z0=z0, mat=1, na=8, nb=1, back=False)
        self.mb.merge(q)
        P = np.array([[c - a - .1, .02, z0], [c + a + .1, .02, z0], [c + a + .1, .02, zs + a], [c - a - .1, .02, zs + a]])
        self.mb.add(self.M(P), quads=[[0, 1, 2, 3]], mat=3)

    def seams(self, s0, s1, a, b, step=.95):
        """Raised seams of lead sheets on a roof plane from (d, z)=a at the eaves to b at the ridge."""
        for s in np.arange(s0, s1, step):
            self.mb.tube(self.M(np.array([[s, a[0], a[1] + .04], [s, b[0], b[1] + .04]])), .055, 5, 4, .5, cap=False)

    def tri(self, pts, mat=0):
        P = np.array([[s, d, z] for s, d, z in pts])
        self.mb.add(self.M(P), tris=[[0, 1, 2]], mat=mat, uv=np.stack([P[:, 0] / 48.6, (P[:, 2] + 2) / 58], -1))

    def arches(self, s0, s1, n, z0, zs, a, ztop, dep=.3, mat=0, colr=.22, window=0, diamond=False, colmat=1):
        w = (s1 - s0) / n
        prof = [(0, 0), (.03, .08), (.18, .08), (.2, .03), (.3, .03), (.32, 0)]
        for k in range(n):
            c = s0 + (k + .5) * w
            M = lambda P, c=c: self.M(np.asarray(P, float) + np.array([c, 0, 0]))
            q = MB()
            arch_bay(q, M, w / 2, a, zs, ztop, 0, dep, prof, mat=mat, na=8, nb=1, back=False)
            q.uv = [np.stack([u[:, 0] * 0 + (c + 0 * u[:, 0]) / 48.6, u[:, 1]], -1) for u in q.uv]
            self.mb.merge(q)
            if window:
                self.window(c, zs - window, zs - .35, .42)
            if diamond:
                for sc, m, d in ((.85, 1, .05), (.62, 2, .07), (.36, 1, .09)):
                    P = np.array([[c + sc, d, zs + .25], [c, d, zs + .25 + sc], [c - sc, d, zs + .25], [c, d, zs + .25 - sc]])
                    self.mb.add(self.M(P), quads=[[0, 1, 2, 3]], mat=m)
        for k in range(n + 1):
            c = s0 + k * w
            p = self.M(np.array([[c, dep * .7, z0], [c, dep * .7, zs - .5], [c, dep * .7, zs - .45], [c, dep * .7, zs]]))
            self.mb.tube(p, [colr, colr * .9, colr * 1.2, colr * 1.7], 10, colmat, .5, cap=False)


def cathedral():
    """Simplified mass. Slots: 0 wall map, 1 white marble, 2 grey marble, 3 dark, 4 lead roof, 5 column."""
    mb = MB()
    X0, X1, Y0, D = -132.0, -34.0, 88.0, 34.0
    F = Facade(mb, flat(0, Y0))

    def block(F, s0, s1, n, big=True):
        F.quad(s0, s1, 0, 13.4)
        F.arches(s0, s1, n, .6, 8.6, (s1 - s0) / n * .36, 12.4, .32, 0, .26, window=2.4, diamond=True)
        F.box([s0 - .3, -.2, 12.4], [s1 + .3, .75, 12.9], 1)
        F.box([s0 - .2, -.2, 12.9], [s1 + .2, .40, 13.4], 2)
        F.box([s0 - .3, -.2, 0], [s1 + .3, .6, .6], 1)
        F.quad(s0, s1, 13.4, 20.2)
        m = n * 2
        for k in range(m + 1):
            c = s0 + (s1 - s0) * k / m
            F.box([c - .17, -.05, 13.4], [c + .17, .2, 19.4], 1)
        F.box([s0 - .3, -.1, 19.4], [s1 + .3, .70, 20.2], 1)
        for k in range(n):
            c = s0 + (s1 - s0) * (k + .25) / n
            F.window(c, 14.8, 17.3, .40)

    block(F, X0, X1, 22)
    # lead roof of the aisle, clerestory with its arcade, main roof
    yb = 9.0
    P = np.array([[X0 - .4, Y0 - .5, 20.2], [X1 + .4, Y0 - .5, 20.2], [X1 + .4, Y0 + yb, 23.2], [X0 - .4, Y0 + yb, 23.2]])
    mb.add(P, quads=[[0, 1, 2, 3]], mat=4)
    F.seams(X0, X1, (.5, 20.2), (-yb, 23.2))
    G = Facade(mb, flat(0, Y0 + yb))
    G.seams(X0, X1, (.6, 30.4), (-(D / 2 - yb), 35.0))
    G.quad(X0, X1, 23.0, 31.0)
    G.arches(X0, X1, 30, 23.4, 27.6, 1.05, 29.6, .25, 0, .17, window=2.2)
    G.box([X0 - .3, -.2, 29.6], [X1 + .3, .5, 30.4], 1)
    yr = Y0 + D / 2
    P = np.array([[X0 - .5, Y0 + yb - .6, 30.4], [X1 + .5, Y0 + yb - .6, 30.4], [X1 + .5, yr, 35.0], [X0 - .5, yr, 35.0]])
    mb.add(P, quads=[[0, 1, 2, 3]], mat=4)
    E = Facade(mb, flat(X1, Y0 + D / 2, math.pi / 2))                    # east end, faces the tower
    E.quad(-D / 2, D / 2, 0, 20.2)
    E.quad(-D / 2 + yb, D / 2 - yb, 20, 30.6)
    E.tri([(-D / 2 + yb - .6, 0, 30.4), (D / 2 - yb + .6, 0, 30.4), (0, 0, 35)])
    # apse with three tiers
    q = MB()
    ra = 7.6
    q.lathe([(ra, 0), (ra, 11.8), (ra + .4, 12), (ra + .4, 12.6), (ra, 12.8), (ra, 24)], 64, mat=0)
    q.lathe([(ra + .5, 23.6), (ra + .5, 24.2), (0, 27.5)], 64, mat=4)
    for z0, zs, zt, nn in ((.5, 8.6, 11.8, 14), (13, 16.2, 17.6, 26), (18.2, 21.6, 23.4, 26)):
        for k in range(nn):
            t = -math.pi / 2 + math.pi * (k + .5) / nn
            w = math.pi * ra / nn / 2
            arch_bay(q, bent(t, ra), w, w * .72, zs, zt, 0, .3, [(0, 0), (.02, .06), (.12, .06), (.14, 0)], mat=1, na=6,
                     nb=1, back=False)
            q.tube(polar(np.full(2, t + math.pi / nn / 2 * 1.0), ra + .2, np.array([z0, zs])), .15, 8, 5)
    ca, sa = math.cos(math.pi / 2), math.sin(math.pi / 2)
    mb.merge(q, lambda P: np.stack([X1 + ca * P[:, 0] - sa * P[:, 1], Y0 + D / 2 + sa * P[:, 0] + ca * P[:, 1], P[:, 2]], -1))
    # transept
    tx0, tx1, ty = -84.0, -67.0, 72.0
    T = Facade(mb, flat(0, ty))
    block(T, tx0, tx1, 4)
    T.quad(tx0 + 2.6, tx1 - 2.6, 20, 27.0)
    T.arches(tx0 + 2.6, tx1 - 2.6, 6, 20.4, 23.6, .72, 25.4, .25, 0, .15, window=1.6)
    T.box([tx0 + 2.4, -.2, 25.4], [tx1 - 2.4, .45, 26.0], 1)
    c = (tx0 + tx1) / 2
    T.tri([(tx0 + 2.2, 0, 26), (tx1 - 2.2, 0, 26), (c, 0, 30.6)])
    for sg in (1, -1):
        e = tx1 if sg > 0 else tx0
        S = Facade(mb, flat(e, (ty + Y0) / 2, sg * math.pi / 2))
        L = (Y0 - ty) / 2
        S.quad(-L, L, 0, 20.2)
        S.arches(-L, L, 4, .6, 8.6, 1.4, 12.4, .3, 0, .24, diamond=True)
        S.box([-L, -.2, 12.4], [L, .5, 13.3], 1)
        S.box([-L, -.2, 19.4], [L, .45, 20.2], 1)
        x_in = e - sg * 2.6
        mb.add(np.array([[e + sg * .4, ty - .4, 20.2], [e + sg * .4, Y0, 20.2], [x_in, Y0, 22.2], [x_in, ty - .4, 22.2]]),
               quads=[[0, 1, 2, 3]], mat=4)
        S2 = Facade(mb, flat(x_in, (ty + Y0) / 2 + 4, sg * math.pi / 2))
        S2.quad(-L - 4, L + 6, 22, 26)
        mb.add(np.array([[x_in + sg * .5, ty - .5, 25.9], [x_in + sg * .5, Y0 + 14, 25.9], [c, Y0 + 14, 30.7], [c, ty - .5, 30.7]]),
               quads=[[0, 1, 2, 3]], mat=4)
    # dome on its drum
    q = MB()
    q.lathe([(9.2, 28), (9.2, 36.4), (9.8, 36.7), (9.8, 37.4), (9.3, 37.5)], 64, mat=0)
    for k in range(32):
        t = TAU * k / 32
        q.tube(polar(np.full(2, t), 9.35, np.array([33, 36.5])), .16, 8, 5)
    u = np.linspace(0, 1, 16)
    q.lathe([(9.2 * math.cos(a * math.pi / 2) ** .9 + .0, 37.5 + 11.5 * math.sin(a * math.pi / 2)) for a in u], 96, mat=4,
            mod=lambda th, j: 0 * th)
    for k in range(24):                                        # lead ribs
        t = TAU * k / 24
        q.tube(polar(np.full(15, t), 9.24 * np.cos(u[:15] * math.pi / 2) ** .9, 37.5 + 11.5 * np.sin(u[:15] * math.pi / 2)), .16, 6, 1, .9)
    q.lathe([(1.0, 48.6), (1.0, 50.2), (1.3, 50.4), (1.1, 51.0), (0.5, 51.6), (.1, 52.0), (.06, 53.6), (0, 53.6)], 24, mat=1)
    mb.merge(q, lambda P: P + np.array([c, yr, 0]))
    return mb


def trench():
    """0 marble floor, 1 wall blocks, 2 coping stone, 3 iron, 4 paving."""
    mb = MB()
    mb.ring([(6.8, -1.0), (R_TR + .05, -1.0)], 180, 0)
    mb.ring([(R_TR, -1.02), (R_TR, 0)], 240, 1)
    mb.ring(fillet([(R_TR - .06, -.02), (R_TR - .06, .10), (R_TR + .48, .10), (R_TR + .48, -.05)], .015), 240, 2)
    mb.ring(fillet([(R_TR + .48, .03), (R_TR + 2.9, .03), (R_TR + 2.9, -.1)], .01), 240, 4)
    R, z0 = R_TR + .22, .10
    for zr in (.12, 1.02):
        r = .02
        mb.ring([(R - r, z0 + zr - r), (R + r, z0 + zr - r), (R + r, z0 + zr + r), (R - r, z0 + zr + r), (R - r, z0 + zr - r)],
                240, 3)
    n = 540
    for k in range(n):
        M = frame(TAU * k / n, R, z0)
        if k % 15 == 0:
            mb.box([-.035, -.035, 0], [.035, .035, 1.12], .006, 3, .5, M)
            mb.lathe([(0, 1.10), (.045, 1.13), (.06, 1.18), (.045, 1.23), (0, 1.25)], 8, tuple(polar(TAU * k / n, R, 0)[:2]), 3)
        else:
            mb.box([-.009, -.009, .12], [.009, .009, 1.02], .002, 3, .5, M)
    return mb


def ground():
    """0 lawn, 1 paving."""
    mb = MB()
    r = np.concatenate([[R_TR + .4], np.geomspace(R_TR + 2, 9000, 60)])
    th = np.linspace(-math.pi, math.pi, 181)
    P = polar(th[:, None], r[None], 0)
    mb.grid(P, 0)
    # paved path in front of the tower and its kerbs
    x = np.linspace(-130, 130, 900)
    P = np.stack([np.stack([x, np.full(900, y), np.full(900, .03)], -1) for y in np.linspace(0, 1, 4)], 1)
    P[..., 1] = -21.4 + P[..., 1] * 4.9
    P[:, 0, 1] += .10 * np.sin(x * 1.7) + .07 * np.sin(x * 4.3 + 1)
    mb.grid(P, 1)
    mb.box([-130, -16.5, -.05], [130, -16.36, .07], .01, 1)
    # link from the path to the railing
    P = np.stack([np.stack([np.full(6, x_[0]), np.linspace(-16.5, -13.5, 6), np.full(6, .026)], -1) for x_ in np.array([[-3.], [3.]])], 1)
    mb.grid(P, 1)
    return mb


def grass_patch(seed, size=2.0, n=9000):
    """Mown blades: each blade a bent three-point strip."""
    r = np.random.default_rng(seed)
    mb = MB()
    x, y = r.uniform(-size / 2, size / 2, (2, n))
    a, h = r.uniform(0, TAU, n), r.normal(.042, .008, n).clip(.02, .075)
    lean, w = r.uniform(.1, .85, n), r.uniform(.0022, .0042, n)
    dx, dy = np.cos(a), np.sin(a)
    b = r.uniform(0, TAU, n)
    wx, wy = np.cos(b) * w, np.sin(b) * w
    V = np.empty((n, 5, 3))
    V[:, 0] = np.stack([x - wx, y - wy, 0 * x], -1)
    V[:, 1] = np.stack([x + wx, y + wy, 0 * x], -1)
    mx, my = x + dx * lean * h * .35, y + dy * lean * h * .35
    V[:, 2] = np.stack([mx + wx * .8, my + wy * .8, h * .6], -1)
    V[:, 3] = np.stack([mx - wx * .8, my - wy * .8, h * .6], -1)
    V[:, 4] = np.stack([x + dx * lean * h, y + dy * lean * h, h * (1 - .25 * lean)], -1)
    i = np.arange(n)[:, None] * 5
    mb.add(V, quads=i + np.array([[0, 1, 2, 3]]), tris=i + np.array([[3, 2, 4]]), tone=np.repeat(r.random(n), 5))
    return mb


def leaves(P, N, r, size, mb, mat=0, tone=None):
    """Small randomly turned leaf cards."""
    n = len(P)
    d = N + r.normal(0, .7, (n, 3)); d /= np.linalg.norm(d, axis=1)[:, None]
    u = np.cross(d, r.normal(0, 1, (n, 3))); u /= np.linalg.norm(u, axis=1)[:, None]
    w = np.cross(d, u)
    s = size * r.uniform(.6, 1.4, n)[:, None]
    V = np.stack([P - u * s, P + w * s * .6, P + u * s, P - w * s * .6], 1)
    mb.add(V, quads=np.arange(4 * n).reshape(-1, 4), mat=mat, tone=np.repeat(r.random(n) if tone is None else tone, 4))


def cypress(seed, h=12.0, w=1.35, n=21000):
    r = np.random.default_rng(seed)
    h, w = h * r.uniform(.82, 1.12), w * r.uniform(.78, 1.35)
    mb = MB()
    u = r.random(n) ** .8
    t = r.uniform(0, TAU, n)

    def prof(u):
        return w * np.clip(u / .12, 0, 1) ** .6 * (1 - u) ** .62 * 1.12
    lump = 1 + .22 * np.sin(t * 2 + 7 * u + 2 * seed) + .16 * np.sin(t * 5 - 19 * u + seed) + .13 * r.normal(0, 1, n)
    rr = prof(u) * lump
    P = np.stack([rr * np.cos(t), rr * np.sin(t), .5 + u * (h - .5)], -1)
    N = np.stack([np.cos(t), np.sin(t), np.full(n, .9)], -1)
    leaves(P, N, r, .11, mb, 0, np.clip(.5 + .3 * (lump - 1) / .2 + r.normal(0, .15, n), 0, 1))
    uu = np.linspace(0, 1, 14)
    mb.lathe([(prof(k) * .84, .5 + k * (h - .5)) for k in uu], 14, mat=0, tone=.05)
    mb.tube([[0, 0, 0], [0, 0, 1.2]], .16, 8, 1)
    return mb


def broad(seed, h=9.0, w=4.2, n=14000, pine=False):
    r = np.random.default_rng(seed)
    mb = MB()
    k = 14
    if pine:
        c = np.stack([r.uniform(-w, w, k) * .75, r.uniform(-w, w, k) * .75, r.uniform(h * .74, h * .86, k)], -1)
        s = np.stack([r.uniform(1.2, 2.0, k), r.uniform(1.2, 2.0, k), r.uniform(.7, 1.1, k)], -1)
    else:
        c = np.stack([r.normal(0, w * .36, k), r.normal(0, w * .36, k), r.uniform(h * .38, h * .84, k)], -1)
        s = np.stack([r.uniform(1.2, 2.1, k)] * 3, -1) * [1, 1, .85]
    i = r.integers(0, k, n)
    d = r.normal(0, 1, (n, 3)); d /= np.linalg.norm(d, axis=1)[:, None]
    P = c[i] + d * s[i] * r.uniform(.82, 1.08, n)[:, None]
    leaves(P, d, r, .16, mb, 0)
    mb.tube([[0, 0, 0], [.15, 0, h * .35], [0, .1, h * .75]], [.28, .22, .12], 8, 1)
    for j in range(5):
        mb.tube([[.1, 0, h * .4], c[j]], [.12, .05], 6, 1)
    return mb


def hedge(L, h=2.6, w=1.6, seed=3):
    r = np.random.default_rng(seed)
    n = int(L * 900)
    mb = MB()
    s = r.uniform(-L / 2, L / 2, n)
    f = r.random(n) < .7
    P = np.where(f[:, None], np.stack([s, np.full(n, -w / 2) + r.normal(0, .05, n), r.uniform(0, h, n)], -1),
                 np.stack([s, r.uniform(-w / 2, w / 2, n), np.full(n, h) + r.normal(0, .05, n)], -1))
    N = np.where(f[:, None], [[0, -1., .3]], [[0, -.3, 1.]])
    leaves(P, N, r, .10, mb)
    mb.box([-L / 2, -w / 2 + .1, 0], [L / 2, w / 2, h - .08], .05, 0, .05)
    return mb


def house(w, d, h, floors, nwin, roof=1.6, seed=0):
    """0 plaster, 1 tiles, 2 dark window, 3 shutter, 4 stone trim. Front is -Y."""
    mb = MB()
    mb.box([-w / 2, 0, 0], [w / 2, d, h], .03, 0)
    e = .5
    P = np.array([[-w / 2 - e, -e, h], [w / 2 + e, -e, h], [w / 2 + e, d / 2, h + roof], [-w / 2 - e, d / 2, h + roof],
                  [w / 2 + e, d + e, h], [-w / 2 - e, d + e, h]])
    mb.add(P, quads=[[0, 1, 2, 3], [3, 2, 4, 5]], mat=1)
    mb.add(np.array([[-w / 2, 0, h], [-w / 2, d, h], [-w / 2, d / 2, h + roof], [w / 2, 0, h], [w / 2, d, h], [w / 2, d / 2, h + roof]]),
           tris=[[0, 1, 2], [3, 4, 5]], mat=0)
    n = int(w / .28)
    for k in range(n):                                                      # tile ridges seen from the front
        x = -w / 2 - e + (k + .5) * (w + 2 * e) / n
        mb.tube([[x, -e - .05, h + .03], [x, d / 2, h + roof + .03]], .08, 6, 1, (k * .618) % 1, cap=False)
    mb.box([-w / 2 - .3, -.3, h - .18], [w / 2 + .3, .0, h], .02, 4)
    fh = h / floors
    for f in range(floors):
        for k in range(nwin):
            x = -w / 2 + (k + .5) * w / nwin
            z = f * fh + fh * .32
            mb.box([x - .5, -.04, z], [x + .5, .02, z + 1.5], .01, 2)
            mb.box([x - .62, -.10, z - .12], [x + .62, .02, z], .01, 4)
            for sg in (-1, 1):
                mb.box([x + sg * .78 - .26, -.09, z], [x + sg * .78 + .26, -.03, z + 1.5], .01, 3)
    return mb


def hills():
    """Three ridges far behind; slot = ridge."""
    mb = MB()
    for i, (dist, hmax, sd) in enumerate([(2600, 95, 1), (4600, 330, 2), (7600, 620, 3)]):
        r = np.random.default_rng(sd)
        x = np.linspace(-dist * .75, dist * .75, 400)
        y = np.zeros(400)
        for o in range(1, 8):
            y += np.sin(x / dist * TAU * (.55 * 1.8 ** o) + r.uniform(0, TAU)) * .62 ** o
        y = (y - y.min()) / np.ptp(y)
        env = .35 + .65 * np.exp(-((x / dist + (.42 if i == 1 else -.30)) / .28) ** 2)
        z = hmax * y ** 1.2 * env + 12
        rows = [np.stack([x, np.full(400, dist - (1 - q) * dist * .22), z * q ** .8 - 2], -1) for q in np.linspace(0, 1, 8)]
        mb.grid(np.stack(rows, 1), i)
    return mb


# ---------------------------------------------------------------------------------------------- people
def person(seed, h=1.72, skirt=False, look_up=0.35, arm='down'):
    """Simple figure from lofted ellipses. Returns parts {name: (MB, pivot)}. Slots: 0 top, 1 bottom, 2 skin, 3 hair, 4 shoes, 5 bag."""
    r = np.random.default_rng(seed)
    k = h / 1.75

    def loft(sec, mat, n=14, off=(0, 0)):
        mb = MB()
        th = np.linspace(0, TAU, n, endpoint=False)[:, None]
        s = np.array(sec, float) * k                       # z, rx, ry, cx, cy
        P = np.stack([s[None, :, 3] + s[None, :, 1] * np.cos(th) + off[0], s[None, :, 4] + s[None, :, 2] * np.sin(th) + off[1],
                      np.broadcast_to(s[None, :, 0], (n, len(s)))], -1)
        mb.grid(P, mat, closed=True)
        return mb
    body = loft([(.86, .02, .02, 0, 0), (.87, .15, .105, 0, 0), (.96, .165, .12, 0, 0), (1.08, .145, .10, 0, 0),
                 (1.25, .175, .115, 0, -.01), (1.38, .19, .11, 0, 0), (1.45, .15, .085, 0, 0), (1.49, .06, .055, 0, 0),
                 (1.5, .01, .01, 0, 0)], 0)
    body.merge(loft([(1.46, .05, .05, 0, 0), (1.56, .05, .05, 0, -.01)], 2))
    c, s = math.cos(-look_up), math.sin(-look_up)

    def nod(P):
        q = P - np.array([0, 0, 1.54 * k])
        return np.stack([q[:, 0], c * q[:, 1] - s * q[:, 2], s * q[:, 1] + c * q[:, 2]], -1) + np.array([0, 0, 1.54 * k])
    body.merge(loft([(1.52, .02, .02, 0, 0), (1.54, .055, .07, 0, .01), (1.62, .073, .09, 0, 0), (1.70, .074, .092, 0, 0),
                     (1.76, .045, .055, 0, 0), (1.775, .005, .005, 0, 0)], 2), nod)
    body.merge(loft([(1.57, .06, .05, 0, -.055), (1.64, .083, .085, 0, -.022), (1.72, .083, .095, 0, -.012),
                     (1.78, .05, .06, 0, -.01), (1.795, .005, .005, 0, -.01)], 3), nod)
    if skirt:
        body.merge(loft([(.45, .24, .20, 0, 0), (.70, .20, .16, 0, 0), (.95, .15, .115, 0, 0)], 1))
    if r.random() < .5:
        q = MB()
        q.box([-.14 * k, -.27 * k, 1.02 * k], [.14 * k, -.09 * k, 1.42 * k], .05, 5)
        body.merge(q)
    parts = {'body': (body, (0, 0, 0))}
    for sg, nm in ((-1, 'L'), (1, 'R')):
        leg = loft([(.04, .045, .06, 0, 0), (.10, .05, .055, 0, 0), (.45, .062, .068, 0, 0), (.80, .085, .09, 0, 0),
                    (.93, .08, .09, 0, 0)], 2 if skirt else 1, 12, (sg * .085 * k, 0))
        leg.box([sg * .085 * k - .05, -.09, 0], [sg * .085 * k + .05, .16, .07], .02, 4)
        parts['leg' + nm] = (leg, (sg * .085 * k, 0, .90 * k))
        a = loft([(1.42, .02, .02, 0, 0), (1.41, .05, .05, 0, 0), (1.10, .042, .042, .03 * sg, 0), (.86, .033, .033, .035 * sg, .04)],
                 0, 10, (sg * .20 * k, 0))
        a.merge(loft([(.88, .03, .03, .035 * sg, .04), (.80, .035, .025, .035 * sg, .05), (.74, .01, .01, .035 * sg, .05)], 2, 8,
                     (sg * .20 * k, 0)))
        parts['arm' + nm] = (a, (sg * .20 * k, 0, 1.40 * k))
    return parts
