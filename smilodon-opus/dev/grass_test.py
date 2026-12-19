import bpy, numpy as np
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
me=bpy.data.meshes.new('b'); me.from_pydata([(0,0,0),(1,0,0),(1,0.1,0)],[],[(0,1,2)]); ob=bpy.data.objects.new('b',me); bpy.context.scene.collection.objects.link(ob)
bpy.ops.mesh.primitive_plane_add(size=2); p=bpy.context.active_object
ps=p.modifiers.new('g','PARTICLE_SYSTEM').particle_system; st=ps.settings
st.type='HAIR'; st.count=3; st.hair_length=1; st.render_type='OBJECT'; st.instance_object=ob
st.use_rotations=True; st.rotation_mode='NOR'; st.phase_factor_random=2.0
dg=bpy.context.evaluated_depsgraph_get()
for inst in dg.object_instances:
    if inst.is_instance:
        m=inst.matrix_world; print('INST X->',tuple(round(v,2) for v in m.col[0][:3]),'Z->',tuple(round(v,2) for v in m.col[2][:3]))
