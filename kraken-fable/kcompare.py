# kcompare.py — 4 orthographic views next to the concept sheet.
# Blender -b <file.blend> --python kcompare.py -- <tag> [clay|mat] [blockout]
import bpy, sys, os, math, subprocess
from mathutils import Vector
sys.path.insert(0, os.path.expanduser("~/zoyberg-work/kraken-fable"))
from kspec import W
argv = sys.argv[sys.argv.index("--") + 1:]
tag = argv[0]; mode = argv[1] if len(argv) > 1 else "clay"; what = argv[2] if len(argv) > 2 else "final"
scn = bpy.context.scene
PW = 600                                                   # panel width: same px/unit as the concept sheet (352 px per unit), wider so the curls fit
scn.render.engine = 'BLENDER_EEVEE'; scn.render.resolution_x = PW; scn.render.resolution_y = 887
scn.render.resolution_percentage = 100; scn.render.film_transparent = False
scn.eevee.taa_render_samples = 16
try: scn.view_settings.view_transform = 'Standard'
except Exception: pass
wd = bpy.data.worlds.new("cmp"); wd.use_nodes = True
nt = wd.node_tree; nt.nodes.clear()
bg = nt.nodes.new("ShaderNodeBackground"); wo = nt.nodes.new("ShaderNodeOutputWorld"); nt.links.new(bg.outputs[0], wo.inputs[0])
bg.inputs[0].default_value = (0.30, 0.30, 0.31, 1); bg.inputs[1].default_value = 0.6
scn.world = wd
if what == "blockout":
    for o in scn.objects: o.hide_render = (o.name != "blockout")
if mode == "clay":
    clay = bpy.data.materials.new("clay"); clay.use_nodes = True
    ct = clay.node_tree; ct.nodes.clear()
    b = ct.nodes.new("ShaderNodeBsdfPrincipled"); mo = ct.nodes.new("ShaderNodeOutputMaterial"); ct.links.new(b.outputs[0], mo.inputs[0])
    b.inputs["Base Color"].default_value = (0.55, 0.52, 0.50, 1); b.inputs["Roughness"].default_value = 0.55
    bpy.context.view_layer.material_override = clay
    for o in scn.objects:
        if o.name.startswith("cornea"): o.hide_render = True
if mode == "mat" and "CTRL" in bpy.data.objects:
    c = bpy.data.objects["CTRL"]; c["glow"] = 0.04; c["eyeglow"] = 0.35; c["pupil"] = 0.55; c.update_tag()
rig = bpy.data.objects.new("lrig", None); scn.collection.objects.link(rig)
for nm, rot, en in (("key", (55, 0, -40), 3.0 if mode == "clay" else 2.2), ("fill", (70, 0, 60), 1.2 if mode == "clay" else 0.8), ("rim", (120, 0, 170), 2.5 if mode == "clay" else 1.5)):
    L = bpy.data.lights.new(nm, 'SUN'); L.energy = en; L.angle = 0.3
    o = bpy.data.objects.new(nm, L); o.rotation_euler = [math.radians(a) for a in rot]; o.parent = rig; scn.collection.objects.link(o)
cam = bpy.data.objects.new("cmpcam", bpy.data.cameras.new("cmpcam")); scn.collection.objects.link(cam); scn.camera = cam
cam.data.type = 'ORTHO'; cam.data.ortho_scale = 2.52; cam.data.clip_end = 100
tgt = Vector((0, 0, 1.013)); outs = []
for nm, az in (("front", 0), ("side", 90), ("back", 180), ("q34", 50)):
    a = math.radians(az); pos = tgt + Vector((math.sin(a), -math.cos(a), 0)) * 12
    cam.location = pos; cam.rotation_euler = (tgt - pos).to_track_quat('-Z', 'Y').to_euler()
    rig.rotation_euler = (0, 0, a)
    scn.render.filepath = os.path.join(W, "compare", "_tmp_%s.png" % nm); bpy.ops.render.render(write_still=True); outs.append(scn.render.filepath)
out = os.path.join(W, "compare", "pass_%s.png" % tag)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(W, "ref", "concept_sheet.png")] + sum([["-i", p] for p in outs], []) +
               ["-filter_complex", "[1][2][3][4]hstack=inputs=4[r];[0]scale=1776:887,split=4[c0][c1][c2][c3];" +
                "".join("[c%d]crop=444:887:%d:0,pad=%d:887:%d:0:color=0x9C9C9E[p%d];" % (i, 444 * i, PW, (PW - 444) // 2, i) for i in range(4)) + "[p0][p1][p2][p3]hstack=inputs=4[c];[c][r]vstack", out])
for p in outs: os.remove(p)
print("COMPARE", out)
