"""
Pharos of Alexandria - procedural reconstruction for Blender 5.3 (headless).

    blender -b -P build.py                       # build + all renders + turntable
    blender -b -P build.py -- --renders hero,dusk,aerial,stages
    blender -b -P build.py -- --renders none     # build + save only
    blender -b -P build.py -- --quick            # half-res, low samples (preview)

Everything is procedural: geometry, materials, sky. Repeated elements (stone
blocks, windows, merlons, columns, rocks, houses, figures) are Geometry-Nodes
instances of a few template meshes; ships and temples are collection instances.

Scale: 1 unit = 1 m. Sea level z = 0, platform (courtyard) level z = PZ.
Every scene object carries custom props `stage` (int) and `order` (int);
objects are created in replay order, tower walls course by course bottom->top.
"""
import bpy, bmesh, math, random, time, sys, os, json, subprocess
from mathutils import Vector, Matrix, noise

T_START = time.time()
HERE = os.path.dirname(os.path.abspath(__file__))
ARGV = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []


def _arg(name, default=None):
    for i, a in enumerate(ARGV):
        if a == name and i + 1 < len(ARGV):
            return ARGV[i + 1]
        if a.startswith(name + '='):
            return a.split('=', 1)[1]
    return default


QUICK = '--quick' in ARGV
RENDERS = _arg('--renders', 'hero,dusk,aerial,stages,turntable').split(',')
OUT = _arg('--out', HERE)

V = Vector
PI = math.pi
PZ = 8.0                       # platform / courtyard level above the sea
rng = random.Random(1307)      # deterministic build

# ---------------------------------------------------------------- bookkeeping
STAGE = 0
ORDER = 0
CUR_COLL = None
STAGE_TIMES = {}
COUNTS = {'blocks': 0, 'windows': 0, 'merlons': 0, 'columns': 0, 'figures': 0,
          'ships': 0, 'houses': 0, 'rocks': 0}
STAGE_COLLS = {}

scene = bpy.context.scene


def reset_scene():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for c in list(bpy.data.collections):
        bpy.data.collections.remove(c)
    for blocks in (bpy.data.meshes, bpy.data.materials, bpy.data.lights,
                   bpy.data.cameras, bpy.data.node_groups, bpy.data.worlds, bpy.data.curves):
        for b in list(blocks):
            blocks.remove(b)


reset_scene()
TEMPL = bpy.data.collections.new('_templates')   # never linked to the scene
TEMPL.use_fake_user = True


def begin_stage(idx, name):
    global STAGE, CUR_COLL
    STAGE = idx
    c = bpy.data.collections.new(name)
    scene.collection.children.link(c)
    c['stage'] = idx
    CUR_COLL = c
    STAGE_COLLS[idx] = c
    return c


def tag(obj):
    global ORDER
    ORDER += 1
    obj['stage'] = STAGE
    obj['order'] = ORDER
    return obj


def new_obj(name, data, coll=None, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    o = bpy.data.objects.new(name, data)
    (coll or CUR_COLL).objects.link(o)
    o.location = loc
    o.rotation_euler = rot
    o.scale = scale
    return tag(o)


def template_obj(name, data):
    o = bpy.data.objects.new(name, data)
    TEMPL.objects.link(o)
    o.use_fake_user = True
    o['stage'] = STAGE
    o['order'] = 0
    return o


# ---------------------------------------------------------------- bmesh helpers
def _set_mat(verts, mat):
    if mat:
        for f in {f for v in verts for f in v.link_faces}:
            f.material_index = mat


def bm_box(bm, c, s, rz=0.0, mat=0):
    M = Matrix.Translation(V(c)) @ Matrix.Rotation(rz, 4, 'Z') @ Matrix.Diagonal((s[0], s[1], s[2], 1.0))
    r = bmesh.ops.create_cube(bm, size=1.0, matrix=M)
    _set_mat(r['verts'], mat)
    return r['verts']


def bm_cyl(bm, base, r1, r2, h, segs=16, mat=0, cap=True):
    M = Matrix.Translation(V(base) + V((0, 0, h / 2)))
    r = bmesh.ops.create_cone(bm, cap_ends=cap, cap_tris=False, segments=segs,
                              radius1=r1, radius2=r2, depth=h, matrix=M)
    _set_mat(r['verts'], mat)
    return r['verts']


def bm_seg(bm, p1, p2, r1, r2, segs=8, mat=0):
    p1, p2 = V(p1), V(p2)
    d = p2 - p1
    L = d.length
    q = d.normalized().to_track_quat('Z', 'Y')
    M = Matrix.Translation((p1 + p2) / 2) @ q.to_matrix().to_4x4()
    r = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                              radius1=r1, radius2=r2, depth=L, matrix=M)
    _set_mat(r['verts'], mat)
    return r['verts']


def bm_sphere(bm, c, r, scale=(1, 1, 1), segs=12, rings=8, mat=0):
    M = Matrix.Translation(V(c)) @ Matrix.Diagonal((scale[0] * r, scale[1] * r, scale[2] * r, 1.0))
    res = bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=1.0, matrix=M)
    _set_mat(res['verts'], mat)
    return res['verts']


def bm_hexa(bm, pts, mat=0):
    """8 points: bottom ring (4) then top ring (4), same winding."""
    vs = [bm.verts.new(V(p)) for p in pts]
    idx = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    for f in idx:
        face = bm.faces.new([vs[i] for i in f])
        face.material_index = mat
    return vs


def bm_poly_ring(bm, n, a_out, a_in, z0, z1, rot0=-PI / 2, cx=0.0, cy=0.0, mat=0):
    """Regular n-gon prism (a_in<=0) or ring, given by apothems; face normals at rot0+i*2pi/n."""
    def ring(a, z):
        R = a / math.cos(PI / n)
        return [bm.verts.new((cx + R * math.cos(rot0 + (i + 0.5) * 2 * PI / n),
                              cy + R * math.sin(rot0 + (i + 0.5) * 2 * PI / n), z)) for i in range(n)]
    ob, ot = ring(a_out, z0), ring(a_out, z1)
    faces = []
    for i in range(n):
        j = (i + 1) % n
        faces.append(bm.faces.new((ob[i], ob[j], ot[j], ot[i])))
    if a_in <= 0:
        faces.append(bm.faces.new(list(reversed(ob))))
        faces.append(bm.faces.new(ot))
    else:
        ib, it = ring(a_in, z0), ring(a_in, z1)
        for i in range(n):
            j = (i + 1) % n
            faces.append(bm.faces.new((ib[j], ib[i], it[i], it[j])))
            faces.append(bm.faces.new((ot[i], ot[j], it[j], it[i])))
            faces.append(bm.faces.new((ob[j], ob[i], ib[i], ib[j])))
    for f in faces:
        f.material_index = mat


def bm_lathe(bm, prof, segs=32, mat=0, cap_top=True):
    """prof: list of (r, z) from bottom to top."""
    rings = []
    for (r, z) in prof:
        rings.append([bm.verts.new((r * math.cos(2 * PI * i / segs), r * math.sin(2 * PI * i / segs), z))
                      for i in range(segs)])
    for a, b in zip(rings[:-1], rings[1:]):
        for i in range(segs):
            j = (i + 1) % segs
            bm.faces.new((a[i], a[j], b[j], b[i])).material_index = mat
    if cap_top:
        bm.faces.new(rings[-1]).material_index = mat
    bm.faces.new(list(reversed(rings[0]))).material_index = mat


def mesh_from_bm(name, bm, mat_keys, smooth=False):
    me = bpy.data.meshes.new(name)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me)
    bm.free()
    me['mat_keys'] = ','.join(mat_keys)
    if smooth:
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    return me


def mesh_from_pydata(name, verts, faces, mat_keys, smooth=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.validate()
    me['mat_keys'] = ','.join(mat_keys)
    if smooth:
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    return me


# ---------------------------------------------------------------- GN instancer
def instancer_group():
    ng = bpy.data.node_groups.get('PH_Instancer')
    if ng:
        return ng
    ng = bpy.data.node_groups.new('PH_Instancer', 'GeometryNodeTree')
    ng.interface.new_socket(name='Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket(name='Instance', in_out='INPUT', socket_type='NodeSocketObject')
    ng.interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N, Lk = ng.nodes, ng.links
    gi, go = N.new('NodeGroupInput'), N.new('NodeGroupOutput')
    oi = N.new('GeometryNodeObjectInfo')
    oi.transform_space = 'ORIGINAL'
    ra = N.new('GeometryNodeInputNamedAttribute'); ra.data_type = 'FLOAT_VECTOR'; ra.inputs['Name'].default_value = 'rot'
    sa = N.new('GeometryNodeInputNamedAttribute'); sa.data_type = 'FLOAT_VECTOR'; sa.inputs['Name'].default_value = 'scl'
    e2r = N.new('FunctionNodeEulerToRotation')
    iop = N.new('GeometryNodeInstanceOnPoints')
    Lk.new(gi.outputs['Instance'], oi.inputs['Object'])
    Lk.new(gi.outputs['Geometry'], iop.inputs['Points'])
    Lk.new(oi.outputs['Geometry'], iop.inputs['Instance'])
    Lk.new(ra.outputs['Attribute'], e2r.inputs['Euler'])
    Lk.new(e2r.outputs['Rotation'], iop.inputs['Rotation'])
    Lk.new(sa.outputs['Attribute'], iop.inputs['Scale'])
    Lk.new(iop.outputs['Instances'], go.inputs[0])
    return ng


def points_obj(name, template, pts, kind=None):
    """pts: list of (pos(3), rot_z or euler(3), scale(3), bvar)."""
    if not pts:
        return None
    me = bpy.data.meshes.new(name + '_pts')
    me.from_pydata([p[0] for p in pts], [], [])
    rots, scls, bv = [], [], []
    for p in pts:
        r = p[1]
        rots.extend((0.0, 0.0, r) if isinstance(r, (int, float)) else r)
        scls.extend(p[2])
        bv.append(p[3])
    a = me.attributes.new('rot', 'FLOAT_VECTOR', 'POINT'); a.data.foreach_set('vector', rots)
    a = me.attributes.new('scl', 'FLOAT_VECTOR', 'POINT'); a.data.foreach_set('vector', scls)
    a = me.attributes.new('bvar', 'FLOAT', 'POINT'); a.data.foreach_set('value', bv)
    o = new_obj(name, me)
    ng = instancer_group()
    mod = o.modifiers.new('instances', 'NODES')
    mod.node_group = ng
    ident = ng.interface.items_tree['Instance'].identifier
    try:                                    # Blender 5.x modifier interface
        getattr(mod.properties.inputs, ident).value = template
    except AttributeError:                  # older API
        mod[ident] = template
    o['instances'] = len(pts)
    if kind:
        o['kind'] = kind
        COUNTS[kind] = COUNTS.get(kind, 0) + len(pts)
    return o


# ---------------------------------------------------------------- templates
def make_block_template():
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.035, segments=1, affect='EDGES')
    me = mesh_from_bm('block', bm, ['stone_block'])
    lp = [c + 0.5 for v in me.vertices for c in v.co]
    a = me.attributes.new('lp', 'FLOAT_VECTOR', 'POINT')
    a.data.foreach_set('vector', lp)
    return template_obj('T_block', me)


def make_box_template(name, mat, bottom=False):
    bm = bmesh.new()
    bm_box(bm, (0, 0, 0.5 if bottom else 0), (1, 1, 1))
    return template_obj(name, mesh_from_bm(name, bm, [mat]))


def make_window_template():
    bm = bmesh.new()
    bm_box(bm, (0, 0, 0), (1, 1, 1), mat=0)                       # dark opening
    bm_box(bm, (0, 0.15, 0.58), (1.35, 0.9, 0.16), mat=1)          # lintel
    bm_box(bm, (0, 0.15, -0.56), (1.25, 0.9, 0.1), mat=1)          # sill
    return template_obj('T_window', mesh_from_bm('window', bm, ['window', 'stone_plain']))


# ---------------------------------------------------------------- masonry courses
def faces_poly(n, a, rot0=-PI / 2, cx=0.0, cy=0.0):
    half = a * math.tan(PI / n)
    return [(cx + a * math.cos(rot0 + i * 2 * PI / n), cy + a * math.sin(rot0 + i * 2 * PI / n),
             rot0 + i * 2 * PI / n, half) for i in range(n)]


def faces_rect(hx, hy, cx=0.0, cy=0.0):
    return [(cx, cy - hy, -PI / 2, hx), (cx + hx, cy, 0.0, hy),
            (cx, cy + hy, PI / 2, hx), (cx - hx, cy, PI, hy)]


def cut(segs, a, b):
    out = []
    for (u0, u1, r) in segs:
        if u1 <= a or u0 >= b:
            out.append((u0, u1, r)); continue
        if u0 < a:
            out.append((u0, a, r))
        if u1 > b:
            out.append((b, u1, r))
    return out


def split_run(x0, x1, target, phase, minb=0.5):
    L = x1 - x0
    if L <= target * 1.3:
        return [(x0, x1)]
    edges = [x0]
    x = x0 + target * (0.55 if phase else 1.0) * rng.uniform(0.85, 1.15)
    while x < x1 - minb:
        edges.append(x)
        x += target * rng.uniform(0.75, 1.3)
    edges.append(x1)
    return list(zip(edges[:-1], edges[1:]))


def course_points(faces, z0, h, D, profile, ci, target, bond=True, gap=0.03):
    """One horizontal course of blocks around a polygon/rectangle.
    profile(face, zc, half) -> [(u0, u1, recess)] across the face, u in [-1, 1]."""
    pts = []
    ctint = rng.random()
    for fi, (ox, oy, th, half) in enumerate(faces):
        n = V((math.cos(th), math.sin(th), 0))
        t = V((-math.sin(th), math.cos(th), 0))
        full = (fi + ci) % 2 == 0           # alternate corner bond course by course
        for (u0, u1, rec) in profile(fi, z0 + h / 2, half):
            x0, x1 = u0 * half, u1 * half
            if bond:
                if not full:
                    if u0 <= -0.999: x0 += D
                    if u1 >= 0.999: x1 -= D
            else:
                if u0 <= -0.999: x0 += 0.012
                if u1 >= 0.999: x1 -= 0.012
            if x1 - x0 < 0.08:
                continue
            dep = D + max(0.0, -rec)
            for (b0, b1) in split_run(x0, x1, target, ci % 2):
                xm = (b0 + b1) / 2
                c = V((ox, oy, 0)) - n * (rec + dep / 2) + t * xm
                c.z = z0 + h / 2
                pts.append(((c.x, c.y, c.z), th + PI / 2, (b1 - b0 - gap, dep, h - gap),
                            0.72 * rng.random() + 0.28 * ctint))
    return pts


def course_heights(z0, z1, hmin, hmax):
    zs = [z0]
    while zs[-1] < z1 - 1e-6:
        h = rng.uniform(hmin, hmax)
        if z1 - (zs[-1] + h) < hmin * 0.7:
            h = z1 - zs[-1]
        zs.append(zs[-1] + h)
    return list(zip(zs[:-1], zs[1:]))


def face_point(face, u, depth, z):
    ox, oy, th, half = face
    n = V((math.cos(th), math.sin(th), 0))
    t = V((-math.sin(th), math.cos(th), 0))
    c = V((ox, oy, 0)) - n * depth + t * (u * half)
    return (c.x, c.y, z), th + PI / 2


# ---------------------------------------------------------------- noise helpers
def fbm(x, y, z=0.0, octaves=5, lac=2.0, gain=0.5):
    s, a, f = 0.0, 1.0, 1.0
    for _ in range(octaves):
        s += a * noise.noise(V((x * f, y * f, z * f)))
        a *= gain
        f *= lac
    return s


def smooth01(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def island_r(x, y):
    dx, dy = x / 96.0, (y - 3.0) / 58.0
    r = (dx ** 4 + dy ** 4) ** 0.25
    return r + 0.07 * fbm(x * 0.02, y * 0.02, 3.1, 3)


def island_h(x, y):
    rr = island_r(x, y)
    top = PZ - 2.5
    t = smooth01((rr - 0.82) / 0.30)
    h = top * (1 - t) + (-1.0) * t
    h -= 9.0 * smooth01((rr - 1.08) / 0.35)
    rough = fbm(x * 0.09, y * 0.09, 7.7, 5)
    h += rough * 2.6 * smooth01((rr - 0.74) / 0.2) + 0.25 * fbm(x * 0.4, y * 0.4, 1.0, 2)
    return h


# ================================================================ STAGE 01
BOULDERS = []


def stage01_island():
    begin_stage(1, '01_seabed_island')
    me = mesh_from_pydata('seabed', [(-6000, -6000, -16), (6000, -6000, -16), (6000, 6000, -16), (-6000, 6000, -16)],
                          [(0, 1, 2, 3)], ['seabed'])
    new_obj('Seabed', me)
    # island heightfield
    step = 1.25
    nx, ny = 209, 165
    x0, y0 = -130.0, -100.0
    verts, H = [], []
    for j in range(ny):
        for i in range(nx):
            x, y = x0 + i * step, y0 + j * step
            h = island_h(x, y)
            H.append(h)
            verts.append((x, y, h))
    faces = []
    for j in range(ny - 1):
        for i in range(nx - 1):
            a = j * nx + i
            if max(H[a], H[a + 1], H[a + nx], H[a + nx + 1]) < -6.0:
                continue
            faces.append((a, a + 1, a + nx + 1, a + nx))
    me = mesh_from_pydata('island', verts, faces, ['rock'], smooth=True)
    new_obj('Island_Rock', me)
    # jagged boulders along the shore (3 instanced templates)
    temps = []
    for k in range(3):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
        for v in bm.verts:
            p = v.co
            d = 1.0 + 0.42 * fbm(p.x * 1.3 + k * 5, p.y * 1.3, p.z * 1.3, 4) + 0.12 * noise.noise(p * 5)
            v.co = V((p.x * d, p.y * d * 0.85, p.z * d * (0.55 + 0.1 * k)))
        temps.append(template_obj('T_rock%d' % k, mesh_from_bm('rock%d' % k, bm, ['rock'], smooth=False)))
    pts = [[], [], []]
    tries = 0
    while len(BOULDERS) < 340 and tries < 40000:
        tries += 1
        x, y = rng.uniform(-125, 125), rng.uniform(-95, 100)
        h = island_h(x, y)
        if not (-3.0 < h < 4.5):
            continue
        if -64 < x < 64 and -34 < y < 34:
            continue
        if 30 < x < 62 and y > 28:        # keep the causeway landing clear
            continue
        s = rng.uniform(1.4, 4.8) * (1.3 if h < 0.5 else 1.0)
        z = h - 0.25 * s
        k = rng.randrange(3)
        pts[k].append(((x, y, z), (rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), rng.uniform(0, 2 * PI)),
                       (s * rng.uniform(0.8, 1.3), s * rng.uniform(0.8, 1.2), s), rng.random()))
        BOULDERS.append((x, y, s))
    for k in range(3):
        points_obj('Boulders_%d' % k, temps[k], pts[k], 'rocks')


# ================================================================ STAGE 02
GATE_X = 46.0
EH = 12.0          # enclosure wall height above platform
TH = 16.0          # corner tower height above platform


def prof_wall(fi, zc, half):
    if PZ + 0.3 <= zc <= PZ + 10.4:
        nb = max(2, round(2 * half / 7.5))
        pw = 0.55 / half
        segs, prev = [], -1.0
        for k in range(1, nb):
            uc = -1 + 2 * k / nb
            segs.append((prev, uc - pw, 0.0))
            segs.append((uc - pw, uc + pw, -0.35))     # pilaster
            prev = uc + pw
        segs.append((prev, 1.0, 0.0))
    elif PZ + 10.4 < zc <= PZ + 11.3:
        segs = [(-1.0, 1.0, -0.3)]                      # string course
    else:
        segs = [(-1.0, 1.0, 0.0)]
    if fi == 2 and PZ - 0.6 <= zc <= PZ + 6.6:
        gu = -GATE_X / half
        segs = cut(segs, gu - 2.6 / half, gu + 2.6 / half)
    return segs


def prof_tower(fi, zc, half):
    if PZ + 14.2 <= zc <= PZ + 15.0 or PZ + 10.4 < zc <= PZ + 11.3:
        return [(-1.0, 1.0, -0.3)]
    return [(-1.0, 1.0, 0.0)]


def stage02_platform():
    global T_BLOCK, T_MERLON, T_WINDOW
    begin_stage(2, '02_platform')
    T_BLOCK = make_block_template()
    bm = bmesh.new()
    bm_box(bm, (0, 0, PZ - 0.5), (114, 54, 1.0))
    new_obj('Courtyard_Paving', mesh_from_bm('paving', bm, ['paving']))
    # podium step + enclosure walls + corner towers, course by course
    towers = [(sx * 60.0, sy * 30.0) for sx in (-1, 1) for sy in (-1, 1)]
    for ci, (z0, z1) in enumerate(course_heights(1.0, PZ + TH, 0.95, 1.25)):
        h = z1 - z0
        zc = (z0 + z1) / 2
        step = 1.0 if zc < PZ - 1.2 else 0.0          # stepped podium base
        pts = []
        if zc < PZ + EH:
            pts += course_points(faces_rect(60 + step, 30 + step), z0, h, 3.0 + step, prof_wall, ci, 2.1)
        for (tx, ty) in towers:
            pts += course_points(faces_rect(6.0 + step, 6.0 + step, tx, ty), z0, h, 2.5 + step, prof_tower, ci, 1.9)
        points_obj('Enclosure_Course_%02d' % ci, T_BLOCK, pts, 'blocks')
    bm = bmesh.new()
    for (tx, ty) in towers:
        bm_box(bm, (tx, ty, PZ + TH - 0.25), (11.2, 11.2, 0.5))
    bm_box(bm, (GATE_X - 3.1, 28.6, PZ + 3.3), (1.0, 3.8, 6.6))
    bm_box(bm, (GATE_X + 3.1, 28.6, PZ + 3.3), (1.0, 3.8, 6.6))
    bm_box(bm, (GATE_X, 28.6, PZ + 7.0), (7.4, 3.9, 1.0))
    bm_box(bm, (GATE_X, 30.2, PZ + 7.7), (8.4, 0.6, 0.4))
    new_obj('Gate_and_TowerRoofs', mesh_from_bm('gate', bm, ['stone_plain']))
    # crenellations
    T_MERLON = make_box_template('T_merlon', 'stone_block')
    pts = []
    for f in faces_rect(60, 30):
        half = f[3]
        x = -half + 7.0
        while x < half - 7.0:
            p, r = face_point(f, x / half, 0.35, PZ + EH + 0.55)
            pts.append((p, r, (1.3, 0.7, 1.1), rng.random()))
            x += 2.4
    for (tx, ty) in towers:
        for f in faces_rect(6.0, 6.0, tx, ty):
            for k in range(6):
                u = -1 + (k + 0.5) * 2 / 6
                p, r = face_point(f, u, 0.35, PZ + TH + 0.5)
                pts.append((p, r, (1.1, 0.7, 1.0), rng.random()))
    points_obj('Enclosure_Merlons', T_MERLON, pts, 'merlons')
    # small windows in the bays (like ref_section), and on the towers
    T_WINDOW = make_window_template()
    pts = []
    for fi, f in enumerate(faces_rect(60, 30)):
        half = f[3]
        nb = max(2, round(2 * half / 7.5))
        for k in range(nb):
            uc = -1 + (2 * k + 1) / nb
            x = uc * half
            if abs(x) > half - 7.5:
                continue
            if fi == 2 and abs(-x - GATE_X) < 6:
                continue
            for du in (-1.1, 1.1):
                p, r = face_point(f, (x + du) / half, -0.06, PZ + 8.2)
                pts.append((p, r, (0.6, 0.16, 1.0), rng.random()))
            p, r = face_point(f, x / half, -0.06, PZ + 4.0)
            pts.append((p, r, (0.5, 0.16, 0.8), rng.random()))
    for (tx, ty) in towers:
        for f in faces_rect(6.0, 6.0, tx, ty):
            for zz in (PZ + 8.5, PZ + 12.6):
                p, r = face_point(f, 0.0, -0.06, zz)
                pts.append((p, r, (0.6, 0.16, 1.1), rng.random()))
    points_obj('Enclosure_Windows', T_WINDOW, pts, 'windows')
    # ramp to the tower entrance on piers, inside the courtyard
    bm = bmesh.new()
    xa, xb, y0, y1 = 44.0, 6.0, 18.0, 23.0
    za, zb = PZ, PZ + 12.0
    th = 0.8
    bm_hexa(bm, [(xb, y0, zb - th), (xa, y0, za - th), (xa, y1, za - th), (xb, y1, zb - th),
                 (xb, y0, zb), (xa, y0, za), (xa, y1, za), (xb, y1, zb)])
    for yy in (y0 + 0.25, y1 - 0.25):
        bm_hexa(bm, [(xb, yy - 0.25, zb), (xa, yy - 0.25, za), (xa, yy + 0.25, za), (xb, yy + 0.25, zb),
                     (xb, yy - 0.25, zb + 1.0), (xa, yy - 0.25, za + 1.0), (xa, yy + 0.25, za + 1.0), (xb, yy + 0.25, zb + 1.0)])
    x = xa - 4.0
    while x > xb + 1.0:
        ztop = za + (zb - za) * (xa - x) / (xa - xb) - th
        if ztop - PZ > 0.8:
            bm_box(bm, (x, (y0 + y1) / 2, (PZ + ztop) / 2), (1.4, y1 - y0, ztop - PZ))
        x -= 4.4
    bm_box(bm, (1.0, 18.9, PZ + 11.6), (10.0, 8.6, 0.8))           # landing at the entrance
    for xx in (-3.2, 5.2):
        bm_box(bm, (xx, 19.5, PZ + 5.6), (1.6, 6.0, 11.2))
    new_obj('Ramp', mesh_from_bm('ramp', bm, ['stone_plain']))


# ================================================================ STAGE 03/04
T1_H, T1_A0, T1_A1 = 56.0, 15.0, 13.5
B1, G1, NCH, CW, GR = 0.80, 0.77, 6, 0.085, 0.32
PW = (2 * G1 - NCH * CW) / (NCH + 1)
CH_CENTERS = [-G1 + PW * (k + 1) + CW * (k + 0.5) for k in range(NCH)]
DOOR_Z0, DOOR_Z1, DOOR_U = 12.0, 16.8, 0.075


def t1_a(zr):
    return T1_A0 - (T1_A0 - T1_A1) * zr / T1_H


def t1_inner():
    segs, u = [], -G1
    for k in range(NCH):
        segs.append((u, u + PW, 0.0)); u += PW
        segs.append((u, u + CW, 1.0)); u += CW      # deep vertical channel
    segs.append((u, G1, 0.0))
    return segs


def prof_t1(fi, zc, half):
    zr = zc - PZ
    if 2.8 <= zr <= 49.6:
        segs = [(-1, -B1, 0), (-B1, -G1, GR)] + t1_inner() + [(G1, B1, GR), (B1, 1, 0)]
    elif 50.5 <= zr <= 51.4:
        segs = [(-1, -B1, 0), (-B1, B1, GR), (B1, 1, 0)]
    elif 1.6 <= zr < 2.8 or 49.6 < zr < 50.5:
        segs = [(-1, -B1, 0), (-B1, -G1, GR), (-G1, G1, 0), (G1, B1, GR), (B1, 1, 0)]
    else:
        segs = [(-1, 1, 0)]
    if fi == 2 and DOOR_Z0 <= zr <= DOOR_Z1:
        segs = cut(segs, -DOOR_U, DOOR_U)
    return segs


def stage03_tier1_core():
    begin_stage(3, '03_tier1_core')
    for ci, (z0, z1) in enumerate(course_heights(PZ, PZ + T1_H, 1.0, 1.28)):
        a = t1_a(z0 - PZ)
        pts = course_points(faces_poly(4, a), z0, z1 - z0, 1.8, prof_t1, ci, 1.8)
        points_obj('Tier1_Course_%02d' % ci, T_BLOCK, pts, 'blocks')


def triton_mesh(bm, mat=0):
    pts = []
    for k in range(10):
        t = k / 9
        ang = PI * 1.5 * t
        r = 0.95 * (1 - 0.55 * t)
        pts.append(V((-0.2 - r * math.cos(ang) * 0.9, r * math.sin(ang) * 0.7,
                      0.3 + 0.95 * t if k < 7 else 0.3 + 0.95 * t - (k - 6) * 0.25)))
    for k in range(9):
        r1 = 0.48 * (1 - k / 10) + 0.06
        bm_seg(bm, pts[k], pts[k + 1], r1, r1 * 0.88, 10, mat)
    bm_sphere(bm, pts[-1] + V((0, 0, -0.1)), 0.45, (1.0, 0.25, 0.6), 10, 6, mat)  # tail fin
    bm_sphere(bm, (0, 0, 1.75), 1.0, (0.42, 0.32, 0.62), 12, 8, mat)            # torso
    bm_seg(bm, (0, 0, 2.2), (0, 0, 2.45), 0.12, 0.12, 8, mat)
    bm_sphere(bm, (0.05, 0, 2.62), 0.24, (1, 1, 1.12), 10, 8, mat)               # head
    bm_seg(bm, (0.35, 0, 2.15), (0.55, 0.0, 2.65), 0.12, 0.1, 8, mat)             # raised arm
    bm_seg(bm, (0.3, 0, 2.7), (1.25, 0, 3.05), 0.07, 0.27, 10, mat)              # conch horn
    bm_seg(bm, (-0.38, 0, 2.15), (-0.55, 0.12, 1.4), 0.12, 0.1, 8, mat)
    bm_cyl(bm, (0, 0, 0), 0.9, 0.8, 0.3, 12, mat)                                  # base


def stage04_tier1_details():
    begin_stage(4, '04_tier1_details')
    # windows stacked in the channels, one object per row (rises in replay)
    for k, zr in enumerate([5.0 + 3.5 * i for i in range(13)]):
        pts = []
        a = t1_a(zr)
        for fi, f in enumerate(faces_poly(4, a)):
            for uc in CH_CENTERS:
                if fi == 2 and DOOR_Z0 - 1 <= zr <= DOOR_Z1 + 1 and abs(uc) < 0.2:
                    continue
                p, r = face_point(f, uc, 1.0 - 0.02, PZ + zr)
                pts.append((p, r, (0.72, 0.16, 1.25), rng.random()))
        points_obj('Tier1_Windows_Row_%02d' % k, T_WINDOW, pts, 'windows')
    # entrance high on the +Y face, reached by the ramp
    a = t1_a(DOOR_Z0)
    bm = bmesh.new()
    bm_box(bm, (0, a - 1.0, PZ + (DOOR_Z0 + DOOR_Z1) / 2), (2.2, 1.9, DOOR_Z1 - DOOR_Z0), mat=1)
    for sx in (-1, 1):
        bm_box(bm, (sx * 1.45, a + 0.15, PZ + (DOOR_Z0 + DOOR_Z1) / 2 + 0.2), (0.7, 0.5, DOOR_Z1 - DOOR_Z0 + 0.4))
    bm_box(bm, (0, a + 0.2, PZ + DOOR_Z1 + 0.45), (3.8, 0.6, 0.9))
    new_obj('Tier1_Entrance', mesh_from_bm('entrance', bm, ['stone_plain', 'window']))
    # bronze frieze band, stepped cornice, terrace, parapet
    bm = bmesh.new()
    bm_poly_ring(bm, 4, 13.62, 12.6, PZ + 55.0, PZ + 55.9, mat=1)
    bm_poly_ring(bm, 4, 13.9, 12.0, PZ + 55.9, PZ + 56.3)
    bm_poly_ring(bm, 4, 14.35, 12.0, PZ + 56.3, PZ + 56.9)
    bm_poly_ring(bm, 4, 14.6, 0, PZ + 56.9, PZ + 57.5)
    bm_poly_ring(bm, 4, 14.5, 14.0, PZ + 57.5, PZ + 58.4)
    for sx in (-1, 1):
        for sy in (-1, 1):
            bm_box(bm, (sx * 13.9, sy * 13.9, PZ + 58.8), (1.5, 1.5, 0.8))
    new_obj('Tier1_Cornice_Parapet', mesh_from_bm('cornice1', bm, ['stone_plain', 'roof']))
    pts = []
    for f in faces_poly(4, 14.5):
        x = -f[3] + 1.6
        while x < f[3] - 1.4:
            p, r = face_point(f, x / f[3], 0.25, PZ + 58.8)
            pts.append((p, r, (0.9, 0.5, 0.8), rng.random()))
            x += 1.7
    points_obj('Tier1_Merlons', T_MERLON, pts, 'merlons')
    # four corner Tritons (bronze): linked duplicates of one mesh
    bm = bmesh.new()
    triton_mesh(bm)
    me = mesh_from_bm('triton', bm, ['bronze'], smooth=True)
    for k, (sx, sy) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))):
        new_obj('Triton_%d' % k, me, loc=(sx * 13.9, sy * 13.9, PZ + 59.2),
                rot=(0, 0, math.atan2(sy, sx)), scale=(1.25, 1.25, 1.25))


# ================================================================ STAGE 05
T2_Z0, T2_H, T2_A0, T2_A1 = 57.5, 27.5, 7.0, 5.0


def t2_a(zr):
    return T2_A0 - (T2_A0 - T2_A1) * zr / T2_H


def prof_t2(fi, zc, half):
    zr = zc - PZ - T2_Z0
    if 1.4 <= zr <= 26.0:
        return [(-1, -0.62, 0), (-0.62, -0.24, 0.55), (-0.24, 0.24, 0), (0.24, 0.62, 0.55), (0.62, 1, 0)]
    return [(-1, 1, 0)]


def stage05_tier2():
    begin_stage(5, '05_tier2')
    rows = [3.0 + 3.1 * i for i in range(8)]
    ri = 0
    for ci, (z0, z1) in enumerate(course_heights(PZ + T2_Z0, PZ + T2_Z0 + T2_H, 0.95, 1.2)):
        pts = course_points(faces_poly(8, t2_a(z0 - PZ - T2_Z0)), z0, z1 - z0, 1.4, prof_t2, ci, 1.5, bond=False)
        points_obj('Tier2_Course_%02d' % ci, T_BLOCK, pts, 'blocks')
        while ri < len(rows) and PZ + T2_Z0 + rows[ri] + 0.6 <= z1:
            zr = rows[ri]
            wp = []
            for f in faces_poly(8, t2_a(zr)):
                for uc in (-0.43, 0.43):
                    p, r = face_point(f, uc, 0.55 - 0.02, PZ + T2_Z0 + zr)
                    wp.append((p, r, (0.5, 0.16, 0.95), rng.random()))
            points_obj('Tier2_Windows_Row_%02d' % ri, T_WINDOW, wp, 'windows')
            ri += 1
    top = PZ + T2_Z0 + T2_H
    bm = bmesh.new()
    bm_poly_ring(bm, 8, 5.14, 4.0, top - 0.8, top, mat=1)
    bm_poly_ring(bm, 8, 5.4, 3.6, top, top + 0.4)
    bm_poly_ring(bm, 8, 5.8, 3.6, top + 0.4, top + 0.9)
    bm_poly_ring(bm, 8, 6.0, 0, top + 0.9, top + 1.2)
    bm_poly_ring(bm, 8, 5.95, 5.6, top + 1.2, top + 2.1)
    new_obj('Tier2_Cornice_Parapet', mesh_from_bm('cornice2', bm, ['stone_plain', 'roof']))
    pts = []
    for f in faces_poly(8, 5.95):
        for k in range(3):
            u = -1 + (k + 0.5) * 2 / 3
            p, r = face_point(f, u * 0.92, 0.18, top + 2.45)
            pts.append((p, r, (0.75, 0.38, 0.7), rng.random()))
    points_obj('Tier2_Merlons', T_MERLON, pts, 'merlons')


# ================================================================ STAGE 06
T3_Z0 = T2_Z0 + T2_H + 1.2          # 86.2 (top of tier-2 cornice / terrace)
T3_PLINTH_TOP = 91.0
LANT_Z0, LANT_Z1 = 91.5, 98.3        # open lantern drum: floor + columns + entablature = 7.3 m
ROOF_TOP = 104.5


def prof_t3(fi, zc, half):
    zr = zc - PZ - T3_Z0
    if fi % 2 == 0 and 0.5 <= zr <= 4.2:
        return [(-1, -0.36, 0), (-0.36, 0.36, 0.3), (0.36, 1, 0)]
    return [(-1, 1, 0)]


def stage06_tier3():
    begin_stage(6, '06_tier3_lantern')
    for ci, (z0, z1) in enumerate(course_heights(PZ + T3_Z0, PZ + T3_PLINTH_TOP, 0.85, 1.05)):
        pts = course_points(faces_poly(16, 3.6), z0, z1 - z0, 0.9, prof_t3, ci, 1.2, bond=False)
        points_obj('Tier3_Course_%02d' % ci, T_BLOCK, pts, 'blocks')
    wp = []
    for fi, f in enumerate(faces_poly(16, 3.6)):
        if fi % 2 == 0:
            p, r = face_point(f, 0.0, 0.28, PZ + T3_Z0 + 2.4)
            wp.append((p, r, (0.32, 0.12, 0.7), rng.random()))
    points_obj('Tier3_Windows', T_WINDOW, wp, 'windows')
    bm = bmesh.new()
    bm_cyl(bm, (0, 0, PZ + T3_PLINTH_TOP), 4.05, 4.05, LANT_Z0 - T3_PLINTH_TOP, 40)
    bm_cyl(bm, (0, 0, PZ + T3_PLINTH_TOP - 0.3), 3.75, 4.05, 0.3, 40)
    new_obj('Lantern_Floor', mesh_from_bm('lantern_floor', bm, ['stone_plain']))
    bm = bmesh.new()
    hcol = 5.8
    bm_cyl(bm, (0, 0, 0), 0.42, 0.42, 0.28, 12)
    bm_cyl(bm, (0, 0, 0.28), 0.3, 0.25, hcol - 0.63, 14)
    bm_cyl(bm, (0, 0, hcol - 0.35), 0.26, 0.4, 0.2, 12)
    bm_box(bm, (0, 0, hcol - 0.075), (0.85, 0.85, 0.15))
    tcol = template_obj('T_column', mesh_from_bm('column', bm, ['stone_plain']))
    pts = []
    for k in range(8):
        ang = 2 * PI * (k + 0.5) / 8
        pts.append(((3.3 * math.cos(ang), 3.3 * math.sin(ang), PZ + LANT_Z0), ang, (1, 1, 1), rng.random()))
    points_obj('Lantern_Columns', tcol, pts, 'columns')
    bm = bmesh.new()
    ent0 = LANT_Z0 + hcol
    bm_poly_ring(bm, 40, 3.85, 2.85, PZ + ent0, PZ + LANT_Z1 - 0.25, 0)
    bm_poly_ring(bm, 40, 4.1, 2.85, PZ + LANT_Z1 - 0.25, PZ + LANT_Z1, 0)
    new_obj('Lantern_Entablature', mesh_from_bm('entablature', bm, ['stone_plain']))
    bm = bmesh.new()                                      # green-bronze conical roof
    prof = [(4.45, PZ + LANT_Z1), (4.45, PZ + LANT_Z1 + 0.3), (4.15, PZ + LANT_Z1 + 0.32)]
    for i in range(1, 13):
        t = i / 12
        prof.append((4.15 * (1 - t) ** 1.12 + 0.55 * t, PZ + LANT_Z1 + 0.32 + (ROOF_TOP - LANT_Z1 - 0.32) * t))
    bm_lathe(bm, prof, 40)
    new_obj('Lantern_Roof', mesh_from_bm('roof', bm, ['roof'], smooth=True))


# ================================================================ STAGE 07
def stage07_fire_mirror():
    begin_stage(7, '07_fire_mirror')
    z = PZ + LANT_Z0
    bm = bmesh.new()
    bm_cyl(bm, (0, -0.4, z), 0.35, 0.3, 0.5, 12)
    bm_cyl(bm, (0, -0.4, z + 0.5), 0.6, 1.25, 0.75, 20)
    bm_seg(bm, (0, 2.15, z), (0, 2.25, z + 1.2), 0.18, 0.15, 8)
    new_obj('Brazier', mesh_from_bm('brazier', bm, ['bronze']))
    bm = bmesh.new()                                      # flame tongues (emissive)
    for k in range(9):
        ang = rng.uniform(0, 2 * PI)
        r = rng.uniform(0.0, 0.55)
        hh = rng.uniform(1.4, 3.1)
        base = V((r * math.cos(ang), -0.4 + r * math.sin(ang), z + 1.0))
        tip = base + V((rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), hh))
        bm_seg(bm, base, tip, rng.uniform(0.3, 0.55), 0.02, 10)
    for v in bm.verts:
        v.co += V((0.12 * noise.noise(v.co * 2.1), 0.12 * noise.noise(v.co * 2.1 + V((5, 0, 0))), 0))
    new_obj('Beacon_Fire', mesh_from_bm('fire', bm, ['fire'], smooth=True))
    bm = bmesh.new()                                      # glowing flame volume
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0,
                               matrix=Matrix.Translation((0, -0.4, z + 2.1)) @ Matrix.Diagonal((1.6, 1.6, 2.2, 1)))
    new_obj('Beacon_Glow_Volume', mesh_from_bm('fire_vol', bm, ['fire_vol']))
    # polished bronze mirror behind the fire, reflecting out to sea (-Y)
    rot = Matrix.Rotation(PI / 2 - math.radians(12), 4, 'X')
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=40, radius1=1.6, radius2=1.6,
                          depth=0.14, matrix=Matrix.Translation((0, 2.1, z + 2.6)) @ rot)
    new_obj('Bronze_Mirror', mesh_from_bm('mirror', bm, ['mirror']))
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=40, radius1=1.8, radius2=1.8,
                          depth=0.1, matrix=Matrix.Translation((0, 2.22, z + 2.62)) @ rot)
    new_obj('Mirror_Frame', mesh_from_bm('mirror_frame', bm, ['bronze']))


# ================================================================ STAGE 08
def statue_mesh(bm, mat=0):
    bm_box(bm, (-0.22, 0.08, 0.08), (0.24, 0.45, 0.16), mat=mat)
    bm_box(bm, (0.22, 0.08, 0.08), (0.24, 0.45, 0.16), mat=mat)
    bm_seg(bm, (-0.22, 0, 0.1), (-0.2, 0, 2.1), 0.17, 0.24, 10, mat)
    bm_seg(bm, (0.22, 0, 0.1), (0.2, 0.05, 2.1), 0.17, 0.24, 10, mat)
    bm_seg(bm, (0, 0, 0.9), (0, 0, 2.45), 0.5, 0.42, 14, mat)          # himation
    bm_sphere(bm, (0, 0, 2.95), 1.0, (0.47, 0.32, 0.72), 14, 10, mat)   # torso
    bm_seg(bm, (-0.56, 0, 3.5), (0.56, 0, 3.5), 0.17, 0.17, 10, mat)    # shoulders
    bm_seg(bm, (0, 0, 3.55), (0, 0, 3.85), 0.12, 0.12, 8, mat)
    bm_sphere(bm, (0, 0, 4.1), 0.27, (1, 1, 1.15), 12, 8, mat)          # head
    bm_sphere(bm, (0, 0.05, 3.92), 0.2, (1.0, 0.8, 0.9), 10, 6, mat)   # beard
    bm_seg(bm, (-0.6, 0, 3.45), (-0.72, 0.18, 2.35), 0.13, 0.1, 8, mat)   # lowered arm
    bm_seg(bm, (0.6, 0, 3.5), (0.9, 0.0, 4.95), 0.13, 0.1, 8, mat)       # raised arm
    bm_seg(bm, (0.95, 0, 0.6), (0.95, 0, 5.9), 0.05, 0.05, 6, mat)       # trident
    bm_seg(bm, (0.7, 0, 5.75), (1.2, 0, 5.75), 0.05, 0.05, 6, mat)
    for dx in (-0.25, 0.0, 0.25):
        bm_seg(bm, (0.95 + dx, 0, 5.75), (0.95 + dx, 0, 6.35), 0.045, 0.01, 6, mat)


def stage08_statue():
    begin_stage(8, '08_statue')
    bm = bmesh.new()
    bm_cyl(bm, (0, 0, PZ + ROOF_TOP), 0.8, 0.7, 0.6, 20)
    new_obj('Statue_Pedestal', mesh_from_bm('pedestal', bm, ['bronze']))
    bm = bmesh.new()
    statue_mesh(bm)
    new_obj('Statue_Poseidon', mesh_from_bm('statue', bm, ['bronze'], smooth=True),
            loc=(0, 0, PZ + ROOF_TOP + 0.6), rot=(0, 0, -PI / 2 + 0.35))


# ================================================================ STAGE 09
SHORE_Y = 700.0


def temple_template():
    coll = bpy.data.collections.new('T_temple')
    TEMPL.children.link(coll)
    bm = bmesh.new()
    W, Lg = 24.0, 46.0
    for k in range(3):
        bm_box(bm, (0, 0, 0.5 * k + 0.25), (W + 3 - k, Lg + 3 - k, 0.5))
    bm_box(bm, (0, 0, 1.5 + 5.0), (W - 9, Lg - 12, 10.0))                      # cella
    for i in range(6):
        for j in range(13):
            if 0 < i < 5 and 0 < j < 12:
                continue
            x = -W / 2 + 1.5 + i * (W - 3) / 5
            y = -Lg / 2 + 1.5 + j * (Lg - 3) / 12
            bm_cyl(bm, (x, y, 1.5), 0.75, 0.65, 9.5, 10)
    bm_box(bm, (0, 0, 11.0 + 0.9), (W, Lg, 1.8))                                 # entablature
    roof = [(-W / 2 - 0.3, -Lg / 2 - 0.3, 12.8), (W / 2 + 0.3, -Lg / 2 - 0.3, 12.8), (0, -Lg / 2 - 0.3, 16.6),
            (-W / 2 - 0.3, Lg / 2 + 0.3, 12.8), (W / 2 + 0.3, Lg / 2 + 0.3, 12.8), (0, Lg / 2 + 0.3, 16.6)]
    vs = [bm.verts.new(p) for p in roof]
    for f in ((0, 1, 2), (5, 4, 3), (1, 4, 5, 2), (3, 0, 2, 5), (0, 3, 4, 1)):
        bm.faces.new([vs[i] for i in f]).material_index = 1
    o = bpy.data.objects.new('T_temple_mesh', mesh_from_bm('temple', bm, ['marble', 'terracotta']))
    coll.objects.link(o)
    return coll


def stage09_causeway_city():
    begin_stage(9, '09_causeway_city')
    # Heptastadion causeway: embankment road from the island gate to the city shore
    secs = []
    y = 30.0
    while y <= SHORE_Y + 15:
        secs.append((y, PZ - (PZ - 3.0) * smooth01((y - 30) / 90.0)))
        y += 8.0
    verts, faces = [], []
    for (y, zt) in secs:
        verts += [(GATE_X - 13, y, -5), (GATE_X - 8, y, zt), (GATE_X + 8, y, zt), (GATE_X + 13, y, -5)]
    for i in range(len(secs) - 1):
        a, b = 4 * i, 4 * (i + 1)
        faces += [(a, a + 1, b + 1, b), (a + 1, a + 2, b + 2, b + 1), (a + 2, a + 3, b + 3, b + 2)]
    new_obj('Heptastadion', mesh_from_pydata('causeway', verts, faces, ['stone_plain']))
    bm = bmesh.new()
    for i in range(len(secs) - 1):
        (ya, za), (yb, zb) = secs[i], secs[i + 1]
        for sx in (-1, 1):
            xx = GATE_X + sx * 7.6
            bm_hexa(bm, [(xx - 0.35, ya, za), (xx + 0.35, ya, za), (xx + 0.35, yb, zb), (xx - 0.35, yb, zb),
                         (xx - 0.35, ya, za + 1.1), (xx + 0.35, ya, za + 1.1), (xx + 0.35, yb, zb + 1.1), (xx - 0.35, yb, zb + 1.1)])
    new_obj('Heptastadion_Parapets', mesh_from_bm('causeway_parapet', bm, ['stone_plain']))
    verts = [(-9000, SHORE_Y - 25, -3), (9000, SHORE_Y - 25, -3), (9000, SHORE_Y, 1.6), (-9000, SHORE_Y, 1.6),
             (9000, 9000, 1.6), (-9000, 9000, 1.6)]
    new_obj('Mainland', mesh_from_pydata('land', verts, [(0, 1, 2, 3), (3, 2, 4, 5)], ['land']))
    bm = bmesh.new()
    bm_box(bm, (100, SHORE_Y + 3, 0.2), (1900, 6, 4.4))
    new_obj('City_Quay', mesh_from_bm('quay', bm, ['stone_plain']))
    # city edge: low white Hellenistic houses on a Hippodamian grid (instanced)
    house = make_box_template('T_house', 'plaster', bottom=True)
    bm = bmesh.new()
    bm_box(bm, (0, 0, 0.42), (1, 1, 0.84))
    roof = [(-0.55, -0.55, 0.84), (0.55, -0.55, 0.84), (0.55, 0.55, 0.84), (-0.55, 0.55, 0.84), (0, -0.55, 1.08), (0, 0.55, 1.08)]
    vs = [bm.verts.new(p) for p in roof]
    for f in ((0, 1, 4), (2, 3, 5), (1, 2, 5, 4), (3, 0, 4, 5), (0, 3, 2, 1)):
        bm.faces.new([vs[i] for i in f]).material_index = 1
    house2 = template_obj('T_house_roof', mesh_from_bm('house_roof', bm, ['plaster', 'terracotta']))
    temple_spots = [(-260, SHORE_Y + 70), (210, SHORE_Y + 95), (520, SHORE_Y + 160), (-560, SHORE_Y + 210), (60, SHORE_Y + 330)]
    flat, pitched = [], []
    for gx in range(-30, 34):
        for gy in range(0, 26):
            cx, cy = gx * 34.0, SHORE_Y + 32 + gy * 30.0
            if abs(cx - GATE_X) < 40 and gy < 2:
                continue                                  # quay plaza at the causeway landing
            if any(abs(cx - tx) < 45 and abs(cy - ty) < 45 for tx, ty in temple_spots):
                continue
            dens = 1.0 - 0.55 * (abs(cx) / 1100.0) - 0.25 * gy / 26
            if rng.random() > dens:
                continue
            for k in range(rng.randint(1, 3)):
                w, d = rng.uniform(8, 18), rng.uniform(7, 16)
                h = rng.uniform(4.5, 11) * (1.25 if rng.random() < 0.1 else 1.0)
                p = (cx + rng.uniform(-8, 8), cy + rng.uniform(-6, 6), 1.5)
                item = (p, rng.uniform(-0.03, 0.03), (w, d, h), rng.random())
                (pitched if rng.random() < 0.22 else flat).append(item)
    points_obj('City_Houses_Flat', house, flat, 'houses')
    points_obj('City_Houses_Roofed', house2, pitched, 'houses')
    tcoll = temple_template()
    for k, (tx, ty) in enumerate(temple_spots):
        e = new_obj('City_Temple_%d' % k, None, loc=(tx, ty, 1.5), rot=(0, 0, rng.choice((0, PI / 2)) + rng.uniform(-0.05, 0.05)),
                    scale=(1.0 if k else 1.3,) * 3)
        e.instance_type = 'COLLECTION'
        e.instance_collection = tcoll
    verts, faces = [], []                                 # distant low hills
    nx, ny = 70, 26
    for j in range(ny):
        for i in range(nx):
            x = -9000 + i * 18000 / (nx - 1)
            y = 4200 + j * 5000 / (ny - 1)
            h = max(0.0, (fbm(x * 0.0006, y * 0.0006, 2.0, 5) + 0.3)) * 260 * smooth01((y - 4200) / 2500)
            verts.append((x, y, h))
    for j in range(ny - 1):
        for i in range(nx - 1):
            a = j * nx + i
            faces.append((a, a + 1, a + nx + 1, a + nx))
    new_obj('Distant_Hills', mesh_from_pydata('hills', verts, faces, ['hills'], smooth=True))


# ================================================================ STAGE 10
def ship_template():
    coll = bpy.data.collections.new('T_ship')
    TEMPL.children.link(coll)
    Lh, Bh, Dh = 27.0, 3.3, 2.3
    N, M = 28, 10
    verts, faces = [], []
    for i in range(N + 1):
        t = i / N
        s = abs(2 * t - 1)
        w = Bh * max(0.0, 1 - s ** 2.2) ** 0.5
        sheer = 1.4 * s ** 2.6
        d = Dh * (0.3 + 0.7 * max(0.0, 1 - s ** 3))
        for j in range(M + 1):
            ph = -PI / 2 + PI * j / M
            verts.append(((t - 0.5) * Lh, w * math.sin(ph), -d * math.cos(ph) + sheer + Dh - 1.0))
    for i in range(N):
        for j in range(M):
            a = i * (M + 1) + j
            faces.append((a, a + M + 1, a + M + 2, a + 1))
        a, b = i * (M + 1), (i + 1) * (M + 1)
        faces.append((a + M, b + M, b, a))       # deck
    hull = bpy.data.objects.new('T_ship_hull', mesh_from_pydata('hull', verts, faces, ['wood'], smooth=True))
    coll.objects.link(hull)
    bm = bmesh.new()
    top = Dh - 1.0
    bm_seg(bm, (0, 0, top - 0.5), (0, 0, top + 15), 0.2, 0.12, 8)                 # single mast
    bm_seg(bm, (0.35, -6.5, top + 13.4), (0.35, 6.5, top + 13.4), 0.1, 0.1, 6)     # yard
    pts = [V((Lh / 2 - 0.2, 0, top + 1.2))]                                          # curled stern post
    for k in range(1, 8):
        a = k / 7 * PI * 1.1
        pts.append(V((Lh / 2 + 1.3 * math.sin(a), 0, top + 1.2 + 2.2 * (1 - math.cos(a)) * 0.8)))
    for k in range(7):
        bm_seg(bm, pts[k], pts[k + 1], 0.32 - k * 0.03, 0.29 - k * 0.03, 8)
    bm_seg(bm, (-Lh / 2 + 0.3, 0, top + 0.5), (-Lh / 2 - 1.6, 0, top + 2.4), 0.25, 0.12, 8)   # prow
    bm_seg(bm, (-Lh / 2 + 0.5, 0, top - 1.2), (-Lh / 2 - 2.2, 0, top - 1.1), 0.3, 0.1, 6)     # ram
    for k in range(13):
        x = -9 + k * 1.5
        for sy in (-1, 1):
            bm_seg(bm, (x, sy * 3.0, top + 0.1), (x - 0.6, sy * 7.0, 0.1), 0.05, 0.05, 4)       # oars
    for sy in (-1, 1):
        bm_seg(bm, (Lh / 2 - 3, sy * 2.6, top + 1.2), (Lh / 2 + 0.5, sy * 3.6, -0.6), 0.09, 0.15, 6)
    rig = bpy.data.objects.new('T_ship_rig', mesh_from_bm('ship_rig', bm, ['wood_dark']))
    coll.objects.link(rig)
    verts, faces = [], []                                 # billowing square sail
    nu, nv = 10, 9
    for j in range(nv + 1):
        for i in range(nu + 1):
            u, v = i / nu, j / nv
            y = (u - 0.5) * 12.4
            z = top + 13.2 - v * 10.4
            x = 0.6 - 1.7 * math.sin(PI * u) * (0.35 + 0.65 * math.sin(PI * min(1.0, v * 0.9 + 0.1)))
            verts.append((x, y, z))
    for j in range(nv):
        for i in range(nu):
            a = j * (nu + 1) + i
            faces.append((a, a + 1, a + nu + 2, a + nu + 1))
    sail = bpy.data.objects.new('T_ship_sail', mesh_from_pydata('sail', verts, faces, ['sail'], smooth=True))
    coll.objects.link(sail)
    return coll


def figure_template():
    bm = bmesh.new()
    bm_cyl(bm, (0, 0, 0), 0.26, 0.17, 1.38, 8)
    bm_sphere(bm, (0, 0, 1.52), 0.12, (1, 1, 1.1), 8, 6)
    bm_seg(bm, (-0.2, 0, 1.3), (0.2, 0, 1.3), 0.07, 0.07, 6)
    return template_obj('T_figure', mesh_from_bm('figure', bm, ['figure'], smooth=True))


def stage10_harbour():
    begin_stage(10, '10_harbour')
    me = mesh_from_pydata('water', [(-20000, -20000, 0), (20000, -20000, 0), (20000, 20000, 0), (-20000, 20000, 0)],
                          [(0, 1, 2, 3)], ['water'])
    new_obj('Harbour_Water', me)
    # foam where waves break on the island shore and around the boulders
    step = 1.25
    x0, y0, nx, ny = -132.0, -102.0, 214, 170
    cells = {}
    for (bx, by, bs) in BOULDERS:
        cells.setdefault((int(bx // 12), int(by // 12)), []).append((bx, by, bs))
    vals = []
    for j in range(ny):
        for i in range(nx):
            x, y = x0 + i * step, y0 + j * step
            h = island_h(x, y)
            f = math.exp(-((h + 0.2) / 1.3) ** 2) if h < 2.5 else 0.0
            cx, cy = int(x // 12), int(y // 12)
            for ddx in (-1, 0, 1):
                for ddy in (-1, 0, 1):
                    for (bx, by, bs) in cells.get((cx + ddx, cy + ddy), ()):
                        dd = math.hypot(x - bx, y - by) - bs * 0.9
                        if dd < 4.0:
                            f = max(f, math.exp(-(max(dd, 0.0) / 1.6) ** 2) * 0.9)
            if h > 0.6:
                f *= max(0.0, 1 - (h - 0.6) / 0.8)
            vals.append(f)
    verts, faces, fattr, remap = [], [], [], {}

    def vid(k):
        if k not in remap:
            remap[k] = len(verts)
            i, j = k % nx, k // nx
            verts.append((x0 + i * step, y0 + j * step, 0.06))
            fattr.append(vals[k])
        return remap[k]
    for j in range(ny - 1):
        for i in range(nx - 1):
            a = j * nx + i
            q = (a, a + 1, a + nx + 1, a + nx)
            if max(vals[k] for k in q) > 0.04:
                faces.append(tuple(vid(k) for k in q))
    me = mesh_from_pydata('foam', verts, faces, ['foam'], smooth=True)
    at = me.attributes.new('foam', 'FLOAT', 'POINT')
    at.data.foreach_set('value', fattr)
    new_obj('Shore_Foam', me)
    # ancient ships: hull + single mast + square sail (collection instances)
    sc = ship_template()
    ships = [(94, -132, 1.1, 1.0), (-150, -190, -0.5, 0.85), (230, 40, 1.3, 0.9), (-210, 120, 2.0, 0.8),
             (150, 300, 1.55, 1.0), (-70, 330, 1.7, 0.9), (250, 520, 1.4, 0.8), (-180, 520, 1.6, 0.75),
             (10, -320, 0.1, 1.1)]
    for k, (x, y, hdg, s) in enumerate(ships):
        e = new_obj('Ship_%d' % k, None, loc=(x, y, 0), rot=(0, rng.uniform(-0.02, 0.02), hdg), scale=(s, s, s))
        e.instance_type = 'COLLECTION'
        e.instance_collection = sc
        COUNTS['ships'] += 1
    # tiny white figures on the platform, ramp and wall-walk
    tf = figure_template()
    pts = []
    while len(pts) < 34:
        x, y = rng.uniform(-55, 55), rng.uniform(-25, 25)
        if abs(x) < 17 and abs(y) < 17 or (0 < x < 46 and 16 < y < 25):
            continue
        pts.append(((x, y, PZ), rng.uniform(0, 2 * PI), (1, 1, rng.uniform(0.92, 1.08)), rng.random()))
    for k in range(14):
        x = rng.uniform(8, 42)
        z = PZ + 12.0 * (44 - x) / 38
        pts.append(((x, rng.uniform(19, 22), z), rng.choice((0.0, PI)) + rng.uniform(-0.3, 0.3), (1, 1, 1), rng.random()))
    for k in range(12):
        f = faces_rect(60, 30)[rng.randrange(4)]
        p, r = face_point(f, rng.uniform(-0.8, 0.8), 1.6, PZ + EH)
        pts.append((p, r, (1, 1, 1), rng.random()))
    for k in range(4):
        pts.append(((rng.uniform(-3, 5), rng.uniform(16, 22), PZ + 12.0), rng.uniform(0, 6.28), (1, 1, 1), rng.random()))
    points_obj('Figures', tf, pts, 'figures')


# ================================================================ STAGE 11: shader helpers
def _n(nt, typ, **kw):
    n = nt.nodes.new(typ)
    for k, v in kw.items():
        setattr(n, k, v)
    return n


def _l(nt, a, b):
    nt.links.new(a, b)


def _in(nt, sock, val):
    if isinstance(val, bpy.types.NodeSocket):
        nt.links.new(val, sock)
    else:
        sock.default_value = val


def math_(nt, op, a, b=0.0, clamp=False):
    n = _n(nt, 'ShaderNodeMath', operation=op, use_clamp=clamp)
    _in(nt, n.inputs[0], a)
    _in(nt, n.inputs[1], b)
    return n.outputs[0]


def vmath(nt, op, a, b=(0, 0, 0)):
    n = _n(nt, 'ShaderNodeVectorMath', operation=op)
    _in(nt, n.inputs[0], a)
    _in(nt, n.inputs[1], b)
    return n.outputs['Value'] if op in ('DOT_PRODUCT', 'LENGTH', 'DISTANCE') else n.outputs['Vector']


def maprange(nt, val, fmin, fmax, tmin=0.0, tmax=1.0, smooth=True):
    n = _n(nt, 'ShaderNodeMapRange', interpolation_type='SMOOTHSTEP' if smooth else 'LINEAR', clamp=True)
    _in(nt, n.inputs['Value'], val)
    n.inputs['From Min'].default_value = fmin
    n.inputs['From Max'].default_value = fmax
    n.inputs['To Min'].default_value = tmin
    n.inputs['To Max'].default_value = tmax
    return n.outputs['Result']


def _rgba(c):
    return (*c, 1.0) if isinstance(c, tuple) and len(c) == 3 else c


def mixc(nt, fac, a, b, blend='MIX'):
    n = _n(nt, 'ShaderNodeMix', data_type='RGBA', blend_type=blend)
    _in(nt, n.inputs[0], fac)
    cs = [s for s in n.inputs if s.type == 'RGBA']
    _in(nt, cs[0], _rgba(a))
    _in(nt, cs[1], _rgba(b))
    return [s for s in n.outputs if s.type == 'RGBA'][0]


def ramp(nt, fac, stops):
    n = _n(nt, 'ShaderNodeValToRGB')
    _in(nt, n.inputs[0], fac)
    el = n.color_ramp.elements
    while len(el) < len(stops):
        el.new(0.5)
    for e, (p, c) in zip(el, stops):
        e.position = p
        e.color = _rgba(c)
    return n.outputs['Color']


def attr(nt, name, kind='GEOMETRY'):
    return _n(nt, 'ShaderNodeAttribute', attribute_type=kind, attribute_name=name)


def noise_tex(nt, vec, scale, detail=4.0, rough=0.5):
    n = _n(nt, 'ShaderNodeTexNoise')
    if vec is not None:
        _l(nt, vec, n.inputs['Vector'])
    n.inputs['Scale'].default_value = scale
    n.inputs['Detail'].default_value = detail
    n.inputs['Roughness'].default_value = rough
    return n


def _gray(nt, val):
    c = _n(nt, 'ShaderNodeCombineColor')
    for i in range(3):
        _l(nt, val, c.inputs[i])
    return c.outputs[0]


def new_mat(name):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = _n(nt, 'ShaderNodeOutputMaterial')
    return m, nt, out


def principled(nt, out, color, rough=0.6, metal=0.0, normal=None, emis=None, emis_str=0.0):
    b = _n(nt, 'ShaderNodeBsdfPrincipled')
    _in(nt, b.inputs['Base Color'], _rgba(color))
    _in(nt, b.inputs['Roughness'], rough)
    _in(nt, b.inputs['Metallic'], metal)
    if normal is not None:
        _l(nt, normal, b.inputs['Normal'])
    if emis is not None:
        _in(nt, b.inputs['Emission Color'], _rgba(emis))
        _in(nt, b.inputs['Emission Strength'], emis_str)
    _l(nt, b.outputs[0], out.inputs['Surface'])
    return b


def mat_stone(name, inst):
    """Pale limestone: per-block tint, mortar joints, streaks, dirt toward base/waterline."""
    m, nt, out = new_mat(name)
    pos = _n(nt, 'ShaderNodeNewGeometry').outputs['Position']
    sep = _n(nt, 'ShaderNodeSeparateXYZ')
    _l(nt, pos, sep.inputs[0])
    z = sep.outputs['Z']
    if inst:
        var = attr(nt, 'bvar', 'INSTANCER').outputs['Fac']
        scl = attr(nt, 'scl', 'INSTANCER').outputs['Vector']
        lp = attr(nt, 'lp', 'GEOMETRY').outputs['Vector']
        d = vmath(nt, 'MULTIPLY', vmath(nt, 'MINIMUM', lp, vmath(nt, 'SUBTRACT', (1, 1, 1), lp)), scl)
        s = _n(nt, 'ShaderNodeSeparateXYZ')
        _l(nt, d, s.inputs[0])
        dx, dy, dz = s.outputs['X'], s.outputs['Y'], s.outputs['Z']
        mn = math_(nt, 'MINIMUM', math_(nt, 'MINIMUM', dx, dy), dz)
        mx = math_(nt, 'MAXIMUM', math_(nt, 'MAXIMUM', dx, dy), dz)
        mid = math_(nt, 'SUBTRACT', math_(nt, 'SUBTRACT', math_(nt, 'ADD', math_(nt, 'ADD', dx, dy), dz), mn), mx)
        joint = maprange(nt, mid, 0.02, 0.075, 1.0, 0.0)
    else:
        var = noise_tex(nt, pos, 0.35, 2.0).outputs['Fac']
        joint = None
    col = ramp(nt, var, [(0.0, (0.56, 0.46, 0.33)), (0.4, (0.74, 0.65, 0.50)), (0.75, (0.83, 0.76, 0.62)), (1.0, (0.90, 0.84, 0.72))])
    mott = maprange(nt, noise_tex(nt, pos, 0.9, 6.0, 0.6).outputs['Fac'], 0.3, 0.7, 0.82, 1.08, False)
    col = mixc(nt, 1.0, col, _gray(nt, mott), 'MULTIPLY')
    sv = vmath(nt, 'MULTIPLY', pos, (1.6, 1.6, 0.06))                  # vertical weathering streaks
    streak = maprange(nt, noise_tex(nt, sv, 1.0, 3.0).outputs['Fac'], 0.45, 0.75, 0.0, 0.22)
    col = mixc(nt, streak, col, (0.33, 0.29, 0.23))
    dn = noise_tex(nt, pos, 0.25, 4.0).outputs['Fac']                 # dirtier toward the base
    dirt = math_(nt, 'MULTIPLY', maprange(nt, z, PZ - 2.0, PZ + 34.0, 0.62, 0.0), maprange(nt, dn, 0.3, 0.7, 0.55, 1.2, False))
    col = mixc(nt, dirt, col, (0.30, 0.26, 0.20))
    wet = maprange(nt, z, 0.4, 4.5, 0.85, 0.0)                         # dark near the waterline
    col = mixc(nt, wet, col, (0.10, 0.11, 0.08))
    normal = None
    if joint is not None:
        col = mixc(nt, math_(nt, 'MULTIPLY', joint, 0.75), col, (0.22, 0.19, 0.15))
        bump = _n(nt, 'ShaderNodeBump')
        bump.inputs['Strength'].default_value = 0.35
        bump.inputs['Distance'].default_value = 0.04
        _l(nt, math_(nt, 'SUBTRACT', 1.0, joint), bump.inputs['Height'])
        normal = bump.outputs['Normal']
    principled(nt, out, col, 0.82, 0.0, normal)
    return m


def mat_simple(name, color, rough=0.6, metal=0.0, noise_amt=0.0, noise_scale=1.0):
    m, nt, out = new_mat(name)
    col = color
    if noise_amt:
        pos = _n(nt, 'ShaderNodeNewGeometry').outputs['Position']
        f = maprange(nt, noise_tex(nt, pos, noise_scale, 5.0).outputs['Fac'], 0.3, 0.7, 1 - noise_amt, 1 + noise_amt, False)
        col = mixc(nt, 1.0, color, _gray(nt, f), 'MULTIPLY')
    principled(nt, out, col, rough, metal)
    return m


def build_materials():
    M = {}
    M['stone_block'] = mat_stone('Stone_Blocks', True)
    M['stone_plain'] = mat_stone('Stone_Plain', False)
    m, nt, out = new_mat('Window')        # dark openings; some glow warm at dusk
    glow = _n(nt, 'ShaderNodeValue', name='glow', label='glow')
    glow.outputs[0].default_value = 0.0
    sel = math_(nt, 'GREATER_THAN', attr(nt, 'bvar', 'INSTANCER').outputs['Fac'], 0.74)
    principled(nt, out, (0.02, 0.016, 0.012), 0.9, 0.0, None, (1.0, 0.45, 0.15), math_(nt, 'MULTIPLY', glow.outputs[0], sel))
    M['window'] = m
    m, nt, out = new_mat('Bronze_Patina')
    pos = _n(nt, 'ShaderNodeNewGeometry').outputs['Position']
    f = maprange(nt, noise_tex(nt, pos, 2.6, 6.0, 0.6).outputs['Fac'], 0.42, 0.62)
    col = mixc(nt, f, (0.55, 0.36, 0.16), (0.22, 0.52, 0.42))
    principled(nt, out, col, maprange(nt, f, 0, 1, 0.3, 0.6, False), maprange(nt, f, 0, 1, 0.95, 0.15, False))
    M['bronze'] = m
    m, nt, out = new_mat('Roof_GreenBronze')
    pos = _n(nt, 'ShaderNodeNewGeometry').outputs['Position']
    col = ramp(nt, noise_tex(nt, pos, 1.8, 5.0).outputs['Fac'], [(0.3, (0.10, 0.27, 0.25)), (0.7, (0.24, 0.47, 0.40))])
    principled(nt, out, col, 0.42, 0.55)
    M['roof'] = m
    M['mirror'] = mat_simple('Polished_Bronze_Mirror', (0.98, 0.72, 0.42), 0.06, 1.0)
    m, nt, out = new_mat('Beacon_Fire')
    gen = _n(nt, 'ShaderNodeTexCoord').outputs['Generated']
    sg = _n(nt, 'ShaderNodeSeparateXYZ')
    _l(nt, gen, sg.inputs[0])
    col = ramp(nt, sg.outputs['Z'], [(0.0, (1.0, 0.85, 0.45)), (0.45, (1.0, 0.45, 0.08)), (1.0, (0.8, 0.12, 0.02))])
    strength = _n(nt, 'ShaderNodeValue', name='fire_strength', label='fire_strength')
    strength.outputs[0].default_value = 60.0
    em = _n(nt, 'ShaderNodeEmission')
    _l(nt, col, em.inputs['Color'])
    _l(nt, strength.outputs[0], em.inputs['Strength'])
    _l(nt, em.outputs[0], out.inputs['Surface'])
    M['fire'] = m
    m, nt, out = new_mat('Beacon_Glow_Volume')
    vol = _n(nt, 'ShaderNodeVolumePrincipled')
    vol.inputs['Density'].default_value = 0.04
    vol.inputs['Emission Color'].default_value = (1.0, 0.5, 0.15, 1)
    vstr = _n(nt, 'ShaderNodeValue', name='fire_vol', label='fire_vol')
    vstr.outputs[0].default_value = 3.0
    _l(nt, vstr.outputs[0], vol.inputs['Emission Strength'])
    _l(nt, vol.outputs[0], out.inputs['Volume'])
    M['fire_vol'] = m
    m, nt, out = new_mat('Island_Rock')
    pos = _n(nt, 'ShaderNodeNewGeometry').outputs['Position']
    sep = _n(nt, 'ShaderNodeSeparateXYZ')
    _l(nt, pos, sep.inputs[0])
    n1 = noise_tex(nt, pos, 0.35, 8.0, 0.65).outputs['Fac']
    col = ramp(nt, n1, [(0.3, (0.045, 0.04, 0.042)), (0.55, (0.12, 0.105, 0.105)), (0.78, (0.24, 0.21, 0.2))])
    alg = math_(nt, 'MULTIPLY', maprange(nt, sep.outputs['Z'], -0.2, 1.6), maprange(nt, sep.outputs['Z'], 1.6, 2.6, 1.0, 0.0))
    col = mixc(nt, math_(nt, 'MULTIPLY', alg, 0.6), col, (0.08, 0.1, 0.04))
    wet = maprange(nt, sep.outputs['Z'], 0.0, 2.5, 1.0, 0.0)
    col = mixc(nt, math_(nt, 'MULTIPLY', wet, 0.6), col, (0.03, 0.03, 0.03))
    vor = _n(nt, 'ShaderNodeTexVoronoi')
    _l(nt, pos, vor.inputs['Vector'])
    vor.inputs['Scale'].default_value = 0.6
    bump = _n(nt, 'ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.6
    _l(nt, math_(nt, 'ADD', vor.outputs['Distance'], math_(nt, 'MULTIPLY', n1, 0.8)), bump.inputs['Height'])
    principled(nt, out, col, maprange(nt, wet, 0, 1, 0.85, 0.25, False), 0.0, bump.outputs['Normal'])
    M['rock'] = m
    M['seabed'] = mat_simple('Seabed', (0.05, 0.06, 0.05), 0.9)
    m, nt, out = new_mat('Harbour_Water')
    pos = _n(nt, 'ShaderNodeNewGeometry').outputs['Position']
    w1 = noise_tex(nt, vmath(nt, 'MULTIPLY', pos, (0.035, 0.09, 0.05)), 1.0, 7.0, 0.6).outputs['Fac']
    w2 = noise_tex(nt, vmath(nt, 'MULTIPLY', pos, (0.6, 1.1, 0.6)), 1.0, 3.0, 0.5).outputs['Fac']
    bump = _n(nt, 'ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.5
    bump.inputs['Distance'].default_value = 1.0
    _l(nt, math_(nt, 'ADD', w1, math_(nt, 'MULTIPLY', w2, 0.35)), bump.inputs['Height'])
    col = mixc(nt, w1, (0.003, 0.030, 0.050), (0.006, 0.055, 0.065))
    principled(nt, out, col, 0.16, 0.0, bump.outputs['Normal'])
    M['water'] = m
    m, nt, out = new_mat('Shore_Foam')
    pos = _n(nt, 'ShaderNodeNewGeometry').outputs['Position']
    fa = attr(nt, 'foam').outputs['Fac']
    nf = noise_tex(nt, pos, 0.45, 6.0, 0.7).outputs['Fac']
    mask = maprange(nt, math_(nt, 'MULTIPLY', fa, math_(nt, 'ADD', nf, 0.25)), 0.35, 0.75, 0.0, 1.0)
    bs = _n(nt, 'ShaderNodeBsdfPrincipled')
    bs.inputs['Base Color'].default_value = (0.9, 0.92, 0.9, 1)
    bs.inputs['Roughness'].default_value = 0.6
    tr = _n(nt, 'ShaderNodeBsdfTransparent')
    mx = _n(nt, 'ShaderNodeMixShader')
    _l(nt, mask, mx.inputs[0])
    _l(nt, tr.outputs[0], mx.inputs[1])
    _l(nt, bs.outputs[0], mx.inputs[2])
    _l(nt, mx.outputs[0], out.inputs['Surface'])
    M['foam'] = m
    m, nt, out = new_mat('Courtyard_Paving')
    pos = _n(nt, 'ShaderNodeNewGeometry').outputs['Position']
    br = _n(nt, 'ShaderNodeTexBrick')
    _l(nt, pos, br.inputs['Vector'])
    br.inputs['Scale'].default_value = 0.35
    br.inputs['Color1'].default_value = (0.62, 0.55, 0.44, 1)
    br.inputs['Color2'].default_value = (0.52, 0.46, 0.37, 1)
    br.inputs['Mortar'].default_value = (0.25, 0.22, 0.18, 1)
    br.inputs['Mortar Size'].default_value = 0.015
    principled(nt, out, br.outputs['Color'], 0.85)
    M['paving'] = m
    m, nt, out = new_mat('City_Plaster')
    col = ramp(nt, attr(nt, 'bvar', 'INSTANCER').outputs['Fac'],
               [(0.0, (0.70, 0.64, 0.54)), (0.5, (0.86, 0.82, 0.74)), (1.0, (0.92, 0.89, 0.83))])
    principled(nt, out, col, 0.85)
    M['plaster'] = m
    M['marble'] = mat_simple('Temple_Marble', (0.88, 0.85, 0.79), 0.45, 0.0, 0.08, 0.5)
    M['terracotta'] = mat_simple('Terracotta', (0.45, 0.17, 0.08), 0.7, 0.0, 0.15, 0.8)
    M['land'] = mat_simple('Mainland_Sand', (0.40, 0.34, 0.22), 0.95, 0.0, 0.35, 0.012)
    M['hills'] = mat_simple('Hills', (0.46, 0.42, 0.42), 0.95, 0.0, 0.1, 0.002)
    M['wood'] = mat_simple('Hull_Wood', (0.30, 0.17, 0.065), 0.55, 0.0, 0.2, 0.6)
    M['wood_dark'] = mat_simple('Dark_Wood', (0.13, 0.08, 0.04), 0.7)
    m, nt, out = new_mat('Sail_Linen')
    gen = _n(nt, 'ShaderNodeTexCoord').outputs['Generated']
    sg = _n(nt, 'ShaderNodeSeparateXYZ')
    _l(nt, gen, sg.inputs[0])
    stripe = math_(nt, 'GREATER_THAN', math_(nt, 'SINE', math_(nt, 'MULTIPLY', sg.outputs['Y'], 44.0)), 0.72)
    col = mixc(nt, math_(nt, 'MULTIPLY', stripe, 0.9), (0.80, 0.72, 0.54), (0.42, 0.11, 0.05))
    principled(nt, out, col, 0.8)
    M['sail'] = m
    M['figure'] = mat_simple('Figures_White', (0.92, 0.9, 0.86), 0.8)
    for me in bpy.data.meshes:
        keys = me.get('mat_keys')
        if keys:
            me.materials.clear()
            for k in keys.split(','):
                me.materials.append(M[k])
    return M


SUN_OBJ = None
FIRE_LIGHT = None


def sun_vector(az_deg, el_deg):
    az, el = math.radians(az_deg), math.radians(el_deg)
    return V((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))


LIGHT_MODES = {
    'golden': dict(az=210, el=6.0, sun_e=9.0, sun_c=(1.0, 0.56, 0.26), sky=[
        (0.0, (1.0, 0.42, 0.12)), (0.2, (1.0, 0.60, 0.30)), (0.45, (0.86, 0.68, 0.54)),
        (0.72, (0.44, 0.52, 0.68)), (1.0, (0.16, 0.30, 0.60))],
        glow_c=(1.0, 0.56, 0.24), glow=(5.0, 8.0, 600.0), below=(0.30, 0.17, 0.09),
        cloud_lit=(1.0, 0.62, 0.32), cloud_dark=(0.78, 0.50, 0.40), cover=0.46, sky_str=0.62,
        haze=0.0001, haze_c=(1.0, 0.70, 0.42), fire=60.0, fire_vol=3.0, fire_light=90000.0,
        win=0.0, exposure=0.0),
    'dusk': dict(az=200, el=0.6, sun_e=0.9, sun_c=(1.0, 0.36, 0.14), sky=[
        (0.0, (0.95, 0.34, 0.10)), (0.05, (0.62, 0.28, 0.22)), (0.2, (0.22, 0.20, 0.32)), (1.0, (0.03, 0.05, 0.13))],
        glow_c=(1.0, 0.38, 0.12), glow=(1.6, 4.0, 120.0), below=(0.10, 0.06, 0.06),
        cloud_lit=(0.85, 0.36, 0.20), cloud_dark=(0.07, 0.07, 0.11), cover=0.5, sky_str=0.55,
        haze=0.0002, haze_c=(0.8, 0.62, 0.55), fire=220.0, fire_vol=14.0, fire_light=1400000.0,
        win=2.2, exposure=0.55),
}


def build_world(mode):
    """Procedural sky: warm gradient, sun glow + disc, projected cloud layer."""
    P = LIGHT_MODES[mode]
    w = bpy.data.worlds.new('Sky_' + mode)
    try:
        w.use_nodes = True
    except Exception:
        pass
    nt = w.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = _n(nt, 'ShaderNodeOutputWorld')
    geo = _n(nt, 'ShaderNodeNewGeometry')          # world-space view ray = -Incoming
    d = vmath(nt, 'NORMALIZE', vmath(nt, 'SUBTRACT', (0, 0, 0), geo.outputs['Incoming']))
    sp = _n(nt, 'ShaderNodeSeparateXYZ')
    _l(nt, d, sp.inputs[0])
    el = sp.outputs['Z']
    t = math_(nt, 'POWER', math_(nt, 'MAXIMUM', el, 0.0), 0.55)
    sky = ramp(nt, t, P['sky'])
    sky = mixc(nt, maprange(nt, el, -0.04, 0.0), P['below'], sky)
    sv = sun_vector(P['az'], P['el'])
    dot = math_(nt, 'MAXIMUM', vmath(nt, 'DOT_PRODUCT', d, tuple(sv)), 0.0)
    g = math_(nt, 'ADD', math_(nt, 'MULTIPLY', math_(nt, 'POWER', dot, 3.0), P['glow'][0] * 0.25),
              math_(nt, 'MULTIPLY', math_(nt, 'POWER', dot, 60.0), P['glow'][1] * 0.25))
    g = math_(nt, 'ADD', g, math_(nt, 'MULTIPLY', math_(nt, 'POWER', dot, 4000.0), P['glow'][2]))
    glow = mixc(nt, 1.0, _gray(nt, g), P['glow_c'], 'MULTIPLY')
    sky = mixc(nt, 1.0, sky, glow, 'ADD')
    den = math_(nt, 'MAXIMUM', el, 0.035)           # clouds projected on a plane overhead
    cv = _n(nt, 'ShaderNodeCombineXYZ')
    _l(nt, math_(nt, 'MULTIPLY', math_(nt, 'DIVIDE', sp.outputs['X'], den), 0.22), cv.inputs[0])
    _l(nt, math_(nt, 'MULTIPLY', math_(nt, 'DIVIDE', sp.outputs['Y'], den), 0.6), cv.inputs[1])
    cn = noise_tex(nt, cv.outputs[0], 1.1, 9.0, 0.62).outputs['Fac']
    mask = maprange(nt, cn, P['cover'], P['cover'] + 0.16)
    mask = math_(nt, 'MULTIPLY', mask, maprange(nt, el, 0.005, 0.10))
    ccol = mixc(nt, math_(nt, 'POWER', dot, 2.5), P['cloud_dark'], P['cloud_lit'])
    ccol = mixc(nt, 1.0, ccol, mixc(nt, 1.0, _gray(nt, math_(nt, 'MULTIPLY', g, 0.6)), P['glow_c'], 'MULTIPLY'), 'ADD')
    col = mixc(nt, mask, sky, ccol)
    bg = _n(nt, 'ShaderNodeBackground')
    _l(nt, col, bg.inputs['Color'])
    bg.inputs['Strength'].default_value = P['sky_str']
    _l(nt, bg.outputs[0], out.inputs['Surface'])
    # (no world volume: EEVEE treats it as infinite and it swallows sky + sun;
    #  the atmosphere is a finite haze box object instead, see make_haze())
    return w


def make_haze():
    bm = bmesh.new()
    bm_box(bm, (0, 600, 150), (7000, 7000, 310))
    o = new_obj('Atmosphere_Haze', mesh_from_bm('haze', bm, []))
    o.visible_shadow = False
    m, nt, out = new_mat('Atmosphere_Haze')
    vol = _n(nt, 'ShaderNodeVolumePrincipled', name='haze_vol')
    vol.inputs['Color'].default_value = (1.0, 0.85, 0.7, 1)
    vol.inputs['Anisotropy'].default_value = 0.6
    pos = _n(nt, 'ShaderNodeNewGeometry').outputs['Position']
    sep = _n(nt, 'ShaderNodeSeparateXYZ')
    _l(nt, pos, sep.inputs[0])
    dens = _n(nt, 'ShaderNodeValue', name='haze_density')
    dens.outputs[0].default_value = 0.0002
    _l(nt, math_(nt, 'MULTIPLY', dens.outputs[0], maprange(nt, sep.outputs['Z'], 0.0, 260.0, 1.6, 0.35, False)),
       vol.inputs['Density'])                       # denser near the water
    _l(nt, vol.outputs[0], out.inputs['Volume'])
    o.data.materials.append(m)
    return o


def set_light_mode(mode):
    P = LIGHT_MODES[mode]
    scene.world = bpy.data.worlds.get('Sky_' + mode) or build_world(mode)
    sv = sun_vector(P['az'], P['el'])
    SUN_OBJ.rotation_euler = sv.to_track_quat('Z', 'Y').to_euler()
    SUN_OBJ.data.energy = P['sun_e']
    SUN_OBJ.data.color = P['sun_c']
    FIRE_LIGHT.data.energy = P['fire_light']
    bpy.data.materials['Beacon_Fire'].node_tree.nodes['fire_strength'].outputs[0].default_value = P['fire']
    bpy.data.materials['Beacon_Glow_Volume'].node_tree.nodes['fire_vol'].outputs[0].default_value = P['fire_vol']
    bpy.data.materials['Window'].node_tree.nodes['glow'].outputs[0].default_value = P['win']
    scene.view_settings.exposure = P['exposure']
    hm = bpy.data.materials['Atmosphere_Haze'].node_tree.nodes
    hm['haze_density'].outputs[0].default_value = P['haze']
    hm['haze_vol'].inputs['Color'].default_value = (*P['haze_c'], 1)


def look_at(obj, target):
    obj.rotation_euler = (V(target) - obj.location).to_track_quat('-Z', 'Y').to_euler()


def make_camera(name, loc, target, lens):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.sensor_fit = 'VERTICAL'
    cd.sensor_height = 30.0
    cd.clip_start = 1.0
    cd.clip_end = 30000.0
    o = new_obj(name, cd, loc=loc)
    look_at(o, target)
    return o


def setp(obj, name, val):
    try:
        setattr(obj, name, val)
    except Exception as e:
        print('  (skip %s: %s)' % (name, e))


def setup_compositor():
    try:
        tree = bpy.data.node_groups.new('PH_Compositor', 'CompositorNodeTree')
        tree.interface.new_socket(name='Image', in_out='OUTPUT', socket_type='NodeSocketColor')
        rl = tree.nodes.new('CompositorNodeRLayers')
        gl = tree.nodes.new('CompositorNodeGlare')
        out = tree.nodes.new('NodeGroupOutput')
        for v in ('Bloom', 'BLOOM', 'Fog Glow', 'FOG_GLOW'):
            try:
                gl.inputs['Type'].default_value = v
                break
            except Exception:
                pass
        for k, v in (('Threshold', 1.0), ('Strength', 0.55), ('Size', 0.6), ('Saturation', 1.0)):
            try:
                gl.inputs[k].default_value = v
            except Exception:
                pass
        tree.links.new(rl.outputs['Image'], gl.inputs['Image'])
        tree.links.new(gl.outputs['Image'], out.inputs[0])
        scene.compositing_node_group = tree
        scene.render.use_compositing = True
        print('compositor: glare ok (%s)' % gl.inputs['Type'].default_value)
    except Exception as e:
        print('compositor setup failed:', e)


CAMS = {}


def stage11_materials_light():
    global SUN_OBJ, FIRE_LIGHT
    begin_stage(11, '11_materials_light')
    build_materials()
    sd = bpy.data.lights.new('Sun', 'SUN')
    sd.angle = math.radians(1.6)
    setp(sd, 'shadow_maximum_resolution', 0.0005)
    SUN_OBJ = new_obj('Sun', sd)
    fl = bpy.data.lights.new('Beacon_Light', 'POINT')
    fl.color = (1.0, 0.52, 0.18)
    fl.shadow_soft_size = 1.0
    FIRE_LIGHT = new_obj('Beacon_Light', fl, loc=(0, -0.4, PZ + LANT_Z0 + 2.0))
    build_world('golden')
    build_world('dusk')
    make_haze()
    CAMS['hero'] = make_camera('Cam_Hero', (128, -250, 5.0), (-4, 0, 52), 42)
    CAMS['aerial'] = make_camera('Cam_Aerial', (300, -470, 330), (40, 170, 0), 30)
    CAMS['stages'] = make_camera('Cam_Stages', (150, -230, 60), (0, 0, 42), 38)
    pivot = new_obj('Turntable_Pivot', None, loc=(0, 0, 0))
    tcam = make_camera('Cam_Turntable', (0, -330, 30), (0, 0, 55), 40)
    tcam.parent = pivot
    fc = pivot.driver_add('rotation_euler', 2)
    fc.driver.type = 'SCRIPTED'
    fc.driver.expression = '(frame - 1) * 2 * pi / 300'
    CAMS['turntable'] = tcam
    r = scene.render
    r.engine = 'BLENDER_EEVEE'
    r.resolution_x, r.resolution_y = 1080, 1350
    r.resolution_percentage = 50 if QUICK else 100
    r.fps = 30
    r.image_settings.file_format = 'PNG'
    r.image_settings.color_mode = 'RGB'
    e = scene.eevee
    setp(e, 'taa_render_samples', 16 if QUICK else 64)
    setp(e, 'use_raytracing', True)
    setp(e, 'ray_tracing_method', 'SCREEN')
    setp(e, 'use_shadows', True)
    setp(e, 'shadow_ray_count', 2)
    setp(e, 'shadow_step_count', 8)
    setp(e, 'use_volumetric_shadows', True)
    setp(e, 'volumetric_start', 1.0)
    setp(e, 'volumetric_end', 2500.0)
    setp(e, 'volumetric_tile_size', '8')
    setp(e, 'volumetric_samples', 48)
    setp(e, 'volumetric_sample_distribution', 0.9)
    setp(e, 'use_fast_gi', True)
    setp(e, 'clamp_surface_indirect', 10.0)
    setp(scene.view_settings, 'view_transform', 'AgX')
    for lk in ('AgX - Medium High Contrast', 'Medium High Contrast'):
        try:
            scene.view_settings.look = lk
            break
        except Exception:
            pass
    setup_compositor()
    set_light_mode('golden')
    scene.camera = CAMS['hero']
    scene.frame_start, scene.frame_end = 1, 300
    scene.frame_set(1)


# ================================================================ run
STAGES = [
    (1, '01_seabed_island', stage01_island),
    (2, '02_platform', stage02_platform),
    (3, '03_tier1_core', stage03_tier1_core),
    (4, '04_tier1_details', stage04_tier1_details),
    (5, '05_tier2', stage05_tier2),
    (6, '06_tier3_lantern', stage06_tier3),
    (7, '07_fire_mirror', stage07_fire_mirror),
    (8, '08_statue', stage08_statue),
    (9, '09_causeway_city', stage09_causeway_city),
    (10, '10_harbour', stage10_harbour),
    (11, '11_materials_light', stage11_materials_light),
]

for idx, name, fn in STAGES:
    t0 = time.time()
    fn()
    STAGE_TIMES[name] = time.time() - t0
    print('[stage] %-22s %6.2fs' % (name, STAGE_TIMES[name]))

BUILD_TIME = time.time() - T_START


def scene_stats():
    dg = bpy.context.evaluated_depsgraph_get()
    tris = polys = inst = 0
    cache = {}
    for oi in dg.object_instances:
        ob = oi.object
        if ob.type != 'MESH':
            continue
        key = ob.data.name if oi.is_instance else ob.name
        if key not in cache:
            me = ob.data if oi.is_instance else ob.evaluated_get(dg).data
            cache[key] = (len(me.polygons), sum(len(p.vertices) - 2 for p in me.polygons))
        p, t = cache[key]
        polys += p
        tris += t
        inst += 1 if oi.is_instance else 0
    return polys, tris, inst


blend_path = os.path.join(OUT, 'pharos.blend')
bpy.ops.wm.save_as_mainfile(filepath=blend_path, compress=True)
print('saved', blend_path)

# ---------------------------------------------------------------- renders
RENDER_TIMES = {}


def render_still(cam_key, path, mode='golden'):
    t0 = time.time()
    set_light_mode(mode)
    scene.camera = CAMS[cam_key]
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    RENDER_TIMES[os.path.basename(path)] = time.time() - t0
    print('[render] %s %.1fs' % (path, RENDER_TIMES[os.path.basename(path)]))


def set_visible_stages(maxstage):
    for idx, c in STAGE_COLLS.items():
        c.hide_render = not (idx <= maxstage or idx in (10, 11))


def render_stages_grid():
    tiles = [(2, '01-02  island + platform'), (3, '03  tier 1 core'), (4, '04  tier 1 details'),
             (6, '05-06  tier 2 + lantern'), (8, '07-08  fire, mirror, statue'), (10, '09-10  city + harbour')]
    t0 = time.time()
    r = scene.render
    px, py, pct = r.resolution_x, r.resolution_y, r.resolution_percentage
    r.resolution_x, r.resolution_y = 540, 675
    r.resolution_percentage = 100
    cu = bpy.data.curves.new('Stage_Label', 'FONT')        # label rendered in-scene
    cu.size = 0.3
    lab_obj = bpy.data.objects.new('Stage_Label', cu)
    STAGE_COLLS[11].objects.link(lab_obj)
    lab_obj.parent = CAMS['stages']
    lab_obj.location = (-3.0, 3.45, -10.0)
    lm, lnt, lout = new_mat('Label_White')
    em = _n(lnt, 'ShaderNodeEmission')
    em.inputs['Strength'].default_value = 1.6
    _l(lnt, em.outputs[0], lout.inputs['Surface'])
    cu.materials.append(lm)
    files = []
    for k, (st, label) in enumerate(tiles):
        cu.body = label
        set_visible_stages(st)
        # water shown in every tile for context; ships, foam and figures only once stage 10 is reached
        for ob in STAGE_COLLS[10].objects:
            ob.hide_render = (st < 10 and ob.name != 'Harbour_Water')
        set_light_mode('golden')
        FIRE_LIGHT.hide_render = st < 7
        scene.camera = CAMS['stages']
        f = os.path.join(OUT, 'stage_tiles', 'tile_%d.png' % k)
        os.makedirs(os.path.dirname(f), exist_ok=True)
        r.filepath = f
        bpy.ops.render.render(write_still=True)
        files.append(f)
    set_visible_stages(11)
    FIRE_LIGHT.hide_render = False
    bpy.data.objects.remove(lab_obj, do_unlink=True)
    for ob in STAGE_COLLS[10].objects:
        ob.hide_render = False
    r.resolution_x, r.resolution_y, r.resolution_percentage = px, py, pct
    inputs = []
    for f in files:
        inputs += ['-i', f]
    filt = ''.join('[%d:v]' % k for k in range(6)) + 'xstack=inputs=6:layout=0_0|w0_0|0_h0|w0_h0|0_h0+h0|w0_h0+h0[out]'
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error'] + inputs + ['-filter_complex', filt, '-map', '[out]',
                                                                      os.path.join(OUT, 'stages_grid.png')], check=False)
    RENDER_TIMES['stages_grid.png'] = time.time() - t0


def render_turntable():
    t0 = time.time()
    set_light_mode('golden')
    scene.camera = CAMS['turntable']
    fdir = os.path.join(OUT, 'turntable_frames')
    os.makedirs(fdir, exist_ok=True)
    r = scene.render
    r.filepath = os.path.join(fdir, 'tt_')
    r.use_overwrite = False
    r.use_placeholder = True
    e = scene.eevee
    old = e.taa_render_samples
    e.taa_render_samples = int(_arg('--tt-samples', '24'))
    scene.frame_start, scene.frame_end = 1, 300
    bpy.ops.render.render(animation=True)
    e.taa_render_samples = old
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', '30', '-start_number', '1',
                    '-i', os.path.join(fdir, 'tt_%04d.png'), '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
                    '-crf', '18', '-movflags', '+faststart', os.path.join(OUT, 'turntable.mp4')], check=False)
    RENDER_TIMES['turntable.mp4'] = time.time() - t0


if 'hero' in RENDERS:
    render_still('hero', os.path.join(OUT, 'hero_golden.png'), 'golden')
if 'dusk' in RENDERS:
    render_still('hero', os.path.join(OUT, 'hero_dusk.png'), 'dusk')
if 'aerial' in RENDERS:
    render_still('aerial', os.path.join(OUT, 'aerial.png'), 'golden')
if 'stages' in RENDERS:
    render_stages_grid()
if 'turntable' in RENDERS:
    render_turntable()
set_light_mode('golden')

# ---------------------------------------------------------------- stats.md
polys, tris, ninst = scene_stats()
with open(os.path.abspath(__file__)) as fh:
    loc = sum(1 for _ in fh)
tfile = os.path.join(OUT, 'timings.json')
timings = json.load(open(tfile)) if os.path.exists(tfile) else {}
timings.setdefault('renders', {}).update(RENDER_TIMES)
timings['build'] = STAGE_TIMES
timings['build_total'] = BUILD_TIME
timings['last_run_wall'] = time.time() - T_START
json.dump(timings, open(tfile, 'w'), indent=1)
lines = ['# Pharos of Alexandria: build stats', '',
         'Generated by `build.py` (Blender %s, EEVEE, headless, model: Claude Opus 5.5).' % bpy.app.version_string, '',
         '| metric | value |', '|---|---|',
         '| lines of code (build.py) | %d |' % loc,
         '| scene objects | %d (+ %d template objects, not rendered directly) |' % (len(scene.objects), len(TEMPL.all_objects)),
         '| rendered instances (GN + collection) | %d |' % ninst,
         '| polygons (evaluated, incl. instances) | %d |' % polys,
         '| triangles (evaluated, incl. instances) | %d |' % tris,
         '| stone blocks (instanced) | %d |' % COUNTS['blocks'],
         '| windows (instanced) | %d |' % COUNTS['windows'],
         '| merlons | %d |' % COUNTS['merlons'],
         '| lantern columns | %d |' % COUNTS['columns'],
         '| shore boulders | %d |' % COUNTS['rocks'],
         '| city houses | %d |' % COUNTS['houses'],
         '| ships | %d |' % COUNTS['ships'],
         '| figures | %d |' % COUNTS['figures'],
         '', '## Build time per stage (scene construction, this machine)', '', '| stage | seconds |', '|---|---|']
for k, v in timings['build'].items():
    lines.append('| %s | %.2f |' % (k, v))
lines += ['| **build total** (incl. setup) | **%.2f** |' % timings['build_total'], '',
          '## Render times (most recent run of each)', '', '| output | seconds |', '|---|---|']
for k, v in timings['renders'].items():
    lines.append('| %s | %.1f |' % (k, v))
lines += ['', 'Wall-clock of this `build.py` run (build + save + requested renders): **%.1f s**' % timings['last_run_wall']]
st = os.path.join(HERE, '.session_start')
if os.path.exists(st):
    t0 = float(open(st).read().strip())
    lines.append('')
    lines.append('Total wall-clock since the task started (19:29:48) to the end of this run: **%.1f min**'
                 % ((time.time() - t0) / 60))
note = os.path.join(HERE, 'restart_note.md')
if os.path.exists(note):
    lines += ['', open(note).read().strip()]
with open(os.path.join(OUT, 'stats.md'), 'w') as fh:
    fh.write('\n'.join(lines) + '\n')
print('stats written; wall %.1fs' % (time.time() - T_START))
