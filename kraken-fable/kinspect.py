import bpy
for o in bpy.data.objects:
    if o.type == 'MESH':
        me = o.data
        print("OBJ", o.name, len(me.vertices), len(me.polygons), "mods", [(m.name, m.type) for m in o.modifiers], "sk", bool(me.shape_keys), "mats", [m.name if m else None for m in me.materials], "attrs", [a.name for a in me.attributes][:14], "hide", o.hide_render)
    else:
        print("OBJ", o.name, o.type)
c = bpy.data.objects["CTRL"]; print("CTRL", {k: c[k] for k in c.keys()})
rig = bpy.data.objects["rig"]; print("bones", len(rig.data.bones), [b.name for b in rig.data.bones][:14])
import numpy as np
su = bpy.data.objects["suckers"].data
print("sucker attrs", [(a.name, a.domain, a.data_type) for a in su.attributes])
