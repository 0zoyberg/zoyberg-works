"""The tower, built straight along +Z. Returns mesh builders and the column count."""
import math
import numpy as np
from meshlib import MB, TAU, polar, fillet, frame, bent, arch_bay
from dims import *

# material slots of the tower mesh
WALL, ARC, COL, GREY, IRON, DARK, WHITE, STEEL, RUBBER, WOOD, VAULT = range(11)
MATS = ['wall', 'arcade', 'column', 'grey', 'iron', 'dark', 'marble', 'steel', 'rubber', 'wood', 'vault']
rng = np.random.default_rng(5)


def capital(mb, M, z0, h, r0, r1, n=32, rows=15, tone=.5, mat=COL):
    """Corinthian-like capital: bell, two tiers of curling leaves, four corner volutes, abacus."""
    t = np.linspace(0, 1, rows)
    ph = np.linspace(0, TAU, n, endpoint=False)[:, None]
    bell = r0 + (r1 - r0) * t ** 2.0
    a = h * .20

    def leaf(tt, t0, t1):
        u = np.clip((tt - t0) / (t1 - t0), 0, 1)
        return np.where((tt > t0) & (tt < t1), .25 + .75 * u ** 2.5, 0) * (tt < t1)
    r = np.broadcast_to(bell[None], (n, rows)).copy()
    r += a * leaf(t, .02, .46)[None] * np.maximum(0, np.cos(4 * ph)) ** .7
    r += a * leaf(t, .30, .80)[None] * np.maximum(0, np.cos(4 * ph + math.pi)) ** .7
    r += a * 1.7 * leaf(t, .62, .97)[None] * np.maximum(0, np.cos(2 * ph + math.pi)) ** 3
    P = np.stack([r * np.sin(ph), r * np.cos(ph), np.broadcast_to(z0 + t * h * .84, r.shape)], -1)
    mb.grid(M(P), mat, tone, closed=True)
    w = r1 * 1.12
    mb.box([-w, -w, z0 + h * .84], [w, w, z0 + h], .02, mat, tone, M)


def column(mb, M, z0, zs, r, hcap, n=20, tone=.5, plinth=True, wcap=1.45):
    """Base, shaft with entasis, necking ring and capital, total height z0..zs."""
    if plinth:
        w = r * 1.42
        mb.box([-w, -w, z0], [w, w, z0 + r * .55], .018, COL, tone, M)
    zb = z0 + (r * .55 if plinth else 0)
    zc = zs - hcap
    b = [(r * 1.36, zb), (r * 1.42, zb + r * .13), (r * 1.36, zb + r * .30), (r * 1.13, zb + r * .36),
         (r * 1.10, zb + r * .48), (r * 1.22, zb + r * .56), (r * 1.22, zb + r * .68), (r * 1.06, zb + r * .76)]
    zz = np.linspace(zb + r * .85, zc - r * .35, 9)
    u = np.linspace(0, 1, 9)
    sh = [(r * (1 - .13 * k ** 1.6), q) for k, q in zip(u, zz)]
    rt = sh[-1][0]
    nk = [(rt * 1.02, zc - r * .24), (rt * 1.13, zc - r * .17), (rt * 1.13, zc - r * .07), (rt * 1.0, zc)]
    prof = np.array(b + sh + nk)
    th = np.linspace(0, TAU, n, endpoint=False)[:, None]
    P = np.stack([prof[None, :, 0] * np.sin(th), prof[None, :, 0] * np.cos(th),
                  np.broadcast_to(prof[None, :, 1], (n, len(prof)))], -1)
    mb.grid(M(P), COL, tone, closed=True)
    capital(mb, M, zc, hcap, rt * .98, rt * wcap, tone=min(tone, .55) * .9)


def cornice(mb, R, z0, h, rin, carve=240, amp=.02):
    """Moulded cornice, leaf-carved band, then the walkway floor back to rin."""
    p = [(0, 0), (.05, 0), (.05, .10), (.09, .15), (.09, .21), (.13, .26), (.19, .34), (.27, .43), (.29, .50),
         (.36, .54), (.36, .66), (.42, .72), (.45, .80), (.45, .93), (.41, 1.0)]
    q = fillet([(R + a, z0 + b * h) for a, b in p] + [(rin, z0 + h)], .012)
    band = np.zeros(len(q))
    zz = (q[:, 1] - z0) / h
    band[(zz > .24) & (zz < .47) & (q[:, 0] > R)] = 1
    mb.ring(q, carve * 4, ARC, mod=lambda th, j: amp * band[j] * (abs(np.sin(th * carve / 2)) - .5))
    # small dentils under the top slab
    for t in np.linspace(-math.pi, math.pi, carve, endpoint=False):
        mb.box([-.045, .27, z0 + .44 * h], [.045, .345, z0 + .535 * h], .008, ARC, .5, bent(t, R))


def railing(mb, R, z0, h, npost, rails, r=.022, knob=True, seg=180):
    for k in range(npost):
        t = TAU * (k + .5) / npost
        M = frame(t, R, z0)
        mb.box([-.022, -.022, 0], [.022, .022, h], .004, IRON, .5, M)
        if knob:
            mb.lathe([(.0, h), (.035, h + .02), (.045, h + .055), (.035, h + .09), (0, h + .11)], 8,
                     tuple(polar(t, R, 0)[:2]), IRON) if z0 == 0 else \
                mb.lathe([(.0, z0 + h), (.04, z0 + h + .02), (.05, z0 + h + .055), (.0, z0 + h + .11)], 8,
                         tuple(polar(t, R, 0)[:2]), IRON)
    for zr in rails:
        mb.ring([(R - r, z0 + zr - r), (R + r, z0 + zr - r), (R + r, z0 + zr + r), (R - r, z0 + zr + r),
                 (R - r, z0 + zr - r)], seg, IRON)


def wall_grid(mb, R, z0, z1, nz, holes=(), nt=360, mat=WALL):
    """Cylindrical wall with rectangular openings (theta centre, half width m, z0, z1), each with a deep reveal."""
    th = np.linspace(-math.pi, math.pi, nt + 1)
    zz = np.unique(np.concatenate([np.linspace(z0, z1, nz + 1)] + [[h[2], h[3]] for h in holes]))
    P = polar(th[:, None], R, zz[None, :])
    keep = np.ones((nt, len(zz) - 1), bool)
    tc, zc = (th[1:] + th[:-1]) / 2, (zz[1:] + zz[:-1]) / 2
    for t, hw, a, b in holes:
        i = np.where(abs(tc - t) * R < hw)[0]
        keep[np.ix_(i, np.where((zc > a) & (zc < b))[0])] = False
        t0, t1 = th[i[0]], th[i[-1] + 1]
        d = .55
        A = lambda tt, rr, z: polar(tt, rr, z)
        for q in ([A(t0, R, a), A(t0, R - d, a), A(t0, R - d, b), A(t0, R, b)],
                  [A(t1, R, a), A(t1, R - d, a), A(t1, R - d, b), A(t1, R, b)],
                  [A(t0, R, b), A(t0, R - d, b), A(t1, R - d, b), A(t1, R, b)],
                  [A(t0, R, a), A(t0, R - d, a), A(t1, R - d, a), A(t1, R, a)]):
            mb.add(np.array(q), quads=[[0, 1, 2, 3]], mat=WHITE)
        mb.add(np.array([A(t0, R - d, a), A(t1, R - d, a), A(t1, R - d, b), A(t0, R - d, b)]), quads=[[0, 1, 2, 3]],
               mat=DARK)
        M = bent(t, R)                                             # moulded frame and lintel
        w = (t1 - t0) * R / 2
        for lo, hi in (([-w - .14, -.02, a], [-w, .06, b]), ([w, -.02, a], [w + .14, .06, b]),
                       ([-w - .22, -.02, b], [w + .22, .10, b + .2])):
            mb.box(lo, hi, .015, WHITE, .5, M)
    uv = np.stack([np.broadcast_to(th[:, None] / TAU + .5, P.shape[:2]), (P[..., 2] + 2) / 58], -1)
    mb.grid(P, mat, .5, uv=uv, keep=keep)


def diamond(mb, t, zc, s=1.0):
    """Recessed lozenge with stepped frames and a rosette."""
    M0 = bent(t, R_WALL0)
    st = [(.92, .0), (.90, .07), (.80, .07), (.78, .03), (.66, .015), (.64, .05), (.55, .05), (.53, .0), (.43, -.02),
          (.41, .03), (.36, .03), (.34, -.02), (.0, -.02)]
    mats = [WHITE, WHITE, WHITE, GREY, WHITE, WHITE, WHITE, GREY, WHITE, WHITE, WHITE, GREY]
    c = np.array([[1, 0], [0, 1.05], [-1, 0], [0, -1.05]])
    seg = np.concatenate([np.linspace(c[k], c[(k + 1) % 4], 5)[:-1] for k in range(4)])
    for (a, da), (b, db), m in zip(st[:-1], st[1:], mats):
        P = np.stack([np.stack([seg[:, 0] * k * s, np.full(16, d), zc + seg[:, 1] * k * s], -1)
                      for k, d in ((a, da), (b, db))], 1)
        mb.grid(M0(P), m, .5, closed=True)
    ph = np.linspace(0, TAU, 32, endpoint=False)[:, None]
    rr = np.array([.0, .05, .07, .12, .17, .19])[None] * s
    dd = np.array([.08, .07, .03, .06, .05, -.02])[None]
    rad = rr * (1 + .22 * np.cos(8 * ph) * (rr > .1 * s))
    mb.grid(M0(np.stack([rad * np.cos(ph), np.broadcast_to(dd, rad.shape), zc + rad * np.sin(ph)], -1)), WHITE, .5,
            closed=True)


def build_tower():
    mb = MB()
    cols = {'ground': 0, 'galleries': 0, 'belfry': 0}
    # ------------------------------------------------ ground storey
    door = (TAU / 15 * -1, .85, 0.0, 3.3)
    slits = [(TAU / 15 * 1, .16, 5.6, 7.1), (TAU / 15 * -2, .16, 3.4, 4.9), (TAU / 15 * 3, .16, 3.0, 4.5)]
    wall_grid(mb, R_WALL0, -2, G_ENT + .02, 36, [door] + slits)
    mb.ring(fillet([(R_WALL0, -1.0), (R_WALL0 + .5, -1.0), (R_WALL0 + .5, -.55), (R_WALL0 + .38, -.42),
                    (R_WALL0 + .38, -.2), (R_WALL0 + .22, -.05), (R_WALL0, 0.0)], .02), 360, WALL)
    prof0 = [(0, 0), (.012, .05), (.05, .07), (.11, .07), (.13, .035), (.15, .035), (.17, .10), (.25, .10), (.28, .05),
             (.30, 0)]
    for k in range(15):
        t = TAU / 15 * k                                             # bay centres; columns sit between bays
        arch_bay(mb, bent(t, R_WALL0), math.pi * R_WALL0 / 15, G_A, G_SPR, G_ENT, -.02, .22, prof0, mat=ARC, back=False)
        diamond(mb, t, 8.62, .98)
        tone = rng.choice([.12, .22, .3, .75, .92], p=[.2, .25, .2, .15, .2])
        column(mb, frame(t + math.pi / 15, R_WALL0 + .12), -.45, G_SPR, .50, 1.02, 28, tone, wcap=1.32)
        cols['ground'] += 1
    cornice(mb, R_WALL0 + .22, G_ENT, Z_G - G_ENT, R_IN[0] - .02, 240)
    # ------------------------------------------------ six open galleries
    prof = [(0, 0), (.01, .035), (.035, .045), (.07, .045), (.085, .02), (.095, .02), (.105, .06), (.14, .06), (.155, 0)]
    holes = {0: [(.75, .5, .05, 2.3)], 1: [(.30, .42, .4, 2.0)], 3: [(-.95, .45, .05, 2.3)], 5: [(.12, .55, .05, 3.0),
             (-.9, .5, .05, 2.6)]}
    for g in range(NG):
        z, R, Ri = Z_F[g], R_COL[g], R_IN[g]
        wall_grid(mb, Ri, z - .02, z + GH, 14, [(a, b, z + c, z + d) for a, b, c, d in holes.get(g, [])])
        hw = math.pi * R / 30
        for k in range(30):
            t = TAU / 30 * k
            arch_bay(mb, bent(t, R), hw, ARC_A, z + SPR, z + Z_ENT, -.24, .24, prof, mat=ARC, na=12, sofmat=VAULT)
            tc = t + math.pi / 30
            tone = float(np.clip(rng.choice([.1, .2, .3, .5, .68, .85], p=[.18, .22, .2, .16, .14, .10])
                                 + rng.normal(0, .03), 0, 1))
            column(mb, frame(tc, R), z, z + SPR - .20, .165, .50, 20, tone, wcap=1.62)
            cols['galleries'] += 1
            # impost block that runs back to the inner wall, clearly visible on the real tower
            mb.box([-.20, Ri - R - .05, z + SPR - .20], [.20, .30, z + SPR + .005], .02, WHITE, rng.uniform(.3, .6),
                   frame(tc, R))
        mb.ring([(Ri - .02, z + Z_ENT - .02), (R + .02, z + Z_ENT - .02)], 180, VAULT)      # ceiling
        rin = R_IN[g + 1] - .02 if g < NG - 1 else 0.6
        cornice(mb, R + .24, z + Z_ENT, GH - Z_ENT, rin, 240)
    railing(mb, R_IN[5] + .95, Z_F[5], 1.05, 60, [.1, 1.05], .015, False)       # visitors' rail in gallery 6
    # ------------------------------------------------ belfry
    hw = math.pi * RB / 12
    pb = [(0, 0), (.02, .03), (.26, .03), (.28, .07), (.34, .07), (.36, 0)]
    for k in range(12):
        t = TAU / 12 * k
        M = bent(t, RB)
        low = k % 2 == 0
        a, zs = (.72, B0 + 2.55) if low else (.62, B0 + 4.55)
        arch_bay(mb, M, hw, a, zs, B_ENT, RB_IN - RB, 0, pb, z0=B0, mat=WALL, mat_v=GREY if False else WALL, nleg=8)
        # striped voussoirs as real wedges
        nv = 15
        for i in range(nv):
            p0, p1 = math.pi * i / nv, math.pi * (i + 1) / nv
            pts = [(rr * math.cos(p), zs + rr * math.sin(p)) for rr, p in
                   ((a + .01, p0), (a + .36, p0), (a + .36, p1), (a + .01, p1))]
            f = np.array([[s, .045, q] for s, q in pts] + [[s, -.02, q] for s, q in pts])
            mb.add(M(f), quads=[[0, 1, 2, 3], [0, 4, 5, 1], [1, 5, 6, 2], [2, 6, 7, 3], [3, 7, 4, 0]],
                   mat=GREY if i % 2 else WHITE, tone=rng.uniform(.35, .65))
        arch_bay(mb, bent(t, RB_COL - .02), math.pi * RB_COL / 12, B_A, B_SPR, B_ENT, -.3, .18,
                 [(0, 0), (.015, .05), (.06, .06), (.12, .06), (.14, .03), (.17, .09), (.25, .09), (.28, 0)], mat=ARC)
        tone = rng.choice([.12, .22, .3, .5, .85])
        column(mb, frame(t + math.pi / 12, RB_COL + .02), B0, B_SPR, .20, .62, 24, tone, wcap=1.5)
        cols['belfry'] += 1
    nb = 60                                                                   # corbel table of tiny arches
    for k in range(nb):
        t = TAU / nb * k
        hwb = math.pi * (RB_COL + .2) / nb
        arch_bay(mb, bent(t, RB_COL + .2), hwb, .20, B_ENT + .36, B_ENT + .66, -.12, .22,
                 [(0, 0), (.01, .02), (.04, .02), (.05, 0)], mat=ARC, na=6, nb=1, back=False)
        mb.box([-.055, -.05, B_ENT + .12], [.055, .22, B_ENT + .365], .02, ARC, .5, frame(t + math.pi / nb, RB_COL + .2))
    mb.ring(fillet([(RB_COL - .2, B_ENT), (RB_COL + .16, B_ENT), (RB_COL + .16, B_ENT + .66)], .01), 360, ARC)
    cornice(mb, RB_COL + .42, B_ENT + .66, H - B_ENT - .66, 3.1, 180)
    mb.ring([(3.1, H), (3.1, H - .5), (RB_IN + .02, H - .7), (RB_IN, B_ENT)], 180, WHITE)     # open eye in the roof
    railing(mb, R_COL[5] + .48, B0, 1.25, 36, [.12, .5, .88, 1.25], .02)
    railing(mb, RB_COL + .72, H, 1.15, 28, [.4, .78, 1.15], .02)
    # flag pole
    fx, fy = polar(0.35, RB_COL + .55, 0)[:2]
    mb.tube([[fx, fy, H - .1], [fx, fy, H + 1.7], [fx, fy, H + 3.6]], [.05, .045, .03], 10, IRON)
    pole = (fx, fy, H + 3.5)
    # ------------------------------------------------ strap and ring
    Rs = R_COL[5] + .24 + .45 + .09
    mb.ring(fillet([(Rs - .015, STRAP_Z - .40), (Rs + .03, STRAP_Z - .40), (Rs + .03, STRAP_Z + .40),
                    (Rs - .015, STRAP_Z + .40), (Rs - .015, STRAP_Z - .40)], .008), 360, STEEL)
    for zz in (-.33, .33):
        mb.ring(fillet([(Rs + .02, STRAP_Z + zz - .05), (Rs + .055, STRAP_Z + zz - .05), (Rs + .055, STRAP_Z + zz + .05),
                        (Rs + .02, STRAP_Z + zz + .05)], .008), 360, STEEL)
    for k in range(40):                                                       # rubber pads between steel and marble
        mb.box([-.42, -.62, STRAP_Z - .52], [.42, -.015, STRAP_Z + .52], .03, RUBBER, .5, bent(TAU / 40 * k, Rs))
    for k in range(20):                                                       # joint plates with bolts
        M = bent(TAU / 20 * (k + .5), Rs)
        mb.box([-.16, .02, STRAP_Z - .36], [.16, .06, STRAP_Z + .36], .01, STEEL, .3, M)
    L = frame(-math.pi / 2, Rs)                                               # lug on the left (-X) side
    mb.box([-.75, .0, STRAP_Z - .42], [.75, .09, STRAP_Z + .42], .02, STEEL, .3, L)
    for s in (-.20, .20):
        mb.box([s - .05, .05, STRAP_Z - .30], [s + .05, .62, STRAP_Z + .34], .02, STEEL, .3, L)
    mb.tube(L(np.array([[-.34, .42, STRAP_Z + .1], [.34, .42, STRAP_Z + .1]])), .09, 12, IRON)
    # iron ring: hangs on the pin, turned a little so the camera sees it as an ellipse
    d = np.array([-.72, 0, .69]); d /= np.linalg.norm(d)
    side = np.array([.80, .60, 0]); side -= d * side.dot(d); side /= np.linalg.norm(side)
    pin = np.array([-(Rs + .42), 0, STRAP_Z + .1])
    rr = .85
    c = pin + d * (rr - .02)
    a = np.linspace(0, TAU, 49)
    pts = c + rr * (np.cos(a)[:, None] * d + np.sin(a)[:, None] * side)
    mb.tube(pts, .115, 12, IRON, cap=False)
    ring_pt = c + d * (rr - .115)                                             # inner far side: where the hook pulls
    return mb, cols, tuple(ring_pt), pole


BELLS = []      # (theta, z of the top, height, mouth radius), 7 in the openings that face the camera


def build_bells():
    out = []
    a = math.pi / 6
    # low arches (even bays) carry one big bell, tall arches carry two, one above the other
    spec = [(0, B0 + 2.72, 1.45, .66), (2 * a, B0 + 2.62, 1.30, .60), (-2 * a, B0 + 2.62, 1.25, .58),
            (a, B0 + 4.55, .85, .40), (a, B0 + 2.75, 1.05, .48), (-a, B0 + 4.55, .80, .38), (-a, B0 + 2.75, 1.0, .46)]
    for t, zt, h, r in spec:
        mb = MB()
        p = [(0, 0), (.30, -.01), (.44, -.05), (.52, -.14), (.55, -.30), (.60, -.50), (.70, -.72), (.86, -.88), (1.0, -.97),
             (1.0, -1.0), (.93, -.99), (.80, -.88), (.64, -.70), (.52, -.45), (.46, -.2), (0, -.12)]
        prof = [(q * r, z * h) for q, z in p]
        mb.lathe(prof, 40, mat=0)
        for zc, w in ((-.2, .555), (-.66, .675), (-.80, .80)):               # raised bands
            mb.lathe([(w * r, (zc - .02) * h), (w * r + .02, (zc - .01) * h), (w * r + .02, (zc + .01) * h),
                      (w * r - .005, (zc + .02) * h)], 40)
        mb.box([-.10, -.06, -.02], [.10, .06, .2], .02, 0)                   # crown
        mb.tube([[0, 0, -.2 * h], [0, 0, -.9 * h]], .025, 8, 1)              # clapper
        mb.lathe([(0, -1.04 * h), (.06, -1.0 * h), (.075, -.95 * h), (.05, -.88 * h), (0, -.86 * h)], 12, mat=1)
        beam = MB()
        L = .80
        beam.box([-L, -.10, .14], [L, .10, .36], .02, 0)
        beam.box([-.14, -.12, .10], [.14, .12, .42], .02, 1)
        out.append(dict(theta=t, z=zt, h=h, r=r, r_ring=(RB + RB_IN) / 2, bell=mb, beam=beam))
    return out
