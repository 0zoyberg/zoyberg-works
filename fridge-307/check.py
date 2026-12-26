"""Overlap check on the real, deformed meshes, every frame. Writes out/tests/overlap.txt
1 paw, claws against shelf, plate, jar, milk, eggs, liner, door and everything in it   2 paw against ham, distance, every frame before the hook (164)
3 door and its bottles against everything that stands still   4 head and body against fridge and door   5 ham against all but the plate, shelf and paw"""
import sys, os, time; sys.path.insert(0, os.getcwd()); T0 = time.time(); A, B = (int(x) for x in os.environ.get("CHECK", "1,276").split(","))
os.environ["ONLY"] = "1"; os.environ["CLAY"] = "1"; src = open("film.py").read().split('if ev("ONLY"):\n    out')[0].replace('if ev("ONLY"): frames = [int(x) for x in ev("ONLY").split(",")]', f'if 1: frames = list(range({A}, {B} + 1))'); exec(src)
import bmesh, numpy as np
from mathutils.bvhtree import BVHTree; from mathutils.kdtree import KDTree
D = bpy.data.objects; pv = D["door_pivot"]; door = {o.name for o in pv.children_recursive if o.type == "MESH"}; rock = {o.name for o in pv.children_recursive if o.type == "MESH" and o.parent != pv}; soft = {"frost", "frost_crust0", "frost_crust1", "dill", "crumbs", "drops", "puddle", "label", "seeds", "apron"}; room = {"floor", "kwall", "side_wall", "range", "oven_door", "oven_bar", "panel", "clock", "kettle", "pan"} | {n for n in kit.objs if n.startswith(("cab_", "top_", "upper", "hoodk", "gap", "pull"))}
def coords(o, dg):
    e = o.evaluated_get(dg); me = e.to_mesh(); n = len(me.vertices); v = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", v); v = v.reshape(-1, 3); M = np.array(e.matrix_world); v = v @ M[:3, :3].T + M[:3, 3]; me.calc_loop_triangles(); t = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get("vertices", t); e.to_mesh_clear(); return v, t.reshape(-1, 3)
def tree(v, t, lo=None, hi=None):
    if lo is not None: k = ((v[t].min(1) < hi) & (v[t].max(1) > lo)).all(1); t = t[k]
    if not len(t): return None
    u, inv = np.unique(t, return_inverse=True); return BVHTree.FromPolygons(v[u].tolist(), inv.reshape(-1, 3).tolist())
sc.frame_set(1); dg = bpy.context.evaluated_depsgraph_get()
for o in bpy.data.objects: o.animation_data and [o.animation_data.action.layers[0].strips[0].channelbag(o.animation_data.action_slot).fcurves.remove(fc) for fc in list(o.animation_data.action.layers[0].strips[0].channelbag(o.animation_data.action_slot).fcurves) if fc.data_path.startswith("hide")]; o.hide_viewport = False
sc.frame_set(1); dg = bpy.context.evaluated_depsgraph_get(); Minv = np.array(pv.matrix_world.inverted())
static = {n: coords(o, dg) for n, o in kit.objs.items() if n not in door | soft | room}; doors = {n: coords(D[n], dg) for n in door}; doors = {n: (v @ Minv[:3, :3].T + Minv[:3, 3], t) for n, (v, t) in doors.items()}
box = lambda v: (v.min(0), v.max(0)); sbox = {n: box(v) for n, (v, t) in static.items()}; stree = {}
def st(n):
    if n not in stree: stree[n] = tree(*static[n])
    return stree[n]
apart = lambda a, b, e=0: (a[0] > b[1] + e).any() or (b[0] > a[1] + e).any()
bad, gap, jar_gap, last_door, dw = {}, {}, 9.0, None, {}
def note(a, b, f): bad.setdefault((a, b), []).append(f)
def against(name, v, t, f, skip=()):
    bx = box(v)
    for group, bxs, get in ((static, sbox, st), (dw, {n: box(q[0]) for n, q in dw.items()}, lambda n: tree(*dw[n]))):
        for n in group:
            if n in skip or apart(bx, bxs[n]): continue
            lo, hi = np.maximum(bx[0], bxs[n][0]), np.minimum(bx[1], bxs[n][1]); a = tree(v, t, lo, hi); g = get(n)
            if a and g and a.overlap(g): note(name, n, f)
ham0 = None
for f in range(A, B + 1):
    sc.frame_set(f); dg = bpy.context.evaluated_depsgraph_get(); ang = setup.door(f)
    if fridge.shake(f) or fridge.shake(f - 1):                                              # trembling bottles: against the door shelf, the door and each other
        Mi = np.array(pv.evaluated_get(dg).matrix_world.inverted()); now = {n: coords(D[n], dg) for n in rock}; doors.update({n: (v @ Mi[:3, :3].T + Mi[:3, 3], t) for n, (v, t) in now.items()}); last_door = None; rt = {n: tree(*doors[n]) for n in door}
        for n in rock:
            for m in door:
                if D[m].parent != D[n].parent and not apart(box(doors[n][0]), box(doors[m][0])) and rt[n].overlap(rt[m]): note(n, m, f)
    if ang != last_door:
        last_door = ang; M = np.array(pv.evaluated_get(dg).matrix_world); dw = {n: (v @ M[:3, :3].T + M[:3, 3], t) for n, (v, t) in doors.items()}
        for n, (v, t) in dw.items(): against("door:" + n, v, t, f, skip=set(dw) | ({"wall_L", "wall_R", "ceiling", "base", "ledge-1", "ledge1", "shell_L", "shell_R", "shell_T", "shell_B"} if n.startswith("seal") and ang < 1 else set()))
    if cat.IN <= f < cat.OUT:
        v, t = coords(D["CatSkin"], dg); cv, ct = coords(D["Claws"], dg); hv, ht = coords(D["ham"], dg); near = v[(v[:, 2] > -.20)]
        against("paw", v, t, f); against("claws", cv, ct, f, skip={"plate"} if f >= 164 else ()); jv = static["jar"][0]; q = v[(np.abs(v[:, 2] - .06) < .07)]; 
        if len(q): jar_gap = min(jar_gap, float((np.hypot(q[:, 0] - L.JAR_C[0], q[:, 1] - L.JAR_C[1])).min()) - L.JAR_R)
        if f < 164:
            if ham0 is None:
                ham0 = KDTree(len(hv)); [ham0.insert(p, i) for i, p in enumerate(hv.tolist())]; ham0.balance(); hb = box(hv)
            a = np.concatenate([v, cv]); d = np.linalg.norm(np.maximum(np.maximum(hb[0] - a, a - hb[1]), 0), axis=1); k = np.argsort(d)[:60000:20]; gap[f] = min(ham0.find(p)[2] for p in a[k].tolist())
            tq = tree(v, t, hb[0] - .002, hb[1] + .002); th = tree(hv, ht); 
            if tq and tq.overlap(th): note("paw", "ham", f)
        else: against("ham", hv, ht, f, skip={"plate", "shelf", "trim"})
        for n in ("CatHead", "CatBody", "CatChest"): against(n, *coords(D[n], dg), f)
out = [f"frames {A} to {B}, real meshes, every frame, {time.time() - T0:.0f} s", f"smallest gap paw to jar: {jar_gap * 1000:.1f} mm"]
if gap: g = min(gap, key=gap.get); out += [f"smallest gap paw to ham before the hook, all frames {min(gap)} to {max(gap)}: {gap[g] * 1000:.1f} mm at frame {g}", "gap in mm, frames 120 to 163: " + " ".join(f"{f}:{gap[f] * 1000:.1f}" for f in range(120, 164) if f in gap)]
out += [f"OVERLAP {a} / {b}: frames {fs[0]} to {fs[-1]} ({len(fs)})" for (a, b), fs in bad.items()] or ["no overlaps"]
print("\n".join("CHECK " + s for s in out)); open(os.path.join(setup.ROOT, "out", "tests", os.environ.get("REPORT", "overlap.txt")), "w").write("\n".join(out) + "\n")
