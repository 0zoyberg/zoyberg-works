# Colosseum (ruin) scale model -- procedural build for Blender 5.3, headless:
#   blender -b -P build.py
# FULL PASS (matched to ref_diorama.jpg): stages 01..13, stills, stage grid, turntable, stats.
#   COL_SKIP=turntable,grid  -> skip the slow outputs while iterating
# Scale: 1 unit = 1 m. +Y = north, major axis along X.

import bpy, bmesh, math, os, random, shutil, subprocess, time
import numpy as np
from mathutils import Vector

OUT = os.path.dirname(os.path.abspath(__file__))
T0 = time.time()
SKIP = set(os.environ.get('COL_SKIP', '').split(','))
random.seed(7)

# ----------------------------------------------------------------- dimensions
A, B = 94.5, 78.0             # outer semi-axes (189 x 156 m)
NB = 80                       # bays per ring
Z = [0.0, 10.5, 22.3, 33.9, 48.0]   # storey boundaries of the outer wall
DA = 50.75                    # inward offset of the arena edge (-> ~87.5 x 54.5 m)
T_OUT = 2.4                   # outer wall / ring 2 thickness
D_R2, D_R3 = 7.0, 14.0        # inward offsets of ring 2 and ring 3 front faces
PLINTH_R, PLINTH_Z = 114.0, -0.8   # low round plinth (1.2 x the long semi-axis): one step above the plaza
UPPER_Z, LOWER_Z = -0.8, -6.2      # plaza level around the building / lower foreground level
HYPO_Z = -6.0
ARC_CENTER, ARC_HALF, ARC_STEP = 31, 8, 3   # full-height outer wall: 17 bays (~75 deg, north-west) + 3 stepped bays per end
BAND_H = 6.5                       # ring 2, third level: low band with square windows
R2_TOP = [0.0, 10.5, 22.3, 22.3 + BAND_H]
R4_D, R4_Z0, R4_H = 24.9, 20.5, 7.0   # ring 4: arcade standing behind the upper edge of the middle seating
# cameras: azimuth, elevation (deg), distance, target
V_EXAG = float(os.environ.get('COL_VEXAG', 1.3))   # maquette vertical exaggeration, as in both references (1.0 = true heights)
CAMS = {"hero_34": (-58.0, 37.0, 280.0, (0.0, -2.0, 12.0)),
        "diorama_top": (-90.0, 35.0, 270.0, (0.0, -60.0, 8.0)),
        "stages": (-58.0, 35.0, 400.0, (0.0, -8.0, 6.0)),
        "turntable": (-90.0, 30.0, 410.0, (0.0, -10.0, 6.0))}

# ------------------------------------------------------------ ellipse helpers
_ts = np.linspace(0.0, 2.0 * np.pi, 4001)
_x, _y = A * np.cos(_ts), B * np.sin(_ts)
_cum = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(_x), np.diff(_y)))])
PERIM = float(_cum[-1])
WREF = PERIM / NB             # bay width on the outer face (~6.8 m)


def ell(s):
    """Arc-length fraction s (0..1, CCW from east) -> point, outward normal."""
    t = float(np.interp((s % 1.0) * PERIM, _cum, _ts))
    p = Vector((A * math.cos(t), B * math.sin(t), 0.0))
    n = Vector((B * math.cos(t), A * math.sin(t), 0.0)).normalized()
    return p, n


def pt(s, d, z=0.0):
    p, n = ell(s)
    q = p - n * d
    return Vector((q.x, q.y, z))


def bay_xf(i, d):
    """Bay i (centred on s=i/NB) at inward offset d -> centre, rot z, chord."""
    a, b = pt((i - 0.5) / NB, d), pt((i + 0.5) / NB, d)
    t = b - a
    return (a + b) / 2, math.atan2(t.y, t.x), t.length


def radial_xf(s):
    """Frame at s with local x = tangent, local y = inward."""
    p, n = ell(s)
    return p, math.atan2(n.x, -n.y)


# --------------------------------------------------------------- mesh helpers
def mesh_from(name, verts, faces, mat=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    if mat:
        me.materials.append(mat)
    return me


def boxes_mesh(name, boxes, mat=None):
    verts, faces = [], []
    for (x0, x1, y0, y1, z0, z1) in boxes:
        b = len(verts)
        verts += [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                  (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        faces += [(b, b + 3, b + 2, b + 1), (b + 4, b + 5, b + 6, b + 7),
                  (b, b + 1, b + 5, b + 4), (b + 1, b + 2, b + 6, b + 5),
                  (b + 2, b + 3, b + 7, b + 6), (b + 3, b, b + 4, b + 7)]
    return mesh_from(name, verts, faces, mat)


def extrude_xz(name, outline, y0, y1, mat=None):
    """Outline in local (x, z), extruded along y (wall thickness)."""
    n = len(outline)
    verts = [(x, y0, z) for x, z in outline] + [(x, y1, z) for x, z in outline]
    faces = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
    faces += [(i, i + n, (i + 1) % n + n, (i + 1) % n) for i in range(n)]
    return mesh_from(name, verts, faces, mat)


def extrude_dz(name, profile, x0, x1, mat=None):
    """Profile in (d = local y inward, z), extruded along local x."""
    n = len(profile)
    verts = [(x0, d, z) for d, z in profile] + [(x1, d, z) for d, z in profile]
    faces = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
    faces += [(i, i + n, (i + 1) % n + n, (i + 1) % n) for i in range(n)]
    return mesh_from(name, verts, faces, mat)


def sweep(name, profile, s0, s1, nseg, closed=False, mat=None):
    """Sweep a (d, z) profile along the ellipse from s0 to s1."""
    m = len(profile)
    rings = nseg if closed else nseg + 1
    verts = []
    for k in range(rings):
        p, n = ell(s0 + (s1 - s0) * k / nseg)
        for d, z in profile:
            q = p - n * d
            verts.append((q.x, q.y, z))
    faces = []
    for k in range(nseg):
        k2 = (k + 1) % rings
        for j in range(m):
            j2 = (j + 1) % m
            faces.append((k * m + j, k * m + j2, k2 * m + j2, k2 * m + j))
    if not closed:
        faces.append(tuple(range(m)))
        faces.append(tuple(range(rings * m - 1, (rings - 1) * m - 1, -1)))
    return mesh_from(name, verts, faces, mat)


def geo_box(x0, x1, y0, y1, z0, z1):
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    return v, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]


def geo_frustum(r0, r1, z0, z1, n=12):
    v = [(r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n), z) for r, z in ((r0, z0), (r1, z1)) for k in range(n)]
    f = [(k, (k + 1) % n, (k + 1) % n + n, k + n) for k in range(n)]
    return v, f + [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]


def mesh_join(name, parts, mat=None):
    verts, faces = [], []
    for v, f in parts:
        b = len(verts)
        verts += v
        faces += [tuple(i + b for i in face) for face in f]
    return mesh_from(name, verts, faces, mat)


def arch_outline(w, h, open_w, spring, nseg=8):
    r = open_w / 2
    pts = [(-w / 2, 0.0), (-r, 0.0), (-r, spring)]
    pts += [(r * math.cos(math.pi * (1 - k / nseg)),
             spring + r * math.sin(math.pi * (1 - k / nseg))) for k in range(1, nseg)]
    pts += [(r, spring), (r, 0.0), (w / 2, 0.0), (w / 2, h), (-w / 2, h)]
    return pts


# ------------------------------------------------------- scene / collections
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
STAGES = ["01_plinth", "02_hypogeum", "03_foundation_rings", "04_inner_rings",
          "05_cavea", "06_outer_storey_1", "07_outer_storey_2",
          "08_outer_storey_3", "09_attic", "10_ruin_pass", "11_details",
          "12_stage", "13_materials_light"]
COLL = {}
for nm in STAGES:
    c = bpy.data.collections.new(nm)
    scene.collection.children.link(c)
    COLL[int(nm[:2])] = c
REMOVED = bpy.data.collections.new("10_ruin_removed")
COLL[10].children.link(REMOVED)
REMOVED.hide_render = True
REMOVED.hide_viewport = True

_order = [0]
REG = {}          # (kind, bay, level) -> object, used by the ruin pass
TIMES = {}


def add(name, mesh, stage, loc=(0, 0, 0), rz=0.0, scale=(1, 1, 1), key=None, rot=None):
    ob = bpy.data.objects.new(name, mesh)
    ob.location = loc
    ob.rotation_euler = rot if rot else (0.0, 0.0, rz)
    ob.scale = scale
    COLL[stage].objects.link(ob)
    ob["stage"] = stage
    ob["order"] = _order[0]
    _order[0] += 1
    if key:
        REG[key] = ob
    return ob


def remove(ob):
    """Ruin pass: keep the object, but park it in the hidden 'removed' collection."""
    for c in list(ob.users_collection):
        c.objects.unlink(ob)
    REMOVED.objects.link(ob)
    ob["removed"] = 1
    ob.hide_render = True


def timed(stage):
    def deco(fn):
        t = time.time()
        fn()
        TIMES[stage] = TIMES.get(stage, 0.0) + time.time() - t
        print(f"[stage {stage:02d}] {fn.__name__}: {time.time() - t:.2f}s")
        return fn
    return deco


# ------------------------------------------- placeholder materials (draft)
def flat_mat(name, rgb, rough=0.9):
    m = bpy.data.materials.new(name)
    try:
        if m.node_tree is None:
            m.use_nodes = True
    except Exception:
        pass
    m.diffuse_color = (*rgb, 1.0)
    if m.node_tree:
        for nd in m.node_tree.nodes:
            if nd.type == 'BSDF_PRINCIPLED':
                nd.inputs["Base Color"].default_value = (*rgb, 1.0)
                nd.inputs["Roughness"].default_value = rough
    return m


M_STONE = flat_mat("stone_travertine", (0.45, 0.27, 0.15))
M_STONE_D = flat_mat("stone_dark", (0.36, 0.21, 0.12))
M_STONE_I = flat_mat("stone_inner", (0.36, 0.21, 0.12))   # inner walls: stone with brick patches
M_BRICK = flat_mat("brick", (0.38, 0.18, 0.10))
M_TUFF = flat_mat("tuff_hypogeum", (0.33, 0.20, 0.12))
M_PLINTH = flat_mat("plinth_paving", (0.52, 0.37, 0.24))
M_PLAZA = flat_mat("plaza_cardboard", (0.56, 0.41, 0.27))
M_HOUSE = flat_mat("house_wall", (0.50, 0.33, 0.20))
M_TERRACE = flat_mat("terrace_cardboard", (0.53, 0.38, 0.25))
M_ROOF = flat_mat("roof_terracotta", (0.46, 0.27, 0.15))
M_DARK = flat_mat("window_dark", (0.16, 0.10, 0.06))
M_WHITE = flat_mat("figure_white", (0.92, 0.92, 0.90))
M_PEDESTAL = flat_mat("pedestal_dark_wood", (0.022, 0.016, 0.013), 0.32)
M_FLOOR = flat_mat("studio_floor", (0.30, 0.30, 0.31), 0.7)
M_BRASS = flat_mat("brass", (0.83, 0.62, 0.30), 0.28)
for _nd in M_BRASS.node_tree.nodes:
    if _nd.type == 'BSDF_PRINCIPLED':
        _nd.inputs["Metallic"].default_value = 1.0

UNIT = {m.name: boxes_mesh("unit_" + m.name, [(-.5, .5, -.5, .5, 0, 1)], m)
        for m in (M_STONE, M_STONE_D, M_BRICK, M_TUFF, M_PLAZA, M_HOUSE, M_TERRACE, M_DARK)}


def cyl_mesh(name, r, nseg, mat):
    verts = [(r * math.cos(2 * math.pi * k / nseg), r * math.sin(2 * math.pi * k / nseg), z)
             for z in (0.0, 1.0) for k in range(nseg)]
    faces = [(k, (k + 1) % nseg, (k + 1) % nseg + nseg, k + nseg) for k in range(nseg)]
    faces += [tuple(range(nseg)), tuple(range(2 * nseg - 1, nseg - 1, -1))]
    return mesh_from(name, verts, faces, mat)


# -------------------------------------------------------------- ruin layout
def karc(i):
    return abs(((i - ARC_CENTER + NB // 2) % NB) - NB // 2)


def outer_lv(i):
    """Storeys of the outer wall surviving in bay i (ends step down over ARC_STEP bays)."""
    return max(0, min(4, 4 - (karc(i) - ARC_HALF)))


_runs = []
while len(_runs) < NB:
    _runs += [random.choice([3, 3, 3, 2])] * random.randint(2, 6)
BEHIND_ARC = [karc(i) <= ARC_HALF + ARC_STEP - 1 for i in range(NB)]
R2_LV = [2 if BEHIND_ARC[i] else _runs[i] for i in range(NB)]
_runs3 = []
while len(_runs3) < NB:
    _runs3 += [random.choice([2, 2, 2, 2, 1])] * random.randint(2, 5)
R3_LV = [2 if BEHIND_ARC[i] else _runs3[i] for i in range(NB)]


def frag_mask(frac, max_run):
    """Surviving seating: short runs of adjacent bays covering ~frac of the ring."""
    m = [False] * NB
    while sum(m) < frac * NB:
        i0 = random.randrange(NB)
        for k in range(random.randint(1, max_run)):
            m[(i0 + k) % NB] = True
    return m


ZONE_MASK = {1: frag_mask(0.42, 5), 2: frag_mask(0.22, 3),
             3: [i in (ARC_CENTER - 3, ARC_CENTER - 2) for i in range(NB)]}
TERRACE = frag_mask(0.55, 9)       # bays where the walkway between ring 3 and ring 4 survives
R4_GAP = frag_mask(0.18, 3)        # bays where the ring-4 arcade has fallen

# cavea zones: (d_inner, d_outer, z_start, z_end, tiers)
ZONES = {1: (49.5, 38.5, 4.0, 11.0, 8),
         2: (38.5, 26.5, 13.5, 22.5, 10),
         3: (24.9, 17.0, 27.5, 34.0, 7)}
N_TIERS = sum(z[4] for z in ZONES.values())
COUNT = {"arches": 0}


# ================================================================ 01 plinth
BX, BY_BACK, BY_FRONT = 270.0, 165.0, -275.0          # cardboard base board extents
ST_C, ST_R = (0.0, 77.0), 205.0                       # front stairs: arc centre, radius of the top edge
ST_A0, ST_A1 = math.radians(-110.0), math.radians(-52.0)
ST_N, ST_TREAD = 10, 1.6
ST_RISE = (UPPER_Z - LOWER_Z) / (ST_N + 1)


def st_pt(a, r):
    return (ST_C[0] + r * math.cos(a), ST_C[1] + r * math.sin(a))


(XL, YL), (XR, YR) = st_pt(ST_A0, ST_R), st_pt(ST_A1, ST_R)


def front_edge(x):
    """y of the edge of the upper plaza (retaining wall - stair arc - retaining wall)."""
    if x < XL:
        return YL
    if x > XR:
        return YR
    return ST_C[1] - math.sqrt(ST_R ** 2 - (x - ST_C[0]) ** 2)


def ground_z(x, y):
    if math.hypot(x, y) < PLINTH_R - 1:
        return 0.0
    return UPPER_Z if y > front_edge(x) else LOWER_Z


def on_stairs(x, y):
    r = math.hypot(x - ST_C[0], y - ST_C[1])
    a = math.atan2(y - ST_C[1], x - ST_C[0])
    return ST_R - 3 < r < ST_R + ST_N * ST_TREAD + 3 and ST_A0 - 0.05 < a < ST_A1 + 0.05


def prism(name, outline, z0, z1, mat=None):
    n = len(outline)
    verts = [(x, y, z0) for x, y in outline] + [(x, y, z1) for x, y in outline]
    faces = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
    faces += [(i, i + n, (i + 1) % n + n, (i + 1) % n) for i in range(n)]
    return mesh_from(name, verts, faces, mat)


def arc_pts(r, n=28, rev=False):
    pts = [st_pt(ST_A0 + (ST_A1 - ST_A0) * k / n, r) for k in range(n + 1)]
    return pts[::-1] if rev else pts


@timed(1)
def stage_01_plinth():
    n = 160
    verts, faces = [], []
    for k in range(n):
        q = pt(k / n, DA)
        phi = math.atan2(q.y, q.x)
        cx, cy = PLINTH_R * math.cos(phi), PLINTH_R * math.sin(phi)
        verts += [(q.x, q.y, 0.0), (cx, cy, 0.0), (cx, cy, PLINTH_Z)]
    for k in range(n):
        a, b = 3 * k, 3 * ((k + 1) % n)
        faces += [(a, a + 1, b + 1, b), (a + 1, a + 2, b + 2, b + 1)]
    add("plinth", mesh_from("plinth", verts, faces, M_PLINTH), 1)
    add("base_board", boxes_mesh("base_board", [(-BX, BX, BY_FRONT, BY_BACK, LOWER_Z - 3.0, LOWER_Z)], M_PLAZA), 1)
    # museum presentation: dark pedestal under the board, brass title on its front, seamless studio floor
    pz0, pz1, lip = LOWER_Z - 17.0, LOWER_Z - 3.0, 7.0
    add("pedestal", boxes_mesh("pedestal", [(-BX - lip, BX + lip, BY_FRONT - lip, BY_BACK + lip, pz0, pz1)], M_PEDESTAL), 1)
    add("studio_floor", boxes_mesh("studio_floor", [(-3500, 3500, -3500, 3500, pz0 - 1.0, pz0)], M_FLOOR), 1)
    for k, (body, x, size) in enumerate((("COLOSSEVM", -BX + 12.0, 9.0), ("ROMA  \u00b7  LXXX A.D.", BX - 150.0, 6.0))):
        t = bpy.data.curves.new(f"title_{k}", 'FONT')
        t.body, t.size, t.extrude = body, size, 0.35
        t.materials.append(M_BRASS)
        add(f"title_{k}", t, 1, (x, BY_FRONT - lip - 0.05, pz0 + 4.0), rot=(math.pi / 2, 0.0, 0.0))
    # upper plaza in four pieces that leave the arena pit open
    add("plaza_upper", boxes_mesh("plaza_upper", [(-BX, BX, 28, BY_BACK, LOWER_Z, UPPER_Z),
                                                  (-BX, -44, -28, 28, LOWER_Z, UPPER_Z),
                                                  (44, BX, -28, 28, LOWER_Z, UPPER_Z)], M_PLAZA), 1)
    front = [(-BX, -28), (-BX, YL)] + arc_pts(ST_R) + [(BX, YR), (BX, -28)]
    add("plaza_front", prism("plaza_front", front, LOWER_Z, UPPER_Z, M_PLAZA), 1)


# ============================================================== 02 hypogeum
@timed(2)
def stage_02_hypogeum():
    n = 160
    floor = [pt(k / n, DA - 0.5, HYPO_Z) for k in range(n)]
    add("hypo_floor", mesh_from("hypo_floor", floor, [tuple(range(n))], M_TUFF), 2)
    add("hypo_lining", sweep("hypo_lining", [(DA - 1.0, HYPO_Z), (DA, HYPO_Z), (DA, 0.0), (DA - 1.0, 0.0)],
                             0, 1, n, True, M_TUFF), 2)
    top = -0.4
    h = top - HYPO_Z
    for k, inset in enumerate((2.5, 5.5, 8.5)):
        d = DA + inset
        add(f"hypo_curved_{k}", sweep(f"hypo_curved_{k}", [(d, HYPO_Z), (d + 0.7, HYPO_Z), (d + 0.7, top), (d, top)],
                                      0, 1, n, True, M_TUFF), 2)
    ax, by = A - DA - 10.0, B - DA - 10.0

    def xmax(y):
        return ax * math.sqrt(max(0.0, 1.0 - (y / by) ** 2))

    ys = (1.7, 5.2, 8.7, 12.2)
    box = UNIT[M_TUFF.name]
    for y in ys:                                   # long parallel walls
        for sg in (1, -1):
            add("hypo_wall", box, 2, (0, sg * y, HYPO_Z), 0, (2 * xmax(y), 0.8, h))
    for y0, y1 in ((5.2, 8.7), (8.7, 12.2)):       # cross walls -> narrow chambers
        lim = xmax(y1) - 1.0
        nx = int(lim // 4.5)
        for kx in range(-nx, nx + 1):
            for sg in (1, -1):
                add("hypo_cross", box, 2, (kx * 4.5, sg * (y0 + y1) / 2, HYPO_Z), 0, (0.6, y1 - y0, h))


# ====================================================== 03 foundation rings
@timed(3)
def stage_03_foundation_rings():
    n = 160
    add("stylobate", sweep("stylobate", [(-2.0, 0), (DA - 1.0, 0), (DA - 1.0, 0.4), (-2.0, 0.4)],
                           0, 1, n, True, M_STONE_D), 3)
    for k, (d0, d1) in enumerate(((-0.4, T_OUT + 0.4), (D_R2 - 0.4, D_R2 + T_OUT + 0.4),
                                  (D_R3 - 0.4, D_R3 + 2.5))):
        add(f"foundation_ring_{k}", sweep(f"foundation_ring_{k}", [(d0, 0), (d1, 0), (d1, 0.9), (d0, 0.9)],
                                          0, 1, n, True, M_STONE_D), 3)
    add("podium", sweep("podium", [(DA - 1.2, 0), (DA, 0), (DA, 4.0), (DA - 1.2, 4.0)],
                        0, 1, n, True, M_STONE), 3)


# ------------------------------------------------------- arcade bay modules
def make_modules():
    mods = {}
    spec = {1: (4.2, 5.0), 2: (4.0, 4.6), 3: (4.0, 4.6)}   # opening width, spring height
    for lv, (ow, sp) in spec.items():
        mods[lv] = extrude_xz(f"arch_bay_{lv}", arch_outline(WREF, Z[lv] - Z[lv - 1], ow, sp),
                              0.0, T_OUT, M_STONE)
    h4 = Z[4] - Z[3]
    w2 = WREF / 2
    mods["attic"] = boxes_mesh("attic_plain", [(-w2, w2, 0, 2.0, 0, h4)], M_STONE)
    mods["attic_win"] = boxes_mesh("attic_window", [(-w2, -0.9, 0, 2.0, 0, h4), (0.9, w2, 0, 2.0, 0, h4),
                                                    (-0.9, 0.9, 0, 2.0, 0, 5.0), (-0.9, 0.9, 0, 2.0, 7.2, h4)],
                                   M_STONE)
    vault = [(0.0, 0.0), (1.0, 0.0), (1.0, -2.4)]
    vault += [(0.5 + 0.5 * math.cos(math.pi * k / 8), -2.4 + 1.8 * math.sin(math.pi * k / 8)) for k in range(1, 8)]
    vault.append((0.0, -2.4))
    mods["slab"] = extrude_dz("corridor_vault", vault, -w2, w2, M_STONE_D)
    mods["band"] = boxes_mesh("ring2_band", [(-w2, -0.8, 0, T_OUT, 0, BAND_H), (0.8, w2, 0, T_OUT, 0, BAND_H),
                                             (-0.8, 0.8, 0, T_OUT, 0, 2.4), (-0.8, 0.8, 0, T_OUT, 4.0, BAND_H)],
                              M_STONE)
    mods["r4_base"] = extrude_xz("ring4_base", arch_outline(WREF, R4_Z0 - 0.4, 2.6, 3.0), 0.0, 1.6, M_STONE_I)
    mods["r4_arc"] = extrude_xz("ring4_arcade", arch_outline(WREF, R4_H, 3.8, 3.0), 0.0, 1.6, M_STONE)
    return mods


MOD = make_modules()


def arcade(stage, kind, d, levels, ysc=1.0):
    for lv in levels:
        for i in range(NB):
            c, rz, ln = bay_xf(i, d)
            add(f"{kind}_L{lv}_b{i:02d}", MOD[lv], stage, (c.x, c.y, Z[lv - 1]), rz,
                (ln / WREF * 1.01, ysc, 1), key=(kind, i, lv))
            COUNT["arches"] += 1


# radial walls in (d, z): outer zone (ring 3 .. ring 4, under the lost upper seating) and inner zone (ring 4 .. podium)
RADIAL_OUT = {
    "full": [(16.3, 0.4), (24.9, 0.4), (24.9, 26.5), (17.0, 33.0), (16.3, 33.0)],
    "high": [(16.3, 0.4), (24.9, 0.4), (24.9, 24.0), (23.0, 21.5), (21.5, 26.0), (19.5, 23.5), (18.0, 28.5), (16.3, 27.0)],
    "mid": [(16.3, 0.4), (24.9, 0.4), (24.9, 20.0), (23.0, 17.0), (21.0, 21.0), (19.0, 17.5), (17.5, 21.0), (16.3, 19.0)],
    "broken": [(16.3, 0.4), (24.9, 0.4), (24.9, 14.0), (23.0, 11.0), (21.0, 15.0), (19.0, 11.5), (17.5, 14.5), (16.3, 12.0)],
    "low": [(16.3, 0.4), (24.9, 0.4), (24.9, 7.0), (22.5, 5.0), (20.5, 8.5), (18.5, 5.5), (16.3, 7.5)],
}
RADIAL_IN = {
    "full": [(26.5, 0.4), (49.3, 0.4), (49.3, 3.5), (38.5, 10.0), (38.5, 12.5), (26.5, 21.5)],
    "broken": [(26.5, 0.4), (49.3, 0.4), (49.3, 3.5), (44.0, 6.5), (42.0, 5.0), (38.5, 9.0), (36.0, 12.0),
               (34.0, 9.5), (31.0, 14.0), (29.0, 11.5), (26.5, 15.0)],
    "low": [(26.5, 0.4), (49.3, 0.4), (49.3, 3.5), (45.0, 5.5), (42.0, 3.5), (39.0, 6.5), (36.0, 4.0),
            (32.0, 7.0), (29.0, 4.5), (26.5, 6.5)],
}
STUB_Z = {"full": 20.0, "high": 16.0, "mid": 11.0, "broken": 6.0, "low": 1.5}   # vault-stub spring height per variant
RADIAL = {}


def radial_variants(i):
    """Radial wall i stands between bay i-1 and bay i; it must carry whatever seating survives."""
    z = ZONE_MASK
    if z[3][i] or z[3][i - 1]:
        out = "full"
    elif BEHIND_ARC[i]:
        out = random.choice(["high", "high", "mid"])
    else:
        out = random.choice(["mid", "broken", "broken", "low", "low"])
    if z[1][i] or z[1][i - 1] or z[2][i] or z[2][i - 1]:
        inn = "full"
    else:
        inn = random.choice(["full", "full", "broken", "broken", "low"])
    return out, inn


RADIAL_VAR = [radial_variants(i) for i in range(NB)]


# ============================================================ 04 inner rings
@timed(4)
def stage_04_inner_rings():
    arcade(4, "ring2", D_R2, (1, 2))
    for i in range(NB):                              # ring 2, third level: low band with a square window
        c, rz, ln = bay_xf(i, D_R2)
        add(f"ring2_L3_b{i:02d}", MOD["band"], 4, (c.x, c.y, Z[2]), rz, (ln / WREF * 1.01, 1, 1), key=("ring2", i, 3))
    arcade(4, "ring3", D_R3, (1, 2), ysc=0.85)
    for i in range(NB):                              # ring 4: tall wall with an arcade on top
        c, rz, ln = bay_xf(i, R4_D)
        add(f"ring4_base_b{i:02d}", MOD["r4_base"], 4, (c.x, c.y, 0.4), rz, (ln / WREF * 1.01, 1, 1), key=("ring4", i, 1))
        add(f"ring4_arc_b{i:02d}", MOD["r4_arc"], 4, (c.x, c.y, R4_Z0), rz, (ln / WREF * 1.01, 1, 1), key=("ring4", i, 2))
        COUNT["arches"] += 2
    RADIAL["out_full"] = extrude_dz("radial_out_full", RADIAL_OUT["full"], -0.5, 0.5, M_STONE_I)
    RADIAL["in_full"] = extrude_dz("radial_in_full", RADIAL_IN["full"], -0.5, 0.5, M_STONE_I)
    for i in range(NB):
        p, rz = radial_xf((i - 0.5) / NB)
        add(f"radial_out_b{i:02d}", RADIAL["out_full"], 4, (p.x, p.y, 0), rz, key=("radial_o", i, 0))
        add(f"radial_in_b{i:02d}", RADIAL["in_full"], 4, (p.x, p.y, 0), rz, key=("radial_i", i, 0))
    # corridor floors (vault level) over the two ring corridors
    for kind, d0, width in (("slab_o", T_OUT, D_R2 - T_OUT), ("slab_i", D_R2 + T_OUT, D_R3 - D_R2 - T_OUT)):
        for lv in (1, 2):
            for i in range(NB):
                c, rz, ln = bay_xf(i, d0)
                add(f"{kind}_L{lv}_b{i:02d}", MOD["slab"], 4, (c.x, c.y, Z[lv]), rz,
                    (ln / WREF * 1.02, width, 1), key=(kind, i, lv))


# ================================================================= 05 cavea
@timed(5)
def stage_05_cavea():
    """Seating per bay (between radial walls); every 4th bay is split by a radial staircase."""
    gap, wall = 1.1 / PERIM, 0.5 / PERIM
    for zn, (di, do, z0, z1, nt) in ZONES.items():
        tread, riser = (di - do) / nt, (z1 - z0) / nt
        prof = [(di, z0 - 1.5)]
        for k in range(nt):
            prof += [(di - k * tread, z0 + (k + 1) * riser), (di - (k + 1) * tread, z0 + (k + 1) * riser)]
        prof.append((do, z1 - 3.0))
        stair = extrude_dz(f"stair_zone{zn}", [(di, z0), (do, z1), (do, z1 - 0.8), (di, z0 - 0.8)],
                           -1.2, 1.2, M_STONE_D)
        for i in range(NB):
            s0, s1 = (i - 0.5) / NB + wall, (i + 0.5) / NB - wall
            parts = [(s0, i / NB - gap), (i / NB + gap, s1)] if i % 4 == 0 else [(s0, s1)]
            obs = []
            for k, (a, b) in enumerate(parts):
                nm = f"cavea_z{zn}_b{i:02d}_{k}"
                obs.append(add(nm, sweep(nm, prof, a, b, 2 if len(parts) == 1 else 1, False, M_STONE), 5))
            if i % 4 == 0:
                p, rz = radial_xf(i / NB)
                obs.append(add(f"stair_z{zn}_b{i:02d}", stair, 5, (p.x, p.y, 0), rz))
            if zn == 2 and i % 4 == 2:               # vomitorium opening
                q, (_, rz) = pt(i / NB, di + 0.1, z0 - 2.4), radial_xf(i / NB)
                obs.append(add(f"vomitorium_b{i:02d}", UNIT[M_DARK.name], 5, q, rz, (1.7, 0.7, 2.3)))
                COUNT["vomitoria"] = COUNT.get("vomitoria", 0) + 1
            REG[("cavea", i, zn)] = obs


# ====================================================== 06-09 outer wall
@timed(6)
def stage_06_outer_storey_1():
    arcade(6, "outer", 0.0, (1,))


@timed(7)
def stage_07_outer_storey_2():
    arcade(7, "outer", 0.0, (2,))


@timed(8)
def stage_08_outer_storey_3():
    arcade(8, "outer", 0.0, (3,))


@timed(9)
def stage_09_attic():
    for i in range(NB):
        c, rz, ln = bay_xf(i, 0.0)
        add(f"outer_L4_b{i:02d}", MOD["attic_win" if i % 2 == 0 else "attic"], 9,
            (c.x, c.y, Z[3]), rz, (ln / WREF * 1.01, 1, 1), key=("outer", i, 4))


# ============================================================= 10 ruin pass
def vault_outline(w, t, nseg=6):
    ro, ri = w / 2, w / 2 - t
    pts = [(ro * math.cos(math.pi * k / nseg), ro * math.sin(math.pi * k / nseg)) for k in range(nseg + 1)]
    pts += [(ri * math.cos(math.pi * (1 - k / nseg)), ri * math.sin(math.pi * (1 - k / nseg))) for k in range(nseg + 1)]
    return pts


def slope_z(d):
    """Height of the seating slope at inward offset d."""
    for di, do, z0, z1, nt in ZONES.values():
        if do <= d <= di:
            return z0 + (z1 - z0) * (di - d) / (di - do)
    return 4.0


@timed(10)
def stage_10_ruin_pass():
    box, brick = UNIT[M_STONE.name], UNIT[M_BRICK.name]
    ncol = 3
    for i in range(NB):
        lo, l2, l3 = outer_lv(i), R2_LV[i], R3_LV[i]
        for lv in range(1, 5):
            if lv > lo:
                remove(REG[("outer", i, lv)])
        for lv in range(1, 4):
            if lv > l2:
                remove(REG[("ring2", i, lv)])
        for lv in (1, 2):
            if lv > min(lo, l2):
                remove(REG[("slab_o", i, lv)])
            if lv > l3:
                remove(REG[("ring3", i, lv)])
            if lv > min(l2, l3):
                remove(REG[("slab_i", i, lv)])
        if R4_GAP[i] and not (ZONE_MASK[3][i]):
            remove(REG[("ring4", i, 2)])
        # broken end of the tall arc: stepping down in stacked blocks
        k = karc(i)
        if ARC_HALF < k <= ARC_HALF + ARC_STEP:
            side = +1 if ((i - ARC_CENTER) % NB) < NB // 2 else -1
            c, rz, ln = bay_xf(i, 0.0)
            tx, ty = math.cos(rz), math.sin(rz)
            for cix in range(ncol):
                g = (k - ARC_HALF - 1) * ncol + cix          # column index counted from the intact wall
                top = Z[4] * (1 - (g + 1) / (ARC_STEP * ncol)) + random.uniform(-0.7, 0.7)
                ox = -side * (ln / 2 - (cix + 0.5) * ln / ncol)
                z = Z[lo]
                while z < top - 0.4:
                    bh = min(top - z, random.uniform(2.2, 3.6))
                    add(f"ruin_step_b{i:02d}", box, 10,
                        (c.x + tx * ox - ty * T_OUT / 2, c.y + ty * ox + tx * T_OUT / 2, z), rz,
                        (ln / ncol * random.uniform(0.93, 1.05), T_OUT * random.uniform(0.9, 1.0), bh))
                    z += bh
        # jagged top of ring 2 where it is the exposed facade
        if lo == 0:
            c, rz, ln = bay_xf(i, D_R2)
            tx, ty = math.cos(rz), math.sin(rz)
            for _ in range(random.randint(1, 3)):
                ox = random.uniform(-0.45, 0.45) * ln
                sx, sz = random.uniform(1.0, 2.6), random.uniform(0.5, 2.2)
                add("ruin_block", box if random.random() > 0.1 else brick, 10,
                    (c.x + tx * ox - ty * 1.2, c.y + ty * ox + tx * 1.2, R2_TOP[l2] - 0.05), rz,
                    (sx, T_OUT * random.uniform(0.5, 1.0), sz))
    # cavea: only fragments of seating survive
    for zn, mask in ZONE_MASK.items():
        for i in range(NB):
            if not mask[i]:
                for ob in REG[("cavea", i, zn)]:
                    remove(ob)
    # radial walls: swap the full wall for a broken variant
    for i in range(NB):
        p, rz = radial_xf((i - 0.5) / NB)
        for zone, table, var in (("o", RADIAL_OUT, RADIAL_VAR[i][0]), ("i", RADIAL_IN, RADIAL_VAR[i][1])):
            if var == "full":
                continue
            remove(REG[("radial_" + zone, i, 0)])
            m = M_BRICK if random.random() < 0.2 else M_STONE_I
            key = (zone, var, m.name)
            if key not in RADIAL:
                RADIAL[key] = extrude_dz(f"radial_{zone}_{var}_{m.name}", table[var], -0.5, 0.5, m)
            add(f"radial_ruin_{zone}_b{i:02d}", RADIAL[key], 10, (p.x, p.y, 0), rz)
    # vault stubs: short barrel-vault remnants spanning two neighbouring radial walls
    wv = 4.6
    vault = [extrude_xz("vault_stub_" + m.name, vault_outline(wv, 0.55), 0.0, 1.0, m) for m in (M_STONE_D, M_BRICK)]
    for i in range(NB):
        a, b = RADIAL_VAR[i], RADIAL_VAR[(i + 1) % NB]
        if not ZONE_MASK[3][i]:                      # outer zone, between ring 3 and ring 4
            for _ in range(random.choice([1, 1, 2])):
                d0, ln = random.uniform(16.8, 21.0), random.uniform(2.0, 3.6)
                c, rz, chord = bay_xf(i, d0)
                zs = max(0.4, min(STUB_Z[a[0]], STUB_Z[b[0]]) * random.uniform(0.55, 1.0))
                add("vault_stub", vault[random.random() < 0.3], 10, (c.x, c.y, zs), rz, ((chord - 0.6) / wv, ln, 1.0))
        if not (ZONE_MASK[1][i] or ZONE_MASK[2][i]) and "low" not in (a[1], b[1]) and random.random() < 0.7:
            d0, ln = random.uniform(28.0, 43.0), random.uniform(2.5, 5.0)
            c, rz, chord = bay_xf(i, d0)
            zs = max(0.4, slope_z(d0 + ln / 2) - (4.5 if a[1] == b[1] == "full" else 8.5))
            add("vault_stub", vault[random.random() < 0.3], 10, (c.x, c.y, zs), rz, ((chord - 0.6) / wv, ln, 1.0))


# =============================================================== 11 details
@timed(11)
def stage_11_details():
    w2 = WREF / 2
    # surviving walkway (terrace) at the second level, from ring 3 to the foot of the ring-4 arcade
    terr = boxes_mesh("terrace_slab", [(-w2, w2, 0.0, 1.0, -0.9, 0.0)], M_STONE_D)
    for i in range(NB):
        if TERRACE[i] and R3_LV[i] == 2 and not ZONE_MASK[3][i]:
            c, rz, ln = bay_xf(i, D_R3)
            add(f"terrace_b{i:02d}", terr, 11, (c.x, c.y, Z[2]), rz, (ln / WREF * 1.04, R4_D - D_R3 + 0.8, 1.0))
    # modern partial arena floor over the east end of the hypogeum
    edge = [pt(k / 400.0, DA + 0.3) for k in range(-200, 200)]
    edge = [(q.x, q.y) for q in edge if q.x >= 20.0]
    edge.sort(key=lambda q: math.atan2(q[1], q[0]))
    add("arena_floor_fragment", prism("arena_floor_fragment", edge, -0.7, 0.0, M_STONE_D), 11)
    # engaged half-columns: Tuscan (1), Ionic (2), Corinthian (3); Corinthian pilasters on the attic (4)
    hh = {lv: Z[lv] - Z[lv - 1] - 1.0 for lv in (1, 2, 3, 4)}
    order = {
        1: mesh_join("column_tuscan", [geo_box(-.6, .6, -.6, .3, 0, .4), geo_frustum(.46, .42, .4, hh[1] - .5),
                                       geo_frustum(.52, .52, hh[1] - .5, hh[1] - .3), geo_box(-.62, .62, -.62, .3, hh[1] - .3, hh[1])], M_STONE),
        2: mesh_join("column_ionic", [geo_box(-.58, .58, -.58, .3, 0, .4), geo_frustum(.44, .40, .4, hh[2] - .65),
                                      geo_box(-.82, .82, -.5, .3, hh[2] - .65, hh[2] - .2), geo_box(-.62, .62, -.62, .3, hh[2] - .2, hh[2])], M_STONE),
        3: mesh_join("column_corinthian", [geo_box(-.58, .58, -.58, .3, 0, .4), geo_frustum(.44, .40, .4, hh[3] - 1.1),
                                           geo_frustum(.42, .70, hh[3] - 1.1, hh[3] - .2), geo_box(-.72, .72, -.72, .3, hh[3] - .2, hh[3])], M_STONE),
        4: mesh_join("pilaster_corinthian", [geo_box(-.55, .55, -.32, .2, 0, .5), geo_box(-.45, .45, -.26, .2, .5, hh[4] - 1.0),
                                             geo_box(-.62, .62, -.42, .2, hh[4] - 1.0, hh[4])], M_STONE),
    }
    corn = boxes_mesh("entablature", [(-w2, w2, -0.35, 0.3, -1.0, -0.45), (-w2, w2, -0.8, 0.3, -0.45, 0)], M_STONE)
    corb = boxes_mesh("corbel", [(-0.2, 0.2, -0.8, 0.1, 0, 0.9)], M_STONE)
    for i in range(NB):
        lo = outer_lv(i)
        p, rz = radial_xf((i - 0.5) / NB)           # pier line between bay i-1 and i
        lpier = max(lo, outer_lv(i - 1))
        for lv in range(1, lpier + 1):
            add("column" if lv < 4 else "pilaster", order[lv], 11, (p.x, p.y, Z[lv - 1]), rz)
            COUNT["columns"] = COUNT.get("columns", 0) + 1
            if lv == 4:                              # inner face of the attic is articulated too
                q = pt((i - 0.5) / NB, 2.0)
                add("pilaster_inner", order[4], 11, (q.x, q.y, Z[3]), rz + math.pi)
        c, rz, ln = bay_xf(i, 0.0)
        for lv in range(1, lo + 1):
            add("cornice", corn, 11, (c.x, c.y, Z[lv]), rz, (ln / WREF * 1.03, 1, 1))
        if lo == 4:
            ci, _, lni = bay_xf(i, 2.0)
            for zc in (Z[3] + 1.0, Z[4]):
                add("cornice_inner", corn, 11, (ci.x, ci.y, zc), rz + math.pi, (lni / WREF * 1.03, 0.7, 0.8))
            tx, ty = math.cos(rz), math.sin(rz)
            for ox in (-WREF / 3, 0.0, WREF / 3):
                add("corbel", corb, 11, (c.x + tx * ox, c.y + ty * ox, 43.2), rz)
        if lo == 0:                                  # ring 2 is the facade here
            c, rz, ln = bay_xf(i, D_R2)
            for lv in range(1, R2_LV[i] + 1):
                add("cornice_r2", corn, 11, (c.x, c.y, R2_TOP[lv]), rz, (ln / WREF * 1.03, 0.6, 0.7))
    box, brick = UNIT[M_STONE_D.name], UNIT[M_BRICK.name]
    n = 0
    while n < 110:                                   # loose rubble at the base
        i = random.randrange(NB)
        if outer_lv(i) > 0:
            continue
        d = random.uniform(-7.0, 5.5)
        q = pt((i + random.uniform(-0.5, 0.5)) / NB, d, 0.4 if d > -2 else 0.0)
        add("rubble", box if random.random() > 0.12 else brick, 11, q,
            scale=(random.uniform(0.8, 2.6), random.uniform(0.8, 2.0), random.uniform(0.5, 1.5)),
            rot=(random.uniform(-0.3, 0.3), random.uniform(-0.3, 0.3), random.uniform(0, 6.28)))
        n += 1


# The model is built at true scale (48 m wall); the maquette stretches the building vertically like the references do.
if V_EXAG != 1.0:
    for _ob in bpy.data.objects:
        if _ob.type == 'MESH' and 3 <= _ob.get("stage", 0) <= 11:
            _ob.location.z *= V_EXAG
            if not _ob.name.startswith("rubble"):
                _ob.scale.z *= V_EXAG

# ================================================================= 12 stage
# name, centre x, y, rotation (deg, long axis), length, width, height, roof
BUILDINGS = [("palazzo_w", -143, 28, 90, 60, 34, 20, "hip"),
             ("palazzo_e", 137, 30, 90, 56, 34, 20, "hip"),
             ("long_n", 60, 120, -27, 60, 22, 15, "hip"),
             ("house_sw", -72, -178, -10, 48, 26, 15, "gable"),
             ("block_s_main", 58, -172, 6, 66, 24, 16, "hip"),
             ("block_s_wing", 84, -194, 96, 38, 22, 15, "hip"),
             ("house_e", 156, -112, 60, 30, 24, 14, "hip")]
ARCH_BUILDING = (-94.0, -130.0, -84.0)      # x, y, rotation: triumphal-arch block left of the stairs


def roof_mesh(name, l, w, kind):
    hl, hw, rh = l / 2 * 1.04, w / 2 * 1.07, w * 0.28
    rl = hl if kind == "gable" else max(0.5, l / 2 - w / 2)
    verts = [(-hl, -hw, 0), (hl, -hw, 0), (hl, hw, 0), (-hl, hw, 0), (-rl, 0, rh), (rl, 0, rh)]
    return mesh_from(name, verts, [(0, 1, 5, 4), (2, 3, 4, 5), (0, 4, 3), (1, 2, 5), (0, 3, 2, 1)], M_ROOF)


@timed(12)
def stage_12_stage():
    # wide curved stairs in front: three flights separated by block piers
    for k in range(ST_N):
        r0, r1 = ST_R + k * ST_TREAD, ST_R + (k + 1) * ST_TREAD
        add(f"stair_step_{k:02d}", prism(f"stair_step_{k:02d}", arc_pts(r0) + arc_pts(r1, rev=True),
                                         LOWER_Z, UPPER_Z - (k + 1) * ST_RISE, M_TERRACE), 12)
    pier = UNIT[M_TERRACE.name]
    for k in range(4):
        a = ST_A0 + (ST_A1 - ST_A0) * k / 3
        x, y = st_pt(a, ST_R + 8.0)
        add(f"stair_pier_{k}", pier, 12, (x, y, LOWER_Z), a, (20.0, 3.6, UPPER_Z + 0.7 - LOWER_Z))
    win = UNIT[M_DARK.name]
    footprints = []
    for name, cx, cy, rot, l, w, h, kind in BUILDINGS:
        rz, gz = math.radians(rot), ground_z(cx, cy)
        ux, uy = math.cos(rz), math.sin(rz)
        footprints.append((cx, cy, max(l, w) * 0.6 + 4))
        add(name, UNIT[M_HOUSE.name], 12, (cx, cy, gz), rz, (l, w, h))
        add(name + "_roof", roof_mesh(name + "_roof", l, w, kind), 12, (cx, cy, gz + h), rz)
        for zf in (0.30, 0.68):                       # two rows of small dark windows on all four sides
            for length, depth, ax, ay in ((l, w, ux, uy), (w, l, -uy, ux)):
                n = max(2, int(length / 7))
                for m in range(n):
                    off = (m - (n - 1) / 2) * length / n
                    for sg in (1, -1):
                        px = cx + ax * off - ay * sg * depth / 2
                        py = cy + ay * off + ax * sg * depth / 2
                        add(name + "_win", win, 12, (px, py, gz + h * zf), math.atan2(ay, ax), (1.5, 0.4, 2.0))
    ax_, ay_, arot = ARCH_BUILDING
    rz, gz = math.radians(arot), ground_z(ax_, ay_)
    footprints.append((ax_, ay_, 20))
    add("arch_block", extrude_xz("arch_block", arch_outline(26.0, 17.0, 8.0, 8.0), -6.0, 6.0, M_HOUSE), 12, (ax_, ay_, gz), rz)
    add("arch_attic", UNIT[M_HOUSE.name], 12, (ax_, ay_, gz + 17.0), rz, (27.5, 13.5, 4.0))
    col = cyl_mesh("stage_column", 0.5, 8, M_HOUSE)
    for off in (-10.5, -6.0, 6.0, 10.5):
        for sg in (1, -1):
            px = ax_ + math.cos(rz) * off - math.sin(rz) * sg * 6.8
            py = ay_ + math.sin(rz) * off + math.cos(rz) * sg * 6.8
            add("arch_column", col, 12, (px, py, gz), 0, (1.8, 1.8, 16.0))
    stand = boxes_mesh("figure_stand", [(-.17, -.03, -.08, .08, 0, .85), (.03, .17, -.08, .08, 0, .85),
                                        (-.22, .22, -.11, .11, .85, 1.45), (-.32, -.23, -.07, .07, .8, 1.4),
                                        (.23, .32, -.07, .07, .8, 1.4), (-.11, .11, -.11, .11, 1.5, 1.75)], M_WHITE)
    walk = boxes_mesh("figure_walk", [(-.17, -.03, .05, .28, 0, .85), (.03, .17, -.28, -.05, 0, .85),
                                      (-.22, .22, -.11, .11, .85, 1.45), (-.32, -.23, -.25, -.08, .8, 1.4),
                                      (.23, .32, .08, .25, .8, 1.4), (-.11, .11, -.08, .14, 1.5, 1.75)], M_WHITE)
    n = 0
    while n < 64:
        if n % 4 < 3:                                 # around the ruin: plinth and upper plaza
            q = pt(random.random(), -random.uniform(4, 55))
            x, y = q.x, q.y
            if y <= front_edge(x) + 2 or y > 80:
                continue
        else:                                         # lower level in front of the stairs
            x, y = random.uniform(-125, 140), random.uniform(-215, -125)
            if y > front_edge(x) - 2:
                continue
        if on_stairs(x, y) or any(math.hypot(x - cx, y - cy) < r for cx, cy, r in footprints):
            continue
        add("figure", stand if random.random() < 0.45 else walk, 12, (x, y, ground_z(x, y)),
            random.uniform(0, 6.28), (1.75, 1.75, 1.75))
        n += 1


# ============================================= 13 materials + light
def setup_light_cameras():
    try:
        scene.render.engine = 'BLENDER_EEVEE'
    except Exception:
        scene.render.engine = 'BLENDER_EEVEE_NEXT'
    scene.render.resolution_x = scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100
    for attr, val in (("taa_render_samples", 32), ("use_shadows", True), ("use_raytracing", True), ("use_fast_gi", True),
                      ("fast_gi_method", 'AMBIENT_OCCLUSION_ONLY'), ("fast_gi_distance", 14.0), ("shadow_ray_count", 2)):
        try:
            setattr(scene.eevee, attr, val)
        except Exception as e:
            print("eevee setting skipped:", attr, e)
    for attr, val in (("view_transform", 'AgX'), ("look", 'AgX - Medium High Contrast'), ("exposure", -0.15)):
        try:
            setattr(scene.view_settings, attr, val)
        except Exception as e:
            print("view setting skipped:", attr, e)
    world = bpy.data.worlds.new("studio_world")
    scene.world = world
    try:
        if world.node_tree is None:
            world.use_nodes = True
    except Exception:
        pass
    if world.node_tree:                       # white backdrop for the camera, dimmer grey for lighting
        nt = world.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputWorld")
        mix = nt.nodes.new("ShaderNodeMixShader")
        lp = nt.nodes.new("ShaderNodeLightPath")
        bg_light = nt.nodes.new("ShaderNodeBackground")
        bg_cam = nt.nodes.new("ShaderNodeBackground")
        bg_light.inputs[0].default_value = (0.78, 0.86, 1.0, 1.0)       # cool sky fill against the warm key
        bg_light.inputs[1].default_value = 0.42
        bg_cam.inputs[0].default_value = (0.05, 0.05, 0.055, 1.0)
        bg_cam.inputs[1].default_value = 1.0
        nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs[0])
        nt.links.new(bg_light.outputs[0], mix.inputs[1])
        nt.links.new(bg_cam.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs["Surface"])
    # sun fixed in the world: low (~27 deg), from the upper left of the diorama view (camera in the south)
    sun_from = Vector((-0.85, -0.6, 0.60)).normalized()
    sun = bpy.data.lights.new("sun", 'SUN')
    sun.energy = 4.2
    sun.color = (1.0, 0.93, 0.82)
    sun.angle = math.radians(2.5)
    so = add("sun", sun, 13)
    so.rotation_euler = (-sun_from).to_track_quat('-Z', 'Y').to_euler()
    for name, (az, el, dist, tgt) in CAMS.items():
        az, el = math.radians(az), math.radians(el)
        cam = bpy.data.cameras.new("cam_" + name)
        cam.lens = 40 if name == "diorama_top" else 50
        cam.clip_start, cam.clip_end = 1.0, 4000.0
        co = add("cam_" + name, cam, 13)
        target = Vector(tgt)
        co.location = target + Vector((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el))) * dist
        co.rotation_euler = (target - co.location).to_track_quat('-Z', 'Y').to_euler()


def _n(nt, typ, **props):
    nd = nt.nodes.new(typ)
    for k, v in props.items():
        setattr(nd, k, v)
    return nd


def _set(nt, sock, v):
    if isinstance(v, (int, float)):
        sock.default_value = v
    elif isinstance(v, tuple):
        sock.default_value = (*v, 1.0)[:len(sock.default_value)]
    else:
        nt.links.new(v, sock)


def _math(nt, op, a, b=None, clamp=False):
    nd = _n(nt, "ShaderNodeMath", operation=op, use_clamp=clamp)
    _set(nt, nd.inputs[0], a)
    if b is not None:
        _set(nt, nd.inputs[1], b)
    return nd.outputs[0]


def _scale(nt, col, fac):
    nd = _n(nt, "ShaderNodeVectorMath", operation='SCALE')
    _set(nt, nd.inputs[0], col)
    _set(nt, nd.inputs[3], fac)
    return nd.outputs[0]


def _mix(nt, fac, a, b):
    nd = _n(nt, "ShaderNodeMix", data_type='RGBA')
    ins = {sk.identifier: sk for sk in nd.inputs}
    _set(nt, ins['Factor_Float'], fac)
    _set(nt, ins['A_Color'], a)
    _set(nt, ins['B_Color'], b)
    return next(sk for sk in nd.outputs if sk.identifier == 'Result_Color')


def _brick(nt, vec, base, w, h, mortar, spread=0.12, joint=0.03):
    nd = _n(nt, "ShaderNodeTexBrick")
    nd.offset = 0.5
    nt.links.new(vec, nd.inputs["Vector"])
    nd.inputs["Color1"].default_value = (*[c * (1 + spread) for c in base], 1.0)
    nd.inputs["Color2"].default_value = (*[c * (1 - spread) for c in base], 1.0)
    nd.inputs["Mortar"].default_value = (*[c * mortar for c in base], 1.0)
    for k, v in (("Scale", 1.0), ("Mortar Size", joint), ("Mortar Smooth", 0.1), ("Bias", 0.0), ("Brick Width", w), ("Row Height", h)):
        nd.inputs[k].default_value = v
    return nd


def stone_material(mat, base, w=2.2, h=1.0, mode="polar", grad=True, patches=False, bump=0.4, mortar=0.5,
                   vary=0.07, weather=0.45, joint=0.03, spread=0.10):
    """Coursed stone: staggered blocks, per-block and per-object tint, weathering noise, darker base, brick patches."""
    nt = mat.node_tree
    nt.nodes.clear()
    out, bsdf = _n(nt, "ShaderNodeOutputMaterial"), _n(nt, "ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.93
    nt.links.new(bsdf.outputs[0], out.inputs[0])
    geo = _n(nt, "ShaderNodeNewGeometry")
    pos = geo.outputs["Position"]
    sep = _n(nt, "ShaderNodeSeparateXYZ")
    if mode == "local":
        nt.links.new(_n(nt, "ShaderNodeTexCoord").outputs["Object"], sep.inputs[0])
    else:
        nt.links.new(pos, sep.inputs[0])
    x, y, z = sep.outputs[0], sep.outputs[1], sep.outputs[2]
    if mode == "polar":       # u ~ arc length around the ring (+ radius, so radial walls get joints too), v = height
        rad = _math(nt, 'SQRT', _math(nt, 'ADD', _math(nt, 'MULTIPLY', x, x), _math(nt, 'MULTIPLY', y, y)))
        u, v = _math(nt, 'ADD', _math(nt, 'MULTIPLY', _math(nt, 'ARCTAN2', y, x), 85.0), rad), z
    else:
        u, v = x, y
    comb = _n(nt, "ShaderNodeCombineXYZ")
    nt.links.new(u, comb.inputs[0])
    nt.links.new(v, comb.inputs[1])
    brick = _brick(nt, comb.outputs[0], base, w, h, mortar, spread=spread, joint=joint)
    col = brick.outputs[0]
    noise = _n(nt, "ShaderNodeTexNoise")
    nt.links.new(pos, noise.inputs["Vector"])
    for k, val in (("Scale", 0.22), ("Detail", 5.0), ("Roughness", 0.62)):
        noise.inputs[k].default_value = val
    fac = _math(nt, 'ADD', _math(nt, 'MULTIPLY', noise.outputs[0], weather), 1.0 - weather * 0.5)
    if grad:                  # light at the top, darker and dirtier toward the base
        wz = _n(nt, "ShaderNodeSeparateXYZ")
        nt.links.new(pos, wz.inputs[0])
        fac = _math(nt, 'MULTIPLY', fac, _math(nt, 'ADD', _math(nt, 'MULTIPLY', wz.outputs[2], 0.40 / 48.0), 0.74, clamp=True))
    rnd = _n(nt, "ShaderNodeObjectInfo").outputs["Random"]
    fac = _math(nt, 'MULTIPLY', fac, _math(nt, 'ADD', _math(nt, 'MULTIPLY', rnd, vary), 1.0 - vary / 2))
    col = _scale(nt, col, fac)
    if patches:               # brick-red patches where the stone facing is gone
        vec2 = _n(nt, "ShaderNodeCombineXYZ")
        nt.links.new(_math(nt, 'MULTIPLY', u, 1.0), vec2.inputs[0])
        nt.links.new(v, vec2.inputs[1])
        red = _brick(nt, vec2.outputs[0], (0.30, 0.13, 0.08), 0.9, 0.35, 1.4, spread=0.18, joint=0.06)
        n2 = _n(nt, "ShaderNodeTexNoise")
        nt.links.new(pos, n2.inputs["Vector"])
        for k, val in (("Scale", 0.06), ("Detail", 3.0), ("Roughness", 0.5)):
            n2.inputs[k].default_value = val
        mask = _math(nt, 'MULTIPLY', _math(nt, 'SUBTRACT', n2.outputs[0], 0.57), 10.0, clamp=True)
        col = _mix(nt, mask, col, red.outputs[0])
    nt.links.new(col, bsdf.inputs["Base Color"])
    if bump:
        bp = _n(nt, "ShaderNodeBump", invert=True)
        bp.inputs["Strength"].default_value = bump
        bp.inputs["Distance"].default_value = 0.25
        nt.links.new(brick.outputs[1], bp.inputs["Height"])
        nt.links.new(bp.outputs[0], bsdf.inputs["Normal"])


def cardboard_material(mat, base, amount=0.16):
    """Matte cardboard: flat colour with soft large blotches."""
    nt = mat.node_tree
    nt.nodes.clear()
    out, bsdf = _n(nt, "ShaderNodeOutputMaterial"), _n(nt, "ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.97
    nt.links.new(bsdf.outputs[0], out.inputs[0])
    noise = _n(nt, "ShaderNodeTexNoise")
    nt.links.new(_n(nt, "ShaderNodeNewGeometry").outputs["Position"], noise.inputs["Vector"])
    for k, val in (("Scale", 0.035), ("Detail", 6.0), ("Roughness", 0.7)):
        noise.inputs[k].default_value = val
    fac = _math(nt, 'ADD', _math(nt, 'MULTIPLY', noise.outputs[0], amount), 1.0 - amount / 2)
    nt.links.new(_scale(nt, base, fac), bsdf.inputs["Base Color"])


@timed(13)
def stage_13_materials_light():
    stone_material(M_STONE, (0.47, 0.29, 0.16))
    stone_material(M_STONE_D, (0.38, 0.23, 0.13))
    stone_material(M_STONE_I, (0.37, 0.22, 0.13), patches=True)
    stone_material(M_TUFF, (0.33, 0.20, 0.12), w=1.6, h=0.8, grad=False)
    stone_material(M_BRICK, (0.31, 0.14, 0.085), w=1.0, h=0.4, mortar=1.4, bump=0.25, joint=0.06)
    stone_material(M_PLINTH, (0.50, 0.35, 0.22), w=3.2, h=3.2, mode="flat", grad=False, mortar=0.55, vary=0.0, weather=0.25, joint=0.02, spread=0.06)
    stone_material(M_ROOF, (0.44, 0.24, 0.13), w=1.0, h=1.3, mode="local", grad=False, mortar=0.6, vary=0.1, weather=0.2, joint=0.08)
    stone_material(M_HOUSE, (0.50, 0.33, 0.20), w=40.0, h=3.4, grad=False, mortar=0.8, bump=0.15, vary=0.1, weather=0.25)
    cardboard_material(M_PLAZA, (0.44, 0.31, 0.20))
    # studio floor: lit pool under the model, falling off to dark (seamless backdrop)
    nt = M_FLOOR.node_tree
    bsdf = next(nd for nd in nt.nodes if nd.type == 'BSDF_PRINCIPLED')
    geo, ln, mr, mx = (nt.nodes.new(t) for t in ("ShaderNodeNewGeometry", "ShaderNodeVectorMath", "ShaderNodeMapRange", "ShaderNodeMix"))
    ln.operation, mr.interpolation_type, mx.data_type = 'LENGTH', 'SMOOTHSTEP', 'RGBA'
    mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = 300.0, 760.0
    nt.links.new(geo.outputs["Position"], ln.inputs[0])
    nt.links.new(ln.outputs["Value"], mr.inputs["Value"])
    _in = {sk.identifier: sk for sk in mx.inputs}
    nt.links.new(mr.outputs["Result"], _in["Factor_Float"])
    _in["A_Color"].default_value, _in["B_Color"].default_value = (0.11, 0.11, 0.115, 1.0), (0.006, 0.006, 0.007, 1.0)
    nt.links.new(next(sk for sk in mx.outputs if sk.identifier == "Result_Color"), bsdf.inputs["Base Color"])
    cardboard_material(M_TERRACE, (0.53, 0.38, 0.25))
    setup_light_cameras()


# ================================================================== outputs
def set_state(step):
    """Replay helper: show the build as it stood after stage `step` (removed parts vanish from stage 10 on)."""
    REMOVED.hide_render = False
    for ob in scene.objects:
        if ob.type == 'MESH':
            ob.hide_render = not (ob.get("stage", 0) <= step and not (ob.get("removed") and step >= 10))


def render_view(cam, path, rx=1080, ry=1080, samples=48):
    scene.camera = bpy.data.objects["cam_" + cam]
    scene.render.resolution_x, scene.render.resolution_y = rx, ry
    scene.eevee.taa_render_samples = samples
    scene.render.filepath = path
    t = time.time()
    bpy.ops.render.render(write_still=True)
    return time.time() - t


def stitch(paths, cols, rows, cw, ch, out_path):
    canvas = np.zeros((rows * ch, cols * cw, 4), dtype=np.float32)
    for k, pth in enumerate(paths):
        img = bpy.data.images.load(pth)
        px = np.empty(cw * ch * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        r, c = divmod(k, cols)
        canvas[(rows - 1 - r) * ch:(rows - r) * ch, c * cw:(c + 1) * cw] = px.reshape(ch, cw, 4)
        bpy.data.images.remove(img)
    out = bpy.data.images.new("stages_grid", cols * cw, rows * ch, alpha=False)
    out.pixels.foreach_set(canvas.ravel())
    out.filepath_raw, out.file_format = out_path, 'PNG'
    out.save()


RT = {}
set_state(13)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "colosseum.blend"))
for name in ("hero_34", "diorama_top"):
    RT[name + ".png"] = render_view(name, os.path.join(OUT, name + ".png"))
    print(f"RENDER {name}.png {RT[name + '.png']:.1f}s")

GRID_STEPS = [(2, "plinth + hypogeum"), (4, "foundations + inner rings"), (5, "cavea"),
              (9, "outer wall, 4 storeys"), (11, "ruin pass + details"), (13, "stage + materials")]
if "grid" not in SKIP:
    t = time.time()
    tmp = os.path.join(OUT, "_stages")
    os.makedirs(tmp, exist_ok=True)
    cells = []
    ink = bpy.data.materials.new("label_ink")
    try:
        if ink.node_tree is None:
            ink.use_nodes = True
    except Exception:
        pass
    ink.node_tree.nodes.clear()
    _em, _out = ink.node_tree.nodes.new("ShaderNodeEmission"), ink.node_tree.nodes.new("ShaderNodeOutputMaterial")
    _em.inputs[0].default_value = (0.09, 0.05, 0.025, 1.0)
    ink.node_tree.links.new(_em.outputs[0], _out.inputs[0])
    txt = bpy.data.curves.new("stage_label", 'FONT')
    txt.size = 0.36
    txt.materials.append(ink)
    label_ob = bpy.data.objects.new("stage_label", txt)
    COLL[13].objects.link(label_ob)
    label_ob["stage"], label_ob["order"] = 13, _order[0]
    label_ob.parent = bpy.data.objects["cam_stages"]
    label_ob.location = (-3.4, -2.2, -10.0)          # bottom-left of the 3:2 cell, 10 m in front of the lens
    try:
        label_ob.visible_shadow = False
    except Exception:
        pass
    for step, label in GRID_STEPS:
        set_state(step)
        txt.body = f"{step:02d}  {label}"
        cells.append(os.path.join(tmp, f"stage_{step:02d}.png"))
        render_view("stages", cells[-1], 540, 360, 32)
    set_state(13)
    label_ob.hide_render = True
    stitch(cells, 2, 3, 540, 360, os.path.join(OUT, "stages_grid.png"))
    shutil.rmtree(tmp, ignore_errors=True)
    RT["stages_grid.png"] = time.time() - t
    print(f"RENDER stages_grid.png {RT['stages_grid.png']:.1f}s")

if "turntable" not in SKIP:
    t = time.time()
    tmp = os.path.join(OUT, "_turntable")
    os.makedirs(tmp, exist_ok=True)
    az0, el, dist, tgt = CAMS["turntable"]
    co, target, el = bpy.data.objects["cam_turntable"], Vector(tgt), math.radians(el)
    scene.render.image_settings.file_format = 'JPEG'
    scene.render.image_settings.quality = 93
    nfr = 300                                   # 10 s at 30 fps, one full orbit
    stride = int(os.environ.get('COL_TT_STRIDE', 1))      # >1: preview a few frames only, no video
    for f in range(0, nfr, stride):
        az = math.radians(az0) + 2 * math.pi * f / nfr
        co.location = target + Vector((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el))) * dist
        co.rotation_euler = (target - co.location).to_track_quat('-Z', 'Y').to_euler()
        render_view("turntable", os.path.join(tmp, f"f_{f:04d}.jpg"), 1080, 1080, 24)
    scene.render.image_settings.file_format = 'PNG'
    ff = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    res = subprocess.run([ff if stride == 1 else "true", "-y", "-loglevel", "error", "-framerate", "30", "-i", os.path.join(tmp, "f_%04d.jpg"),
                          "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", os.path.join(OUT, "turntable.mp4")],
                         capture_output=True, text=True)
    if res.returncode == 0 and stride == 1:
        shutil.rmtree(tmp, ignore_errors=True)
    elif res.returncode != 0:
        print("FFMPEG FAILED, frames kept in", tmp, res.stderr[-400:])
    RT["turntable.mp4"] = time.time() - t
    print(f"RENDER turntable.mp4 {RT['turntable.mp4']:.1f}s")

# -------------------------------------------------------------------- stats
live = [o for o in scene.objects if o.type == 'MESH' and not o.get("removed")]
polys = sum(len(o.data.polygons) for o in live)
arch_kinds = {"outer": (1, 2, 3), "ring2": (1, 2), "ring3": (1, 2), "ring4": (1, 2)}
arches_live = sum(1 for (kind, i, lv), ob in REG.items()
                  if kind in arch_kinds and lv in arch_kinds[kind] and not ob.get("removed"))
seg_built = sum(1 for k in REG if k[0] == "cavea")
seg_live = sum(1 for k, obs in REG.items() if k[0] == "cavea" and not obs[0].get("removed"))
with open(os.path.join(OUT, "stats.md"), "w") as fh:
    fh.write("# Colosseum build stats\n\n")
    fh.write(f"- Lines of code (build.py): {len(open(os.path.abspath(__file__)).readlines())}\n")
    fh.write(f"- Scale: built at 1 unit = 1 m (189 x 156 m plan, 48 m wall); maquette vertical exaggeration x{V_EXAG:g} "
             f"(wall shown {Z[4] * V_EXAG:.1f} m; run with COL_VEXAG=1 for true heights)\n")
    fh.write(f"- Objects in the final model: {len(live)} (+ {len(REMOVED.objects)} removed by the ruin pass, kept hidden for the replay)\n")
    fh.write(f"- Unique meshes: {len(bpy.data.meshes)} (everything else is instanced)\n")
    fh.write(f"- Polygons (final model): {polys}\n")
    fh.write(f"- Arches: {COUNT['arches']} built, {arches_live} standing after the ruin pass (80 bays per ring)\n")
    fh.write(f"- Half-columns and pilasters: {COUNT.get('columns', 0)}\n")
    fh.write(f"- Seating: {N_TIERS} tiers in 3 zones; {seg_built} bay segments built, {seg_live} surviving; "
             f"{COUNT.get('vomitoria', 0)} vomitoria, {NB // 4} radial staircases per zone\n\n")
    fh.write("## Build time per stage\n\n| stage | seconds |\n|---|---|\n")
    for st in sorted(TIMES):
        fh.write(f"| {STAGES[st - 1]} | {TIMES[st]:.2f} |\n")
    fh.write(f"| total build | {sum(TIMES.values()):.2f} |\n\n## Render time\n\n| output | seconds |\n|---|---|\n")
    for k, v in RT.items():
        fh.write(f"| {k} | {v:.1f} |\n")
    if "grid" not in SKIP:
        fh.write("\nstages_grid.png, left to right, top to bottom: " + "; ".join(f"{a} ({b})" for a, b in GRID_STEPS) + "\n")
    fh.write(f"\nTotal wall-clock time: {time.time() - T0:.1f} s\n")
print(f"STATS objects={len(live)} removed={len(REMOVED.objects)} polys={polys} arches={COUNT['arches']}/{arches_live} "
      f"seat_segments={seg_built}/{seg_live} wall_s={time.time() - T0:.1f}")
