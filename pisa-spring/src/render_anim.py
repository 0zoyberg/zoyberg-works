"""Resumable frame renderer.  Blender -b anim.blend -P src/render_anim.py -- outdir engine size samples frames
frames: 1-360 or 1,20,134-150. Existing frames are skipped."""
import bpy, sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import renderset
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out, eng, size, spp, fr = sys.argv[sys.argv.index('--') + 1:][:5]
sc = bpy.context.scene
renderset.setup(sc, int(size), int(spp), eng)
sc.cycles.transparent_max_bounces = 32                       # up to 15 overlapping dust puffs
sc.render.use_motion_blur, sc.render.motion_blur_shutter = True, .5
if eng == 'BLENDER_EEVEE':
    sc.eevee.motion_blur_steps = 2
    sc.render.use_persistent_data = True
F = []
for p in fr.split(','):
    a, *b = p.split('-'); F += range(int(a), int(b[0] if b else a) + 1)
os.makedirs(f'{ROOT}/{out}', exist_ok=True)
log = open(f'{ROOT}/logs/render_{out.replace("/", "_")}.log', 'a')
for f in F:
    p = f'{ROOT}/{out}/{f:04d}.png'
    if os.path.exists(p) and os.path.getsize(p) > 1000:
        continue
    t0 = time.time()
    sc.frame_set(f)
    sc.render.filepath = p[:-4] + '.part.png'
    bpy.ops.render.render(write_still=True)
    os.replace(p[:-4] + '.part.png', p)
    print('FRAME', f, round(time.time() - t0, 2), file=log, flush=True)
    print('FRAME', f, round(time.time() - t0, 2), flush=True)
