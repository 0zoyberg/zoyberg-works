# Replay of the Colosseum build in one shot:
#   build (stages 1-9, intact amphitheatre) -> ruin pass (removed parts fall and crumble)
#   -> details -> stage -> full 360 degree orbit of the finished model.
# Uses the custom properties written by build.py: `stage`, `order`, `removed`.
#
#   /Applications/Blender.app/Contents/MacOS/Blender -b colosseum.blend -P replay.py
#   REPLAY_STRIDE=40        -> preview: render every 40th frame only, keep the frames, no video
#   REPLAY_FRAMES=310,330   -> preview: render just these frames

import bpy, math, os, re, shutil, subprocess, time
from mathutils import Vector

OUT = os.path.dirname(os.path.abspath(__file__))
STRIDE = int(os.environ.get("REPLAY_STRIDE", 1))
scene = bpy.context.scene

FPS = 30
STAGE_FRAMES = {1: 15, 2: 25, 3: 18, 4: 70, 5: 55, 6: 26, 7: 26, 8: 26, 9: 46,   # 9 includes a short hold on the intact building
                10: 84, 11: 36, 12: 45}
LABELS = {1: "01  plinth and plaza", 2: "02  hypogeum", 3: "03  foundation rings", 4: "04  inner rings and radial walls",
          5: "05  cavea", 6: "06  outer wall  storey 1", 7: "07  outer wall  storey 2", 8: "08  outer wall  storey 3",
          9: "09  attic", 10: "10  ruin pass", 11: "11  details", 12: "12  stage"}
ORBIT = 210               # frames of the closing 360 degree orbit
DROP_F, DROP_H = 6, 10.0  # building: each piece drops into place (frames, metres)
FALL_F = 13               # ruin: each removed piece falls, tilts and crumbles (frames)
CAM_AZ0, CAM_AZ1, CAM_EL, CAM_DIST, CAM_TGT = -128.0, -58.0, 33.0, 375.0, (0.0, -8.0, 9.0)

# ------------------------------------------------------------------ timeline
meshes = [o for o in scene.objects if o.type == 'MESH' and "stage" in o]
start, f = {}, 0
for s in sorted(STAGE_FRAMES):
    start[s] = f
    f += STAGE_FRAMES[s]
BUILD_END = f
TOTAL = BUILD_END + ORBIT
RUIN0, RUIN_N = start[10], STAGE_FRAMES[10]

appear, vanish, no_drop, swap = {}, {}, set(), set()
by_stage = {}
for o in meshes:
    by_stage.setdefault(int(o["stage"]), []).append(o)
for s, obs in by_stage.items():
    obs.sort(key=lambda o: o["order"])
    a0, span = start[s], STAGE_FRAMES[s] - DROP_F - 2
    if s == 9:
        span -= 20                                     # hold on the complete amphitheatre
    if s == 10:                                        # new ruin pieces land in the second half of the ruin pass
        a0, span = RUIN0 + 0.5 * RUIN_N, 0.5 * RUIN_N - DROP_F - 2
    for k, o in enumerate(obs):
        appear[o.name] = a0 + span * k / max(1, len(obs) - 1)
for o in by_stage.get(1, []):                          # the base board and plaza are there from the first frame
    if not o.name.startswith("plinth"):
        appear[o.name] = -100.0

# removed parts go in reverse build order (attic first), spread over the first 70 % of the ruin pass
removed = sorted((o for o in meshes if o.get("removed")), key=lambda o: -o["order"])
for k, o in enumerate(removed):
    vanish[o.name] = RUIN0 + 0.7 * (RUIN_N - FALL_F) * k / max(1, len(removed) - 1)
# a broken radial wall replaces its intact version on the same frame (swap, nothing falls)
rx = re.compile(r"radial_(?:ruin_)?([oi])\w*?_b(\d+)")
gone = {}
for o in removed:
    m = rx.match(o.name)
    if m:
        gone[(m.group(1), int(m.group(2)))] = o
for o in by_stage.get(10, []):
    m = rx.match(o.name) if o.name.startswith("radial_ruin") else None
    if m and (m.group(1), int(m.group(2))) in gone:
        old = gone[(m.group(1), int(m.group(2)))]
        appear[o.name] = vanish[old.name]
        no_drop.add(o.name)
        swap.add(old.name)

base = {o.name: (o.location.copy(), o.rotation_euler.copy(), o.scale.copy()) for o in meshes}
coll = bpy.data.collections.get("10_ruin_removed")
if coll:
    coll.hide_render = False                           # visibility is driven per object below

# ------------------------------------------------------------ camera + label
cam = bpy.data.cameras.new("cam_replay")
cam.lens, cam.clip_start, cam.clip_end = 50, 1.0, 4000.0
cam_ob = bpy.data.objects.new("cam_replay", cam)
scene.collection.objects.link(cam_ob)
scene.camera = cam_ob

mat = bpy.data.materials.new("replay_ink")
try:
    if mat.node_tree is None:
        mat.use_nodes = True
except Exception:
    pass
nt = mat.node_tree
nt.nodes.clear()
em, out = nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeOutputMaterial")
em.inputs[0].default_value = (0.09, 0.05, 0.025, 1.0)
nt.links.new(em.outputs[0], out.inputs[0])
txt = bpy.data.curves.new("replay_label", 'FONT')
txt.size = 0.30
txt.materials.append(mat)
label = bpy.data.objects.new("replay_label", txt)
scene.collection.objects.link(label)
label.parent = cam_ob
label.location = (-3.3, 3.05, -10.0)       # top-left corner of the frame, on the studio background
try:
    label.visible_shadow = False
except Exception:
    pass
for o in scene.objects:                    # the stage-grid label of build.py must not show up here
    if o.type == 'FONT' and o is not label:
        o.hide_render = True


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def stage_at(fr):
    cur = 1
    for s in sorted(start):
        if fr >= start[s]:
            cur = s
    return cur


def set_frame(fr):
    shown = 0
    for o in meshes:
        n = o.name
        a, v = appear.get(n), vanish.get(n)
        loc0, rot0, sc0 = base[n]
        if a is None or fr < a:
            o.hide_render = True
            continue
        if v is not None and fr >= v:
            t = (fr - v) / FALL_F
            if n in swap or t >= 1.0:
                o.hide_render = True
                continue
            o.hide_render = False                      # falling: accelerate down, drift outwards, tilt, crumble
            out_dir = Vector((loc0.x, loc0.y, 0.0))
            if out_dir.length > 1e-3:
                out_dir.normalize()
            o.location = loc0 + out_dir * (7.0 * t) + Vector((0, 0, -(loc0.z + 4.0) * t * t))
            o.rotation_euler = (rot0.x + 0.7 * t, rot0.y, rot0.z)
            k = 1.0 - max(0.0, (t - 0.6) / 0.4)
            o.scale = sc0 * k
            continue
        o.hide_render = False
        shown += 1
        t = (fr - a) / DROP_F
        dz = DROP_H * (1 - t) ** 2 if (t < 1 and n not in no_drop) else 0.0
        o.location = (loc0.x, loc0.y, loc0.z + dz)
        o.rotation_euler, o.scale = rot0, sc0
    if fr < BUILD_END:
        az = CAM_AZ0 + (CAM_AZ1 - CAM_AZ0) * smooth(fr / BUILD_END)
    else:
        az = CAM_AZ1 + 360.0 * smooth((fr - BUILD_END) / (ORBIT - 1))
    az, el, tgt = math.radians(az), math.radians(CAM_EL), Vector(CAM_TGT)
    cam_ob.location = tgt + Vector((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el))) * CAM_DIST
    cam_ob.rotation_euler = (tgt - cam_ob.location).to_track_quat('-Z', 'Y').to_euler()
    txt.body = (LABELS[stage_at(fr)] if fr < BUILD_END else "13  finished model") + f"      {shown} pieces"


# -------------------------------------------------------------------- render
scene.render.resolution_x = scene.render.resolution_y = 1080
scene.render.resolution_percentage = 100
scene.eevee.taa_render_samples = 24
scene.render.image_settings.file_format = 'JPEG'
scene.render.image_settings.quality = 93
tmp = os.path.join(OUT, "_replay")
os.makedirs(tmp, exist_ok=True)
t0 = time.time()
PICK = os.environ.get("REPLAY_FRAMES")
frames = [int(x) for x in PICK.split(",")] if PICK else list(range(0, TOTAL, STRIDE))
for fr in frames:
    set_frame(fr)
    scene.render.filepath = os.path.join(tmp, f"f_{fr:04d}.jpg")
    bpy.ops.render.render(write_still=True)
print(f"REPLAY frames={len(frames)} of {TOTAL} ({TOTAL / FPS:.1f} s) ruin={RUIN0}-{RUIN0 + RUIN_N} orbit_from={BUILD_END} render_s={time.time() - t0:.1f}")

if STRIDE == 1 and not PICK:
    ff = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    res = subprocess.run([ff, "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", os.path.join(tmp, "f_%04d.jpg"),
                          "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", "-movflags", "+faststart",
                          os.path.join(OUT, "replay.mp4")], capture_output=True, text=True)
    if res.returncode == 0:
        shutil.rmtree(tmp, ignore_errors=True)
        print("REPLAY wrote replay.mp4")
    else:
        print("REPLAY ffmpeg failed, frames kept in", tmp, res.stderr[-400:])
