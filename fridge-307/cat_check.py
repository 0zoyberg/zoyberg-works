"""Does the low cat touch anything it must not, and does it hide the clock? Real skins, every frame.  CHECK=52,226 STEP=1.  Writes out/tests/cat_low_check.txt"""
import sys, os, time, math; sys.path.insert(0, os.getcwd()); import bpy, numpy as np, setup, motion as m, lowcat, ham, fridge, layout as L; from mathutils import Vector; from mathutils.bvhtree import BVHTree
ev = os.environ.get; T0 = time.time(); bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; con = bpy.data.collections.new("CONTACT"); sc.collection.children.link(con); kit = fridge.build(sc, con); ham.build(con)
a, b = (int(x) for x in ev("CHECK", "52,225").split(",")); fr = list(range(a, b + 1, int(ev("STEP", 1)))); FUR = ev("FUR") == "1"; C = lowcat.build(sc, con, sorted({g for f in fr for g in (f - 1, f, f + 1)}), fur=FUR); sc.frame_set(a); dg = bpy.context.evaluated_depsgraph_get()
def pts(o):
    e = o.evaluated_get(dg); me = e.to_mesh(); p = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", p); M = np.array(e.matrix_world, np.float32); p = p.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]; e.to_mesh_clear(); return p
def tris(o): o.data.calc_loop_triangles(); t = np.empty(len(o.data.loop_triangles) * 3, np.int32); o.data.loop_triangles.foreach_get("vertices", t); return t.reshape(-1, 3)
def tree(p, t, box=None):
    if box is not None:
        lo, hi = box; q = p[t]; t = t[((q.max(1) > lo) & (q.min(1) < hi)).all(1)]
    return BVHTree.FromPolygons(p.tolist(), t.tolist()) if len(t) else None
cat = {n: C[n] for n in ("skin", "skin_L", "head", "chest")}; T = {n: tris(o) for n, o in cat.items()}; step = {n: 1 for n in T}
skip = ("fog", "frost", "crumb", "drop", "clock", "k", "floor", "side", "range", "oven", "panel", "cab", "top", "upper", "gap", "pull", "kettle", "pan"); still = {}; door = []
for o in bpy.data.objects:
    if o.type != "MESH" or o.name in {c.name for c in C.values()} or o.name == "ham" or o.name.lower().startswith(skip): continue
    if len(o.data.vertices) > 60000: continue
    p = pts(o)
    if p[:, 1].min() > .95: continue
    still[o.name] = (tree(p, tris(o)), p.min(0), p.max(0))
print(f"built {time.time() - T0:.1f} s, still objects {len(still)}")
rest = {}; hv = np.empty(len(C['head'].data.vertices) * 3, np.float32); C['head'].data.vertices.foreach_get('co', hv); rest['head'] = hv.reshape(-1, 3); Bt = T
hamo = bpy.data.objects["ham"]; ht = tris(hamo); out = []; near = {}
def low(k, v, f):
    if v < near.get(k, (9e9, 0))[0]: near[k] = (v, f)
R = np.array((setup.AIM - setup.CAM).to_track_quat("-Z", "Y").to_matrix(), np.float32); F = 1080 * 32 / 36
def px(p): v = (p - np.array(setup.CAM, np.float32)) @ R; return np.stack([540 + F * v[:, 0] / -v[:, 2], 675 - F * v[:, 1] / -v[:, 2]], 1)
ck = px(pts(bpy.data.objects["clock"])); c0, c1 = ck.min(0), ck.max(0); clock = []
def curves(o): e = o.evaluated_get(dg); p = np.empty(len(e.data.points) * 3, np.float32); e.data.attributes["position"].data.foreach_get("vector", p); M = np.array(e.matrix_world, np.float32); return p.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
hair = [o for n, o in C.items() if o.type == "CURVES"]
for f in fr:
    sc.frame_set(f); P = {n: pts(o) for n, o in cat.items()}; lo = np.min([p.min(0) for p in P.values()], 0) - .02; hi = np.max([p.max(0) for p in P.values()], 0) + .02; B = {n: tree(P[n], T[n]) for n in cat}; hp = pts(hamo); hb = tree(hp, ht)
    for s, (t, l_, h_) in still.items():
        if (l_ > hi).any() or (h_ < lo).any(): continue
        for n in cat:
            if (l_ > P[n].max(0)).any() or (h_ < P[n].min(0)).any(): continue
            k = len(B[n].overlap(t))
            if k and not (n == "skin" and s.lower().startswith(("plate", "shelf", "trim", "glass")) and k < 0): out.append((f, n, s, k))
    k = len(B["skin"].overlap(hb))
    if k and f < 164: out.append((f, "reaching leg", "ham before the hook", k))
    if f < 164:
        w = P["skin"][P["skin"][:, 1] < .40]
        if len(w): low("paw to ham before the hook, mm", min([B["skin"].find_nearest(Vector(v), .03)[3] or 9 for v in hp[::4]]) * 1000, f)
    for x, y in (("skin", "skin_L"), ("skin", "head"), ("skin_L", "head")):
        ov = B[x].overlap(B[y])
        if y == "head" and ov: hv = rest["head"]; tb = Bt[y]; ov = [o for o in ov if (lambda c: c[1] < .035 and c[2] > -.045)(hv[tb[o[1]]].mean(0))]          # the neck runs into the shoulders, that is no fault; the face may not be touched
        k = len(ov)
        if k: out.append((f, x, y, k))
        g = min([B[y].find_nearest(Vector(v), .06)[3] or 9 for v in P[x][::97]]); low(f"{x} to {y}, mm", g * 1000, f)
    j = [v for n, v in still.items() if n.lower().startswith("jar")]
    for t, l_, h_ in j[:3]: low("cat to jar, mm", min([t.find_nearest(Vector(v), .06)[3] or 9 for n in cat for v in P[n][::151]]) * 1000, f)
    vis = [px(P[n]) for n in cat] + [px(curves(o)) for o in hair]; v = np.concatenate(vis); bad = ((v > c0 - 1) & (v < c1 + 1)).all(1).sum(); d = np.maximum(np.maximum(c0 - v, v - c1), 0); g = np.sqrt((d ** 2).sum(1)).min(); clock.append((f, int(bad), g)); low("cat to the clock digits, px", g, f)
res = [f"frames {a} to {b}, step {ev('STEP', 1)}, {len(fr)} checked, {'with fur' if FUR else 'bare skin, whiskers'}", f"clock digits in the picture x {c0[0]:.0f} to {c1[0]:.0f}, y {c0[1]:.0f} to {c1[1]:.0f}"] + [f"  {k}: {v[0]:.1f} at frame {v[1]}" for k, v in near.items()]
hid = [f for f, n, g in clock if n]; res.append(f"clock covered in {len(hid)} frames" + (f": {hid}" if hid else "")); res.append("no overlaps" if not out else f"{len(out)} overlaps"); from collections import defaultdict; D = defaultdict(list); [D[(n, s)].append((f, k)) for f, n, s, k in out]; res += [f"  {n} x {s}: frames {v[0][0]} to {v[-1][0]} ({len(v)}), most {max(k for _, k in v)} faces at {max(v, key=lambda x: x[1])[0]}" for (n, s), v in D.items()]
open("out/tests/cat_low_check.txt", "w").write("\n".join(res) + "\n"); print("\n".join("C " + r for r in res)); print(f"{time.time() - T0:.0f} s")
