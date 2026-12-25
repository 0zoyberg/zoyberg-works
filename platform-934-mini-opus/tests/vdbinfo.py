import os,sys; sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import *; import openvdb as vdb, steam_film as F
for k,f in(('bank',342),('clear',345),('clear',352),('dust',152)):
    g=vdb.read(F.path(k,f),'density'); lo,hi=g.evalActiveVoxelBoundingBox(); t=g.transform; n=g.activeVoxelCount(); d=np.zeros([hi[i]-lo[i]+1 for i in range(3)],np.float32); g.copyToArray(d,lo); print('VDB',k,f,'world',[round(q,1) for q in t.indexToWorld(lo)],[round(q,1) for q in t.indexToWorld(hi)],'cam',np.round(F.CAM[f-1],1),'active',n,'mean sigma/cm',round(float(d[d>0].mean())*F.SHADE[k]['dens'],3),'max',round(float(d.max())*F.SHADE[k]['dens'],2))
