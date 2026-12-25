"""Step 8b: steam and dust for the whole film. Each cloud is one continuous simulation, saved for every frame, so it cannot flicker.
usage: ./run.sh steam_film.py wall|engine|dust|bank|clear [...]"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import steam, time, wallfx as WX
D_=os.path.join(HERE,'build/steam_film'); path=lambda k,f:os.path.join(D_,f'{k}_{f:03d}.vdb')
sm=WX.sm; CAM=WX.CAM; SH=np.array([f['train_shift_y'] for f in L.FR])
def write(k,f,D,lo,vx):
    """the whole box stays active (a trace of density everywhere): Cycles then sees one closed hull, and a lens inside the cloud is handled right"""
    if CAP.get(k): D=np.minimum(D,CAP[k]/SHADE[k]['dens'])          # thicker than this looks the same and only slows the light down
    m=float(D.max()); g=steam.vdb.FloatGrid(0.); g.copyFromArray(np.maximum(D,m*1e-7).astype(np.float32),tolerance=0.); g.name='density'; g.gridClass=steam.vdb.GridClass.FOG_VOLUME
    g.transform=steam.vdb.createLinearTransform([[vx,0,0,0],[0,vx,0,0],[0,0,vx,0],[lo[0]*vx,lo[1]*vx,lo[2]*vx,1]]); steam.vdb.write(path(k,f),grids=[g])
def wall():
    S=steam.wall_thread()
    for t in range(-60,151):
        S.step(t)
        if t>=20: D,lo=S.grid(.024,1); write('wall',t,D/(.024**3)*1e-6*float(sm(20,60,t))*float(np.interp(t,[118,142],[1.,.45])),lo,.024)
def engine():
    S,first=steam.engine_steam()
    for t in range(80,345):
        S.step(t)
        if t>=151: D,lo=S.grid(.07,1); write('engine',t,D/(.07**3)*1e-6,lo,.07)
def dust():
    """mortar dust: leaves every brick as it works loose, hangs in the opening, thins out on the magic side"""
    B=WX.Loose(); B.jv=None; w=np.exp(-(B.d/.42)**2); r=np.random.default_rng(3); prev=[np.zeros(B.N)]
    def e(t,rg):
        c,M,lo,ms=B.state(float(t)); g=np.maximum(lo-prev[0],0)*w; prev[0]=lo; n=int(min(g.sum()*260,60000))+int(300*(140<=t<=162))+int(500*(142<t<158))*(t<158)
        p=(g+1e-4*w)/(g+1e-4*w).sum(); i=rg.choice(B.N,n,p=p); q=c[i]+rg.normal(0,.055,(n,3)); v=B.n[i]*rg.uniform(-.012,.02,n)[:,None]+B.T[i]*rg.uniform(.0,.05,n)[:,None]+rg.normal(0,.006,(n,3)); return q,v,np.ones(n)
    S=steam.Steam(e,26,3.2,.020,-.002,.06,drift=(.05,.05,0),bounds=((-3,-4,.03),(6,8,5)),seed=8,dif=.010,hf=1.3,fade=.9)
    for t in range(139,186):
        S.step(t)
        if t>=141 and len(S.p):
            D,lo=S.grid(.03,1); g=[((np.arange(D.shape[i])+lo[i])*.03-CAM[t-1][i])**2 for i in range(3)]; q=np.sqrt(g[0][:,None,None]+g[1][None,:,None]+g[2][None,None])
            write('dust',t,D/(.03**3)*1e-6*(.04+.96*sm(.35,1.0,q))*float(np.interp(t,[150,153,158],[1.,.45,.3])),lo,.03)          # the lens pushes the dust aside, or it would only see brown fog
def fill(c,look,n,far,r,seed,lo_=.10):
    """torn, patchy cloud that fills the view from the lens to far cm away: positions and weights"""
    w=np.array(look)-c; w/=np.linalg.norm(w); u=np.cross(w,(0,0,1)); u/=np.linalg.norm(u); v=np.cross(u,w); d=r.uniform(-1.,far,n); k=np.maximum(d,1.)*.85+3.2
    p=c+w*d[:,None]+u*(r.uniform(-1,1,n)*k)[:,None]+v*(r.uniform(-1,1,n)*k)[:,None]; N=fbm(p*.16+seed,4); return p,(k/21)**2*(lo_+1.9*sm(-.10,.55,N)**1.5)
def bank():
    """the engine blows off steam: a torn cloud that swells out from the cylinders, reaches the lens and closes over it. Rides with the train"""
    r=np.random.default_rng(30); c=CAM[343]-np.array((0,SH[343],0)); e0=np.array((L.ENG_X,L.ENG_Y+1.,.1)); lk=np.array(L.cam_at(344)['look_at'])-np.array((0,SH[343],0)); p,wt=fill(c,lk,1500000,27,r,3); k=p[:,2]>-1.5; p,wt=p[k],wt[k]
    q=fbm(p*.30+9,3); S=steam.Steam(lambda t,r:(np.zeros((0,3)),np.zeros((0,3)),np.zeros(0)),900,1.0,.24,.05,.05,drift=(0,0,.03),seed=14,dif=.03,hf=1.2,fade=0.); S.p=p;S.v=np.zeros_like(p);S.a=np.full(len(p),20.)
    for t in range(306,345):
        d=S.p-e0; re=np.linalg.norm(d,axis=1); S.p=S.p+d/np.maximum(re,1.)[:,None]*(.16*np.exp(-re/9))[:,None]; S.w=wt; S.step(t); S.w=wt
        if t<316: continue
        R=float(np.interp(t,[314,318,322,326,330,334,338,341,344],[.6,2.0,3.6,5.6,8.6,13.,20.,29.,36.])); ed=R*.62; ok=S.p[:,2]>-1.5; S.w=wt*(1-sm(R-ed,R,re+q*min(R*.55,4.)))*ok; vx=.17; h=S.w>1e-4; Q=S.p,S.v,S.a,S.w; S.p,S.v,S.a,S.w=[z[h] for z in Q]; D,lo=S.grid(vx,2); S.p,S.v,S.a,S.w=Q
        write('bank',t,D/(vx**3)*1e-6*float(np.interp(t,[316,322,330,336,341,342,344],[.5,.5,.35,.6,2.6,7.,8.])),lo+np.array((0,round(SH[t-1]/vx),0)),vx)
def clear():
    """after the hidden cut: the same white cloud in front of the first view, torn open by its own eddies"""
    r=np.random.default_rng(31); c=CAM[344]; p,wt=fill(c,L.cam_at(345)['look_at'],1100000,21,r,3); n=len(p)
    S=steam.Steam(lambda t,r:(np.zeros((0,3)),np.zeros((0,3)),np.zeros(0)),900,1.0,.34,.05,.05,drift=(-.06,-.16,.10),seed=14,dif=.03,hf=1.2,fade=0.); S.p=p;S.v=np.zeros((n,3));S.a=np.full(n,20.);S.w=wt
    for t in range(332,361):
        S.step(t)
        if t<345: continue
        vx=.2; D,lo=S.grid(vx,2); f=(math.exp(-max(t-347,0)/2.0)*(1-float(sm(353,360,t)))) if t<360 else 0
        if f>0: write('clear',t,D/(vx**3)*1e-6*f,lo,vx)
CAP=dict(bank=2.2,clear=2.2)
# ---------------------------------------------------------------- how each cloud is shaded: extinction, own light (0 = only lit by the scene)
def glow(f): return float(np.exp(np.interp(f,[316,324,331,337,341,342,347,349,352,356,360],np.log([.03,.10,.55,3.,16.,22.,22.,7.,1.6,.45,.2]))))
SHADE=dict(wall=dict(dens=8.5),engine=dict(dens=95.),dust=dict(dens=9.,color=(.93,.80,.66),aniso=.35),bank=dict(dens=9000.,glow=True),clear=dict(dens=26000.,glow=True))
def clouds(f):
    k=[]
    if f<=150: k.append('wall')
    if 151<=f<=344: k.append('engine')
    if 141<=f<=185: k.append('dust')
    if 316<=f<=344: k.append('bank')
    if f>=345: k.append('clear')
    return [q for q in k if os.path.exists(path(q,f))]
def place(f,col):
    """swap in this frame's clouds"""
    for o in [o for o in bpy.data.objects if o.name.startswith('V_')]: bpy.data.volumes.remove(o.data)
    for k in clouds(f):
        s=SHADE[k]; mn='cloud_'+k; m=bpy.data.materials.get(mn)
        if not m:
            m=bpy.data.materials.new(mn); m.use_nodes=True; nt=m.node_tree; nt.nodes.clear(); a=nt.nodes.new('ShaderNodeAttribute'); a.attribute_name='density'; mu=nt.nodes.new('ShaderNodeMath'); mu.operation='MULTIPLY'; mu.inputs[1].default_value=s['dens']; p=nt.nodes.new('ShaderNodeVolumePrincipled'); p.inputs['Color'].default_value=(*s.get('color',(1,1,1)),1); p.inputs['Anisotropy'].default_value=s.get('aniso',.25); p.inputs['Density Attribute'].default_value=''; o=nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(a.outputs['Fac'],mu.inputs[0]); nt.links.new(mu.outputs[0],p.inputs['Density']); nt.links.new(p.outputs[0],o.inputs['Volume'])
            if s.get('glow'): g=nt.nodes.new('ShaderNodeMath'); g.operation='MULTIPLY'; g.name='GLOW'; nt.links.new(mu.outputs[0],g.inputs[0]); nt.links.new(g.outputs[0],p.inputs['Emission Strength']); p.inputs['Emission Color'].default_value=(1,.965,.92,1)
        if s.get('glow'): m.node_tree.nodes['GLOW'].inputs[1].default_value=glow(f); al=1-float(sm(337.5,341.,f)) if f<345 else float(sm(347.5,350.5,f)); [n for n in m.node_tree.nodes if n.type=='PRINCIPLED_VOLUME'][0].inputs['Color'].default_value=(al,al,al,1)          # solid white needs no scattering, it only costs time
        v=bpy.data.volumes.new('V_'+k); v.filepath=path(k,f); v.render.clipping=0.; v.grids.load(); v.materials.append(m); o=bpy.data.objects.new('V_'+k,v); col.objects.link(o)
if __name__=='__main__':
    os.makedirs(D_,exist_ok=True)
    for k in sys.argv[sys.argv.index('--')+1:]: t=time.time(); globals()[k](); fs=[x for x in os.listdir(D_) if x.startswith(k)]; print(f'CLOUD {k} {len(fs)} frames {sum(os.path.getsize(os.path.join(D_,x)) for x in fs)/2**20:.0f} MB {time.time()-t:.0f}s',flush=True)
