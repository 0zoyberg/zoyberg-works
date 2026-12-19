import bpy, sys
print("VERSION", bpy.app.version_string)
s = bpy.context.scene
print("engines:", [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items])
print("scene comp props:", [p for p in dir(s) if 'node' in p.lower() or 'comp' in p.lower()])
print("eevee props:", [p for p in dir(s.eevee) if not p.startswith('_')])
# principled inputs
m = bpy.data.materials.new("t"); m.use_nodes = True
for n in m.node_tree.nodes:
    print("node", n.bl_idname, [i.name for i in n.inputs])
print("material props:", [p for p in dir(m) if not p.startswith('_') and ('displ' in p or 'thick' in p or 'blend' in p or 'transl' in p or 'refr' in p or 'surface' in p or 'volume' in p or 'shadow' in p)])
# action api
a = bpy.data.actions.new("a")
print("action props:", [p for p in dir(a) if not p.startswith('_')])
import bpy_extras.anim_utils as au
print("anim_utils:", [p for p in dir(au) if not p.startswith('_')])
# cycles devices
try:
    cp = bpy.context.preferences.addons['cycles'].preferences
    cp.compute_device_type = 'METAL'
    cp.get_devices()
    for d in cp.devices: print("dev", d.name, d.type, d.use)
except Exception as e: print("cycles err", e)
print("cycles props subset:", [p for p in dir(s.cycles) if 'subdiv' in p or 'dicing' in p or 'feature' in p or 'denois' in p or 'adaptive' in p])
# modifiers
print("mods:", [e.identifier for e in bpy.types.Modifier.bl_rna.properties['type'].enum_items])
# compositor nodes
print("comp nodes:", sorted([n for n in dir(bpy.types) if n.startswith('CompositorNode')]))
print("light props:", [p for p in dir(bpy.data.lights.new('l','SPOT')) if not p.startswith('_')])
print("subsurf mod props:", [p.identifier for p in bpy.types.SubsurfModifier.bl_rna.properties])
print("world/view:", [p for p in dir(s.view_settings) if not p.startswith('_')])
print("view transforms:", [e.identifier for e in bpy.types.ColorManagedViewSettings.bl_rna.properties['view_transform'].enum_items])
print("ffmpeg/img formats:", [e.identifier for e in bpy.types.ImageFormatSettings.bl_rna.properties['file_format'].enum_items])
try:
    import numpy; print("numpy", numpy.__version__)
except Exception as e: print("no numpy", e)
try:
    import scipy; print("scipy", scipy.__version__)
except Exception as e: print("no scipy")
