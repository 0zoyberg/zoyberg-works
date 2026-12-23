"""Yellow all-terrain crane: carrier, slewed upper structure, telescopic boom, lattice jib, hook block."""
import math
import numpy as np
from meshlib import MB, TAU, fillet

YEL, STEEL, TYRE, GLASS, DARK, RED, WHITE = range(7)
MATS = ['crane_yellow', 'steel', 'tyre', 'glass', 'dark_metal', 'red', 'white_paint']
TIP = np.array([-30., 0., 72.])
BASE = np.array([-48.0, 29.0, 0.])
AZ = np.array([TIP[0] - BASE[0], TIP[1] - BASE[1]]); AZ /= np.linalg.norm(AZ)
f = (12.6 - BASE[1]) / AZ[1]
HEAD = np.array([BASE[0] + AZ[0] * f, 12.6, 62.5])         # boom head stays 12.6 m behind the swing plane
FOOT = np.array([BASE[0] - AZ[0] * 1.6, BASE[1] - AZ[1] * 1.6, 3.35])
SIDE = np.array([-AZ[1], AZ[0], 0.])                        # horizontal, across the boom


def beam_frame(a, b):
    d = b - a
    L = np.linalg.norm(d)
    d = d / L
    up = np.cross(SIDE, d)
    if up[2] < 0:
        up = -up

    def M(P):
        P = np.asarray(P, float)
        return a + P[..., :1] * SIDE + P[..., 1:2] * d + P[..., 2:3] * up        # local: x across, y along, z up
    return M, L


def carrier():
    mb = MB()
    ca, sa = math.cos(math.radians(-24)), math.sin(math.radians(-24))      # carrier turned a little towards the camera

    def M(P):
        P = np.asarray(P, float)
        return np.stack([BASE[0] + ca * P[..., 0] - sa * P[..., 1], BASE[1] + sa * P[..., 0] + ca * P[..., 1], P[..., 2]], -1)
    mb.box([-7.2, -1.2, .95], [7.2, 1.2, 1.55], .04, YEL, .5, M)
    mb.box([-7.0, -1.45, 1.5], [3.6, 1.45, 1.78], .03, YEL, .5, M)
    mb.box([-6.9, -1.48, 1.02], [3.4, -1.40, 1.45], .02, DARK, .5, M)
    for x in np.arange(-6.6, 3.4, 1.0):                      # side lockers
        mb.box([x + .05, -1.52, 1.56], [x + .92, -1.44, 1.76], .01, YEL, .4, M)
    mb.box([4.0, -1.42, .85], [7.4, 1.42, 1.5], .08, YEL, .5, M)                       # driver's cab
    mb.box([4.35, -1.38, 1.45], [7.25, 1.38, 2.95], .16, YEL, .5, M)
    mb.box([4.9, -1.41, 1.95], [6.05, -1.35, 2.75], .03, GLASS, .5, M)
    mb.box([6.15, -1.41, 1.95], [7.0, -1.35, 2.75], .03, GLASS, .5, M)
    mb.box([7.2, -1.2, 1.95], [7.29, 1.2, 2.8], .03, GLASS, .5, M)
    mb.box([7.35, -1.3, .75], [7.55, 1.3, 1.15], .04, DARK, .5, M)
    for x in (-5.9, -4.3, -1.4, .2, 3.0, 5.0):               # wheels, just lifted off the lawn
        for sg in (-1, 1):
            q = MB()
            q.lathe(fillet([(.0, -.06), (.28, -.06), (.36, -.13), (.60, -.16), (.68, -.10), (.68, .10), (.60, .16), (.0, .16)], .02), 32,
                    mat=TYRE)
            q.lathe([(.0, -.10), (.13, -.12), (.14, -.05), (.34, -.03), (.37, -.135)], 24, mat=STEEL)
            Mw = lambda P, x=x, sg=sg: M(np.stack([x + P[:, 0], sg * (1.32 - P[:, 2]), .78 + P[:, 1]], -1))
            mb.merge(q, Mw)
    for x in (-6.7, 2.2):                                    # outriggers with jacks and pads
        mb.box([x - .22, -4.1, 1.0], [x + .22, 4.1, 1.38], .02, YEL, .5, M)
        for y in (-4.0, 4.0):
            mb.box([x - .24, y - .24, .85], [x + .24, y + .24, 1.62], .03, YEL, .5, M)
            mb.tube(M(np.array([[x, y, .9], [x, y, .16]])), .09, 14, STEEL)
            mb.lathe([(0, .20), (.18, .20), (.34, .12), (.34, .08), (0, .08)], 20, tuple(M(np.array([x, y, 0]))[:2]), STEEL)
            mb.box([x - .75, y - .75, .0], [x + .75, y + .75, .10], .015, DARK, .5, M)
            for i in range(4):
                mb.box([x - .22 - .002, (y - .55 if y > 0 else y + .1) + i * .12, 1.0], [x + .22 + .002, (y - .55 if y > 0 else y + .1) + i * .12 + .06, 1.385],
                       .002, RED if i % 2 else WHITE, .5, M)
    for x in (-5.9, -4.3, -1.4, .2, 3.0, 5.0):               # mudguards
        for sg in (-1, 1):
            a = np.linspace(.35, math.pi - .35, 9)
            P = np.stack([np.stack([x + .80 * np.cos(a), np.full(9, sg * y), .78 + .80 * np.sin(a)], -1) for y in (1.12, 1.50, 1.52, 1.52)], 1)
            P[:, 3, 2] -= .08
            mb.grid(M(P), DARK)
    for x in np.linspace(-6.9, 3.4, 9):                       # deck railing
        mb.tube(M(np.array([[x, -1.42, 1.78], [x, -1.42, 2.55]])), .018, 6, STEEL)
    for z in (2.15, 2.55):
        mb.tube(M(np.array([[-6.9, -1.42, z], [3.4, -1.42, z]])), .018, 6, STEEL)
    for i in range(5):                                        # ladder
        mb.box([3.55, -1.55, .7 + i * .22], [3.95, -1.47, .73 + i * .22], .005, STEEL, .5, M)
    mb.box([-4.6, -.9, 1.78], [-2.9, .9, 2.0], .03, DARK, .5, M)
    mb.box([2.6, -1.2, 1.78], [3.7, 1.2, 2.75], .06, DARK, .5, M)                      # engine cover and exhaust
    mb.tube(M(np.array([[3.75, 1.0, 1.8], [3.75, 1.0, 3.3]])), .07, 10, STEEL)
    for sg in (-1, 1):                                        # mirrors, lamps
        mb.box([7.35, sg * 1.62 - .05, 2.1], [7.45, sg * 1.62 + .12, 2.6], .02, DARK, .5, M)
        mb.box([7.52, sg * 1.0 - .16, .85], [7.58, sg * 1.0 + .16, 1.05], .01, WHITE, .5, M)
    mb.lathe([(0, 2.95), (.09, 2.95), (.09, 3.08), (.05, 3.14), (0, 3.15)], 12, tuple(M(np.array([5.2, -.8, 0]))[:2]), RED)
    # slewed upper structure
    c, s = AZ
    U = lambda P: np.stack([BASE[0] + c * P[..., 1] - s * P[..., 0], BASE[1] + s * P[..., 1] + c * P[..., 0], P[..., 2]], -1)
    mb.lathe([(0, 1.7), (1.15, 1.7), (1.15, 2.05), (0, 2.05)], 40, (BASE[0], BASE[1]), DARK)
    mb.box([-1.25, -4.0, 2.05], [1.25, 1.8, 2.45], .04, YEL, .5, U)
    mb.box([-1.3, -2.6, 2.45], [-.75, .6, 3.6], .05, YEL, .5, U)
    mb.box([.75, -2.6, 2.45], [1.3, .6, 3.6], .05, YEL, .5, U)
    mb.box([-1.4, -5.6, 1.95], [1.4, -4.0, 3.9], .05, DARK, .6, U)                                # counterweight slabs
    for z in (2.35, 2.75, 3.15, 3.55):
        mb.box([-1.42, -5.63, z - .015], [1.42, -3.98, z + .015], .004, STEEL, .5, U)
    for i in range(8):                                        # warning stripes on the counterweight
        mb.box([-1.42 + i * .355, -5.66, 1.97], [-1.42 + (i + 1) * .355, -5.62, 2.2], .004, RED if i % 2 else WHITE, .5, U)
    mb.box([1.4, -.4, 2.1], [2.35, 1.5, 3.85], .10, YEL, .5, U)                                   # operator's cab
    mb.box([1.5, 1.45, 2.5], [2.25, 1.53, 3.7], .02, GLASS, .5, U)
    mb.box([2.3, -.2, 2.7], [2.38, 1.3, 3.7], .02, GLASS, .5, U)
    q = MB()
    q.lathe(fillet([(0, -.55), (.55, -.55), (.55, -.48), (.38, -.46), (.38, .46), (.55, .48), (.55, .55), (0, .55)], .01), 28, mat=STEEL)
    mb.merge(q, lambda P: U(np.stack([P[:, 2], P[:, 0] - 3.1, P[:, 1] + 3.0], -1)))
    M, L = beam_frame(FOOT, HEAD)
    a, b = U(np.array([0, .9, 2.4])), M(np.array([0, 9.0, -.75]))                                 # luffing cylinder
    m = a + (b - a) * .62
    mb.tube([a, m], .23, 18, YEL); mb.tube([m, b], .14, 18, STEEL)
    return mb


def boom():
    mb = MB()
    M, L = beam_frame(FOOT, HEAD)
    n = 5
    for i in range(n):
        w, h = 1.50 - .17 * i, 1.75 - .19 * i
        y0 = -.8 if i == 0 else L * (i / n) - 1.0
        y1 = L * ((i + 1) / n)
        c = .22
        sec = np.array([(-w / 2, h * .5), (w / 2, h * .5), (w / 2, -.1 * h), (w * .36, -.36 * h), (w * .18, -.5 * h),
                        (-w * .18, -.5 * h), (-w * .36, -.36 * h), (-w / 2, -.1 * h)])
        P = np.stack([np.stack([sec[:, 0], np.full(8, y), sec[:, 1]], -1) for y in np.linspace(y0, y1, 12)], 1)
        mb.grid(M(P), YEL, .5, closed=True)
        for e in (y1 - .30, y1):                             # collar at the end of each section
            P = np.stack([np.stack([sec[:, 0] * k, np.full(8, e + d), sec[:, 1] * k], -1) for k, d in ((1, -.16), (1.07, -.14), (1.07, 0), (1, .02))], 1)
            mb.grid(M(P), YEL if e == y1 else DARK, .35, closed=True)
    mb.box([-.52, L - .5, -.75], [.52, L + .55, .55], .05, YEL, .5, M)     # boom head
    for x in (-.3, 0, .3):
        q = MB()
        q.lathe(fillet([(0, -.05), (.40, -.05), (.36, 0), (.40, .05), (0, .05)], .01), 28, mat=DARK)
        mb.merge(q, lambda P, x=x: M(np.stack([P[:, 2] + x, P[:, 0] + L + .35, P[:, 1] + .55], -1)))
    # hoist rope along the back of the boom
    mb.tube(M(np.array([[0, -1.8, 1.0], [0, L * .5, 1.02], [0, L + .3, .97]])), .03, 6, STEEL)
    return mb


def jib():
    """Lattice jib from the boom head to TIP, plus tip sheave."""
    mb = MB()
    tip = TIP + np.array([0, 0, .42])
    M, L = beam_frame(HEAD, tip)
    w = lambda y: .50 - .20 * y / L
    n = 11
    ys = np.linspace(.5, L - .3, n + 1)
    C = lambda sx, sz, y: np.array([sx * w(y), y, sz * w(y)])
    for sx in (-1, 1):
        for sz in (-1, 1):
            mb.tube(M(np.array([C(sx, sz, y) for y in ys])), .065, 8, YEL)
    for i in range(n):
        a, b = ys[i], ys[i + 1]
        for s1, s2 in (((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))):
            p, q = (s1, s2) if i % 2 else (s2, s1)
            mb.tube(M(np.array([C(*p, a), C(*q, b)])), .033, 6, YEL)
            mb.tube(M(np.array([C(*s1, b), C(*s2, b)])), .028, 6, YEL)
    mb.box([-.55, -.3, -.55], [.55, .6, .55], .04, YEL, .5, M)
    for s in (-1, 1):                                        # cheek plates at the tip
        mb.box([s * .30 - .03, L - .7, -.42], [s * .30 + .03, L + .30, .42], .01, YEL, .5, M)
    q = MB()
    q.lathe(fillet([(0, -.09), (.42, -.09), (.36, 0), (.42, .09), (0, .09)], .012), 32, mat=DARK)
    mb.merge(q, lambda P: np.stack([P[:, 0], P[:, 2], P[:, 1]], -1) + tip)      # sheave turns in the swing plane
    # A-frame and pendant lines
    apex = M(np.array([0, .4, 2.6]))
    for s in (-.4, .4):
        mb.tube([M(np.array([s, .1, .4])), apex], .06, 8, YEL)
        mb.tube([apex, M(np.array([s * .6, L - .5, .3]))], .022, 6, STEEL)
    Mb, Lb = beam_frame(FOOT, HEAD)
    mb.tube([apex, Mb(np.array([0, Lb * .55, .9]))], .025, 6, STEEL)
    mb.box([-.08, -.08, 0], [.08, .08, .3], .02, RED, .5, lambda P: P + tip + np.array([0, .2, .42]))      # warning lamp
    return mb


HK = 1.35                                              # overall hook scale, big enough to read in the wide shot
BLOCK_TOP = 3.05 * HK


def hook():
    """Origin = bearing point in the throat, +Z along the cable. Opening on the -X side."""
    mb = MB()
    pts, rad = [], []
    for z in (1.62, 1.3, 1.05):
        pts.append((0, z)); rad.append(.095)
    pts += [(.10, .93), (.28, .80), (.42, .62)]; rad += [.10, .115, .125]
    for a in np.radians(np.linspace(5, -165, 14)):
        pts.append((.47 * math.cos(a), .33 + .47 * math.sin(a))); rad.append(.13 + .035 * math.sin(-a) if a < 0 else .13)
    pts += [(-.50, .36), (-.53, .52), (-.58, .68)]; rad += [.10, .075, .03]
    mb.tube([[x, 0, z] for x, z in pts], rad, 16, DARK)
    mb.lathe(fillet([(0, 1.45), (.20, 1.45), (.22, 1.52), (.22, 1.68), (.0, 1.68)], .012), 24, mat=STEEL)
    mb.box([-.34, -.24, 1.62], [.34, .24, 1.86], .04, DARK)
    for s in (-1, 1):                                        # cheek plates with warning stripes
        y = s * .23
        mb.box([-.46, y - .035, 1.74], [.46, y + .035, 2.86], .12, YEL)
        for i in range(4):
            x0 = -.40 + i * .22
            P = np.array([[x0, y + s * .038, 1.84], [x0 + .11, y + s * .038, 1.84], [x0 + .11 + .0, y + s * .038, 2.12], [x0 - .0, y + s * .038, 2.12]])
            P[2:, 0] += .10
            P[:, 0] = np.clip(P[:, 0], -.44, .44)
            mb.add(P, quads=[[0, 1, 2, 3]], mat=DARK)
        mb.lathe([(0, 0), (.09, 0), (.09, .05), (0, .05)], 16, mat=STEEL) if False else None
    q = MB()
    q.lathe(fillet([(0, -.12), (.40, -.12), (.34, 0), (.40, .12), (0, .12)], .012), 32, mat=STEEL)
    mb.merge(q, lambda P: np.stack([P[:, 0], P[:, 2], P[:, 1] + 2.36], -1))
    mb.tube([[0, -.32, 2.36], [0, .32, 2.36]], .08, 14, STEEL)
    mb.tube([[0, 0, 2.70], [0, 0, 2.90], [0, 0, BLOCK_TOP / HK]], [.11, .09, .055], 12, STEEL)                 # cable socket
    big = MB(); big.merge(mb, lambda P: P * HK)
    return big
