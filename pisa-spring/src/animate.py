"""Keys every frame of the shot and saves anim.blend.  Blender -b scene.blend -P src/animate.py"""
import bpy, sys, os, math, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from mathutils import Matrix, Quaternion, Vector
import motion, rig, crane, materials
from meshlib import MB, TAU, polar
from motion import T0, REST, smooth, lean, tof
from dims import *

ROOT = materials.ROOT
O = bpy.data.objects
sc = bpy.context.scene
F0, F1 = 0, 362                                  # one frame of margin on both sides for the motion blur
t00 = time.time()
coll = bpy.data.collections.new('fx'); sc.collection.children.link(coll)
sc.camera.location, sc.camera.data.shift_x, sc.camera.data.shift_y, sc.camera.data.lens = (-4, -120, 1.7), 0, .36, 50


# ------------------------------------------------------------------------ boom: bends towards the load, springs up
def load(t):
    """1 = working load. 0 in frame 1; below 0 the boom is lighter than in frame 1."""
    if t < T0:
        return smooth((t - .3) / 1.0) + .8 * smooth((t - 4.6) / 1.0)
    d = t - T0
    q0, q1 = 1.8, -.45
    q = q1 + (q0 - q1) * math.exp(-.75 * d) * math.cos(TAU * .85 * d)
    return q * (1 - smooth((t - 11.5) / 2.3))


KA, KB = .0022, .030                             # rotation about +Y of the boom and, on top, of the jib


def Ry(a, v):
    c, s = math.cos(a), math.sin(a)
    return np.array([c * v[0] + s * v[2], v[1], -s * v[0] + c * v[2]])


def tip_at(t):
    q = load(t)
    return crane.FOOT + Ry(KA * q, crane.HEAD - crane.FOOT) + Ry((KA + KB) * q, crane.TIP - crane.HEAD)


# ------------------------------------------------------------------------ hook
S0, S1 = motion.bone_slopes(T0), motion.bone_slopes(0)


def pol(p, T):
    return math.hypot(p[0] - T[0], T[2] - p[2]), math.atan2(p[0] - T[0], T[2] - p[2])


(L0, A0), (L1, A1) = pol(rig.ring_point(S0), tip_at(T0)), pol(rig.ring_point(S1), tip_at(0))


def hook_pos(t, sl):
    T = tip_at(t)
    if t < T0:
        return rig.ring_point(sl), T
    m, c = motion.swing_mix(t)
    L, A = L0 + (L1 - L0) * m, (A0 + (A1 - A0) * m) * c
    return np.array([T[0] + L * math.sin(A), 0., T[2] - L * math.cos(A)]), T


SAG = .32


def sag(t):
    if t < .5:
        return SAG * (1 - smooth(t / .5))
    return SAG * smooth((t - 14.5) / .5)


def key_hook(t, sl, f):
    p, T = hook_pos(t, sl)
    p, T = Vector(p.tolist()), Vector(T.tolist())
    d = T - p; L = d.length; a = math.atan2(d.x, d.z)
    top = p + d / L * (crane.BLOCK_TOP - .05)
    dd = t - T0
    w = 0 if dd < 0 else .30 * math.sin(TAU * 1.25 * dd) * math.exp(-.9 * dd) * (1 - smooth((dd - 5) / 2))   # block rattles
    h, c = O['hook'], O['cable']
    h.location = top + Matrix.Rotation(a + w, 3, 'Y') @ Vector((0, 0, -(crane.BLOCK_TOP - .05)))
    h.rotation_euler = (0, a + w, 0)
    c.location, c.rotation_euler, c.scale = top, (0, a, 0), (1, 1, L - crane.BLOCK_TOP + .05)
    for o, ch in ((h, 'location'), (h, 'rotation_euler'), (c, 'location'), (c, 'rotation_euler'), (c, 'scale')):
        o.keyframe_insert(ch, frame=f)
    k = c.data.shape_keys.key_blocks['sag']
    k.slider_min = -1; k.value = -sag(t); k.keyframe_insert('value', frame=f)


# ------------------------------------------------------------------------ bells
last = {}


def key_quat(o, loc, M, f):
    q = M.to_quaternion()
    if o.name in last and last[o.name].dot(q) < 0:
        q.negate()
    last[o.name] = q
    o.location, o.rotation_quaternion = loc, q
    o.keyframe_insert('location', frame=f); o.keyframe_insert('rotation_quaternion', frame=f)


def key_bells(t, sl, f):
    for i in range(7):
        b, m = O[f'bell{i}'], O[f'beam{i}']
        p = Vector(motion.deform(np.array(b['hang']), sl).tolist())
        a = motion.slope_at(b['hang'][2], sl)
        th = Matrix.Rotation(b['theta'], 4, 'Z')
        key_quat(m, p, Matrix.Rotation(a, 4, 'Y') @ th, f)
        lim = math.radians(5)
        rel = -lim * math.tanh(a / lim)                                     # hangs plumb while there is room in the arch
        lag = .10 + .012 * i
        sw = 0 if t < T0 else math.radians(4.6) * (lean(t - lag) - REST) * smooth((t - T0) / .4)
        key_quat(b, p, Matrix.Rotation(a + rel, 4, 'Y') @ th @ Matrix.Rotation(sw, 4, 'X'), f)


# ------------------------------------------------------------------------ birds
rg = np.random.default_rng(21)
bm = materials.plain('bird', (.13, .135, .15), .7, var=.4, scale=9)
wm = materials.plain('bird_wing', (.30, .31, .34), .7, var=.3, scale=9)


def bird_mesh():
    b = MB()
    s = np.array([(-.24, .01, .01), (-.20, .035, .012), (-.12, .05, .035), (0, .075, .065), (.09, .07, .06), (.15, .045, .045),
                  (.19, .042, .042), (.23, .03, .03), (.25, .012, .012), (.29, .002, .002)])
    a = np.linspace(0, TAU, 10, endpoint=False)[:, None]
    P = np.stack([np.broadcast_to(s[None, :, 0], (10, len(s))), s[None, :, 1] * np.cos(a), s[None, :, 2] * np.sin(a)], -1)
    b.grid(P, 0, closed=True)
    out = [b]
    for sg in (1, -1):
        w = MB()
        u = np.linspace(0, 1, 7)[:, None]; v = np.linspace(0, 1, 4)[None]
        ch = .17 * (1 - .75 * u ** 2)
        P = np.stack([.09 - .10 * u ** 1.5 - v * ch, np.broadcast_to(sg * (.03 + .40 * u), (7, 4)), .02 + .03 * np.sin(np.pi * v) * (1 - u)], -1)
        w.grid(P, 1)
        out.append(w)
    return out


meshes = [m.to_object(n, [bm, wm], coll, 80) for m, n in zip(bird_mesh(), ('bird_body', 'wing_l', 'wing_r'))]
for m in meshes:
    m.hide_render = m.hide_viewport = True
birds = []
SC = 1.35                                                                    # pigeon size, slightly large so they read
finals = [(1, -.25, .30), (1, -.05, .55), (.9, -.4, .12), (.75, .2, .7), (1, .1, .22), (.55, -.3, .9), (-.45, -.5, .95), (-.9, -.45, .55),
          (.95, -.55, .42), (-.7, -.35, .8)]
for i, fd in enumerate(finals):
    e = bpy.data.objects.new(f'bird{i}', None); coll.objects.link(e); e.rotation_mode = 'QUATERNION'
    parts = []
    for m in meshes:
        o = bpy.data.objects.new(f'{m.name}{i}', m.data); coll.objects.link(o); o.parent = e
        parts.append(o)
    e.scale = (SC,) * 3
    fd = np.array(fd, float); fd /= np.linalg.norm(fd)
    bay = [2, 1, 1, 3, 2, 0, -1, -2, 1, -2][i] * math.pi / 6                  # leaves through this arch of the belfry
    z0 = B0 + (1.5 if round(bay / (math.pi / 6)) % 2 == 0 else 3.2) + rg.uniform(-.3, .3)
    p0 = polar(bay, 1.0 + .5 * (i % 3), z0)
    birds.append(dict(e=e, parts=parts, fd=fd, rad=np.array([math.sin(bay), -math.cos(bay), .05]), p=p0, dt=.04 * i % .3 + rg.uniform(0, .06), fl=rg.uniform(7.0, 8.5),
                      ph=rg.uniform(0, TAU), gone=False))


def bird_path(b):
    """Path relative to the tower while inside, blended into free flight."""
    P, n = [b['p'].copy()], 60
    d = 0
    for _ in range(int(6.0 * 24 * 10)):
        d += 1 / 240
        w = smooth((d - .55) / 1.1)
        u = b['rad'] * (1 - w) + b['fd'] * w
        u = u / np.linalg.norm(u)
        P.append(P[-1] + u * (6.5 + 8.5 * smooth(d / 1.8)) / 240)
    return np.array(P)


for b in birds:
    b['path'] = bird_path(b)


def bird_world(b, t):
    d = max(t - T0 - b['dt'], 0)
    q = b['path'][min(int(round(d * 240)), len(b['path']) - 1)]
    w = 1 - smooth((d - .45) / .9)
    return q + w * (motion.deform(q, motion.bone_slopes(t)) - q) if w > 0 else q


def key_birds(t, f):
    for b in birds:
        vis = t >= T0 + b['dt'] and not b['gone']
        p, q = bird_world(b, t), bird_world(b, t + .03)
        if vis:
            x = (p[0] + 4) / (p[1] + 120) * 50 / 36; z = (p[2] - 1.7) / (p[1] + 120) * 50 / 36 - .36
            if abs(x) > .53 or z > .53:
                b['gone'] = f; vis = False
        v = Vector((q - p).tolist())
        if v.length > 1e-6:
            key_quat(b['e'], Vector(p.tolist()), v.to_track_quat('X', 'Z').to_matrix().to_4x4(), f)
        else:
            b['e'].location = p.tolist(); b['e'].keyframe_insert('location', frame=f)
        a = .25 + .85 * math.sin(TAU * b['fl'] * t + b['ph'])
        b['parts'][1].rotation_euler = (a, 0, 0); b['parts'][2].rotation_euler = (-a, 0, 0)
        for o in b['parts']:
            if o is not b['parts'][0]:
                o.keyframe_insert('rotation_euler', frame=f)
            o.hide_render = o.hide_viewport = not vis
            o.keyframe_insert('hide_render', frame=f); o.keyframe_insert('hide_viewport', frame=f)


# ------------------------------------------------------------------------ marble dust: soft camera-facing puffs
def dust_mat():
    m = materials.N('dust')
    uv = m.attr('uvp', 'Vector')
    r = m.n('VectorMath', {0: m.n('VectorMath', {0: uv, 1: (.5, .5, 0)}, operation='SUBTRACT').outputs[0]}, operation='LENGTH').outputs['Value']
    oi = m.n('ObjectInfo')
    off = m.n('VectorMath', {0: uv, 1: m.n('CombineXYZ', {0: m.math('MULTIPLY', oi.outputs['Random'], 37.)}).outputs[0]}, operation='ADD').outputs[0]
    n = m.noise(off, 3.2, 5, .6)
    body = m.math('SUBTRACT', 1., m.math('MULTIPLY', r, 2.0), True)
    a = m.math('MULTIPLY', m.math('POWER', body, 1.4), m.ramp(n, [(.22, .25), (.75, 1.)]))
    a = m.math('MULTIPLY', a, oi.outputs['Alpha'], True)
    df = m.n('BsdfDiffuse', {'Color': (.74, .66, .56, 1)}).outputs[0]
    tl = m.n('BsdfTranslucent', {'Color': (.74, .66, .56, 1)}).outputs[0]
    sh = m.n('MixShader', {0: .4, 1: df, 2: tl}).outputs[0]
    tr = m.n('BsdfTransparent').outputs[0]
    m.t.links.new(m.n('MixShader', {0: a, 1: tr, 2: sh}).outputs[0], m.out.inputs[0])
    return m.m


card = MB(); card.add([[-.5, 0, -.5], [.5, 0, -.5], [.5, 0, .5], [-.5, 0, .5]], quads=[[0, 1, 2, 3]], uv=[[0, 0], [1, 0], [1, 1], [0, 1]])
cm = card.to_object('puff', [dust_mat()], coll); cm.hide_render = cm.hide_viewport = True
puffs = []
zc = [Z_G - .3] + [Z_F[k] - .3 for k in range(1, NG + 1)] + [H - .4]
rc = [R_WALL0 + .8] + [r + .8 for r in R_COL] + [RB_COL + 1.0]
for lev, (z, r) in enumerate(zip(zc, rc)):
    for j in range(14 + 4 * lev):                                                 # more dust higher up, where the tower whips more
        th = rg.uniform(-1.45, 1.45)
        o = bpy.data.objects.new(f'puff{len(puffs)}', cm.data); coll.objects.link(o)
        o.visible_shadow = o.visible_diffuse = o.visible_glossy = False
        rel = T0 + rg.uniform(0, .20) + (.43 if rg.random() < .45 else 0)            # the slip and the first turning point
        p = motion.deform(polar(th, r, z), motion.bone_slopes(rel))
        puffs.append(dict(o=o, p=p, t=rel, v=np.array([rg.uniform(.2, 1.1), -rg.uniform(.1, .5), -rg.uniform(.35, .9)]), s=rg.uniform(2.4, 4.8), fling=(lean(rel + .02) - lean(rel - .02)) / .04 * z / 57.3 * rg.uniform(.6, 1.1),
                          a=rg.uniform(.05, .13), life=min(rg.uniform(1.8, 3.1), 8.9 - rel)))


def key_dust(t, f):
    for q in puffs:
        d = t - q['t']; o = q['o']
        on = 0 < d < q['life']
        u = min(max(d / q['life'], 0), 1)
        o.location = (q['p'] + q['v'] * (max(d, 0) ** .8) + np.array([q['fling'] * (1 - math.exp(-3.5 * max(d, 0))) / 3.5, 0, 0])).tolist()
        k = q['s'] * (.35 + 1.0 * u ** .55)
        o.scale = (k * 1.15, 1, k)
        o.color = (1, 1, 1, q['a'] * smooth(u / .08) * (1 - u) ** 1.6 if on else 0)
        o.hide_render = o.hide_viewport = not on
        for ch in ('location', 'scale', 'color', 'hide_render', 'hide_viewport'):
            o.keyframe_insert(ch, frame=f)


# ------------------------------------------------------------------------ two tourists step back
WALK = {7: (1.9, -1.3, .30, 9.8), 2: (2.2, -.9, .46, 10.2)}                    # dx, dy, reaction delay, start of the way back
home = {i: O[f'person{i}'].location.copy() for i in WALK}


def key_people(t, f):
    for i, (dx, dy, dl, tb) in WALK.items():
        e = O[f'person{i}']
        a, b = min(max((t - T0 - dl) / 1.1, 0), 1), min(max((t - tb) / 2.5, 0), 1)
        g = smooth(a) - smooth(b)
        e.location = home[i] + Vector((dx * g, dy * g, .02 * abs(math.sin(math.pi * 3 * a)) + .015 * abs(math.sin(math.pi * 4 * b))))
        e.keyframe_insert('location', frame=f)
        st = .42 * math.sin(math.pi * 3 * a) * (0 < a < 1) + .32 * math.sin(math.pi * 4 * b) * (0 < b < 1)
        fright = .9 * smooth(a / .35) * (1 - smooth((t - T0 - 1.6) / 1.0))        # arms come up in surprise
        for n, v in (('legL', st), ('legR', -st), ('armL', -st * .8 + fright), ('armR', st * .8 + fright)):
            o = O[f'p{i}_{n}']; o.rotation_euler = (v, 0, 0); o.keyframe_insert('rotation_euler', frame=f)


# ------------------------------------------------------------------------ all frames
for n in [f'bell{i}' for i in range(7)] + [f'beam{i}' for i in range(7)]:
    O[n].rotation_mode = 'QUATERNION'
bo, ji, cam, fk = O['crane_boom'], O['crane_jib'], sc.camera, O['flag'].data.shape_keys.key_blocks
fk['sin'].slider_min = fk['cos'].slider_min = -1
for f in range(F0, F1 + 1):
    t = tof(f)
    sl = motion.bone_slopes(t)
    rig.pose(sl, f)
    q = load(t)
    bo.rotation_euler = (0, KA * q, 0); bo.keyframe_insert('rotation_euler', frame=f)
    ji.rotation_euler = (0, KB * q, 0); ji.keyframe_insert('rotation_euler', frame=f)
    key_hook(t, sl, f); key_bells(t, sl, f); key_birds(t, f); key_dust(t, f); key_people(t, f)
    ph = TAU * 11 * t / 15
    for n, v in (('cos', math.cos(ph)), ('sin', math.sin(ph))):
        fk[n].value = v; fk[n].keyframe_insert('value', frame=f)
    d = t - T0                                                               # tiny camera shake for 0.4 s
    s = (1 - d / .4) ** 2 if 0 <= d < .4 else 0
    cam.rotation_euler = (math.pi / 2 + .0016 * s * math.sin(TAU * 11 * d), 0, .0010 * s * math.sin(TAU * 8.5 * d + .4))
    cam.keyframe_insert('rotation_euler', frame=f)
sc.frame_start, sc.frame_end = 1, 360
sc.render.use_motion_blur, sc.render.motion_blur_shutter = True, .5
json.dump(dict(birds={b['e'].name: b['gone'] for b in birds}, puffs=len(puffs), hook=dict(L0=L0, A0=math.degrees(A0), L1=L1, A1=math.degrees(A1)),
               key_seconds=round(time.time() - t00, 1)), open(f'{ROOT}/logs/animate.json', 'w'), indent=1)
bpy.ops.wm.save_as_mainfile(filepath=f'{ROOT}/anim.blend', compress=False)
print('ANIM', open(f'{ROOT}/logs/animate.json').read())
