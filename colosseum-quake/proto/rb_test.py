# API test: do breakable FIXED constraints break in background when stepping with frame_set?
import bpy, math
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = 60
bpy.ops.rigidbody.world_add()
rbw = sc.rigidbody_world
print("RBW", rbw, rbw.collection, rbw.constraints)
if rbw.collection is None:
    rbw.collection = bpy.data.collections.new("RBW")
if rbw.constraints is None:
    rbw.constraints = bpy.data.collections.new("RBC")
rbw.substeps_per_frame = 5
rbw.solver_iterations = 20
rbw.point_cache.frame_start, rbw.point_cache.frame_end = 1, 600
def box(name, loc, size, kind, mass=1.0):
    me = bpy.data.meshes.new(name)
    sx, sy, sz = (s / 2 for s in size)
    v = [(x, y, z) for x in (-sx, sx) for y in (-sy, sy) for z in (-sz, sz)]
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    me.from_pydata(v, [], f)
    ob = bpy.data.objects.new(name, me)
    ob.location = loc
    sc.collection.objects.link(ob)
    return ob
plate = box("plate", (0, 0, -0.5), (40, 40, 1), 'PASSIVE')
blocks = [box(f"b{k}", (0, 0, 2.5 + 5 * k), (1.3, 2.4, 5), 'ACTIVE') for k in range(4)]
with bpy.context.temp_override(selected_objects=blocks, object=blocks[0], active_object=blocks[0]):
    print("add active", bpy.ops.rigidbody.objects_add(type='ACTIVE'))
with bpy.context.temp_override(selected_objects=[plate], object=plate, active_object=plate):
    print("add passive", bpy.ops.rigidbody.objects_add(type='PASSIVE'))
plate.rigid_body.kinematic = True
plate.rigid_body.collision_shape = 'BOX'
plate.rigid_body.friction = 0.7
for b in blocks:
    b.rigid_body.collision_shape = 'BOX'
    b.rigid_body.mass = 1.3 * 2.4 * 5 * 2400
    b.rigid_body.friction = 0.7
    b.rigid_body.restitution = 0.0
    b.rigid_body.use_deactivation = False
cons = []
pairs = [(plate, blocks[0])] + [(blocks[k], blocks[k + 1]) for k in range(3)]
for a, b in pairs:
    e = bpy.data.objects.new("c_" + a.name + "_" + b.name, None)
    e.location = (a.location + b.location) / 2
    sc.collection.objects.link(e)
    with bpy.context.temp_override(object=e, active_object=e, selected_objects=[e]):
        r = bpy.ops.rigidbody.constraint_add(type='FIXED')
    c = e.rigid_body_constraint
    c.object1, c.object2 = a, b
    c.use_breaking = True
    c.breaking_threshold = float(__import__("os").environ.get("THR", "3000"))
    c.disable_collisions = False
    cons.append(e)
print("constraints", [(e.name, e.rigid_body_constraint is not None) for e in cons], len(rbw.constraints.objects))
# shake: 1 Hz, amplitude from env (m)
amp = float(__import__("os").environ.get("AMP", "0.08"))
for f in range(1, 601):
    t = (f - 1) / 60
    env = min(1, t / 2) * (1 if t < 6 else max(0, 1 - (t - 6) / 2))
    plate.location.x = amp * env * math.sin(2 * math.pi * 1.0 * t)
    plate.keyframe_insert("location", frame=f)
import time
t0 = time.time()
for f in range(1, 601):
    sc.frame_set(f)
    if f in (1, 60, 120, 240, 360, 480, 600):
        dg = bpy.context.evaluated_depsgraph_get()
        top = blocks[3].evaluated_get(dg).matrix_world
        print(f"f{f} plate_x={plate.evaluated_get(dg).matrix_world.translation.x:.3f} top=({top.translation.x:.2f},{top.translation.z:.2f}) tilt={math.degrees(math.acos(max(-1,min(1,top.col[2].z)))):.1f}")
print("time", time.time() - t0)
