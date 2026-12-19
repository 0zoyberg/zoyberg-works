"""Plasticine materials, the studio, the Ice Age landscape, lights, the single camera and every keyframe."""
import bpy, bmesh, numpy as np
from math import sin, cos, pi, radians
from mathutils import Vector, Matrix
import bl, anatomy, timeline as TL
from sdf import Sph, Ell, Cone, chain, vnoise, rot_x, rot_z
from skeleton import solid
import body as BD

F32 = np.float32
SUN_AZ, SUN_EL = 197.0, 13.0
SUN_DIR = np.array([sin(radians(SUN_AZ)) * cos(radians(SUN_EL)), -cos(radians(SUN_AZ)) * cos(radians(SUN_EL)), sin(radians(SUN_EL))])


# ------------------------------------------------------------------ node helpers
class NT:
    def __init__(s, tree):
        s.t = tree; tree.nodes.clear()

    def new(s, typ, **kw):
        n = s.t.nodes.new(typ)
        for k, v in kw.items(): setattr(n, k, v)
        return n

    def set(s, sock, v):
        if isinstance(v, bpy.types.NodeSocket): s.t.links.new(v, sock)
        elif v is not None:
            if isinstance(v, (tuple, list)) and len(v) == 3 and sock.type == 'RGBA': v = (*v, 1.0)
            sock.default_value = v

    def math(s, op, a, b=None, c=None, clamp=False):
        n = s.new('ShaderNodeMath', operation=op, use_clamp=clamp); s.set(n.inputs[0], a)
        if b is not None: s.set(n.inputs[1], b)
        if c is not None: s.set(n.inputs[2], c)
        return n.outputs[0]

    def vmath(s, op, a, b=None, scale=None):
        n = s.new('ShaderNodeVectorMath', operation=op); s.set(n.inputs[0], a)
        if b is not None: s.set(n.inputs[1], b)
        if scale is not None: s.set(n.inputs[3], scale)
        return n.outputs[1] if op in ('LENGTH', 'DOT_PRODUCT', 'DISTANCE') else n.outputs[0]

    def mix(s, f, a, b):
        n = s.new('ShaderNodeMix', data_type='RGBA'); n.clamp_factor = True
        s.set(n.inputs[0], f); s.set(n.inputs[6], a); s.set(n.inputs[7], b)
        return n.outputs[2]

    def mixf(s, f, a, b):
        n = s.new('ShaderNodeMix', data_type='FLOAT'); n.clamp_factor = True
        s.set(n.inputs[0], f); s.set(n.inputs[2], a); s.set(n.inputs[3], b)
        return n.outputs[0]

    def noise(s, vec, scale, detail=2.0, rough=0.5, col=False):
        n = s.new('ShaderNodeTexNoise'); s.set(n.inputs['Vector'], vec)
        n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = detail; n.inputs['Roughness'].default_value = rough
        return n.outputs[1 if col else 0]

    def ramp(s, f, stops, interp='LINEAR'):
        n = s.new('ShaderNodeValToRGB'); cr = n.color_ramp; cr.interpolation = interp
        while len(cr.elements) < len(stops): cr.elements.new(0.5)
        for e, (p, c) in zip(cr.elements, stops):
            e.position = p; e.color = (*c, 1.0) if len(c) == 3 else c
        s.set(n.inputs[0], f)
        return n.outputs[0]

    def smooth(s, a, b, x):
        n = s.new('ShaderNodeMapRange', interpolation_type='SMOOTHSTEP'); s.set(n.inputs[0], x)
        n.inputs[1].default_value = a; n.inputs[2].default_value = b
        return n.outputs[0]

    def sep(s, v):
        n = s.new('ShaderNodeSeparateXYZ'); s.set(n.inputs[0], v); return n.outputs

    def comb(s, x, y, z):
        n = s.new('ShaderNodeCombineXYZ'); s.set(n.inputs[0], x); s.set(n.inputs[1], y); s.set(n.inputs[2], z); return n.outputs[0]

    def attr(s, name):
        return s.new('ShaderNodeAttribute', attribute_name=name).outputs      # 0 colour, 1 vector, 2 fac, 3 alpha

    def shared(s, name):
        n = s.new('ShaderNodeGroup'); n.node_tree = shared(name); return n.outputs[0]

    def bump(s, height, strength=0.3, dist=0.002, normal=None):
        n = s.new('ShaderNodeBump'); n.inputs['Strength'].default_value = strength; n.inputs['Distance'].default_value = dist
        s.set(n.inputs['Height'], height)
        if normal is not None: s.set(n.inputs['Normal'], normal)
        return n.outputs[0]


def shared(name):
    """one animated number shared by many materials (a node group holding a Value node)"""
    g = bpy.data.node_groups.get(name)
    if g is None:
        g = bpy.data.node_groups.new(name, 'ShaderNodeTree')
        g.interface.new_socket('Value', in_out='OUTPUT', socket_type='NodeSocketFloat')
        v = g.nodes.new('ShaderNodeValue'); v.name = 'V'; o = g.nodes.new('NodeGroupOutput'); g.links.new(v.outputs[0], o.inputs[0])
    return g


def key_shared(name, frame, val):
    v = shared(name).nodes['V'].outputs[0]; v.default_value = val; v.keyframe_insert('default_value', frame=frame)


def set_shared(name, val):
    shared(name).nodes['V'].outputs[0].default_value = val


def pset(bs, **kw):
    for k, v in kw.items():
        nm = k.replace('_', ' ')
        if nm in bs.inputs:
            if isinstance(v, tuple) and len(v) == 3 and bs.inputs[nm].type == 'RGBA': v = (*v, 1.0)
            bs.inputs[nm].default_value = v
        else: print('  (no principled input', nm, ')')


def new_mat(name):
    m = bpy.data.materials.new(name)
    try: m.use_nodes = True
    except Exception: pass
    nt = NT(m.node_tree)
    out = nt.new('ShaderNodeOutputMaterial'); bs = nt.new('ShaderNodeBsdfPrincipled'); nt.t.links.new(bs.outputs[0], out.inputs[0])
    return m, nt, bs, out


def clay_surface(nt, bs, vec, amount=1.0, scale=1.0):
    """thumb-pressed plasticine: fine grain, soft lumps, patches of fingerprint ridges, matte with a slight sheen"""
    grain = nt.noise(vec, 420 * scale, 2.0, 0.6); lumps = nt.noise(vec, 28 * scale, 3.0, 0.5)
    w = nt.new('ShaderNodeTexWave', wave_type='RINGS'); nt.set(w.inputs['Vector'], nt.vmath('ADD', vec, nt.vmath('SCALE', nt.noise(vec, 6 * scale, 1.0, 0.5, col=True), scale=0.12)))
    w.inputs['Scale'].default_value = 170 * scale; w.inputs['Distortion'].default_value = 3.0; w.inputs['Detail'].default_value = 0.0
    patch = nt.smooth(0.52, 0.66, nt.noise(vec, 9 * scale, 1.0, 0.5))
    h = nt.math('ADD', nt.math('MULTIPLY', grain, 0.25), nt.math('MULTIPLY', lumps, 0.9))
    h = nt.math('ADD', h, nt.math('MULTIPLY', nt.math('MULTIPLY', w.outputs[0], patch), 0.35))
    nt.set(bs.inputs['Normal'], nt.bump(h, 0.22 * amount, 0.003))
    pset(bs, Roughness=0.6, Subsurface_Weight=0.18, Subsurface_Scale=0.012, Sheen_Weight=0.25, Sheen_Roughness=0.5)
    try: bs.inputs['Subsurface Radius'].default_value = (1.0, 0.5, 0.3)
    except Exception: pass
    return lumps


# ------------------------------------------------------------------ clay materials
def mat_bone():
    m, nt, bs, out = new_mat('ClayIvoryBone')
    co = nt.new('ShaderNodeTexCoord').outputs['Object']
    lumps = clay_surface(nt, bs, co)
    nt.set(bs.inputs['Base Color'], nt.mix(lumps, (0.62, 0.52, 0.33), (0.80, 0.71, 0.50)))
    return m


def mat_sabre():
    m, nt, bs, out = new_mat('ClayIvorySabre')
    tc = nt.new('ShaderNodeTexCoord'); co = tc.outputs['Object']; z = nt.sep(tc.outputs['Generated'])[2]
    lumps = clay_surface(nt, bs, co, 0.6)
    raw = nt.mix(lumps, (0.74, 0.58, 0.30), (0.86, 0.72, 0.42))                        # warmer than the bones
    stain = nt.ramp(z, [(0.0, (0.90, 0.84, 0.66)), (0.6, (0.86, 0.74, 0.48)), (1.0, (0.50, 0.33, 0.14))])
    p7 = nt.math('SUBTRACT', nt.shared('paint_t'), 6.0, clamp=True)
    nt.set(bs.inputs['Base Color'], nt.mix(p7, raw, stain))
    nt.set(bs.inputs['Roughness'], nt.mixf(p7, 0.55, 0.3))
    return m


def mat_blob():
    m, nt, bs, out = new_mat('ClayTerracotta')
    co = nt.new('ShaderNodeTexCoord').outputs['Object']; rnd = nt.new('ShaderNodeObjectInfo').outputs['Random']
    lumps = clay_surface(nt, bs, co, 1.3, 0.8)
    c = nt.mix(rnd, (0.36, 0.10, 0.045), (0.50, 0.17, 0.07))
    nt.set(bs.inputs['Base Color'], nt.mix(nt.math('MULTIPLY', lumps, 0.5), c, (0.26, 0.07, 0.035)))
    return m


def mat_body():
    m, nt, bs, out = new_mat('ClayBody')
    rest = nt.attr('rest')[1]; pa = nt.attr('pA'); pb = nt.attr('pB')
    sa = nt.new('ShaderNodeSeparateColor'); nt.set(sa.inputs[0], pa[0]); sb = nt.new('ShaderNodeSeparateColor'); nt.set(sb.inputs[0], pb[0])
    cream, spots, dark, nose = sa.outputs[0], sa.outputs[1], sa.outputs[2], pa[3]
    mouth, claw, eye = sb.outputs[0], sb.outputs[1], sb.outputs[2]
    lumps = clay_surface(nt, bs, rest)
    x, y, z = nt.sep(rest)
    pt = nt.shared('paint_t')
    P = [nt.math('SUBTRACT', pt, float(i), clamp=True) for i in range(TL.NPAINT)]
    n5 = nt.noise(rest, 5.0, 2.0, 0.5)
    d = nt.math('ADD', nt.math('MULTIPLY', nt.math('ADD', y, 0.86), 0.75 / 1.86), nt.math('MULTIPLY', n5, 0.25))
    dr = nt.math('SUBTRACT', 1.0, d)
    def wipe(p, dd): return nt.math('MULTIPLY', nt.math('SUBTRACT', nt.math('MULTIPLY', p, 1.3), dd), 7.0, clamp=True)
    grey = nt.mix(lumps, (0.105, 0.125, 0.160), (0.150, 0.172, 0.210))
    back = nt.math('MULTIPLY', nt.smooth(0.86, 1.06, z), 0.55)
    tawny = nt.mix(back, (0.44, 0.275, 0.115), (0.27, 0.150, 0.060))
    tawny = nt.mix(nt.math('MULTIPLY', nt.noise(rest, 60.0, 2.0, 0.6), 0.35), tawny, (0.36, 0.20, 0.08))      # brushy
    col = nt.mix(wipe(P[0], d), grey, tawny)
    col = nt.mix(nt.math('MULTIPLY', cream, wipe(P[1], d)), col, (0.86, 0.75, 0.57))
    col = nt.mix(nt.math('MULTIPLY', nt.math('MULTIPLY', spots, 0.7), wipe(P[2], dr)), col, (0.150, 0.070, 0.026))
    col = nt.mix(nt.math('MULTIPLY', dark, P[3]), col, (0.020, 0.013, 0.010))
    col = nt.mix(nt.math('MULTIPLY', nose, P[4]), col, (0.040, 0.019, 0.017))
    col = nt.mix(nt.math('MULTIPLY', mouth, P[4]), col, (0.030, 0.010, 0.010))
    # eye: round pupil, amber iris, dark rim, around the gaze axis
    v = nt.vmath('NORMALIZE', nt.vmath('SUBTRACT', nt.comb(nt.math('ABSOLUTE', x), y, z), tuple(BD.EYE)))
    c = nt.vmath('DOT_PRODUCT', v, tuple(BD.EYE_G))
    r = nt.math('SQRT', nt.math('SUBTRACT', 1.0, nt.math('MULTIPLY', c, c), clamp=True))
    iris = nt.ramp(r, [(0.0, (0.004, 0.004, 0.004)), (0.21, (0.004, 0.004, 0.004)), (0.27, (0.80, 0.48, 0.07)),
                       (0.66, (0.55, 0.30, 0.04)), (0.86, (0.16, 0.08, 0.02)), (0.95, (0.03, 0.02, 0.012))])
    e6 = nt.math('MULTIPLY', eye, P[5])
    col = nt.mix(e6, col, iris)
    col = nt.mix(nt.math('MULTIPLY', claw, P[6]), col, (0.80, 0.70, 0.50))
    nt.set(bs.inputs['Base Color'], col)
    rough = nt.mixf(nt.math('MULTIPLY', nt.math('ADD', nose, mouth, clamp=True), P[4]), nt.mixf(P[0], 0.62, 0.56), 0.33)
    nt.set(bs.inputs['Roughness'], nt.mixf(e6, rough, 0.06))
    if 'Coat Weight' in bs.inputs: nt.set(bs.inputs['Coat Weight'], e6)
    # grow (03_forms spreads over the blobs) and X-ray
    g = nt.shared('grow')
    dg = nt.math('ADD', nt.math('MULTIPLY', nt.vmath('DISTANCE', rest, (0.0, 0.1, 0.72)), 0.8 / 1.15), nt.math('MULTIPLY', nt.noise(rest, 7.0, 2.0, 0.5), 0.2))
    ag = nt.math('MULTIPLY', nt.math('SUBTRACT', nt.math('MULTIPLY', g, 1.3), dg), 40.0, clamp=True)
    face = nt.new('ShaderNodeLayerWeight'); face.inputs[0].default_value = 0.5
    ax = nt.mixf(nt.shared('xray'), 1.0, nt.math('ADD', 0.07, nt.math('MULTIPLY', nt.math('POWER', face.outputs[1], 2.0), 0.8)))
    nt.set(bs.inputs['Alpha'], nt.math('MULTIPLY', ag, ax))
    return m


def mat_wood():
    m, nt, bs, out = new_mat('DarkWood')
    co = nt.new('ShaderNodeTexCoord').outputs['Object']
    w = nt.new('ShaderNodeTexWave', wave_type='RINGS'); nt.set(w.inputs['Vector'], nt.vmath('MULTIPLY', co, (1.0, 1.0, 0.05)))
    w.inputs['Scale'].default_value = 9.0; w.inputs['Distortion'].default_value = 5.0; w.inputs['Detail'].default_value = 3.0; w.inputs['Detail Scale'].default_value = 1.5
    nt.set(bs.inputs['Base Color'], nt.mix(w.outputs[0], (0.010, 0.0055, 0.003), (0.032, 0.017, 0.009)))
    pset(bs, Roughness=0.38);
    if 'Coat Weight' in bs.inputs: bs.inputs['Coat Weight'].default_value = 0.15
    nt.set(bs.inputs['Normal'], nt.bump(w.outputs[0], 0.1, 0.001))
    nt.set(bs.inputs['Alpha'], nt.math('SUBTRACT', 1.0, nt.shared('studio'), clamp=True))
    return m


def mat_metal():
    m, nt, bs, out = new_mat('BlackMetal')
    pset(bs, Base_Color=(0.012, 0.012, 0.013), Metallic=1.0, Roughness=0.38)
    nt.set(bs.inputs['Alpha'], nt.math('SUBTRACT', 1.0, nt.shared('studio'), clamp=True))
    return m


def mat_floor():
    m, nt, bs, out = new_mat('StudioFloor')
    co = nt.new('ShaderNodeTexCoord').outputs['Object']
    pset(bs, Base_Color=(0.007, 0.007, 0.008), Roughness=0.9, Specular_IOR_Level=0.2)
    r = nt.vmath('LENGTH', co)
    a = nt.math('SUBTRACT', 1.0, nt.smooth(3.0, 6.5, r))
    nt.set(bs.inputs['Alpha'], nt.math('MULTIPLY', a, nt.math('SUBTRACT', 1.0, nt.shared('studio'), clamp=True)))
    return m


# ------------------------------------------------------------------ landscape materials
def with_reveal(nt, bs, extra=None):
    a = nt.shared('reveal')
    if extra is not None: a = nt.math('MULTIPLY', a, extra)
    nt.set(bs.inputs['Alpha'], a)


def mat_ground():
    m, nt, bs, out = new_mat('DryGround')
    co = nt.new('ShaderNodeTexCoord').outputs['Object']
    a = nt.noise(co, 0.35, 4.0, 0.6); b = nt.noise(co, 3.0, 4.0, 0.6); c = nt.noise(co, 40.0, 2.0, 0.6)
    col = nt.mix(a, (0.15, 0.095, 0.04), (0.31, 0.215, 0.085))
    col = nt.mix(nt.smooth(0.45, 0.7, b), col, (0.16, 0.10, 0.045))
    col = nt.mix(nt.math('MULTIPLY', c, 0.4), col, (0.42, 0.31, 0.14))
    nt.set(bs.inputs['Base Color'], col); pset(bs, Roughness=0.9)
    nt.set(bs.inputs['Normal'], nt.bump(nt.math('ADD', b, c), 0.5, 0.03))
    with_reveal(nt, bs)
    return m


def mat_grass():
    m, nt, bs, out = new_mat('DryGrass')
    gc = nt.new('ShaderNodeSeparateColor'); nt.set(gc.inputs[0], nt.attr('gc')[0])
    t, rnd = gc.outputs[0], gc.outputs[1]
    col = nt.mix(t, (0.20, 0.13, 0.045), (0.78, 0.58, 0.25))
    col = nt.mix(nt.math('MULTIPLY', rnd, 0.5), col, (0.50, 0.42, 0.14))
    nt.set(bs.inputs['Base Color'], col); pset(bs, Roughness=0.7)
    tr = nt.new('ShaderNodeBsdfTranslucent'); nt.set(tr.inputs[0], col)
    mx = nt.new('ShaderNodeMixShader'); mx.inputs[0].default_value = 0.45
    nt.t.links.new(bs.outputs[0], mx.inputs[1]); nt.t.links.new(tr.outputs[0], mx.inputs[2])
    tp = nt.new('ShaderNodeBsdfTransparent'); m2 = nt.new('ShaderNodeMixShader'); nt.set(m2.inputs[0], nt.shared('reveal'))
    nt.t.links.new(tp.outputs[0], m2.inputs[1]); nt.t.links.new(mx.outputs[0], m2.inputs[2]); nt.t.links.new(m2.outputs[0], out.inputs[0])
    return m


def mat_tar():
    m, nt, bs, out = new_mat('TarPit')
    co = nt.new('ShaderNodeTexCoord').outputs['Object']
    pset(bs, Base_Color=(0.004, 0.004, 0.005), Roughness=0.03, Specular_IOR_Level=1.0, IOR=1.6)
    rip = nt.noise(co, 1.3, 2.0, 0.5); bub = nt.smooth(0.72, 0.76, nt.noise(co, 9.0, 1.0, 0.5))
    nt.set(bs.inputs['Normal'], nt.bump(nt.math('ADD', rip, nt.math('MULTIPLY', bub, 0.3)), 0.08, 0.05))
    with_reveal(nt, bs)
    return m


def mat_mud():
    m, nt, bs, out = new_mat('TarMud')
    co = nt.new('ShaderNodeTexCoord').outputs['Object']
    n = nt.noise(co, 6.0, 3.0, 0.6)
    nt.set(bs.inputs['Base Color'], nt.mix(n, (0.018, 0.014, 0.011), (0.070, 0.048, 0.028)))
    nt.set(bs.inputs['Roughness'], nt.mixf(n, 0.25, 0.7))
    nt.set(bs.inputs['Normal'], nt.bump(n, 0.6, 0.03))
    with_reveal(nt, bs)
    return m


def mat_oak():
    m, nt, bs, out = new_mat('Oak')
    co = nt.new('ShaderNodeTexCoord').outputs['Object']; leaf = nt.attr('leaf')[2]
    n = nt.noise(co, 2.5, 4.0, 0.65); n2 = nt.noise(co, 14.0, 3.0, 0.6)
    lf = nt.mix(n, (0.030, 0.050, 0.012), (0.115, 0.135, 0.030)); lf = nt.mix(nt.math('MULTIPLY', n2, 0.5), lf, (0.20, 0.19, 0.045))
    nt.set(bs.inputs['Base Color'], nt.mix(leaf, (0.045, 0.030, 0.018), lf)); pset(bs, Roughness=0.8)
    nt.set(bs.inputs['Normal'], nt.bump(nt.math('ADD', n, n2), 0.8, 0.25))
    with_reveal(nt, bs)
    return m


def mat_haze(name, col, emit):
    """far things: flattened by the warm air between them and the camera"""
    m, nt, bs, out = new_mat(name)
    pset(bs, Base_Color=col, Roughness=1.0, Emission_Color=emit, Emission_Strength=1.0, Specular_IOR_Level=0.0)
    with_reveal(nt, bs)
    return m


def mat_dust():
    m, nt, bs, out = new_mat('Dust')
    pset(bs, Base_Color=(0.0, 0.0, 0.0), Emission_Color=(1.0, 0.72, 0.38), Emission_Strength=7.0)
    with_reveal(nt, bs)
    return m


def mat_air():
    m = bpy.data.materials.new('WarmAir')
    try: m.use_nodes = True
    except Exception: pass
    nt = NT(m.node_tree); out = nt.new('ShaderNodeOutputMaterial'); vs = nt.new('ShaderNodeVolumeScatter')
    vs.inputs['Color'].default_value = (1.0, 0.86, 0.68, 1.0); vs.inputs['Anisotropy'].default_value = 0.72
    nt.set(vs.inputs['Density'], nt.math('MULTIPLY', nt.shared('reveal'), 0.004))
    nt.t.links.new(vs.outputs[0], out.inputs['Volume'])
    return m


def make_world(sc):
    w = bpy.data.worlds.new('StudioToIceAge'); sc.world = w
    try: w.use_nodes = True
    except Exception: pass
    nt = NT(w.node_tree); out = nt.new('ShaderNodeOutputWorld'); bg = nt.new('ShaderNodeBackground'); nt.t.links.new(bg.outputs[0], out.inputs[0])
    d = nt.vmath('NORMALIZE', nt.new('ShaderNodeTexCoord').outputs['Generated']); z = nt.sep(d)[2]
    zz = nt.math('MULTIPLY_ADD', z, 0.5, 0.5)                       # -1..1 -> 0..1 for the ramp
    sky = nt.ramp(zz, [(0.0, (0.30, 0.17, 0.07)), (0.495, (0.95, 0.52, 0.20)), (0.52, (1.10, 0.66, 0.30)), (0.60, (0.72, 0.56, 0.46)),
                       (0.75, (0.30, 0.36, 0.52)), (1.0, (0.10, 0.16, 0.33))])
    sd = nt.math('MAXIMUM', nt.vmath('DOT_PRODUCT', d, tuple(SUN_DIR)), 0.0)
    glow = nt.math('ADD', nt.math('MULTIPLY', nt.math('POWER', sd, 12.0), 0.9), nt.math('MULTIPLY', nt.math('POWER', sd, 700.0), 30.0))
    sky = nt.vmath('ADD', sky, nt.vmath('SCALE', (1.0, 0.62, 0.28), scale=glow))
    sky = nt.vmath('SCALE', sky, scale=0.72)
    nt.set(bg.inputs[0], nt.mix(nt.shared('world_mix'), (0.016, 0.016, 0.019), sky))
    return w


# ------------------------------------------------------------------ studio
def make_studio(coll, J):
    mw, mm, mf = mat_wood(), mat_metal(), mat_floor()
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=128, radius1=0.76, radius2=0.76, depth=0.08)
    me = bpy.data.meshes.new('Base'); bm.to_mesh(me); bm.free()
    base = bl.new_obj('Base', me, coll, mw); base.location = (0, 0.22, -0.04)
    bv = base.modifiers.new('Bevel', 'BEVEL'); bv.width = 0.012; bv.segments = 4; bv.limit_method = 'ANGLE'
    bm = bmesh.new(); bmesh.ops.create_circle(bm, cap_ends=True, segments=96, radius=7.0)
    me = bpy.data.meshes.new('Floor'); bm.to_mesh(me); bm.free()
    floor = bl.new_obj('StudioFloor', me, coll, mf); floor.location = (0, 0.22, -0.081)
    def tube(name, pts, r):
        cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = r; cu.bevel_resolution = 6; cu.use_fill_caps = True
        sp = cu.splines.new('POLY'); sp.points.add(len(pts) - 1)
        for p, c in zip(sp.points, pts): p.co = (*c, 1.0)
        ob = bpy.data.objects.new(name, cu); coll.objects.link(ob); cu.materials.append(mm)
        return ob
    rod = tube('ArmatureRod', [(0, 0.12, -0.002), (0, 0.12, 0.905)], 0.011)
    S = anatomy.SPINE; path = [(0, y, z - 0.004) for key in ('cervical', 'thoracic', 'lumbar', 'sacrum') for (y, z) in S[key]]
    wire = tube('ArmatureWire', path + [(0, 0.74, 0.828), (0, 0.815, 0.781)], 0.0045)
    return [base, floor, rod, wire]


# ------------------------------------------------------------------ landscape
def grass_tile(seed, size=1.6, tufts=42, blades=9, hmin=0.14, hmax=0.42):
    rng = np.random.default_rng(seed); nb = tufts * blades
    base = np.repeat(rng.uniform(-size / 2, size / 2, (tufts, 2)), blades, 0) + rng.normal(0, 0.03, (nb, 2))
    h = rng.uniform(hmin, hmax, nb) * np.repeat(rng.uniform(0.6, 1.2, tufts), blades)
    ang = rng.uniform(0, 2 * pi, nb); lean = rng.uniform(0.1, 0.75, nb); wd = rng.uniform(0.0035, 0.007, nb)
    dv = np.stack([np.cos(ang), np.sin(ang)], 1); sv = np.stack([-np.sin(ang), np.cos(ang)], 1)
    rows = np.array([0, 0.38, 0.72, 1.0]); V = np.zeros((nb, 4, 2, 3)); C = np.zeros((nb, 4, 2, 4)); C[..., 3] = 1
    for r, t in enumerate(rows):
        c = base + dv * (lean * h * t * t)[:, None]; w = wd * (1 - 0.92 * t ** 1.3)
        V[:, r, 0, :2] = c - sv * w[:, None]; V[:, r, 1, :2] = c + sv * w[:, None]; V[:, r, :, 2] = (h * t * (1 - 0.25 * lean * t))[:, None]
        C[:, r, :, 0] = t
    C[..., 1] = rng.random(nb)[:, None, None]
    i = (np.arange(nb) * 8)[:, None]
    Q = np.concatenate([i + np.array([[2 * r, 2 * r + 1, 2 * r + 3, 2 * r + 2]]) for r in range(3)], 0)
    me = bl.new_mesh(f'GrassTile{seed}', V.reshape(-1, 3), Q, smooth=False)
    a = me.color_attributes.new('gc', 'FLOAT_COLOR', 'POINT'); a.data.foreach_set('color', C.reshape(-1).astype(F32))
    return me


PIT_C, PIT_R = np.array([-3.9, 1.2]), np.array([2.6, 3.7])


def pit_mesh(name, scale, z, seed=3, n=96):
    rng = np.random.default_rng(seed); th = np.linspace(0, 2 * pi, n, endpoint=False)
    k = 1 + 0.10 * np.sin(3 * th + 1.0) + 0.06 * np.sin(5 * th + 2.2) + 0.04 * np.sin(9 * th + 0.4)
    ring = np.stack([PIT_C[0] + PIT_R[0] * scale * k * np.cos(th), PIT_C[1] + PIT_R[1] * scale * k * np.sin(th), np.full(n, z)], 1)
    V = np.concatenate([[[PIT_C[0], PIT_C[1], z]], ring], 0)
    T = np.stack([np.zeros(n, int), 1 + np.arange(n), 1 + (np.arange(n) + 1) % n], 1)
    return bl.new_mesh(name, V, T, smooth=False)


def oak_mesh(seed):
    rng = np.random.default_rng(seed)
    ops = [(1, chain([(0, 0, -0.3), (0.05, 0, 1.2), (0.12, 0.05, 2.4)], [0.55, 0.36, 0.30]), 0.0)]
    cents = []
    for i in range(5):
        a = 2 * pi * i / 5 + rng.uniform(-0.3, 0.3); r = rng.uniform(1.8, 3.2); zc = rng.uniform(4.0, 5.4)
        cents.append((r * cos(a), r * sin(a), zc))
        ops.append((1, chain([(0.12, 0.05, 2.2), (0.5 * r * cos(a), 0.5 * r * sin(a), 3.2), (r * cos(a), r * sin(a), zc - 0.4)], [0.26, 0.18, 0.12]), 0.15))
    cents += [(rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(5.6, 6.6)) for _ in range(3)]
    for (x, y, zc) in cents:
        ops.append((1, Ell((x, y, zc), (rng.uniform(1.7, 2.6), rng.uniform(1.7, 2.6), rng.uniform(1.1, 1.6))), 0.5))
    v, q = solid(ops, 0.15, lump=0)
    leaf = np.clip((v[:, 2] + 0.35 * np.hypot(v[:, 0], v[:, 1]) - 2.7) / 0.5, 0, 1)
    v = v + (vnoise(v, 1.1, seed)[:, None] * 0.28 + vnoise(v, 3.5, seed + 1)[:, None] * 0.12) * leaf[:, None] * np.array([1, 1, 0.8])
    me = bl.new_mesh(f'Oak{seed}', v, q)
    a = me.color_attributes.new('leaf', 'FLOAT_COLOR', 'POINT'); a.data.foreach_set('color', np.repeat(leaf[:, None], 4, 1).astype(F32).ravel())
    return me


def mammoth_mesh():
    b = lambda p: [p, Ell((-p.c[0], p.c[1], p.c[2]), p.r)] if isinstance(p, Ell) else p
    ops = [(1, Ell((0, 0.2, 2.05), (0.85, 1.55, 1.0)), 0.3), (1, Ell((0, -0.95, 2.75), (0.7, 0.85, 0.85)), 0.4),
           (1, Ell((0, -1.95, 3.05), (0.55, 0.6, 0.72)), 0.3), (1, Ell((0, 1.45, 1.75), (0.72, 0.7, 0.85)), 0.4),
           (1, chain([(0, -2.35, 2.75), (0, -2.62, 1.7), (0, -2.5, 0.75), (0, -2.3, 0.45)], [0.27, 0.2, 0.13, 0.1]), 0.15)]
    for sx in (1, -1):
        ops.append((1, chain([(0.3 * sx, -2.3, 2.35), (0.5 * sx, -3.0, 1.5), (0.42 * sx, -3.6, 1.7), (0.3 * sx, -3.8, 2.2)], [0.11, 0.1, 0.07, 0.03]), 0.05))
        for y in (-0.95, 1.35):
            ops.append((1, Cone((0.5 * sx, y, 1.9), (0.5 * sx, y, 0.0), 0.36, 0.3), 0.2))
    v, q = solid(ops, 0.09, lump=0)
    v = v + vnoise(v, 3.0, 5)[:, None] * 0.06
    return bl.new_mesh('Mammoth', v, q)


def bison_mesh():
    ops = [(1, Ell((0, 0.25, 1.2), (0.45, 1.1, 0.55)), 0.2), (1, Ell((0, -0.55, 1.62), (0.4, 0.62, 0.55)), 0.3),
           (1, Ell((0, -1.35, 1.1), (0.28, 0.42, 0.38)), 0.2), (1, Ell((0, -1.1, 0.85), (0.2, 0.3, 0.35)), 0.2)]
    for sx in (1, -1):
        ops.append((1, chain([(0.2 * sx, -1.3, 1.35), (0.4 * sx, -1.35, 1.45), (0.42 * sx, -1.4, 1.65)], [0.06, 0.05, 0.02]), 0.03))
        for y in (-0.55, 0.95):
            ops.append((1, Cone((0.27 * sx, y, 1.0), (0.27 * sx, y, 0.0), 0.16, 0.1), 0.1))
    v, q = solid(ops, 0.06, lump=0)
    return bl.new_mesh('Bison', v, q)


def hills_mesh(R=230.0, n=260, seed=2):
    th = np.linspace(0, 2 * pi, n, endpoint=False); rng = np.random.default_rng(seed)
    hgt = 9 + 6 * np.sin(2 * th + 1) + 5 * np.sin(5 * th + 2.5) + 3 * np.sin(11 * th + 0.3) + 1.5 * np.sin(23 * th)
    ring = np.stack([R * np.cos(th), R * np.sin(th)], 1)
    V = np.concatenate([np.c_[ring, np.full(n, -3.0)], np.c_[ring * 0.97, np.maximum(hgt, 2.5)]], 0)
    i = np.arange(n); j = (i + 1) % n
    Q = np.stack([i, j, n + j, n + i], 1)
    return bl.new_mesh('Hills', V, Q)


def make_landscape(coll):
    """everything hangs on WORLD_slide: the ground slides back under the walking cat"""
    sl = bpy.data.objects.new('WORLD_slide', None); coll.objects.link(sl)
    objs = []
    def put(name, me, mat, loc=(0, 0, 0), rz=0.0, sc=1.0):
        ob = bl.new_obj(name, me, coll, mat if not me.materials else None); ob.parent = sl; ob.location = loc; ob.rotation_euler = (0, 0, rz)
        ob.scale = (sc, sc, sc) if np.isscalar(sc) else sc; objs.append(ob); return ob
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=260.0)
    me = bpy.data.meshes.new('Ground'); bm.to_mesh(me); bm.free()
    put('Ground', me, mat_ground())
    mg = mat_grass(); tiles = [grass_tile(s) for s in (1, 2, 3)]
    for t in tiles: t.materials.append(mg)
    rng = np.random.default_rng(7); k = 0
    for ix in range(-8, 9):
        for iy in range(-8, 12):
            c = np.array([ix * 1.6, iy * 1.6 + 0.3])
            if (((c - PIT_C) / (PIT_R * 1.22)) ** 2).sum() < 1: continue
            far = np.hypot(c[0], c[1] - 2.0)
            if far > 11 and rng.random() < 0.45: continue
            sz = 0.42 if ix == 0 else rng.uniform(0.75, 1.25)
            put(f'Grass_{k:03d}', tiles[k % 3], None, (c[0], c[1], 0), rng.integers(4) * pi / 2, (1, 1, sz)); k += 1
    put('TarPit', pit_mesh('TarPit', 1.0, 0.012), mat_tar())
    put('TarMud', pit_mesh('TarMud', 1.16, 0.006, seed=4), mat_mud())
    mo = mat_oak(); oaks = [oak_mesh(s) for s in (11, 12)]
    for o in oaks: o.materials.append(mo)
    spots = [(-13.5, 27.0, 1.15, 0.4), (-28.0, 21.0, 1.3, 2.0), (-15.5, 31.0, 1.0, 1.0), (6.5, 24.0, 1.1, 3.0), (17.0, 9.0, 1.2, 4.2),
             (13.0, -12.0, 1.0, 5.0), (-3.0, -24.0, 1.25, 0.9), (-19.0, -9.0, 1.1, 2.6), (30.0, 28.0, 1.4, 1.7), (-34.0, -30.0, 1.3, 0.2)]
    for i, (x, y, s, r) in enumerate(spots): put(f'Oak_{i}', oaks[i % 2], None, (x, y, 0), r, s)
    mh = mat_haze('FarHerd', (0.17, 0.11, 0.08), (0.30, 0.17, 0.09))
    mam, bis = mammoth_mesh(), bison_mesh()
    for i, (x, y, r, s) in enumerate([(-44, 49, 1.9, 1.0), (-50, 53, 2.1, 0.8), (-38, 56, 1.7, 1.1), (52, 40, -1.0, 1.0), (-55, -35, 0.5, 1.0)]):
        put(f'Mammoth_{i}', mam, mh, (x, y, 0), r, s)
    for i, (x, y, r, s) in enumerate([(-52, 36, 1.4, 1.0), (-56, 39, 1.6, 0.9), (-49, 33, 1.2, 1.05), (-60, 34, 1.5, 0.85), (40, -42, -2.0, 1.0), (45, -38, -2.2, 0.9)]):
        put(f'Bison_{i}', bis, mh, (x, y, 0), r, s)
    put('Hills', hills_mesh(), mat_haze('FarHills', (0.20, 0.13, 0.10), (0.42, 0.25, 0.15)))
    # dust motes in the backlight: one mesh of tiny octahedra
    n = 900; c = np.c_[rng.uniform(-5, 5, n), rng.uniform(-12, 6, n), rng.uniform(0.05, 2.5, n)]; r = rng.uniform(0.0015, 0.0035, n)
    o = np.array([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]], float)
    V = (c[:, None, :] + o[None] * r[:, None, None]).reshape(-1, 3)
    f = np.array([[0, 2, 4], [2, 1, 4], [1, 3, 4], [3, 0, 4], [2, 0, 5], [1, 2, 5], [3, 1, 5], [0, 3, 5]])
    T = (np.arange(n)[:, None, None] * 6 + f[None]).reshape(-1, 3)
    dust = put('Dust', bl.new_mesh('Dust', V, T, smooth=False), mat_dust())
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0); me = bpy.data.meshes.new('Air'); bm.to_mesh(me); bm.free()
    air = bl.new_obj('WarmAir', me, coll, mat_air()); air.scale = (90, 90, 14); air.location = (0, 0, 6.9); objs.append(air)
    return sl, objs, dust


# ------------------------------------------------------------------ lights, camera
def look_quat(pos, target):
    return (Vector(target) - Vector(pos)).to_track_quat('-Z', 'Y')


def polar(center, az, el, d):
    a, e = radians(az), radians(el)
    return (center[0] + d * sin(a) * cos(e), center[1] - d * cos(a) * cos(e), center[2] + d * sin(e))


def make_lights(coll, E=1.0):
    L = {}
    def area(name, size, col):
        l = bpy.data.lights.new(name, 'AREA'); l.size = size; l.color = col
        ob = bpy.data.objects.new(name, l); coll.objects.link(ob); ob.rotation_mode = 'QUATERNION'; L[name] = ob; return ob
    area('Key', 2.0, (1.0, 0.84, 0.66)); area('Rim', 1.4, (0.55, 0.72, 1.0)); area('Fill', 3.0, (0.80, 0.86, 1.0))
    s = bpy.data.lights.new('Sun', 'SUN'); s.color = (1.0, 0.66, 0.36); s.angle = radians(2.5)
    so = bpy.data.objects.new('Sun', s); coll.objects.link(so); so.rotation_mode = 'QUATERNION'
    so.location = tuple(SUN_DIR * 30); so.rotation_quaternion = look_quat(SUN_DIR * 30, (0, 0, 0)); L['Sun'] = so
    EN = {'Key': 620.0 * E, 'Rim': 800.0 * E, 'Fill': 45.0 * E}
    prev = {}
    for f in range(1, TL.NF + 1):
        c = TL.camera(f); t = TL.tm(f); wm = TL.world_mix(f)
        tg = tuple(0.5 * (np.array(TL.BODY) + np.array(c['target'])))
        turn = 38 * (1 - TL.smooth(0.0, 1.6, t))                      # the light slowly turning over the lone skull
        for name, daz, el, d, fade in (('Key', -42 - turn, 40, 3.6, 0.80), ('Rim', 150 - 0.5 * turn, 28, 3.4, 1.0), ('Fill', 30, 6, 4.0, 0.3)):
            ob = L[name]; pos = polar(tg, c['az'] + daz, el, d); q = look_quat(pos, tg)
            if name in prev and prev[name].dot(q) < 0: q.negate()
            prev[name] = q.copy()
            ob.location = pos; ob.rotation_quaternion = q; ob.data.energy = EN[name] * (1 - fade * wm)
            ob.keyframe_insert('location', frame=f); ob.keyframe_insert('rotation_quaternion', frame=f); ob.data.keyframe_insert('energy', frame=f)
        s.energy = 7.0 * wm; s.keyframe_insert('energy', frame=f)
    return L


def make_camera(coll, sc):
    cam = bpy.data.cameras.new('FilmCam'); cam.sensor_fit = 'VERTICAL'; cam.sensor_height = 36.0; cam.clip_start = 0.05; cam.clip_end = 2000
    cam.dof.use_dof = True
    ob = bpy.data.objects.new('FilmCam', cam); coll.objects.link(ob); ob.rotation_mode = 'QUATERNION'; sc.camera = ob
    prev = None
    for f in range(1, TL.NF + 1):
        c = TL.camera(f); q = look_quat(c['pos'], c['target'])
        if prev is not None and prev.dot(q) < 0: q.negate()
        prev = q.copy()
        ob.location = c['pos']; ob.rotation_quaternion = q; cam.lens = c['lens']; cam.dof.focus_distance = c['dist']; cam.dof.aperture_fstop = c['fstop']
        ob.keyframe_insert('location', frame=f); ob.keyframe_insert('rotation_quaternion', frame=f)
        cam.keyframe_insert('lens', frame=f); cam.keyframe_insert('dof.focus_distance', frame=f); cam.keyframe_insert('dof.aperture_fstop', frame=f)
    return ob


def still_camera(coll, name, az, el, lens, target, width, fstop=8.0):
    cam = bpy.data.cameras.new(name); cam.sensor_fit = 'VERTICAL'; cam.sensor_height = 36.0; cam.clip_start = 0.05; cam.clip_end = 2000
    cam.lens = lens; d = width * lens / TL.SENSOR_W; cam.dof.use_dof = True; cam.dof.focus_distance = d; cam.dof.aperture_fstop = fstop
    ob = bpy.data.objects.new(name, cam); coll.objects.link(ob); ob.rotation_mode = 'QUATERNION'
    ob.location = polar(target, az, el, d); ob.rotation_quaternion = look_quat(ob.location, target)
    return ob


def key_hide(ob, frames):
    """frames: list of (frame, hidden)"""
    for f, h in frames:
        ob.hide_render = h; ob.hide_viewport = h
        ob.keyframe_insert('hide_render', frame=f); ob.keyframe_insert('hide_viewport', frame=f)


def setup_render(sc, scale=1.0, samples=20):
    r = sc.render; r.engine = 'BLENDER_EEVEE'; r.resolution_x = 1080; r.resolution_y = 1350; r.resolution_percentage = int(round(100 * scale))
    r.fps = TL.FPS; sc.frame_start = 1; sc.frame_end = TL.NF; r.film_transparent = False; r.use_motion_blur = False
    r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGB'; r.image_settings.compression = 15
    e = sc.eevee; e.taa_render_samples = samples
    for k, v in (('use_raytracing', True), ('use_shadows', True), ('volumetric_end', 140.0), ('volumetric_tile_size', '8'),
                 ('volumetric_samples', 48), ('use_volumetric_shadows', False), ('shadow_ray_count', 1), ('shadow_step_count', 6)):
        try: setattr(e, k, v)
        except Exception as ex: print('  (eevee', k, ex, ')')
    try: e.ray_tracing_options.resolution_scale = '2'
    except Exception as ex: print('  (rt opts', ex, ')')
    try:
        sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
    except Exception as ex: print('  (view', ex, ')')
