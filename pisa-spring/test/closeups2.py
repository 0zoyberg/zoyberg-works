import bpy, sys, os
sys.path.insert(0, 'src')
import renderset
sc = bpy.context.scene; renderset.setup(sc, 640, 40); sc.cycles.transparent_max_bounces = 24
sc.render.use_motion_blur, sc.render.motion_blur_shutter = True, .5
c = sc.camera.data
def zoom(x, z, w): c.lens = 36 * 120 / w; c.shift_x, c.shift_y = (x + 4) / w, (z - 1.7) / w
for nm, f, x, z, w in (('dust', 141, 6, 44, 34), ('dust', 147, 6, 44, 34), ('dust', 160, 6, 44, 34)):
    sc.frame_set(f); zoom(x, z, w); sc.render.filepath = os.path.abspath(f'test/cu_{nm}_{f}.png'); bpy.ops.render.render(write_still=True)
