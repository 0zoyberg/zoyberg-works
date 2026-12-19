# Replay of the Colosseum build: reveals every object in its original build order
# (custom properties `stage` and `order` written by build.py), lets the ruin pass
# take the removed parts away again, and renders replay.mp4.
#
#   /Applications/Blender.app/Contents/MacOS/Blender -b colosseum.blend -P replay.py
#   REPLAY_STRIDE=40  -> preview: render every 40th frame only, keep the frames, no video

import bpy, math, os, shutil, subprocess, time
from mathutils import Vector

OUT = os.path.dirname(os.path.abspath(__file__))
STRIDE = int(os.environ.get("REPLAY_STRIDE", 1))
scene = bpy.context.scene

FPS = 30
# frames spent on each stage (the ruin pass and the busy stages get more time)
STAGE_FRAMES = {1: 18, 2: 30, 3: 20, 4: 78, 5: 60, 6: 30, 7: 30, 8: 30, 9: 30, 10: 66, 11: 42, 12: 51}
LABELS = {1: "01  plinth and plaza", 2: "02  hypogeum", 3: "03  foundation rings", 4: "04  inner rings and radial walls",
          5: "05  cavea", 6: "06  outer wall  storey 1", 7: "07  outer wall  storey 2", 8: "08  outer wall  storey 3",
          9: "09  attic", 10: "10  ruin pass", 11: "11  details", 12: "12  stage"}
HOLD = 45                 # frames of the finished model at the end
DROP_F, DROP_H = 6, 10.0  # each piece drops into place: frames, metres
CAM_AZ0, CAM_AZ1, CAM_EL, CAM_DIST, CAM_TGT = -128.0, -58.0, 33.0, 385.0, (0.0, -8.0, 6.0)

# ------------------------------------------------------------------ timeline
meshes = [o for o in scene.objects if o.type == 'MESH' and "stage" in o]
start, f = {}, 0
for s in sorted(STAGE_FRAMES):
    start[s] = f
    f += STAGE_FRAMES[s]
BUILD_END = f
TOTAL = BUILD_END + HOLD

appear, vanish = {}, {}
by_stage = {}
for o in meshes:
    by_stage.setdefault(int(o["stage"]), []).append(o)
for s, obs in by_stage.items():
    obs.sort(key=lambda o: o["order"])
    a0, span = start[s], STAGE_FRAMES[s] - DROP_F - 2
    if s == 10:           # ruin pass: removals first, the broken pieces and loose blocks follow
        a0, span = start[s] + 0.35 * STAGE_FRAMES[s], 0.65 * STAGE_FRAMES[s] - DROP_F - 2
    for k, o in enumerate(obs):
        appear[o.name] = a0 + span * k / max(1, len(obs) - 1)
for o in by_stage.get(1, []):          # the base board and plaza are there from the first frame
    if not o.name.startswith("plinth"):
        appear[o.name] = -100.0
# removed parts vanish in reverse build order (top storeys first)
removed = sorted((o for o in meshes if o.get("removed")), key=lambda o: -o["order"])
for k, o in enumerate(removed):
    vanish[o.name] = start[10] + 0.6 * STAGE_FRAMES[10] * k / max(1, len(removed) - 1)
base_z = {o.name: o.location.z for o in meshes}

coll = bpy.data.collections.get("10_ruin_removed")
if coll:
    coll.hide_render = False             # visibility is driven per object below

# ------------------------------------------------------------ camera + label
cam = bpy.data.cameras.new("cam_replay")
cam.lens, cam.clip_start, cam.clip_end = 50, 1.0, 4000.0
cam_ob = bpy.data.objects.new("cam_replay", cam)
scene.collection.objects.link(cam_ob)
scene.camera = cam_ob

mat = bpy.data.materials.new("label_ink")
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
txt = bpy.data.curves.new("label", 'FONT')
txt.size, txt.align_x = 0.30, 'LEFT'
txt.materials.append(mat)
label = bpy.data.objects.new("label", txt)
scene.collection.objects.link(label)
label.parent = cam_ob
label.location = (-3.3, -3.3, -10.0)      # bottom-left corner of the frame, 10 m in front of the lens
try:
    label.visible_shadow = False
except Exception:
    pass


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
    for o in meshes:
        a, v = appear.get(o.name), vanish.get(o.name)
        vis = a is not None and fr >= a and not (v is not None and fr >= v)
        o.hide_render = not vis
        if vis:
            t = (fr - a) / DROP_F
            o.location.z = base_z[o.name] + (DROP_H * (1 - t) ** 2 if t < 1 else 0.0)
    az = math.radians(CAM_AZ0 + (CAM_AZ1 - CAM_AZ0) * smooth(fr / BUILD_END))
    el, tgt = math.radians(CAM_EL), Vector(CAM_TGT)
    cam_ob.location = tgt + Vector((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el))) * CAM_DIST
    cam_ob.rotation_euler = (tgt - cam_ob.location).to_track_quat('-Z', 'Y').to_euler()
    shown = sum(1 for o in meshes if not o.hide_render)
    txt.body = (LABELS[stage_at(fr)] if fr < BUILD_END else "13  materials and light") + f"      {shown} pieces"


# -------------------------------------------------------------------- render
scene.render.resolution_x = scene.render.resolution_y = 1080
scene.render.resolution_percentage = 100
scene.eevee.taa_render_samples = 24
scene.render.image_settings.file_format = 'JPEG'
scene.render.image_settings.quality = 93
tmp = os.path.join(OUT, "_replay")
os.makedirs(tmp, exist_ok=True)
t0 = time.time()
for fr in range(0, TOTAL, STRIDE):
    set_frame(fr)
    scene.render.filepath = os.path.join(tmp, f"f_{fr:04d}.jpg")
    bpy.ops.render.render(write_still=True)
print(f"REPLAY frames={len(range(0, TOTAL, STRIDE))} of {TOTAL} ({TOTAL / FPS:.1f} s) render_s={time.time() - t0:.1f}")

if STRIDE == 1:
    ff = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    res = subprocess.run([ff, "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", os.path.join(tmp, "f_%04d.jpg"),
                          "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", os.path.join(OUT, "replay.mp4")],
                         capture_output=True, text=True)
    if res.returncode == 0:
        shutil.rmtree(tmp, ignore_errors=True)
        print("REPLAY wrote replay.mp4")
    else:
        print("REPLAY ffmpeg failed, frames kept in", tmp, res.stderr[-400:])
