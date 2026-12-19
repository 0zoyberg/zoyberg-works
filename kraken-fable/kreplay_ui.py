# kreplay_ui.py — transparent 1080x1080 overlay for the build replay: header counter, stage bar, stage names, thumbnail captions.
# Blender -b --factory-startup --python kreplay_ui.py -- [step]      -> replay/ui_%04d.png   (reads replay/info.json written by kreplay.py)
import bpy, os, sys, json
W = os.path.expanduser("~/zoyberg-work/kraken-fable"); OUT = os.path.join(W, "replay")
a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
STEP = int(a[0]) if a else 1
info = json.load(open(os.path.join(OUT, "info.json"))); N = info["N"]; ST = info["stages"]; FR = info["frames"]
ORDER = ["blobs", "shape", "detail", "paint", "glow", "turn"]; NAMES = dict(turn="turntable")
scn = bpy.context.scene
for o in list(scn.objects): bpy.data.objects.remove(o)
r = scn.render; r.engine = 'BLENDER_EEVEE'; r.film_transparent = True; r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGBA'
r.resolution_x = r.resolution_y = 1080; r.resolution_percentage = 100
scn.view_settings.view_transform = 'Standard'; scn.eevee.taa_render_samples = 8
def emit(name, v):
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; t.nodes.clear()
    e = t.nodes.new("ShaderNodeEmission"); e.inputs[0].default_value = (v, v, v * 1.02, 1); mo = t.nodes.new("ShaderNodeOutputMaterial"); t.links.new(e.outputs[0], mo.inputs[0]); return m
HI, DIM, LINE = emit("hi", 0.93), emit("dim", 0.30), emit("line", 0.13)
cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); scn.collection.objects.link(cam); scn.camera = cam
cam.data.type = 'ORTHO'; cam.data.ortho_scale = 10.8; cam.location = (0, 0, 5)
def X(px): return (px - 540) / 100.0
def Y(px): return (540 - px) / 100.0
def text(body, x, y, size, mat, align='LEFT'):
    cu = bpy.data.curves.new("t", 'FONT'); cu.body = body; cu.size = size / 100.0 * 1.38; cu.align_x = align; cu.align_y = 'BOTTOM_BASELINE'; cu.space_character = 1.06
    o = bpy.data.objects.new("t", cu); o.location = (X(x), Y(y), 0); scn.collection.objects.link(o); cu.materials.append(mat); return o
def bar(x0, x1, y, h, mat, z=0.0):
    me = bpy.data.meshes.new("b"); me.from_pydata([(0, -h / 200, z), (1, -h / 200, z), (1, h / 200, z), (0, h / 200, z)], [], [(0, 1, 2, 3)]); me.materials.append(mat)
    o = bpy.data.objects.new("b", me); o.location = (X(x0), Y(y), 0); o.scale = ((x1 - x0) / 100.0, 1, 1); scn.collection.objects.link(o); return o
BX0, BX1 = 24, 1056
head = text("", 24, 62, 21, HI)
bar(BX0, BX1, 972, 2, LINE); fill = bar(BX0, BX1, 972, 3, HI, 0.01)
LAB = {}
for k in ORDER:
    last = k == "turn"
    x = BX1 if last else BX0 + (BX1 - BX0) * ST[k][0] / float(N)
    LAB[k] = text(NAMES.get(k, k), x, 1004, 15, DIM, 'RIGHT' if last else 'LEFT')
for i, nm in enumerate(("front", "side", "back", "3/4")): text(nm, 30, 110 + i * 208 + 189, 11, HI)
def fmt(n): return "{:,}".format(int(n))
def header(f, c):
    k = next(s for s in ORDER if ST[s][0] <= f < ST[s][1]); p = "image-to-3d replay  •  "
    if k == "blobs": return k, p + "blobs %d/%d" % (c["blobs"], c["nblobs"])
    if k == "shape": return k, p + "base mesh %s/267,904 quads" % fmt(c["quads"])
    if k == "detail": return k, p + "suckers %d/%d  •  %s polys" % (c["suckers"], c["nsuckers"], fmt(c["polys"]))
    if k == "paint": return k, p + "paint  •  6 procedural materials"
    if k == "glow": return k, p + "glow on  •  heartbeat 1.2 s"
    return k, "from 1 concept sheet  •  1,909 lines of python  •  0 downloaded assets"
for f in range(0, N, STEP):
    fp = os.path.join(OUT, "ui_%04d.png" % f)
    if os.path.exists(fp): continue
    k, body = header(f, FR[f]); head.data.body = body
    for s, o in LAB.items(): o.data.materials[0] = HI if s == k else DIM
    fill.scale[0] = max(0.001, (BX1 - BX0) / 100.0 * (f + 1) / float(N))
    r.filepath = fp; bpy.ops.render.render(write_still=True)
print("UI DONE")
