# klabels.py — caption strips for the proof and process clips, rendered in Blender (ffmpeg here has no drawtext).
# Blender -b --factory-startup --python klabels.py
import bpy, os
W = os.path.expanduser("~/zoyberg-work/kraken-fable"); out = os.path.join(W, "labels"); os.makedirs(out, exist_ok=True)
LABELS = {  # file: (text, width px, height px)
    "st_01": ("1  CONCEPT", 1080, 96), "st_02": ("2  CLAY BLOCKOUT", 1080, 96), "st_03": ("3  SCULPTED CLAY", 1080, 96), "st_04": ("4  WIREFRAME", 1080, 96),
    "st_05": ("5  MATERIALS", 1080, 96), "st_06": ("6  GLOW ON", 1080, 96), "st_07": ("7  RIG  202 BONES", 1080, 96), "st_08": ("8  FINAL", 1080, 96),
    "concept": ("CONCEPT", 540, 96), "render": ("BLENDER + PYTHON", 540, 96),
    "front": ("FRONT", 1080, 96), "side": ("SIDE", 1080, 96), "back": ("BACK", 1080, 96), "q34": ("3/4", 1080, 96), "turn": ("360  GLOW ON", 1080, 96),
}
scn = bpy.context.scene
for o in list(scn.objects): bpy.data.objects.remove(o)
r = scn.render; r.engine = 'BLENDER_EEVEE'; r.film_transparent = True; r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGBA'
scn.view_settings.view_transform = 'Standard'; scn.eevee.taa_render_samples = 16
m = bpy.data.materials.new("txt"); m.use_nodes = True; t = m.node_tree; t.nodes.clear()
e = t.nodes.new("ShaderNodeEmission"); e.inputs[0].default_value = (0.92, 0.94, 0.96, 1); mo = t.nodes.new("ShaderNodeOutputMaterial"); t.links.new(e.outputs[0], mo.inputs[0])
cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); scn.collection.objects.link(cam); scn.camera = cam
cam.data.type = 'ORTHO'; cam.location = (0, 0, 5)
cu = bpy.data.curves.new("t", 'FONT'); cu.align_x = 'CENTER'; cu.align_y = 'CENTER'; cu.size = 0.42; cu.space_character = 1.12
ob = bpy.data.objects.new("t", cu); scn.collection.objects.link(ob); ob.data.materials.append(m)
for name, (text, w, h) in LABELS.items():
    cu.body = text; r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100
    cam.data.ortho_scale = w / 96.0                       # 96 px per unit -> letters ~40 px high in every strip
    r.filepath = os.path.join(out, name + ".png"); bpy.ops.render.render(write_still=True)
print("LABELS DONE")
