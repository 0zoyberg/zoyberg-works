# Measures if ice hulls of seated blocks cut into each other. Wall of 40 for now, the palace later: call overlaps(object).
import bpy,sys,os,time;R=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,R)
import numpy as np
from mathutils.bvhtree import BVHTree
def overlaps(ob,reach=1.3):
    """pairs of instances of ob whose hull surfaces (material 0) cross, with the number of crossing faces"""
    dg=bpy.context.evaluated_depsgraph_get();H={};T=[];C=[]
    for i in dg.object_instances:
        if not i.is_instance or i.parent.original!=ob: continue
        me=i.object.data;k=me.name
        if k not in H:
            co=np.empty(len(me.vertices)*3);me.vertices.foreach_get('co',co);H[k]=(co.reshape(-1,3),[tuple(p.vertices) for p in me.polygons if p.material_index==0])
        M=np.array(i.matrix_world);v=H[k][0]@M[:3,:3].T+M[:3,3];T.append((v,H[k][1]));C.append(M[:3,3])
    C=np.array(C);B=[BVHTree.FromPolygons(v.tolist(),f) for v,f in T];bad=[]
    for a in range(len(C)):
        for b in np.where(np.linalg.norm(C[a+1:]-C[a],axis=1)<reach)[0]+a+1:
            n=len(B[a].overlap(B[b]))
            if n: bad.append((a,int(b),n))
    return len(C),bad
if __name__=='__main__':
    import ice as I
    S=I.reset();A=np.array([[(i-3.5)+(.25 if k%2 else -.25),0,.25+.5*k,0,.985,.5,.5] for k in range(5) for i in range(8)])
    a,b=I.build(A,S,seed=11);t=time.time();n,bad=overlaps(a);print('BLOCKS',n,'CUTTING PAIRS',len(bad),bad[:12],'seconds',round(time.time()-t,1))
    d=bpy.data.collections['ICE'].objects;print('VARIANTS',len(d),'TRIANGLES per block',round(np.mean([sum(len(p.vertices)-2 for p in o.data.polygons) for o in d])))
