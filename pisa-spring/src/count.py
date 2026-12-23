import bpy
sc=bpy.context.scene; O=[o for o in sc.objects]; M={o.data for o in O if o.type=='MESH'}
print('COUNT objects',len(O),'mesh objects',sum(o.type=='MESH' for o in O),'unique vertices',sum(len(m.vertices) for m in M),'birds',sum(o.name.startswith('bird') and o.type=='EMPTY' for o in O),'puffs',sum(o.name.startswith('puff') and o.name!='puff' for o in O))
