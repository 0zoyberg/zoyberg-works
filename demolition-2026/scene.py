# The film. blender --background --factory-startup --python scene.py -- START END
# Writes frames/0001.png ... and skips files that exist. Needs cache/ from bake.py.
import bpy, sys, os, math, random, time
import numpy as np
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

def die(m): print('SCENE FAILED:', m, flush=True); sys.stdout.flush(); os._exit(1)
A = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
if len(A) < 2: die('give START and END, for example: -- 1 60')
START, END = int(A[0]), int(A[1]); LIST = [int(q) for q in os.environ['FRAMES'].split(',')] if os.environ.get('FRAMES') else range(START, END+1)
OUT = os.environ.get('OUT', os.path.join(HERE, 'frames')); os.makedirs(OUT, exist_ok=True)
SPP = int(os.environ.get('SPP', 72)); SCALE = int(os.environ.get('SCALE', 100))
for q in ('fall.npz', 'rubble.npz'):
    if not os.path.exists(f'{CACHE}/{q}'): die(f'cache/{q} is missing, run bake.py first')
KEYDIR = np.array([-.5193, -.6192, .5892])
s = bpy.context.scene
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
R = np.random.default_rng(2027)

# ================================================================== shader helper
class NT:
    def __init__(self, name, world=False):
        if world: self.m = bpy.data.worlds.new(name)
        else: self.m = bpy.data.materials.new(name)
        self.m.use_nodes = True; self.t = self.m.node_tree; self.t.nodes.clear()
        self.out = self.t.nodes.new('ShaderNodeOutputWorld' if world else 'ShaderNodeOutputMaterial')
    def n(self, ty, **k):
        q = self.t.nodes.new('ShaderNode'+ty)
        for a, b in k.items(): setattr(q, a, b)
        return q
    def put(self, sock, v):
        if v is None: return
        if hasattr(v, 'is_output') or hasattr(v, 'links'): self.t.links.new(v, sock)
        else:
            if isinstance(v, (tuple, list)) and len(v) == 3 and sock.type == 'RGBA': v = (*v, 1)
            sock.default_value = v
    def m1(self, op, a, b=None, c=None, clamp=False):
        q = self.n('Math', operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b, c)): self.put(q.inputs[i], v)
        return q.outputs[0]
    def add(self, a, b): return self.m1('ADD', a, b)
    def sub(self, a, b): return self.m1('SUBTRACT', a, b)
    def mul(self, a, b): return self.m1('MULTIPLY', a, b)
    def vm(self, op, a, b=None):
        q = self.n('VectorMath', operation=op); self.put(q.inputs[0], a)
        if b is not None: self.put(q.inputs[3] if op == 'SCALE' else q.inputs[1], b)
        return q.outputs['Value'] if op in ('LENGTH', 'DOT_PRODUCT', 'DISTANCE') else q.outputs[0]
    def ss(self, a, b, x, lo=0., hi=1.):      # smoothstep, also downwards
        q = self.n('MapRange', interpolation_type='SMOOTHSTEP')
        for i, v in zip((0, 1, 2, 3, 4), (x, a, b, lo, hi)): self.put(q.inputs[i], v)
        return q.outputs[0]
    def mix(self, f, a, b):
        q = self.n('Mix', data_type='RGBA'); self.put(q.inputs[0], f); self.put(q.inputs[6], a); self.put(q.inputs[7], b); return q.outputs[2]
    def attr(self, name): return self.n('Attribute', attribute_name=name)
    def sep(self, v): q = self.n('SeparateXYZ'); self.put(q.inputs[0], v); return q.outputs
    def comb(self, x, y, z): q = self.n('CombineXYZ'); [self.put(q.inputs[i], v) for i, v in enumerate((x, y, z))]; return q.outputs[0]
    def noise(self, vec, scale, detail=2., rough=.5, col=False):
        q = self.n('TexNoise'); self.put(q.inputs['Vector'], vec); q.inputs['Scale'].default_value = scale; q.inputs['Detail'].default_value = detail; q.inputs['Roughness'].default_value = rough
        return q.outputs['Color' if col else 'Fac']
    def val(self, name, v): q = self.n('Value'); q.name = name; q.outputs[0].default_value = v; return q.outputs[0]
    def emi(self, c, k): q = self.n('Emission'); self.put(q.inputs[0], c); self.put(q.inputs[1], k); return q.outputs[0]
    def dif(self, c, nor=None): q = self.n('BsdfDiffuse'); self.put(q.inputs[0], c); self.put(q.inputs['Normal'], nor); return q.outputs[0]
    def glo(self, c, r, nor=None): q = self.n('BsdfAnisotropic'); self.put(q.inputs[0], c); self.put(q.inputs['Roughness'], r); self.put(q.inputs['Normal'], nor); return q.outputs[0]
    def mixs(self, f, a, b): q = self.n('MixShader'); self.put(q.inputs[0], f); self.put(q.inputs[1], a); self.put(q.inputs[2], b); return q.outputs[0]
    def adds(self, a, b): q = self.n('AddShader'); self.put(q.inputs[0], a); self.put(q.inputs[1], b); return q.outputs[0]
    def bump(self, h, k, dist): q = self.n('Bump'); self.put(q.inputs['Height'], h); q.inputs['Strength'].default_value = k; q.inputs['Distance'].default_value = dist; return q.outputs[0]
    def haze(self, sh, col=(.010, .016, .034), near=330., far=1500., top=.8):
        """air between the camera and far things"""
        lp = self.n('LightPath'); f = self.mul(self.ss(near, far, lp.outputs['Ray Length'], 0, top), lp.outputs['Is Camera Ray']); return self.mixs(f, sh, self.emi(col, 1.))
    def end(self, surf=None, vol=None, quiet=True):
        if surf is not None: self.t.links.new(surf, self.out.inputs['Surface'])
        if vol is not None: self.t.links.new(vol, self.out.inputs['Volume'])
        if quiet and hasattr(self.m, 'cycles') and hasattr(self.m.cycles, 'emission_sampling'): self.m.cycles.emission_sampling = 'NONE'
        return self.m

def mat_concrete(name='concrete', inner=False):
    t = NT(name); P = t.attr('rest').outputs['Vector']; d = t.attr('dat'); u, v, pr = t.sep(d.outputs['Color'])
    z = t.sep(P)[2]; big = t.noise(P, .07, 3); mid = t.noise(P, .55, 3, .6); fine = t.noise(P, 4.5, 2, .6)
    streak = t.noise(t.vm('MULTIPLY', P, (1.7, 1.7, .07)), 1., 3, .65); st2 = t.noise(t.vm('MULTIPLY', P, (.5, .5, .035)), 1., 2)
    c = t.mix(t.ss(.32, .68, big), (.185, .172, .155), (.335, .315, .285))
    if inner:
        c = t.mix(t.ss(.35, .7, pr), (.30, .285, .26), t.mix(t.ss(.8, .82, pr), (.25, .27, .235), (.33, .26, .20))); c = t.vm('SCALE', c, t.add(.55, t.mul(.8, mid)))
        return t.end(t.dif(c))
    k = t.add(.80, t.mul(.40, pr)); k = t.mul(k, t.ss(.25, .8, mid, .74, 1.18)); k = t.mul(k, t.ss(.2, .8, fine, .88, 1.10))
    dirty = t.mul(t.ss(.50, .70, streak), t.ss(.35, .62, st2)); k = t.mul(k, t.sub(1., t.mul(dirty, .62)))
    under = t.mul(t.ss(.30, .27, v), t.mul(t.ss(.10, .2, u), t.ss(.90, .8, u))); k = t.mul(k, t.sub(1., t.mul(t.mul(under, t.ss(.35, .6, streak)), .5)))   # drips below the sills
    ed = t.m1('MINIMUM', t.m1('MINIMUM', u, t.sub(1., u)), t.m1('MINIMUM', v, t.sub(1., v))); k = t.mul(k, t.ss(.0, .045, ed, .42, 1.)); k = t.mul(k, t.ss(.0, .16, ed, .86, 1.))
    k = t.mul(k, t.ss(90, 80, z, .70, 1.)); k = t.mul(k, t.ss(0, 7, z, .62, 1.))
    c = t.vm('SCALE', c, k); return t.end(t.adds(t.dif(c), t.glo((.012, .012, .013), .5)))

def mat_window(name, kind=None):
    """a lit or dark room behind glass: ceiling light, curtains, a lamp, furniture. kind '6' and '7' can be switched"""
    t = NT(name); d = t.attr('dat'); u, v, pr = t.sep(d.outputs['Color']); w = t.attr('wa'); lit, warm, rnd = t.sep(w.outputs['Color']); r2 = w.outputs['Alpha']
    x = t.m1('ABSOLUTE', t.sub(u, .5)); cw = t.add(.17, t.mul(.26, rnd)); cur = t.ss(-.03, .03, t.sub(x, cw)); fold = t.add(.72, t.mul(.28, t.m1('SINE', t.mul(u, 75.))))
    room = t.add(t.ss(.0, 1.05, v, .42, 1.15), t.mul(.9, t.m1('EXPONENT', t.mul(-26., t.add(t.m1('POWER', t.sub(u, t.add(.3, t.mul(.4, r2))), 2.), t.m1('POWER', t.sub(v, .78), 2.))))))
    furn = t.mul(t.ss(.30, .26, t.add(v, t.mul(.5, t.m1('ABSOLUTE', t.sub(u, r2))))), .65); room = t.mul(room, t.sub(1., furn))
    lum = t.mul(room, t.sub(1., t.mul(cur, t.sub(1., t.mul(fold, .52))))); net = t.ss(.55, .56, r2); lum = t.add(t.mul(lum, t.sub(1., net)), t.mul(net, t.mul(fold, t.ss(0, 1, v, .55, .85))))   # some rooms have a full net curtain
    col = t.mix(warm, (1., .43, .125), (1., .64, .31)); col = t.mix(t.mul(cur, .55), col, (1., .36, .09)); on_ = lit
    if kind == '6': on_ = t.mul(lit, t.val('SW', 1.))
    if kind == '7': on_ = t.mul(lit, t.ss(0., 2.4, t.sub(t.val('SW', -5.), t.sep(t.attr('rest').outputs['Vector'])[2])))
    glass = t.adds(t.glo((.10, .105, .115), .06), t.dif(t.mix(t.mul(cur, .8), (.010, .011, .013), (.075, .07, .062))))
    return t.end(t.adds(glass, t.emi(col, t.mul(t.mul(lum, on_), 1.25))))

def mat_plain(name, c, spec=0., rough=.5, noise=0., scale=3.):
    t = NT(name); c0 = c
    if noise: c0 = t.vm('SCALE', c, t.add(1-noise, t.mul(2*noise, t.noise(t.attr('rest').outputs['Vector'], scale, 2))))
    d = t.dif(c0); return t.end(t.adds(d, t.glo((spec,)*3, rough)) if spec else d)
MC, MW, MW6, MW7 = mat_concrete(), mat_window('window'), mat_window('window6', '6'), mat_window('window7', '7')
MF = mat_plain('frame', (.20, .19, .175), .03); MSN = mat_plain('snowcap', (.62, .66, .72)); MI = mat_concrete('inner', True)
MB = mat_plain('steel', (.10, .055, .035), .08, .4); MD = mat_plain('darkmetal', (.035, .036, .04), .05, .4)
MATS = [MC, MW, MF, MSN, MI, MB, MD]; I_C, I_W, I_F, I_S, I_I, I_B, I_D = range(7)

# ================================================================== towers
class Tpl:
    """a small set of quads in facade space: u along the wall, w up, d outwards"""
    def __init__(s): s.co, s.uv, s.mat = [], [], []
    def q(s, m, pts, uv=None): s.co += pts; s.uv += uv or [(min(max(p[0]/3, 0), 1), min(max(p[1]/3, 0), 1)) for p in pts]; s.mat.append(m)
    def box(s, m, a, b, top=None, skip=''):
        (x0, y0, z0), (x1, y1, z1) = a, b; c = [(.5, .5)]*4
        if 'f' not in skip: s.q(m, [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], c)
        if 'k' not in skip: s.q(m, [(x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0)], c)
        s.q(m, [(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)], c); s.q(m, [(x1, y0, z1), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1)], c)
        s.q(m if top is None else top, [(x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (x0, y1, z0)], c); s.q(m, [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], c)
    def done(s): s.co = np.array(s.co, float); s.uv = np.array(s.uv, float); s.mat = np.array(s.mat); return s
def panel(op=None, balcony=False, sill=True, ac=False, bars=False):
    t = Tpl(); g, e = .055, .07; a, b = g, 3-g
    for p, q in (((0, 0), (3, 0)), ((3, 0), (3, 3)), ((3, 3), (0, 3)), ((0, 3), (0, 0))):      # joint grooves
        f = lambda k: (a if k[0] == 0 else b, a if k[1] == 0 else b, 0.); t.q(I_C, [(p[0], p[1], -e), (q[0], q[1], -e), f(q), f(p)])
    if op is None: t.q(I_C, [(a, a, 0), (b, a, 0), (b, b, 0), (a, b, 0)]); return t.done()
    x0, x1, y0, y1 = op; D = -.24
    t.q(I_C, [(a, a, 0), (b, a, 0), (b, y0, 0), (a, y0, 0)]); t.q(I_C, [(a, y1, 0), (b, y1, 0), (b, b, 0), (a, b, 0)])
    t.q(I_C, [(a, y0, 0), (x0, y0, 0), (x0, y1, 0), (a, y1, 0)]); t.q(I_C, [(x1, y0, 0), (b, y0, 0), (b, y1, 0), (x1, y1, 0)])
    for p, q in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))): t.q(I_C, [(*p, D), (*q, D), (*q, 0), (*p, 0)][::-1], [(.5, .5)]*4)
    t.q(I_W, [(x0, y0, D), (x1, y0, D), (x1, y1, D), (x0, y1, D)], [(0, 0), (1, 0), (1, 1), (0, 1)])
    k = .085; z = D+.05; r = lambda a0, b0, a1, b1: t.q(I_F, [(a0, b0, z), (a1, b0, z), (a1, b1, z), (a0, b1, z)], [(.5, .5)]*4)
    r(x0, y0, x1, y0+k); r(x0, y1-k, x1, y1); r(x0, y0, x0+k, y1); r(x1-k, y0, x1, y1); m = x0+(x1-x0)*(.5 if x1-x0 < 1.6 else .36); r(m-.045, y0, m+.045, y1); r(m, y1-.5, x1, y1-.43)
    if sill: t.box(I_C, (x0-.08, y0-.09, -.02), (x1+.08, y0, .15), top=I_S, skip='k')
    if ac: t.box(I_F, (x1-.1, y0-.75, 0), (x1+.65 if x1 < 2.2 else x1+.35, y0-.2, .38), top=I_S, skip='k')
    if balcony:
        t.box(I_C, (.12, .12, 0), (2.88, .30, 1.15), skip='k')
        if bars:
            t.box(I_D, (.12, 1.28, 1.08), (2.88, 1.34, 1.15))
            for i in range(9): t.box(I_D, (.14+i*.335, .3, 1.09), (.18+i*.335, 1.3, 1.13))
        else: t.box(I_C, (.12, .3, 1.05), (2.88, 1.28, 1.15), top=I_S); t.box(I_C, (.12, .3, 0), (.2, 1.28, 1.05)); t.box(I_C, (2.8, .3, 0), (2.88, 1.28, 1.05))
    return t.done()
WIDE, MIDW, NARR = (.42, 2.58, .82, 2.46), (.72, 2.28, .82, 2.46), (1.1, 1.9, 1.05, 2.3)
TP = {'wide': panel(WIDE), 'mid': panel(MIDW), 'narr': panel(NARR), 'blank': panel(), 'balc': panel((.55, 2.45, .35, 2.46), True, False), 'bars': panel((.55, 2.45, .35, 2.46), True, False, bars=True), 'ac': panel(WIDE, ac=True)}
def tpl_inside():
    """what the facade hides: floor slab with torn edges, thin walls, bent steel. several variants"""
    L = []
    for v in range(10):
        rr = random.Random(50+v); t = Tpl(); n = 5; e = lambda: rr.uniform(-.16, .20)      # slab outline, torn
        O = [(i*3/n, 0+e()) for i in range(n)]+[(3+e(), i*3/n) for i in range(n)]+[(3-i*3/n, 3+e()) for i in range(n)]+[(0+e(), 3-i*3/n) for i in range(n)]
        O = [(min(max(x, .02), 2.98), min(max(y, .02), 2.98)) for x, y in O]; z0, z1 = .04, .30; c = [(.5, .5)]*4
        for i in range(len(O)):
            p, q = O[i], O[(i+1) % len(O)]; t.q(I_I, [(*p, z0), (*q, z0), (*q, z1), (*p, z1)], c)
            t.q(I_I, [(*p, z1), (*q, z1), (1.5, 1.5, z1), (1.5, 1.5, z1)], c); t.q(I_I, [(*q, z0), (*p, z0), (1.5, 1.5, z0), (1.5, 1.5, z0)], c)
        for w in range(rr.choice((1, 2, 2, 3))):                                     # partition walls with a ragged top
            ax = rr.random() < .5; k = rr.choice((.12, 2.74)); hs = [rr.uniform(1.7, 2.95) for _ in range(4)]
            for i in range(3):
                a, b = i, i+1; f = (lambda x, h, d: (x, k+d, h)) if ax else (lambda x, h, d: (k+d, x, h))
                for d in (0, .14): t.q(I_I, [f(a, z1, d), f(b, z1, d), f(b, hs[i+1], d), f(a, hs[i], d)], c)
                t.q(I_I, [f(a, hs[i], 0), f(b, hs[i+1], 0), f(b, hs[i+1], .14), f(a, hs[i], .14)], c)
        for i in range(rr.randint(5, 9)):                                            # reinforcing steel
            sd = rr.randint(0, 3); a = rr.uniform(.3, 2.7); L0 = rr.uniform(.35, 1.1); p = np.array({0: (a, .1, .17), 1: (2.9, a, .17), 2: (a, 2.9, .17), 3: (.1, a, .17)}[sd]); dr = np.array({0: (0, -1, 0), 1: (1, 0, 0), 2: (0, 1, 0), 3: (-1, 0, 0)}[sd], float); r = .035
            bend = np.array([rr.uniform(-.5, .5), rr.uniform(-.5, .5), rr.uniform(-1.1, .5)])
            for j in range(3):
                p2 = p+(dr+bend*(j*.55))*L0/3; h = np.array([0, 0, r]); s_ = np.cross(dr, [0, 0, 1])*r
                t.q(I_B, [tuple(p-h), tuple(p2-h), tuple(p2+h), tuple(p+h)], c); t.q(I_B, [tuple(p-s_), tuple(p2-s_), tuple(p2+s_), tuple(p+s_)], c); p = p2
        L.append(t.done())
    return L
INS = tpl_inside()
def tpl_back():
    t = Tpl(); c = [(.5, .5)]*4; D = -.27
    t.q(I_I, [(3, 0, D), (0, 0, D), (0, 3, D), (3, 3, D)], c)
    for p, q in (((0, 0), (3, 0)), ((3, 0), (3, 3)), ((3, 3), (0, 3)), ((0, 3), (0, 0))): t.q(I_I, [(*p, D), (*q, D), (*q, -.07), (*p, -.07)], c)
    return t.done()
BACK = tpl_back()

class Build:
    """stamps templates and keeps, for every vertex: rest position, panel uv, random numbers, window state, chunk number"""
    def __init__(s): s.st = []
    def put(s, tp, org, U, W, D, pr=0., wa=(0, 0, 0, 0), ch=-1): s.st.append((tp, org, U, W, D, pr, wa, ch))
    def mesh(s, name, mats):
        co, uv, pr, wa, ch, mt = [], [], [], [], [], []; by = {}
        for q in s.st: by.setdefault(id(q[0]), (q[0], []))[1].append(q)
        for tp, L in by.values():
            O = np.array([q[1] for q in L], float); B = np.array([[q[2], q[3], q[4]] for q in L], float); n = len(tp.co)
            co.append((np.einsum('vk,skj->svj', tp.co, B)+O[:, None]).reshape(-1, 3)); uv.append(np.tile(tp.uv, (len(L), 1))); pr.append(np.repeat([q[5] for q in L], n))
            wa.append(np.repeat(np.array([q[6] for q in L], float), n, axis=0)); ch.append(np.repeat([q[7] for q in L], n)); mt.append(np.tile(tp.mat, len(L)))
        co, uv, pr, wa, ch, mt = (np.concatenate(k) for k in (co, uv, pr, wa, ch, mt)); o = quads(name, co, mats, mt)
        fattr(o.data, 'rest', 'FLOAT_VECTOR', co); fattr(o.data, 'dat', 'FLOAT_COLOR', np.column_stack([uv, pr, np.ones(len(co))])); fattr(o.data, 'wa', 'FLOAT_COLOR', wa); return o, co, ch
def fattr(me, name, ty, a):
    q = me.attributes.get(name) or me.attributes.new(name, ty, 'POINT'); q.data.foreach_set({'FLOAT': 'value', 'FLOAT_VECTOR': 'vector', 'FLOAT_COLOR': 'color'}[ty], np.asarray(a, np.float32).ravel())
def quads(name, co, mats, mt=None):
    n = len(co)//4; me = bpy.data.meshes.new(name); me.vertices.add(4*n); me.loops.add(4*n); me.polygons.add(n); me.vertices.foreach_set('co', np.asarray(co, np.float32).ravel())
    me.loops.foreach_set('vertex_index', np.arange(4*n, dtype=np.int32)); me.polygons.foreach_set('loop_start', np.arange(0, 4*n, 4, dtype=np.int32))
    for m in mats: me.materials.append(m)
    if mt is not None: me.polygons.foreach_set('material_index', np.asarray(mt, np.int32))
    me.update(calc_edges=True); o = bpy.data.objects.new(name, me); s.collection.objects.link(o); return o
def tris(name, co, f, m):
    me = bpy.data.meshes.new(name); me.vertices.add(len(co)); me.loops.add(f.size); me.polygons.add(len(f)); me.vertices.foreach_set('co', np.asarray(co, np.float32).ravel())
    me.loops.foreach_set('vertex_index', f.astype(np.int32).ravel()); me.polygons.foreach_set('loop_start', np.arange(0, f.size, f.shape[1], dtype=np.int32)); me.materials.append(m)
    me.update(calc_edges=True); o = bpy.data.objects.new(name, me); s.collection.objects.link(o); return o
KEYS6 = [(c, r, d) for c in range(COLS) for r in range(ROWS) if on('6', c, r) for d in range(DEP)]

def tower(ch, cx, name, seed, frac, wmat, chunks=False):
    rr = random.Random(seed); b = Build(); id6 = {k: i for i, k in enumerate(KEYS6)}; ux, uy, uz = np.eye(3); STY = ('wide', 'mid', 'wide')
    def win(k=1.):
        l = rr.random() < frac*k; br = rr.choice((.35, .55, .8, 1., 1.25, 1.6)) if l else 0;
        if ch == '7' and l: br = rr.uniform(.9, 1.7)
        return (br, rr.random()**1.3, rr.random(), rr.random())
    for c in range(COLS):
        for r in range(ROWS):
            if not on(ch, c, r): continue
            x0 = cx+(c-COLS/2)*C; z = r*C; cid = lambda d: id6[c, r, d] if chunks else -1; pr = lambda: rr.random()
            ty = STY[c % 3]; q = rr.random()                                      # front
            if r > 0 and r % 2 and c % 3 == 1 and q < .20: ty = 'balc'
            elif r > 0 and q < .035: ty = 'bars'
            elif q > .94: ty = 'ac'
            elif q > .915: ty = 'blank'
            b.put(TP[ty], (x0, -6, z), ux, uz, -uy, pr(), win(), cid(0)); b.put(TP['blank' if rr.random() < .4 else 'mid'], (x0+3, 6, z), -ux, uz, uy, pr(), win(), cid(3))
            if chunks: b.put(BACK, (x0, -6, z), ux, uz, -uy, pr(), ch=cid(0)); b.put(BACK, (x0+3, 6, z), -ux, uz, uy, pr(), ch=cid(3))
            for sx, dc in ((-1, -1), (1, 1)):                                     # side walls
                if on(ch, c+dc, r): continue
                for d in range(DEP):
                    ty = 'narr' if d in (1, 2) and rr.random() < .55 else 'blank'; y0 = -6+d*C
                    o_, u_ = ((x0, y0+3, z), -uy) if sx < 0 else ((x0+3, y0, z), uy); b.put(TP[ty], o_, u_, uz, ux*sx, pr(), win(.7), cid(d))
                    if chunks: b.put(BACK, o_, u_, uz, ux*sx, pr(), ch=cid(d))
            for d in range(DEP):                                                  # ceilings, roofs, insides
                y0 = -6+d*C
                if not on(ch, c, r-1) and r > 0: b.put(TP['blank'], (x0, y0+3, z), ux, -uy, -uz, pr(), ch=cid(d))
                if not on(ch, c, r+1): b.put(SNOWTOP, (x0, y0, z+3), ux, uy, uz, pr(), ch=cid(d))
                if not on(ch, c, r+1):
                    if d == 0: b.put(PARA, (x0, -6, z+3), ux, uz, -uy, pr(), ch=cid(d))
                    if d == 3: b.put(PARA, (x0+3, 6, z+3), -ux, uz, uy, pr(), ch=cid(d))
                    if not on(ch, c-1, r): b.put(PARA, (x0, y0+3, z+3), -uy, uz, -ux, pr(), ch=cid(d))
                    if not on(ch, c+1, r): b.put(PARA, (x0+3, y0, z+3), uy, uz, ux, pr(), ch=cid(d))
                    if r == ROWS-1 and d in (1, 2) and rr.random() < .22: b.put(ROOFBOX[rr.randrange(3)], (x0, y0, z+3), ux, uy, uz, pr(), ch=cid(d))
                if chunks: b.put(INS[rr.randrange(len(INS))], (x0, y0, z), ux, uy, uz, pr(), ch=cid(d))
    ms = list(MATS); ms[I_W] = wmat; return b.mesh(name, ms)
def simple(fn): t = Tpl(); fn(t); return t.done()
SNOWTOP = simple(lambda t: t.q(I_S, [(0, 0, .02), (3, 0, .02), (3, 3, .02), (0, 3, .02)]))
PARA = simple(lambda t: t.box(I_C, (0, 0, -.25), (3, .55, .06), top=I_S))
ROOFBOX = [simple(lambda t, k=k: t.box(I_C, (.4, .5, 0), (2.4, 2.2, k), top=I_C)) for k in (1.1, 1.7, 1.3)]
print('building the towers', flush=True)
tower('2', X[0], 'tower1', 31, .52, MW); tower('0', X[1], 'tower2', 32, .52, MW); tower('2', X[2], 'tower3', 33, .52, MW)
o6, rest6, cid6 = tower('6', X[3], 'tower6', 34, .52, MW6, True); o7, _, _ = tower('7', X[3], 'tower7', 35, .94, MW7)

# ================================================================== falling pieces, debris, rubble
F = np.load(f'{CACHE}/fall.npz'); PF, TF = F['P'], F['T']
if [tuple(k) for k in F['keys']] != KEYS6: die('cache/fall.npz does not match the tower, bake again')
loc6 = rest6-PF[0][cid6][:, :3, 3]
nd = len(F['size']); rd = np.random.default_rng(4)
cube = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], float)*.5; CF = np.array([(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
kd = F['kind']; DS = np.where(kd == 0, np.minimum(F['size']*.74, .95), F['size']); asp = np.where((kd == 0)[:, None], np.column_stack([rd.uniform(.6, 1.35, nd), rd.uniform(.16, .55, nd), rd.uniform(.5, 1.1, nd)]), np.where((kd == 1)[:, None], np.column_stack([rd.uniform(.7, 1.2, nd), np.full(nd, .16), rd.uniform(.6, 1.1, nd)]), np.column_stack([rd.uniform(.5, 1.2, nd), np.full(nd, .06), rd.uniform(.5, 1.2, nd)])))
shp = (cube[None]+rd.uniform(-.24, .24, (nd, 8, 3)))*(asp*DS[:, None])[:, None]
MDB = [mat_plain('shards', (.185, .172, .155), noise=.45, scale=1.), mat_plain('glass', (.05, .055, .06), .75, .12)]
odeb = tris('debris', shp.reshape(-1, 3), (CF[None]+8*np.arange(nd)[:, None, None]).reshape(-1, 4), MDB[0]); odeb.data.materials.append(MDB[1]); odeb.data.polygons.foreach_set('material_index', np.repeat((kd == 2).astype(np.int32), 6)); fattr(odeb.data, 'rest', 'FLOAT_VECTOR', rd.uniform(0, 99, (nd, 3)).repeat(8, 0))
def spinrot(ax, an):
    c, s_ = np.cos(an)[:, None, None], np.sin(an)[:, None, None]; K = np.zeros((len(ax), 3, 3)); K[:, 0, 1], K[:, 0, 2], K[:, 1, 0], K[:, 1, 2], K[:, 2, 0], K[:, 2, 1] = -ax[:, 2], ax[:, 1], ax[:, 2], -ax[:, 0], -ax[:, 1], ax[:, 0]
    return np.eye(3)*c+s_*K+(1-c)*ax[:, :, None]*ax[:, None, :]
def moved(o, co, vel): o.data.vertices.foreach_set('co', np.asarray(co, np.float32).ravel()); fattr(o.data, 'velocity', 'FLOAT_VECTOR', vel); o.data.update()

def rubble():
    Z = np.load(f'{CACHE}/rubble.npz'); V, Fc, rs = [], [], []; n = 0; rr = np.random.default_rng(8)
    MR = NT('rubble'); P = MR.attr('rest').outputs['Vector']; k = MR.noise(P, .9, 3, .6); c = MR.mix(MR.ss(.3, .7, MR.noise(P, .17, 2)), (.17, .155, .138), (.31, .288, .26)); MR = MR.end(MR.dif(MR.vm('SCALE', c, MR.ss(.25, .75, k, .6, 1.25))))
    me = bpy.data.meshes.new('rubble')
    for M_, (sd, w, d, t) in zip(Z['M'], Z['spec']):
        v, f = plate(random.Random(int(sd)), w, d, t); v = np.array(v)@M_[:3, :3].T+M_[:3, 3]; V.append(v); Fc += [tuple(i+n for i in q) for q in f]; n += len(v); rs.append(np.repeat(rr.uniform(0, 40, (1, 3)), len(v), 0)+v)
    m = 2600; xy = np.column_stack([rr.normal(67, 12, 9*m), rr.normal(-9, 6.5, 9*m)]); h = mound(xy[:, 0], xy[:, 1]); ok = (rr.random(9*m) < .06+h/2.2) & (xy[:, 0] > 44) & ~((xy[:, 0] > 77) & (xy[:, 0] < 88) & (xy[:, 1] > -6.4)); xy, h = xy[ok][:m], np.maximum(h[ok][:m], 0)
    sz = np.minimum(.22*(1/(1-rr.random(len(xy))*.97))**.5, 1.1); q = (cube[None]+rr.uniform(-.2, .2, (len(xy), 8, 3)))*sz[:, None, None]*rr.uniform(.4, 1.1, (len(xy), 1, 3))
    ax = rr.normal(0, 1, (len(xy), 3)); ax /= np.linalg.norm(ax, axis=1)[:, None]; q = np.einsum('nij,nkj->nki', spinrot(ax, rr.uniform(0, 3, len(xy))), q)+np.column_stack([xy, h+sz*.12])[:, None]
    V.append(q.reshape(-1, 3)); Fc += (CF[None]+8*np.arange(len(xy))[:, None, None]+n).reshape(-1, 4).tolist(); rs.append(q.reshape(-1, 3)); n += 8*len(xy)
    V = np.concatenate(V); me.from_pydata(V.tolist(), [], Fc); me.materials.append(MR); fattr(me, 'rest', 'FLOAT_VECTOR', np.concatenate(rs)); o = bpy.data.objects.new('rubble', me); s.collection.objects.link(o)
    xs, ys = np.arange(36, 104, .3), np.arange(-34, 16, .3); gx, gy = np.meshgrid(xs, ys); gz = mound(gx, gy)+rr.normal(0, .05, gx.shape); w = len(xs); i = (np.arange(len(ys)-1)[:, None]*w+np.arange(w-1)[None]).ravel(); co = np.stack([gx, gy, gz], -1).reshape(-1, 3)
    og = tris('mound', co, np.column_stack([i, i+1, i+w+1, i+w]), MR); fattr(og.data, 'rest', 'FLOAT_VECTOR', co)
    ps = []; bars = Build(); tb = simple(lambda t: (t.q(I_B, [(0, 0, 0), (.05, 0, 0), (.05, 1, 0), (0, 1, 0)]), t.q(I_B, [(0, 0, 0), (0, 0, .05), (0, 1, .05), (0, 1, 0)])))
    for j in range(170):                                                       # bent steel sticking out
        M_ = Z['M'][rr.integers(len(Z['M']))]; p = M_[:3, 3]+rr.uniform(-.6, .6, 3); d = rr.normal(0, 1, 3); d[2] = abs(d[2])*.8+.2; d /= np.linalg.norm(d); sd = np.cross(d, [0, 1, .1]); sd /= np.linalg.norm(sd); L = rr.uniform(.8, 2.2)
        for q in range(3): d2 = d+rr.normal(0, .25, 3); bars.put(tb, p, sd, d2*L/3, np.cross(sd, d2)); p = p+d2*L/3
    ob, _, _ = bars.mesh('rubblesteel', MATS); return [o, og, ob]
orub = rubble()

# ================================================================== the square
def lattice(n, seed): return np.random.default_rng(seed).random((n, n)).astype(np.float32)
LT = [lattice(256, 100+i) for i in range(12)]
def vnoise(x, y, L):
    i, j = np.floor(x), np.floor(y); u, v = x-i, y-j; u, v = u*u*(3-2*u), v*v*(3-2*v); i, j = i.astype(int) & 255, j.astype(int) & 255; i1, j1 = (i+1) & 255, (j+1) & 255
    return (L[j, i]*(1-u)+L[j, i1]*u)*(1-v)+(L[j1, i]*(1-u)+L[j1, i1]*u)*v
def fbm(x, y, f, o, k=0, g=.5): return sum(vnoise(x*f*2.03**i+17*i, y*f*2.03**i+31*i, LT[(i+k) % 12])*g**i for i in range(o))/sum(g**i for i in range(o))
def ground():
    nr, nc = 1050, 620; d = 24*np.exp(np.linspace(0, math.log(1700/24), nr)); a = np.linspace(-.52, .52, nc); D, Q = np.meshgrid(d, a, indexing='ij'); x = D*Q; y = D-322
    m = .30*fbm(x*.5, y, .035, 3)+.34*fbm(x*.7, y, .15, 4, 3, .6)+.36*fbm(x, y, .75, 5, 5, .68); pud = fbm(x*.6, y, .028, 3, 7)
    m = m-.16*np.clip((pud-.50)*5, 0, 1)+.05*np.clip((y+40)/60, 0, 1); near = np.clip(1-(D-24)/150, 0, 1)
    sn = np.clip((m-.485)/.04, 0, 1); lump = fbm(x, y, 2.6, 3, 2)*.6+fbm(x, y, 9., 2, 4)*.4; z = sn*(.02+.13*lump)*(.35+.65*near)+(.006*fbm(x, y, 5., 2, 6)*(1-sn))
    co = np.stack([x, y, z], -1).reshape(-1, 3); i = (np.arange(nr-1)[:, None]*nc+np.arange(nc-1)[None]).ravel()
    t = NT('ground'); G = t.n('NewGeometry').outputs['Position']; at = t.attr('g'); sm_, pu, lu = t.sep(at.outputs['Color']); f1 = t.noise(G, 7., 3, .65); f2 = t.noise(G, 1.4, 3, .6)
    snow = t.ss(.0, .05, t.add(t.sub(sm_, .485), t.mul(.15, t.sub(f1, .5)))); puddle = t.ss(.50, .56, t.add(pu, t.mul(.05, t.sub(f2, .5))))
    dst = t.mul(t.val('DUSTY', 0.), t.ss(62., 12., t.vm('LENGTH', t.vm('MULTIPLY', t.vm('SUBTRACT', G, (70, -6, 0)), (.8, 1., 0))))); dst = t.mul(dst, t.ss(.25, .6, f2, .55, 1.))
    rip = t.noise(t.vm('MULTIPLY', G, (1., .55, 1.)), 2.3, 2, .55); nr1 = t.bump(rip, .5, .010); nr2 = t.bump(t.add(t.mul(f1, .6), t.noise(G, 30., 2)), .55, .012)
    asph = t.mix(f2, (.010, .0105, .012), (.024, .024, .026)); wet = t.adds(t.dif(asph, nr2), t.glo((.25, .25, .26), t.add(.13, t.mul(.16, f1)), nr2))
    fr = t.n('Fresnel'); fr.inputs[0].default_value = 1.33; t.put(fr.inputs['Normal'], nr1); water = t.mixs(t.m1('MINIMUM', t.add(fr.outputs[0], .02), 1.), t.dif((.006, .0065, .008)), t.glo((.95, .95, .95), .035, nr1))
    fr2 = t.n('Fresnel'); fr2.inputs[0].default_value = 1.45; t.put(fr2.inputs['Normal'], nr2); wet = t.mixs(t.mul(fr2.outputs[0], .8), t.dif(asph, nr2), t.glo((.9, .9, .9), t.add(.12, t.mul(.18, f1)), nr2))
    sc = t.mix(t.ss(.3, .7, f2), (.40, .43, .49), (.66, .69, .74)); sc = t.mix(t.ss(.12, .0, t.sub(sm_, .485)), sc, (.26, .28, .32)); snb = t.dif(t.mix(dst, sc, (.20, .185, .165)), t.bump(t.noise(G, 9., 4, .72), .9, .05))
    g = t.mixs(puddle, wet, water); g = t.mixs(t.mul(dst, .75), g, t.dif((.13, .12, .108))); M_ = t.end(t.haze(t.mixs(snow, g, snb)))
    o = tris('ground', co, np.column_stack([i, i+1, i+nc+1, i+nc]), M_); fattr(o.data, 'g', 'FLOAT_COLOR', np.stack([m, pud, lump, np.ones_like(m)], -1).reshape(-1, 4)); o.data.polygons.foreach_set('use_smooth', np.ones(len(i), bool)); return M_
MG = ground()

def city():
    rr = random.Random(9); W_ = Tpl(); W_.q(0, [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], [(0, 0), (1, 0), (1, 1), (0, 1)]); W_.done(); bx = Tpl(); bx.box(1, (0, 0, 0), (1, 1, 1), top=2); bx.done()
    w = NT('cityglow'); a = w.attr('wa'); r, g, b_ = w.sep(a.outputs['Color']); MW_ = w.end(w.haze(w.emi(w.mix(g, (1., .52, .20), (1., .82, .58)), w.mul(r, .7)), col=(.013, .019, .037), near=300, far=950, top=.6))
    q = NT('cityblock'); P = q.attr('rest').outputs['Vector']; MB_ = q.end(q.haze(q.dif(q.mix(q.noise(P, .12, 2), (.032, .032, .035), (.070, .068, .068))), col=(.013, .019, .037), near=300, far=850, top=.9)); S_ = NT('citysnow'); S_ = S_.end(S_.haze(S_.dif((.4, .43, .48)), col=(.013, .019, .037), near=300, far=850, top=.9))
    b = Build(); ux, uy, uz = np.eye(3); xs = -300.
    rows = [(135, 190, 36), (195, 245, 34), (250, 300, 34)]
    for y0, y1, n in rows:
        for i in range(n):
            wd = rr.uniform(16, 40); h = rr.choice((14, 17, 20, 26, 26, 29, 38, 48))*rr.uniform(.94, 1.); x = -290+580*(i+rr.random())/n; y = rr.uniform(y0, y1); dp = 13; b.put(bx, (x, y, 0), ux*wd, uz*h, -uy*dp+0*uz, rr.random())
            nx, nz = int(wd//3.1), int(h//2.9); fr = rr.uniform(.08, .26)
            for c in range(nx):
                for r_ in range(nz):
                    on_ = rr.random() < fr; b.put(W_, (x+.9+c*3.1, y-dp-.05, 1.1+r_*2.9), ux*1.25, uz*1.2, -uy, 0, (rr.uniform(.25, 1.1)**1.5 if on_ else .012, rr.random(), 0, 0))
            for _ in range(rr.randint(0, 3)): q0 = rr.uniform(0, wd-4); b.put(bx, (x+q0, y-3, h), ux*rr.uniform(1.5, 4), uz*rr.uniform(1.2, 3), -uy*4, rr.random())
    b.mesh('city', [MW_, MB_, S_]); lp = NT('lamps'); lp = lp.end(lp.emi((1., .58, .24), 9.)); L = []
    for i in range(84): L.append((rr.uniform(-250, 250), rr.choice((60, 84, 118, 124, 150, 210)), rr.uniform(5.5, 8)))
    L = np.array(L); oc = np.array([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]], float)*.24
    tris('streetlamps', (L[:, None]+oc).reshape(-1, 3), (OCT[None]+6*np.arange(len(L))[:, None, None]).reshape(-1, 3), lp)
OCT = np.array([(0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)]); OCTV = np.array([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]], float)
city()

# ================================================================== sky and light
def sky():
    t = NT('sky', True); g = t.n('NewGeometry').outputs['Incoming']; d = t.vm('SCALE', g, -1.); x, y, z = t.sep(d); zz = t.m1('MAXIMUM', z, 0.)
    c = t.mix(t.ss(.0, .62, zz), (.0125, .0225, .052), (.0030, .0070, .0215)); c = t.mix(t.ss(.16, .0, zz, 0., .55), c, (.030, .031, .044))
    k = t.m1('DIVIDE', 1., t.add(zz, .14)); p = t.comb(t.mul(x, k), t.mul(y, k), t.val('DRIFT', 0.)); n = t.noise(p, 1.15, 5, .58); n2 = t.noise(p, .42, 2)
    cl = t.mul(t.ss(.44, .72, t.add(t.mul(n, .65), t.mul(n2, .38))), t.ss(.75, .1, zz, .35, 1.)); c = t.mix(t.mul(cl, .85), c, (.030, .036, .057)); lp = t.n('LightPath')
    vis = t.n('Background'); t.put(vis.inputs[0], c); amb = t.n('Background'); t.put(amb.inputs[0], t.mix(t.ss(-.1, .7, z), (.040, .042, .054), (.030, .040, .068))); amb.inputs[1].default_value = 1.
    q = t.m1('MAXIMUM', lp.outputs['Is Camera Ray'], lp.outputs['Is Glossy Ray']); t.t.links.new(t.mixs(q, amb.outputs[0], vis.outputs[0]), t.out.inputs[0]); t.m.cycles.sampling_method = 'MANUAL'; t.m.cycles.sample_map_resolution = 128; return t.m
s.world = WD = sky()
def light(name, ty, loc, energy, col, size=0.):
    l = bpy.data.lights.new(name, ty); l.energy = energy; l.color = col; o = bpy.data.objects.new(name, l); o.location = loc; s.collection.objects.link(o)
    if ty == 'POINT': l.shadow_soft_size = size
    o.visible_camera = False; o.visible_glossy = False; return o
sun = light('key', 'SUN', (0, 0, 50), 1.75, (1., .955, .90)); sun.data.angle = math.radians(16); sun.rotation_euler = Vector(tuple(KEYDIR)).to_track_quat('Z', 'Y').to_euler()
def area(name, x, z, w, h, e):                 # the windows of a tower light the snow in front of it
    o = light(name, 'AREA', (x, -6.8, z), e, (1., .68, .36)); o.data.shape = 'RECTANGLE'; o.data.size = w; o.data.size_y = h; o.rotation_euler = (math.radians(-90), 0, 0); return o
for i in range(3): area(f'glow{i}', X[i], 40, 34, 78, 5200)
G7 = [area('g7a', X[3]+13.5, 40, 8.5, 78, 0), area('g7b', X[3], 85.5, 34, 8.5, 0)]
G6 = area('g6', X[3], 40, 34, 78, 5200)
POOL = [light(f'flash{i}', 'POINT', (0, 0, -50), 0, (1, .52, .2), 1.6) for i in range(6)]; SHL = [light(f'shell{i}', 'POINT', (0, 0, -50), 0, (1, 1, 1), 13.) for i in range(4)]
GLI = [light(f'glint{i}', 'POINT', (0, 0, -50), 0, (1, 1, 1), 30.) for i in range(4)]
for o in GLI: o.visible_glossy, o.visible_diffuse = True, False      # weak glints of the bursts in the wet ground
def setlight(o, loc, e, col=None):
    o.hide_render = e <= 1.; o.data.energy = e; o.location = loc
    if col is not None: o.data.color = col

# ================================================================== drones, snow, fireworks
def digitpath(n):
    a = lambda cx, cy, r, a0, a1, k=14, ry=None: [(cx+r*math.cos(math.radians(a0+(a1-a0)*i/k)), cy+(ry or r)*math.sin(math.radians(a0+(a1-a0)*i/k))) for i in range(k+1)]
    return {5: [(.62, 1.), (.08, 1.), (.02, .56)]+a(.32, .31, .34, 118, -140, 20, .31), 4: [(.50, 0), (.50, 1.), (.0, .30), (.70, .30)], 3: a(.32, .745, .30, 150, -78, 16, .255)+a(.32, .27, .35, 78, -150, 18, .27),
            2: a(.33, .70, .32, 165, -25, 16, .30)+[(.02, .0), (.68, .0)], 1: [(.12, .80), (.38, 1.), (.38, 0.)]}[n]
ND = 46
def digitdots(n):
    P = np.array(digitpath(n)); sg = np.linalg.norm(np.diff(P, axis=0), axis=1); L = np.concatenate([[0], np.cumsum(sg)]); u = (np.arange(ND)+.5)/ND*L[-1]; i = np.clip(np.searchsorted(L, u)-1, 0, len(sg)-1); k = ((u-L[i])/sg[i])[:, None]
    q = P[i]*(1-k)+P[i+1]*k; t = (P[i+1]-P[i])/sg[i][:, None]; nrm = np.column_stack([-t[:, 1], t[:, 0]]); q = q+nrm*(np.where(np.arange(ND) % 2, .036, -.036))[:, None]
    mid = (P.max(0)+P.min(0))/2; q = (q-[mid[0], .5])*25; return np.column_stack([q[:, 0], np.zeros(ND), 130+q[:, 1]])
DOTS = {n: digitdots(n) for n in range(1, 6)}; md = NT('drone'); md = md.end(md.emi((1., .56, .21), 20.)); odr = tris('drones', np.zeros((ND*6, 3)), (OCT[None]+6*np.arange(ND)[:, None, None]).reshape(-1, 3), md); jit = np.random.default_rng(3).uniform(0, 6.3, (ND, 3))
def drones(t):
    n = 5-int(t); u = t-int(t); p = DOTS[n].copy()
    if n < 5: k = np.clip((u-.004*np.arange(ND)*.8)/.24, 0, 1)[:, None]; k = k*k*(3-2*k); p = DOTS[n+1]*(1-k)+p*k; p[:, 1] += 5*np.sin(k[:, 0]*math.pi)*np.sin(jit[:, 0])
    return p+.12*np.sin(jit+t*np.array([1.3, 1.1, 1.7]))
NS = 4200; rs = np.random.default_rng(6); sd = 4.5+125*rs.random(NS)**1.15; sx = rs.uniform(-.42, .42, NS)*sd; sz_ = rs.random(NS)*(.95*sd+8); sr = np.maximum(.0105, sd*.00034)*rs.uniform(.6, 1.5, NS); sv = np.column_stack([rs.normal(-.9, .35, NS), rs.normal(0, .3, NS), -rs.uniform(1.1, 2.1, NS)])
ms = NT('flakes'); ms = ms.end(ms.adds(ms.dif((.30, .31, .34)), ms.emi((.8, .88, 1.), .012))); osn = tris('snowfall', np.zeros((NS*6, 3)), (OCT[None]+6*np.arange(NS)[:, None, None]).reshape(-1, 3), ms); osn.visible_shadow = False; osn.visible_glossy = False
def snowfall(t, cy):
    H_ = .95*sd+8; W_ = .84*sd; z = (sz_+sv[:, 2]*t) % H_; x = (sx+W_/2+sv[:, 0]*t) % W_-W_/2; sway = .25*np.sin(t*1.4+sx*9); p = np.column_stack([x+sway, cy+sd+sv[:, 1]*t*.3, z]); moved(osn, p[:, None]+OCTV*sr[:, None, None], np.repeat(sv*2.2, 6, 0))

MR_, SEG_ = 1700, 22                       # glowing trails: thin ribbons that face the camera
mr = NT('trail'); ac = mr.attr('col'); mr = mr.end(mr.emi(ac.outputs['Color'], ac.outputs['Alpha'])); qi = np.arange(MR_)[:, None]*(SEG_*2)+np.arange(SEG_-1)[None]*2; otr = tris('trails', np.zeros((MR_*SEG_*2, 3)), np.stack([qi, qi+1, qi+3, qi+2], -1).reshape(-1, 4), mr); otr.visible_shadow = False; otr.visible_diffuse = False
NG = 6000; QD = np.array([[-1, 0, -1.3], [1, 0, -1.3], [1, 0, 1.3], [-1, 0, 1.3]], float); ogl = quads('glitter', np.zeros((NG*4, 3)), [mr]); ogl.visible_shadow = False; ogl.visible_diffuse = False
STAR = []
for i, (ts, x, y, z, r, col, kind) in enumerate(shells()):
    g = np.random.default_rng(500+i); wil = kind == 'willow'; n = 230 if wil else 190; j = np.arange(n)+.5; ph = np.arccos(1-2*j/n); th = math.pi*(1+5**.5)*j+g.random()*6; d = np.column_stack([np.cos(th)*np.sin(ph), np.sin(th)*np.sin(ph), np.cos(ph)])+g.normal(0, .085, (n, 3))
    STAR.append(dict(t=ts, c=np.array([x, y, z], float), v=d*r*np.clip(g.normal(1, .10, n)-.45*(g.random(n) < .22)*g.random(n), .3, 1.3)[:, None], k=1.9 if wil else 2.5, life=g.uniform(1.9, 2.9, n) if wil else g.uniform(1.1, 1.75, n), tr=1.05 if wil else .5, col=np.array(col), wil=wil, g=17. if wil else 12., seed=g.random((n, 4))))
SPK = []
for i, (tc, x, y, z, sz) in enumerate(charges()):
    g = np.random.default_rng(900+i); n = 34 if z < 10 else 16; d = g.normal(0, 1, (n, 3)); d[:, 1] = -abs(d[:, 1]); d[:, 2] = d[:, 2]*.7+.35; d /= np.linalg.norm(d, axis=1)[:, None]
    SPK.append(dict(t=tc, c=np.array([x, y-.3, z]), v=d*g.uniform(3, 17, n)[:, None]*sz, k=3.2, life=g.uniform(.12, .5, n), tr=.05, col=np.array((1., .50, .16)), wil=False, g=9.8, seed=g.random((n, 4)), sp=True))
def trails(t, cam):
    P, Cc, Wd = [], [], []
    def emit(S_, t_):
        tau = t_-S_['t']; L = S_['life']; ok = (tau > 0) & (tau < L)
        if not ok.any(): return
        v, L, sd_ = S_['v'][ok], L[ok], S_['seed'][ok]; a = np.linspace(0, 1, SEG_)[None]; tt = np.maximum(tau-a*S_['tr']*min(1., .25+tau), 0.)  # (n, seg)
        e = 1-np.exp(-S_['k']*tt); p = S_['c']+v[:, None]*e[..., None]*(1 if not S_.get('sp') else 1/S_['k']*1.6); p = p.copy(); p[..., 2] -= S_['g']/S_['k']*(tt-e/S_['k'])
        f = np.clip(1-tau/L, 0, 1)[:, None]; tw = .55+.45*np.sin(sd_[:, :1]*60+t_*55+a*22*sd_[:, 1:2]); young = math.exp(-tau/.28); dash = np.sin(sd_[:, 2:3]*40+tt*(38+50*sd_[:, 3:4]))*.5+.5; b = (.18+1.5*dash**3)*(f**.8)*np.exp(-a*(2.6 if S_['wil'] else 3.2))*(1 if tau < .5 else tw)*(5.2+7*young)*(1.25 if S_['wil'] else 1.)
        if S_.get('sp'): b = f*np.exp(-a*1.5)*16
        hot = np.clip(.75*young+.25*f*(1-a), 0, 1)[..., None]; cc = S_['col']*(1-hot)+np.array([1., .88, .66])*hot; cc = cc*np.stack([np.ones_like(a), 1-.32*a, 1-.6*a], -1); w = (.12 if S_.get('sp') else .070)*(1-.5*a)*np.ones((len(v), 1))
        P.append(p); Cc.append(np.concatenate([np.broadcast_to(cc, p.shape), b[..., None]], -1)); Wd.append(w)
    for q in STAR: emit(q, t)
    if 5 <= t < 6.6: [emit(q, t) for q in SPK]
    for q in STAR:                                                            # the shell climbing before it bursts
        u = q['t']-t
        if 0 < u < .75 and t > 11.2:
            a = np.linspace(0, 1, SEG_); y = u+a*.16; p = np.column_stack([q['c'][0]+y*3, np.full(SEG_, q['c'][1]), q['c'][2]-y*(58+26*y)]); P.append(p[None]); Cc.append(np.concatenate([np.tile([1., .66, .34], (SEG_, 1)), (2.6*np.exp(-a*2.5))[:, None]], 1)[None]); Wd.append(np.full((1, SEG_), .16))
    co = np.zeros((MR_, SEG_, 2, 3)); co[..., 2] = -60; cl = np.zeros((MR_, SEG_, 2, 4)); n = 0
    if P:
        p, c_, w = np.concatenate(P)[:MR_], np.concatenate(Cc)[:MR_], np.concatenate(Wd)[:MR_]; n = len(p); d = np.gradient(p, axis=1); vw = p-np.array(cam); sd_ = np.cross(d, vw); sd_ /= np.maximum(np.linalg.norm(sd_, axis=-1, keepdims=True), 1e-6)
        co[:n, :, 0] = p-sd_*w[..., None]; co[:n, :, 1] = p+sd_*w[..., None]; cl[:n] = c_[:, :, None]
    G_, GC, GW = [], [], []                                                   # glitter: sparks left behind, sinking and going out
    for q in STAR:
        tau = t-q['t']
        if not 0 < tau < 3.4: continue
        g = np.random.default_rng(int(q['t']*1000)); n2 = 5*len(q['v']); i = np.repeat(np.arange(len(q['v'])), 5); te = g.uniform(.12, 1.7, n2)*np.where(q['wil'], 1.25, .8); lf = g.uniform(.35, 1.2, n2)*np.where(q['wil'], 1.35, 1.); ag = tau-te; ph = g.random((n2, 2)); dr = g.normal(0, 1.6, (n2, 3))
        ok = (ag > 0) & (ag < lf) & (te < q['life'][i]); i, te, ag, lf, ph, dr = i[ok], te[ok], ag[ok], lf[ok], ph[ok], dr[ok]
        if not len(i): continue
        e = 1-np.exp(-q['k']*te); p = q['c']+q['v'][i]*e[:, None]+dr*ag[:, None]; p[:, 2] -= q['g']/q['k']*(te-e/q['k'])+4.2*ag; f = 1-ag/lf; tw = np.clip(np.sin(ph[:, 0]*6.3+t*(40+50*ph[:, 1]))*1.6, 0, 1)
        G_.append(p); GC.append(np.column_stack([q['col']*[1, .85, .7]*(1-.4*f[:, None])+np.array([1, .8, .5])*.4*f[:, None], f**1.4*(.25+tw)*8])); GW.append(.055+.05*ph[:, 1])
    c2 = np.zeros((NG, 4, 3)); c2[..., 2] = -60; l2 = np.zeros((NG, 4, 4))
    if G_: p, c_, w = np.concatenate(G_)[:NG], np.concatenate(GC)[:NG], np.concatenate(GW)[:NG]; m = len(p); c2[:m] = p[:, None]+QD[None]*w[:, None, None]; l2[:m] = c_[:, None]
    ogl.hide_render = not G_; ogl.data.vertices.foreach_set('co', c2.astype(np.float32).ravel()); fattr(ogl.data, 'col', 'FLOAT_COLOR', l2.reshape(-1, 4)); ogl.data.update()
    otr.hide_render = n == 0; otr.data.vertices.foreach_set('co', co.astype(np.float32).ravel()); fattr(otr.data, 'col', 'FLOAT_COLOR', cl.reshape(-1, 4)); otr.data.update()

# ================================================================== dust
mv = NT('dust'); de = mv.attr('density').outputs['Fac']; cd = mv.attr('Cd').outputs['Color']; ab = mv.n('VolumeAbsorption'); ab.inputs[0].default_value = (0, 0, 0, 1); mv.put(ab.inputs[1], de); mv = mv.end(vol=mv.adds(ab.outputs[0], mv.emi(cd, de)), quiet=False)
vd = bpy.data.volumes.new('dust'); odu = bpy.data.objects.new('dust', vd); s.collection.objects.link(odu); vd.materials.append(mv); vd.render.space = 'WORLD'; vd.render.step_size = .9

# ================================================================== camera and render settings
ca = bpy.data.cameras.new('cam'); cam = bpy.data.objects.new('cam', ca); s.collection.objects.link(cam); s.camera = cam; ca.sensor_fit = 'VERTICAL'; ca.sensor_height = 24; ca.lens = 27; ca.clip_end = 4000; ca.clip_start = .5
def campose(t):
    k = max(0., t-5); a = (.9*math.exp(-1.9*k)*(1-sm((k-1.6)/.4))) if t > 5 else 0.; a *= min(1., k/.05)
    sh = np.array([.62*math.sin(47*k)+.3*math.sin(83*k+1), .25*math.sin(39*k+2), .60*math.sin(59*k+.6)+.3*math.sin(97*k)])*a
    p = np.array([0, -318+16*sm(t/15), 7.])+sh; aim = np.array([0, 0, 76.])-1.5*sh*np.array([1, 0, 1]); return p, (Vector(tuple(aim-p))).to_track_quat('-Z', 'Y').to_euler()
for f in range(0, 362):
    p, e = campose(tsec(f)); cam.location = p; cam.rotation_euler = e; cam.keyframe_insert('location', frame=f); cam.keyframe_insert('rotation_euler', frame=f)
r = s.render; r.engine = 'CYCLES'; r.resolution_x, r.resolution_y, r.resolution_percentage = 864, 1080, SCALE; r.fps = FPS; r.use_motion_blur = True; r.motion_blur_shutter = .5; r.use_persistent_data = True
pr_ = bpy.context.preferences.addons['cycles'].preferences; pr_.compute_device_type = 'METAL'; pr_.get_devices(); gpu_ = [d for d in pr_.devices if d.type == 'METAL']
if not gpu_: die('no Metal GPU found')
for d in pr_.devices: d.use = d.type == 'METAL'
c = s.cycles; c.device = 'GPU'; c.samples = SPP; c.use_adaptive_sampling = True; c.adaptive_threshold = .025; c.adaptive_min_samples = 24; c.use_denoising = True; c.denoiser = 'OPENIMAGEDENOISE'; c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; c.denoising_use_gpu = True; c.denoising_prefilter = 'FAST'
c.max_bounces = 4; c.diffuse_bounces = 1; c.glossy_bounces = 2; c.transmission_bounces = 0; c.volume_bounces = 0; c.transparent_max_bounces = 6; c.caustics_reflective = False; c.caustics_refractive = False; c.sample_clamp_indirect = 3.; c.sample_clamp_direct = 0.; c.use_light_tree = True; c.volume_biased = True; c.volume_step_rate = 1.; c.volume_max_steps = 256; c.seed = 7; c.use_animated_seed = True
r.image_settings.file_format = 'OPEN_EXR'; r.image_settings.color_depth = '16'; r.image_settings.color_mode = 'RGB'; s.view_settings.view_transform = 'AgX'; s.view_settings.look = 'AgX - Medium High Contrast'; s.view_settings.exposure = float(os.environ.get('EXPO', .5)); r.film_transparent = False

def gauss(a, sg):
    pad = int(min(3*sg, 200)); b = np.pad(a, ((pad, pad), (pad, pad), (0, 0)), mode='edge'); fy = np.fft.fftfreq(b.shape[0])[:, None]; fx = np.fft.rfftfreq(b.shape[1])[None]; k = np.exp(-2*(math.pi*sg)**2*(fx*fx+fy*fy))[..., None]
    return np.fft.irfft2(np.fft.rfft2(b, axes=(0, 1))*k, s=b.shape[:2], axes=(0, 1))[pad:pad+a.shape[0], pad:pad+a.shape[1]].astype(np.float32)
def finish(f, exr, png):
    """lens glow, a little softness, grain, then AgX"""
    im = bpy.data.images.load(exr, check_existing=False); w, h = im.size; a = np.empty(w*h*4, np.float32); im.pixels.foreach_get(a); a = a.reshape(h, w, 4)[..., :3].copy(); bpy.data.images.remove(im)
    if not np.isfinite(a).all() or a.max() <= 0: die(f'frame {f} rendered empty or broken')
    k = h/1080; hi = np.minimum(np.maximum(a-.8, 0), 10); a = gauss(a, .42*k)+.10*gauss(hi, 2.2*k)+.050*gauss(hi, 8*k)+.022*gauss(hi, 30*k)+.008*gauss(hi, 90*k)
    g = np.random.default_rng(f); n = gauss(g.normal(0, 1, (h, w, 3)).astype(np.float32)*.55+g.normal(0, 1, (h, w, 1)).astype(np.float32)*.83, .62*k); n /= n.std(); a = np.maximum(a+n*(.0008+.015*np.sqrt(np.maximum(a, 0)*.18)), 0)
    q = np.ones((h, w, 4), np.float32); q[..., :3] = a; o = bpy.data.images.new('o', w, h, float_buffer=True); o.colorspace_settings.name = 'Linear Rec.709'; o.pixels.foreach_set(q.ravel()); st = r.image_settings; st.file_format = 'PNG'; st.color_depth = '8'; o.save_render(png, scene=s); bpy.data.images.remove(o); st.file_format = 'OPEN_EXR'; st.color_depth = '16'

# ================================================================== one frame
SW6, SW7, DUSTY, DRIFT = MW6.node_tree.nodes['SW'].outputs[0], MW7.node_tree.nodes['SW'].outputs[0], MG.node_tree.nodes['DUSTY'].outputs[0], WD.node_tree.nodes['DRIFT'].outputs[0]
def setup(f):
    t = tsec(f); s.frame_set(f); i = f-T0; swap = f >= SWAP; cp = campose(t)[0]; DRIFT.default_value = t*.004
    o6.hide_render = swap; o7.hide_render = not swap
    if not swap:
        M_ = PF[max(i, 0)]; m = M_[cid6]; p = np.einsum('nij,nj->ni', m[:, :3, :3], loc6)+m[:, :3, 3]
        if i > 0:
            a, b = PF[i-1][cid6], PF[min(i+1, len(PF)-1)][cid6]; v = (np.einsum('nij,nj->ni', b[:, :3, :3]-a[:, :3, :3], loc6)+b[:, :3, 3]-a[:, :3, 3])*FPS/2; gone = M_[:, 2, 3][cid6] < -2.2; p[gone] = (69, 0, -4); v[gone] = 0
        else: v = np.zeros_like(p)
        moved(o6, p, v)
    deb = 0 < i < min(len(TF)-1, 125); odeb.hide_render = not deb
    if deb:
        q = TF[i]; al = q[:, 2] > -2; v = np.where((al & (TF[i-1][:, 2] > -2))[:, None], (q-TF[i-1])*FPS, 0); co = np.einsum('nij,nkj->nki', spinrot(F['axis'], F['spin']*(t-F['t0']/FPS)), shp)*al[:, None, None]+q[:, None]; moved(odeb, co, np.repeat(v, 8, 0))
    for o in orub: o.hide_render = f < SWAP-15
    DUSTY.default_value = sm((t-6)/3); SW6.default_value = 1. if f < T0 else 0.; row = 90*(t-10.9)/.85 if t > 10.85 else -9; SW7.default_value = row+3
    odr.hide_render = t >= 5
    if t < 5: v = (drones(t+.5/FPS)-drones(max(0, t-.5/FPS)))*FPS*(1 if .02 < t % 1 < .98 else 0); moved(odr, drones(t)[:, None]+OCTV*.33, np.repeat(v, 6, 0))
    snowfall(t, cp[1]); trails(t, cp)
    ch = sorted([(flash(t-q[0])*q[4]**2, q) for q in charges()], key=lambda k: -k[0]) if t < 7 else []
    for j, o in enumerate(POOL): k, q = ch[j] if j < len(ch) else (0, (0,)*5); setlight(o, (q[1], q[2]-2.6, q[3]+.6), 41000*k)
    sh = sorted([(shell_light(t-q[0])*(q[4]/38)**2, q) for q in shells()], key=lambda k: -k[0])
    for j, o in enumerate(SHL): k, q = sh[j]; setlight(o, q[1:4], 1700000*k, q[5]); setlight(GLI[j], q[1:4], 190000*k, q[5])
    setlight(G6, G6.location, 5200. if f < T0 else 0.); setlight(G7[0], G7[0].location, 9000*min(1, max(0, row/80))); setlight(G7[1], G7[1].location, 4200*sm((row-78)/8))
    vp = f'{CACHE}/dust/{f:04d}.vdb'; odu.hide_render = f < T0
    if f >= T0 and not os.environ.get('NODUST'):
        if not os.path.exists(vp): die(f'cache/dust/{f:04d}.vdb is missing, run bake.py first')
        vd.filepath = vp
    elif f >= T0: odu.hide_render = True

print('scene ready', flush=True); T = []
for f in LIST:
    png = f'{OUT}/{f:04d}.png'
    if os.path.exists(png): print('skip', f, flush=True); continue
    t0 = time.time(); setup(f); exr = f'{OUT}/_{f:04d}.exr'; r.filepath = exr; bpy.ops.render.render(write_still=True)
    if not os.path.exists(exr): die(f'frame {f} was not rendered')
    t1 = time.time(); finish(f, exr, png); os.remove(exr); T.append(time.time()-t0); print(f'FRAME {f} {T[-1]:.1f}s (render {t1-t0:.1f})', flush=True)
if T: print(f'DONE {len(T)} frames, mean {np.mean(T):.1f}s, slowest {max(T):.1f}s', flush=True)
sys.stdout.flush(); os._exit(0)
