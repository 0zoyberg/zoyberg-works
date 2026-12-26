"""The film scene with the low cat. Tests:  ONLY=40,126  SCALE=50  DENS=0.4  SAMPLES=32  OUT=out/tests  TAG=_a  CROP=x0,x1,y0,y1 (0..1, from the bottom)  KEEP=1 (crop, but keep the picture size)
Film: RANGE=52,225  FOLDER=out/frames_low  STEP=1   Clay pass: CLAY=1"""
import sys, os, math, time; sys.path.insert(0, os.getcwd())
import bpy, setup, motion, lowcat, leg, ham, fridge, layout as L
from mathutils import Vector
ev = os.environ.get; T0 = time.time(); bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; CLAY = ev("CLAY") == "1"
bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
con = bpy.data.collections.new("CONTACT"); sc.collection.children.link(con); kit = fridge.build(sc, con); ham.build(con); t1 = time.time()
a, b, st = 1, setup.FRAMES, 1
if ev("ONLY"): frames = [int(x) for x in ev("ONLY").split(",")]
else: a, b = (int(x) for x in ev("RANGE", "1,276").split(",")); st = int(ev("STEP", 1)); frames = list(range(a, b + 1, st))
keys = sorted({g for f in frames for g in (f - 1, f, f + 1)}); C = lowcat.build(sc, con, keys, float(ev("DENS", 1)), fur=not CLAY)
def carried(src, bone, span=None):
    """a copy that rides on one bone of the leg. The skin or fur is worked out in the world as before, but rendered in the bone's own space:
    blur then comes from one moving object, not from half a million moving hairs. span: the part of the skin this copy shows, metres along the leg"""
    src.hide_render = True; name = src.name + "_" + bone; me = bpy.data.meshes.new(name) if src.type == "MESH" else bpy.data.hair_curves.new(name); o = bpy.data.objects.new(name, me); sc.collection.objects.link(o)
    for m in src.data.materials: me.materials.append(m)
    g = bpy.data.node_groups.new(name, "GeometryNodeTree"); g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry"); g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry"); N, K = g.nodes, g.links
    oi, out = N.new("GeometryNodeObjectInfo"), N.new("NodeGroupOutput"); oi.transform_space = "RELATIVE"; oi.inputs["Object"].default_value = src; geo = oi.outputs["Geometry"]
    if span:
        at = N.new("GeometryNodeInputNamedAttribute"); at.data_type = "FLOAT"; at.inputs["Name"].default_value = "along"; av = [x for x in at.outputs if x.enabled][0]; lo, hi, both, de = N.new("ShaderNodeMath"), N.new("ShaderNodeMath"), N.new("ShaderNodeMath"), N.new("GeometryNodeDeleteGeometry"); lo.operation, hi.operation, both.operation = "LESS_THAN", "GREATER_THAN", "ADD"; lo.inputs[1].default_value, hi.inputs[1].default_value = span
        for x in (lo, hi): K.new(av, x.inputs[0])
        K.new(lo.outputs[0], both.inputs[0]); K.new(hi.outputs[0], both.inputs[1]); K.new(geo, de.inputs["Geometry"]); K.new(both.outputs[0], de.inputs["Selection"]); geo = de.outputs[0]
    K.new(geo, out.inputs[0]); o.modifiers.new("Carry", "NODES").node_group = g; o.rotation_mode = "QUATERNION"; o.cycles.use_motion_blur = True; o.cycles.use_deform_motion = False; last = None
    for f in keys:
        M = POSE[f][bone]; q = M.to_quaternion()
        if last and last.dot(q) < 0: q.negate()
        last = q.copy(); o.location, o.rotation_quaternion = M.to_translation(), q; o.keyframe_insert("location", frame=f); o.keyframe_insert("rotation_quaternion", frame=f)
    return o
POSE = {f: motion.pose(f) for f in keys}; limb = [C["claws"]]
for t in ("", "_L"):
    for part, bone, span in (("paw", "paw", (-9, .016)), ("fore", "forearm", (.008, .154)), ("arm", "humerus", (.146, 9))): limb += [carried(C["skin" + t], bone + t, span)] + ([carried(C[part + t], bone + t)] if part + t in C else [])
body = [o for n, o in C.items() if o.type != "ARMATURE" and not n.startswith(("skin", "paw", "fore", "arm", "claws"))]
for o in body: o.cycles.use_motion_blur = True; o.cycles.use_deform_motion = False
lamp = bpy.data.objects["lamp"]; twin = lamp.copy(); twin.name = "lamp_on_cat"; sc.collection.objects.link(twin)                # the same lamp, same place, same strength: only the lamp cover does not shade the cat from it
def link(kind, ob, objs, state):
    g = bpy.data.collections.new(ob.name + kind); [g.objects.link(o) for o in objs]; setattr(ob.light_linking, kind, g)
    for c_ in g.collection_objects: c_.light_linking.link_state = state
link("receiver_collection", lamp, body + limb, "EXCLUDE"); far = twin.copy(); far.data = lamp.data.copy(); far.name = "lamp_on_head"; sc.collection.objects.link(far); far.data.shadow_soft_size = .016; HEAD = float(ev("HEAD", .55))      # the cover cuts about half of the light that goes out of the door to the head
far.data.animation_data_clear()                                                         # its own keys, or it would dim the lamp itself
for f in range(0, setup.FRAMES + 2): far.data.energy = fridge.LAMP_W * setup.lamp(f) * HEAD; far.data.keyframe_insert("energy", frame=f)
near = twin.copy(); near.data = lamp.data.copy(); near.name = "lamp_on_hold"; sc.collection.objects.link(near); near.data.shadow_soft_size = .045; near.data.animation_data_clear(); hold = [o for o in limb if o.name.split("_")[-1] == "L"]; limb1 = [o for o in limb if o not in hold]      # the lid of the jar throws a shadow over the holding paw: here its edge is wide and soft
wet = [C["cornea-1"], C["cornea1"]]; dry = [o for o in body if o not in wet]      # the lamp's reflection in the eyes is worked out in the cornea itself, see lowcat.GLINT
for f in range(0, setup.FRAMES + 2): near.data.energy = fridge.LAMP_W * setup.lamp(f) * float(ev("HOLDL", 1.9)); near.data.keyframe_insert("energy", frame=f)
for l_, objs in ((twin, limb1), (near, hold), (far, dry)): link("receiver_collection", l_, objs, "INCLUDE"); link("blocker_collection", l_, [o for n, o in kit.objs.items() if n.startswith("hood_")], "EXCLUDE")
FILL = float(ev("FILL", 0))                                                             # frames 72 to 92: the lifted paw throws its shadow down its own leg and seems to float. Here two lamps share the leg, together always the one lamp: one is stopped by the paw, the other is not, and FILL moves the light from the first to the second
if FILL:
    arm1 = [o for o in limb1 if o.name.endswith(("_forearm", "_humerus"))]; hand1 = [o for o in limb1 if o not in arm1]; hood = [o for n, o in kit.objs.items() if n.startswith("hood_")]
    # never quite zero: a lamp at zero is dropped, the count of lamps changes and with it the limit on bounced light
    for nm, stop, w in (("lamp_leg_a", hood, lambda k: 1 - k), ("lamp_leg_b", hood + hand1, lambda k: k * float(ev("LEGB", 1)))):
        la = twin.copy(); la.data = lamp.data.copy(); la.name = nm; sc.collection.objects.link(la); la.data.animation_data_clear()
        for f in range(0, setup.FRAMES + 2): la.data.energy = fridge.LAMP_W * setup.lamp(f) * w(min(max(motion.pchip(f, [(71, 0.0), (76, FILL), (87, FILL), (92, 0.0)]), .002), .998)); la.data.keyframe_insert("energy", frame=f)
        link("receiver_collection", la, arm1, "INCLUDE"); link("blocker_collection", la, stop, "EXCLUDE")
    link("receiver_collection", twin, hand1, "INCLUDE"); print("FILL", [o.name for o in arm1], [o.name for o in hand1], "lamp at", tuple(lamp.matrix_world.translation))
for g in keys:                                                                          # no cat in the kitchen before it arrives: the loop starts and ends empty
    for o, x in [(o, lowcat.IN <= g < lowcat.OUT) for o in body + limb] + [(bpy.data.objects["ham"], g < 227)]: o.hide_render = o.hide_viewport = not x; o.keyframe_insert("hide_render", frame=g); o.keyframe_insert("hide_viewport", frame=g)

cam = setup.apply(); c = sc.cycles; r = sc.render
cam.data.dof.use_dof = True; cam.data.dof.focus_distance = (Vector((*L.HAM_C, .006)) - setup.CAM).length + .012; cam.data.dof.aperture_fstop = float(ev("FSTOP", 20)); cam.data.dof.aperture_blades = 0
# the limit on bright bounced light works on one lamp at a time: the first film had 3 lamps and a limit of 4, here are 5 lamps, so the same limit is 4 * 5 / 3, or the walls come out darker than in the reused frames
c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces, c.transparent_max_bounces = 9, 4, 4, 6, 12; c.caustics_reflective = c.caustics_refractive = False; c.sample_clamp_indirect = float(ev("CLAMP", 4 * (7 if FILL else 5) / 3))
sc.cycles_curves.shape = "RIBBONS"; sc.cycles_curves.subdivisions = 2; c.debug_bvh_time_steps = int(ev("BVHT", 3)); c.use_adaptive_sampling = False; c.use_light_tree = False; c.denoising_use_gpu = True; r.use_persistent_data = True
sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - High Contrast"; sc.view_settings.exposure = float(ev("EXPO", 0))
r.resolution_percentage = int(ev("SCALE", 100)); c.samples = int(ev("SAMPLES", 42))                                 # 42 plain samples look the same as 64 here and take half the time

GAIN = ((1, 1), (7, 1), (8, 7.5), (9, 7.0), (10, 5.8), (11, 4.3), (12, 3.0), (13, 2.0), (14, 1.35), (15, 1.06), (17, .92), (22, 1), (276, 1))
def lens(sc):
    """what a tiny sensor adds: darker corners and a little moving grain"""
    g = bpy.data.node_groups.new("lens", "CompositorNodeTree"); g.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor"); N, K = g.nodes, g.links; sc.compositing_node_group = g; r.use_compositing = True
    rl, out, co = N.new("CompositorNodeRLayers"), N.new("NodeGroupOutput"), N.new("CompositorNodeImageCoordinates"); K.new(rl.outputs["Image"], co.inputs[0]); uni, pix = co.outputs["Normalized"], co.outputs["Pixel"]
    def vm(op, a, b=None, out=0, s=None):
        x = N.new("ShaderNodeVectorMath"); x.operation = op; K.new(a, x.inputs[0])
        if b is not None: (K.new(b, x.inputs[1]) if not isinstance(b, tuple) else setattr(x.inputs[1], "default_value", b))
        if s is not None: (K.new(s, x.inputs["Scale"]) if not isinstance(s, float) else setattr(x.inputs["Scale"], "default_value", s))
        return x.outputs[out]
    def ma(op, a, b, c=None):
        x = N.new("ShaderNodeMath"); x.operation = op
        for i, v in enumerate((a, b, c)):
            if v is None: continue
            if isinstance(v, (int, float)): x.inputs[i].default_value = v
            else: K.new(v, x.inputs[i])
        return x.outputs[0]
    gain = N.new("ShaderNodeValue")                                                # the camera sat in the dark: the first frames of light burn out, then it stops down, a touch too far, and settles
    for f, g in GAIN: gain.outputs[0].default_value = g; gain.outputs[0].keyframe_insert("default_value", frame=f)
    rad = vm("LENGTH", vm("SUBTRACT", uni, (.5, .5, 0)), out=1); vig = ma("SUBTRACT", 1.0, ma("MULTIPLY", ma("POWER", rad, 2.6), .85)); im = vm("SCALE", rl.outputs["Image"], s=ma("MULTIPLY", vig, gain.outputs[0]))
    wn = N.new("ShaderNodeTexWhiteNoise"); wn.noise_dimensions = "4D"; K.new(pix, wn.inputs["Vector"]); wn.inputs["W"].default_value = 0; wn.inputs["W"].keyframe_insert("default_value", frame=1); wn.inputs["W"].default_value = setup.FRAMES * 1.0; wn.inputs["W"].keyframe_insert("default_value", frame=1 + setup.FRAMES)
    sp = N.new("ShaderNodeSeparateXYZ"); K.new(im, sp.inputs[0]); lum = ma("ADD", ma("MULTIPLY", sp.outputs[1], .7), ma("MULTIPLY", sp.outputs[0], .3)); grey = ma("SUBTRACT", wn.outputs["Value"], .5)
    k = ma("DIVIDE", .034, ma("SQRT", ma("ADD", ma("MAXIMUM", lum, 0.0), .02), None)); n = vm("ADD", vm("SCALE", im, s=ma("MULTIPLY", grey, k)), vm("SCALE", vm("SUBTRACT", wn.outputs["Color"], (.5, .5, .5)), s=.0010)); K.new(vm("ADD", im, n), out.inputs[0])      # grain follows the brightness of each colour, so it never runs wild in deep red
if not CLAY: lens(sc)
else:
    cm = bpy.data.materials.new("clay"); cm.use_nodes = True; cm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.5, .5, .5, 1); cm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = .8; sc.view_layers[0].material_override = cm
if ev("CROP"): x0, x1, y0, y1 = (float(v) for v in ev("CROP").split(",")); r.use_border = True; r.use_crop_to_border = ev("KEEP") != "1"; r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = x0, x1, y0, y1
print(f"scene ready {time.time() - T0:.1f} s (fridge and ham {t1 - T0:.1f} s)")
if ev("ONLY"):
    out = os.path.join(setup.ROOT, ev("OUT", "out/tests")); os.makedirs(out, exist_ok=True)
    for f in frames: t = time.time(); sc.frame_set(f); r.filepath = f"{out}/f_{f:04d}{ev('TAG', '')}.png"; bpy.ops.render.render(write_still=True); print(f"frame {f}: {time.time() - t:.1f} s")
elif ev("RANGE"): setup.render(a, b, ev("FOLDER", "out/frames"), st)
