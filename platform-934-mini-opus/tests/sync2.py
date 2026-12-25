import os,sys,time; sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import *; import step4_scene as S
reset(); sc=S.build(); gpu(sc,1,noise=.5); r=sc.render; r.resolution_percentage=5; r.filepath=os.path.join(HERE,'tests/sync.png'); O=bpy.data.objects
S.set_frame(230,steam_on=False); bpy.ops.render.render(); print('=====SECOND',flush=True); S.step3_engine.pose(-3.2); t=time.time(); bpy.ops.render.render(); print('=====DONE',time.time()-t,flush=True)
dg=bpy.context.evaluated_depsgraph_get(); n=0; tr=0; seen=set(); em=0
for i in dg.object_instances:
    o=i.object
    if o.type=='MESH':
        n+=1; me=o.data
        if me.name not in seen: seen.add(me.name); tr+=len(me.loops)-2*len(me.polygons)
print('=====OBJ',n,'meshes',len(seen),'tris',tr)
