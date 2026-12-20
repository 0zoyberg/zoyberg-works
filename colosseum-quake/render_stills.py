# Render stills of a recorded run from the diorama camera.
#   blender -b -P render_stills.py -- runs/<id>_rec.npz out_prefix frame,frame,... [camera]
import bpy, os, sys, time
import numpy as np
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[sys.argv.index("--") + 1:]
d = np.load(os.path.join(HERE, argv[0]))
names, rec = [str(x) for x in d["names"]], d["rec"]
frames = [int(x) for x in argv[2].split(",")]
cam = argv[3] if len(argv) > 3 else "cam_diorama_top"
bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "sim_base.blend"))
scene = bpy.context.scene
scene.rigidbody_world.enabled = False
obs = [bpy.data.objects[nm] for nm in names]
scene.camera = bpy.data.objects[cam]
scene.render.resolution_x = scene.render.resolution_y = 1080
scene.eevee.taa_render_samples = 32
scene.render.image_settings.file_format = 'PNG'
for f in frames:
    f = min(max(f, 1), rec.shape[0])
    row = rec[f - 1]
    for ob, r in zip(obs, row):
        ob.matrix_world = Matrix.LocRotScale(Vector(r[:3]), Quaternion(r[3:]), ob.scale)
    scene.render.filepath = os.path.join(HERE, f"{argv[1]}_f{f:04d}.png")
    t = time.time()
    bpy.ops.render.render(write_still=True)
    print(f"STILL {scene.render.filepath} {time.time() - t:.1f}s", flush=True)
