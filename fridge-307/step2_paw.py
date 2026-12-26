"""The paw alone on a plain grey stand-in for shelf, plate and ham. Film camera at 100, 126, 170, plus one close-up.
Env: ONLY=100,126  SCALE=50  DENS=0.4  SAMPLES=64  VIEWS=film,close"""
import sys, os, math, time; sys.path.insert(0, os.getcwd())
import bpy, bmesh, setup, motion, paw, layout as L
from mathutils import Vector
ev = os.environ.get; T0 = time.time()
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
con = bpy.data.collections.new("CONTACT"); sc.collection.children.link(con)
def mat(n, c, r=.6):
    m = bpy.data.materials.new(n); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (*c, 1); b.inputs["Roughness"].default_value = r; return m
GREY, PALE, MID = mat("plain", (.30, .30, .31)), mat("pale", (.42, .42, .42)), mat("mid", (.36, .30, .29))
def add(n, bm, m, bev=0, col=con):
    me = bpy.data.meshes.new(n); bm.to_mesh(me); bm.free(); me.materials.append(m); o = bpy.data.objects.new(n, me); col.objects.link(o); me.shade_smooth()
    if bev: b = o.modifiers.new("b", "BEVEL"); b.width, b.segments, b.harden_normals = bev, 4, False
    return o
def box(n, b, m, bev=0):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts: v.co = Vector((b[0] + (v.co.x + .5) * (b[1] - b[0]), b[2] + (v.co.y + .5) * (b[3] - b[2]), b[4] + (v.co.z + .5) * (b[5] - b[4])))
    return add(n, bm, m, bev)
def lathe(n, c, prof, m, N=96):
    bm = bmesh.new(); rs = [[bm.verts.new((c[0] + r * math.cos(2 * math.pi * i / N), c[1] + r * math.sin(2 * math.pi * i / N), z)) for i in range(N)] for r, z in prof]
    for p, q in zip(rs, rs[1:]):
        for i in range(N): bm.faces.new((p[i], p[(i + 1) % N], q[(i + 1) % N], q[i]))
    bm.faces.new(rs[0]); bm.faces.new(rs[-1]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); return add(n, bm, m)
box("shelf", (-.6, .6, -.1, .4602, -.014, 0), GREY, .003)
rs = [.002, .03, .048, .056, .064, .070, .0745]
lathe("plate", L.PLATE_C, [(r, L.plate_z(L.PLATE_C[0] + r, L.PLATE_C[1])) for r in rs] + [(r, max(.0002, L.plate_z(L.PLATE_C[0] + r, L.PLATE_C[1]) - .002)) for r in rs[::-1]], PALE)
import ham as ham_mod
ham = ham_mod.build(con)
dent = lambda f: None
rig = paw.build(sc, con, density=float(ev("DENS", 1)), fur=ev("FUR", "1") == "1")
frames = [int(x) for x in ev("ONLY", "100,126,170").split(",")]
paw.animate(rig, sorted({g for f in frames for g in (f - 1, f, f + 1)}))
# light: the film's lamp, plus the weak bounce of a white fridge
la = bpy.data.objects.new("lamp", bpy.data.lights.new("lamp", "POINT")); sc.collection.objects.link(la); la.location = L.LAMP
la.data.shadow_soft_size = .013; la.data.energy = float(ev("LAMP", 9.5)); la.data.color = (1, .90, .78)
h = box("hood", (-.30, .30, .238, .241, .2855, .40), GREY); con.objects.unlink(h); sc.collection.objects.link(h)          # the lamp housing keeps the light out of the kitchen
sc.world = bpy.data.worlds.new("w"); sc.world.use_nodes = True; WN, WK = sc.world.node_tree.nodes, sc.world.node_tree.links
lp, mx = WN.new("ShaderNodeLightPath"), WN.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.inputs[6].default_value, mx.inputs[7].default_value = (.075, .077, .082, 1), (.0016, .0018, .0024, 1)
WK.new(lp.outputs["Is Camera Ray"], mx.inputs[0]); WK.new(mx.outputs[2], WN["Background"].inputs[0])
cam = setup.apply(); sc.render.resolution_percentage = int(ev("SCALE", 100)); sc.cycles.samples = int(ev("SAMPLES", 128)); sc.cycles.max_bounces, sc.cycles.transmission_bounces, sc.cycles.transparent_max_bounces = 10, 8, 8
sc.cycles_curves.shape = "RIBBONS"; sc.cycles_curves.subdivisions = 2; sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
sc.cycles.debug_bvh_time_steps = int(ev("BVHT", 0))
print(f"scene ready {time.time() - T0:.1f} s"); out = os.path.join(setup.ROOT, ev("OUT", "out/tests")); os.makedirs(out, exist_ok=True); tag = ev("TAG", "")
def gaps(f):
    """distance from each toe's lowest skin to what is under it, on the final deformed mesh"""
    import numpy as np
    dg = bpy.context.evaluated_depsgraph_get(); sk = bpy.data.objects["CatSkin"]; me = sk.evaluated_get(dg).data; n = len(me.vertices); co = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    rest = np.empty(n * 3, np.float32); sk.data.vertices.foreach_get("co", rest); w = paw.toe_weights(rest.reshape(-1, 3)); r = []
    for k in w:
        q = co[w[k] > .8]; q = q[np.argsort(q[:, 2])[:4000]]
        g = np.array([z - (motion.floor_z(float(x), float(y), f)) for x, y, z in q]); r.append(f"{k} {1000 * g.min():.2f} mm, {int((g < .0012).sum())} points on the ground")
    print(f"frame {f} toe gaps: " + "; ".join(r))
def crop(f):
    """BORDER=1: render only the paw and lower leg, full pixel size (fast tests)"""
    from bpy_extras.object_utils import world_to_camera_view as wv
    bpy.context.view_layer.update(); c = wv(sc, cam, setup.paw(f)); w = .17; sc.render.use_border = sc.render.use_crop_to_border = True
    sc.render.border_min_x, sc.render.border_max_x, sc.render.border_min_y, sc.render.border_max_y = c.x - w, c.x + w, c.y - .10, c.y + .24
def shot(name, f):
    t = time.time(); sc.frame_set(f); dent(f); gaps(f); sc.render.filepath = f"{out}/{name}{tag}.png"; ev("DRY") or bpy.ops.render.render(write_still=True); print(f"{name}: {time.time() - t:.1f} s")
if "film" in ev("VIEWS", "film,close"):
    for f in frames:
        if ev("BORDER"): crop(f)
        shot(f"paw_{f:04d}", f)
    sc.render.use_border = False
if "close" in ev("VIEWS", "film,close"):                                              # test camera, only for looking at the fur
    f = int(ev("CLOSE", 100)); c2 = bpy.data.objects.new("close", bpy.data.cameras.new("close")); sc.collection.objects.link(c2); P = setup.paw(f); c2.data.lens, c2.data.clip_start = 70, .005
    d = (setup.CAM - P).normalized(); c2.location = P + d * .20 + Vector((.05, 0, .012)); c2.rotation_mode = "QUATERNION"; c2.rotation_quaternion = (P + Vector((-.004, .018, .010)) - c2.location).to_track_quat("-Z", "Y"); sc.camera = c2; sc.cycles.samples = int(ev("SAMPLES", 56)); shot("paw_close", f)

if "under" in ev("VIEWS", ""):                                                        # test camera from below and in front, to look at the pads
    con_hide = [o for o in con.objects]
    for o in con_hide: o.hide_render = True
    c3 = bpy.data.objects.new("under", bpy.data.cameras.new("under")); sc.collection.objects.link(c3); c3.data.lens, c3.data.clip_start = 60, .005; c3.rotation_mode = "QUATERNION"; sc.camera = c3
    sc.render.resolution_x = sc.render.resolution_y = 700; sc.cycles.samples = 40; sc.render.use_motion_blur = False
    l2 = bpy.data.objects.new("l2", bpy.data.lights.new("l2", "POINT")); sc.collection.objects.link(l2); l2.data.energy, l2.data.shadow_soft_size = .25, .02
    for f in [int(x) for x in ev("UNDER", "134,150").split(",")]:
        P = setup.paw(f); h = motion.heading(f); c3.location = P + h * .13 + Vector((0, 0, -.12)); c3.rotation_quaternion = (P + h * .008 - c3.location).to_track_quat("-Z", "Y"); l2.location = c3.location + Vector((.06, 0, .03)); shot(f"under_{f:04d}", f)
