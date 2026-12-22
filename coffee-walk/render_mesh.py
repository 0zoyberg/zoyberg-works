"""Render stored liquid surfaces (written by sim.py, export_mesh) with the look of look.py. No simulation here.
usage: Blender -b --python render_mesh.py -- params/step3/rm_<key>.json
params: key, result (bake result json), mesh_dir, frames [..], res, samples, out_dir"""
import bpy, bmesh, sys, os, json, math, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import look
P = json.load(open(sys.argv[sys.argv.index("--") + 1])); KEY = P["key"]
g = json.load(open(os.path.join(HERE, P["result"])))["geom"]
R, HC, WALL, BOTTOM, half, zmin, zmax = g["cup_R_m"], g["cup_height_m"], g["wall_m"], g["bottom_m"], g["domain_half_m"], g["zmin_m"], g["zmax_m"]
bpy.ops.wm.read_factory_settings(use_empty=True); scene = bpy.context.scene

def add_mesh(name, verts, faces):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update()
    ob = bpy.data.objects.new(name, me); scene.collection.objects.link(ob)
    if faces:
        bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
    return ob
def box(name, x0, x1, y0, y1, z0, z1):
    v = [(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)]
    return add_mesh(name, v, [(0,1,2,3),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
def revolve(name, profile, seg=96):
    verts, faces, rings = [], [], []
    for (r, z) in profile:
        if r == 0: rings.append([len(verts)]); verts.append((0, 0, z))
        else:
            start = len(verts)
            for i in range(seg):
                a = 2 * math.pi * i / seg; verts.append((r * math.cos(a), r * math.sin(a), z))
            rings.append(list(range(start, start + seg)))
    for a, b in zip(rings, rings[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            if len(a) == 1: faces.append((a[0], b[i], b[j]))
            elif len(b) == 1: faces.append((a[i], a[j], b[0]))
            else: faces.append((a[i], a[j], b[j], b[i]))
    return add_mesh(name, verts, faces)

coffee = add_mesh("CoffeeSurface", [], [])
cup = revolve("Cup", [(0, -BOTTOM), (R + WALL, -BOTTOM), (R + WALL, HC), (R, HC), (R, 0), (0, 0)])
flow = add_mesh("Unused", [], [])
cam = look.setup(scene, coffee, cup, flow, R, HC, WALL, BOTTOM, half, zmin, zmax, res=P["res"], samples=P["samples"], cutaway=True, revolve=revolve, box=box)
meta = dict(res=P["res"], samples=P["samples"], ortho_scale_m=cam.data.ortho_scale, cam_x_m=cam.location[0], cam_z_m=cam.location[2],
            domain_half_m=half, zmin_m=zmin, zmax_m=zmax, cup_R_m=R, cup_height_m=HC, wall_m=WALL, bottom_m=BOTTOM)
json.dump(meta, open(os.path.join(HERE, "data", "step3", KEY + "_view.json"), "w"), indent=1)
OUT = os.path.join(HERE, P["out_dir"]); os.makedirs(OUT, exist_ok=True)

def load(f):
    z = np.load(os.path.join(HERE, P["mesh_dir"], f"m_{f:04d}.npz"))
    co, vi, lt = z["co"], z["vi"].astype(np.int32), z["lt"].astype(np.int32)
    me = coffee.data; me.clear_geometry()
    if len(lt):
        me.vertices.add(len(co) // 3); me.vertices.foreach_set("co", co)
        me.loops.add(len(vi)); me.loops.foreach_set("vertex_index", vi)
        me.polygons.add(len(lt)); ls = (np.cumsum(lt) - lt).astype(np.int32)
        me.polygons.foreach_set("loop_start", ls); me.polygons.foreach_set("loop_total", lt)
        if bool(z["smooth"][0]): me.polygons.foreach_set("use_smooth", np.ones(len(lt), dtype=bool))
    me.update(calc_edges=True)
    return len(lt)

n = 0; t0 = time.time()
for f in sorted(P["frames"]):
    path = os.path.join(OUT, f"{KEY}_{f:04d}.png")
    if os.path.exists(path): continue
    tr = time.time(); npoly = load(f)
    scene.render.filepath = path; bpy.ops.render.render(write_still=True); n += 1
    print(f"[{KEY}] rendered frame {f} in {time.time() - tr:.1f}s ({npoly} polys)", flush=True)
print(f"[{KEY}] DONE rendered {n} frames in {time.time() - t0:.0f}s, res {P['res']}, samples {P['samples']}", flush=True)
