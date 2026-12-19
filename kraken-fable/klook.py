# klook.py — look-dev stills from look_views.json.  Blender -b <rigged.blend> --python klook.py -- <engine> [scale] [samples] [only-name]
import bpy, sys, os, time, json
from mathutils import Vector
sys.path.insert(0, os.path.expanduser("~/zoyberg-work/kraken-fable"))
import kspec, kscene, kmat
a = sys.argv[sys.argv.index("--") + 1:]
engine = a[0]; scale = int(a[1]) if len(a) > 1 else 50; samples = int(a[2]) if len(a) > 2 and a[2] != "-" else None; only = a[3] if len(a) > 3 else None
scn = bpy.context.scene
kmat.build_materials()
if "seabed" not in bpy.data.objects: kscene.build_env()
kscene.setup_render(engine, samples, scale)
print("VT", [e.identifier for e in type(scn.view_settings).bl_rna.properties['view_transform'].enum_items], "LOOKS", [e.identifier for e in type(scn.view_settings).bl_rna.properties['look'].enum_items][:30])
if os.environ.get("KVT"):
    scn.view_settings.view_transform = os.environ["KVT"]
    try: scn.view_settings.look = os.environ.get("KLOOK", "None")
    except Exception as ex: print("look fail", ex)
scn.view_settings.exposure = float(os.environ.get("KEXP", "0"))
for o in bpy.data.objects:
    if o.type == 'LIGHT' and not o.name.startswith("G_"): o.data.energy *= float(os.environ.get("KLIGHT", "1"))
cam = bpy.data.objects.new("lookcam", bpy.data.cameras.new("lookcam")); scn.collection.objects.link(cam); scn.camera = cam
ctrl = bpy.data.objects["CTRL"]
for v in json.load(open(os.path.join(kspec.W, "look_views.json"))):
    if only and v["name"] != only: continue
    cp, tg = Vector(v["cam"]), Vector(v["tgt"])
    cam.location = cp; cam.rotation_euler = (tg - cp).to_track_quat('-Z', 'Y').to_euler(); cam.data.lens = v["lens"]; cam.data.sensor_width = 36
    cam.data.dof.use_dof = True; cam.data.dof.focus_distance = v.get("focus", (tg - cp).length); cam.data.dof.aperture_fstop = v.get("fstop", 2.8)
    cam.data.clip_start = 0.01
    for k in ("glow", "ignite", "pupil", "eyeglow"):
        if k in v: ctrl[k] = v[k]
    ctrl.update_tag(); scn.frame_set(v.get("frame", 40))
    scn.render.filepath = os.path.join(kspec.W, "renders", "look_%s_%s.png" % (v["name"], engine.lower()))
    t = time.time(); bpy.ops.render.render(write_still=True); print("LOOK %s %s %.1fs" % (v["name"], engine, time.time() - t))
