"""One folded slice of cooked ham. A small cloth simulation moves the middle sheet, the visible slice (two layers and a fold) rides on it.
Claws hook it, it stretches round the tips, slides over the plate rim, sags over the shelf edge. Before frame 164 it lies still."""
import bpy, math, os, struct
import numpy as np
from mathutils import Vector
import setup, motion, layout as L

N_ = np.array([0.80, 0.60]); T_ = np.array([-0.60, 0.80])             # N points at the second wrong pat: the straight fold is on that side, so the paw misses it
C0 = np.array(L.HAM_C); THICK = 0.0017; LIFT = 0.0055                   # one layer, and how high the upper layer lies over the lower one
A0, A1, B1, H = -0.047, 0.031, 0.048, 0.003
START, STOP, SUB = 163, 226, 12
SIDE, FOLD, S_LEN = 0.0455, 0.076, 0.1525                                # half width; where the slice folds; its unfolded length

def edge_ground(x, y):
    """top of plate and shelf with the rounded front edge; -1 beyond it"""
    r = np.hypot(x - L.PLATE_C[0], y - L.PLATE_C[1]); t = np.clip((r - .048) / (L.PLATE_R - .048), 0, 1); t = t * t * (3 - 2 * t)
    g = np.where(r < L.PLATE_R, L.PLATE_IN + (L.PLATE_RIM - L.PLATE_IN) * t, np.maximum(0, L.PLATE_RIM * (1 - (r - L.PLATE_R) / .004)))
    e = np.clip(y - .456, 0, .004); g = np.where(y > .456, -(.004 - np.sqrt(np.maximum(.004 ** 2 - e ** 2, 0))), g)
    return np.where(y > .4600, -1.0, g)

def tips(f):
    """claw tips and toe pads at frame f"""
    import paw
    T = paw.bone_world(f); th = -.12 + paw.CLAW_L / paw.CLAW_R; tip, pad = [], []
    for n, (a, b) in motion.TOES.items():
        bs, fw, c = paw.claw_frame(n); tip.append(T["claw_" + n] @ Vector((c + (fw * math.sin(th) + np.array([0, 0, 1]) * math.cos(th)) * paw.CLAW_R).tolist())); pad.append(T["toe_" + n] @ Vector((b.x, b.y - .0015, motion.SOLE)))
    return np.array(tip), np.array(pad)

def simulate():
    a = np.arange(A0, A1 + H / 2, H); b = np.arange(-B1, B1 + H / 2, H); na, nb = len(a), len(b); AA, BB = np.meshgrid(a, b, indexing="ij")
    xy = C0 + AA[..., None] * N_ + BB[..., None] * T_; X = np.concatenate([xy, (edge_ground(xy[..., 0], xy[..., 1]) + .0006 + THICK / 2)[..., None]], -1)
    rest = X.copy(); V = np.zeros_like(X); dt = 1 / setup.FPS / SUB; out = {START: X.copy()}
    links = []
    for (di, dj), k in (((1, 0), .9), ((0, 1), .9), ((1, 1), .5), ((1, -1), .5), ((3, 0), .34), ((0, 3), .34), ((6, 0), .20), ((0, 6), .20)):
        i0 = slice(0, na - di); i1 = slice(di, na); j0, j1 = (slice(0, nb - dj), slice(dj, nb)) if dj >= 0 else (slice(-dj, nb), slice(0, nb + dj))
        links.append(((i0, j0), (i1, j1), np.linalg.norm(rest[i1, j1] - rest[i0, j0], axis=-1), k))
    tip0, _ = tips(170); q = tip0[:, :2] - C0; ha, hb = q @ N_, q @ T_                  # where the claws go in, in the slice's own coordinates
    wh = np.stack([np.exp(-((AA - p) ** 2 + (BB - r) ** 2) / (2 * .0032 ** 2)) for p, r in zip(ha, hb)]); wh /= wh.max(axis=(1, 2), keepdims=True)
    foot = np.exp(-((AA - 0) ** 2 + BB ** 2) / (2 * .010 ** 2)); prev_t = tips(START)[0]
    for f in range(START + 1, STOP + 1):
        for s in range(SUB):
            g = f - 1 + (s + 1) / SUB; hold = np.clip((g - 166) / 4, 0, 1); c = np.array(setup.ham(g)); tp, _ = tips(g) if s % 3 == 0 else (tp, None)
            Y = X.copy(); V[..., 2] -= 9.81 * dt; V *= .982; X = X + V * dt
            for it in range(14):
                for (p0, p1, L0, k) in links:
                    d = X[p1] - X[p0]; l = np.linalg.norm(d, axis=-1); e = (.5 * k * (l - L0) / np.maximum(l, 1e-9))[..., None] * d; X[p0] += e * .55; X[p1] -= e * .55
                if hold > 0:
                    free = np.clip((g - 203) / 8, 0, 1)                                   # once off the shelf it hangs from the claws
                    k = (foot * hold * (.55 - .50 * free))[..., None]; X[..., :2] += k * (rest[..., :2] + c[:2] - X[..., :2])
                    for w, t in zip(wh, tp):
                        m = w[..., None]; cur = (X * m).sum((0, 1)) / m.sum(); X += m * hold * .8 * (np.array([t[0], t[1], t[2] - .0030]) - cur)
                    P = setup.paw(g); r2 = (X[..., 0] - P.x) ** 2 + (X[..., 1] - P.y) ** 2; top = P.z + motion.SOLE - LIFT - THICK / 2 + .0008; m = (r2 < .013 ** 2) & (g < 205)
                    X[..., 2] = np.where(m, np.minimum(X[..., 2], np.maximum(top, edge_ground(X[..., 0], X[..., 1]) + THICK / 2 + .0004)), X[..., 2])
                gz = edge_ground(X[..., 0], X[..., 1]) + THICK / 2 + .0006; hit = X[..., 2] < gz; X[..., 2] = np.where(hit, gz, X[..., 2])
                fr = (hit * .10)[..., None]; X[..., :2] = X[..., :2] * (1 - fr) + Y[..., :2] * fr
                face = (X[..., 1] > .4) & (X[..., 1] < .4622) & (X[..., 2] < -.0025); X[..., 1] = np.where(face & (X[..., 1] >= .4585), .4622, X[..., 1])
            V = (X - Y) / dt; sp = np.linalg.norm(V, axis=-1, keepdims=True); V *= np.minimum(1, 1.6 / np.maximum(sp, 1e-9))
        out[f] = X.copy()
    return a, b, out, (ha, hb)

NS, NB = 150, 84
def slice_param():
    """vertices of one layer: distance along the slice, position across it"""
    s = np.linspace(0, 1, NS); s = S_LEN * (s + .06 * np.sin(2 * np.pi * s) / (2 * np.pi)); v = np.linspace(-1, 1, NB); SS, VV = np.meshgrid(s, v, indexing="ij")
    u = np.abs(2 * SS / S_LEN - 1); w = SIDE * (1 - np.clip(u, 0, .9995) ** 2.7) ** (1 / 2.4); wob = 1 + .030 * np.sin(SS * 130 + 1) + .016 * np.sin(SS * 390 + 2) + .008 * np.sin(SS * 1100)
    B = w * VV * wob; return SS, VV, B
def shape():
    """rest shape in slice coordinates: a, b, height of the mid line, and its slope for the thickness"""
    SS, VV, B = slice_param(); R = LIFT / 2; arc = np.pi * R; low = SS < FOLD; bend = (SS >= FOLD) & (SS < FOLD + arc); th = (SS - FOLD) / R
    a = np.where(low, A0 + .002 + SS, np.where(bend, A0 + .002 + FOLD + R * np.sin(th), A0 + .002 + FOLD - (SS - FOLD - arc)))
    h = np.where(low, 0, np.where(bend, R - R * np.cos(th), 2 * R)); up = np.clip((SS - FOLD - arc) / .012, 0, 1)
    h = h + up * (.0008 * np.sin(B * 125 + 1.1) * np.cos(a * 60) + .0006 * np.sin(a * 210 + B * 90))                                  # the upper layer never lies flat
    free = np.clip((SS - (S_LEN - .016)) / .016, 0, 1) ** 1.5; h = h + free * (.0012 * np.sin(B * 170) - .0036)                        # its edge falls onto the lower one
    side = np.clip((np.abs(VV) - .80) / .2, 0, 1) ** 2; h = h - up * side * .0019 + (1 - up) * low * side * .0009 * (1 + np.sin(SS * 130))
    front = low * np.clip((.012 - SS) / .012, 0, 1) ** 2; h = h + front * .0012 * (1 + np.sin(B * 140))
    return SS, VV, a, B, h

def surface(sim, f, S):
    """both faces of the slice at frame f"""
    a, b, out, (ha, hb) = sim; X = out[min(max(f, START), STOP)]; SS, VV, sa, sb, sh = S
    fa = np.clip((sa - a[0]) / H, 0, len(a) - 1.001); fb = np.clip((sb - b[0]) / H, 0, len(b) - 1.001); i, j = fa.astype(int), fb.astype(int); u, v = (fa - i)[..., None], (fb - j)[..., None]
    sm = lambda G: G[i, j] * (1 - u) * (1 - v) + G[i + 1, j] * u * (1 - v) + G[i, j + 1] * (1 - u) * v + G[i + 1, j + 1] * u * v
    da, db = np.gradient(X, H, axis=(0, 1)); nr = np.cross(da, db); nr /= np.linalg.norm(nr, axis=-1, keepdims=True)
    P0 = sm(X); n = sm(nr); n /= np.linalg.norm(n, axis=-1, keepdims=True); over = np.maximum(sa - a[-1], 0)[..., None]; P = P0 + over * sm(da) + n * sh[..., None]
    tp, pd = tips(f); pull = float(np.clip((f - 165.5) / 6.5, 0, 1)); pull = pull * pull * (3 - 2 * pull); top = np.clip((sh - .0022) / .0020, 0, 1); hd = np.array(motion.heading(f))[:2]; bk = -hd; sd = np.array([-bk[1], bk[0]])
    if f >= 164:
        mid = tp[:, :2].mean(0); q = P[..., :2] - mid; al, ac = q @ bk, q @ sd                                               # the whole top layer comes with the claws, the lower one stays behind
        P[..., :2] += (pull * .0145 * (.26 + .74 * top) * np.exp(-(np.maximum(-al - .004, 0) / .040) ** 2 - (np.abs(ac) / .058) ** 3) * np.clip(1 - np.maximum(al, 0) / .030, 0, 1))[..., None] * bk
        for k, (amp, reach) in enumerate(((1.0, .020), (.55, .011), (1.25, .024), (.80, .016))):                                # tension folds of different length and height
            q = P[..., :2] - tp[k, :2]; al, ac = q @ bk, q @ sd; r = np.hypot(al, ac)                                           # al > 0: the way it is dragged, al < 0: behind the claw
            P[..., :2] += (pull * .0056 * np.exp(-(r / .0068) ** 2))[..., None] * bk                                              # the meat is dragged along
            tail = np.clip(-al / .004, 0, 1) * np.exp(-np.maximum(-al, 0) / reach); fan = ac / (.0021 + .34 * np.maximum(-al, 0) + 1e-6)
            P[..., 2] += top * pull * (.0043 * amp * tail * np.cos(fan * 2.2) * np.exp(-(fan / 2.3) ** 2)                               # folds run out from each tip
                                       + .0036 * np.exp(-((al + .0022) / .0034) ** 2 - (ac / .0030) ** 2)                            # a little tent right behind the claw
                                       + .0020 * np.exp(-((al - .0055) / .0030) ** 2 - (ac / .0060) ** 2)                            # and a roll of meat pushed up in front of it
                                       - .0062 * np.exp(-(r / .0023) ** 2))
        for k in range(4):                                                                                                       # toes press in
            r = np.hypot(P[..., 0] - pd[k, 0], P[..., 1] - pd[k, 1]); lim = pd[k, 2] + .0002 - THICK / 2 + np.maximum(r - .0045, 0) * .9
            P[..., 2] = np.where((r < .012) & (f < 206), np.minimum(P[..., 2], np.maximum(lim, edge_ground(P[..., 0], P[..., 1]) + THICK * (.6 + 1.0 * top))), P[..., 2])
    du, dv = np.gradient(P, axis=(0, 1)); m = np.cross(du, dv); m /= np.maximum(np.linalg.norm(m, axis=-1, keepdims=True), 1e-12)
    rim = np.minimum(np.minimum(np.arange(NS), np.arange(NS)[::-1])[:, None], np.minimum(np.arange(NB), np.arange(NB)[::-1])[None]); t = THICK / 2 * (.30 + .70 * np.clip(rim / 5, 0, 1) ** .7); g = edge_ground(P[..., 0], P[..., 1])
    A, B = P + m * t[..., None], P - m * t[..., None]
    for Q in (A, B): Q[..., 2] = np.where(Q[..., 2] < g + .00025, g + .00025, Q[..., 2])
    return A, B

def material():
    m = bpy.data.materials.new("ham"); m.use_nodes = True; N, K = m.node_tree.nodes, m.node_tree.links; b = N["Principled BSDF"]
    at = N.new("ShaderNodeAttribute"); at.attribute_name = "flat"; ed = N.new("ShaderNodeAttribute"); ed.attribute_name = "rim"
    def noise(sc, det, dist=0):
        t = N.new("ShaderNodeTexNoise"); t.inputs["Scale"].default_value, t.inputs["Detail"].default_value, t.inputs["Distortion"].default_value = sc, det, dist; K.new(at.outputs["Vector"], t.inputs["Vector"]); return t.outputs["Fac"]
    def ramp(f, *st):
        r = N.new("ShaderNodeValToRGB"); e = r.color_ramp.elements; e[0].position, e[0].color = st[0][0], (*st[0][1], 1); e[1].position, e[1].color = st[-1][0], (*st[-1][1], 1)
        for p, c in st[1:-1]: x = e.new(p); x.color = (*c, 1)
        K.new(f, r.inputs[0]); return r.outputs[0]
    def mix(f, a, c, k=None):
        x = N.new("ShaderNodeMix"); x.data_type = "RGBA"; K.new(f, x.inputs[0]); K.new(a, x.inputs[6])
        if isinstance(c, tuple): x.inputs[7].default_value = (*c, 1)
        else: K.new(c, x.inputs[7])
        return x.outputs[2]
    big, mid, fine = noise(26, 4, 1.6), noise(90, 5, .8), noise(520, 3)
    meat = ramp(big, (.30, (.43, .205, .175)), (.52, (.52, .275, .235)), (.72, (.58, .350, .300)))                              # muscles of different pink
    seam = ramp(mid, (.485, (0, 0, 0)), (.50, (.55, .55, .55)), (.52, (0, 0, 0))); c = mix(seam, meat, (.66, .49, .40))             # thin broken lines of connective tissue
    c = mix(ramp(fine, (.62, (0, 0, 0)), (.75, (.35, .35, .35))), c, (.64, .43, .35)); K.new(mix(ed.outputs["Fac"], c, (.72, .60, .49)), b.inputs["Base Color"])
    ro = N.new("ShaderNodeMapRange"); ro.inputs[1].default_value, ro.inputs[2].default_value, ro.inputs[3].default_value, ro.inputs[4].default_value = .3, .7, .24, .50; K.new(mid, ro.inputs[0]); K.new(ro.outputs[0], b.inputs["Roughness"])
    b.inputs["Subsurface Weight"].default_value = .30; b.inputs["Subsurface Radius"].default_value = (1, .66, .55); b.inputs["Subsurface Scale"].default_value = .0010
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = .6; bp.inputs["Distance"].default_value = .00035; ad = N.new("ShaderNodeMath"); ad.operation = "ADD"; K.new(mid, ad.inputs[0]); K.new(fine, ad.inputs[1]); K.new(ad.outputs[0], bp.inputs["Height"]); K.new(bp.outputs[0], b.inputs["Normal"])
    return m

FILM = os.path.join(setup.ROOT, "out", "cache", "hamfilm.pc2")
def build(coll):
    """the mesh plus a point cache, one sample per frame, so motion blur works. Cached until the code or the motion changes."""
    import hashlib, inspect, paw, glob
    src = "".join(open(os.path.join(setup.ROOT, x)).read() for x in ("ham.py", "motion.py", "layout.py", "setup.py")) + inspect.getsource(paw.bone_world) + inspect.getsource(paw.claw_frame) + str((paw.CLAW_R, paw.CLAW_L, paw.CLAW_TILT))
    fn = os.path.join(setup.ROOT, "out", "cache", f"ham_{hashlib.md5(src.encode()).hexdigest()[:12]}.pc2"); S = shape(); n = NS * NB
    if os.path.exists(FILM): fn = FILM                                               # the simulation of the first film, used as it is: the ham does not change when the cat does
    if not os.path.exists(fn):
        os.makedirs(os.path.dirname(fn), exist_ok=True)
        for o in glob.glob(os.path.join(os.path.dirname(fn), "ham_*.pc2")): os.remove(o)
        sim = simulate(); data = [np.concatenate([q.reshape(-1, 3) for q in surface(sim, f, S)]) for f in range(START, STOP + 1)]
        with open(fn, "wb") as h: h.write(struct.pack("<12siiffi", b"POINTCACHE2\0", 1, 2 * n, float(START), 1.0, len(data))); [h.write(d.astype("<f4").tobytes()) for d in data]
    with open(fn, "rb") as h: h.seek(32); first = np.frombuffer(h.read(2 * n * 12), "<f4").reshape(-1, 3)
    idx = np.arange(n).reshape(NS, NB); q = np.stack([idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:]], -1).reshape(-1, 4); fc = np.concatenate([q, q[:, ::-1] + n])
    rimi = np.concatenate([idx[0, :], idx[1:, -1], idx[-1, -2::-1], idx[-2:0:-1, 0]]); r2 = np.roll(rimi, -1); fc = np.concatenate([fc, np.stack([rimi, r2, r2 + n, rimi + n], 1)])
    me = bpy.data.meshes.new("ham"); me.from_pydata(first.tolist(), [], fc.tolist()); me.shade_smooth(); o = bpy.data.objects.new("ham", me); coll.objects.link(o)
    SS, VV = S[0], S[1]; fl = np.stack([SS, S[3], np.zeros_like(SS)], -1).reshape(-1, 3); fl = np.concatenate([fl, fl + [0, 0, .002]])
    d = me.attributes.new("flat", "FLOAT_VECTOR", "POINT"); d.data.foreach_set("vector", fl.astype(np.float32).ravel()); dist = np.minimum(np.minimum(SS, S_LEN - SS), (1 - np.abs(VV)) * SIDE)
    rim = np.clip(1 - (dist - .0006 - .0005 * np.sin(SS * 240)) / .0010, 0, 1) * np.clip(.55 + .6 * np.sin(SS * 52 + 1.5 * np.sign(VV)), 0, .85); d = me.attributes.new("rim", "FLOAT", "POINT"); d.data.foreach_set("value", np.tile(rim.ravel(), 2).astype(np.float32))
    mc = o.modifiers.new("Sim", "MESH_CACHE"); mc.cache_format = "PC2"; mc.filepath = fn; mc.frame_start = START; mc.interpolation = "LINEAR"; mc.play_mode = "SCENE"; mc.time_mode = "FRAME"
    me.materials.append(material()); return o
