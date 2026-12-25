"""which object is behind a pixel of a still: what.py frame x,y ..."""
import os,sys; sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import *; import step4_scene as S
a=sys.argv[sys.argv.index('--')+1:]; f=int(a[0]); reset(); sc=S.build(); S.set_frame(f,False); sc.render.resolution_x,sc.render.resolution_y=1440,1620; bpy.context.view_layer.update(); cam=bpy.data.objects['CAM']; dg=bpy.context.evaluated_depsgraph_get(); k=math.tan(math.radians(33))
for p in a[1:]:
    x,y=map(float,p.split(',')); d=cam.matrix_world.to_3x3()@Vector(((x-720)/720*k,-(y-810)/720*k,-1)); d.normalize(); o=cam.matrix_world.translation.copy()
    for _ in range(4):
        h=sc.ray_cast(dg,o,d)
        if not h[0]: print('WHAT',p,'nothing'); break
        me=h[4].evaluated_get(dg).data; m=h[4].material_slots[me.polygons[h[3]].material_index].material.name if h[4].material_slots else '-'; print('WHAT',p,h[4].name,m,[round(v,2) for v in h[1]]); o=h[1]+d*.01
