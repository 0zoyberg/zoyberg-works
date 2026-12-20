# Turn the ruin model (colosseum.blend from build.py, COL_VEXAG=1) into the INTACT building.
#   blender -b -P make_intact.py
# 1. everything parked in `10_ruin_removed` goes back to its stage collection
# 2. everything the ruin pass ADDED (objects directly in `10_ruin_pass`) is deleted
# 3. stage-11 details that build.py only made for the surviving arc (columns, cornices, corbels,
#    attic pilasters) are rebuilt for all 80 bays; rubble and ring-2 facade cornices are deleted
# Saves colosseum_intact.blend and renders intact.png from the diorama camera.
import bpy, math, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import geom as G

bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "colosseum.blend"))
scene = bpy.context.scene
COLL = {int(c.name[:2]): c for c in scene.collection.children}
removed = bpy.data.collections["10_ruin_removed"]
ruin = bpy.data.collections["10_ruin_pass"]

# 1 ---------------------------------------------------------------- restore
n_restored = 0
for ob in list(removed.objects):
    removed.objects.unlink(ob)
    COLL[int(ob["stage"])].objects.link(ob)
    ob.hide_render = False
    ob.hide_viewport = False
    if "removed" in ob:
        del ob["removed"]
    n_restored += 1

# 2 ----------------------------------------------- delete ruin-pass additions
n_deleted = 0
names = {}
for ob in list(ruin.objects):          # .objects only: the removed collection is a child
    names[ob.name.split(".")[0].rstrip("0123456789_b")] = names.get(ob.name.split(".")[0].rstrip("0123456789_b"), 0) + 1
    bpy.data.objects.remove(ob, do_unlink=True)
    n_deleted += 1

# 3 ------------------------------------------------- stage-11 details, all bays
n_old = 0
for ob in list(COLL[11].objects):
    base = ob.name.split(".")[0]
    if base in ("column", "pilaster", "pilaster_inner", "cornice", "cornice_inner", "corbel", "cornice_r2", "rubble"):
        bpy.data.objects.remove(ob, do_unlink=True)
        n_old += 1

M = {k: bpy.data.meshes[k] for k in ("column_tuscan", "column_ionic", "column_corinthian",
                                     "pilaster_corinthian", "entablature", "corbel")}
ORDER = {1: M["column_tuscan"], 2: M["column_ionic"], 3: M["column_corinthian"], 4: M["pilaster_corinthian"]}
order_no = max(int(o.get("order", 0)) for o in bpy.data.objects) + 1
n_new = 0


def add(name, mesh, loc, rz, scale=(1, 1, 1), **props):
    global order_no, n_new
    ob = bpy.data.objects.new(name, mesh)
    ob.location, ob.rotation_euler, ob.scale = loc, (0.0, 0.0, rz), scale
    COLL[11].objects.link(ob)
    ob["stage"], ob["order"] = 11, order_no
    for k, v in props.items():
        ob[k] = v
    order_no += 1
    n_new += 1
    return ob


for i in range(G.NB):
    p, rz = G.radial_xf((i - 0.5) / G.NB)            # pier line between bay i-1 and i
    for lv in (1, 2, 3, 4):
        add("column" if lv < 4 else "pilaster", ORDER[lv], (p[0], p[1], G.Z[lv - 1]), rz, q_kind="pier", q_bay=i, q_lv=lv)
        if lv == 4:
            q = G.pt((i - 0.5) / G.NB, 2.0)
            add("pilaster_inner", ORDER[4], (q[0], q[1], G.Z[3]), rz + math.pi, q_kind="pier", q_bay=i, q_lv=4)
    c, rz, ln = G.bay_xf(i, 0.0)
    for lv in (1, 2, 3, 4):
        add("cornice", M["entablature"], (c[0], c[1], G.Z[lv]), rz, (ln / G.WREF * 1.03, 1, 1), q_kind="top", q_bay=i, q_lv=lv)
    ci, _, lni = G.bay_xf(i, 2.0)
    for zc in (G.Z[3] + 1.0, G.Z[4]):
        add("cornice_inner", M["entablature"], (ci[0], ci[1], zc), rz + math.pi, (lni / G.WREF * 1.03, 0.7, 0.8),
            q_kind="top" if zc == G.Z[4] else "base", q_bay=i, q_lv=4)
    tx, ty = math.cos(rz), math.sin(rz)
    for ox in (-G.WREF / 3, 0.0, G.WREF / 3):
        add("corbel", M["corbel"], (c[0] + tx * ox, c[1] + ty * ox, 43.2), rz, q_kind="top", q_bay=i, q_lv=4)

for ob in scene.objects:
    if ob.type == 'MESH':
        ob.hide_render = False
removed.hide_render = True

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "colosseum_intact.blend"))
scene.camera = bpy.data.objects["cam_diorama_top"]
scene.render.resolution_x = scene.render.resolution_y = 1080
scene.eevee.taa_render_samples = 48
scene.render.image_settings.file_format = 'PNG'
scene.render.filepath = os.path.join(HERE, "intact.png")
t = time.time()
bpy.ops.render.render(write_still=True)
print(f"INTACT restored={n_restored} deleted_ruin_added={n_deleted} {names} details_removed={n_old} details_added={n_new} "
      f"objects={len(scene.objects)} render_s={time.time() - t:.1f}")
