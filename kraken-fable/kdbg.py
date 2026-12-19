# kdbg.py — print where one arm's joints sit in the world and in the camera frame at given frames (pose/framing debugging)
import bpy, sys
from bpy_extras.object_utils import world_to_camera_view as w2c
a = sys.argv[sys.argv.index("--") + 1:]; scn = bpy.context.scene; rig = bpy.data.objects["rig"]; cam = bpy.data.objects["cam"]
for spec in a:
    t, frames = spec.split(":"); t = int(t)
    for f in [int(x) for x in frames.split(",")]:
        scn.frame_set(f); bpy.context.view_layer.update(); cp = cam.matrix_world.translation
        print("FRAME", f, "arm", t, "cam", [round(v, 2) for v in cp], "lens", round(cam.data.lens, 1), "focus", round(cam.data.dof.focus_distance, 2), "rig", [round(v, 2) for v in rig.location])
        for j in (0, 3, 6, 8, 11, 14, 17, 20, 23):
            pb = rig.pose.bones["T%d_%02d" % (t, j)]; M = rig.matrix_world @ pb.matrix; h = M.translation; z = M.col[2].xyz; v = w2c(scn, cam, h)
            print("   j%02d (%.2f %.2f %.2f) screen x %.2f y %.2f dist %.2f | underside faces camera %.2f" % (j, h.x, h.y, h.z, v.x, v.y, (h - cp).length, -z.dot((cp - h).normalized())))
