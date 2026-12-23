import bpy, sys, os
sys.path.insert(0, 'src')
import renderset
sc = bpy.context.scene; renderset.setup(sc, 540, 16); sc.render.use_motion_blur, sc.render.motion_blur_shutter = True, .5
sc.frame_set(187)
for b in (32, 96):
    sc.cycles.transparent_max_bounces = b; sc.render.filepath = os.path.abspath(f'test/worst_{b}.png'); bpy.ops.render.render(write_still=True)
