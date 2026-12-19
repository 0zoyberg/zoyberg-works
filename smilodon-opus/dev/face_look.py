# renders the head from 3 angles at a given frame: blender -b X.blend -P dev/face_look.py -- FRAME OUTPREFIX
import bpy, sys, os, numpy as np
from mathutils import Vector
a = sys.argv[sys.argv.index('--') + 1:]
f = int(a[0]); pre = a[1]
sc = bpy.context.scene; sc.frame_set(f)
sc.render.resolution_percentage = 50
cd = bpy.data.cameras.new('LOOK'); cd.lens = 85; cd.sensor_width = 36
cam = bpy.data.objects.new('LOOK', cd); sc.collection.objects.link(cam); sc.camera = cam
cd.dof.use_dof = False
tgt = bpy.data.objects['FOCUS_head'].matrix_world.translation.copy() + Vector((0, 0.04, 0.03))
for az in (90, 35, 0):
    A = np.radians(az); E = np.radians(5); d = 1.15
    pos = tgt + d * Vector((np.sin(A) * np.cos(E), -np.cos(A) * np.cos(E), np.sin(E)))
    cam.location = pos; cam.rotation_euler = (tgt - pos).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = f'{pre}_{az:03d}.png'
    bpy.ops.render.render(write_still=True)
sys.stdout.flush(); os._exit(0)
