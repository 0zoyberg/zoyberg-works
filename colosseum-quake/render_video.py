# Render frames of recorded runs for the video (headless).
#   blender -b -P render_video.py -- job.json K N
# job.json: {"mode": "cell" | "main" | "orbit", "rec": "runs/<id>_rec.npz", "out": "out/frames_x", "res": 1080,
#            "samples": 32, "sim_frames": [...]  (one recorded frame index, 1-based, per video frame),
#            "shake": 5.0, "bays_agree": [80 x 0/1], "orbit_deg": 60}
# K N: this process renders the video frames j with j % N == K (to run 3 processes side by side).
# All block positions are shown relative to the north plate, so the static scenery and the north wall stay together;
# the camera gets the real ground displacement x "shake".
import bpy, json, math, os, sys, time
import numpy as np
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import geom as G

argv = sys.argv[sys.argv.index("--") + 1:]
JOB = json.load(open(os.path.join(HERE, argv[0])))
K, N = int(argv[1]), int(argv[2])
d = np.load(os.path.join(HERE, JOB["rec"]))
names, rec, plate = [str(x) for x in d["names"]], d["rec"], d["plate"]
bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "sim_base.blend"))
scene = bpy.context.scene
scene.rigidbody_world.enabled = False
obs = [bpy.data.objects[nm] for nm in names]
scales = [ob.scale.copy() for ob in obs]

# camera: the diorama direction (camera in the south, looking north), framed a little tighter on the building
AZ, EL, DIST = -90.0, 33.0, 270.0
TGT = Vector(JOB.get("target", (0.0, -34.0, 6.0)))
LENS = float(JOB.get("lens", 40.0))
cam_data = bpy.data.cameras.new("cam_quake")
cam_data.lens = LENS
cam_data.clip_start, cam_data.clip_end = 1.0, 4000.0
cam = bpy.data.objects.new("cam_quake", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam


def place_cam(az_deg, offset=(0.0, 0.0, 0.0)):
    az, el = math.radians(az_deg), math.radians(EL)
    rot = Matrix.Rotation(math.radians(az_deg - AZ), 3, 'Z')
    tgt = rot @ TGT
    loc = tgt + Vector((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el))) * DIST
    cam.location = loc + Vector(offset)
    cam.rotation_euler = (tgt - loc).to_track_quat('-Z', 'Y').to_euler()


def apply(f):
    f = min(max(int(f), 1), rec.shape[0])
    off = Vector(plate[f - 1].tolist())
    row = rec[f - 1]
    for ob, r, sc in zip(obs, row, scales):
        ob.matrix_world = Matrix.LocRotScale(Vector(r[:3].tolist()) - off, Quaternion(r[3:].tolist()), sc)
    return off


res = int(JOB.get("res", 1080))
scene.render.resolution_x = scene.render.resolution_y = res
scene.render.resolution_percentage = 100
scene.eevee.taa_render_samples = int(JOB.get("samples", 32))
scene.render.image_settings.file_format = 'JPEG'
scene.render.image_settings.quality = 96
out = os.path.join(HERE, JOB["out"])
os.makedirs(out, exist_ok=True)
mode = JOB["mode"]
frames = JOB["sim_frames"]
shake = float(JOB.get("shake", 0.0))

lines = []
if mode == "orbit":
    # one thin strip per bay floating on the line of the original wall top: black = run and real ruin agree, red = differ
    def emit(name, rgb):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        o, e = nt.nodes.new("ShaderNodeOutputMaterial"), nt.nodes.new("ShaderNodeEmission")
        e.inputs[0].default_value = (*rgb, 1.0)
        e.inputs[1].default_value = 1.0
        nt.links.new(e.outputs[0], o.inputs[0])
        return m
    M_OK, M_BAD, M_WHITE = emit("line_ok", (0.004, 0.004, 0.004)), emit("line_bad", (0.80, 0.06, 0.025)), emit("line_white", (1.0, 1.0, 1.0))
    me = bpy.data.meshes.new("line_box")
    v = [(x, y, z) for x in (-0.5, 0.5) for y in (-0.5, 0.5) for z in (-0.5, 0.5)]
    me.from_pydata(v, [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    for i in range(G.NB):
        cen, rz, ln = G.bay_xf(i, -1.5)
        pair = []
        for mat, w, h, z in ((M_WHITE, 3.4, 0.5, 51.0), (M_OK if JOB["bays_agree"][i] else M_BAD, 2.2, 0.6, 51.5)):
            ob = bpy.data.objects.new(f"line_{i:02d}", me.copy())
            ob.data.materials.append(mat)
            ob.location, ob.rotation_euler, ob.scale = (cen[0], cen[1], z), (0, 0, rz), (ln * 0.86, w, h)
            ob.visible_shadow = False
            scene.collection.objects.link(ob)
            pair.append(ob)
        lines.append(pair)
    REVEAL = [(60 + s * k) % G.NB for k in range(41) for s in ((1, -1) if 0 < k < 40 else (1,))]   # from the south, both ways

t0 = time.time()
n_done = 0
for j, f in enumerate(frames):
    if j % N != K:
        continue
    path = os.path.join(out, f"f_{j:04d}.jpg")
    if os.path.exists(path):
        continue
    off = apply(f)
    if mode == "orbit":
        nf = len(frames)
        u = j / max(1, nf - 1)
        ease = 0.5 - 0.5 * math.cos(math.pi * u)
        place_cam(AZ - float(JOB.get("orbit_deg", 60.0)) * ease)
        shown = int(len(REVEAL) * min(1.0, j / float(JOB.get("reveal_frames", 45))))
        vis = set(REVEAL[:shown])
        for i, pair in enumerate(lines):
            for ob in pair:
                ob.hide_render = i not in vis
    else:
        place_cam(AZ, (off.x * shake, off.y * shake, off.z * shake))
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    n_done += 1
    if n_done % 20 == 0:
        print(f"  {mode} part {K}/{N}: {n_done} frames {time.time() - t0:.0f}s", flush=True)
print(f"RENDERED {mode} part {K}/{N}: {n_done} frames in {time.time() - t0:.0f}s")
