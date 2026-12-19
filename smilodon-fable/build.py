"""Smilodon fatalis, skull -> living animal, as a hand-sculpted plasticine film.
    blender -b -P build.py                      build scene, accuracy, stills, events.json, stats.md, smilodon.blend
    blender -b -P build.py -- --preview         ... and a half-size every-3rd-frame preview of the film
    blender -b -P build.py -- --film            ... and the full 900-frame film (film/film.mp4)
Everything is procedural: numpy signed-distance clay, own voxel remesher, programmatic stick strokes."""
import bpy, bmesh, sys, os, time, json, pickle, hashlib, glob, subprocess
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); os.chdir(HERE)
from mathutils import Matrix
import bl, anatomy, skeleton, body, clay, rig, stage, accuracy, timeline as TL
from sdf import vnoise

ARGV = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
T0 = time.time(); TIMES = {}
WORK_START = time.mktime(time.strptime('2026-12-17 17:15', '%Y-%m-%d %H:%M'))     # when the work on this folder began
F32 = np.float32


def log(*a): print('[build %6.1fs]' % (time.time() - T0), *a, flush=True)


def cached(name, srcs, fn):
    h = hashlib.md5(b''.join(open(os.path.join(HERE, s), 'rb').read() for s in srcs)).hexdigest()[:12]
    p = os.path.join(HERE, 'cache', f'{name}_{h}.pkl')
    if os.path.exists(p) and '--fresh' not in ARGV:
        log(f'{name}: from cache'); return pickle.load(open(p, 'rb'))
    t = time.time(); v = fn(); dt = time.time() - t
    for old in glob.glob(os.path.join(HERE, 'cache', f'{name}_*.pkl')): os.remove(old)
    pickle.dump((v, dt), open(p, 'wb'), protocol=4)
    return v, dt


# ------------------------------------------------------------------ 01_bones
def make_bones(bones, coll, coll_forms, mb, ms):
    hinge = np.array(anatomy.skull_pt(anatomy.JAW_HINGE[0], 0, anatomy.JAW_HINGE[1]))
    out = []
    for b in bones:
        v = b['v']; c = hinge if b['name'] == 'mandible' else 0.5 * (v.min(0) + v.max(0))
        sab = b['name'].startswith('sabre')
        ob = bl.new_obj(b['name'], bl.new_mesh(b['name'], v - c, b['q']), coll, ms if sab else mb)
        ob.location = c; ob['stage'] = 1; ob['order'] = int(b['order']); ob['rig'] = b['rig']; ob['group'] = b['group']
        if sab: coll_forms.objects.link(ob)          # the sabres stay through every later pass
        out.append(ob)
    return out


def animate_bones(obs):
    n = len(obs)
    for ob in obs:
        p = TL.bone_frame(ob['order'], n); ob['pop_frame'] = p
        sab = ob.name.startswith('sabre')
        if p > 1:
            def k(f, s): ob.scale = s; ob.keyframe_insert('scale', frame=f)
            k(1, (1e-4,) * 3); k(p - 1, (1e-4,) * 3)
            for i, (sz, sxy) in enumerate(zip(TL.BONE_POP_Z, TL.BONE_POP_XY)): k(p + i, (sxy, sxy, sz))
            if ob.name == 'mandible':               # the jaw swings up and clicks shut
                c = np.array(ob.location)
                for f, dz, a in ((p, -0.11, 42), (p + 3, -0.03, 30), (p + 6, 0.0, 12), (p + 8, 0.0, -4), (p + 10, 0.0, 2), (p + 12, 0.0, 0)):
                    ob.location = (c[0], c[1], c[2] + dz); ob.rotation_euler = (np.radians(a), 0, 0)
                    ob.keyframe_insert('location', frame=f); ob.keyframe_insert('rotation_euler', frame=f)
        if not sab:
            a, b = TL.XRAY_BONES
            stage.key_hide(ob, [(1, False), (TL.BONES_HIDE - 1, False), (TL.BONES_HIDE, True), (a - 1, True), (a, False), (b - 1, False), (b, True)])


# ------------------------------------------------------------------ 02_blobs
def make_blobs(B, coll, mat):
    balls = []
    for s in range(3):                              # three hand-rolled balls, instanced by every blob
        bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1.0)
        me = bpy.data.meshes.new(f'BlobBall{s}'); bm.to_mesh(me); bm.free()
        v = np.empty(len(me.vertices) * 3, F32); me.vertices.foreach_get('co', v); v = v.reshape(-1, 3)
        v = v * (1 + 0.06 * vnoise(v, 1.7, s) + 0.025 * vnoise(v, 5.0, s + 9))[:, None]
        me.vertices.foreach_set('co', v.ravel()); me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), bool)); me.update()
        me.materials.append(mat); balls.append(me)
    core = np.array([0.0, 0.05, 0.75])
    order = np.argsort([np.linalg.norm((c - core) * [1, 0.6, 1]) for (_, c, r, R) in B])        # torso first, then outwards
    out = []
    for i, k in enumerate(order):
        name, c, r, R = B[k]
        ob = bl.new_obj('blob_' + name, balls[i % 3], coll); ob.location = c; ob.rotation_euler = Matrix(R.tolist()).to_euler(); ob.scale = r
        ob['stage'] = 2; ob['order'] = i; out.append(ob)
    return out, len(balls[0].vertices)


def animate_blobs(obs):
    n = len(obs)
    for ob in obs:
        L = TL.blob_frame(ob['order'], n); ob['land_frame'] = L
        c = np.array(ob.location); r = np.array(ob.scale)
        def k(f, dz, s):
            ob.location = (c[0], c[1], c[2] + dz); ob.scale = tuple(r * s)
            ob.keyframe_insert('location', frame=f); ob.keyframe_insert('scale', frame=f)
        k(1, 0.5, np.array([1e-4] * 3)); k(L - 7, 0.5, np.array([1e-4] * 3))
        k(L - 6, 0.5, np.array([0.85] * 3)); k(L - 4, 0.444, np.array([0.9] * 3)); k(L - 2, 0.278, np.array([0.95, 0.95, 1.05]))
        k(L, 0.0, np.array([1.2, 1.2, 0.68])); k(L + 2, 0.0, np.array([0.94, 0.94, 1.1])); k(L + 4, 0.0, np.array([1.0] * 3))
        stage.key_hide(ob, [(1, False), (TL.BONES_HIDE - 1, False), (TL.BONES_HIDE, True)])


# ------------------------------------------------------------------ animation of the clay body and the scene
def anim_shared(name, fn, t0, t1):
    stage.key_shared(name, 1, fn(1))
    for f in range(TL.fr(t0) - 1, TL.fr(t1) + 2): stage.key_shared(name, f, fn(f))


def animate_body(ob, arm_mod):
    kb = ob.data.shape_keys.key_blocks
    def run(key, fn, t0, t1):
        for f in [1] + list(range(TL.fr(t0) - 1, TL.fr(t1) + 2)):
            kb[key].value = fn(f); kb[key].keyframe_insert('value', frame=f)
    run('detail', TL.detail, 13.0, 14.25)
    for i in range(5): run(f'fur_{i + 1}', lambda f, i=i: TL.fur(i, f), 14.2 + 0.44 * i, 14.2 + 0.44 * i + 0.56)
    run('blink', TL.blink, 28.2, 28.9)
    stage.key_hide(ob, [(1, True), (TL.BODY_SHOW - 1, True), (TL.BODY_SHOW, False)])
    for f, v in ((1, False), (TL.WALK_START - 3, False), (TL.WALK_START - 2, True)):
        arm_mod.show_render = v; arm_mod.show_viewport = v
        arm_mod.keyframe_insert('show_render', frame=f); arm_mod.keyframe_insert('show_viewport', frame=f)
    anim_shared('grow', TL.grow, 10.5, 12.8)
    anim_shared('paint_t', TL.paint_t, 16.5, 18.95)
    anim_shared('xray', TL.xray_v, 24.25, 25.6)
    anim_shared('studio', TL.studio_fade, 19.05, 20.05)
    anim_shared('world_mix', TL.world_mix, 19.15, 20.65)
    anim_shared('reveal', TL.reveal, 19.25, 20.55)


def bake_walk(arm, table, rest, J):
    walk = rig.Walk(J, table); par = {t[0]: t[3] for t in table}; prev = {}
    rig.apply_pose(arm, rest, par, walk.pose(0.0, 0.0), 1, prev)
    for f in range(TL.WALK_START - 2, TL.NF + 1):
        D = walk.pose(TL.walk_tau(f), TL.walk_w(f), jaw=TL.jaw_open(f), head_yaw=TL.head_yaw(f), flick=TL.tail_flick(f))
        rig.apply_pose(arm, rest, par, D, f, prev)
    return walk


# ------------------------------------------------------------------ accuracy
def layer_coll(lc, name):
    if lc.collection.name == name: return lc
    for c in lc.children:
        r = layer_coll(c, name)
        if r: return r


def silhouettes(sc, frame, cams, tmp):
    sc.frame_set(frame); out = {}
    for v in accuracy.VIEWS:
        sc.camera = cams[v]; sc.render.filepath = tmp; bpy.ops.render.render(write_still=True)
        out[v] = bl.load_rgba(tmp)[:, :, 3] > 0.5
    return out


def measure_accuracy(sc, film_cam, sample_step=10):
    """IoU of the cat's four orthographic silhouettes against the reference masks, per pass and along the film"""
    refs = {v: bl.load_rgba(os.path.join(HERE, f'ref_mask_{v}.png'))[:, :, 0] > 0.5 for v in accuracy.VIEWS}
    C = np.array([0.0, 0.07, 0.62]); cams = {}
    for v, d in (('front', (0, -1, 0)), ('left', (1, 0, 0)), ('back', (0, 1, 0)), ('right', (-1, 0, 0))):
        cam = bpy.data.cameras.new('ortho_' + v); cam.type = 'ORTHO'; cam.ortho_scale = 2.3; cam.clip_end = 50
        ob = bpy.data.objects.new('ortho_' + v, cam); sc.collection.objects.link(ob); ob.rotation_mode = 'QUATERNION'
        ob.location = tuple(C + 8 * np.array(d)); ob.rotation_quaternion = stage.look_quat(ob.location, tuple(C)); cams[v] = ob
    r = sc.render; keep = (r.resolution_x, r.resolution_y, r.resolution_percentage, sc.eevee.taa_render_samples, r.image_settings.color_mode)
    r.resolution_x = r.resolution_y = 1150; r.resolution_percentage = 100; sc.eevee.taa_render_samples = 1; r.film_transparent = True
    r.image_settings.color_mode = 'RGBA'
    vl = sc.view_layers[0]; ex = [layer_coll(vl.layer_collection, n) for n in ('studio', 'landscape')]
    for e in ex: e.exclude = True
    tmp = os.path.join(HERE, 'cache', 'mask_tmp.png')
    passes = [('00_skull', 5), ('01_bones', TL.fr(6.95)), ('02_blobs', TL.fr(10.45)), ('03_forms', TL.fr(12.95)),
              ('04_detail', TL.fr(14.2)), ('05_fur', TL.fr(16.5)), ('06_paint', TL.fr(18.98))]
    acc, views = {}, {}
    for name, f in passes:
        m = silhouettes(sc, f, cams, tmp)
        acc[name], views[name] = accuracy.score(m, refs, os.path.join(HERE, f'accuracy_{name}.png'), bl.save_png)
        log(f'accuracy {name}: {acc[name]:.2f} %  ' + ' '.join(f'{v}={views[name][v]:.1f}' for v in accuracy.VIEWS))
    curve = {}
    if sample_step:
        for f in sorted(set(list(range(1, TL.fr(16.6), sample_step)) + [p[1] for p in passes])):
            curve[f], _ = accuracy.score(silhouettes(sc, f, cams, tmp), refs)
        log(f'accuracy curve: {len(curve)} samples along the film')
    for e in ex: e.exclude = False
    r.resolution_x, r.resolution_y, r.resolution_percentage, sc.eevee.taa_render_samples, r.image_settings.color_mode = keep
    r.film_transparent = False; sc.camera = film_cam
    for ob in cams.values(): bpy.data.objects.remove(ob)
    return acc, views, curve


def accuracy_at(f, curve, final):
    if not curve: return final
    ks = sorted(curve)
    if f >= ks[-1]: return final if f >= TL.fr(16.5) else curve[ks[-1]]
    lo = max(k for k in ks if k <= f); hi = min(k for k in ks if k > f)
    return curve[lo] + (curve[hi] - curve[lo]) * (f - lo) / (hi - lo)


# ------------------------------------------------------------------ renders
def render_still(sc, frame, path, cam=None, samples=48):
    keep = (sc.camera, sc.eevee.taa_render_samples)
    if cam is not None: sc.camera = cam
    sc.eevee.taa_render_samples = samples
    sc.frame_set(frame); sc.render.filepath = path; bpy.ops.render.render(write_still=True)
    sc.camera, sc.eevee.taa_render_samples = keep
    log('still', os.path.basename(path), f'(frame {frame})')


def render_frames(sc, frames, pattern, scale, samples):
    sc.render.resolution_percentage = int(100 * scale); sc.eevee.taa_render_samples = samples
    for f in frames:
        p = pattern % f
        if os.path.exists(p): continue
        t = time.time(); sc.frame_set(f); sc.render.filepath = p; bpy.ops.render.render(write_still=True)
        print('[render] frame %d  %.1fs' % (f, time.time() - t), flush=True)


def encode(pattern, out, fps, start=1):
    cmd = ['/opt/homebrew/bin/ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(fps), '-start_number', str(start), '-i', pattern,
           '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '16', '-preset', 'slow', '-movflags', '+faststart', out]
    subprocess.run(cmd, check=True); log('encoded', out)


# ------------------------------------------------------------------ main
def main():
    bl.wipe(); sc = bpy.context.scene; sc.name = 'Smilodon'
    C = {n: bl.get_coll(n) for n in ('01_bones', '02_blobs', '03_forms', '04_detail', '05_fur', '06_paint', '07_alive', 'studio')}
    C['landscape'] = bl.get_coll('landscape', C['07_alive'])
    J = anatomy.limb_joints()
    stage.setup_render(sc)
    for n in ('paint_t', 'grow', 'xray', 'studio', 'world_mix', 'reveal'): stage.shared(n)

    # 01 bones
    (bones, _), TIMES['01_bones'] = cached('skeleton', ['skeleton.py', 'anatomy.py', 'proportions.py', 'sdf.py'], lambda: skeleton.build_skeleton(log))
    bone_obs = make_bones(bones, C['01_bones'], C['03_forms'], stage.mat_bone(), stage.mat_sabre())
    bone_verts = {ob.name: len(ob.data.vertices) for ob in bone_obs}
    log(f'01_bones: {len(bone_obs)} bones, {sum(bone_verts.values())} vertices')

    # 02 blobs
    t = time.time(); B = body.muscle_blobs(J)
    blob_obs, ball_verts = make_blobs(B, C['02_blobs'], stage.mat_blob()); TIMES['02_blobs'] = time.time() - t
    log(f'02_blobs: {len(blob_obs)} blobs')

    # 03 forms, 04 detail, 05 fur, 06 paint: one mesh, constant topology, each later pass a shape key / colour layer
    def build_body():
        d = clay.build_body(J, B, log=log); d.pop('ops', None); return d
    data, _dt = cached('body', ['body.py', 'clay.py', 'anatomy.py', 'proportions.py', 'sdf.py'], build_body)
    for k in ('forms', 'detail', 'fur', 'paint'): TIMES[{'forms': '03_forms', 'detail': '04_detail', 'fur': '05_fur', 'paint': '06_paint'}[k]] = data['times'][k]
    clay_ob = clay.make_body_object(data, C['03_forms'], stage.mat_body())
    for n in ('04_detail', '05_fur', '06_paint'): C[n].objects.link(clay_ob)
    nverts = len(data['rest']); n_detail = int(data['strokes_detail']); n_fur = [int(c) for c in data['strokes_fur']]
    C['03_forms']['pass'] = 'voxel remesh of blobs + hull (Basis shape)'; C['04_detail']['pass'] = 'shape key: detail'; C['04_detail']['strokes'] = n_detail
    C['05_fur']['pass'] = 'shape keys: fur_1..fur_5'; C['05_fur']['strokes'] = sum(n_fur); C['06_paint']['pass'] = 'colour attributes pA, pB (7 layers)'
    clay_ob['stage'] = 3; clay_ob['strokes'] = n_detail + sum(n_fur)
    log(f'body: {nverts} vertices, strokes {n_detail} + {sum(n_fur)} = {n_detail + sum(n_fur)}')

    # 07 alive: rig, weights, walk
    t = time.time()
    arm, table, rest = rig.make_armature(J, C['07_alive'])
    W, names = rig.skin_weights(data['rest'], table, data['jaw'], data['lap'])
    rig.assign_groups(clay_ob, W, names); mod = rig.bind(clay_ob, arm)
    for ob in bone_obs: rig.parent_to_bone(ob, arm, ob['rig'])
    log(f'rig: {len(table)} bones, weights assigned ({time.time() - t:.1f}s)')

    # stage
    studio = stage.make_studio(C['studio'], J); stage.make_world(sc)
    slide, land, dust = stage.make_landscape(C['landscape'])
    for nm, p in (('FOCUS_head', TL.FOCUS_HEAD), ('FOCUS_paw', TL.FOCUS_PAW)):
        e = bpy.data.objects.new(nm, None); e.empty_display_size = 0.05; e.location = p; sc.collection.objects.link(e)
    stage.make_lights(C['studio']); cam = stage.make_camera(C['studio'], sc)
    log('stage, landscape, lights, camera built')

    # keyframes
    animate_bones(bone_obs); animate_blobs(blob_obs); animate_body(clay_ob, mod)
    walk = bake_walk(arm, table, rest, J)
    for ob in studio: stage.key_hide(ob, [(1, False), (TL.STUDIO_HIDE - 1, False), (TL.STUDIO_HIDE, True)])
    for ob in land: stage.key_hide(ob, [(1, True), (TL.LAND_SHOW - 1, True), (TL.LAND_SHOW, False)])
    for f in [1] + list(range(TL.WALK_START - 2, TL.NF + 1)):
        slide.location = (0, TL.slide(f, walk.SPEED), 0); slide.keyframe_insert('location', frame=f)
    for f, s in ((TL.LAND_SHOW, 0.0), (TL.NF, 1.0)):
        dust.location = (0.5 * s, 0, 0.25 * s); dust.keyframe_insert('location', frame=f)
    TIMES['07_alive'] = time.time() - t
    sc.frame_set(1)
    log('animation keyed')

    # accuracy
    acc, views, curve = ({}, {}, {})
    if '--no-accuracy' not in ARGV:
        t = time.time(); acc, views, curve = measure_accuracy(sc, cam, 0 if '--quick' in ARGV else 10); TIMES['accuracy'] = time.time() - t
        json.dump(dict(acc=acc, views=views, curve=curve), open(os.path.join(HERE, 'cache', 'accuracy.json'), 'w'))
    elif os.path.exists(os.path.join(HERE, 'cache', 'accuracy.json')):
        d = json.load(open(os.path.join(HERE, 'cache', 'accuracy.json'))); acc, views = d['acc'], d['views']; curve = {int(k): v for k, v in d['curve'].items()}
    final_acc = acc.get('06_paint', 0.0)

    # events.json: every number comes from the same clock that drives the keyframes
    pop = sorted((ob['pop_frame'], bone_verts[ob.name], ob.name.startswith('sabre')) for ob in bone_obs)
    land_f = sorted(ob['land_frame'] for ob in blob_obs)
    frames = []
    for f in range(1, TL.NF + 1):
        nb = sum(1 for p in pop if p[0] <= f); nbl = sum(1 for l in land_f if l <= f)
        bones_on = f < TL.BONES_HIDE or TL.XRAY_BONES[0] <= f < TL.XRAY_BONES[1]
        v = sum(p[1] for p in pop if p[0] <= f and (bones_on or p[2]))
        if f < TL.BONES_HIDE: v += ball_verts * sum(1 for l in land_f if l - 6 <= f)
        if f >= TL.BODY_SHOW: v += nverts
        frames.append(dict(frame=f, time=round(TL.tm(f), 4), stage=TL.stage_at(f), strokes=TL.strokes(f, n_detail, n_fur), bones=nb, blobs=nbl,
                           vertices=int(v), accuracy=round(accuracy_at(f, curve, final_acc), 2),
                           paint_layer=f'{TL.paint_layer(f)}/{TL.NPAINT}', xray=bool(TL.xray(f))))
    ev = dict(fps=TL.FPS, frame_count=TL.NF, resolution=[1080, 1350],
              stages=[dict(name=n, start=a, end=b, start_frame=TL.fr(a), end_frame=min(TL.fr(b) - 1, TL.NF)) for n, a, b in TL.STAGES],
              paint_layers=TL.PAINT_LAYERS, accuracy_per_pass={k: round(v, 2) for k, v in acc.items()},
              totals=dict(bones=len(bone_obs), blobs=len(blob_obs), strokes=n_detail + sum(n_fur), vertices=nverts), frames=frames)
    json.dump(ev, open(os.path.join(HERE, 'events.json'), 'w'), separators=(',', ':'))
    log('events.json written')

    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, 'smilodon.blend'), compress=True)
    log('smilodon.blend saved')

    # stills
    if '--no-stills' not in ARGV:
        wide = stage.still_camera(C['studio'], 'StillWide', 38, 9, 50, TL.BODY, TL.wide(38) * 0.95)
        head = stage.still_camera(C['studio'], 'StillHead', 32, 6, 85, (0.02, -0.70, 0.96), 0.62, 4.0)
        S = lambda n: os.path.join(HERE, n)
        render_still(sc, 30, S('still_skull.png')); render_still(sc, TL.fr(6.97), S('still_bones.png')); render_still(sc, TL.fr(10.47), S('still_blobs.png'))
        render_still(sc, TL.fr(16.5), S('still_clay.png'), wide); render_still(sc, TL.fr(19.0), S('still_painted.png'), wide)
        render_still(sc, TL.fr(19.0), S('closeup_head.png'), head); render_still(sc, TL.fr(29.6), S('still_alive.png'))

    # stats.md
    loc = {os.path.basename(p): sum(1 for _ in open(p)) for p in sorted(glob.glob(os.path.join(HERE, '*.py')))}
    film_t = 0.0
    if os.path.exists(os.path.join(HERE, 'cache', 'film_time.json')): film_t = json.load(open(os.path.join(HERE, 'cache', 'film_time.json')))['seconds']
    wall = time.time() - WORK_START - film_t
    L = ['# Smilodon fatalis: build stats', '',
         f'- lines of code: **{sum(loc.values())}** (' + ', '.join(f'{k} {v}' for k, v in loc.items()) + ')',
         f'- bones: **{len(bone_obs)}** separate objects ({sum(bone_verts.values()):,} vertices)',
         f'- blobs: **{len(blob_obs)}**',
         f'- strokes: **{n_detail + sum(n_fur):,}** (04_detail {n_detail:,} + 05_fur ' + ' + '.join(f'{c:,}' for c in n_fur) + ')',
         f'- final vertices of the clay body: **{nverts:,}** (constant topology from 03_forms on)', '',
         '## Accuracy per pass (IoU of four orthographic silhouettes vs reference masks, mean of front/left/back/right)', '',
         '| pass | accuracy | front | left | back | right |', '|---|---|---|---|---|---|']
    for k in acc: L.append(f'| {k} | **{acc[k]:.2f} %** | ' + ' | '.join(f'{views[k][v]:.1f}' for v in accuracy.VIEWS) + ' |')
    L += ['', 'Method: both masks cropped to their bounding boxes, scaled uniformly to the same width (512 px), box centres aligned, IoU.',
          'Reference masks: `ref_mask_<view>.png` (shadow and text label excluded, sabres kept). Overlays: `accuracy_<pass>.png` (green match, red model only, blue reference only).', '',
          '## Time per pass (compute, seconds)', '', '| pass | seconds |', '|---|---|']
    for k in ('01_bones', '02_blobs', '03_forms', '04_detail', '05_fur', '06_paint', '07_alive', 'accuracy'):
        if k in TIMES: L.append(f'| {k} | {TIMES[k]:.1f} |')
    L += ['', f'- this build.py run: {time.time() - T0:.0f} s',
          f'- total wall-clock of the work, excluding the final film render: **{wall / 3600:.2f} h** ({wall / 60:.0f} min)', '']
    open(os.path.join(HERE, 'stats.md'), 'w').write('\n'.join(L))
    log('stats.md written')

    # film
    os.makedirs(os.path.join(HERE, 'film'), exist_ok=True)
    if '--frames' in ARGV:                           # e.g. --frames 20,120,250  -> half-size test frames in cache/
        fs = [int(x) for x in ARGV[ARGV.index('--frames') + 1].split(',')]
        render_frames(sc, fs, os.path.join(HERE, 'cache', 'test_%04d.png'), 0.5, 16)
    if '--preview' in ARGV:
        os.makedirs(os.path.join(HERE, 'film', 'preview'), exist_ok=True)
        render_frames(sc, range(1, TL.NF + 1, 3), os.path.join(HERE, 'film', 'preview', 'p_%04d.png'), 0.5, 12)
    if '--film' in ARGV:
        t = time.time(); os.makedirs(os.path.join(HERE, 'film', 'frames'), exist_ok=True)
        render_frames(sc, range(1, TL.NF + 1), os.path.join(HERE, 'film', 'frames', 'f_%04d.png'), 1.0, 20)
        encode(os.path.join(HERE, 'film', 'frames', 'f_%04d.png'), os.path.join(HERE, 'film', 'film.mp4'), TL.FPS)
        json.dump(dict(seconds=time.time() - t), open(os.path.join(HERE, 'cache', 'film_time.json'), 'w'))
    log('done')


main()
