# Ice palace, Montreal 1885. Layout, timing and camera. 1 unit = 1 cm = 1 m of the real palace.
import numpy as np, math, json
rng=np.random.default_rng(1885)
H,L,T=.5,1.0,.5            # block height, length, thickness
B=[]                        # x y z  rot  lx ly lz  part
def put(x,y,z,r,l,part,t=T,h=H): B.append((x,y,z+h/2,r,l,t,h,part))
def wall(p,q,z0,z1,part,hole=None,cren=True):
    p=np.array(p,float);q=np.array(q,float);n=np.linalg.norm(q-p);d=(q-p)/n;r=math.atan2(d[1],d[0])
    rows=round((z1-z0)/H)
    for k in range(rows+(2 if cren else 0)):
        z=z0+k*H;s=-(k%2)*L/2
        while s<n-1e-6:
            a=max(s,0);b=min(s+L,n);s+=L
            if b-a<.2: continue
            m=(a+b)/2
            if k>=rows and int(m/1.0)%2: continue
            if hole and hole(m,z+H/2): continue
            c=p+d*m;put(c[0],c[1],z,r,(b-a)*.985,part)
def ring(cx,cy,R,z0,z1,part,cren=True,a0=0,a1=2*math.pi,hole=None):
    rows=round((z1-z0)/H);n=max(6,round((a1-a0)*R/L))
    for k in range(rows+(2 if cren else 0)):
        for i in range(n):
            a=a0+(a1-a0)*(i+.5+(k%2)*.5)/n
            if a>a1 and a1-a0<6: continue
            if k>=rows and i%2: continue
            if hole and hole(a,z0+k*H+H/2): continue
            put(cx+R*math.cos(a),cy+R*math.sin(a),z0+k*H,a+math.pi/2,(a1-a0)*R/n*.985,part)
def cone(cx,cy,R,z,part):
    while R>.4: ring(cx,cy,R,z,z+H,part,cren=False);R-=.28;z+=H
    put(cx,cy,z,0,.6,part)
def box(x0,x1,y0,y1,z0,z1,part,front=None,cren=True,sides='fblr'):
    if 'f' in sides: wall((x0,y0),(x1,y0),z0,z1,part,front,cren)
    if 'b' in sides: wall((x1,y1),(x0,y1),z0,z1,part,None,cren)
    if 'l' in sides: wall((x0,y1),(x0,y0),z0,z1,part,slit,cren)
    if 'r' in sides: wall((x1,y0),(x1,y1),z0,z1,part,slit,cren)
def slit(m,z): return False
def slits(cs,a,b,w=.45): return lambda m,z: a<z<b and any(abs(m-c)<w for c in cs)
def any_(*f): return lambda m,z: any(g(m,z) for g in f)
def arch(c,w,h): return lambda m,z: abs(m-c)<w and z<h+math.sqrt(max(0,w*w-(m-c)**2))
GX,DX=-9.0,-2.2             # gate centre, keep door centre
# gatehouse: two round towers with stepped caps, arch between
for x in (GX-4.6,GX+4.6): ring(x,0,2.3,0,11,'gate',cren=False,hole=lambda a,z:4<z<6.5 and abs(math.sin(a)+1)<.02);ring(x,0,2.75,11,13,'gate',cren=False);cone(x,0,2.75,13,'gate')
wall((GX-2.6,0),(GX+2.6,0),0,8,'gate',arch(2.6,2.0,4))
# curtain walls and wings
wall((-23,1),(GX-6.8,1),0,6,'left',slits((2.5,4.5),2,4));box(-27,-21.5,-.5,5,0,7.5,'left',slits((2.7,),2.5,4.5))
wall((GX+6.8,1),(7,1),0,7,'right',slits((2,3.5,5,6.5),3,4.5))
box(7,9.6,-.4,2.2,0,11,'right',slits((1.3,),7,8.5))
ring(14.5,6,7,0,7,'right',a0=math.pi*1.18,a1=math.pi*1.82,hole=lambda a,z:3<z<4.5 and int(a*9)%3==0)
box(20,25,1,7,0,11,'right',slits((2.5,),4,6))
wall((-26,5),(-26,22),0,6,'back');wall((24,7),(24,22),0,6,'back');wall((24,22),(-26,22),0,6,'back')
# keep: big shaft, corbelled balcony, upper tower with corner turrets
K=(-6,6,8,20)
box(*K,0,19,'keep',any_(arch(6+DX,1.9,4),slits((4,8),11.5,16)),cren=False)
box(-6.5,6.5,7.5,20.5,19,20.5,'keep')
box(-4.5,4.5,9.5,18.5,19,28,'top',any_(slits((4.5,),21,25),slits((2.2,6.8),25.5,26.8)),cren=False)
box(-4.9,4.9,9.1,18.9,28,29,'top')
for x in(-4.6,4.6):
    for y in(9.4,18.6): box(x-1.1,x+1.1,y-1.1,y+1.1,28,31,'top')
# lower tower attached on the right
box(6,14,9,17,0,16,'side',slits((2.5,5.5),8,11));box(5.6,14.4,8.6,17.4,16,17,'side')
A=np.array([b[:7] for b in B]);PART=np.array([b[7] for b in B]);N=len(A)
z=A[:,2];y=A[:,1]
# ---- timing, 24 fps, 360 frames
F=360
fall0=13+(1-np.clip(z/31,0,1))*13+rng.uniform(0,5,N)
start={'gate':(74,3.6),'left':(82,5),'right':(78,5),'back':(96,5),'keep':(96,4.7),'side':(104,4.6),'top':(186-19*4.0,4.0)}
rise0=np.array([start[p][0]+zz*start[p][1] for p,zz in zip(PART,z)])+rng.uniform(0,7,N);RISE=13
vx=rng.normal(0,.10,N)+A[:,0]*.004;vy=rng.normal(-.05,.10,N);spin=rng.normal(0,.09,N);tilt=rng.normal(0,.09,N)
KEEPER=int(np.argmin(np.hypot(A[:,0]+4.6,A[:,1]+2.3)+z*50))
def pose(f):
    """x,y,z,yaw,tilt,visible of every block on frame f (1..360)"""
    P=A[:,:4].copy();ti=np.zeros(N);vis=np.ones(N,bool)
    if f<62:
        t=np.maximum(f-fall0,0);P[:,0]+=vx*t;P[:,1]+=vy*t;P[:,2]-=.075*t*t;P[:,3]+=spin*t;ti=tilt*t;vis=P[:,2]>-.3
    if f>=62:
        u=np.clip((f-rise0)/RISE,0,1);e=1-(1-u)**3;over=np.sin(u*np.pi)*.35*(u>.6)
        P[:,2]=-.35+(z+.35)*e+over*0;P[:,3]+=(1-e)*1.57;ti=(1-e)*.5;vis=u>0
    vis[KEEPER]=True
    if f<62 or not rise0[KEEPER]+RISE<f: P[KEEPER]=A[KEEPER,:4];ti[KEEPER]=0
    return P,ti,vis
# ---- camera: frame, position, look-at
W=[(1,(-19,-43,9.5),(-1.5,10,14.5)),(16,(-19,-42.5,9.3),(-1.5,10,14.2)),(40,(-17,-36,6.5),(-3,6,5)),(66,(-8.6,-13.5,1.7),(-5.2,-2.2,.9)),
(92,(-9.3,-12.6,1.8),(-7.2,0,2.8)),(124,(-9.4,-9.2,2.2),(-8,2,5.5)),(150,(-9.0,-4.6,2.5),(-6.6,8,5)),(166,(-8.0,1.6,2.6),(-2.2,12,4.4)),(182,(-3.6,7.0,2.7),(0,16.5,6.5)),
(196,(-.8,12.2,3.4),(.2,15.6,12)),(212,(0,13.8,8),(.1,14.6,24)),(232,(0,14,21),(0,16.5,41)),(246,(0,13.4,31.5),(0,25,50)),(262,(-1.5,6,39),(0,32,44)),
(284,(-9,-14,34),(-1,14,23)),(308,(-16.5,-35,19),(-1.5,10,16.5)),(334,(-19,-43.2,10.6),(-1.5,10,14.8)),(360,(-19,-43,9.5),(-1.5,10,14.5))]
def spline(t,v,q):
    n=len(t);h=np.diff(t);M=np.eye(n);r=np.zeros((n,v.shape[1]))
    for i in range(1,n-1):
        M[i,i-1:i+2]=h[i-1],2*(h[i-1]+h[i]),h[i];r[i]=6*((v[i+1]-v[i])/h[i]-(v[i]-v[i-1])/h[i-1])
    M[0,:2]=2,1;M[-1,-2:]=1,2;r[0]=6*(v[1]-v[0])/h[0]**2;r[-1]=-6*(v[-1]-v[-2])/h[-1]**2
    m=np.linalg.solve(M,r);i=np.clip(np.searchsorted(t,q,side='right')-1,0,n-2);a=(q-t[i])[:,None];H_=h[i][:,None]
    b=(v[i+1]-v[i])/H_-H_*(2*m[i]+m[i+1])/6;return v[i]+a*(b+a*(m[i]/2+a*(m[i+1]-m[i])/(6*H_)))
t=np.array([w[0] for w in W],float);q=np.arange(1,F+1,dtype=float)
CAM=spline(t,np.array([w[1] for w in W],float),q);AIM=spline(t,np.array([w[2] for w in W],float),q)
HFOV=52.0
def clearance(f):
    P,ti,vis=pose(f);d=P[vis,:3]-CAM[f-1];c,s=np.cos(P[vis,3]),np.sin(P[vis,3]);S=A[vis,4:7]/2
    lx=np.abs(d[:,0]*c+d[:,1]*s)-S[:,0];ly=np.abs(-d[:,0]*s+d[:,1]*c)-S[:,1];lz=np.abs(d[:,2])-S[:,2]
    return float(np.sqrt(np.maximum(lx,0)**2+np.maximum(ly,0)**2+np.maximum(lz,0)**2).min()) if vis.any() else 99
if __name__=='__main__':
    print('blocks',N,'last seated',round(float(rise0.max()+RISE)),'loop err',np.abs(CAM[0]-CAM[-1]).max())
    c=[(clearance(f),f) for f in range(1,F+1)];print('closest',[(round(a,2),b) for a,b in sorted(c)[:12]])
    v=np.linalg.norm(np.diff(CAM,axis=0),axis=1);print('speed max',v.max().round(2),int(v.argmax()+1),'min z',CAM[:,2].min().round(2))
    d=AIM-CAM;d/=np.linalg.norm(d,axis=1)[:,None];w=np.degrees(np.arccos(np.clip((d[1:]*d[:-1]).sum(1),-1,1)));print('turn max deg/frame',w.max().round(2),int(w.argmax()+1))
    json.dump({'fps':24,'frames':F,'hfov_deg':HFOV,'location':CAM.round(4).tolist(),'look_at':AIM.round(4).tolist()},open('camera.json','w'))
