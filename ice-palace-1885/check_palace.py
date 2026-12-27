# Checks on the finished palace, without rendering: hulls of seated blocks that cut into each other, seated blocks that move, sparks that fly through walls.
import sys,os,time;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import palace as P,numpy as np,random
from mathutils.bvhtree import BVHTree
from mathutils import Euler
t=time.time();o=list(P.ic.objects);H=[]
for x in o:
    me=x.data;c=np.empty(len(me.vertices)*3);me.vertices.foreach_get('co',c);H.append((c.reshape(-1,3),[tuple(p.vertices) for p in me.polygons if p.material_index==0]))
R=np.array([Euler(r).to_matrix() for r in P.ROT]);T={}
zone=np.arange(P.n);part='all'
def tree(i):
    if i not in T:
        v,f=H[P.var[i]];T[i]=BVHTree.FromPolygons(((v*P.SCL[i])@R[i].T+P.POS[i]).tolist(),f)
    return T[i]
bad=[];pairs=0
for m_,i in enumerate(zone):
    k=np.where((np.abs(P.POS[:,2]-P.POS[i,2])<.6)&(np.hypot(P.POS[:,0]-P.POS[i,0],P.POS[:,1]-P.POS[i,1])<(P.B[:,4]+P.B[i,4])/2+.3))[0]
    for j in k[k>i]:
        pairs+=1;q=len(tree(i).overlap(tree(j)))
        if q: bad.append((q,int(i),int(j)))
    if time.time()-t>90: print('stopped early after',m_+1,'of',len(zone));break
bad.sort(reverse=True);print('PART',part,'pairs',pairs,'cutting',len(bad),'ring pairs',sum(P.ring[a] and P.ring[b] for _,a,b in bad),'worst',bad[:4],'seconds',round(time.time()-t))
if True:
    mv=0
    for f in range(60,241,6):
        a=P.M.pose(f)[0][P.ix];b=P.M.pose(min(f+1,240))[0][P.ix];s=P.land<=f;mv=max(mv,np.abs(a[s]-b[s]).max() if s.any() else 0)
    print('seated blocks move at most',mv)
for q,a,b in bad:
    A,C=P.B[a],P.B[b];d=C[:2]-A[:2];print('CUT',q,'at',P.POS[a].round(2),P.POS[b].round(2),'turn',round(float(A[3]),2),round(float(C[3]),2),'len',round(float(A[4]),2),round(float(C[4]),2),'ring',int(P.ring[a]),int(P.ring[b]))
