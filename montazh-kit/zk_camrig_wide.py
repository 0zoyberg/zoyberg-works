"""zk_camrig_wide.py - WIDE-subject variant of zk_camrig.py (world turtle, ships, bridges...).
Differences from zk_camrig.py: default res 1080x675 (montage = top/bottom split), framing is fitted
to the subject's WIDTH as well as height, second macro target is FOCUS_detail (falls back to
FOCUS_torch), higher elevations so the top of the subject (the world on the shell) reads,
and the final crane goes wider so an orbiting moon enters the frame.

zk_camrig.py - Zoyberg cinematic camera + build-replay rig for Blender (5.x).

Opens a finished .blend whose objects carry custom props `stage` and `order`,
animates the build replay (pieces drop in, in the original build order),
and drives ONE continuous camera through a fixed shot list:

  0-9 s    wide 3/4, the structure grows piece by piece
  9-13 s   slow push-in to macro on FOCUS_face
  13-16 s  glide up to FOCUS_torch
  16-18 s  pull back
  18-29 s  very slow full 360 orbit
  29-33 s  crane up to aerial, sun goes to dusk, torch/beacon glows

The same script + same args give the same camera for every model's build,
because everything is measured from the subject's bounding box and FOCUS_* empties.

Usage (headless):
  blender -b scene.blend -P zk_camrig.py -- --out cine [--res 540x1350] [--preview]
  blender -b scene.blend -P zk_camrig.py -- --out cine --stills 0,150,330,450,700,950
Outputs in --out: cine.mp4 (or stills_*.png), events.json, cine_rig.blend
"""
import bpy, sys, os, json, math, time, argparse
from mathutils import Vector

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument('--out', default='cine')
ap.add_argument('--res', default='1080x675')
ap.add_argument('--pct', type=int, default=100)
ap.add_argument('--fps', type=int, default=30)
ap.add_argument('--samples', type=int, default=32)
ap.add_argument('--preview', action='store_true', help='50%% res, 8 samples')
ap.add_argument('--stills', default='', help='comma list of frames to render as PNG instead of video')
ap.add_argument('--subject-stages', default='', help='e.g. 3-12: stages that form the hero subject (default: all staged meshes smaller than 3x the tallest)')
ap.add_argument('--engine', default='BLENDER_EEVEE')
ap.add_argument('--no-render', action='store_true')
ap.add_argument('--frame-step', type=int, default=1, help='proxy renders: render every Nth frame')
ap.add_argument('--no-mblur', action='store_true')
A = ap.parse_args(argv)

T0 = time.time()
sc = bpy.context.scene
FPS = A.fps
W, H_ = (int(v) for v in A.res.lower().split('x'))
OUT = os.path.abspath(A.out)
os.makedirs(OUT, exist_ok=True)

# ---------------------------------------------------------------- timeline (s)
T_REVEAL = (0.3, 8.6)
T_END = 33.0
NF = int(T_END * FPS)


def F(t):
    return int(round(t * FPS))


# ---------------------------------------------------------------- objects
def staged(o):
    return 'stage' in o.keys() and o.type not in ('CAMERA', 'LIGHT', 'LIGHT_PROBE')


def parse_range(s):
    out = set()
    for part in s.split(','):
        if not part:
            continue
        if '-' in part:
            a, b = part.split('-')
            out.update(range(int(a), int(b) + 1))
        else:
            out.add(int(part))
    return out


deps = bpy.context.evaluated_depsgraph_get()


def world_bbox(o):
    ev = o.evaluated_get(deps)
    pts = [ev.matrix_world @ Vector(c) for c in ev.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


objs = [o for o in sc.objects if staged(o)]
objs.sort(key=lambda o: (int(o.get('stage', 0)), int(o.get('order', 0)), o.name))
boxes = {o.name: world_bbox(o) for o in objs}

# --- subject bbox
if A.subject_stages:
    ss = parse_range(A.subject_stages)
    subj = [o for o in objs if int(o['stage']) in ss and o.type in ('MESH', 'CURVE', 'EMPTY')]
else:
    meshes = [o for o in objs if o.type in ('MESH', 'CURVE')]
    tallest = max((boxes[o.name][1].z - boxes[o.name][0].z) for o in meshes)
    subj = [o for o in meshes if max(boxes[o.name][1].x - boxes[o.name][0].x,
                                     boxes[o.name][1].y - boxes[o.name][0].y) < 3 * tallest]
subj = [o for o in subj if (boxes[o.name][1] - boxes[o.name][0]).length > 1e-4]
lo = Vector((min(boxes[o.name][0][i] for o in subj) for i in range(3)))
hi = Vector((max(boxes[o.name][1][i] for o in subj) for i in range(3)))


def focus(name):
    o = sc.objects.get(name)
    return o.matrix_world.translation.copy() if o else None


face = focus('FOCUS_face')
torch = focus('FOCUS_detail')
if torch is None:
    torch = focus('FOCUS_torch')
axis = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, 0))
# wide variant: orbit around the subject's bbox centre, not the face
ZMIN = max(lo.z, 0.0) if lo.z > -50 else lo.z
ZTOP = max(hi.z, torch.z if torch is not None else hi.z)
HH = ZTOP - ZMIN
if face is None:
    face = Vector((axis.x, axis.y, ZMIN + 0.86 * HH))
if torch is None:
    torch = Vector((axis.x, axis.y, ZTOP - 0.02 * HH))
SPAN = max(hi.x - lo.x, hi.y - lo.y)
FH = max(HH, 1.05 * SPAN / (W / H_))
print(f'[zk] wide fit: span={SPAN:.1f} H={HH:.1f} FH={FH:.1f}')
print(f'[zk] subject objs={len(subj)} zmin={ZMIN:.1f} top={ZTOP:.1f} H={HH:.1f} axis={tuple(round(v,1) for v in axis)}')

# ---------------------------------------------------------------- reveal
ticks = []
anim_objs = [o for o in objs if not (o.animation_data and o.animation_data.action)]
n = len(anim_objs)
f0, f1 = F(T_REVEAL[0]), F(T_REVEAL[1])
max_ticks = max(1, (f1 - f0) // 2)          # at most one pop every 2 frames
n_ticks = min(n, max_ticks)
for i, o in enumerate(anim_objs):
    k = int(i * n_ticks / n)
    fr = f0 + int(round(k * (f1 - f0) / max(1, n_ticks - 1))) if n_ticks > 1 else f0
    if not ticks or ticks[-1]['frame'] != fr:
        ticks.append({'frame': fr, 'count': 0, 'stage': int(o['stage'])})
    ticks[-1]['count'] += 1
    # visibility
    for attr in ('hide_render', 'hide_viewport'):
        setattr(o, attr, True); o.keyframe_insert(attr, frame=0)
        setattr(o, attr, True); o.keyframe_insert(attr, frame=max(0, fr - 1))
        setattr(o, attr, False); o.keyframe_insert(attr, frame=fr)
    # drop-in: short fall from above with a tiny overshoot
    blo, bhi = boxes[o.name]
    size = (bhi - blo).length
    drop = min(0.04 * HH, max(0.5, 0.6 * size)) if size < 0.6 * HH else 0.0
    if drop > 0:
        base = o.location.copy()
        o.location = base + Vector((0, 0, drop)); o.keyframe_insert('location', frame=fr)
        o.location = base + Vector((0, 0, -0.06 * drop)); o.keyframe_insert('location', frame=fr + 4)
        o.location = base; o.keyframe_insert('location', frame=fr + 7)
    if o.animation_data and o.animation_data.action:
        try:
            for fc in o.animation_data.action.fcurves:
                if fc.data_path.startswith('hide'):
                    for kp in fc.keyframe_points:
                        kp.interpolation = 'CONSTANT'
        except AttributeError:
            pass  # 5.x layered actions: bool props are constant anyway

# ---------------------------------------------------------------- camera
cam_data = bpy.data.cameras.new('ZK_Cam')
cam_data.sensor_fit = 'VERTICAL'
cam_data.sensor_height = 24.0
cam_data.clip_start = 0.05
cam_data.clip_end = 60000
cam = bpy.data.objects.new('ZK_Cam', cam_data)
sc.collection.objects.link(cam)
tgt = bpy.data.objects.new('ZK_Target', None)
sc.collection.objects.link(tgt)
con = cam.constraints.new('TRACK_TO')
con.target = tgt
con.track_axis = 'TRACK_NEGATIVE_Z'
con.up_axis = 'UP_Y'
sc.camera = cam
cam_data.dof.use_dof = True
cam_data.dof.focus_object = tgt


def fit_dist(frame_h, lens):
    vfov = 2 * math.atan(12.0 / lens)
    return (frame_h / 2) / math.tan(vfov / 2)


def zrel(r):
    return ZMIN + r * HH


C = axis
# key states: time, azimuth(deg, 0 = in front of statue at -Y, + = counter-clockwise from above),
# elevation(deg), target, frame height, lens, f-stop
S = [
    (0.0,  -42, 24, Vector((C.x, C.y, zrel(0.45))), 1.25 * FH, 35, 22),
    (9.0,  -24, 15, Vector((C.x, C.y, zrel(0.50))), 1.08 * FH, 35, 22),
    (13.0, -10, 2,  face,                           0.22 * HH, 85, 2.8),
    (16.0, 30, 30,  torch,                          0.22 * HH, 85, 2.8),
    (18.0, 45, 14,  Vector((C.x, C.y, zrel(0.50))), 1.00 * FH, 50, 16),
    (29.0, 405, 14, Vector((C.x, C.y, zrel(0.50))), 1.00 * FH, 50, 16),   # 360 orbit
    (33.0, 430, 40, Vector((C.x, C.y, zrel(0.40))), 3.20 * FH, 35, 22),
]
ORBIT = (18.0, 29.0)


def smooth(x):
    x = min(1, max(0, x))
    return x * x * x * (x * (x * 6 - 15) + 10)


def state_at(t):
    for i in range(len(S) - 1):
        a, b = S[i], S[i + 1]
        if a[0] <= t <= b[0]:
            u = (t - a[0]) / (b[0] - a[0])
            lin = (a[0], b[0]) == ORBIT
            e = u if lin else smooth(u)
            # orbit: ease only the first/last 8% so speed stays near constant
            if lin:
                ramp = 0.08
                if u < ramp:
                    e = (u * u / (2 * ramp)) / (1 - ramp)
                elif u > 1 - ramp:
                    v = 1 - u
                    e = 1 - (v * v / (2 * ramp)) / (1 - ramp)
                else:
                    e = (u - ramp / 2) / (1 - ramp)
            az = a[1] + (b[1] - a[1]) * e
            el = a[2] + (b[2] - a[2]) * e
            tg = a[3].lerp(b[3], e)
            fh = math.exp(math.log(a[4]) + (math.log(b[4]) - math.log(a[4])) * e)
            ln = a[5] + (b[5] - a[5]) * e
            fs = math.exp(math.log(a[6]) + (math.log(b[6]) - math.log(a[6])) * e)
            return az, el, tg, fh, ln, fs
    a = S[-1]
    return a[1], a[2], a[3], a[4], a[5], a[6]


def cam_pos(az, el, tg, dist):
    a, e = math.radians(az), math.radians(el)
    d = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    return tg + d * dist


focus_track = []
from bpy_extras.object_utils import world_to_camera_view
for f in range(0, NF + 1):
    t = f / FPS
    az, el, tg, fh, ln, fs = state_at(t)
    dist = fit_dist(fh, ln)
    p = cam_pos(az, el, tg, dist)
    if p.z < ZMIN - 0.02 * HH + 1.5:
        p.z = ZMIN - 0.02 * HH + 1.5
    cam.location = p
    tgt.location = tg
    cam_data.lens = ln
    cam_data.dof.aperture_fstop = fs
    cam.keyframe_insert('location', frame=f)
    tgt.keyframe_insert('location', frame=f)
    cam_data.keyframe_insert('lens', frame=f)
    cam_data.dof.keyframe_insert('aperture_fstop', frame=f)

# ---------------------------------------------------------------- dusk
fd0, fd1 = F(29.0), F(32.0)
for o in sc.objects:
    if o.type == 'LIGHT':
        L = o.data
        if L.type == 'SUN':
            e0 = L.energy
            L.keyframe_insert('energy', frame=fd0)
            L.energy = e0 * 0.5; L.keyframe_insert('energy', frame=fd1)
            c0 = tuple(L.color)
            L.keyframe_insert('color', frame=fd0)
            L.color = (1.0, 0.55, 0.32); L.keyframe_insert('color', frame=fd1)
        elif any(k in o.name.lower() for k in ('torch', 'beacon', 'flame', 'fire')):
            e0 = L.energy
            L.keyframe_insert('energy', frame=fd0)
            L.energy = e0 * 3.0; L.keyframe_insert('energy', frame=fd1)
glow_nodes = 0
for m in bpy.data.materials:
    if not m.node_tree:
        continue
    for nd in m.node_tree.nodes:
        tag = (nd.label + ' ' + nd.name + ' ' + m.name).upper()
        if 'TORCH_GLOW' in tag or ('FLAME' in tag and nd.type == 'EMISSION'):
            for inp in nd.inputs:
                if inp.name in ('Strength', 'Emission Strength'):
                    v = inp.default_value
                    inp.keyframe_insert('default_value', frame=fd0)
                    inp.default_value = v * 3.0
                    inp.keyframe_insert('default_value', frame=fd1)
                    glow_nodes += 1
if sc.world and sc.world.node_tree:
    for nd in sc.world.node_tree.nodes:
        if nd.type == 'BACKGROUND':
            s = nd.inputs['Strength']
            v = s.default_value
            s.keyframe_insert('default_value', frame=fd0)
            s.default_value = v * 0.6
            s.keyframe_insert('default_value', frame=fd1)

# ---------------------------------------------------------------- render settings
r = sc.render
sc.frame_start, sc.frame_end = 0, NF
sc.frame_step = A.frame_step
r.fps = FPS
r.resolution_x, r.resolution_y = W, H_
r.resolution_percentage = 50 if A.preview else A.pct
try:
    r.engine = A.engine
except TypeError:
    r.engine = 'BLENDER_EEVEE'
try:
    sc.eevee.taa_render_samples = 8 if A.preview else A.samples
except AttributeError:
    pass
if r.engine == 'CYCLES':  # test renders on machines without a GPU
    sc.cycles.samples = 8 if A.preview else A.samples
    sc.cycles.use_denoising = True
    sc.cycles.device = 'CPU'
try:
    r.use_motion_blur = not A.no_mblur
    r.motion_blur_shutter = 0.5
except AttributeError:
    pass

# focus point screen positions (for motion overlays), and events
for f in range(0, NF + 1, 1):
    sc.frame_set(f)
    pf = world_to_camera_view(sc, cam, face)
    pt = world_to_camera_view(sc, cam, torch)
    focus_track.append([round(pf.x, 4), round(1 - pf.y, 4), round(pt.x, 4), round(1 - pt.y, 4)])

segments = [
    {'name': 'build', 'start': 0, 'end': F(9.0)},
    {'name': 'push_face', 'start': F(9.0), 'end': F(13.0)},
    {'name': 'to_torch', 'start': F(13.0), 'end': F(16.0)},
    {'name': 'pull_back', 'start': F(16.0), 'end': F(18.0)},
    {'name': 'orbit360', 'start': F(18.0), 'end': F(29.0)},
    {'name': 'crane_dusk', 'start': F(29.0), 'end': NF},
]
events = {
    'fps': FPS, 'frames': NF + 1, 'res': [W, H_], 'ticks': ticks, 'segments': segments,
    'pieces': n, 'subject_height_m': round(HH, 2), 'glow_nodes': glow_nodes,
    'focus_screen': focus_track,  # per frame: face x,y, torch x,y (0..1, y from top)
}
with open(os.path.join(OUT, 'events.json'), 'w') as fh:
    json.dump(events, fh)
print(f'[zk] pieces={n} ticks={len(ticks)} frames={NF+1} glow_nodes={glow_nodes} rig {time.time()-T0:.1f}s')

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, 'cine_rig.blend'), copy=True)

if A.no_render:
    sys.exit(0)

if A.stills:
    try:
        r.image_settings.media_type = 'IMAGE'
    except (AttributeError, TypeError):
        pass
    r.image_settings.file_format = 'PNG'
    frs = []
    for x in A.stills.split(','):
        x = x.strip()
        if not x:
            continue
        if '-' in x:  # range a-b[:step]
            rng, _, st = x.partition(':')
            a, b = (int(v) for v in rng.split('-'))
            frs += list(range(a, min(b, NF) + 1, int(st or 1)))
        else:
            frs.append(int(x))
    for fr in frs:
        r.filepath = os.path.join(OUT, f'still_{fr:04d}.png')
        if os.path.exists(r.filepath):
            continue
        sc.frame_set(fr)
        bpy.ops.render.render(write_still=True)
        print(f'[zk] still {fr} {time.time()-T0:.0f}s')
else:
    try:
        r.image_settings.media_type = 'VIDEO'
    except (AttributeError, TypeError):
        pass
    r.image_settings.file_format = 'FFMPEG'
    r.ffmpeg.format = 'MPEG4'
    r.ffmpeg.codec = 'H264'
    r.ffmpeg.constant_rate_factor = 'PERC_LOSSLESS'
    r.ffmpeg.ffmpeg_preset = 'GOOD'
    r.filepath = os.path.join(OUT, 'cine.mp4')
    bpy.ops.render.render(animation=True)
    print(f'[zk] video done {time.time()-T0:.0f}s -> {r.filepath}')
