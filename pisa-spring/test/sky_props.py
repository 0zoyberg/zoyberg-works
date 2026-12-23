import bpy
w=bpy.data.worlds.new('w'); w.use_nodes=True
n=w.node_tree.nodes.new('ShaderNodeTexSky')
print({p.identifier:(getattr(n,p.identifier) if p.type!='POINTER' else '') for p in n.bl_rna.properties if p.identifier.startswith(('sun','alt','air','aero','dust','ozone','sky'))})
print([p.identifier for p in bpy.context.scene.cycles.bl_rna.properties if any(k in p.identifier for k in('volume','denois','bounces','persist','adaptive','light_tree','blur','guiding'))])
p=bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type='METAL'; p.refresh_devices(); print([(d.name,d.type) for d in p.devices], [x.identifier for x in p.bl_rna.properties if 'metal' in x.identifier.lower()])
print([i.identifier for i in bpy.types.ColorManagedViewSettings.bl_rna.properties['look'].enum_items][:12], hasattr(bpy.context.scene,'node_tree'), hasattr(bpy.context.scene,'compositing_node_group'))
