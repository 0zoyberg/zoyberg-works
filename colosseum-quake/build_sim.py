# Build the physics scene from colosseum_intact.blend.
#   blender -b -P build_sim.py
# Outer wall: each arcade bay-storey -> 4 blocks (pierL, pierR, arch, band); attic bay -> 2 blocks.
# Ring 2: one block per bay-storey. Corridor vaults between them (slab_o): one block each.
# Everything is joined by breakable FIXED constraints (strength set per run in sim.py).
# The ground is two kinematic plates (north / south of the major axis); a kinematic "core" (ring 3 +
# cavea, one box per bay) rides on the plates.
# Writes sim_base.blend (full scene, for rendering) and sim_lean.blend (physics objects only, for the sweep).
import bpy, math, os, sys, time, json
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import geom as G

T0 = time.time()
bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "colosseum_intact.blend"))
scene = bpy.context.scene
M_STONE = bpy.data.materials["stone_travertine"]
M_STONE_D = bpy.data.materials["stone_dark"]
DENS = 2400.0
T = G.T_OUT
W = G.WREF
W2 = W / 2

SIM = bpy.data.collections.new("SIM_blocks")
scene.collection.children.link(SIM)
AUX = bpy.data.collections.new("SIM_aux")          # plates, core, constraint empties: never rendered
scene.collection.children.link(AUX)
AUX.hide_render = True


# ------------------------------------------------------------------ meshes
def finish(name, verts, faces, mat):
    xs, ys, zs = zip(*verts)
    c = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, (min(zs) + max(zs)) / 2)
    me = bpy.data.meshes.new(name)
    me.from_pydata([(x - c[0], y - c[1], z - c[2]) for x, y, z in verts], [], faces)
    me.materials.append(mat)
    me.update()
    return me, c


def boxes(name, bxs, mat=M_STONE):
    """Boxes (x0,x1,y0,y1,z0,z1) -> mesh centred on its bounding box, centre offset, volume."""
    verts, faces, vol = [], [], 0.0
    for x0, x1, y0, y1, z0, z1 in bxs:
        b = len(verts)
        verts += [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
        faces += [(b + 0, b + 1, b + 3, b + 2), (b + 4, b + 6, b + 7, b + 5), (b + 0, b + 4, b + 5, b + 1),
                  (b + 2, b + 3, b + 7, b + 6), (b + 0, b + 2, b + 6, b + 4), (b + 1, b + 5, b + 7, b + 3)]
        vol += (x1 - x0) * (y1 - y0) * (z1 - z0)
    me, c = finish(name, verts, faces, mat)
    return me, c, vol


def extrude_xz(name, outline, y0, y1, mat=M_STONE):
    n = len(outline)
    verts = [(x, y0, z) for x, z in outline] + [(x, y1, z) for x, z in outline]
    faces = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
    faces += [(k, n + k, n + (k + 1) % n, (k + 1) % n) for k in range(n)]
    area = abs(sum(outline[k][0] * outline[(k + 1) % n][1] - outline[(k + 1) % n][0] * outline[k][1] for k in range(n))) / 2
    me, c = finish(name, verts, faces, mat)
    return me, c, area * (y1 - y0)


def arch_outline(w, h, open_w, spring, nseg=8):
    r = open_w / 2
    pts = [(-w / 2, 0.0), (-r, 0.0), (-r, spring)]
    pts += [(r * math.cos(math.pi * (1 - k / nseg)), spring + r * math.sin(math.pi * (1 - k / nseg))) for k in range(1, nseg)]
    pts += [(r, spring), (r, 0.0), (w / 2, 0.0), (w / 2, h), (-w / 2, h)]
    return pts


PIECE = {}      # name -> (mesh, centre offset in module coords, volume, contact info)
ARCH_TOP = {}
for lv, (ow, sp) in G.SPEC.items():
    h, r = G.Z[lv] - G.Z[lv - 1], ow / 2
    top = sp + r + 0.7
    ARCH_TOP[lv] = top
    PIECE[("pierL", lv)] = boxes(f"q_pierL_{lv}", [(-W2, -r, 0, T, 0, sp)])
    PIECE[("pierR", lv)] = boxes(f"q_pierR_{lv}", [(r, W2, 0, T, 0, sp)])
    ol = [(-W2, sp), (-r, sp)] + [(r * math.cos(math.pi * (1 - k / 8)), sp + r * math.sin(math.pi * (1 - k / 8))) for k in range(1, 8)]
    ol += [(r, sp), (W2, sp), (W2, top), (-W2, top)]
    PIECE[("arch", lv)] = extrude_xz(f"q_arch_{lv}", ol, 0.0, T)
    PIECE[("band", lv)] = boxes(f"q_band_{lv}", [(-W2, W2, 0, T, top, h)])
    PIECE[("r2", lv)] = extrude_xz(f"q_r2_{lv}", arch_outline(W, h, ow, sp), 0.0, T) if lv < 3 else None
H4 = G.Z[4] - G.Z[3]
ATT_SPLIT = 7.2
PIECE[("atticLow", 0)] = boxes("q_atticLow_plain", [(-W2, W2, 0, 2.0, 0, ATT_SPLIT)])
PIECE[("atticLow", 1)] = boxes("q_atticLow_win", [(-W2, -0.9, 0, 2.0, 0, ATT_SPLIT), (0.9, W2, 0, 2.0, 0, ATT_SPLIT),
                                                   (-0.9, 0.9, 0, 2.0, 0, 5.0)])
PIECE[("atticUp", 0)] = boxes("q_atticUp", [(-W2, W2, 0, 2.0, ATT_SPLIT, H4)])
PIECE[("r2", 3)] = boxes("q_r2_3", [(-W2, -0.8, 0, T, 0, G.BAND_H), (0.8, W2, 0, T, 0, G.BAND_H),
                                    (-0.8, 0.8, 0, T, 0, 2.4), (-0.8, 0.8, 0, T, 4.0, G.BAND_H)])
# corridor vault (profile in (y, z), extruded along x), same shape as build.py's "corridor_vault"
vault = [(0.0, 0.0), (1.0, 0.0), (1.0, -2.4)]
vault += [(0.5 + 0.5 * math.cos(math.pi * k / 8), -2.4 + 1.8 * math.sin(math.pi * k / 8)) for k in range(1, 8)]
vault.append((0.0, -2.4))
nv = len(vault)
vv = [(-W2, y, z) for y, z in vault] + [(W2, y, z) for y, z in vault]
vf = [tuple(range(nv)), tuple(range(2 * nv - 1, nv - 1, -1))] + [(k, nv + k, nv + (k + 1) % nv, (k + 1) % nv) for k in range(nv)]
varea = abs(sum(vault[k][0] * vault[(k + 1) % nv][1] - vault[(k + 1) % nv][0] * vault[k][1] for k in range(nv))) / 2
_me, _c = finish("q_slab", vv, vf, M_STONE_D)
PIECE[("slab", 0)] = (_me, _c, varea * W)

# ------------------------------------------------------------------ blocks
BLK = {}        # (ring, kind, bay, lv) -> object


def place(ring, kind, i, lv, piece, d, z0, ysc=1.0, depth=T):
    """Block width = chord at the block's INNER face (x 0.995): neighbouring boxes on the ellipse then
    touch at the inner edge and leave a thin wedge gap outside instead of overlapping (overlap explodes)."""
    me, c, vol = piece
    cen, rz, ln = G.bay_xf(i, d)
    sx = G.bay_xf(i, d + depth)[2] / W * 0.995
    tx, ty = math.cos(rz), math.sin(rz)
    lx, ly = c[0] * sx, c[1] * ysc
    ob = bpy.data.objects.new(f"q_{ring}_{kind}_L{lv}_b{i:02d}", me)
    ob.location = (cen[0] + tx * lx - ty * ly, cen[1] + ty * lx + tx * ly, z0 + c[2])
    ob.rotation_euler = (0.0, 0.0, rz)
    ob.scale = (sx, ysc, 1.0)
    SIM.objects.link(ob)
    ob["stage"] = {1: 6, 2: 7, 3: 8, 4: 9}[lv] if ring == "outer" else 4
    ob["q_ring"], ob["q_kind"], ob["q_bay"], ob["q_lv"] = ring, kind, i, lv
    ob["q_mass"] = vol * sx * ysc * DENS
    BLK[(ring, kind, i, lv)] = ob
    return ob


SLAB_W = G.D_R2 - T
for i in range(G.NB):
    for lv in (1, 2, 3):
        for kind in ("pierL", "pierR", "arch", "band"):
            place("outer", kind, i, lv, PIECE[(kind, lv)], 0.0, G.Z[lv - 1])
        place("ring2", "r2", i, lv, PIECE[("r2", lv)], G.D_R2, G.Z[lv - 1])
    place("outer", "atticLow", i, 4, PIECE[("atticLow", 1 if i % 2 == 0 else 0)], 0.0, G.Z[3])
    place("outer", "atticUp", i, 4, PIECE[("atticUp", 0)], 0.0, G.Z[3])
    for lv in (1, 2):
        place("slab", "slab", i, lv, PIECE[("slab", 0)], T, G.Z[lv], ysc=SLAB_W, depth=SLAB_W)

# originals replaced by the blocks
n_del = 0
for ob in list(scene.objects):
    nm = ob.name
    if nm.startswith(("outer_L", "ring2_L", "slab_o_L")):
        bpy.data.objects.remove(ob, do_unlink=True)
        n_del += 1

# ------------------------------------------------------ plates and core
def simple_box(name, size, loc):
    me, c, _ = boxes(name, [(-size[0] / 2, size[0] / 2, -size[1] / 2, size[1] / 2, -size[2] / 2, size[2] / 2)])
    ob = bpy.data.objects.new(name, me)
    ob.location = loc
    AUX.objects.link(ob)
    ob.hide_render = True
    return ob


PLATE = {"N": simple_box("q_plate_N", (340.0, 170.0, 4.0), (0.0, 85.0, -2.0)),
         "S": simple_box("q_plate_S", (340.0, 170.0, 4.0), (0.0, -85.0, -2.0))}


def side_of(y):
    return "N" if y >= 0.0 else "S"


CORE = {}
for i in range(G.NB):
    cen, rz, ln = G.bay_xf(i, G.D_R3 + 2.0)
    ob = simple_box(f"q_core_b{i:02d}", (ln * 1.01, 4.0, 30.0), (cen[0], cen[1], 15.0))
    ob.rotation_euler = (0.0, 0.0, rz)
    ob["q_bay"] = i
    CORE[i] = ob

bpy.context.view_layer.update()
for i, ob in CORE.items():
    p = PLATE[side_of(ob.location.y)]
    ob.parent = p
    ob.matrix_parent_inverse = p.matrix_world.inverted()

# ------------------------------------------------------------ rigid bodies
bpy.ops.rigidbody.world_add()
rbw = scene.rigidbody_world
rbw.collection = bpy.data.collections.new("RBW_objects")
rbw.constraints = bpy.data.collections.new("RBW_constraints")
blocks = list(BLK.values())
passive = list(PLATE.values()) + list(CORE.values())


def add_bodies(obs, kind):
    """One operator call on the first object, then copy the settings by hand (the operator is slow in bulk)."""
    first = obs[0]
    with bpy.context.temp_override(selected_objects=[first], object=first, active_object=first):
        bpy.ops.rigidbody.objects_add(type=kind)
    t = time.time()
    for k in range(1, len(obs), 200):
        chunk = obs[k:k + 200]
        with bpy.context.temp_override(selected_objects=chunk, object=chunk[0], active_object=chunk[0]):
            bpy.ops.rigidbody.objects_add(type=kind)
        print(f"  bodies {kind} {k + len(chunk)}/{len(obs)} {time.time() - t:.1f}s", flush=True)


add_bodies(blocks, 'ACTIVE')
add_bodies(passive, 'PASSIVE')
print(f"bodies done {time.time() - T0:.1f}s", flush=True)
for ob in blocks:
    rb = ob.rigid_body
    rb.collision_shape = 'BOX'
    rb.mass = ob["q_mass"]
    rb.friction, rb.restitution = 0.7, 0.0
    rb.use_deactivation = False
    rb.linear_damping, rb.angular_damping = 0.04, 0.1
for ob in passive:
    rb = ob.rigid_body
    rb.collision_shape = 'BOX'
    rb.kinematic = True
    rb.friction, rb.restitution = 0.7, 0.0

# ------------------------------------------------------------- constraints
NCON = [0]


def weight_above(ring, i, lv_from, extra=()):
    """Static load (kg) carried through a horizontal joint: every block of bay i above it."""
    m = 0.0
    for (rg, kind, bi, lv), ob in BLK.items():
        if rg == ring and bi == i and lv >= lv_from:
            m += ob["q_mass"]
    return m


TEMPLATE = [None]


def link(a, b, cls, area, load_kg=0.0):
    if TEMPLATE[0] is None:
        e = bpy.data.objects.new("qc_00000", None)
        e.empty_display_size = 0.3
        AUX.objects.link(e)
        with bpy.context.temp_override(object=e, active_object=e, selected_objects=[e]):
            bpy.ops.rigidbody.constraint_add(type='FIXED')
        TEMPLATE[0] = e
    else:
        e = TEMPLATE[0].copy()
        e.name = f"qc_{NCON[0]:05d}"
        AUX.objects.link(e)
        if e.name not in rbw.constraints.objects:
            rbw.constraints.objects.link(e)
    e.location = (Vector(a.location) + Vector(b.location)) / 2
    c = e.rigid_body_constraint
    c.object1, c.object2 = a, b
    c.use_breaking = True
    c.breaking_threshold = 1.0e12
    c.disable_collisions = False
    e["q_class"], e["q_area"], e["q_load"] = cls, area, load_kg
    e["q_a"], e["q_b"] = a.name, b.name
    NCON[0] += 1
    if NCON[0] % 500 == 0:
        print(f"  constraints {NCON[0]} {time.time() - T0:.1f}s", flush=True)


O = lambda kind, i, lv: BLK[("outer", kind, i % G.NB, lv)]
R = lambda i, lv: BLK[("ring2", "r2", i % G.NB, lv)]
S = lambda i, lv: BLK[("slab", "slab", i % G.NB, lv)]
MASS = lambda ob: ob["q_mass"]
for i in range(G.NB):
    sx = O("band", i, 1).scale.x
    above = {}                  # mass of the outer wall of bay i above the top of storey lv
    acc = MASS(O("atticLow", i, 4)) + MASS(O("atticUp", i, 4))
    above[3] = acc
    for lv in (3, 2, 1):
        acc += sum(MASS(O(k, i, lv)) for k in ("pierL", "pierR", "arch", "band"))
        above[lv - 1] = acc
    for lv in (1, 2, 3):
        ow, sp = G.SPEC[lv]
        pier_w = (W - ow) / 2 * sx
        h = G.Z[lv] - G.Z[lv - 1]
        on_arch = above[lv] + MASS(O("band", i, lv))                 # load on the arch block's top
        on_pier = (on_arch + MASS(O("arch", i, lv))) / 2
        link(O("pierL", i, lv), O("arch", i, lv), "joint", pier_w * T, on_pier)
        link(O("pierR", i, lv), O("arch", i, lv), "joint", pier_w * T, on_pier)
        link(O("arch", i, lv), O("band", i, lv), "joint", W * sx * T, on_arch)
        # neighbours (vertical faces, no static precompression)
        link(O("pierR", i, lv), O("pierL", i + 1, lv), "joint", T * sp)
        link(O("arch", i, lv), O("arch", i + 1, lv), "joint", T * (ARCH_TOP[lv] - sp))
        link(O("band", i, lv), O("band", i + 1, lv), "joint", T * (h - ARCH_TOP[lv]))
        if lv < 3:
            ow2 = G.SPEC[lv + 1][0]
            pw2 = (W - ow2) / 2 * sx
            link(O("band", i, lv), O("pierL", i, lv + 1), "joint", pw2 * T, above[lv] / 2)
            link(O("band", i, lv), O("pierR", i, lv + 1), "joint", pw2 * T, above[lv] / 2)
    link(O("band", i, 3), O("atticLow", i, 4), "joint", W * sx * 2.0, above[3])
    link(O("atticLow", i, 4), O("atticUp", i, 4), "joint", W * sx * 2.0, MASS(O("atticUp", i, 4)))
    link(O("atticLow", i, 4), O("atticLow", i + 1, 4), "joint", 2.0 * ATT_SPLIT)
    link(O("atticUp", i, 4), O("atticUp", i + 1, 4), "joint", 2.0 * (H4 - ATT_SPLIT))
    # foundation
    base_load = above[0] / 2
    for k in ("pierL", "pierR"):
        ob = O(k, i, 1)
        link(PLATE[side_of(ob.location.y)], ob, "base", (W - G.SPEC[1][0]) / 2 * sx * T, base_load)
    # ring 2
    r_above = {3: 0.0, 2: MASS(R(i, 3)), 1: MASS(R(i, 3)) + MASS(R(i, 2)), 0: MASS(R(i, 3)) + MASS(R(i, 2)) + MASS(R(i, 1))}
    link(PLATE[side_of(R(i, 1).location.y)], R(i, 1), "base", 2 * 1.3 * T, r_above[0])
    link(R(i, 1), R(i, 2), "joint", 2 * 1.3 * T, r_above[1])
    link(R(i, 2), R(i, 3), "joint", 2 * 1.3 * T, r_above[2])
    for lv in (1, 2, 3):
        hh = G.R2_TOP[lv] - G.R2_TOP[lv - 1]
        link(R(i, lv), R(i + 1, lv), "joint", T * hh * 0.6)
    for lv in (1, 2):
        link(R(i, lv), CORE[i], "core", 10.0)
        # corridor vault: sits on the outer band and on ring 2 of the same storey
        link(S(i, lv), O("band", i, lv), "joint", W * 1.0)
        link(S(i, lv), R(i, lv), "joint", W * 1.0)

# ------------------------------------------------- details follow their block
bpy.context.view_layer.update()
n_par = 0
for ob in list(bpy.data.objects):
    if "q_kind" in ob and ob.get("stage") == 11:
        i, lv, kd = int(ob["q_bay"]), int(ob["q_lv"]), ob["q_kind"]
        if lv < 4:
            par = O("pierL", i, lv) if kd == "pier" else O("band", i, lv)
        else:
            par = O("atticUp", i, 4) if kd == "top" else O("atticLow", i, 4)
        mw = ob.matrix_world.copy()
        ob.parent = par
        ob.matrix_parent_inverse = par.matrix_world.inverted()
        ob.matrix_world = mw
        n_par += 1

rbw.substeps_per_frame = 5
rbw.solver_iterations = 20
scene.render.fps = 60
scene.frame_start, scene.frame_end = 1, 2400
rbw.point_cache.frame_start, rbw.point_cache.frame_end = 1, 2400

total_mass = sum(MASS(o) for o in blocks)
info = {"blocks": len(blocks), "constraints": NCON[0], "passive": len(passive), "deleted_originals": n_del,
        "details_parented": n_par, "mass_t": total_mass / 1000.0,
        "mass_outer_t": sum(MASS(o) for k, o in BLK.items() if k[0] == "outer") / 1000.0,
        "density": DENS}
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "sim_base.blend"))

# lean copy: physics objects only
keep = set(o.name for o in blocks) | set(o.name for o in passive) | set(o.name for o in AUX.objects)
for ob in list(bpy.data.objects):
    if ob.name not in keep:
        bpy.data.objects.remove(ob, do_unlink=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "sim_lean.blend"))
info["lean_objects"] = len(bpy.data.objects)
info["build_s"] = round(time.time() - T0, 1)
with open(os.path.join(HERE, "data", "sim_info.json"), "w") as fh:
    json.dump(info, fh, indent=1)
print("SIMBUILD", json.dumps(info))
