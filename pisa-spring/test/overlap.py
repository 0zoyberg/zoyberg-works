import bpy, sys, os, numpy as np
sys.path.insert(0, 'src')
import renderset
sc = bpy.context.scene; C = np.array([-4., -120., 1.7])
best = (0, 0)
for f in range(134, 216):
    sc.frame_set(f); R = []
    for o in sc.objects:
        if o.name.startswith('puff') and not o.hide_render:
            p = np.array(o.location) - C; s = o.scale; R.append((p[0]/p[1], p[2]/p[1], s[0]/2/p[1], s[2]/2/p[1]))
    if not R: continue
    R = np.array(R); g = np.stack(np.meshgrid(np.linspace(-.25, .3, 160), np.linspace(0, .6, 160)), -1).reshape(-1, 2)
    n = ((abs(g[:, None, 0] - R[None, :, 0]) < R[None, :, 2]) & (abs(g[:, None, 1] - R[None, :, 1]) < R[None, :, 3])).sum(1).max()
    best = max(best, (int(n), f))
print('P most dust cards behind one pixel:', best)
renderset.setup(sc, 640, 24); sc.render.use_motion_blur = True; sc.render.resolution_y = 260
c = sc.camera.data; sc.frame_set(160); w = 34; c.lens = 36 * 102 / w; c.shift_x, c.shift_y = 14 / w, .1 / w
for b in (8, 24, 64):
    sc.cycles.transparent_max_bounces = b
    sc.render.filepath = os.path.abspath(f'test/tb_{b:02d}.png'); bpy.ops.render.render(write_still=True)
