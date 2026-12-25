"""Steam: particles carried by a turbulent, divergence-free flow, gathered into OpenVDB density. Deterministic for every frame."""
from common import *
import openvdb as vdb
def flow(n=48,seed=5):
    """tileable curl-noise vector grid"""
    p=os.path.join(HERE,f'build/cache/flow_{n}_{seed}.npy')
    if os.path.exists(p): return np.load(p)
    r=np.random.default_rng(seed); k=np.fft.fftfreq(n)*n; kx,ky,kz=np.meshgrid(k,k,k,indexing='ij'); q=np.sqrt(kx**2+ky**2+kz**2); q[0,0,0]=1
    amp=np.where((q>=1.5)&(q<16),q**-2.6,0); A=[np.fft.fftn(r.normal(size=(n,)*3))*amp for _ in range(3)]
    c=lambda a,b:np.real(np.fft.ifftn(1j*a-1j*b)); v=np.stack([c(ky*A[2],kz*A[1]),c(kz*A[0],kx*A[2]),c(kx*A[1],ky*A[0])],-1); v/=np.sqrt((v**2).sum(-1).mean()); os.makedirs(os.path.dirname(p),exist_ok=True); np.save(p,v.astype(np.float32)); return v
def samp(V,p):
    n=V.shape[0]; i=np.floor(p).astype(int); f=(p-i).astype(np.float32); i%=n; j=(i+1)%n; o=0
    for a in(0,1):
        for b in(0,1):
            for c in(0,1):
                w=(f[:,0] if a else 1-f[:,0])*(f[:,1] if b else 1-f[:,1])*(f[:,2] if c else 1-f[:,2]); o=o+V[(j if a else i)[:,0],(j if b else i)[:,1],(j if c else i)[:,2]]*w[:,None]
    return o
class Steam:
    def __init__(s,emit,life,scale,turb,rise,drag,drift=(0,0,0),bounds=None,seed=1,fade=.6,dif=0.,hf=1.,ramp=0.):
        s.dif=dif;s.hf=hf;s.ramp=ramp
        s.emit=emit;s.life=life;s.scale=scale;s.turb=turb;s.rise=rise;s.drag=drag;s.drift=np.array(drift);s.b=bounds;s.fade=fade
        s.V=flow(); s.r=np.random.default_rng(seed); s.p=np.zeros((0,3));s.v=np.zeros((0,3));s.a=np.zeros(0);s.w=np.zeros(0)
    def step(s,t):
        p,v,w=s.emit(t,s.r); s.p=np.concatenate([s.p,p]);s.v=np.concatenate([s.v,v]);s.a=np.concatenate([s.a,s.r.random(len(p))]);s.w=np.concatenate([s.w,w])
        g=np.clip(s.a/18,.08,1)[:,None]; off=np.array((0,0,-t*.10*s.scale)); u=samp(s.V,s.p*s.scale+off)+.75*s.hf*samp(s.V,s.p*s.scale*2.7+off*2+9)+.5*s.hf*samp(s.V,s.p*s.scale*6.5+off*3+21)
        s.v=s.v*(1-s.drag)+np.array((0,0,s.rise))*s.drag+s.drift*s.drag; s.p=s.p+s.v+u*s.turb*g+s.r.normal(0,1,s.p.shape)*s.dif*(np.clip(.35+s.a/45,0,2)[:,None] if s.ramp else 1); s.a+=1
        if s.b:                                             # slide along walls, floor and roof
            for k in range(3): s.p[:,k]=np.clip(s.p[:,k],s.b[0][k],s.b[1][k])
        k=s.a<s.life; s.p,s.v,s.a,s.w=s.p[k],s.v[k],s.a[k],s.w[k]
    def grid(s,vx,blur=1):
        lo=np.floor(s.p.min(0)/vx).astype(int)-4; hi=np.ceil(s.p.max(0)/vx).astype(int)+5; n=hi-lo; q=s.p/vx-lo; w=s.w*np.clip(1-s.a/s.life,0,1)**s.fade; w=w*np.clip(s.a/s.ramp,.03,1)**1.3 if s.ramp else w; D=np.zeros(int(np.prod(n)),np.float32); i=np.floor(q).astype(int); f=q-i
        for a in(0,1):
            for b in(0,1):
                for c in(0,1): ww=w*(f[:,0] if a else 1-f[:,0])*(f[:,1] if b else 1-f[:,1])*(f[:,2] if c else 1-f[:,2]); D+=np.bincount(((i[:,0]+a)*n[1]+i[:,1]+b)*n[2]+i[:,2]+c,ww,len(D)).astype(np.float32)
        D=D.reshape(n)
        for _ in range(blur):
            for ax in range(3): D=.5*D+.25*(np.roll(D,1,ax)+np.roll(D,-1,ax))
        return D,lo
def save(D,lo,vx,path,name='density'):
    g=vdb.FloatGrid(0.); g.copyFromArray(D,tolerance=D.max()*.0015); g.name=name; g.gridClass=vdb.GridClass.FOG_VOLUME
    m=vdb.createLinearTransform([[vx,0,0,0],[0,vx,0,0],[0,0,vx,0],[lo[0]*vx,lo[1]*vx,lo[2]*vx,1]]); g.transform=m; vdb.write(path,grids=[g])
def disc(r,n,c,rad,ax=(0,0,1)):
    X,Y,D=basis(ax); a=r.uniform(0,TAU,n); q=rad*np.sqrt(r.random(n)); return np.array(c)+(q*np.cos(a))[:,None]*X+(q*np.sin(a))[:,None]*Y
def wall_thread():
    """leaks out of the joints of the pier at Y=0, gathers into one thread"""
    J=[(-.60,-.70,1.632),(-.60,-.40,1.224),(-.60,-.05,1.734),(-.60,.20,1.428),(-.60,.42,1.020)]          # five bed joints, z on a course line
    def e(t,r):
        P=[];V=[]
        for i,j in enumerate(J):
            n=int(1100*(.6+.4*math.sin(t*.17+i*2.1))); p=np.array(j)+np.stack([np.zeros(n),r.uniform(-.16,.16,n),r.normal(0,.002,n)],1); v=np.stack([-r.uniform(.008,.016,n),r.normal(0,.0008,n)-.038*(p[:,1]+.15),r.normal(.010,.0015,n)],1); P.append(p);V.append(v)
        P=np.concatenate(P);V=np.concatenate(V); return P,V,np.ones(len(P))
    return Steam(e,118,1.9,.0135,.066,.05,drift=(-.0185,-.0060,0),bounds=((-9,-9,.02),(-.605,9,9)),seed=3,dif=.0068,fade=.45,ramp=22.)
def engine_steam(first=130,spread=.030,turb=.09,hf=1.2,dif=.026,scale=2.0):
    fr=L.FR; X,Y=L.ENG_X,L.ENG_Y
    def e(t,r):
        s=fr[min(max(t,1),360)-1]['train_shift_y']; pv=fr[min(max(t-1,1),360)-1]['train_shift_y']; sp=abs(s-pv); go=t>=196
        # the chimney: idle breath, then beats that follow the wheels
        beat=.5+.5*math.cos(4*(-s/.915)+(.0 if sp>.002 else t*.22)); n=int(1500+(9000*(.25+.75*beat**2) if go else 700*(1+math.sin(t*.2)))); p=disc(r,n,(X,Y+2.72+s,2.98),.17); v=np.stack([r.normal(0,spread,n),r.normal(0,spread,n),r.uniform(.12,.20,n)*(1.35 if go else .55)],1); P=[p];V=[v];W=[np.full(n,1. if go else .55)]
        # cylinder cocks, low and wide, just before and after the start
        k=math.exp(-((t-214)/16.)**2)
        for sd in(-1,1):
            n=int(500+5200*k); p=disc(r,n,(X+sd*1.05,Y+2.5+s,-.55),.05); v=np.stack([sd*r.uniform(.01,.11,n)*(k+.15),-r.uniform(.03,.17,n)*(k+.1),r.normal(.004,.012,n)],1); P.append(p);V.append(v);W.append(np.full(n,.8))
        n=350; p=disc(r,n,(X,Y+6.35+s,2.95),.10); P.append(p);V.append(np.stack([r.normal(0,.006,n),r.normal(0,.006,n),r.uniform(.05,.09,n)],1));W.append(np.full(n,.6))
        n=450; p=disc(r,n,(X-1.0,Y+11.4+s,-.4),.06); P.append(p);V.append(np.stack([-r.uniform(.0,.05,n),r.normal(0,.02,n),r.normal(.01,.01,n)],1));W.append(np.full(n,.6))
        return np.concatenate(P),np.concatenate(V),np.concatenate(W)
    return Steam(e,64,scale,turb,.075,.045,drift=(.004,.02,0),bounds=((.7,-200,-.88),(31.2,59.5,17.5)),seed=4,dif=dif,hf=hf),first
def make(frame,which,out,vx):
    import time; t0=time.time()
    if which=='wall': S=wall_thread(); rng=range(frame-120,frame+1)
    else: S,f=engine_steam(); rng=range(max(f,frame-66),frame+1)
    for t in rng: S.step(t)
    D,lo=S.grid(vx,1); D=D/(vx**3)*1e-6; save(D,lo,vx,out); np.save(os.path.join(HERE,f'build/steam_{which}.npy'),np.array([np.percentile(q[q>q.max()*.02],[50,90,99,100]) for q in (D.sum(0)*vx,D.sum(1)*vx)])); print('STEAM',which)
    print('  ',which,frame,'particles',len(S.p),'grid',D.shape,'max',round(float(D.max()),3),'p99',round(float(np.percentile(D[D>0],90)),3),f'{time.time()-t0:.1f}s')
def volume(col,name,path,dens,color=(1,1,1),aniso=.25):
    v=bpy.data.volumes.new(name); v.filepath=path; v.grids.load(); o=bpy.data.objects.new(name,v); col.objects.link(o)
    m=bpy.data.materials.new('steam_'+name); m.use_nodes=True; nt=m.node_tree; nt.nodes.clear(); a=nt.nodes.new('ShaderNodeAttribute'); a.attribute_name='density'; mu=nt.nodes.new('ShaderNodeMath'); mu.operation='MULTIPLY'; mu.inputs[1].default_value=dens
    s=nt.nodes.new('ShaderNodeVolumePrincipled'); s.inputs['Color'].default_value=(*color,1); s.inputs['Anisotropy'].default_value=aniso; s.inputs['Density Attribute'].default_value=''; u=nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(a.outputs['Fac'],mu.inputs[0]); nt.links.new(mu.outputs[0],s.inputs['Density']); nt.links.new(s.outputs[0],u.inputs['Volume']); v.materials.append(m); return o
