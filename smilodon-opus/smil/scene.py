# scene.py - plasticine materials, studio, Ice Age landscape, lights, camera path
import numpy as np
import bpy
from mathutils import Vector, Matrix, Euler
from . import timeline as TL
from . import sdf


def lin(c):
    return tuple(float(v) ** 2.2 for v in c[:3]) + (1.0,)


# ------------------------------------------------------------------ node helpers
class NT:
    def __init__(self, mat):
        self.nt = mat.node_tree
        self.nt.nodes.clear()
        self.x = 0

    def n(self, t, **kw):
        node = self.nt.nodes.new(t)
        for k, v in kw.items():
            if k in node.inputs:
                node.inputs[k].default_value = v
            else:
                setattr(node, k, v)
        node.location = (self.x, 0); self.x += 180
        return node

    def l(self, a, b):
        self.nt.links.new(a, b)


def new_mat(name):
    m = bpy.data.materials.get(name)
    if m:
        bpy.data.materials.remove(m)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m


def clay_bump(t, strength=0.25, scale=1.0):
    """fingerprints (warped concentric rings) + sculpting-stick scrapes + fine grain -> normal"""
    tc = t.n('ShaderNodeTexCoord')
    fp = t.n('ShaderNodeTexWave', wave_type='RINGS', rings_direction='SPHERICAL')
    fp.inputs['Scale'].default_value = 55 * scale; fp.inputs['Distortion'].default_value = 7.0
    fp.inputs['Detail'].default_value = 2.0
    t.l(tc.outputs['Object'], fp.inputs['Vector'])
    vor = t.n('ShaderNodeTexVoronoi'); vor.inputs['Scale'].default_value = 9 * scale
    t.l(tc.outputs['Object'], vor.inputs['Vector'])
    fpm = t.n('ShaderNodeMath', operation='MULTIPLY')
    sm = t.n('ShaderNodeMath', operation='LESS_THAN'); sm.inputs[1].default_value = 0.18
    t.l(vor.outputs['Distance'], sm.inputs[0])
    t.l(fp.outputs['Fac'], fpm.inputs[0]); t.l(sm.outputs[0], fpm.inputs[1])
    tool = t.n('ShaderNodeTexWave', wave_type='BANDS', bands_direction='DIAGONAL')
    tool.inputs['Scale'].default_value = 26 * scale; tool.inputs['Distortion'].default_value = 14.0
    tool.inputs['Detail Scale'].default_value = 2.0
    t.l(tc.outputs['Object'], tool.inputs['Vector'])
    grain = t.n('ShaderNodeTexNoise'); grain.inputs['Scale'].default_value = 900 * scale
    t.l(tc.outputs['Object'], grain.inputs['Vector'])
    a1 = t.n('ShaderNodeMath', operation='MULTIPLY_ADD'); a1.inputs[1].default_value = 0.35
    t.l(fpm.outputs[0], a1.inputs[0]); t.l(tool.outputs['Fac'], a1.inputs[2])
    a2 = t.n('ShaderNodeMath', operation='MULTIPLY_ADD'); a2.inputs[1].default_value = 0.25
    t.l(grain.outputs['Fac'], a2.inputs[0]); t.l(a1.outputs[0], a2.inputs[2])
    bump = t.n('ShaderNodeBump'); bump.inputs['Strength'].default_value = strength; bump.inputs['Distance'].default_value = 0.0006
    t.l(a2.outputs[0], bump.inputs['Height'])
    return bump, tc


def principled(t, color, rough=0.52, sss=0.22, coat=0.06, sheen=0.15):
    p = t.n('ShaderNodeBsdfPrincipled')
    p.inputs['Base Color'].default_value = lin(color)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Subsurface Weight'].default_value = sss
    p.inputs['Subsurface Radius'].default_value = (1.0, 0.45, 0.25)
    p.inputs['Subsurface Scale'].default_value = 0.008
    p.inputs['Coat Weight'].default_value = coat
    p.inputs['Coat Roughness'].default_value = 0.35
    p.inputs['Sheen Weight'].default_value = sheen
    p.inputs['Specular IOR Level'].default_value = 0.42
    return p


def clay_material(name, color, rough=0.52, sss=0.22, bump=0.28, var=0.06):
    m = new_mat(name)
    t = NT(m)
    b, tc = clay_bump(t, bump)
    p = principled(t, color, rough, sss)
    # slight colour variation (hand-mixed clay)
    nz = t.n('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 6.0
    t.l(tc.outputs['Object'], nz.inputs['Vector'])
    mix = t.n('ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY')
    mix.inputs['Factor'].default_value = var * 3
    mix.inputs[6].default_value = lin(color)
    t.l(nz.outputs['Color'], mix.inputs[7])
    t.l(mix.outputs[2], p.inputs['Base Color'])
    t.l(b.outputs['Normal'], p.inputs['Normal'])
    o = t.n('ShaderNodeOutputMaterial')
    t.l(p.outputs[0], o.inputs[0])
    return m


def solid_material(name, color, rough=0.5, metallic=0.0, emission=None, alpha_reveal=None):
    m = new_mat(name)
    t = NT(m)
    p = t.n('ShaderNodeBsdfPrincipled')
    p.inputs['Base Color'].default_value = lin(color)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metallic
    o = t.n('ShaderNodeOutputMaterial')
    t.l(p.outputs[0], o.inputs[0])
    return m


# ------------------------------------------------------------------ body material with paint layers
PAINT_COLORS = {
    'tawny': (0.64, 0.51, 0.34), 'cream': (0.86, 0.80, 0.68), 'spots': (0.36, 0.26, 0.15),
    'dark': (0.14, 0.10, 0.08), 'nose': (0.40, 0.24, 0.22), 'lips': (0.07, 0.05, 0.05),
    'eye': (0.78, 0.58, 0.22), 'pupil': (0.03, 0.02, 0.02), 'claw': (0.92, 0.86, 0.70),
}
GREY = (0.25, 0.26, 0.28)


def body_material(name='M_body_clay'):
    m = new_mat(name)
    m.surface_render_method = 'DITHERED'
    t = NT(m)
    b, tc = clay_bump(t, 0.30)
    p = principled(t, GREY, 0.50, 0.25)
    # reveal noise: paint spreads in soft patches
    rn = t.n('ShaderNodeTexNoise'); rn.inputs['Scale'].default_value = 3.2; rn.inputs['Detail'].default_value = 4.0
    t.l(tc.outputs['Object'], rn.inputs['Vector'])
    ctrl = {}
    col = None
    base = t.n('ShaderNodeRGB'); base.outputs[0].default_value = lin(GREY)
    col = base.outputs[0]

    def reveal(key):
        v = t.n('ShaderNodeValue', label=f'reveal_{key}'); v.name = f'reveal_{key}'; v.outputs[0].default_value = 0.0
        ctrl[key] = v
        sub = t.n('ShaderNodeMath', operation='SUBTRACT')
        t.l(v.outputs[0], sub.inputs[0]); t.l(rn.outputs['Fac'], sub.inputs[1])
        mul = t.n('ShaderNodeMath', operation='MULTIPLY', use_clamp=True); mul.inputs[1].default_value = 7.0
        t.l(sub.outputs[0], mul.inputs[0])
        return mul.outputs[0]

    def layer(col, key, attr, rv, extra=None):
        c = t.n('ShaderNodeRGB'); c.outputs[0].default_value = lin(PAINT_COLORS[key])
        fac = rv
        if attr:
            a = t.n('ShaderNodeAttribute', attribute_name=attr, attribute_type='GEOMETRY')
            mm = t.n('ShaderNodeMath', operation='MULTIPLY', use_clamp=True)
            t.l(a.outputs['Fac'], mm.inputs[0]); t.l(rv, mm.inputs[1]); fac = mm.outputs[0]
        if extra is not None:
            mm2 = t.n('ShaderNodeMath', operation='MULTIPLY', use_clamp=True)
            t.l(fac, mm2.inputs[0]); t.l(extra, mm2.inputs[1]); fac = mm2.outputs[0]
        mx = t.n('ShaderNodeMix', data_type='RGBA')
        t.l(fac, mx.inputs['Factor']); t.l(col, mx.inputs[6]); t.l(c.outputs[0], mx.inputs[7])
        return mx.outputs[2], fac

    r1 = reveal('1'); col, _ = layer(col, 'tawny', None, r1)
    # gentle tonal variation inside the tawny coat
    r2 = reveal('2'); col, _ = layer(col, 'cream', 'm_cream', r2)
    r3 = reveal('3')
    spot_op = t.n('ShaderNodeValue'); spot_op.outputs[0].default_value = 0.55
    col, _ = layer(col, 'spots', 'm_spots', r3, spot_op.outputs[0])
    r4 = reveal('4'); col, _ = layer(col, 'dark', 'm_dark', r4)
    r5 = reveal('5'); col, _ = layer(col, 'nose', 'm_nose', r5); col, _ = layer(col, 'lips', 'm_lips', r5)
    blink = t.n('ShaderNodeValue', label='blink'); blink.name = 'blink'; blink.outputs[0].default_value = 0.0
    inv = t.n('ShaderNodeMath', operation='SUBTRACT'); inv.inputs[0].default_value = 1.0
    t.l(blink.outputs[0], inv.inputs[1])
    ctrl['blink'] = blink
    r6 = reveal('6'); col, eyef = layer(col, 'eye', 'm_eye', r6, inv.outputs[0]); col, _ = layer(col, 'pupil', 'm_pupil', r6, inv.outputs[0])
    r7 = reveal('7'); col, _ = layer(col, 'claw', 'm_claw', r7)
    t.l(col, p.inputs['Base Color'])
    t.l(b.outputs['Normal'], p.inputs['Normal'])
    # glossy wet eyes
    rr = t.n('ShaderNodeMath', operation='MULTIPLY_ADD'); rr.inputs[1].default_value = -0.38; rr.inputs[2].default_value = 0.50
    t.l(eyef, rr.inputs[0]); t.l(rr.outputs[0], p.inputs['Roughness'])
    # X-ray: transparent shell with a cool rim
    xr = t.n('ShaderNodeValue', label='xray'); xr.name = 'xray'; xr.outputs[0].default_value = 0.0
    ctrl['xray'] = xr
    lw = t.n('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.35
    em = t.n('ShaderNodeEmission'); em.inputs['Color'].default_value = (0.45, 0.75, 1.0, 1); em.inputs['Strength'].default_value = 1.6
    tr = t.n('ShaderNodeBsdfTransparent')
    rim = t.n('ShaderNodeMixShader'); t.l(lw.outputs['Facing'], rim.inputs['Fac']); t.l(tr.outputs[0], rim.inputs[1]); t.l(em.outputs[0], rim.inputs[2])
    fin = t.n('ShaderNodeMixShader'); t.l(xr.outputs[0], fin.inputs['Fac']); t.l(p.outputs[0], fin.inputs[1]); t.l(rim.outputs[0], fin.inputs[2])
    o = t.n('ShaderNodeOutputMaterial'); t.l(fin.outputs[0], o.inputs[0])
    return m, ctrl


def set_attr(me, name, values):
    a = me.attributes.get(name) or me.attributes.new(name, 'FLOAT', 'POINT')
    a.data.foreach_set('value', np.asarray(values, np.float32))


# ------------------------------------------------------------------ studio
def studio(coll, rod_xy=(0.0, 0.12), spine_pts=None):
    objs = {}
    # round dark wooden base, top at z=0
    bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=0.98, depth=0.12, location=(0, 0.05, -0.06))
    base = bpy.context.active_object; base.name = 'base_wood'
    bev = base.modifiers.new('bevel', 'BEVEL'); bev.width = 0.012; bev.segments = 4
    wood = new_mat('M_wood')
    t = NT(wood)
    tc = t.n('ShaderNodeTexCoord')
    wv = t.n('ShaderNodeTexWave', wave_type='RINGS'); wv.inputs['Scale'].default_value = 7; wv.inputs['Distortion'].default_value = 5; wv.inputs['Detail'].default_value = 3
    t.l(tc.outputs['Object'], wv.inputs['Vector'])
    cr = t.n('ShaderNodeValToRGB'); cr.color_ramp.elements[0].color = lin((0.10, 0.06, 0.04)); cr.color_ramp.elements[1].color = lin((0.22, 0.13, 0.07))
    t.l(wv.outputs['Fac'], cr.inputs['Fac'])
    p = t.n('ShaderNodeBsdfPrincipled'); p.inputs['Roughness'].default_value = 0.72; p.inputs['Coat Weight'].default_value = 0.0; p.inputs['Specular IOR Level'].default_value = 0.22
    t.l(cr.outputs['Color'], p.inputs['Base Color'])
    o = t.n('ShaderNodeOutputMaterial'); t.l(p.outputs[0], o.inputs[0])
    base.data.materials.append(wood)
    objs['base'] = base
    metal = solid_material('M_black_metal', (0.03, 0.03, 0.035), 0.32, 1.0)
    # vertical armature rod from the base into the belly
    rx, ry = rod_xy
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.013, depth=0.46, location=(rx, ry, 0.23))
    rod = bpy.context.active_object; rod.name = 'armature_rod'
    rod.data.materials.append(metal)
    objs['rod'] = rod
    # bent armature wire: rod top -> along the spine -> up the neck to the skull
    if spine_pts is not None:
        cu = bpy.data.curves.new('armature_wire', 'CURVE'); cu.dimensions = '3D'
        cu.bevel_depth = 0.0055; cu.bevel_resolution = 3
        sp = cu.splines.new('POLY'); pts = [(rx, ry, 0.45), (rx, ry, 0.78)] + [tuple(p) for p in spine_pts]
        sp.points.add(len(pts) - 1)
        for i, q in enumerate(pts):
            sp.points[i].co = (q[0], q[1], q[2], 1)
        wire = bpy.data.objects.new('armature_wire', cu)
        bpy.context.scene.collection.objects.link(wire)
        wire.data.materials.append(metal)
        objs['wire'] = wire
        # a small flange plate on the base
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.05, depth=0.012, location=(rx, ry, 0.006))
    fl = bpy.context.active_object; fl.name = 'rod_flange'; fl.data.materials.append(metal); objs['flange'] = fl
    for o in objs.values():
        for c in o.users_collection:
            c.objects.unlink(o)
        coll.objects.link(o)
    return objs


def lights(coll):
    L = {}

    def area(name, loc, energy, color, size, target=(0, 0, 0.6)):
        ld = bpy.data.lights.new(name, 'AREA'); ld.energy = energy; ld.color = color; ld.size = size
        ob = bpy.data.objects.new(name, ld); coll.objects.link(ob); ob.location = loc
        ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        return ob
    L['key'] = area('key_warm', (-3.0, -3.2, 3.4), 1500, (1.0, 0.82, 0.62), 2.2)
    L['rim'] = area('rim_cool', (2.6, 3.4, 2.6), 1300, (0.62, 0.78, 1.0), 1.6)
    L['fill'] = area('fill', (3.4, -2.4, 1.2), 180, (0.9, 0.9, 1.0), 3.0)
    sd = bpy.data.lights.new('sun_golden', 'SUN'); sd.energy = 0.0; sd.color = (1.0, 0.72, 0.45); sd.angle = np.radians(1.5)
    sun = bpy.data.objects.new('sun_golden', sd); coll.objects.link(sun)
    sun.rotation_euler = Vector((0.67, 0.67, -0.31)).to_track_quat('-Z', 'Y').to_euler()   # low sun from the left of the hero camera
    L['sun'] = sun
    return L


# ------------------------------------------------------------------ world: studio charcoal -> golden-hour sky
def world(ctrl):
    w = bpy.data.worlds.get('W_main') or bpy.data.worlds.new('W_main')
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree; nt.nodes.clear()
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(tc.outputs['Generated'], sep.inputs[0])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = 0.48; ramp.color_ramp.elements[0].color = (1.0, 0.62, 0.32, 1)
    ramp.color_ramp.elements[1].position = 0.70; ramp.color_ramp.elements[1].color = (0.20, 0.34, 0.62, 1)
    e = ramp.color_ramp.elements.new(0.53); e.color = (1.0, 0.80, 0.55, 1)
    nt.links.new(sep.outputs['Z'], ramp.inputs['Fac'])
    sky = nt.nodes.new('ShaderNodeBackground'); nt.links.new(ramp.outputs['Color'], sky.inputs['Color']); sky.inputs['Strength'].default_value = 0.62
    studio_bg = nt.nodes.new('ShaderNodeBackground'); studio_bg.inputs['Color'].default_value = (0.012, 0.012, 0.014, 1); studio_bg.inputs['Strength'].default_value = 1.0
    mix = nt.nodes.new('ShaderNodeMixShader'); mix.name = 'world_mix'
    nt.links.new(studio_bg.outputs[0], mix.inputs[1]); nt.links.new(sky.outputs[0], mix.inputs[2])
    out = nt.nodes.new('ShaderNodeOutputWorld'); nt.links.new(mix.outputs[0], out.inputs[0])
    ctrl['world_mix'] = mix.inputs['Fac']
    return w


# ------------------------------------------------------------------ landscape (07_alive)
def reveal_group():
    """node group: alpha mask that dissolves the landscape in (noise threshold, driven by one value)"""
    g = bpy.data.node_groups.get('LandReveal')
    if g:
        return g
    g = bpy.data.node_groups.new('LandReveal', 'ShaderNodeTree')
    g.interface.new_socket('Fac', in_out='OUTPUT', socket_type='NodeSocketFloat')
    gi = g.nodes.new('NodeGroupOutput')
    tc = g.nodes.new('ShaderNodeTexCoord')
    nz = g.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 0.35; nz.inputs['Detail'].default_value = 3
    g.links.new(tc.outputs['Generated'], nz.inputs['Vector'])
    v = g.nodes.new('ShaderNodeValue'); v.name = 'reveal'; v.outputs[0].default_value = 0.0
    sub = g.nodes.new('ShaderNodeMath'); sub.operation = 'SUBTRACT'
    g.links.new(v.outputs[0], sub.inputs[0]); g.links.new(nz.outputs['Fac'], sub.inputs[1])
    mul = g.nodes.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.use_clamp = True; mul.inputs[1].default_value = 6.0
    g.links.new(sub.outputs[0], mul.inputs[0])
    g.links.new(mul.outputs[0], gi.inputs[0])
    return g


def land_material(name, color, rough=0.8, haze=True, glossy=False, color2=None, noise_scale=1.0, bump=0.0):
    m = new_mat(name)
    m.surface_render_method = 'DITHERED'
    t = NT(m)
    rg = t.n('ShaderNodeGroup'); rg.node_tree = reveal_group()
    p = t.n('ShaderNodeBsdfPrincipled'); p.inputs['Roughness'].default_value = rough
    p.inputs['Base Color'].default_value = lin(color)
    tc = t.n('ShaderNodeTexCoord')
    if color2 is not None:
        nz = t.n('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 2.0 * noise_scale; nz.inputs['Detail'].default_value = 6
        t.l(tc.outputs['Object'], nz.inputs['Vector'])
        mx = t.n('ShaderNodeMix', data_type='RGBA'); mx.inputs[6].default_value = lin(color); mx.inputs[7].default_value = lin(color2)
        t.l(nz.outputs['Fac'], mx.inputs['Factor'])
        col = mx.outputs[2]
    else:
        col = None
    if bump > 0:
        nb = t.n('ShaderNodeTexNoise'); nb.inputs['Scale'].default_value = 40 * noise_scale
        t.l(tc.outputs['Object'], nb.inputs['Vector'])
        bp = t.n('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump
        t.l(nb.outputs['Fac'], bp.inputs['Height']); t.l(bp.outputs['Normal'], p.inputs['Normal'])
    if haze:
        cam = t.n('ShaderNodeCameraData')
        mr = t.n('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = 14; mr.inputs['From Max'].default_value = 110
        t.l(cam.outputs['View Distance'], mr.inputs['Value'])
        hz = t.n('ShaderNodeMix', data_type='RGBA'); hz.inputs[7].default_value = lin((0.93, 0.78, 0.60))
        if col is None:
            hz.inputs[6].default_value = lin(color)
        else:
            t.l(col, hz.inputs[6])
        pw = t.n('ShaderNodeMath', operation='POWER'); pw.inputs[1].default_value = 0.8
        t.l(mr.outputs['Result'], pw.inputs[0])
        sc = t.n('ShaderNodeMath', operation='MULTIPLY'); sc.inputs[1].default_value = 0.62
        t.l(pw.outputs[0], sc.inputs[0])
        t.l(sc.outputs[0], hz.inputs['Factor'])
        col = hz.outputs[2]
        emi = t.n('ShaderNodeMath', operation='MULTIPLY'); emi.inputs[1].default_value = 0.9
        t.l(sc.outputs[0], emi.inputs[0])
        t.l(col, p.inputs['Emission Color']); t.l(emi.outputs[0], p.inputs['Emission Strength'])
    if col is not None:
        t.l(col, p.inputs['Base Color'])
    if glossy:
        p.inputs['Roughness'].default_value = 0.04; p.inputs['Coat Weight'].default_value = 1.0; p.inputs['Coat Roughness'].default_value = 0.02
    tr = t.n('ShaderNodeBsdfTransparent')
    mx2 = t.n('ShaderNodeMixShader')
    t.l(rg.outputs[0], mx2.inputs['Fac']); t.l(tr.outputs[0], mx2.inputs[1]); t.l(p.outputs[0], mx2.inputs[2])
    o = t.n('ShaderNodeOutputMaterial'); t.l(mx2.outputs[0], o.inputs[0])
    return m


def mesh_obj(name, verts, faces, coll, mat=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    me.update()
    ob = bpy.data.objects.new(name, me); coll.objects.link(ob)
    if mat:
        me.materials.append(mat)
    return ob


def landscape(coll, rng):
    objs = {}
    slide = bpy.data.objects.new('LAND_SLIDE', None); coll.objects.link(slide)
    objs['slide'] = slide
    # ground: big undulating plane (fine near the cat)
    n = 160; size = 90.0
    xs = np.linspace(-size / 2, size / 2, n)
    X, Y = np.meshgrid(xs, xs * 1.0 - 10)
    Z = (0.35 * np.sin(X * 0.11) * np.cos(Y * 0.07) + 0.25 * np.sin(Y * 0.05 + 1.3)) * np.clip((np.hypot(X, Y + 3) - 4) / 10, 0, 1)
    verts = np.stack([X.ravel(), Y.ravel(), Z.ravel() - 0.002], 1)
    faces = [(i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j) for i in range(n - 1) for j in range(n - 1)]
    gm = land_material('M_ground', (0.55, 0.42, 0.24), 0.9, True, color2=(0.36, 0.28, 0.16), noise_scale=0.6, bump=0.3)
    ground = mesh_obj('ground', verts, faces, coll, gm)
    for p in ground.data.polygons:
        p.use_smooth = True
    ground.parent = slide
    objs['ground'] = ground
    # dry grass: one blade, instanced by a particle system on a patch around the cat
    bv = []; bf = []
    for k, (ang, ln, lean) in enumerate(((0, 0.21, 0.05), (1.3, 0.15, 0.09), (2.5, 0.24, 0.04), (3.7, 0.12, 0.10), (4.9, 0.19, 0.07), (5.8, 0.17, 0.12))):
        ca, sa = np.cos(ang), np.sin(ang); b0 = len(bv); w = 0.0035
        tipx, tipz = ca * lean * ln * 2.2, sa * lean * ln * 2.2
        bv += [(-w * sa, 0, w * ca), (w * sa, 0, -w * ca), (tipx * 0.45 + w * 0.7 * sa, ln * 0.55, tipz * 0.45 - w * 0.7 * ca),
               (tipx * 0.45 - w * 0.7 * sa, ln * 0.55, tipz * 0.45 + w * 0.7 * ca), (tipx, ln, tipz)]
        bf += [(b0, b0 + 1, b0 + 2, b0 + 3), (b0 + 3, b0 + 2, b0 + 4)]
    grass_m = land_material('M_grass', (0.78, 0.62, 0.34), 0.75, True, color2=(0.55, 0.45, 0.24), noise_scale=3.0)
    blade = mesh_obj('grass_blade', bv, bf, coll, grass_m)
    blade.hide_render = True; blade.hide_viewport = True
    patch_n = 40
    pxs = np.linspace(-6, 6, patch_n); pys = np.linspace(-14, 8, patch_n * 2)
    PX, PY = np.meshgrid(pxs, pys)
    pv = np.stack([PX.ravel(), PY.ravel(), np.zeros(PX.size)], 1)
    pf = [(i * patch_n + j, i * patch_n + j + 1, (i + 1) * patch_n + j + 1, (i + 1) * patch_n + j) for i in range(patch_n * 2 - 1) for j in range(patch_n - 1)]
    patch = mesh_obj('grass_patch', pv, pf, coll, gm)
    patch.parent = slide
    # keep a clear zone under the cat (density vertex group)
    vg = patch.vertex_groups.new(name='density')
    d = np.hypot(pv[:, 0] * 1.4, pv[:, 1] - 0.05)
    for i, dd in enumerate(d):
        vg.add([i], float(np.clip((dd - 0.9) / 1.2, 0, 1)), 'REPLACE')
    ps = patch.modifiers.new('grass', 'PARTICLE_SYSTEM').particle_system
    st = ps.settings
    st.type = 'HAIR'; st.count = 30000; st.hair_length = 1.0
    st.render_type = 'OBJECT'; st.instance_object = blade
    st.use_rotations = True; st.rotation_mode = 'NOR'; st.phase_factor_random = 2.0
    st.size_random = 0.5; st.particle_size = 1.0
    st.use_advanced_hair = True
    ps.vertex_group_density = 'density'
    ps.seed = 3
    objs['grass'] = patch
    # tar pit: black glossy pool with a muddy rim, on the right of the hero frame at the end
    tpos = np.array([-2.7, 3.3 - 4.1, 0.0])
    ang = np.linspace(0, 2 * np.pi, 72, endpoint=False)
    r = 1.0 + 0.25 * np.sin(ang * 3 + 0.5) + 0.12 * np.sin(ang * 7)
    tv = [tuple(tpos + [0, 0, 0.004])] + [tuple(tpos + [1.4 * r[i] * np.cos(a), 0.9 * r[i] * np.sin(a), 0.004]) for i, a in enumerate(ang)]
    tf = [(0, i + 1, (i + 1) % 72 + 1) for i in range(72)]
    tar = mesh_obj('tar_pit', tv, tf, coll, land_material('M_tar', (0.01, 0.01, 0.012), 0.05, False, glossy=True))
    tar.parent = slide
    rim_v = [tuple(tpos + [1.4 * r[i] * np.cos(a) * 1.15, 0.9 * r[i] * np.sin(a) * 1.15, 0.002]) for i, a in enumerate(ang)]
    rim = mesh_obj('tar_rim', [tuple(tpos + [0, 0, 0.002])] + rim_v, tf, coll, land_material('M_mud', (0.12, 0.10, 0.08), 0.6, False, bump=0.6, noise_scale=2))
    rim.parent = slide
    objs['tar'] = tar
    # oak trees: trunk + clumped canopy
    trunk_m = land_material('M_bark', (0.22, 0.17, 0.12), 0.9)
    leaf_m = land_material('M_oak', (0.26, 0.30, 0.14), 0.8, True, color2=(0.18, 0.22, 0.10), noise_scale=2)
    tree_pos = [(-9, -6), (-14, 6), (-22, -14), (10, 9), (16, -4), (26, 15), (-30, 18), (34, -10), (7, 22), (-6, 26)]
    for k, (tx, ty) in enumerate(tree_pos):
        s = rng.uniform(0.8, 1.3)
        g = sdf.Grid((-3.2 * s, -3.2 * s, -0.1), (3.2 * s, 3.2 * s, 6.0 * s), 0.12 * s)
        f, a, b = sdf.capsule((0, 0, 0), (0.2 * s, 0.1 * s, 2.2 * s), 0.28 * s, 0.18 * s); g.apply(a, b, f)
        for j in range(3):
            ang2 = rng.uniform(0, 6.28)
            f, a, b = sdf.capsule((0.1 * s, 0, 1.9 * s), (np.cos(ang2) * 1.6 * s, np.sin(ang2) * 1.6 * s, 3.0 * s), 0.14 * s, 0.08 * s); g.apply(a, b, f, 'union', 0.1)
        v, q = g.mesh_arrays()
        tr_ob = bpy.data.objects.new(f'oak_trunk_{k}', sdf.mesh_from_arrays(f'oak_trunk_{k}', v, q)); coll.objects.link(tr_ob)
        tr_ob.data.materials.append(trunk_m)
        g2 = sdf.Grid((-3.6 * s, -3.6 * s, 1.5 * s), (3.6 * s, 3.6 * s, 6.2 * s), 0.14 * s)
        for j in range(14):
            c = (rng.uniform(-2.0, 2.0) * s, rng.uniform(-2.0, 2.0) * s, rng.uniform(3.0, 4.6) * s)
            rr = rng.uniform(0.8, 1.4) * s
            f, a, b = sdf.ellipsoid(c, (rr, rr, rr * 0.7)); g2.apply(a, b, f, 'union', 0.5 * s)
        v, q = g2.mesh_arrays()
        lv = sdf.mesh_from_arrays(f'oak_leaves_{k}', v, q)
        lo = bpy.data.objects.new(f'oak_leaves_{k}', lv); coll.objects.link(lo); lo.data.materials.append(leaf_m)
        for o in (tr_ob, lo):
            o.location = (tx, ty, 0); o.parent = slide
            dm = o.modifiers.new('disp', 'DISPLACE'); tex = bpy.data.textures.get('T_leafy') or bpy.data.textures.new('T_leafy', 'CLOUDS')
            tex.noise_scale = 0.4; dm.texture = tex; dm.strength = 0.25 * s
    # distant hills
    hv = []; hf = []
    nn = 120
    for i in range(nn):
        a = -np.pi + 2 * np.pi * i / (nn - 1)
        R = 120
        hgt = 9 + 6 * np.sin(a * 3.1 + 1) + 4 * np.sin(a * 7.3) + 2.5 * np.sin(a * 13)
        hv += [(R * np.sin(a), R * np.cos(a), -2), (R * np.sin(a), R * np.cos(a), hgt)]
    for i in range(nn - 1):
        hf.append((2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1))
    hills = mesh_obj('hills', hv, hf, coll, land_material('M_hills', (0.55, 0.50, 0.46), 0.9))
    objs['hills'] = hills
    # mammoths and bison: simple hazy silhouettes far away
    herd_m = land_material('M_herd', (0.30, 0.20, 0.13), 0.9)
    herd = []
    for k in range(9):
        is_mam = k % 3 != 2
        g = sdf.Grid((-3, -3, -0.2), (3, 3, 4.5), 0.08)
        if is_mam:
            parts = [sdf.ellipsoid((0, 0, 2.3), (0.9, 1.6, 1.15)), sdf.ellipsoid((0, -1.5, 2.9), (0.65, 0.6, 0.75)),
                     sdf.capsule((0, -1.9, 2.6), (0, -2.2, 1.0), 0.22, 0.10)]
            for sx in (-0.5, 0.5):
                for sy in (-0.9, 0.9):
                    parts.append(sdf.capsule((sx, sy, 2.0), (sx, sy, 0.0), 0.28, 0.24))
            for sx in (-0.35, 0.35):
                parts += sdf.polyline_tube([(sx, -1.8, 2.2), (sx * 1.6, -2.6, 1.6), (sx * 1.2, -2.9, 2.2)], [0.10, 0.08, 0.05])
        else:
            parts = [sdf.ellipsoid((0, 0, 1.3), (0.55, 1.1, 0.75)), sdf.ellipsoid((0, -0.7, 1.55), (0.6, 0.6, 0.7)),
                     sdf.ellipsoid((0, -1.25, 1.1), (0.32, 0.4, 0.38))]
            for sx in (-0.3, 0.3):
                for sy in (-0.6, 0.6):
                    parts.append(sdf.capsule((sx, sy, 1.0), (sx, sy, 0.0), 0.13, 0.10))
        for f, a, b in parts:
            g.apply(a, b, f, 'union', 0.15)
        v, q = g.mesh_arrays()
        ob = bpy.data.objects.new(f'herd_{k}', sdf.mesh_from_arrays(f'herd_{k}', v, q)); coll.objects.link(ob)
        ob.data.materials.append(herd_m)
        dd = 30 + (k % 3) * 6 + rng.uniform(-2, 2); aa = np.radians(-40 - 14 + k * 3.6 + rng.uniform(-1, 1))
        ob.location = (dd * np.sin(aa), dd * np.cos(aa) - 4.0, 0)
        ob.rotation_euler = (0, 0, np.radians(-90 + rng.uniform(-15, 15)))
        ob.parent = slide
        herd.append(ob)
    objs['herd'] = herd
    # dust motes in the warm backlight
    dv = []; df = []
    for k in range(260):
        c = np.array([rng.uniform(-4, 4), rng.uniform(-4, 5), rng.uniform(0.1, 2.6)])
        s = rng.uniform(0.0018, 0.004)
        base = len(dv)
        for o in ((s, 0, 0), (-s, 0, 0), (0, s, 0), (0, -s, 0), (0, 0, s), (0, 0, -s)):
            dv.append(tuple(c + o))
        df += [(base + 0, base + 2, base + 4), (base + 2, base + 1, base + 4), (base + 1, base + 3, base + 4), (base + 3, base + 0, base + 4),
               (base + 2, base + 0, base + 5), (base + 1, base + 2, base + 5), (base + 3, base + 1, base + 5), (base + 0, base + 3, base + 5)]
    dm = new_mat('M_dust'); dm.surface_render_method = 'BLENDED'
    t = NT(dm)
    rg = t.n('ShaderNodeGroup'); rg.node_tree = reveal_group()
    em = t.n('ShaderNodeEmission'); em.inputs['Color'].default_value = (1.0, 0.78, 0.48, 1); em.inputs['Strength'].default_value = 1.1
    tr = t.n('ShaderNodeBsdfTransparent'); mx = t.n('ShaderNodeMixShader')
    mul = t.n('ShaderNodeMath', operation='MULTIPLY'); mul.inputs[1].default_value = 0.7
    t.l(rg.outputs[0], mul.inputs[0])
    t.l(mul.outputs[0], mx.inputs['Fac']); t.l(tr.outputs[0], mx.inputs[1]); t.l(em.outputs[0], mx.inputs[2])
    o = t.n('ShaderNodeOutputMaterial'); t.l(mx.outputs[0], o.inputs[0])
    dust = mesh_obj('dust', dv, df, coll, dm)
    objs['dust'] = dust
    return objs


# ------------------------------------------------------------------ camera path
def cam_shots():
    """keys: (t, az, elev, dist, lens, target-name-or-xyz, fstop)"""
    return [
        (0.0, -60, 8, 1.30, 70, 'skull', 4.0),
        (1.5, -60, 8, 1.20, 70, 'skull', 4.0),
        (7.0, 0, 12, 2.45, 50, (0, 0.03, 0.55), 11.0),
        (10.5, 30, 12, 2.65, 50, (0, 0.03, 0.55), 11.0),
        (13.0, 60, 10, 3.15, 50, (0, 0.03, 0.55), 11.0),
        (13.9, 52, 7, 1.05, 85, 'head', 2.0),
        (16.5, 25, 6, 1.0, 85, 'head', 2.0),
        (18.0, 55, 2, 1.30, 60, 'leg', 4.0),
        (19.0, 70, 2, 1.05, 60, 'paw', 3.2),
        (21.0, 40, 6, 3.15, 50, (0, 0.03, 0.55), 8.0),
        (28.0, 400, 18, 3.15, 50, (0, 0.03, 0.55), 8.0),
        (29.0, 400, 5, 2.85, 50, (0, -0.15, 0.60), 5.6),
        (30.0, 400, 4, 2.55, 50, (0, -0.22, 0.62), 5.6),
    ]


def dist_for_az(az, base):
    # keep the cat filling ~70 % of the frame width: further away in side views
    return base * (0.80 + 0.20 * abs(np.sin(np.radians(az))))
