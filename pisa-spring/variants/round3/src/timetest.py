"""Seconds per final-quality frame, measured on moving frames with motion blur; also the framing check."""
import bpy, sys, os, time, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import motion, rig, crane, renderset
from bpy_extras.object_utils import world_to_camera_view as w2c
from mathutils import Vector
sc = bpy.context.scene
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spp = int(sys.argv[-1])
c = sc.camera
c.location = (-4, -120, 1.7)
res = {}
for nm, t in (('tug -5.00', motion.T0 - 1e-6), ('peak +10.84', motion.T0 + 1 / 2.2), ('rest', 0)):
    sl = motion.bone_slopes(t); rig.still_pose(sl)
    dg = bpy.context.evaluated_depsgraph_get()
    P = []
    for n in ('tower', 'flag'):
        me = bpy.data.objects[n].evaluated_get(dg).data
        co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', co); P.append(co.reshape(-1, 3))
    P = np.vstack(P)
    f = lambda p: np.array(w2c(sc, c, Vector(p))[:2])
    E = np.array([f(P[i]) for i in (P[:, 0].argmin(), P[:, 0].argmax(), P[:, 2].argmax())])
    res[nm] = dict(tower_x=[round(float(E[:, 0].min()), 3), round(float(E[:, 0].max()), 3)], tower_top=round(float(E[2, 1]), 3),
                   boom_tip=[round(float(x), 3) for x in f(crane.TIP + np.array([0, 0, 1.2]))])
print('FRAMING (0..1 is inside the frame)', json.dumps(res))
s0, s1 = motion.bone_slopes(motion.T0), motion.bone_slopes(0)
for fr in range(143, 149):
    t = motion.tof(fr); sl = motion.bone_slopes(t); rig.pose(sl, fr)
    for i in range(7):
        rig.ride(bpy.data.objects[f'bell{i}'], sl, 0, fr); rig.ride(bpy.data.objects[f'beam{i}'], sl, 0, fr)
    rig.hang_hook(rig.hook_at(t, s0, s1), crane.TIP, 0, fr)
renderset.setup(sc, 1080, spp)
sc.render.use_motion_blur, sc.render.motion_blur_shutter = True, .5
T = []
for fr in (144, 145, 146):
    t0 = time.time(); sc.frame_set(fr)
    sc.render.filepath = f'{ROOT}/test/time_{fr}.png'
    bpy.ops.render.render(write_still=True); T.append(round(time.time() - t0, 1))
    print('FRAME', fr, T[-1], 's', flush=True)
m = sum(T[1:]) / len(T[1:])
json.dump(dict(samples=spp, seconds=T, steady=round(m, 1), hours_360=round(m * 360 / 3600, 2), framing=res), open(f'{ROOT}/logs/time_{spp}.json', 'w'), indent=1)
print('STEADY', round(m, 1), 's/frame ->', round(m * 360 / 3600, 2), 'h for 360 frames')
