"""The low cat's motion in plain grey, no fur. Film camera, everything lit.  RANGE=50,230 FOLDER=out/cat_motion_low_frames  or  ONLY=126,170 OUT=out/tests/grey  VIEW=film|side|top|face"""
import sys, os, math, time; sys.path.insert(0, os.getcwd()); import bpy, setup, motion as m, lowcat, ham, fridge, layout as L; from mathutils import Vector, Matrix
ev = os.environ.get; T0 = time.time(); bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; con = bpy.data.collections.new("CONTACT"); sc.collection.children.link(con); kit = fridge.build(sc, con); ham.build(con)
frames = [int(x) for x in ev("ONLY").split(",")] if ev("ONLY") else list(range(int(ev("RANGE", "50,230").split(",")[0]), int(ev("RANGE", "50,230").split(",")[1]) + 1)); keys = sorted({g for f in frames for g in (f - 1, f, f + 1)}); C = lowcat.build(sc, con, keys, fur=False); print(f"built {time.time() - T0:.1f} s")
def flat(n, c, r=.8):
    x = bpy.data.materials.new(n); x.use_nodes = True; b = x.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (c, c, c, 1); b.inputs["Roughness"].default_value = r; return x
room, cat, nose, meat, wh = flat("g_room", .24), flat("g_cat", .50), flat("g_nose", .12, .5), flat("g_ham", .40), flat("g_whisker", .75)
e = bpy.data.materials["iris"].node_tree; mx = [n for n in e.nodes if n.type == "MIX" and abs(n.inputs[7].default_value[0] - .002) < 1e-5][0]; [e.links.remove(l) for l in list(e.links) if l.to_socket == mx.inputs[6]]; mx.inputs[6].default_value = (.30, .30, .30, 1)      # grey eyes, but with pupil and lid
mine = set(C.values())
for o in bpy.data.objects:
    if o.type in ("MESH", "CURVE", "CURVES") and o.data:
        mt = None if o.name.startswith(("CatEye", "CatCornea")) else nose if o.name == "CatNose" else wh if o.name == "CatWhiskers" else cat if o in mine else meat if o.name == "ham" else room; mt and (o.data.materials.clear(), o.data.materials.append(mt))
    if o.type == "LIGHT": o.hide_render = True
for o in mine:
    if o.type == "ARMATURE": continue
    for f in keys: o.hide_render = not (lowcat.IN <= f < lowcat.OUT); o.keyframe_insert("hide_render", frame=f)
cam = setup.apply(); r = sc.render; r.engine = "BLENDER_EEVEE"; r.use_motion_blur = False; sc.eevee.taa_render_samples = 16; sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"; sc.view_settings.exposure = .40; r.resolution_percentage = int(ev("SCALE", 50))
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .30
def area(loc, to, e, size): d = bpy.data.lights.new("t", "AREA"); d.energy, d.size = e, size; o = bpy.data.objects.new("t", d); sc.collection.objects.link(o); o.location = loc; o.rotation_mode = "QUATERNION"; o.rotation_quaternion = (Vector(to) - Vector(loc)).to_track_quat("-Z", "Y")
area((.17, .05, .29), (-.10, .50, .04), 1.7, .14); area((-.06, .03, .20), (-.08, .53, .05), .7, .22)
v = ev("VIEW", "film")
if v != "film":
    c = bpy.data.objects.new("test_cam", bpy.data.cameras.new("test_cam")); sc.collection.objects.link(c); loc, to = {"side": ((-1.35, .55, .12), (-.10, .55, -.10)), "top": ((-.12, .50, 1.25), (-.12, .50, 0)), "face": ((-.03, .10, .10), (-.07, .53, .06))}[v]; c.location = loc; c.rotation_mode = "QUATERNION"; c.rotation_quaternion = (Vector(to) - Vector(loc)).to_track_quat("-Z", "Y"); c.data.lens = 40; c.data.clip_start = .01; sc.camera = c
    hide = {"wall_L", "wall_R", "shell_L", "shell_R", "ceiling", "shell_T", "milk", "back", "shell_B", "liner"}; [setattr(o, "hide_render", True) for o in bpy.data.objects if o.name in hide or (v == "top" and o.name.startswith(("hood", "lamp", "ceil", "shell_T"))) or (v == "front" and o.name.startswith(("back", "wall")))]
    area((-1.2, .2, .9), (-.1, .55, 0), 25, .5)
if ev("ONLY"):
    out = os.path.join(setup.ROOT, ev("OUT", "out/tests/grey")); os.makedirs(out, exist_ok=True)
    for f in frames: t = time.time(); sc.frame_set(f); r.filepath = f"{out}/{v}_{f:04d}.png"; bpy.ops.render.render(write_still=True); print(f"frame {f}: {time.time() - t:.1f} s")
else: t = time.time(); setup.render(frames[0], frames[-1], ev("FOLDER", "out/cat_motion_low_frames")); print(f"{len(frames)} frames, {time.time() - t:.0f} s")
