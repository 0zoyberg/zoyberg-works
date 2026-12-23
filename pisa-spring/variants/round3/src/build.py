"""Builds scene.blend from code only.  Blender -b --factory-startup -P src/build.py"""
import bpy, sys, os, math, time, json
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
T00 = time.time()
from meshlib import MB, TAU, polar
import materials, tower, setting, crane, motion
from mathutils import Matrix, Vector

ROOT = materials.ROOT
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
M = materials.make_all()


def coll(name):
    c = bpy.data.collections.new(name)
    sc.collection.children.link(c)
    return c


C_T, C_S, C_C, C_P, C_L = [coll(n) for n in ('tower', 'set', 'crane', 'people', 'lawn')]
info = {}
# ------------------------------------------------------------------------------- tower + rig
mb, cols, ring_pt, pole = tower.build_tower()
total = sum(cols.values())
assert total == 207 and cols == {'ground': 15, 'galleries': 180, 'belfry': 12}, cols
info['columns'] = dict(cols, total=total)
tw = mb.to_object('tower', [M[k] for k in tower.MATS], C_T)

arm = bpy.data.armatures.new('spine')
rig = bpy.data.objects.new('spine', arm)
C_T.objects.link(rig)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='EDIT')
prev = None
for i in range(motion.NB):
    b = arm.edit_bones.new(f'b{i:02d}')
    b.head, b.tail, b.roll = (0, 0, i * motion.BL), (0, 0, (i + 1) * motion.BL), 0
    if prev:
        b.parent, b.use_connect = prev, True
    prev = b
bpy.ops.object.mode_set(mode='OBJECT')
for pb in rig.pose.bones:
    pb.rotation_mode = 'QUATERNION'
rig.hide_render = True


def skin(ob):
    """Weights by height only, linear between the two nearest bone centres (steps of 1/1024 of a bone)."""
    z = np.empty(len(ob.data.vertices) * 3, np.float32)
    ob.data.vertices.foreach_get('co', z)
    f = np.clip(z[2::3] / motion.BL - .5, 0, motion.NB - 1)
    q = np.round(f * 1024).astype(int)
    vg = [ob.vertex_groups.new(name=f'b{i:02d}') for i in range(motion.NB)]
    order = np.argsort(q, kind='stable')
    u, st = np.unique(q[order], return_index=True)
    for val, idx in zip(u, np.split(order, st[1:])):
        i, w = val // 1024, (val % 1024) / 1024
        idx = idx.tolist()
        if w < 1:
            vg[i].add(idx, 1 - w, 'REPLACE')
        if w > 0:
            vg[i + 1].add(idx, w, 'REPLACE')
    md = ob.modifiers.new('spine', 'ARMATURE')
    md.object = rig


skin(tw)
# axis probe for the angle test: two vertices on the axis, base centre and top centre
pr = bpy.data.meshes.new('axis_probe')
pr.from_pydata([(0, 0, 0), (0, 0, 56), tuple(float(x) for x in ring_pt)], [(0, 1)], [])
po = bpy.data.objects.new('axis_probe', pr); C_T.objects.link(po); skin(po); po.hide_render = True

# flag: two shape keys (sine and cosine of a travelling wave) give a loop with a 15 s period
fl = MB()
nx, nz = 28, 14
u, v = np.meshgrid(np.linspace(0, 1, nx), np.linspace(0, 1, nz), indexing='ij')
d = np.array([.93, -.36, 0])
P0 = np.array(pole) + np.stack([d[0] * u * 2.3, d[1] * u * 2.3, -v * 1.55 - .22 * u ** 1.5], -1)
fl.grid(P0, 0, uv=np.stack([u, 1 - v], -1))
flag = fl.to_object('flag', [M['flag']], C_T, 80)
flag.shape_key_add(name='Basis')
nrm = np.array([-d[1], d[0], 0])
for nm, fn in (('sin', np.sin), ('cos', np.cos)):
    k = flag.shape_key_add(name=nm)
    k.slider_min, k.slider_max = -1, 1
    a = .26 * u ** .8 * fn(u * 7.5 - v * 1.4)
    k.data.foreach_set('co', (P0 + a[..., None] * nrm + np.array([0, 0, -1]) * (.05 * u * fn(u * 6))[..., None]).astype(np.float32).ravel())
flag.data.shape_keys.key_blocks['cos'].value = 1.0
skin(flag)

bells = []
for i, b in enumerate(tower.build_bells()):
    p = polar(b['theta'], b['r_ring'], b['z'])
    o1 = b['bell'].to_object(f'bell{i}', [M['bronze'], M['iron']], C_T)
    o2 = b['beam'].to_object(f'beam{i}', [M['wood'], M['iron']], C_T)
    for o in (o1, o2):
        o['hang'] = [float(x) for x in p]
        o['theta'] = b['theta']
    bells.append(b)
info['bells'] = len(bells)
rig['ring_pt'] = [float(x) for x in ring_pt]

# ------------------------------------------------------------------------------- set
setting.cathedral().to_object('cathedral', [M[k] for k in ('c_wall', 'c_marble', 'c_grey', 'c_dark', 'c_lead', 'c_marble')], C_S)
setting.trench().to_object('trench', [M[k] for k in ('t_floor', 't_wall', 'coping', 'iron', 'pave')], C_S)
setting.ground().to_object('ground', [M['lawn'], M['pave']], C_S)
setting.hills().to_object('hills', [M[f'hill{i}'] for i in range(3)], C_S)
rg = np.random.default_rng(9)
patches = [setting.grass_patch(s).to_object(f'grass{s}', [M['blades']], C_L, 180) for s in range(5)]
cam_xy = setting.CAM[:2]
ng = 0
for y in np.arange(-106, -22, 2.0):
    dist = y - cam_xy[1]
    hw = .36 * (dist + 2) + 2
    for x in np.arange(math.floor((cam_xy[0] - hw) / 2) * 2, cam_xy[0] + hw + 2, 2.0):
        o = bpy.data.objects.new('g', patches[rg.integers(5)].data)
        o.location = (x, y, 0)
        o.rotation_euler = (0, 0, rg.integers(4) * math.pi / 2 + rg.normal(0, .02))
        C_L.objects.link(o)
        ng += 1
for p in patches:
    p.hide_render = p.hide_viewport = True
info['grass_patches'] = ng


def scatter(src, places, c=C_S):
    for x, y, s in places:
        a = src[rg.integers(len(src))]
        o = bpy.data.objects.new(a.name + '_i', a.data)
        o.location, o.rotation_euler = (x, y, 0), (0, 0, rg.uniform(0, TAU))
        o.scale = (s * rg.uniform(.9, 1.1), s * rg.uniform(.9, 1.1), s * rg.uniform(.92, 1.12))
        c.objects.link(o)


cy = [setting.cypress(s).to_object(f'cypress{s}', [M['cypress'], M['bark']], C_S) for s in range(7)]
br = [setting.broad(s, pine=s == 2).to_object(f'tree{s}', [M['tree'], M['bark']], C_S) for s in range(3)]
for o in cy + br:
    o.hide_render = o.hide_viewport = True
scatter(cy, [(27, 66, .95), (30.5, 69, 1.15), (34, 65, 1.0), (47, 72, 1.2), (50.5, 74, 1.05), (54, 71, .9), (63, 78, 1.2), (-14, 92, 1.1),
             (-9, 96, 1.25), (-4, 93, .95), (15, 98, 1.1), (19, 101, .9), (69, 90, 1.1), (73, 92, 1.2)])
scatter(br, [(x, rg.uniform(112, 150), rg.uniform(.8, 1.35)) for x in np.arange(-10, 110, 7.5)])
scatter(br, [(41, 84, .8), (58, 95, 1.0), (24, 90, .8), (8, 108, 1.0), (1, 112, 1.1), (-150, 90, 1.3), (-135, 70, 1.2)])
hd = setting.hedge(44).to_object('hedge', [M['hedge'], M['bark']], C_S); hd.location = (52, 58, 0)
for i, (x, y, a, w, d, h, fl_, nw, pl) in enumerate([
        (40, 108, .05, 20, 11, 9.5, 3, 6, 'plaster_y'), (60, 106, .0, 17, 11, 8.0, 2, 5, 'plaster_o'), (78, 110, -.06, 18, 11, 10.5, 3, 5, 'plaster_w'),
        (20, 128, .02, 24, 11, 8.0, 2, 7, 'plaster_o'), (-3, 134, .0, 20, 11, 8.8, 3, 6, 'plaster_y'), (98, 112, -.1, 20, 11, 8.5, 2, 6, 'brick')]):
    o = setting.house(w, d, h, fl_, nw, seed=i).to_object(f'house{i}', [M[k] for k in (pl, 'tiles', 'win', 'shutter', 'trim')], C_S)
    o.location, o.rotation_euler = (x, y, 0), (0, 0, a)

# ------------------------------------------------------------------------------- crane
CM = [M[k] for k in crane.MATS]


def origin(ob, p):
    ob.data.transform(Matrix.Translation(-Vector(p)))
    ob.location = p


crane.carrier().to_object('crane_base', CM, C_C)
bo = crane.boom().to_object('crane_boom', CM, C_C); origin(bo, crane.FOOT.tolist())
ji = crane.jib().to_object('crane_jib', CM, C_C); origin(ji, crane.HEAD.tolist())
ji.parent = bo
ji.matrix_parent_inverse = Matrix.Translation(-Vector(crane.FOOT.tolist()))
tip = bpy.data.objects.new('boom_tip', None); C_C.objects.link(tip)
tip.parent = ji; tip.matrix_parent_inverse = Matrix.Identity(4)
tip.location = Vector((crane.TIP - crane.HEAD).tolist())
hk = crane.hook().to_object('hook', CM, C_C)
cb = MB(); cb.tube(np.stack([np.zeros(33), np.zeros(33), np.linspace(0, 1, 33)], -1), .055, 8, cap=False)
cable = cb.to_object('cable', [M['cable']], C_C)
cable.shape_key_add(name='Basis')
k = cable.shape_key_add(name='sag')
co = np.empty(len(cable.data.vertices) * 3, np.float32); cable.data.vertices.foreach_get('co', co)
co = co.reshape(-1, 3); co[:, 0] += 4 * co[:, 2] * (1 - co[:, 2])
k.data.foreach_set('co', co.ravel())

# ------------------------------------------------------------------------------- people
CLO = {'t0': (.55, .06, .05), 't1': (.10, .20, .42), 't2': (.70, .68, .62), 't3': (.62, .42, .06), 't4': (.06, .07, .09), 't5': (.16, .33, .20),
       't6': (.45, .30, .36), 'b0': (.06, .08, .15), 'b1': (.30, .25, .17), 'b2': (.04, .04, .045), 'h0': (.05, .03, .02), 'h1': (.22, .13, .05),
       'h2': (.35, .33, .30)}
CL = {k: materials.plain('cloth_' + k, c, .85, var=.12, scale=4) for k, c in CLO.items()}
who = [(-19.5, -18.2, .5, 't0', 'b0', 'h0', 0), (-18.6, -18.9, -2.6, 't2', 'b1', 'h1', 1), (13.6, -19.0, .15, 't1', 'b1', 'h0', 0),
       (17.8, -18.0, -.3, 't3', 'b2', 'h2', 0), (18.7, -18.4, .4, 't6', 'b0', 'h1', 0), (29.5, -17.6, .6, 't4', 'b0', 'h0', 0),
       (-9.4, -18.6, -.1, 't5', 'b2', 'h0', 0), (6.2, -17.9, -.2, 't4', 'b0', 'h2', 0), (30.3, -18.3, 1.6, 't1', 'b2', 'h1', 0), (14.4, -18.4, -.5, 't4', 'b2', 'h1', 1)]
for i, (x, y, a, t, b, h, sk) in enumerate(who):
    e = bpy.data.objects.new(f'person{i}', None); C_P.objects.link(e)
    e.location, e.rotation_euler = (x, y, .035), (0, 0, a)
    for nm, (m, pv) in setting.person(40 + i, h=1.60 + .05 * (i * 5 % 6), skirt=bool(sk), look_up=.42).items():
        o = m.to_object(f'p{i}_{nm}', [CL[t], CL[b], M['skin'], CL[h], M['shoes'], CL['t4']], C_P, 60)
        origin(o, pv)
        o.parent = e
        if nm.startswith('leg'):
            o.rotation_euler = ((1 if nm[-1] == 'L' else -1) * (.10 + .05 * (i % 3)), 0, 0)
        if nm.startswith('arm'):                                # some shade their eyes or hold a phone up
            up = {0: ('R', 2.3), 3: ('L', 1.7), 6: ('R', 1.5), 8: ('L', 2.4)}.get(i, ('', 0))
            o.rotation_euler = (up[1] if nm[-1] == up[0] else .12 * (-1) ** i, (.10 if nm[-1] == 'L' else -.10), 0)
info['people'] = len(who)

# ------------------------------------------------------------------------------- light, sky, camera
AZ_S, EL = math.radians(218), math.radians(40)          # compass-like: 0 = +Y, clockwise; 218 = left front of the camera
sv = Vector((math.sin(AZ_S) * math.cos(EL), math.cos(AZ_S) * math.cos(EL), math.sin(EL)))
sun = bpy.data.lights.new('sun', 'SUN')
sun.energy, sun.color, sun.angle = 9.4, (1.0, .875, .73), math.radians(.55)
so = bpy.data.objects.new('sun', sun); sc.collection.objects.link(so)
so.rotation_euler = sv.to_track_quat('Z', 'Y').to_euler()
wd = bpy.data.worlds.new('sky'); sc.world = wd; wd.use_nodes = True
t = wd.node_tree; bg = t.nodes['Background']
sk = t.nodes.new('ShaderNodeTexSky')
sk.sky_type, sk.sun_disc, sk.sun_elevation, sk.sun_rotation = 'MULTIPLE_SCATTERING', False, EL, AZ_S
sk.aerosol_density, sk.ozone_density, sk.altitude = .6, 1.6, 0
hs = t.nodes.new('ShaderNodeHueSaturation'); hs.inputs['Saturation'].default_value, hs.inputs['Hue'].default_value = 1.06, .512
t.links.new(sk.outputs[0], hs.inputs['Color']); t.links.new(hs.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = .035

cam = bpy.data.cameras.new('cam'); co = bpy.data.objects.new('cam', cam); sc.collection.objects.link(co); sc.camera = co
co.location, co.rotation_euler = setting.CAM.tolist(), (math.pi / 2, 0, 0)
cam.lens, cam.sensor_width, cam.shift_y, cam.clip_end = 50, 36, .36, 20000
sc.render.resolution_x = sc.render.resolution_y = 1080
sc.render.fps, sc.frame_start, sc.frame_end = 24, 1, 360
sc.view_settings.view_transform = 'AgX'
sc.view_settings.look = 'AgX - High Contrast'
sc.view_settings.exposure = .17
if os.path.exists(f'{ROOT}/tex/clouds.exr'):
    
    im = bpy.data.images.load(f'{ROOT}/tex/clouds.exr'); im.alpha_mode = 'CHANNEL_PACKED'      # colour is already multiplied by alpha
    n = materials.N('clouds'); D = 8600.0; W = D * .72 * 1.06
    tx = n.n('TexImage', {'Vector': n.attr('uvp', 'Vector')}, image=im, extension='CLIP')
    z = n.n('SeparateXYZ', {0: n.attr('uvp', 'Vector')}).outputs[1]
    f = n.math('MULTIPLY', n.n('LightPath').outputs['Is Camera Ray'], n.ramp(z, [(.17, .25), (.34, 1.)]))
    em = n.n('Emission', {'Color': tx.outputs[0], 'Strength': n.math('MULTIPLY', f, .95)}, name='cloud_gain').outputs[0]
    tr = n.n('BsdfTransparent', {'Color': n.math('SUBTRACT', 1.0, n.math('MULTIPLY', tx.outputs[1], f))}).outputs[0]
    n.t.links.new(n.n('AddShader', {0: em, 1: tr}).outputs[0], n.out.inputs[0])
    zc = 1.7 + .36 * D * .72
    cp = MB(); cp.add([[-4 - W / 2, D - 120, zc - W / 2], [-4 + W / 2, D - 120, zc - W / 2], [-4 + W / 2, D - 120, zc + W / 2], [-4 - W / 2, D - 120, zc + W / 2]],
                      quads=[[0, 1, 2, 3]], uv=[[0, 0], [1, 0], [1, 1], [0, 1]])
    o = cp.to_object('cloud_plate', [n.m], C_S); o.visible_shadow = o.visible_diffuse = o.visible_glossy = False
dg = bpy.context.evaluated_depsgraph_get()
obs = [o for o in sc.objects if o.type == 'MESH' and not o.hide_render]
info['objects'] = len(obs)
info['vertices_unique'] = int(sum(len(m.vertices) for m in bpy.data.meshes))
info['vertices_instanced'] = int(sum(len(o.data.vertices) for o in obs))
info['build_seconds'] = round(time.time() - T00, 1)
bpy.ops.wm.save_as_mainfile(filepath=f'{ROOT}/scene.blend', compress=False)
json.dump(info, open(f'{ROOT}/logs/build.json', 'w'), indent=1)
print('BUILD', info)
