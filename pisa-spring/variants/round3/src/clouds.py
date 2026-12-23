"""Cumulus clouds as a real Cycles volume, rendered once with alpha from the film camera (units: km).
Blender -b --factory-startup -P src/clouds.py -- out size samples [seed threshold]"""
import bpy, sys, os, math, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import renderset
a = sys.argv[sys.argv.index('--') + 1:]
out, size, spp = a[0], int(a[1]), int(a[2])
seed = float(a[3]) if len(a) > 3 else 3.0
thr = float(a[4]) if len(a) > 4 else .54
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 8.5, 2.05), scale=(15, 10, 2.1))
ob = bpy.context.object
m = bpy.data.materials.new('cloud'); m.use_nodes = True
t = m.node_tree; t.nodes.clear()
L = t.links.new


def n(kind, inp=None, **kw):
    q = t.nodes.new('ShaderNode' + kind)
    for k, v in kw.items(): setattr(q, k, v)
    for k, v in (inp or {}).items():
        if hasattr(v, 'links'): L(v, q.inputs[k])
        else: q.inputs[k].default_value = v
    return q


mt = lambda op, a, b=0., c=0., cl=False: n('Math', {0: a, 1: b, 2: c}, operation=op, use_clamp=cl).outputs[0]
p = n('NewGeometry').outputs['Position']
p = n('VectorMath', {0: p, 1: (seed * 7.3, seed * 3.1, 0)}, operation='ADD').outputs[0]
z = n('SeparateXYZ', {0: n('NewGeometry').outputs['Position']}).outputs[2]
big = n('TexNoise', {'Vector': n('Mapping', {'Vector': p, 'Scale': (1, 1, .55)}).outputs[0], 'Scale': .42, 'Detail': 2., 'Roughness': .5}).outputs['Fac']
det = n('TexNoise', {'Vector': p, 'Scale': 2.1, 'Detail': 11., 'Roughness': .70}).outputs['Fac']
h = mt('SUBTRACT', z, 1.12)
base = mt('MULTIPLY', h, 9.0, cl=True)                       # flat bottoms
fall = mt('MULTIPLY', h, .115)                               # narrower towards the top
d = mt('SUBTRACT', mt('SUBTRACT', big, thr), fall)
vor = lambda sc, k: mt('MULTIPLY', n('TexVoronoi', {'Vector': wp, 'Scale': sc}, feature='SMOOTH_F1').outputs['Distance'], k)
wv = n('TexNoise', {'Vector': p, 'Scale': 3.0, 'Detail': 3.}).outputs['Color']
wp = n('VectorMath', {0: p, 1: n('VectorMath', {0: wv, 'Scale': .16}, operation='SCALE').outputs[0]}, operation='ADD').outputs[0]
bil = mt('ADD', vor(1.5, .20), mt('ADD', vor(3.6, .11), mt('ADD', vor(8.5, .06), vor(19., .035))))       # rounded lobes
d = mt('ADD', mt('SUBTRACT', d, mt('SUBTRACT', bil, .17)), mt('MULTIPLY', mt('SUBTRACT', det, .5), .20))
d = mt('MULTIPLY', mt('MULTIPLY', d, 60., cl=True), base)
v = n('VolumePrincipled', {'Color': (1, 1, 1, 1), 'Density': mt('MULTIPLY', d, 80.), 'Anisotropy': .6})
o = n('OutputMaterial'); L(v.outputs[0], o.inputs['Volume'])
ob.data.materials.append(m)
AZ, EL = math.radians(218), math.radians(40)
from mathutils import Vector
sv = Vector((math.sin(AZ) * math.cos(EL), math.cos(AZ) * math.cos(EL), math.sin(EL)))
s = bpy.data.lights.new('sun', 'SUN'); s.energy, s.color, s.angle = 5.0, (1, .93, .83), .01
so = bpy.data.objects.new('sun', s); sc.collection.objects.link(so); so.rotation_euler = sv.to_track_quat('Z', 'Y').to_euler()
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
w.node_tree.nodes['Background'].inputs[0].default_value = (.36, .52, .85, 1); w.node_tree.nodes['Background'].inputs[1].default_value = .55
c = bpy.data.cameras.new('c'); co = bpy.data.objects.new('c', c); sc.collection.objects.link(co); sc.camera = co
co.rotation_euler = (math.pi / 2, 0, 0); c.lens, c.shift_y, c.clip_end = 50 / 1.06, .36 / 1.06, 100       # 6 % margin for the camera shake
renderset.setup(sc, size, spp)
sc.render.film_transparent = True
sc.render.image_settings.color_mode = 'RGBA'
sc.render.image_settings.file_format = 'OPEN_EXR'
sc.render.image_settings.color_depth = '16'
cy = sc.cycles
cy.volume_bounces, cy.max_bounces, cy.volume_biased, cy.volume_step_rate, cy.volume_max_steps = 16, 18, True, .6, 512
cy.sample_clamp_indirect = 0
t0 = time.time()
sc.render.filepath = out
bpy.ops.render.render(write_still=True)
im = bpy.data.images.load(out)
A = np.empty(im.size[0] * im.size[1] * 4, np.float32); im.pixels.foreach_get(A)
A = A.reshape(im.size[1], im.size[0], 4)
al, num, den = A[..., 3], 0, 0
g = (al + sum(np.roll(al, d, ax) for d in (-1, 1) for ax in (0, 1))) / 5            # guide
for dy in range(-3, 4):
    for dx in range(-3, 4):
        S = np.roll(A, (dy, dx), (0, 1)); gs = np.roll(g, (dy, dx), (0, 1))
        w_ = np.exp(-(dx * dx + dy * dy) / 2.2 - ((gs - g) / .10) ** 2)[..., None]
        num, den = num + S * w_, den + w_
im.pixels.foreach_set((num / den).astype(np.float32).ravel()); im.save()
im.reload() #                               # quick look over a flat blue sky
A = np.empty(im.size[0] * im.size[1] * 4, np.float32); im.pixels.foreach_get(A)
A = A.reshape(im.size[1], im.size[0], 4)[::-1]
rgb = A[..., :3] * .55 + (1 - A[..., 3:]) * np.array([.05, .15, .42])
rgb = np.clip(rgb, 0, 1) ** (1 / 2.2)
np.save(out[:-4] + '.npy', (rgb * 255).astype(np.uint8))
print('CLOUDS', out, round(time.time() - t0, 1), flush=True)
