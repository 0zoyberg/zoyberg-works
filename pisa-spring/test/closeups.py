import bpy, sys, os
sys.path.insert(0, 'src')
import renderset
sc = bpy.context.scene; renderset.setup(sc, 640, 40); sc.cycles.transparent_max_bounces = 24
sc.render.use_motion_blur, sc.render.motion_blur_shutter = True, .5
c = sc.camera.data
def zoom(x, z, w): c.lens = 36 * 120 / w; c.shift_x, c.shift_y = (x + 4) / w, (z - 1.7) / w
for nm, f, x, z, w in (('hook', 135, -13, 49, 14), ('hook', 137, -13, 49, 14), ('hook', 139, -11, 49, 16), ('bells', 147, 11, 50, 26), ('base', 146, 0, 3, 24), ('hook', 351, -7, 49, 14)):
    sc.frame_set(f); zoom(x, z, w); sc.render.filepath = os.path.abspath(f'test/cu_{nm}_{f}.png'); bpy.ops.render.render(write_still=True)
