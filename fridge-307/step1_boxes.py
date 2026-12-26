"""Grey boxes: every part as a block, collision checks over the whole film, five test frames at 50 %."""
import sys, os, math; sys.path.insert(0, os.getcwd())
import bpy, bmesh, setup, motion, layout as L
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
from bpy_extras.object_utils import world_to_camera_view

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
def mat(n, v, em=0):
    m = bpy.data.materials.new(n); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*v, 1); b.inputs["Roughness"].default_value = 0.7
    if em: b.inputs["Emission Color"].default_value = (*v, 1); b.inputs["Emission Strength"].default_value = em
    return m
M = {"grey": mat("g", (.45,) * 3), "white": mat("w", (.7,) * 3), "dark": mat("d", (.12,) * 3), "paw": mat("p", (.32, .30, .28)), "ham": mat("h", (.75, .35, .33)),
     "eye": mat("e", (.6, .9, .4), 4), "clock": mat("c", (.1, 1, .3), 5)}
def add(n, bm, m):
    me = bpy.data.meshes.new(n); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new(n, me); sc.collection.objects.link(o); me.materials.append(M[m]); return o
def box(n, b, m="grey"):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts: v.co = Vector((b[0] + (v.co.x + .5) * (b[1] - b[0]), b[2] + (v.co.y + .5) * (b[3] - b[2]), b[4] + (v.co.z + .5) * (b[5] - b[4])))
    return add(n, bm, m)
def cyl(n, c, r, z0, z1, m="grey", r2=None):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=40, radius1=r, radius2=r2 or r, depth=z1 - z0)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(c[0], c[1], (z0 + z1) / 2)); return add(n, bm, m)
def seg(n, r1, r2, length, m="paw"):
    """tapered block along +Y from the origin"""
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=20, radius1=r1, radius2=r2, depth=length)
    bmesh.ops.transform(bm, verts=bm.verts, matrix=Matrix.Rotation(-math.pi / 2, 4, "X") @ Matrix.Translation((0, 0, length / 2))); return add(n, bm, m)

x0, x1, y0, y1, z0, z1 = L.IN; w = L.WALL
static = {"wall_L": box("wall_L", (x0 - w, x0, y0, y1, z0, z1), "white"), "wall_R": box("wall_R", (x1, x1 + w - .0085, y0, y1, z0, z1), "white"),
          "ceiling": box("ceiling", (x0 - w, x1 + w, y0, y1, z1 + .0002, z1 + w), "white"), "base": box("base", (x0 - w, x1 + w, y0, y1, z0 - w, z0 - .0002), "white"),
          "back": box("back", (x0 - w, x1 + w, -w, -.0002, z0 - w, z1 + w), "white"),
          "shelf": box("shelf", L.SHELF), "trim": box("trim", L.TRIM, "white"), "plate": None,
          "jar": cyl("jar", L.JAR_C, L.JAR_R, .0002, L.JAR_H), "eggs": box("eggs", L.EGGS), "milk": box("milk", L.MILK, "white"), "lampbox": box("lampbox", L.LAMP_BOX, "white"),
          "pot": cyl("pot", L.POT_C, L.POT_R, *L.POT_Z), 
          "floor": box("floor", (-2.4, 2.4, .7, 3, -.52, L.FLOOR), "dark"), "kwall": box("kwall", (-2.4, 2.4, 3.0002, 3.1, -.5, 2), "dark"),
          "range": box("range", (-1.55, -.79, 2.915, 2.9998, -.4998, .58), "dark")}
bm = bmesh.new(); rs = [.001, .02, .045, .055, .065, .0749]; N = 48     # plate: one closed lathe
ring = lambda r, z: [bm.verts.new((L.PLATE_C[0] + r * math.cos(2 * math.pi * i / N), L.PLATE_C[1] + r * math.sin(2 * math.pi * i / N), z)) for i in range(N)]
top = [ring(r, L.plate_z(L.PLATE_C[0] + r, L.PLATE_C[1])) for r in rs]; bot = [ring(r, max(.0002, L.plate_z(L.PLATE_C[0] + r, L.PLATE_C[1]) - .0022)) for r in rs]
loop = top + bot[::-1]
for p, q in zip(loop, loop[1:]):
    for i in range(N): bm.faces.new((p[i], p[(i + 1) % N], q[(i + 1) % N], q[i]))
bm.faces.new(top[0]); bm.faces.new(bot[0]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); static["plate"] = add("plate", bm, "white")
clock = box("clock", (L.CLOCK_C[0] - L.CLOCK_W / 2, L.CLOCK_C[0] + L.CLOCK_W / 2, 2.899, 2.9, L.CLOCK_C[2] - L.CLOCK_H / 2, L.CLOCK_C[2] + L.CLOCK_H / 2), "clock")
pivot = bpy.data.objects.new("door_pivot", None); sc.collection.objects.link(pivot); pivot.location = setup.HINGE
D = L.DOOR
door = {"door": box("door", D, "white"), "seal": box("seal", (D[0] + .01, D[1] - .012, .5003, D[2] - .0002, D[4] + .012, D[5] - .012), "grey")}
for i, b in enumerate(L.BINS):
    door[f"bin{i}"] = box(f"bin{i}", b[:3] + (.4998, b[4], b[4] + .055), "white")
    for k, (bx, br, bh) in enumerate([(-.16, .029, .15), (-.07, .033, .11), (.05, .026, .17), (.14, .032, .13)]):
        if i: bh = min(bh, .14)
        door[f"bottle{i}{k}"] = cyl(f"bottle{i}{k}", (bx, (b[2] + .4998) / 2), br, b[4] + .0552, b[4] + .055 + bh)
for o in door.values():
    for v in o.data.vertices: v.co -= setup.HINGE
    o.parent = pivot
# paw and leg as blocks
paw = {"palm": box("palm", (-.0205, .0205, -.012, .010, motion.SOLE, .013), "paw")}
for n, (a, b) in motion.TOES.items():
    paw["toe_" + n] = box("toe_" + n, (b.x - .0060, b.x + .0060, .0105, b.y + .006, motion.SOLE, .008), "paw")
leg = {"meta": seg("meta", .0155, .0105, .036), "forearm": seg("forearm", .025, .0175, motion.FOREARM), "humerus": seg("humerus", .036, .026, motion.HUMERUS)}
head = {"head": cyl("head", (0, 0), .058, -.05, .05, "dark"), "eyeL": box("eyeL", (-.028, -.014, -.064, -.0585, 0, .012), "eye"), "eyeR": box("eyeR", (.014, .028, -.064, -.0585, 0, .012), "eye")}
# ham: a sheet that lies on whatever is under it and hangs once it is off the shelf
HN = 26
bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=HN, y_segments=HN, size=L.HAM_R * .89); HR = [v.co.copy() for v in bm.verts]
ham = add("ham", bm, "ham"); 
def ham_verts(f):
    c = Vector((*L.HAM_C, L.PLATE_IN + .0009)) + setup.ham(f); out = []
    t = min(1, max(0, (c.y - .452) / .06)); t = t * t * (3 - 2 * t)         # 0 on the shelf, 1 hanging from the claws
    for v in HR:
        x, y = c.x + v.x, c.y + v.y; g = L.ground(x, y)
        z = c.z if g is None else max(c.z, g + .0009)
        if y > .464: z -= (y - max(.464, c.y - .02)) ** 2 * 9 if y > c.y - .02 else 0
        s = v.y + .02                                     # distance behind the hook
        hang = Vector((c.x + v.x * .55, c.y - .02 + .25 * abs(s), c.z - abs(s) * .97))
        p = Vector((x, y, z)).lerp(hang, t); g = L.ground(p.x, p.y)
        if g is not None and p.z < g + .0009: p.z = g + .0009
        elif g is None and p.y < .4635: p.y = .4635
        out.append(p)
    return out

def place(f):
    pivot.rotation_euler = (0, 0, -math.radians(setup.door(f)))
    p = motion.pose(f)
    for o in paw.values(): o.matrix_world = p["paw"]
    for n in motion.TOES: paw["toe_" + n].matrix_world = p["paw"] @ p["toes"][n]
    leg["forearm"].matrix_world, leg["humerus"].matrix_world = p["forearm"], p["humerus"]
    leg["meta"].matrix_world = motion._frame(p["wrist"], p["paw"].translation + p["paw"].to_3x3() @ Vector((0, 0, .004)) - p["wrist"], Vector((0, 0, 1)))
    h = motion.head(f)
    for o in head.values(): o.matrix_world = Matrix.Translation(h) @ Matrix.Rotation(math.atan2(-.055 - h.x, h.y - .265), 4, "Z")
    for v, c in zip(ham.data.vertices, ham_verts(f)): v.co = c
    ham.data.update()
    bpy.context.view_layer.update()

press = {}
def soften(f):
    """Pads give way to what they stand on. Returns nothing, records the depth: this is the number to watch."""
    for n, o in paw.items():
        mi = o.matrix_world.inverted()
        for v, r in zip(o.data.vertices, REST[n]):
            v.co = r; w = o.matrix_world @ r; g = L.ground(w.x, w.y)
            if g is not None and w.z < g + .0009:
                press[n] = max(press.get(n, (0, 0)), ((g + .0009 - w.z) * 1000, f)); w.z = g + .0009; v.co = mi @ w
        o.data.update()
for o in paw.values():
    bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=9, use_grid_fill=True); bm.to_mesh(o.data); bm.free()
REST = {n: [v.co.copy() for v in o.data.vertices] for n, o in paw.items()}

def tree(o):
    mw = o.matrix_world; me = o.data
    return BVHTree.FromPolygons([mw @ v.co for v in me.vertices], [list(p.vertices) for p in me.polygons])
def inside(o, box_o):
    """a vertex of o inside the convex object box_o"""
    mi = box_o.matrix_world.inverted(); fs = [(p.normal.copy(), p.center.copy()) for p in box_o.data.polygons]
    return any(all((mi @ (o.matrix_world @ v.co) - c).dot(n) < -1e-5 for n, c in fs) for v in o.data.vertices)

def aabb(o):
    w = [o.matrix_world @ v.co for v in o.data.vertices]
    return [min(c[i] for c in w) for i in range(3)], [max(c[i] for c in w) for i in range(3)]
def near(p, q): return all(p[0][i] <= q[1][i] and q[0][i] <= p[1][i] for i in range(3))

def check(step=1):
    """Every moving part against every other part. Boxes first, exact triangles only where the boxes meet."""
    log = {}; place(1); hit = lambda a, b, f: log.setdefault((a, b), []).append(f)
    sb = {n: aabb(o) for n, o in static.items()}; st = {n: tree(o) for n, o in static.items()}; ns = list(static)
    for i, a in enumerate(ns):
        for b in ns[i + 1:]:
            if near(sb[a], sb[b]) and (st[a].overlap(st[b]) or inside(static[a], static[b]) or inside(static[b], static[a])): hit(a, b, 0)
    low = {"shelf": (9, 0), "jar": (9, 0)}
    cat = {**paw, **leg, **head}; f = 1.0; last = None
    while f <= setup.FRAMES:
        key = (setup.door(f), tuple(setup.paw(f)), tuple(motion.head(f)), 92 <= f <= 108 and f)
        if key == last: f += step; continue                      # nothing has moved since the last frame
        last = key
        place(f); soften(f); db = {n: aabb(o) for n, o in door.items()}; cb = {n: aabb(o) for n, o in cat.items()}; hb = aabb(ham); T = {}
        def tr(n, o):
            if n not in T: T[n] = tree(o)
            return T[n]
        def test(a, oa, ba, b, ob, bb, tb=None, solid=True):
            if near(ba, bb) and (tr(a, oa).overlap(tb or tr(b, ob)) or (solid and inside(oa, ob))): hit(a, b, f)
        for b in ns:
            for a, o in door.items(): test(a, o, db[a], b, static[b], sb[b], st[b])
            for a, o in cat.items(): test(a, o, cb[a], b, static[b], sb[b], st[b], b != "plate")
            test("ham", ham, hb, b, static[b], sb[b], st[b], b != "plate")
        for b, ob in door.items():
            for a, o in cat.items(): test(a, o, cb[a], b, ob, db[b])
            test("ham", ham, hb, b, ob, db[b])
        for a in head:
            for b in list(paw) + ["forearm"]: test(a, head[a], cb[a], b, cat[b], cb[b])
        for o in list(paw.values()) + [leg["meta"], leg["forearm"]]:
            for v in o.data.vertices:
                c = o.matrix_world @ v.co
                if c.y < .46: low["shelf"] = min(low["shelf"], (c.z, f))
                if c.z < L.JAR_H: low["jar"] = min(low["jar"], (math.hypot(c.x - L.JAR_C[0], c.y - L.JAR_C[1]) - L.JAR_R, f))
        f += step
    return log, low

log, low = check(float(os.environ.get("STEP", 1)))
lines = []
for (a, b), fs in sorted(log.items()): lines.append(f"OVERLAP {a} x {b}: {len(fs)} frames, {fs[0]:g}..{fs[-1]:g}")
lines.append(f"paw lowest point above the shelf top: {low['shelf'][0]*1000:.2f} mm at frame {low['shelf'][1]:g}")
for n, (d, f) in press.items(): lines.append(f"{n}: pressed flat by at most {d:.1f} mm, frame {f:g}")
lines.append(f"paw smallest gap to the jar: {low['jar'][0]*1000:.2f} mm at frame {low['jar'][1]:g}")
cam = setup.apply()
def px(v): c = world_to_camera_view(sc, cam, Vector(v)); return c.x * 1080, (1 - c.y) * 1350
for f in (60, 100, 126, 170, 200):
    place(f); xs = [px(head["head"].matrix_world @ v.co) for v in head["head"].data.vertices]; cx = [px(v.co) for v in clock.data.vertices]
    lines.append(f"frame {f}: head x {min(x for x,_ in xs):.0f}..{max(x for x,_ in xs):.0f} y {min(y for _,y in xs):.0f}..{max(y for _,y in xs):.0f}, clock x {min(x for x,_ in cx):.0f}..{max(x for x,_ in cx):.0f} y {min(y for _,y in cx):.0f}..{max(y for _,y in cx):.0f}")
print("\n".join(lines)); open("out/tests/boxes_check.txt", "w").write("\n".join(lines) + "\n")
if os.environ.get("NORENDER"): sys.exit(0)
static["ceiling"].hide_render = False
l = bpy.data.objects.new("lamp", bpy.data.lights.new("lamp", "POINT")); sc.collection.objects.link(l); l.location = (0, .2, .28); l.data.energy = 3; l.data.shadow_soft_size = .02
sc.world = bpy.data.worlds.new("w"); sc.world.use_nodes = True; sc.world.node_tree.nodes["Background"].inputs[0].default_value = (.05, .06, .08, 1)
static["lampbox"].hide_render = True
sc.render.resolution_percentage = 50; sc.cycles.samples = 32
sc.render.use_motion_blur = False
for f in (20, 100, 126, 170, 190):
    place(f); soften(f); sc.render.filepath = os.path.join(setup.ROOT, f"out/tests/box_{f:04d}.png"); bpy.ops.render.render(write_still=True)
