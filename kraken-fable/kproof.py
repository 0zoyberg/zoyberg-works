# kproof.py — proof clip material: 4 orthographic views at the concept sheet's angles and scale + a 360 turntable with the glow on.
# Blender -b kraken_rigged_std.blend --python kproof.py -- [ortho|turn|all] [scale]
import bpy, sys, os, math
from mathutils import Vector
sys.path.insert(0, os.path.expanduser("~/zoyberg-work/kraken-fable"))
import kspec, kpost
W = kspec.W
a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
what = a[0] if a else "all"; scale = int(a[1]) if len(a) > 1 else 100
N_TURN = 80                                                # 3.33 s at 24 fps
scn = bpy.context.scene; r = scn.render
r.image_settings.file_format = 'PNG'; r.film_transparent = False; r.use_motion_blur = False; r.use_compositing = False
r.engine = 'BLENDER_EEVEE'; scn.eevee.taa_render_samples = 32; scn.eevee.use_raytracing = True
scn.view_settings.view_transform = 'Standard'; scn.view_settings.look = 'None'
out = os.path.join(W, "proof"); os.makedirs(out, exist_ok=True)
wd = bpy.data.worlds.new("proof"); wd.use_nodes = True; nt = wd.node_tree; nt.nodes.clear()
bg = nt.nodes.new("ShaderNodeBackground"); wo = nt.nodes.new("ShaderNodeOutputWorld"); nt.links.new(bg.outputs[0], wo.inputs[0]); scn.world = wd
for o in scn.objects:
    if o.type == 'MESH': o.hide_render = o.name in ("blockout", "skin_base", "bones_viz")
lrig = bpy.data.objects.new("lrig", None); scn.collection.objects.link(lrig); SUNS = {}
for nm, rot in (("key", (55, 0, -40)), ("fill", (70, 0, 60)), ("rim", (120, 0, 170))):
    L = bpy.data.lights.new(nm, 'SUN'); L.angle = 0.3
    o = bpy.data.objects.new(nm, L); o.rotation_euler = [math.radians(x) for x in rot]; o.parent = lrig; scn.collection.objects.link(o); SUNS[nm] = L
cam = bpy.data.objects.new("pcam", bpy.data.cameras.new("pcam")); scn.collection.objects.link(cam); scn.camera = cam; cam.data.clip_end = 100
C = bpy.data.objects["CTRL"]
def ctrl(**kw):
    for k, v in kw.items(): C[k] = v
    C.update_tag()

if what in ("ortho", "all"):                               # same 4 angles, same px/unit as the concept sheet (352 px per unit), rendered at 2x
    r.resolution_x, r.resolution_y, r.resolution_percentage = 1200, 1774, scale
    r.film_transparent = True; r.image_settings.color_mode = 'RGBA'          # composited over the concept sheet's grey in make_clips.sh
    bg.inputs[0].default_value = (0.30, 0.30, 0.31, 1); bg.inputs[1].default_value = 0.6
    SUNS["key"].energy, SUNS["fill"].energy, SUNS["rim"].energy = 2.2, 0.8, 1.5
    ctrl(glow=0.04, ignite=2.0, eyeglow=0.35, pupil=0.55); scn.frame_set(8)
    cam.data.type = 'ORTHO'; cam.data.ortho_scale = 2.52; tgt = Vector((0, 0, 1.013))
    for nm, az in (("front", 0), ("side", 90), ("back", 180), ("q34", 50)):
        A = math.radians(az); pos = tgt + Vector((math.sin(A), -math.cos(A), 0)) * 12
        cam.location = pos; cam.rotation_euler = (tgt - pos).to_track_quat('-Z', 'Y').to_euler(); lrig.rotation_euler = (0, 0, A)
        r.filepath = os.path.join(out, "ortho_%s.png" % nm); bpy.ops.render.render(write_still=True); print("ORTHO", nm, flush=True)

if what in ("turn", "all"):                                # 360 turntable, glow on, dark background, heartbeat running
    r.resolution_x, r.resolution_y, r.resolution_percentage = 1080, 1350, scale
    r.film_transparent = False; r.image_settings.color_mode = 'RGB'
    bg.inputs[0].default_value = (0.0, 0.004, 0.006, 1); bg.inputs[1].default_value = 1.0
    SUNS["key"].energy, SUNS["fill"].energy, SUNS["rim"].energy = 0.10, 0.04, 0.55
    ctrl(glow=1.25, ignite=2.0, eyeglow=1.0, pupil=0.35)
    kpost.build_post(scn, bloom=0.6, vignette=0.3, dispersion=0.006, grain=0.012)
    cam.data.type = 'PERSP'; cam.data.lens = 50; tgt = Vector((0, 0, 0.90))
    for i in range(N_TURN):
        fp = os.path.join(out, "turn_%03d.png" % i)
        if os.path.exists(fp): continue
        A = math.radians(360.0 * i / N_TURN); pos = tgt + Vector((math.sin(A), -math.cos(A), 0.14)).normalized() * 5.1
        cam.location = pos; cam.rotation_euler = (tgt - pos).to_track_quat('-Z', 'Y').to_euler(); lrig.rotation_euler = (0, 0, A)
        scn.frame_set(1 + i); r.filepath = fp; bpy.ops.render.render(write_still=True)
    print("TURN done", flush=True)
print("PROOF DONE")
