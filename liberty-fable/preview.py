"""Quick review renders from liberty.blend:  blender -b liberty.blend -P preview.py -- name:az:el:dist:tx:ty:tz:lens ..."""
import bpy, sys, math, os
from mathutils import Vector
sc = bpy.context.scene
argv = sys.argv[sys.argv.index('--') + 1:]
res = (640, 800)
samples = 16
out = os.path.join(os.path.dirname(bpy.data.filepath), '_prev')
os.makedirs(out, exist_ok=True)
sc.eevee.taa_render_samples = samples
cd = bpy.data.cameras.new('prev'); cd.sensor_fit = 'VERTICAL'; cd.sensor_height = 24; cd.clip_start = 0.3; cd.clip_end = 30000
cam = bpy.data.objects.new('prev', cd); sc.collection.objects.link(cam); sc.camera = cam
for a in argv:
    if a.startswith('res='):
        res = tuple(int(v) for v in a[4:].split('x')); continue
    if a.startswith('hide='):
        for o in sc.objects:
            if 'stage' in o.keys() and str(o['stage']) in a[5:].split(','):
                o.hide_render = True
        continue
    nm, az, el, dist, tx, ty, tz, lens = a.split(':')
    az, el, dist, tx, ty, tz, lens = map(float, (az, el, dist, tx, ty, tz, lens))
    A, E = math.radians(az), math.radians(el)
    t = Vector((tx, ty, tz))
    cam.location = t + Vector((math.sin(A) * math.cos(E), -math.cos(A) * math.cos(E), math.sin(E))) * dist
    cam.rotation_euler = (t - cam.location).to_track_quat('-Z', 'Y').to_euler()
    cd.lens = lens
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.filepath = os.path.join(out, nm + '.png')
    bpy.ops.render.render(write_still=True)
