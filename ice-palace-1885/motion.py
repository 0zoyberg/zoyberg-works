# Ten-second version: breath draws the plan in frost, firework sparks fall, freeze into blocks and build the palace. Blocks come from layout.py. 24 fps, 240 frames.
import numpy as np, math, json
import layout as Y
A,PART,N=Y.A,Y.PART,Y.N;F=240;HFOV=52.0;rng=np.random.default_rng(1886)
z=A[:,2];T=A[:,:3]
# frame when a block is seated: bottom course first in every part
start={'gate':(44,4.2),'left':(46,6),'right':(50,5),'back':(60,6),'keep':(56,4.4),'side':(64,5),'top':(56+19*1.2,3.2)}
land=np.array([start[p][0]+q*start[p][1] for p,q in zip(PART,z)])+rng.uniform(0,5,N)
# bursts: frame, centre. The last one feeds no blocks, it is the finale
BURST=[(-22,(-3,22,33)),(3,(8,26,37)),(24,(-9,26,40)),(48,(-14,25,43)),(72,(3,28,45)),(96,(14,26,44)),(120,(-7,28,46)),(144,(5,27,47)),(204,(-2,34,48))]
MINFLY=24
bf=np.array([b[0] for b in BURST[:-1]],float);bc=np.array([b[1] for b in BURST[:-1]],float)
bi=np.array([rng.choice([i for i in range(len(bf)) if t-bf[i]>=MINFLY][-2:]) for t in land]);t0=bf[bi];C=bc[bi]
d=rng.normal(size=(N,3));d/=np.linalg.norm(d,axis=1)[:,None];d[:,1]*=.6
M=C+d*rng.uniform(5,13,N)[:,None]                      # where the spark drifts before it falls
yaw=rng.uniform(-2.5,2.5,N);til=rng.uniform(-1.5,1.5,N)
def path(f,m=None,k=slice(None)):
    m=M if m is None else m;s=np.clip((f-t0[k])/(land[k]-t0[k]),0,1);e=(s+.12*np.sin(2*np.pi*s))[:,None]
    return (1-e)**2*C[k]+2*e*(1-e)*m[k]+e*e*T[k],s
GROW=6                                                 # last frames of the flight: ember swells into a block
def pose(f):
    """position, yaw, tilt, size factor, heat (1 = glowing spark, 0 = ice), visible, for every block on frame f"""
    P,s=path(f);left=land-f;g=np.clip(1-left/GROW,0,1);g=g*g*(3-2*g)
    size=.16+.84*g;heat=np.clip(1-(f-land+GROW)/(GROW+7),0,1);turn=np.clip(left/GROW,0,None);turn=np.minimum(turn,3)
    return P,A[:,3]+yaw*turn*.4,til*turn*.4,size,heat,(f>=t0)
def plan(f):
    """share of the frost plan drawn under every block of the first course: breath crosses from right to left"""
    return np.where(z<.3,np.clip((f-8-(26-A[:,0])*.42-A[:,1]*.25)/8,0,1),0)
W=[(1,(-13,-28,4.6),(-3,8,16)),(20,(-12.6,-26.5,4.2),(-3.6,8,14)),(44,(-11.6,-21,2.9),(-6,4,6.5)),(72,(-10.6,-16.5,2.3),(-8.0,3,5.8)),(100,(-8.6,-18.5,2.8),(-6.4,6,9.8)),(128,(-8.0,-24,4.2),(-3.6,9,14.5)),
(160,(-11,-32.5,7.0),(-1.5,10,16.5)),(196,(-17.6,-42,9.4),(-1.5,10,15.6)),(218,(-18.7,-43.2,9.7),(-1.5,10,15.2)),(240,(-19.2,-43.6,9.8),(-1.5,10,15.1))]
t=np.array([w[0] for w in W],float);q=np.arange(1,F+1,dtype=float)
CAM=Y.spline(t,np.array([w[1] for w in W],float),q);AIM=Y.spline(t,np.array([w[2] for w in W],float),q)
def hits(m,f0=None):
    """blocks that fly through a seated block, from 3 frames before landing back to the burst"""
    bad=np.zeros(N,bool)
    for f in range(24,186):
        fl=(f>=t0)&(f<land-3);se=np.where(land<=f)[0]
        if not fl.any() or not len(se): continue
        P,_=path(f,m);k=np.where(fl&(P[:,2]<32)&(P[:,1]>-4)&(P[:,1]<24))[0]
        for i in range(0,len(k),400):
            kk=k[i:i+400];D=P[kk,None,:]-A[None,se,:3];c,s=np.cos(A[se,3]),np.sin(A[se,3])
            bad[kk]|=((np.abs(D[...,0]*c+D[...,1]*s)<A[se,4]/2+.05)&(np.abs(-D[...,0]*s+D[...,1]*c)<A[se,5]/2+.05)&(np.abs(D[...,2])<A[se,6]/2+.05)).any(1)
    return bad
import os
_c=os.path.join(os.path.dirname(os.path.abspath(__file__)),'paths.npy')
if os.path.exists(_c): M=np.load(_c)
if __name__=='__main__':
    for r in range(5):                                 # a spark that would cut a wall comes down steeper
        b=hits(M);print('pass',r,'sparks through walls',int(b.sum()))
        if not b.any(): break
        n=int(b.sum());M[b]=T[b]+np.c_[rng.normal(0,1.2,(n,2)),rng.uniform(26,34,n)]
    np.save(_c,M);print('blocks',N,'last seated',round(land.max(),1),'shortest flight',round((land-t0).min(),1),'longest',round((land-t0).max(),1))
    cl=[]
    for f in range(1,F+1):
        P,_,_,sz,_,v=pose(f);cl.append((float((np.linalg.norm(P[v]-CAM[f-1],axis=1)-.6*sz[v]).min()),f))
    print('closest to lens',[(round(a,1),f) for a,f in sorted(cl)[:4]]);v=np.linalg.norm(np.diff(CAM,axis=0),axis=1);print('speed max',v.max().round(2),int(v.argmax()+1),'min z',CAM[:,2].min().round(2))
    dd=AIM-CAM;dd/=np.linalg.norm(dd,axis=1)[:,None];w=np.degrees(np.arccos(np.clip((dd[1:]*dd[:-1]).sum(1),-1,1)));print('turn max',w.max().round(2),int(w.argmax()+1))
    fr=[int((abs(f-land)<.5).sum()) for f in range(1,F+1)];print('landings per frame max',max(fr),fr.index(max(fr))+1)
    json.dump({'fps':24,'frames':F,'hfov_deg':HFOV,'location':CAM.round(4).tolist(),'look_at':AIM.round(4).tolist()},open('camera_firework.json','w'))
