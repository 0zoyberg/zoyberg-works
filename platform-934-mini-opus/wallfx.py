"""Step 8a: the pier parts around the lens, frames 140-166. One mesh holds every loose brick; vertices and a velocity
attribute (for motion blur) are written per frame, so nothing is keyed and every frame can be rendered on its own."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import step3_wall as W, materials as MT, steam
CAM=np.array([f['location'] for f in L.FR]); FPS=24.
def P(s): s=np.clip(np.asarray(s,float),1,360)-1; i=np.minimum(s.astype(int),358); return CAM[i]+(CAM[i+1]-CAM[i])*(s-i)[...,None]
def sm(a,b,x): t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
RM=.52                                                     # radius of the opening around the lens
FRONT=([130,138,140,142,143,145,147,150,151,152,153,155,160,170],[130,139.5,143.2,147.3,148.5,150.5,151.5,152.3,153.5,155.3,157.2,161.,170.,190.])
front=lambda t:float(np.interp(t,*FRONT))
class Loose:
    def __init__(s):
        if not os.path.exists(W.loose_file()): W.hero_rest()
        d=np.load(W.loose_file()); s.c,s.v,s.r,s.j,s.f=d['c'],d['v'],d['r'],d['j'],d['f']; rg=np.random.default_rng(5)
        S=np.arange(142,166,.05); Q=P(S); D=((s.c[:,None]-Q[None])**2).sum(2); i=D.argmin(1); s.s=S[i]
        T=P(s.s+.4)-P(s.s-.4); T/=np.linalg.norm(T,axis=1)[:,None]; n=s.c-Q[i]; n-=(n*T).sum(1)[:,None]*T; d_=np.linalg.norm(n,axis=1)
        keep=~((d_<.10)&(np.abs(s.c[:,0])<.42)&(s.s>149.2)&(s.s<153)); a=rg.uniform(0,TAU,len(s.c)); u=np.cross(T,(0,0,1.)); u/=np.linalg.norm(u,axis=1)[:,None]; w=np.cross(u,T); q=np.cos(a)[:,None]*u+np.sin(a)[:,None]*w
        n=np.where(d_[:,None]>.03,n/np.maximum(d_,1e-6)[:,None],q); s.n,s.T,s.d=n,T,d_
        for k in('c','v','r','j','s','n','T','d'): setattr(s,k,getattr(s,k)[keep])
        N=s.N=len(s.c); s.rx=rg.normal(size=(N,8)); s.u=rg.random((N,4))
        # turn each brick so its thin side faces the lens: the pier folds back like a curtain, not like rubble
        H=np.abs(s.v).max(1); la=np.where(H[:,1]>H[:,0],1,0); X=np.zeros((N,3,3)); ez=np.where((s.n[:,2]>=0)[:,None],s.n,-s.n); t=np.eye(3)[la]; sg=np.sign((t*s.T).sum(1)); sg[sg==0]=1; el=s.T*sg[:,None]; el-= (el*ez).sum(1)[:,None]*ez; el/=np.linalg.norm(el,axis=1)[:,None]
        o=np.cross(ez,el)                                    # local axes: z -> ez, long -> el, third -> +-o
        for k in range(N):
            M=np.zeros((3,3)); M[:,2]=ez[k]; M[:,la[k]]=el[k]; M[:,1-la[k]]=o[k]*(1 if la[k]==0 else -1); X[k]=M
        s.ax,s.an=[],[]
        for k in range(N): A,g=Matrix(X[k]).to_quaternion().to_axis_angle(); s.ax.append(A); s.an.append(g if g<math.pi else g-TAU)
        s.ax=np.array(s.ax);s.an=np.array(s.an)
    def state(s,t):
        """centre offsets, rotation matrices, looseness 0..1, mortar scale"""
        if t>=166.4: return s.c,np.tile(np.eye(3),(s.N,1,1)),np.zeros(s.N),np.ones(s.N)
        u=front(t)-s.s+s.rx[:,0]*.35; op=sm(0,3.4,u); lo=sm(-5.5,-.5,u-1.6*np.maximum(s.d-.35,0))*(1-sm(.85,1.2,s.d)); win=1-sm(.62,1.2,s.d)
        R=RM*(1+.16*s.rx[:,1]).clip(.75,1.5)*win*(op+.035*np.maximum(u-3.4,0)*op); r2=np.sqrt(s.d**2+R**2); c=s.c+s.n*(r2-s.d)[:,None]; q=1-s.d/np.maximum(r2,1e-6)
        ex=sm(151.6,153.2,s.s)*op*win; k=np.maximum(u-1.,0); go=(1-np.exp(-k/7.))*ex; c=c+s.T*(go*(.5+1.5*s.u[:,1]))[:,None]+s.n*(go*(.35+1.5*s.u[:,2]))[:,None]          # bricks of the far face travel on ahead of the lens and open outwards
        out=np.where(s.c[:,0]>.24,s.u[:,0]*.34,np.where(s.c[:,0]<-.24,-s.u[:,0]*.26,0))*op*win; c=c+np.stack([out,0*out,0*out],1)+s.T*(s.rx[:,2]*.05*op*win)[:,None]
        c[:,2]=np.maximum(c[:,2],.07); ph=s.rx[:,3:6]*9; c=c+np.sin(t*(1.5+.5*s.u[:,1:4])+ph)*.0042*lo[:,None]*(1-.5*op)[:,None]
        g=s.an*np.clip(q*1.15,0,1)*op; ax=s.ax*g[:,None]+s.rx[:,3:6]*(.20*op*win*np.clip(.3+q*1.5,0,1)+.022*lo+go*.9)[:,None]+np.sin(t*1.3+ph)*.012*lo[:,None]
        a=np.linalg.norm(ax,axis=1); k=ax/np.maximum(a,1e-9)[:,None]; K=np.zeros((s.N,3,3)); K[:,0,1]=-k[:,2];K[:,0,2]=k[:,1];K[:,1,0]=k[:,2];K[:,1,2]=-k[:,0];K[:,2,0]=-k[:,1];K[:,2,1]=k[:,0]
        M=np.eye(3)+np.sin(a)[:,None,None]*K+(1-np.cos(a))[:,None,None]*(K@K); return c,M,lo,1-.42*sm(.12,.8,lo)
    def verts(s,t):
        c,M,lo,ms=s.state(t); B=np.einsum('nij,nkj->nki',M,s.v)+c[:,None]
        J=s.jv*s.j[:,None]*ms[:,None,None]; J=np.einsum('nij,nkj->nki',M,J)+c[:,None]; lim=np.array((.6-.027,1.5-.024,99.)); rest=(ms>.999)[:,None,None]; J=np.where(rest,np.clip(J,-lim,lim),J); return np.concatenate([B.reshape(-1,3),J.reshape(-1,3)]).astype(np.float32),lo
    def build(s,col):
        v=[]
        for sx in(-1,1):
            for sy in(-1,1):
                for sz in(-1,1):
                    for a in range(3): q=np.array((sx,sy,sz))*.985; q=q.astype(float); q[a]=(sx,sy,sz)[a]; v.append(q)
        s.jv=np.array(v)[None]; m=MB(3); nv=s.v.shape[1]; V,_=s.verts(300.); F=s.f
        m.V=[V.astype(float)]; m.n=len(V); m.mats=['brickhero','mortar']; m.F=[tuple(k*nv+i for i in q) for k in range(s.N) for q in F]+[tuple(s.N*nv+k*24+i for i in q) for k in range(s.N) for q in BOXF]
        m.M=[0]*(s.N*len(F))+[1]*(s.N*len(BOXF)); m.R=list(np.repeat(s.r,len(F)))+list(np.repeat(s.r,len(BOXF))); me=m.mesh('LOOSE'); me.materials.append(fxmat('brickhero')); me.materials.append(fxmat('mortar'))
        a=me.attributes.new('rest','FLOAT_VECTOR','POINT'); a.data.foreach_set('vector',V.ravel()); me.attributes.new('velocity','FLOAT_VECTOR','POINT'); me.attributes.new('fresh','FLOAT','POINT'); s.nv=nv; s.me=me; o=bpy.data.objects.new('HERO_LOOSE',me); col.objects.link(o); return o
    def set(s,t):
        V,lo=s.verts(t); A,_=s.verts(t-.25); B,_=s.verts(t+.25) if t<166 else (V,0); s.me.vertices.foreach_set('co',V.ravel()); vel=(B-A)/.5*FPS if t<166 else V*0
        s.me.attributes['velocity'].data.foreach_set('vector',vel.astype(np.float32).ravel()); s.me.attributes['fresh'].data.foreach_set('value',np.concatenate([np.repeat(lo,s.nv),np.repeat(lo,24)]).astype(np.float32)); s.me.update()
def fxgroup():
    g=bpy.data.node_groups.get('MINIATURE_FX')
    if g: return g
    g=MT.miniature().copy(); g.name='MINIATURE_FX'; at=g.nodes.new('ShaderNodeAttribute'); at.attribute_name='rest'          # paint and relief travel with the brick
    for l in [l for l in g.links if l.from_node.type=='TEX_COORD']: g.links.new(at.outputs['Vector'],l.to_socket)
    return g
def fxmat(base):
    """same brick in both worlds: colour runs from ordinary to magic with WORLD, broken faces show clean clay"""
    n='fx_'+base
    if n in bpy.data.materials: return bpy.data.materials[n]
    m=bpy.data.materials.new(n); m.use_nodes=True; nt=m.node_tree; nt.nodes.clear(); ln=nt.links.new; out=nt.nodes.new('ShaderNodeOutputMaterial'); g=nt.nodes.new('ShaderNodeGroup'); g.node_tree=fxgroup(); wv=nt.nodes.new('ShaderNodeValue'); wv.name='WORLD'; at=nt.nodes.new('ShaderNodeAttribute'); at.attribute_name='rnd'; re=nt.nodes.new('ShaderNodeAttribute'); re.attribute_name='rest'; fr=nt.nodes.new('ShaderNodeAttribute'); fr.attribute_name='fresh'
    A,B=dict(MT.S[base+'_ord']),dict(MT.S[base+'_mag'])
    def ramp(c):
        if not isinstance(c,list): return c
        r=nt.nodes.new('ShaderNodeValToRGB'); cr=r.color_ramp
        while len(cr.elements)<len(c): cr.elements.new(.5)
        for i,q in enumerate(c): cr.elements[i].position=i/(len(c)-1)
        for i,q in enumerate(c): cr.elements[i].color=(*q,1)
        ln(at.outputs['Fac'],r.inputs[0]); return r.outputs[0]
    no=nt.nodes.new('ShaderNodeTexNoise'); no.inputs['Scale'].default_value=.35; no.inputs['Detail'].default_value=5; ln(re.outputs['Vector'],no.inputs['Vector']); sp=nt.nodes.new('ShaderNodeSeparateXYZ'); ln(re.outputs['Vector'],sp.inputs[0]); f=MT._math(nt,'ADD',MT._math(nt,'MULTIPLY',MT._smooth(nt,no.outputs[0],.48,.72),.45),MT._math(nt,'MULTIPLY',MT._smooth(nt,sp.outputs[2],1.1,0.),.35),clamp=True)
    ca=MT._mix(nt,f,ramp(A.pop('c')),(.075,.062,.048)); cb=MT._mix(nt,f,ramp(B.pop('c')),(.018,.016,.016)); c=MT._mix(nt,wv.outputs[0],ca,cb)
    raw=MT._mix(nt,at.outputs['Fac'],(.50,.27,.14),(.62,.42,.24)) if base=='brickhero' else (.40,.34,.26); c=MT._mix(nt,MT._math(nt,'MULTIPLY',fr.outputs['Fac'],.62),c,raw); ln(c,g.inputs['Color'])
    for k,v in A.items(): g.inputs[k.replace('_',' ')].default_value=(*v,1) if isinstance(v,tuple) else v
    m['par']=[A.get('Dust',.35),B.get('Dust',.35),A.get('Rough'),B.get('Rough')]; g.name='G'; dc=MT._mix(nt,wv.outputs[0],MT.DUST,MT.SNOW); ln(dc,g.inputs['Dust Color']); ln(MT._mix(nt,wv.outputs[0],A.get('Wear_Color',(.5,.46,.4)),B.get('Wear_Color',(.5,.46,.4))),g.inputs['Wear Color']); ln(g.outputs[0],out.inputs[0]); return m
def world_value(t): return float(sm(148.,157.,t))
# ---------------------------------------------------------------- crumbs of mortar and brick
def crumbs(t,L0,n=800):
    r=np.random.default_rng(21); i=r.choice(L0.N,n,p=(w:=np.exp(-(L0.d/.45)**2))/w.sum()); t0=np.interp(L0.s[i]-r.uniform(-1,3.5,n),FRONT[1],FRONT[0]); a=t-t0; life=r.uniform(9,17,n); k=(a>0)&(a<life); m=MB(9)
    if not k.any(): return None
    p0=L0.c[i]+r.normal(0,.05,(n,3)); v=L0.n[i]*r.uniform(.0,.05,n)[:,None]+r.normal(0,.013,(n,3))+L0.T[i]*r.normal(.004,.02,n)[:,None]; ph=(1-np.exp(-a*.10))/.10; pos=lambda a_: p0+v*((1-np.exp(-a_*.10))/.10)[:,None]+np.array((0,0,-.0011))*(a_**2)[:,None]
    s=np.exp(r.normal(math.log(.018),.5,n)).clip(.007,.05)*np.clip(a/1.5,0,1)*(1-sm(.7,1,a/life)); q=pos(a); vel=(pos(a+.25)-pos(a-.25))/.5*FPS; c=P(t); k&=np.linalg.norm(q-c,axis=1)>.13
    base=np.array([(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)])*.6; Fq=[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]; VV=[]
    for j in np.where(k)[0]:
        rj=np.random.default_rng(j); B=(base+rj.normal(0,.28,(8,3)))*np.array((1.3,1,.7)); R=np.array(Matrix.Rotation(a[j]*rj.normal(0,.35)+rj.uniform(0,6),3,Vector(rj.normal(size=3)).normalized())); m.add(B@R.T*s[j]+q[j],Fq,'mortar_ord' if rj.random()<.6 else 'brick_ord'); VV.append(np.repeat(vel[j][None],8,0))
    return (m,np.concatenate(VV)) if VV else None
def add_velocity(me,v): a=me.attributes.new('velocity','FLOAT_VECTOR','POINT'); a.data.foreach_set('vector',np.asarray(v,np.float32).ravel())
# ---------------------------------------------------------------- lamps hidden behind the bricks
def lamps(t):
    """name -> (position, energy). A runs just above the lens, B sits behind the bricks that are still closed"""
    k=float(sm(140.,144.,t)*(1-sm(156.,164.,t))); fr=min(max(front(t),149.4),153.); a=P(t+1.0)+np.array((0,0,.30)); far=1-.90*float(sm(149.7,151.3,t))
    return {'FX_A':(a,k*float(sm(147.,149.5,t))),'FX_B':(P(min(fr+.8,153.0)),k*far),'FX_C':(P(min(fr-.7,152.2))+np.array((0,0,-.24)),k*float(sm(142.8,145.5,t))*(.45+.55*far))}
POWER={'FX_A':1.3,'FX_B':7.,'FX_C':1.8}
class WallFX:
    def __init__(s): s.col=coll('WALLFX'); s.L=Loose(); s.o=s.L.build(s.col); s.lp={n:point(s.col,n,(0,0,0),0,(1,.56,.22),.07) for n in POWER}; s.last=None
    def set(s,t):
        k=t if 139<=t<=166 else 300
        if k!=s.last: s.L.set(k); s.last=k
        for m in('fx_brickhero','fx_mortar'):
            M=bpy.data.materials[m]; v=world_value(t) if t<345 else 0.; M.node_tree.nodes['WORLD'].outputs[0].default_value=v; g=M.node_tree.nodes['G']; p=M['par']; g.inputs['Dust'].default_value=p[0]+(p[1]-p[0])*v; g.inputs['Rough'].default_value=p[2]+(p[3]-p[2])*v
        for n,(p,e) in lamps(t).items(): o=s.lp[n]; o.location=p; o.data.energy=e*POWER[n] if t<345 else 0; o.hide_render=o.data.energy<1e-4
        o=bpy.data.objects.get('CRUMBS')
        if o: bpy.data.meshes.remove(o.data)
        if 139<=t<=170:
            q=crumbs(t,s.L)
            if q: ob=q[0].obj('CRUMBS',s.col); add_velocity(ob.data,q[1])
