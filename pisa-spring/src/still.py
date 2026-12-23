"""Test and still renders.  Blender -b scene.blend -P src/still.py -- out.png pose cam size samples [engine]
pose: rest | up | max | tug.  cam: main | close | base | crane | left."""
import bpy, sys, os, math, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import motion, rig, crane, renderset
jobs = sys.argv[sys.argv.index('--') + 1:]
sc = bpy.context.scene
if os.environ.get('LOOK'):                          # light tests: sun,sky,exposure,look,r,g,b
    v = os.environ['LOOK'].split(',')
    bpy.data.lights['sun'].energy = float(v[0]); sc.world.node_tree.nodes['Background'].inputs[1].default_value = float(v[1])
    sc.view_settings.exposure = float(v[2]); sc.view_settings.look = 'AgX - ' + v[3]
    if len(v) > 4: bpy.data.lights['sun'].color = [float(x) for x in v[4:7]]
for job in jobs:                                    # several jobs in one Blender: out,pose,cam,size,samples[,engine]
    out, pose, cam, size, spp, *eng = job.split(',')
    size, spp = int(size), int(spp)
    renderset.setup(sc, size, spp, eng[0] if eng else 'CYCLES')
    c = sc.camera
    c.location, c.rotation_euler = (-4, -120, 1.7), (math.pi / 2, 0, 0)
    c.data.lens, c.data.shift_x, c.data.shift_y = 50, 0, .36
    if pose == 'max':
        t = motion.T0 + 1 / 2.2                     # exact peak between frames 146 and 147
        sl = motion.bone_slopes(t)
        print('LEAN', motion.lean(t))
    else:
        sl = np.radians(np.full(16, {'rest': motion.REST, 'up': 0.0}.get(pose, 0.0)))
        if pose == 'tug':
            sl = motion.bone_slopes(motion.T0 - 1e-6)
    rig.still_pose(sl)
    if pose == 'max':                               # the hook has already slipped: where the brief's swing puts it
        s0, s1 = motion.bone_slopes(motion.T0), motion.bone_slopes(0)
        rig.hang_hook(rig.hook_at(t, s0, s1), crane.TIP)

    def zoom(x, z, w):                              # same viewpoint, longer lens, shifted
        c.data.lens = 36 * 120 / w
        c.data.shift_x, c.data.shift_y = (x + 4) / w, (z - 1.7) / w
    if cam == 'close':
        zoom(3.4, 47.8, 25)
    elif cam == 'base':
        zoom(0, 5.5, 24)
    elif cam == 'crane':
        zoom(-24, 9, 34)
    elif cam == 'truck':
        zoom(-37, 5, 15)
    elif cam == 'people':
        zoom(16, 3.5, 13)
    elif cam == 'hook':
        zoom(-8.5, 50, 12)
    elif cam == 'three':                            # three-quarter check view
        c.location, c.rotation_euler = (-75, -75, 14), (math.radians(94), 0, math.radians(-45))
        c.data.lens, c.data.shift_y = 34, .12
    t0 = time.time()
    sc.render.filepath = out if out.startswith('/') else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), out)
    bpy.ops.render.render(write_still=True)
    print('RENDER', out, pose, cam, size, spp, round(time.time() - t0, 1), 's', flush=True)
