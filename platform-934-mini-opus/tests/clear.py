"""true distance from the lens to the nearest visible mesh, every 2nd frame outside the wall and the white-out"""
import os,sys; sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import *; import step4_scene as S, layout as L
from mathutils.bvhtree import BVHTree
reset(); sc=S.build(); out=[]
near={}
for w,fr in(('ORD',range(1,140,2)),('MAG',range(162,342,2))):
    P=[(f,Vector(L.cam_at(f)['location'])) for f in fr]; S.set_frame(fr[0],False); bpy.context.view_layer.update(); best=[]
    for o in bpy.data.objects:
        if o.type!='MESH' or not o.visible_get(): continue
        mv=w=='MAG' and o.parent is not None; bb=[o.matrix_world@Vector(c) for c in o.bound_box]; lo=Vector([min(b[i] for b in bb) for i in range(3)]); hi=Vector([max(b[i] for b in bb) for i in range(3)])
        if mv: continue
        c=[(f,p) for f,p in P if sum(max(lo[i]-p[i],0,p[i]-hi[i])**2 for i in range(3))<2.2**2]
        if not c: continue
        me=o.data; t=near.get(me.name) or BVHTree.FromPolygons([tuple(v.co) for v in me.vertices],[tuple(p.vertices) for p in me.polygons]); near[me.name]=t; inv=o.matrix_world.inverted()
        for f,p in c:
            h=t.find_nearest(inv@p,2.5)
            if h[0] is not None: best.append(((o.matrix_world@h[0]-p).length,f,o.name))
    for d,f,n in sorted(best)[:400]:
        if not n.startswith(('plat','slab','bay','hero','rib','roof','arch','quoin','corbel','infill')): out.append((w,round(d,2),f,n))
seen=set()
for q in sorted(out,key=lambda q:q[1]):
    if q[3] not in seen: seen.add(q[3]); print('CLEAR',*q)
    if len(seen)>=9: break
