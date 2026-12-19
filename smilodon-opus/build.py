# build.py - Smilodon fatalis, sculpted in plasticine from the skull to the living animal.
# Run headless:  blender -b -P build.py            (Blender 5.3)
# Everything is procedural: SDF clay modelling, programmatic sculpt strokes, procedural materials.
import sys, os, time, json
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
import bpy
from mathutils import Vector, Matrix

T_START = time.time()
LOG = {}


def log(*a):
    print(f'[{time.time() - T_START:7.1f}s]', *a, flush=True)


bpy.ops.wm.read_factory_settings(use_empty=True)
import refgeo
from smil import sdf, skull as skullmod, skeleton, body, sculpt, rig, scene, accuracy
from smil import timeline as TL

rng = np.random.default_rng(1753)
sc = bpy.context.scene
sc.render.fps = TL.FPS
sc.frame_start, sc.frame_end = 1, TL.FRAMES
sc.unit_settings.system = 'METRIC'

# ---------------------------------------------------------------- collections
def coll(name):
    c = bpy.data.collections.new(name); sc.collection.children.link(c); return c


C = {n: coll(n) for n in ('00_studio', '01_bones', '02_blobs', '03_forms', '04_detail', '05_fur', '06_paint', '07_alive', 'rig')}
for n in ('04_detail', '05_fur', '06_paint'):
    C[n]['note'] = 'pass stored as shape keys / paint layers on the single body mesh (03_forms/body_clay)'

M = {
    'bone': scene.clay_material('M_bone_ivory', (0.86, 0.80, 0.66), 0.50, 0.25, 0.30),
    'sabre': scene.clay_material('M_sabre_ivory', (0.90, 0.78, 0.56), 0.42, 0.28, 0.22),
    'muscle': scene.clay_material('M_muscle_terracotta', (0.70, 0.33, 0.21), 0.55, 0.30, 0.30),
}

# ---------------------------------------------------------------- references -> body model
t0 = time.time()
rg = refgeo.RefGeo()
bm = body.BodyModel(rg)
log('reference geometry: H=%.3f L=%.3f W=%.3f' % (rg.H, rg.Lxy, rg.W))

# ---------------------------------------------------------------- 01 bones
t_b = time.time()
sk = skeleton.SkeletonBuilder(bm, skull_len=0.335, skull_anchor=(0, -0.738, 0.800), skull_tilt=14.0)
sk.build_list()
sb = sk.sb
group_rank = {'skull': 0, 'spine': 1, 'ribs': 2, 'girdle': 3, 'limb': 4, 'paw': 5}


def order_key(i_b):
    i, b = i_b
    r = group_rank[b.group]
    if b.group == 'spine' and b.name.startswith('Ca'):
        r = 9          # the tail comes last
    if b.group == 'spine':
        sub = {'C': 0, 'T': 1, 'L': 2, 's': 3}.get(b.name[0], 4)
        return (r, sub, i)
    return (r, 0, i)


ordered = [b for _, b in sorted(enumerate(sk.bones), key=order_key)]
bone_objs = []
mesh_cache = {}
total_bone_verts = 0
for order, b in enumerate(ordered):
    if b.name == 'skull':
        g = sb.skull_grid(); v, q = g.mesh_arrays()
        v = np.array([sk.skullT @ Vector(p) for p in v])
    elif b.name == 'mandible':
        g = sb.mandible_grid(); v, q = g.mesh_arrays()
        v = np.array([sk.skullT @ Vector(p) for p in v])
    else:
        v, q = skeleton.bone_mesh(b)
    v = np.asarray(v, np.float64)
    c = v.mean(0)
    me = sdf.mesh_from_arrays(b.name, v - c, q)
    ob = bpy.data.objects.new(b.name, me); C['01_bones'].objects.link(ob)
    ob.location = Vector(c)
    ob.data.materials.append(M['bone'])
    ob['stage'] = 1; ob['order'] = order; ob['group'] = b.group; ob['rig_bone'] = b.rig
    bone_objs.append(ob)
    total_bone_verts += len(v)
# sabres: separate warmer-ivory objects that stay through every pass
sabres = []
sk.L['sabre_root'] = {}
for s in (1, -1):
    g, pts = sb.sabre_grid(s)
    v, q = g.mesh_arrays()
    v = skullmod.serrate(v.astype(np.float64), pts, 0.00035, 0.0022)
    v = np.array([sk.skullT @ Vector(p) for p in v])
    c = v.mean(0)
    me = sdf.mesh_from_arrays(f'sabre_{"L" if s > 0 else "R"}', v - c, q)
    ob = bpy.data.objects.new(me.name, me); C['01_bones'].objects.link(ob); C['03_forms'].objects.link(ob)
    ob.location = Vector(c); ob.data.materials.append(M['sabre'])
    ob['stage'] = 1; ob['order'] = -1; ob['stays'] = True; ob['rig_bone'] = 'head'
    sabres.append(ob)
    sk.L['sabre_root'][s] = np.array(sk.skullT @ Vector(sb.P(116, 305, 66 * s)))
LOG['bones'] = len(bone_objs); LOG['bone_verts'] = total_bone_verts
LOG['time_01_bones'] = time.time() - t_b
log(f'bones: {len(bone_objs)} objects, {total_bone_verts} verts')

# ---------------------------------------------------------------- 02 blobs (muscle balls)
t_m = time.time()
blob_defs = sculpt.muscle_blobs(sk)
# keep every blob inside the body silhouette: test the body field (without blobs) at the centre
g_test = bm.build_grid(vs=0.008)
def field_at(g, p):
    i = np.clip(((np.asarray(p) - g.lo) / g.vs).round().astype(int), 0, g.n - 1)
    return float(g.f[i[0], i[1], i[2]])
sphere_me = bpy.data.meshes.new('blob_sphere')
import bmesh
bmm = bmesh.new(); bmesh.ops.create_uvsphere(bmm, u_segments=40, v_segments=24, radius=1.0); bmm.to_mesh(sphere_me); bmm.free()
sdf.shade_smooth(sphere_me)
sphere_me.materials.append(M['muscle'])
blob_objs = []; blob_final = []
for k, (n, c, r) in enumerate(blob_defs):
    d = field_at(g_test, c)
    scale = 1.0
    if d > -0.5 * r.min():
        scale = max(0.45, min(1.0, (-d + 0.02) / r.min()))
    r2 = r * scale
    ob = bpy.data.objects.new(f'blob_{k:02d}_{n}', sphere_me)      # one shared mesh: instanced
    C['02_blobs'].objects.link(ob)
    ob.location = Vector(c); ob.scale = Vector(r2)
    ob['stage'] = 2; ob['order'] = k
    blob_objs.append(ob); blob_final.append((c, r2))
LOG['blobs'] = len(blob_objs); LOG['time_02_blobs'] = time.time() - t_m
log(f'blobs: {len(blob_objs)}')

# ---------------------------------------------------------------- 03 forms: one clay mesh
t_f = time.time()
g = bm.build_grid(vs=0.0045, blobs=[(c, r * 0.92) for c, r in blob_final])
v, q = g.mesh_arrays()
me = sdf.mesh_from_arrays('body_clay', v, q)
bodyo = bpy.data.objects.new('body_clay', me); C['03_forms'].objects.link(bodyo)
sdf.apply_modifiers(bodyo, [('SMOOTH', dict(factor=0.7, iterations=5))])
VOXEL = 0.0021
sdf.apply_modifiers(bodyo, [('REMESH', dict(mode='VOXEL', voxel_size=VOXEL, adaptivity=0.0, use_smooth_shade=True))])
sdf.apply_modifiers(bodyo, [('SMOOTH', dict(factor=0.5, iterations=3))])
me = bodyo.data
sdf.shade_smooth(me)
nv = len(me.vertices)
P = np.empty(nv * 3); me.vertices.foreach_get('co', P); P = P.reshape(-1, 3)
N = np.empty(nv * 3); me.vertex_normals.foreach_get('vector', N); N = N.reshape(-1, 3)
bodyo['stage'] = 3
LOG['vertices'] = nv; LOG['time_03_forms'] = time.time() - t_f
log(f'body mesh: {nv} verts')

# ---------------------------------------------------------------- 04 detail + 05 fur (shape keys)
t_d = time.time()
grid = sculpt.HashGrid(P, 0.03)
L = sk.L
L['elbow_y'] = {1: L['FL']['elbow'][1], -1: L['FR']['elbow'][1]}
L['paws'] = {leg: (L[leg]['toe'], L[leg]['mcp'] if leg[0] == 'F' else L[leg]['mtp'], L[leg]['width'], L[leg]['sign']) for leg in ('FL', 'FR', 'HL', 'HR')}
# claw tips projected onto the paw surface
L['claw_tips'] = [P[np.argmin(np.sum((P - c) ** 2, 1))] for c in sk.claw_tips]
S_det, n_det = sculpt.detail_pass(P, N, L, rng, grid)
LOG['time_04_detail'] = time.time() - t_d
log(f'detail strokes: {n_det}')
t_u = time.time()
flow = sculpt.hair_flow(P, N, L)
reg = sculpt.fur_region(P, N)
fur = []
for r_i, (kname, a, b) in enumerate(TL.FUR_PASSES):
    S_f, n_f = sculpt.fur_pass(P, N, flow, reg, rng, grid, r_i)
    fur.append((kname, S_f, n_f))
    log(f'fur pass {kname}: {n_f} strokes')
LOG['time_05_fur'] = time.time() - t_u
# blink: the eyelids close over the painted eye (socket filled)
S_blink = np.zeros(nv)
for e in L['eyes']:
    r = np.linalg.norm(P - e, axis=1)
    S_blink += 0.0105 * np.exp(-(r / 0.0145) ** 2)

bodyo.shape_key_add(name='Basis', from_mix=False)
def add_key(name, co):
    kb = bodyo.shape_key_add(name=name, from_mix=False)
    kb.data.foreach_set('co', co.astype(np.float32).ravel())
    kb.value = 0.0
    return kb
# 'grow': the skin starts shrunk onto the blobs and swells outwards over them
shrink = 0.032 * np.clip((P[:, 2] - 0.05) / 0.4, 0.35, 1.0)
K = {}
K['grow'] = add_key('03_grow', P - N * shrink[:, None])
K['detail'] = add_key('04_detail', P + N * S_det[:, None])
for kname, S_f, n_f in fur:
    K[kname] = add_key(kname, P + N * S_f[:, None])
K['blink'] = add_key('blink', P + N * S_blink[:, None])
strokes_total = n_det + sum(f[2] for f in fur)
LOG['strokes_detail'] = n_det; LOG['strokes_fur'] = [f[2] for f in fur]; LOG['strokes_total'] = strokes_total
log(f'total strokes {strokes_total}')

# ---------------------------------------------------------------- 06 paint (vertex attributes + layered clay paint)
t_p = time.time()
masks = sculpt.paint_masks(P, N, L, bm, rng, grid)
for k, v_ in masks.items():
    scene.set_attr(me, 'm_' + k, v_)
body_mat, PCTRL = scene.body_material()
me.materials.append(body_mat)
LOG['time_06_paint'] = time.time() - t_p
log('paint masks:', ', '.join(f'{k}={v_.mean():.3f}' for k, v_ in masks.items()))

# ---------------------------------------------------------------- rig + skin
t_r = time.time()
arm = rig.build_armature(sk)
for c_ in arm.users_collection:
    c_.objects.unlink(arm)
C['rig'].objects.link(arm)
rig.skin_weights(bodyo, arm, sk)
for ob in bone_objs + sabres:
    rig.parent_to_bone(ob, arm, ob['rig_bone'] if ob['rig_bone'] in arm.data.bones else 'chest')
# focus empties
eye_l = L['eyes'][0]
sab = L['sabre_root'][1] + np.array([0, 0.02, -0.07])
fh = bpy.data.objects.new('FOCUS_head', None); fh.location = Vector((eye_l + sab) / 2); C['rig'].objects.link(fh)
fp = bpy.data.objects.new('FOCUS_paw', None); fp.location = Vector(L['FL']['toe'] + np.array([0, 0.03, 0.035])); C['rig'].objects.link(fp)
rig.parent_to_bone(fh, arm, 'head'); rig.parent_to_bone(fp, arm, 'hand_L')
# whiskers: thin pale clay threads rolled out of the whisker pads (appear with the 'nose & lips' paint layer)
WHISKERS = []
for s_ in (1, -1):
    pad = np.array(sculpt.onsurf(P, L['nose'] + np.array([s_ * 0.026, 0.020, -0.022])))
    cu = bpy.data.curves.new(f'whiskers_{"L" if s_ > 0 else "R"}', 'CURVE'); cu.dimensions = '3D'
    cu.bevel_depth = 0.00075; cu.bevel_resolution = 2; cu.use_fill_caps = True
    for row in range(3):
        for k in range(3):
            root = np.array(sculpt.onsurf(P, L['nose'] + np.array([s_ * (0.020 + 0.011 * k + 0.004 * row), 0.012 + 0.011 * k, -0.013 - 0.0075 * row])))
            root = root - 0.0015 * np.array([s_, -0.3, 0.0])            # start just under the skin
            ln = 0.085 + 0.022 * k + 0.012 * (2 - row)
            d = np.array([s_ * 1.0, 0.30 + 0.12 * k, 0.05 - 0.14 * row]); d /= np.linalg.norm(d)
            pts = [root, root + d * ln * 0.35 + [0, 0, 0.003], root + d * ln * 0.70 + [0, 0.004, -0.003], root + d * ln + [0, 0.010, -0.020]]
            sp = cu.splines.new('NURBS'); sp.points.add(len(pts) - 1); sp.order_u = 4; sp.use_endpoint_u = True
            for j, (pp, rr) in enumerate(zip(pts, (1.0, 0.8, 0.5, 0.2))):
                sp.points[j].co = (*(pp - pad), 1.0); sp.points[j].radius = rr
    wo = bpy.data.objects.new(cu.name, cu); C['06_paint'].objects.link(wo); wo.location = Vector(pad)
    cu.materials.append(M['sabre'])
    rig.parent_to_bone(wo, arm, 'head')
    WHISKERS.append(wo)
LOG['time_rig'] = time.time() - t_r
log('rig done')

# ---------------------------------------------------------------- accuracy per pass (real orthographic renders)
t_a = time.time()
sr = accuracy.SilhouetteRenderer(640)
sr.coll.objects.link(arm)
ACC = {}           # stage -> list of (progress value, accuracy)
OVL = {}


def acc_state(objs, tag, overlay=None, label=''):
    res = accuracy.measure(sr, [o for o in objs], 1, os.path.join(HERE, overlay) if overlay else None, label)
    log(f'accuracy {tag}: ' + ' '.join(f'{k}={v*100:.1f}' for k, v in res.items()))
    return res


skull_o = bone_objs[0]
r = acc_state([skull_o] + sabres, 'skull', 'accuracy_00_skull.png', '00_SKULL')
ACC['00_skull'] = [(0, r['mean']), (1, r['mean'])]
nb = len(bone_objs)
samples = sorted(set([2, 25, 60, 100, 140, 175, nb]))
ACC['01_bones'] = [(1, ACC['00_skull'][0][1])]
for n_ in samples:
    r = acc_state(bone_objs[:n_] + sabres, f'bones {n_}', 'accuracy_01_bones.png' if n_ == nb else None, '01_BONES')
    ACC['01_bones'].append((n_, r['mean']))
ACC['02_blobs'] = [(0, ACC['01_bones'][-1][1])]
for m_ in sorted(set([12, 30, 50, len(blob_objs)])):
    r = acc_state(bone_objs + sabres + blob_objs[:m_], f'blobs {m_}', 'accuracy_02_blobs.png' if m_ == len(blob_objs) else None, '02_BLOBS')
    ACC['02_blobs'].append((m_, r['mean']))
ACC['03_forms'] = [(0.0, ACC['02_blobs'][-1][1])]
for gv in (1.0, 0.5):
    K['grow'].value = gv
    r = acc_state(bone_objs + sabres + blob_objs + [bodyo], f'grow {gv}')
    ACC['03_forms'].append((1 - gv, r['mean']))
K['grow'].value = 0.0
r = acc_state(sabres + [bodyo], 'forms', 'accuracy_03_forms.png', '03_FORMS')
ACC['03_forms'].append((1.0, r['mean']))
K['detail'].value = 1.0
r = acc_state(sabres + [bodyo], 'detail', 'accuracy_04_detail.png', '04_DETAIL')
ACC['04_detail'] = [(0.0, ACC['03_forms'][-1][1]), (1.0, r['mean'])]
ACC['05_fur'] = [(0, r['mean'])]
for i_, (kname, a, b) in enumerate(TL.FUR_PASSES):
    K[kname].value = 1.0
    r = acc_state(sabres + [bodyo], kname, 'accuracy_05_fur.png' if i_ == 3 else None, '05_FUR')
    ACC['05_fur'].append((i_ + 1, r['mean']))
r = acc_state(sabres + [bodyo], 'paint', 'accuracy_06_paint.png', '06_PAINT')
ACC['06_paint'] = [(0, r['mean']), (1, r['mean'])]
ACC['07_alive'] = [(0, r['mean']), (1, r['mean'])]
FINAL_VIEWS = r
for kb in K.values():
    kb.value = 0.0
bpy.data.scenes.remove(sr.sc)
LOG['time_accuracy'] = time.time() - t_a
LOG['accuracy'] = {k: v[-1][1] for k, v in ACC.items()}
LOG['accuracy_views_final'] = FINAL_VIEWS

# ---------------------------------------------------------------- studio, lights, world, landscape
studio_objs = scene.studio(C['00_studio'], (0.0, 0.12), [tuple(p) for p in sk.spine[::-1][::40] if p[1] < 0.2 and p[1] > -0.43] + [tuple(L['condyle'] + np.array([0, 0.01, -0.02]))])
LIGHTS = scene.lights(C['00_studio'])
WCTRL = {}
scene.world(WCTRL)
LAND = scene.landscape(C['07_alive'], rng)
log('studio + landscape built')

# ---------------------------------------------------------------- animation
F = TL.t2f


def key_scale(ob, f, s):
    ob.scale = s; ob.keyframe_insert('scale', frame=f)


def key_hide(ob, f, hide):
    ob.hide_render = hide; ob.keyframe_insert('hide_render', frame=f)
    ob.hide_viewport = hide; ob.keyframe_insert('hide_viewport', frame=f)


# bones: skull from the start, mandible clicks on, the rest pop in order with squash & settle
bone_t = {}
bone_t[bone_objs[0].name] = 0.0
bone_t[bone_objs[1].name] = TL.MANDIBLE_T
rest = bone_objs[2:]
for i, ob in enumerate(rest):
    bone_t[ob.name] = TL.BONES_T0 + (TL.BONES_T1 - TL.BONES_T0) * i / max(1, len(rest) - 1)
# ribs pairs pop together
for ob in rest:
    if ob.name.startswith('rib') and ob.name.endswith('_R'):
        bone_t[ob.name] = bone_t.get(ob.name[:-2] + '_L', bone_t[ob.name])
for ob in bone_objs + sabres:
    t = bone_t.get(ob.name, 0.0)
    if t > 0:
        f0 = F(t)
        key_hide(ob, 1, True); key_hide(ob, f0, False)
        key_scale(ob, 1, (0.01, 0.01, 0.01)); key_scale(ob, f0, (0.05, 0.05, 0.05))
        big = 1.25 if ob.name == 'mandible' else 1.16
        key_scale(ob, f0 + 0.08 * TL.FPS, (big, big, 0.80))
        key_scale(ob, f0 + 0.16 * TL.FPS, (0.95, 0.95, 1.07))
        key_scale(ob, f0 + TL.POP_DUR * TL.FPS, (1, 1, 1))
    else:
        key_hide(ob, 1, False)
    if ob not in sabres:
        key_hide(ob, F(TL.HIDE_INNER_T), True)
        key_hide(ob, F(TL.XRAY[0]), False)
        key_hide(ob, F(TL.XRAY[1]) + 1, True)
# blobs drop and squash
blob_t = {}
for k, ob in enumerate(blob_objs):
    t = TL.BLOBS_T0 + (TL.BLOBS_T1 - TL.BLOBS_T0) * k / max(1, len(blob_objs) - 1)
    blob_t[ob.name] = t
    f0 = F(t); s0 = Vector(ob.scale)
    key_hide(ob, 1, True); key_hide(ob, f0, False); key_hide(ob, F(TL.HIDE_INNER_T), True)
    ob.delta_location = (0, 0, 0.30); ob.keyframe_insert('delta_location', frame=f0)
    ob.delta_location = (0, 0, 0.0); ob.keyframe_insert('delta_location', frame=f0 + 0.17 * TL.FPS)
    key_scale(ob, f0, Vector((s0.x * 0.85, s0.y * 0.85, s0.z * 1.2)))
    key_scale(ob, f0 + 0.17 * TL.FPS, Vector((s0.x * 1.22, s0.y * 1.22, s0.z * 0.70)))
    key_scale(ob, f0 + 0.24 * TL.FPS, Vector((s0.x * 0.95, s0.y * 0.95, s0.z * 1.06)))
    key_scale(ob, f0 + TL.DROP_DUR * TL.FPS, s0)
# body: grows over the blobs, then detail and fur passes as shape keys
key_hide(bodyo, 1, True); key_hide(bodyo, F(TL.GROW_T0), False)
def key_val(kb, f, v):
    kb.value = v; kb.keyframe_insert('value', frame=f)
key_val(K['grow'], 1, 1.0); key_val(K['grow'], F(TL.GROW_T0), 1.0); key_val(K['grow'], F(TL.GROW_T1), 0.0)
key_val(K['detail'], 1, 0.0); key_val(K['detail'], F(TL.DETAIL_T0), 0.0); key_val(K['detail'], F(TL.DETAIL_T1), 1.0)
for kname, a, b in TL.FUR_PASSES:
    key_val(K[kname], 1, 0.0); key_val(K[kname], F(a), 0.0); key_val(K[kname], F(b), 1.0)
key_val(K['blink'], 1, 0.0)
bl0, bl1 = TL.BLINK
for f, v_ in ((F(bl0), 0.0), (F(bl0 + 0.15), 1.0), (F(bl1 - 0.12), 1.0), (F(bl1), 0.0)):
    key_val(K['blink'], f, v_)
    PCTRL['blink'].outputs[0].default_value = v_; PCTRL['blink'].outputs[0].keyframe_insert('default_value', frame=f)
# paint layers
for i in range(len(TL.PAINT_LAYERS)):
    node = PCTRL[str(i + 1)].outputs[0]
    a = TL.paint_start(i)
    node.default_value = 0.0; node.keyframe_insert('default_value', frame=1); node.keyframe_insert('default_value', frame=F(a))
    node.default_value = 1.25; node.keyframe_insert('default_value', frame=F(a + TL.PAINT_DUR))
# whiskers grow out with the 'nose & lips' layer
for wo in WHISKERS:
    a = TL.paint_start(4); s0 = Vector(wo.scale)
    key_hide(wo, 1, True); key_hide(wo, F(a), False)
    key_scale(wo, F(a), s0 * 0.001); key_scale(wo, F(a + 0.35), s0)
# X-ray
xr = PCTRL['xray'].outputs[0]
for f, v_ in ((1, 0.0), (F(TL.XRAY[0]), 0.0), (F(TL.XRAY[0] + 0.15), 0.82), (F(TL.XRAY[1] - 0.15), 0.82), (F(TL.XRAY[1]), 0.0)):
    xr.default_value = v_; xr.keyframe_insert('default_value', frame=f)
# sabre ivory tint (paint layer 7) - slightly warmer ivory
sab_mix = None
# studio -> landscape
for o in studio_objs.values():
    s0 = Vector(o.scale)
    key_scale(o, F(TL.ROD_FADE[0]), s0); key_scale(o, F(TL.ROD_FADE[1]), s0 * 0.001)
    key_hide(o, 1, False); key_hide(o, F(TL.ROD_FADE[1]) + 1, True)
for n_, e0 in (('key', 1500), ('rim', 1300), ('fill', 180)):
    ld = LIGHTS[n_].data
    ld.energy = e0; ld.keyframe_insert('energy', frame=F(TL.STUDIO_FADE[0]))
    ld.energy = e0 * (0.35 if n_ == 'rim' else 0.12); ld.keyframe_insert('energy', frame=F(TL.STUDIO_FADE[1]))
sun = LIGHTS['sun'].data
sun.energy = 0.0; sun.keyframe_insert('energy', frame=F(TL.STUDIO_FADE[0])); sun.energy = 5.5; sun.keyframe_insert('energy', frame=F(TL.STUDIO_FADE[1]))
wm = WCTRL['world_mix']
wm.default_value = 0.0; wm.keyframe_insert('default_value', frame=1); wm.keyframe_insert('default_value', frame=F(TL.STUDIO_FADE[0]))
wm.default_value = 1.0; wm.keyframe_insert('default_value', frame=F(TL.STUDIO_FADE[1]))
rv = bpy.data.node_groups['LandReveal'].nodes['reveal'].outputs[0]
rv.default_value = 0.0; rv.keyframe_insert('default_value', frame=1); rv.keyframe_insert('default_value', frame=F(TL.STUDIO_FADE[0]))
rv.default_value = 1.3; rv.keyframe_insert('default_value', frame=F(TL.STUDIO_FADE[1]))
for o in [LAND['grass']]:
    key_hide(o, 1, True); key_hide(o, F(TL.STUDIO_FADE[0]), False)
# "slowly turning light across" the lone skull: the key light swings during the first seconds
key = LIGHTS['key']
for f, ang in ((1, -35), (F(1.5), 5), (F(4.0), 0)):
    R = Matrix.Rotation(np.radians(ang), 4, 'Z')
    key.location = R @ Vector((-3.0, -3.2, 3.4))
    key.rotation_euler = (Vector((0, -0.3, 0.7)) - key.location).to_track_quat('-Z', 'Y').to_euler()
    key.keyframe_insert('location', frame=f); key.keyframe_insert('rotation_euler', frame=f)
# walking + ground slide
rig.animate_walk(arm)
slide = LAND['slide']
for f in range(int(F(TL.WALK_RAMP[0])) - 1, TL.FRAMES + 1, 1):
    slide.location = (0, rig.ground_offset(TL.f2t(f), rig.SPEED), 0)
    slide.keyframe_insert('location', frame=f)
dust = LAND['dust']
for f in (1, TL.FRAMES):
    dust.location = (0, 0.0 if f == 1 else 2.4, 0.0 if f == 1 else 0.25); dust.keyframe_insert('location', frame=f)
log('animation keyed')

# ---------------------------------------------------------------- camera
camd = bpy.data.cameras.new('CAM'); camd.sensor_fit = 'HORIZONTAL'; camd.sensor_width = 36; camd.clip_start = 0.05; camd.clip_end = 400
cam = bpy.data.objects.new('CAM', camd); C['rig'].objects.link(cam); sc.camera = cam
camd.dof.use_dof = True
_sk = bpy.data.objects['skull']; _bb = np.array([_sk.matrix_world @ Vector(c) for c in _sk.bound_box])
targets = {'skull': (_bb.min(0) + _bb.max(0)) / 2 + np.array([0, -0.02, -0.03]), 'head': np.array(fh.matrix_world.translation), 'paw': np.array(fp.matrix_world.translation),
           'leg': np.array((L['FL']['elbow'] + L['FL']['wrist']) / 2)}
shots = scene.cam_shots()
CAMLOG = []
for f in range(1, TL.FRAMES + 1):
    t = TL.f2t(f)
    for i in range(len(shots) - 1):
        if shots[i][0] <= t <= shots[i + 1][0]:
            break
    a, b = shots[i], shots[i + 1]
    u = (t - a[0]) / (b[0] - a[0])
    orbit = (a[0] == 21.0)
    e = u if orbit else TL.smooth(u)
    az = a[1] + (b[1] - a[1]) * e
    el = a[2] + (b[2] - a[2]) * e
    dist = a[3] + (b[3] - a[3]) * e
    if orbit:
        dist = scene.dist_for_az(az, 3.15)
    lens = a[4] + (b[4] - a[4]) * e
    ta = targets[a[5]] if isinstance(a[5], str) else np.array(a[5]); tb = targets[b[5]] if isinstance(b[5], str) else np.array(b[5])
    tgt = ta + (tb - ta) * e
    fst = a[6] + (b[6] - a[6]) * e
    A = np.radians(az); E = np.radians(el)
    pos = tgt + dist * np.array([np.sin(A) * np.cos(E), -np.cos(A) * np.cos(E), np.sin(E)])
    cam.location = Vector(pos)
    cam.rotation_euler = (Vector(tgt) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
    camd.lens = lens
    camd.dof.focus_distance = float(np.linalg.norm(tgt - pos))
    camd.dof.aperture_fstop = fst
    cam.keyframe_insert('location', frame=f); cam.keyframe_insert('rotation_euler', frame=f)
    camd.keyframe_insert('lens', frame=f)
    camd.dof.keyframe_insert('focus_distance', frame=f); camd.dof.keyframe_insert('aperture_fstop', frame=f)
    CAMLOG.append((round(az, 2), round(el, 2), round(dist, 3), round(lens, 1)))
log('camera keyed')

# ---------------------------------------------------------------- render settings
r_ = sc.render
r_.engine = 'BLENDER_EEVEE'
r_.resolution_x, r_.resolution_y, r_.resolution_percentage = 1080, 1350, 100
r_.film_transparent = False
ee = sc.eevee
for k_, v_ in (('taa_render_samples', 16), ('use_raytracing', True), ('use_shadows', True), ('shadow_ray_count', 1),
               ('shadow_step_count', 8), ('use_gtao', True), ('gtao_distance', 0.25), ('use_bloom', False),
               ('volumetric_samples', 32)):
    try:
        setattr(ee, k_, v_)
    except Exception as ex:
        pass
try:
    ee.ray_tracing_options.resolution_scale = '2'
except Exception:
    pass
try:
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
except Exception:
    pass
r_.image_settings.file_format = 'PNG'

# ---------------------------------------------------------------- events.json (drives the on-screen interface)
bone_times = sorted(bone_t[o.name] for o in bone_objs)
bone_vcount = {o.name: len(o.data.vertices) for o in bone_objs}
bone_by_t = sorted(bone_objs, key=lambda o: bone_t[o.name])
blob_times = sorted(blob_t.values())
sphere_v = len(sphere_me.vertices); sabre_v = sum(len(s_.data.vertices) for s_ in sabres)


def interp_acc(stage, x):
    pts = ACC[stage]
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    return float(np.interp(x, xs, ys))


frames = []
fur_counts = [f_[2] for f_ in fur]
for f in range(1, TL.FRAMES + 1):
    t = TL.f2t(f)
    st = TL.stage_at(t)
    nb_shown = sum(1 for bt in bone_times if bt <= t + 1e-6)
    nbl = sum(1 for bt in blob_times if bt <= t + 1e-6) if t < TL.HIDE_INNER_T else (len(blob_objs) if t < TL.HIDE_INNER_T else 0)
    if t >= TL.HIDE_INNER_T:
        nbl = len(blob_objs)
    det = TL.ramp(t, TL.DETAIL_T0, TL.DETAIL_T1) if False else min(max((t - TL.DETAIL_T0) / (TL.DETAIL_T1 - TL.DETAIL_T0), 0), 1)
    strokes = int(round(n_det * det))
    for (kname, a, b), cnt in zip(TL.FUR_PASSES, fur_counts):
        strokes += int(round(cnt * min(max((t - a) / (b - a), 0), 1)))
    if t < TL.GROW_T0:
        verts = sum(bone_vcount[o.name] for o in bone_by_t[:nb_shown]) + sabre_v + nbl * sphere_v
    else:
        verts = nv
    if st == '00_skull':
        acc = interp_acc('00_skull', 0)
    elif st == '01_bones':
        acc = interp_acc('01_bones', nb_shown)
    elif st == '02_blobs':
        acc = interp_acc('02_blobs', nbl)
    elif st == '03_forms':
        acc = interp_acc('03_forms', min(max((t - TL.GROW_T0) / (TL.GROW_T1 - TL.GROW_T0), 0), 1))
    elif st == '04_detail':
        acc = interp_acc('04_detail', det)
    elif st == '05_fur':
        acc = interp_acc('05_fur', sum(min(max((t - a) / (b - a), 0), 1) for _, a, b in TL.FUR_PASSES))
    else:
        acc = interp_acc('06_paint', 1)
    n_paint = sum(1 for i in range(len(TL.PAINT_LAYERS)) if TL.paint_start(i) <= t + 1e-6)
    frames.append(dict(frame=f, time=round(t, 4), stage=st, strokes=strokes, bones=nb_shown,
                       blobs=nbl if t < TL.HIDE_INNER_T else len(blob_objs), vertices=int(verts),
                       accuracy=round(acc * 100, 2), paint_layer=f'{n_paint}/{len(TL.PAINT_LAYERS)}',
                       xray=bool(TL.XRAY[0] <= t < TL.XRAY[1])))
events = dict(
    fps=TL.FPS, frames_total=TL.FRAMES,
    stages=[dict(name=n_, start=a, end=b, start_frame=int(F(a)), end_frame=int(F(b)) - 1 if b < 30 else TL.FRAMES) for n_, a, b in TL.STAGES],
    totals=dict(bones=len(bone_objs), blobs=len(blob_objs), strokes=strokes_total, vertices=nv,
                paint_layers=TL.PAINT_LAYERS, accuracy_final=round(LOG['accuracy']['06_paint'] * 100, 2)),
    accuracy_per_pass={k: round(v * 100, 2) for k, v in LOG['accuracy'].items()},
    events=dict(mandible_click=TL.MANDIBLE_T, xray=list(TL.XRAY), blink=list(TL.BLINK), mouth_open=list(TL.MOUTH),
                walk_start=TL.WALK_RAMP[0], walk_cycle_s=TL.WALK_PERIOD),
    frames=frames)
with open(os.path.join(HERE, 'events.json'), 'w') as fh_:
    json.dump(events, fh_, indent=1)

LOG['build_seconds'] = time.time() - T_START
with open(os.path.join(HERE, 'dev', 'build_log.json'), 'w') as fh_:
    json.dump(LOG, fh_, indent=1, default=float)
sc.frame_set(1)
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, os.environ.get('SMIL_OUT', 'smilodon.blend')), compress=True)
log('saved smilodon.blend; accuracy per pass:', {k: round(v * 100, 1) for k, v in LOG['accuracy'].items()})
