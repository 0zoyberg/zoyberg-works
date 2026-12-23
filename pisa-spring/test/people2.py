import bpy, sys, os
sys.path.insert(0, 'src')
import renderset
sc = bpy.context.scene; renderset.setup(sc, 640, 24)
sc.render.use_motion_blur, sc.render.motion_blur_shutter = True, .5
sc.render.resolution_y = 260
c = sc.camera.data
for tag, f in (('a', 150), ('b', 160), ('c', 160), ('d', 159), ('e', 161)):
    sc.frame_set(f); w = 34; c.lens = 36 * 102 / w; c.shift_x, c.shift_y = (10 + 4) / w, (1.8 - 1.7) / w
    sc.render.filepath = os.path.abspath(f'test/rp_{tag}_{f:03d}.png'); bpy.ops.render.render(write_still=True)
    print('P', f, [(n, [round(v, 2) for v in bpy.data.objects[n].location]) for n in ('person2', 'person7')])
