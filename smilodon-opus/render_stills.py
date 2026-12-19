# render_stills.py - stills from smilodon.blend.  blender -b smilodon.blend -P render_stills.py -- [pct] [names...]
import bpy, sys, os
import numpy as np
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(bpy.data.filepath))
sys.path.insert(0, HERE)
from smil import timeline as TL

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
pct = int(argv[0]) if argv and argv[0].isdigit() else 100
names = [a for a in argv if not a.isdigit()]
outdir = HERE if pct == 100 else os.path.join(HERE, 'dev')
sc = bpy.context.scene
sc.render.resolution_percentage = pct

cd = bpy.data.cameras.new('STILL_CAM'); cd.sensor_fit = 'HORIZONTAL'; cd.sensor_width = 36
cam = bpy.data.objects.new('STILL_CAM', cd); sc.collection.objects.link(cam)
cd.dof.use_dof = False


def place(az, el, dist, lens, tgt, fstop=None, focus=None):
    A, E = np.radians(az), np.radians(el)
    t = Vector(tgt)
    cam.location = t + dist * Vector((np.sin(A) * np.cos(E), -np.cos(A) * np.cos(E), np.sin(E)))
    cam.rotation_euler = (t - cam.location).to_track_quat('-Z', 'Y').to_euler()
    cd.lens = lens
    if fstop:
        cd.dof.use_dof = True; cd.dof.aperture_fstop = fstop
        cd.dof.focus_distance = (Vector(focus or tgt) - cam.location).length
    else:
        cd.dof.use_dof = False


def head():
    return bpy.data.objects['FOCUS_head'].matrix_world.translation.copy()


STILLS = {
    # name: (time s, camera setup or None = film camera)
    'still_skull': (1.0, lambda: place(80, 6, 0.80, 70, head() + Vector((0, 0.06, -0.03))), None),
    'still_bones': (6.99, lambda: place(-55, 10, 3.0, 50, (0, 0.03, 0.55)), None),
    'still_blobs': (10.45, lambda: place(-45, 12, 3.0, 50, (0, 0.03, 0.55)), None),
    'still_clay': (16.49, lambda: place(-50, 9, 3.0, 50, (0, 0.03, 0.56)), None),
    'still_painted': (18.99, lambda: place(-48, 8, 3.0, 50, (0, 0.03, 0.56)), None),
    'still_alive': (29.6, None, None),
    'closeup_head': (29.0, lambda: place(28, 4, 0.95, 85, head() + Vector((0, 0.0, -0.02)), 2.8, head()), None),
}
for n, (t, setup, _) in STILLS.items():
    if names and n not in names:
        continue
    f = int(round(TL.t2f(t)))
    sc.frame_set(f)
    if setup:
        setup(); sc.camera = cam
    else:
        sc.camera = bpy.data.objects['CAM']
    sc.render.filepath = os.path.join(outdir, n + '.png')
    bpy.ops.render.render(write_still=True)
    print('STILL', n, f, flush=True)

sys.stdout.flush()
os._exit(0)
