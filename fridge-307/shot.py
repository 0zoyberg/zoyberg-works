"""Step 1: head and paw alone in grey, large, three views each, with sizes in numbers.  WHAT=head|paw|both"""
import sys, os, math, time; sys.path.insert(0, os.getcwd()); import bpy, numpy as np; from mathutils import Vector, Matrix
import setup, headshape as hs, inspect; ev = os.environ.get; what = ev("WHAT", "both"); bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
def mat(n, c, r=.75, s=None):
    m = bpy.data.materials.new(n); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (*((c,) * 3 if isinstance(c, float) else c), 1); b.inputs["Roughness"].default_value = r; return m
def add(n, p, q, m): me = bpy.data.meshes.new(n); me.from_pydata(p.tolist(), [], q.tolist()); me.shade_smooth(); me.materials.append(m); o = bpy.data.objects.new(n, me); sc.collection.objects.link(o); return o
grey = mat("grey", .50); r = sc.render; r.engine = "BLENDER_EEVEE"; r.resolution_x = r.resolution_y = 720; sc.eevee.taa_render_samples = 32; sc.view_settings.view_transform = "AgX"; w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .35
cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); sc.collection.objects.link(cam); sc.camera = cam; cam.rotation_mode = "QUATERNION"; cam.data.clip_start = .01; key = bpy.data.objects.new("k", bpy.data.lights.new("k", "AREA")); sc.collection.objects.link(key); key.data.size = .25; key.rotation_mode = "QUATERNION"
def view(name, loc, to, lens, light, e):
    for o, l in ((cam, Vector(loc)), (key, Vector(light))): o.location = l; o.rotation_quaternion = (Vector(to) - l).to_track_quat("-Z", "Y")
    cam.data.lens = lens; key.data.energy = e; r.filepath = os.path.join(setup.ROOT, "out/tests/shape", name + ".png"); bpy.ops.render.render(write_still=True)
if what in ("head", "both"):
    t = time.time(); h = float(ev("H", .0008)); p, q = hs.cached("headL", hs.head_d, (-.066, -.074, -.082), (.066, .092, .096), h, open("headshape.py").read()); pn, qn = hs.cached("noseL", hs.nose_d, (-.012, -.066, -.024), (.012, -.044, -.002), .0003, inspect.getsource(hs.nose_d) + str(hs.NOSE)); print(f"head {len(p)} points {time.time() - t:.1f} s")
    H = add("head", p, q, grey); Nn = add("nose", pn, qn, mat("nose", .25)); em = mat("eye", .10, .15); pm = mat("pupil", .0, .15)
    for s in (-1, 1):
        for rad, m, cut in ((hs.EYE_R, em, 0), (hs.EYE_R + .0002, pm, 1)):
            bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=32, radius=rad, location=(s * hs.EYE_C[0], hs.EYE_C[1], hs.EYE_C[2])); o = bpy.context.object; o.data.shade_smooth(); o.data.materials.append(m)
            if cut: o.scale = (.42, 1, .60); o.location.y -= .00005
    X = np.abs(p[:, 0]); body = (p[:, 2] < .032) & (p[:, 1] < .045); face = p[:, 1] < .02
    a, s_, n_ = hs.ear_uv(np.stack([X, p[:, 1], p[:, 2]], 1)); ear = (a > .008) & (np.abs(s_) < .024) & (p[:, 2] > .030); tip = p[p[:, 2].argmax()]
    crown = p[(X < .010) & (p[:, 1] < .04), 2].max(); chin = p[(X < .010) & (p[:, 1] < -.025), 2].min(); eb = (a > .004) & (a < .008) & (p[:, 2] > .028)
    mm = lambda v: f"{v * 1000:.1f}"; print("SIZE head width", mm(np.ptp(p[(p[:, 2] < -.004) & (p[:, 2] > -.036) & (p[:, 1] < .03), 0])), "height chin to crown", mm(crown - chin), "| muzzle ahead of the eyes", mm(hs.EYE_C[1] - hs.EYE_R - p[:, 1].min()), "| eye opening", mm(2 * hs.OPEN_W), "x", mm(np.ptp([hs.lid_edges(np.zeros(1))[0][0], hs.lid_edges(np.zeros(1))[1][0]])), "between inner corners", mm(2 * (hs.EYE_C[0] - hs.OPEN_W * hs.EX[0] + .0)),
        "| ear", mm(hs.EAR_LEN), "long, base", mm(np.ptp(s_[ear & (a < .012)])), "tip height over the crown", mm(tip[2] - crown), "ear tips apart", mm(2 * abs(tip[0])), "| nose", mm(np.ptp(pn[:, 0])), "x", mm(np.ptp(pn[:, 2])))
    for n, loc in (("head_front", (0, -.62, .03)), ("head_quarter", (.42, -.46, .06)), ("head_side", (.62, -.02, .02))): view(n, loc, (0, -.002, .014), 110, (.22, -.45, .35), 3.2)
    for o in list(sc.collection.objects):
        if o.type == "MESH": bpy.data.objects.remove(o)
if what in ("paw", "both"):
    import leg
    p, q = leg.grow(); add("leg", p, q, grey); y = p[:, 1]; s = (p - leg.W) @ leg.AX; paw_ = (y > -.004); mm = lambda v: f"{v * 1000:.1f}"
    def width(a, b): k = (s > a) & (s < b); return np.ptp(p[k, 0])
    print("SIZE paw width", mm(np.ptp(p[paw_, 0])), "length", mm(y.max() + .022), "height", mm(np.ptp(p[(y > .0) & (y < .006), 2])), "| leg width at wrist", mm(width(-.002, .002)), "2 cm up", mm(width(.018, .022)), "6 cm", mm(width(.058, .062)), "elbow", mm(width(.160, .164)), "| narrowest", mm(min(width(a, a + .003) for a in np.arange(-.012, .06, .003))), "at", int(1000 * min(np.arange(-.012, .06, .003), key=lambda a: width(a, a + .003))))
    for n, loc in (("paw_front", (.0, .36, .10)), ("paw_quarter", (-.24, .27, .10)), ("paw_side", (.38, .02, .03))): view(n, loc, (0, -.020, .008), 120, (-.15, .25, .35), 1.1)
