# The whole scene: palace, frost, snow, icicles, lamps, table, sparks, city, snowfall. Everything that moves is set in step(K).
import bpy,sys,os,math,time,importlib,numpy as np
R=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,R)
import ice as I, layout_fix as X
from mathutils import Vector,Matrix
MOTION='motion'                                            # the approved motion
M=importlib.import_module(MOTION);noise,waves=I.noise,I.waves
sm=lambda x:(lambda t:t*t*(3-2*t))(np.clip(x,0,1))
S=I.reset();g=np.random.default_rng(1885);mats=I.materials();SC={}
def obj(name,V,F,mat,smooth=True,**at):
    me=bpy.data.meshes.new(name);me.from_pydata(np.asarray(V).tolist(),[],np.asarray(F).tolist() if len(F) else []);me.polygons.foreach_set('use_smooth',[smooth]*len(F));me.materials.append(mat)
    for k,v in at.items(): me.attributes.new(k,'FLOAT','POINT').data.foreach_set('value',np.asarray(v,'f'))
    o=bpy.data.objects.new(name,me);S.collection.objects.link(o);return o
def coll(name,meshes):
    c=bpy.data.collections.new(name)
    for i,(V,F,mat,at) in enumerate(meshes):
        o=obj('%s%02d'%(name,i),V,F,mat,**at);S.collection.objects.unlink(o);c.objects.link(o)
    return c
def heightfield(x0,x1,y0,y1,step):
    n,m=int((x1-x0)/step)+1,int((y1-y0)/step)+1;xx,yy=np.meshgrid(x0+np.arange(n)*step,y0+np.arange(m)*step);return xx.ravel(),yy.ravel(),n,m
def cells(n,m,keep):
    f=(np.arange(m-1)[:,None]*n+np.arange(n-1)[None]).ravel();f=np.c_[f,f+1,f+n+1,f+n];f=f[keep[f].any(1)];u,q=np.unique(f,return_inverse=True);return u,q.reshape(-1,4)
def dist(x,y,A,far=6.):
    """distance in plan to the nearest block of A"""
    d=np.full(len(x),far)
    for a in A:
        k=np.where((np.abs(x-a[0])<far)&(np.abs(y-a[1])<far))[0];c,s=math.cos(a[3]),math.sin(a[3]);u,v=x[k]-a[0],y[k]-a[1];d[k]=np.minimum(d[k],np.hypot(np.maximum(np.abs(u*c+v*s)-a[4]/2,0),np.maximum(np.abs(v*c-u*s)-a[5]/2,0)))
    return d
# ================================================================== ice blocks and slush
ix=np.where(X.ON)[0];B=X.B[ix];OFF=(X.B-X.A)[ix,:3];land=M.land[ix];t0=M.t0[ix];n=len(ix);ring=X.K[ix]>0
ic,co,sc=I.library(mats);var,kind,base=I.choose(B[:,4],g,taper=X.K[ix]);jig=lambda s,c,k=1.:np.clip(g.normal(0,s,n),-c,c)*np.where(ring,k,1)
flip=g.integers(0,2,(n,2))*np.pi;ROT=np.c_[np.where(ring,0,flip[:,0])+jig(.010,.016,.4),np.where(ring,flip[:,0],0)+jig(.007,.012,.5),B[:,3]+np.where(ring,0,flip[:,1])+jig(.016,.028,.3)]
out=jig(.016,.03);POS=B[:,:3]+np.c_[-np.sin(B[:,3])*out,np.cos(B[:,3])*out,np.zeros(n)];SCL=np.c_[B[:,4]/base/.985*.975,g.uniform(.95,1,n),np.ones(n)]
# the turn and the shift of a few hundredths can press a block end into its neighbour at a corner: shorten that end until .022 is free
trims=0
for i in range(n):
    k=np.where((np.abs(POS[:,2]-POS[i,2])<.2)&(np.hypot(POS[:,0]-POS[i,0],POS[:,1]-POS[i,1])<(B[:,4]+B[i,4])/2+.3))[0];k=k[k!=i]
    if not len(k): continue
    u=np.array([np.cos(B[i,3]),np.sin(B[i,3])]);v=np.array([-u[1],u[0]]);d=POS[k,:2]-POS[i,:2];c_,s_=np.cos(B[k,3]),np.sin(B[k,3]);L2=B[k,4]/2*(SCL[k,0]*base[k]/B[k,4])
    hu=np.abs(u[0]*c_+u[1]*s_)*L2+np.abs(-u[0]*s_+u[1]*c_)*.25*SCL[k,1];hv=np.abs(v[0]*c_+v[1]*s_)*L2+np.abs(-v[0]*s_+v[1]*c_)*.25*SCL[k,1];x_=d@u;li=SCL[i,0]*base[i]
    for sg in (1,-1):
        m_=(sg*x_>0)&(np.abs(d@v)<.25*SCL[i,1]+hv-.03)&(np.abs(u[0]*c_+u[1]*s_)<.7);gap=sg*x_[m_]-li/2-hu[m_]
        if len(gap) and -.12<gap.min()<.022: q_=.022-gap.min();SCL[i,0]*=(li-q_)/li;POS[i,:2]-=sg*u*q_/2;li-=q_;x_=(POS[k,:2]-POS[i,:2])@u;trims+=1
for i,q_ in ((1944,.05),(2071,.05),(6776,.04)): SCL[i,0]*=1-q_/B[i,4]                                     # two corners the rule does not reach (a wedge, a merlon)
print('ends trimmed',trims)
u=g.random(n);clear=(kind==0)&(u<.13);hz=np.where(kind>0,1.,np.where(u<.50,g.uniform(.12,.4,n),g.uniform(.7,1.2,n)));hz[clear]=.04       # 13 % of the clear kind: light bends right through
fr=np.clip(g.normal(.58,.24,n),.14,1.1);fr[clear]=.18;mk=np.where(kind==2,g.uniform(.65,1,n),g.uniform(.65,1,n)*hz)
ISO=dict(sd=g.random(n),hz=hz,fr=fr,ti=g.beta(1.6,2.4,n),mk=mk,ht=np.zeros(n),fl=np.zeros(n),br=np.ones(n),em=np.zeros(n))
ICE=I.Moving('ice',ic,n,S,var,**ISO);COR=I.Moving('core',co,n,S,var,**ISO);COR.ob.visible_shadow=False
SLU=I.Moving('slush',sc,n,S,np.where(B[:,4]<.72,6+g.integers(0,3,n),g.integers(0,6,n))+np.where(X.JOIN[ix],0,9),sd=g.random(n));SS=np.c_[B[:,4]/.985/np.where(B[:,4]<.72,.5,1.),np.ones((n,2))];SR=np.c_[np.zeros((n,2)),B[:,3]]
# ================================================================== snow on ledges and battlements, icicles
# the short blocks at the gate edge stand on every second course: frozen slush closes the seam to the tower and gives each one a foot
def lump(sd):
    q=np.random.default_rng(900+sd);P,F=I.boxgrid(5,8,14,1.);h=np.array([.16,.235,.53]);v,nr=I.rounded(P,h,np.full(len(P),.11));return v+nr*(.055*noise(v*[1,1,1],waves(q,10,9))+.02*noise(v,waves(q,10,24)))[:,None],F,mats['slush'],{}
GS=np.where((np.abs(B[:,1])<.1)&(B[:,0]>-11.2)&(B[:,0]<-6.6)&(B[:,2]<5.9)&(np.abs(np.sin(B[:,3]))<.2)&(B[:,4]<.7))[0];sg=np.where(B[GS,0]<-9,-1,1.);GP=np.r_[np.c_[B[GS,0]+sg*(B[GS,4]/2+.05),B[GS,1],B[GS,2]-.27],np.c_[B[GS,0]+sg*.05,B[GS,1],B[GS,2]-.345]];GSC=np.r_[np.tile([1.,1.,1.],(len(GS),1)),np.tile([.85,.72,.17],(len(GS),1))];GI=np.r_[GS,GS];gn=len(GI)
SEAM=I.Moving('seam',coll('SEA',[lump(j) for j in range(6)]),gn,S,np.arange(gn)%6,sd=g.random(gn))
smat=I.snowmat()
def capmesh(sd):
    q=np.random.default_rng(300+sd);P,F=I.boxgrid(30,16,5,1.4);h=np.array([.5,.25,.055]);b=P*h;w0,w1,w2=waves(q,8,5),waves(q,10,14),waves(q,10,34);v,nr=I.rounded(P,h,np.full(len(P),.052))
    v+=nr*(.018*noise(b,w0)+.010*noise(b,w1)+.004*noise(b,w2))[:,None];up=np.clip(v[:,2]/.055,0,1);v[:,2]+=up*(.045*noise(b*[1,1,0],w0)+.02);v[:,2]+=.045;return v,F,smat,{}
def icimesh(sd):
    q=np.random.default_rng(500+sd);N,K=10,26;t=np.linspace(0,1,K);w=waves(q,5,26);r=.050*(1-t)**.75*(1+.16*np.sin(t*q.uniform(28,46)+q.uniform(0,6)))+.003;bx,by=[.05*np.cumsum(q.normal(0,.12,K))*t for _ in(0,1)];a=np.arange(N)/N*2*np.pi
    V=np.stack([np.cos(a)[None]*r[:,None]+bx[:,None],np.sin(a)[None]*r[:,None]+by[:,None],np.broadcast_to(-t[:,None],(K,N))],-1).reshape(-1,3);F=[(k*N+i,(k+1)*N+i,(k+1)*N+(i+1)%N,k*N+(i+1)%N) for k in range(K-1) for i in range(N)];return V,F,imat,{}
imat,t,o=I.newmat('icicle');lp=t.n.new('ShaderNodeLightPath');p=t('ShaderNodeNewGeometry');bu=t('ShaderNodeBump',_Strength=.4,_Distance=.02,_Height=t.noise(p,30.))
t.put(o,t.mix(lp.outputs['Is Shadow Ray'],t.mix(t.m('ADD',.12,t.m('MULTIPLY',t.ramp(t.noise(p,7.),.45,.7),.5)),t('ShaderNodeBsdfGlass',(.97,.99,1,1),_Roughness=.04,_IOR=1.31,_Normal=bu),t.mix(.5,t('ShaderNodeBsdfDiffuse',I.WHITE),t('ShaderNodeBsdfTranslucent',I.WHITE))),t('ShaderNodeBsdfTransparent',(.85,.87,.88,1))))
back=np.full(X.N,-1);back[ix]=np.arange(n);C=X.CAP;Cl=land[back[C[:,6].astype(int)]]+g.uniform(2,9,len(C));CAPS=I.Moving('caps',coll('CAP',[capmesh(i) for i in range(10)]),len(C),S,g.integers(0,10,len(C)))
CP=C[:,:3]+[0,0,-.012];CR=np.c_[np.zeros((len(C),2)),C[:,3]+g.integers(0,2,len(C))*np.pi];CS=np.c_[C[:,4],np.clip(C[:,5]/.5,.2,1.1),g.uniform(1.0,2.3,len(C))*np.clip(C[:,5]/.42,.6,1)]
Q=X.ICI;Ql=land[back[Q[:,6].astype(int)]]+g.uniform(8,30,len(Q));ICIC=I.Moving('icicles',coll('ICI',[icimesh(i) for i in range(6)]),len(Q),S,g.integers(0,6,len(Q)));QR=np.c_[np.zeros((len(Q),2)),Q[:,3]];QS=np.c_[Q[:,5],Q[:,5],Q[:,4]]
# ================================================================== table: nine old planks with a skin of ice
wood,t,o=I.newmat('wood');p=t('ShaderNodeNewGeometry');pl=t.att('pl');lp=t.n.new('ShaderNodeLightPath');gv=t('ShaderNodeVectorMath',t('ShaderNodeVectorMath',p,(.15,3.0,3.4),operation='MULTIPLY'),t('ShaderNodeCombineXYZ',t.m('MULTIPLY',pl,31.),t.m('MULTIPLY',pl,17.),0.),operation='ADD')
n1=t.noise(gv,2.6,8.,.66,.5);n2=t.noise(gv,.7,3.,.5,1.2);cr=t.ramp(t.noise(gv,5.,4.,.6),.60,.66);c=t.col(n1,(.010,.0065,.0045,1),(.100,.066,.043,1));c=t.col(t.m('MULTIPLY',t.ramp(n2,.4,.7),.45),c,(.15,.135,.12,1));c=t.col(t.m('MULTIPLY',cr,.7),c,(.006,.004,.003,1));c=t.col(t.m('MULTIPLY',pl,.35),c,(.03,.02,.014,1))
bu=t('ShaderNodeBump',_Strength=.7,_Distance=.06,_Height=t.m('SUBTRACT',n1,t.m('MULTIPLY',cr,.6)));film=t.ramp(t.noise(p,.22,4.,.6),.30,.46,.35,1.);cb=t('ShaderNodeBump',_Strength=.16,_Distance=.05,_Height=t.m('ADD',t.noise(p,1.3,3.),t.m('MULTIPLY',n1,.12)))
up=t.ramp(t('ShaderNodeSeparateXYZ',t('ShaderNodeNewGeometry',out=1),out=2),.80,.97);film=t.m('MULTIPLY',t.m('MULTIPLY',film,up),t.ramp(t('ShaderNodeSeparateXYZ',p,out=1),-12.6,-7.,.12,1.));dust=t.m('MULTIPLY',up,t.m('MULTIPLY',t.ramp(t.noise(p,9.,6.,.78),.55,.66),t.ramp(t.noise(p,.55,3.,.6),.40,.66)));c=t.col(t.m('MULTIPLY',dust,.85),t.col(up,t('ShaderNodeVectorMath',c,(1.25,1.3,1.35),operation='MULTIPLY'),c),(.72,.77,.82,1))
s=t('ShaderNodeBsdfPrincipled',_Base_Color=c,_Roughness=.55,_Normal=bu,_Coat_Weight=film,_Coat_Roughness=t.ramp(t.noise(p,1.7,4.),.35,.75,.13,.24),_Coat_IOR=1.9,_Coat_Normal=cb);t.put(o,t.mix(lp.outputs['Is Transmission Ray'],s,t.add(t('ShaderNodeBsdfDiffuse',(.62,.65,.68,1)),t('ShaderNodeEmission',(.10,.12,.15,1),1.))))
V=[];F=[];PL=[];off=0;TY0,TY1=-13.,32.
for i in range(9):
    P,f=I.boxgrid(150,16,3,1.25);w=(TY1-TY0)/9;h=np.array([38.,w/2-.07,1.5]);b=P*h;w0,w1,w2=waves(g,8,.35),waves(g,10,1.6),waves(g,10,6);v,nr=I.rounded(P,h,np.clip(.09*(1+.9*noise(b*[1,.3,1],w1)),.02,.22));fr_=np.abs(P[:,1])>.8
    v+=nr*((.03*noise(b,w0)+.022*noise(b*[1,2,1],w1))-.03+fr_*(.05*noise(b*[1,1,1],w1)+.03*noise(b,w2)))[:,None];v[:,2]-=np.maximum(v[:,2]+1.5-.0,0)*(P[:,2]>.99)*0
    v[:,1]+=TY0+w*(i+.5);v[:,2]-=1.5;V.append(v);F.append(f+off);PL.append(np.full(len(v),g.random()));off+=len(v)
V=np.concatenate(V);V[:,2]=np.minimum(V[:,2],0);obj('table',V,np.concatenate(F),wood,pl=np.concatenate(PL))
m,t,o=I.newmat('ground');t.put(o,t('ShaderNodeBsdfDiffuse',t.col(t.noise(t('ShaderNodeNewGeometry'),.02,3.),(.02,.022,.03,1),(.12,.14,.18,1))));obj('ground',[(-900,-300,-75),(900,-300,-75),(900,1200,-75),(-900,1200,-75)],[(0,1,2,3)],m)
# ================================================================== frost that draws the plan
A0=B[B[:,2]<.3];x,y,nx,ny=heightfield(-30.5,28.5,-6,25.5,.10);d=dist(x,y,A0,2.4);P=np.c_[x,y,x*0];arrive=8+(26-x)*.42+y*.25
fmat,t,o=I.newmat('frost');NOW=t.n.new('ShaderNodeValue');p=t('ShaderNodeNewGeometry');dd=t.att('d');gr=t.ramp(t.m('SUBTRACT',NOW.outputs[0],t.att('ta')),0.,11.);far=t.noise(p,1.3,5.,.65,1.6);vo=t('ShaderNodeTexVoronoi',_Vector=t('ShaderNodeVectorMath',p,t('ShaderNodeVectorMath',t('ShaderNodeTexNoise',_Vector=p,_Scale=1.6,_Detail=3.,out=1),(.9,.9,0),operation='MULTIPLY'),operation='ADD'),_Scale=2.6,feature='DISTANCE_TO_EDGE')
fern=t.m('MULTIPLY',t.ramp(vo,.20,.0),t.ramp(far,.40,.62));reach=t.m('MULTIPLY',gr,t.m('ADD',.09,t.m('MULTIPLY',t.m('ADD',t.m('MULTIPLY',far,.35),t.m('MULTIPLY',fern,1.5)),1.15)));al=t.ramp(dd,reach,t.m('MULTIPLY',reach,.35));al=t.m('MULTIPLY',al,t.ramp(t.noise(p,16.,5.,.7),.30,.62,.35,1.));al=t.m('MULTIPLY',al,t.ramp(gr,0.,.15))
fb=t('ShaderNodeBump',_Strength=.8,_Distance=.03,_Height=t.noise(p,22.,4.,.7));t.put(o,t.mix(al,t('ShaderNodeBsdfTransparent',(1,1,1,1)),t.mix(.12,t('ShaderNodeBsdfDiffuse',(.88,.94,.98,1),_Normal=fb),t('ShaderNodeBsdfAnisotropic',(1,1,1,1),_Roughness=.25,_Normal=fb))))
u_,q=cells(nx,ny,d<2.3);FRO=obj('frost',np.c_[x,y,x*0+.006][u_],q,fmat,d=d[u_],ta=arrive[u_])
# ================================================================== snow on the table: drifts at the walls with real thickness, thin rests on the bare planks, crumbs
def fbm(x,y,cell,octs,seed,gain=.55):
    """smooth random hills with ever finer detail, about -1..1; islands with broken edges, no stripes"""
    q=np.random.default_rng(seed);o=0;a=1.;t=0
    for _ in range(octs):
        n_=int(80/cell)+3;G=q.uniform(-1,1,(n_,n_));u=(x+40)/cell;v=(y+40)/cell;i=np.floor(u).astype(int);j=np.floor(v).astype(int);fu=u-i;fv=v-j;fu=fu*fu*fu*(fu*(6*fu-15)+10);fv=fv*fv*fv*(fv*(6*fv-15)+10)
        o=o+a*((G[j,i]*(1-fu)+G[j,i+1]*fu)*(1-fv)+(G[j+1,i]*(1-fu)+G[j+1,i+1]*fu)*fv);t+=a*a;a*=gain;cell/=2.03
    return o/math.sqrt(t)*1.5
def drift(name,x,y,nx,ny,h):
    u_,q=cells(nx,ny,h>.004);return obj(name,np.c_[x,y,np.where(h>.004,h,-.03)][u_],q,smat)
x,y,nx,ny=heightfield(-33,31,-10,27,.055);d=dist(x,y,A0,7.);P=np.c_[x,y,x*0];w0,w1,w2,w3=waves(g,12,.55),waves(g,12,2.4),waves(g,14,9),waves(g,14,26)
inside=((x>-26)&(x<24)&(y>1.2)&(y<21.7)).astype(float);f1=fbm(x,y,2.6,6,11);f2=fbm(x,y,.75,5,12);f3=fbm(x,y,.20,3,13)
h=(.34+.10*f1)*np.exp(-d/.60)*(1+.25*f2)+.10*(f1*.9+.35*f2-.62-.10*np.clip(d-.5,0,6))+inside*.10-.07*np.clip(f2-.15,0,1)*np.clip((d-.3)/.5,0,1);door=np.exp(-(((x+9)/1.7)**2+((y+1.)/3.2)**2)**2);h-=.30*door;e_=np.clip(h/.05,0,1);h=np.where(h>0,.30*(1-np.exp(-(h+.055*np.sqrt(e_)*(1+.45*f2+.55*f3))/.30))+.012*f3*e_,h);FOOT=drift('foot snow',x,y,nx,ny,np.clip(h,-.02,.62));SC['foot']=(x,y,h)
t_=fbm(x,y,1.5,7,21,.62)+.35*fbm(x,y,6.,2,22)-1.15;te=np.clip(t_/.25,0,1);thin=np.where(t_>0,(.022+.035*te)*np.sqrt(te)*(1+.85*f3)+.004,t_*.05)*np.clip((d-2.2)/1.5,0,1);drift('thin snow',x,y,nx,ny,np.clip(thin,-.02,.09))
def crumb(sd):
    q=np.random.default_rng(700+sd);P,F=I.boxgrid(6,6,6,1.);v=P/np.linalg.norm(P,axis=1)[:,None]*.5;w=waves(q,8,7);return v*(1+.42*noise(v,w))[:,None]*q.uniform(.7,1.2,3),F,smat,{}
cx,cy=g.uniform(-34,32,42000),g.uniform(-11.5,28,42000);cd=dist(cx,cy,A0,7.);hh=SC['foot'][2][np.clip(((cy+10)/.055).astype(int),0,ny-1)*nx+np.clip(((cx+33)/.055).astype(int),0,nx-1)];k=g.random(42000)<(.42*np.exp(-cd/.7)+.12*np.exp(-cd/2.6)+.02+.55*(np.abs(hh)<.05)*(cd>.3)*(cd<2.4));cx,cy,cd=cx[k],cy[k],cd[k];ij=(np.clip(((cy+10)/.055).astype(int),0,ny-1)*nx+np.clip(((cx+33)/.055).astype(int),0,nx-1))
cz=np.clip(SC['foot'][2][ij],0,1);cs=np.clip(.022+g.gamma(1.5,.034,len(cx)),0,.26);early=cd>3.2;CRT=np.where(early,-99,60+g.uniform(0,90,len(cx)));CRU=I.Moving('crumbs',coll('CRU',[crumb(i) for i in range(8)]),len(cx),S,g.integers(0,8,len(cx)));CRP=np.c_[cx,cy,np.where(early,0,cz)+cs*.28];CRR=g.uniform(0,6.28,(len(cx),3))
# ================================================================== sparks: trails behind the falling embers, and the long arms of every firework
def streak():
    N=6;xs=np.array([-.5,-.2,.2,.42,.5]);r=np.array([.05,.35,.8,1.,.1])*.5;a=np.arange(N)/N*2*np.pi;V=np.stack([np.repeat(xs[:,None],N,1),np.cos(a)[None]*r[:,None],np.sin(a)[None]*r[:,None]],-1).reshape(-1,3);F=[(k*N+i,k*N+(i+1)%N,(k+1)*N+(i+1)%N,(k+1)*N+i) for k in range(4) for i in range(N)];return V,F
NOWGS=[]                                                                                          # how strongly the open ice skin mirrors the sparks: full on the empty table, normal once walls stand
def glow(name,strength,inst):
    m,t,o=I.newmat(name);NOWG=t.n.new('ShaderNodeValue');NOWGS.append(NOWG);lp=t.n.new('ShaderNodeLightPath');b=t.att('br',inst);rd=t.att('rd',inst);c=t.col(t.m('MULTIPLY',b,1.,clamp=True),(1,.36,.075,1),(1,.72,.38,1));c=t.col(t.m('MULTIPLY',rd,.75),c,(1,.10,.06,1));e=t('ShaderNodeEmission',c,t.m('MULTIPLY',t.m('MULTIPLY',t.m('MULTIPLY',b,strength),t.att('u') if inst else 1.),t.m('ADD',1.,t.m('MULTIPLY',lp.outputs['Is Glossy Ray'],t.m('ADD',2.,t.m('MULTIPLY',NOWG.outputs[0],4.5))))))
    if not inst: q_=t.n.new('ShaderNodeObjectInfo');e=t('ShaderNodeEmission',c,t.m('MULTIPLY',t.m('MULTIPLY',b,strength),t.m('MULTIPLY',t('ShaderNodeSeparateXYZ',q_.outputs['Color'],out=0),t.m('ADD',1.,t.m('MULTIPLY',lp.outputs['Is Glossy Ray'],t.m('ADD',2.,t.m('MULTIPLY',NOWG.outputs[0],4.5)))))))          # the object colour fades the mirrored copy
    t.put(o,t.mix(lp.outputs['Is Diffuse Ray'],e if not inst else t.mix(t.att('u'),t('ShaderNodeBsdfTransparent',(1,1,1,1)),e),t('ShaderNodeBsdfTransparent',(1,1,1,1))));m.cycles.emission_sampling='NONE';return m
v,f=streak();TR=I.Moving('trails',coll('TRA',[(v,f,glow('trail',16.,True),dict(u=np.clip((v[:,0]+.5),0,1)**1.4))]),n,S,np.zeros(n),br=np.zeros(n),rd=np.zeros(n))
LUCK=g.random(n)
# plain sparks that never become blocks: frame, centre, radius, arms, red share
SHOW=[(f,c,{0:17.5}.get(i,13.),{0:150}.get(i,115),0.) for i,(f,c) in enumerate(M.BURST[:-1])]+[(-13,(29,50,37),13.,110,0.),(-9,(-27,48,36),10.,85,0.)]+[(M.BURST[-1][0],M.BURST[-1][1],22.,230,.0),(212,(-25,50,38),10.,95,.45),(217,(21,52,37),11.,100,.35)]
AG=np.arange(0,50,.5);NA=len(AG);MAXB=5;ARM=230
slow=lambda f:.78 if f==M.BURST[-1][0] else 1.                                                   # the biggest one burns longer, so the last frame is still full
class Arms:
    def __init__(s):
        nv=MAXB*ARM*NA*3;a=np.arange(MAXB*ARM)[:,None,None]*NA*3;k=np.arange(NA-1)[None,:,None]*3;i=np.arange(3)[None,None];F=np.stack([a+k+i,a+k+(i+1)%3,a+k+3+(i+1)%3,a+k+3+i],-1).reshape(-1,4)
        s.ob=obj('fireworks',np.zeros((nv,3)),F,glow('arms',72.,False),br=np.zeros(nv),rd=np.zeros(nv));s.sh=[]
        for b,(f,c,Rr,na,red) in enumerate(SHOW):
            q=np.random.default_rng(4000+b);i=np.arange(na)+.5;ph=np.arccos(1-2*i/na);th=np.pi*(1+5**.5)*i;D=np.c_[np.cos(th)*np.sin(ph),np.sin(th)*np.sin(ph),np.cos(ph)]+q.normal(0,.10,(na,3));D/=np.linalg.norm(D,axis=1)[:,None];r=Rr*q.uniform(.78,1.06,na)*np.where(q.random(na)<.28,.55,1)
            X_=np.array(c)+D[:,None]*(r[:,None]*(1-np.exp(-AG/8.5)))[...,None];X_[...,2]-=.0036*Rr/13*AG**2;s.sh.append((f,X_,.25+.75*q.random((na,NA))**1.6,(q.random(na)<red).astype(float),q.uniform(.75,1.2,na),q.uniform(0,6,na),q.uniform(36,49,na)))
    def set(s,K):
        V=np.zeros((MAXB*ARM,NA,3,3));V[...,2]=-60;W=np.zeros((MAXB*ARM,NA,3));C_=np.zeros((MAXB*ARM,NA,3));act=[b for b,x in enumerate(s.sh) if 0<(K-x[0])*slow(x[0])<50];cam=np.array(M.CAM[K-1])
        for slot,b in enumerate(act[-MAXB:]):
            f,X_,bead,red,am,ph,life=s.sh[b];a=(K-f)*slow(f);na=len(X_);age=a-AG[None];on=(age>=0)&(age<26);head=np.exp(-np.maximum(age,0)/9.);L=np.clip((life-a)/14,0,1)[:,None];tw=.75+.25*np.sin(a*2.1+ph)[:,None];w=on*L*am[:,None]*tw*(.10+.90*head)*bead**(1+np.clip(age/9,0,1.5))*(1.5 if a<4 else 1.)
            Pp=X_.copy();Pp[...,2]-=.004*np.maximum(age,0)**1.5;d=np.linalg.norm(X_[0,0]-cam);r=d*(.00026+.00040*head)*np.sqrt(np.clip(w,0,1))*on;last=np.clip(int(a*2),0,NA-1);Pp=np.where(on[...,None],Pp,Pp[:,last:last+1])
            t_=np.gradient(X_,axis=1);t_/=np.linalg.norm(t_,axis=-1,keepdims=True)+1e-9;v_=X_-cam;s1=np.cross(t_,v_);s1/=np.linalg.norm(s1,axis=-1,keepdims=True)+1e-9;s2=np.cross(t_,s1);o=slot*ARM
            for i in range(3): V[o:o+na,:,i]=Pp+(s1*math.cos(i*2.0944)+s2*math.sin(i*2.0944))*r[...,None]
            W[o:o+na]=w[...,None];C_[o:o+na]=red[:,None,None]
        me=s.ob.data;me.vertices.foreach_set('co',V.astype('f').ravel());me.attributes['br'].data.foreach_set('value',W.astype('f').ravel());me.attributes['rd'].data.foreach_set('value',C_.astype('f').ravel());me.update()
ARMS=Arms()
# The lens stands so low that the true mirror image of the burst falls below the picture. A flattened copy, seen only by reflections and only on the empty table, brings it into the ice.
c0=np.array(M.CAM[0]);MIR=bpy.data.objects.new('fire mirror',ARMS.ob.data);S.collection.objects.link(MIR);MIR.scale=(2.1,2.1,.45);MIR.location=(c0[0]*(1-2.1),c0[1]*(1-2.1),6.5-33*.45)
for k_ in ('camera','diffuse','transmission','shadow','volume_scatter'): setattr(MIR,'visible_'+k_,False)
# ================================================================== city, far away and out of focus
def lamp_mat(name,c,e):
    m,t,o=I.newmat(name);t.put(o,t('ShaderNodeEmission',c,e));m.cycles.emission_sampling='NONE';return m
CO=np.array([-10,-40,0.]);wm=[lamp_mat('c0',(1,.50,.18,1),3.6),lamp_mat('c1',(1,.60,.30,1),2.0),lamp_mat('c2',(.75,.85,1,1),1.1),lamp_mat('c3',(1,.38,.11,1),4.6)];bm,t,o=I.newmat('house');t.put(o,t('ShaderNodeEmission',(.0108,.0172,.0285,1),1.))
q=np.random.default_rng(77);LV=[[],[],[],[]];BV=[];BF=[]
for i in range(46):
    az=math.radians(-42+i*2.0+q.uniform(-.6,.6));dd_=q.uniform(300,380);w=q.uniform(8,20);h=q.uniform(4,24)*(1 if q.random()<.8 else 1.5);c=CO[:2]+np.array([math.sin(az),math.cos(az)])*dd_;e=np.array([math.cos(az),-math.sin(az)]);k=len(BV);p0,p1=c-e*w/2,c+e*w/2;BV+=[(*p0,-60),(*p1,-60),(*p1,h),(*p0,h)];BF.append((k,k+1,k+2,k+3))
    for _ in range(int(q.integers(1,6))):
        s_=q.uniform(-.45,.45)*w;z=q.uniform(-14,h-1.5);p=c+e*s_-np.array([math.sin(az),math.cos(az)])*3;LV[int(q.choice(4,p=[.40,.35,.13,.12]))].append((*p,z,az,q.uniform(.5,1.3)))
for i in range(40):
    az=math.radians(q.uniform(-42,48));p=CO[:2]+np.array([math.sin(az),math.cos(az)])*q.uniform(200,280);LV[3 if q.random()<.6 else 0].append((*p,q.uniform(-16,-3),az,q.uniform(.8,1.7)))
obj('houses',BV,BF,bm,False).visible_glossy=False
for mt,L_ in zip(wm,LV):
    V=[];F=[]
    for x_,y_,z_,az,r in L_:
        e=np.array([math.cos(az),-math.sin(az),0]);k=len(V);V+=[tuple(np.array([x_,y_,z_])+e*r*math.cos(a)+np.array([0,0,r*math.sin(a)])) for a in np.arange(8)/8*2*np.pi];F.append(tuple(range(k,k+8)))
    me=bpy.data.meshes.new('lights');me.from_pydata(V,[],F);me.materials.append(mt);S.collection.objects.link(bpy.data.objects.new('lights',me))
w=bpy.data.worlds.new('w');S.world=w;w.use_nodes=True;w.node_tree.nodes.clear();t=I.NT(w.node_tree);lp=t.n.new('ShaderNodeLightPath');z=t('ShaderNodeSeparateXYZ',t('ShaderNodeTexCoord'),out=2)
sky=t.col(t.ramp(z,-.05,.45),(.0140,.0225,.037,1),(.0060,.0125,.0275,1));t.put(t.n.new('ShaderNodeOutputWorld').inputs[0],t('ShaderNodeBackground',t.col(lp.outputs['Is Transmission Ray'],t.col(lp.outputs['Is Diffuse Ray'],sky,(.070,.085,.115,1)),(.26,.30,.36,1)),1.))
# ================================================================== fifteen painted figures
import figures as FG
m,t,o=I.newmat('paint');c=t.att('col',out=0);p=t('ShaderNodeNewGeometry');t.put(o,t('ShaderNodeBsdfPrincipled',_Base_Color=t.col(t.m('MULTIPLY',t.noise(p,14.,3.),.35),c,(.10,.09,.08,1)),_Roughness=.42,_Normal=t('ShaderNodeBump',_Strength=.4,_Distance=.01,_Height=t.noise(p,30.,3.))))
V,F,C_=FG.build();me=bpy.data.meshes.new('figures');me.from_pydata(V.tolist(),[],F);me.polygons.foreach_set('use_smooth',[True]*len(F));me.materials.append(m);me.color_attributes.new('col','FLOAT_COLOR','POINT').data.foreach_set('color',np.c_[C_,np.ones(len(C_))].astype('f').ravel());FIG=bpy.data.objects.new('figures',me);S.collection.objects.link(FIG)
x,y,nx,ny=heightfield(-20,14,-8,-3.8,.045);d=np.min([np.hypot(x-a,y-b) for a,b,_ in FG.PLACES],0);P=np.c_[x,y,x*0];q=waves(g,10,5);h=.075*np.sqrt(np.clip((.36+.10*noise(P,q)-d)/.12,0,1))*(1+.25*noise(P,waves(g,10,16)));PAD=drift('figure snow',x,y,nx,ny,h)
# ================================================================== falling snow
NF=1500;fq=np.random.default_rng(99);FP=fq.uniform([-45,-34,0],[38,60,46],(NF,3));FV=np.c_[fq.normal(-.035,.02,NF),fq.normal(0,.015,NF),-fq.uniform(.07,.13,NF)];FS=np.clip(fq.gamma(3.,.016,NF),.02,.11)
FLK=I.Moving('flakes',coll('FLA',[crumb(20+i) for i in range(4)]),NF,S,fq.integers(0,4,NF));FR=fq.uniform(0,6.28,(NF,3))
def flakes(f):
    P=FP+FV*f+.12*np.sin(f*.09+FR);P[:,2]%=46;return P
# ================================================================== smoke of the fireworks and the breath of warm air: soft cards, always facing the lens
m,t,o=I.newmat('puff');lpv=t.att('lp',out=1);sep=t('ShaderNodeSeparateXYZ',lpv);rad=t('ShaderNodeVectorMath',lpv,operation='LENGTH',out=1);sd=t.att('sd',1);nv=t('ShaderNodeVectorMath',lpv,t('ShaderNodeCombineXYZ',t.m('MULTIPLY',sd,40.),t.m('MULTIPLY',sd,23.),t.m('MULTIPLY',t.att('ph',1),1.)),operation='ADD')
al=t.m('MULTIPLY',t.m('MULTIPLY',t.ramp(rad,.5,.05),t.ramp(t.noise(nv,3.2,5.,.6,.4),.34,.72)),t.att('al',1),clamp=True);t.put(o,t.mix(al,t('ShaderNodeBsdfTransparent',(1,1,1,1)),t('ShaderNodeEmission',t.col(t.att('wm',1),(.10,.13,.18,1),(.42,.22,.11,1)),t.att('br',1))));m.cycles.emission_sampling='NONE'
me_=coll('PUF',[([(-.5,-.5,0),(.5,-.5,0),(.5,.5,0),(-.5,.5,0)],[(0,1,2,3)],m,{})]);pm=me_.objects[0].data;pm.attributes.new('lp','FLOAT_VECTOR','POINT').data.foreach_set('vector',np.array([-.5,-.5,0,.5,-.5,0,.5,.5,0,-.5,.5,0],'f'))
pq_=np.random.default_rng(61);PF=[]                                      # kind, birth, place, drift, size, seed
for f,c,Rr,_,_ in SHOW:
    for _ in range(4): PF.append((1,f+pq_.uniform(2,5),np.array(c)+pq_.normal(0,Rr*.16,3),np.array([.035,0,.01])+pq_.normal(0,.012,3),Rr*pq_.uniform(.38,.62),pq_.random()))
for i in range(9): PF.append((0,0,np.array([30+pq_.uniform(-3,6),pq_.uniform(-3,17),pq_.uniform(.7,1.7)]),np.array([-1/.42*.62,0,.004]),pq_.uniform(6,10),pq_.random()))
PK=np.array([p[0] for p in PF]);PB=np.array([p[1] for p in PF]);PP=np.array([p[2] for p in PF]);PD=np.array([p[3] for p in PF]);PS=np.array([p[4] for p in PF]);NP=len(PF);PUF=I.Moving('puffs',me_,NP,S,np.zeros(NP),sd=np.array([p[5] for p in PF]),al=np.zeros(NP),br=np.zeros(NP),wm=PK.astype(float),ph=np.zeros(NP))
def puffs(K):
    a=K-PB;P=PP+PD*a[:,None];sm_=PK==1;size=np.where(sm_,PS*(.9+1.3*np.clip(a/55,0,1)),PS);al=np.where(sm_,.42*sm(a/6)*sm((62-a)/45),.16*sm(a/5)*sm((44-a)/14));e=cam.matrix_world.to_euler() if False else None
    d=np.array(M.AIM[K-1]-M.CAM[K-1]);az=math.atan2(d[0],d[1]);el=math.atan2(d[2],math.hypot(d[0],d[1]));PUF.pose(K,(al>.004)&(a>0),P,np.tile([math.pi/2+el,0,-az],(NP,1)),np.c_[size,np.where(sm_,size,size*.24),size],al=al,br=np.where(sm_,.55*np.exp(-a/16)+.06,.55),ph=a*.012)
# ================================================================== light
TALL=[];TALLE=[]
for p_,a_,sz_,e_ in (((36,-70,6),(3,8,9),(10,26),17.),((-62,-46,16),(-9,0,8),(7,24),20.),((8,-95,20),(4,1,5),(8,20),15.)):
    l=I.light(S,'AREA',p_,e_*math.pi*sz_[0]*sz_[1],(.90,.955,1),sz_[0],a_,True,shape='RECTANGLE',size_y=sz_[1]);l.visible_transmission=False;l.visible_diffuse=False;TALL.append(l);TALLE.append(l.data.energy)     # tall cold windows: every block turns a little differently and catches them or not
AMB=(1,.40,.055);GOLD=(1,.62,.25)
COLD=[I.light(S,'AREA',(-40,-62,58),150000,(.88,.945,1),38,(0,6,8)),I.light(S,'AREA',(55,-50,30),42000,(.82,.91,1),34,(0,6,8))]                          # cold sky and snow
for (x_,y_,z_),r in (((-60,-50,26),2.2),((-25,-90,40),2.4),((25,-85,22),2.0),((70,-40,34),2.4),((-85,0,30),2.2),((5,-70,62),2.4),((48,-80,48),2.2)):
    l=I.light(S,'POINT',(x_,y_,z_),130*39.5*r*r,(.93,.97,1),r,None,True);l.visible_transmission=False;l.visible_diffuse=False                                 # street lamps far in front: only glints on wet ice
LAMPS=[((-13.4,-1.25,1.7),1150,186),((-4.2,-1.25,1.7),1150,187.5),((-9,2.6,1.6),420,188.5),((-18.9,2.0,1.7),620,190),((-24.4,.6,1.9),520,191),((1.4,2.0,1.8),700,189.5),((4.7,2.0,2.3),420,190),((8.3,.8,1.8),420,191),((14.4,.2,1.8),760,192),((22.0,2.0,2.1),620,193),
 ((-3.4,10.,2.2),2000,193),((3.0,10.,2.4),2000,193.5),((-4.2,15,3.),1900,194),((10,10.9,2.6),2400,194.5),((0,11.6,10.5),2600,196),((10,11.2,9.5),900,196.5),((-13.6,0,8.),260,192),((-4.4,0,8.),260,193.5),((0,12.4,17),800,198),((0,11.6,21.5),1500,199.5),((0,12.6,26.5),520,201)]
LAMPS=[(p,e*((3.0 if p[1]<4 else .38) if p[2]<4 else .62),t) for p,e,t in LAMPS]
LO=[I.light(S,'POINT',p,0,AMB,.5) for p,_,_ in LAMPS]
SNL=bpy.data.collections.new('SNOW LIT')
for o_ in S.objects:
    if o_.name in('caps','foot snow','thin snow','crumbs','figure snow'): SNL.objects.link(o_)
SNC=[I.light(S,'AREA',(-40,-62,58),0,(.90,.95,1),38,(0,6,8))];SNW=[I.light(S,'POINT',(x_,y_,1.3),0,(1,.50,.14),.8) for x_,y_ in ((-20,-1.6),(-13.4,-4.),(-4.4,-4.),(2.5,-1.4),(9,-2.2),(14.4,-3.),(21.5,-1.2))]
for o_ in SNC+SNW: o_.light_linking.receiver_collection=SNL
FL=[I.light(S,'POINT',(0,0,-50),0,GOLD,3.2,None,True) for _ in range(MAXB)];EM=[I.light(S,'POINT',(0,0,-50),0,(1,.27,.045),.9) for _ in range(4)];GR=[('gate',),('keep','top'),('side','right'),('left','back')];PA=M.PART[ix]
# ================================================================== camera with exact keys
cam=bpy.data.objects.new('cam',bpy.data.cameras.new('cam'));S.collection.objects.link(cam);S.camera=cam;cd_=cam.data;cd_.sensor_fit='HORIZONTAL';cd_.angle=math.radians(M.HFOV);cd_.clip_start=.02;cd_.clip_end=3000;cd_.dof.use_dof=True;cd_.dof.aperture_blades=9;cam.rotation_mode='QUATERNION';pq=None
for f in range(1,M.F+1):
    p=Vector(M.CAM[f-1]);d=(Vector(M.AIM[f-1])-p).normalized();r=d.cross(Vector((0,0,1))).normalized();u_=r.cross(d);q_=Matrix((r,u_,-d)).transposed().to_quaternion()
    if pq is not None and pq.dot(q_)<0: q_.negate()
    pq=q_;cam.location=p;cam.rotation_quaternion=q_;cam.keyframe_insert('location',frame=f);cam.keyframe_insert('rotation_quaternion',frame=f)
def focus(f):
    p,d=np.array(M.CAM[f-1]),np.array(M.AIM[f-1]-M.CAM[f-1]);d/=np.linalg.norm(d);near=(np.array([-7.5,-2.3,5.])-p)@d;far=(np.array([-3,8,15.])-p)@d;e=sm((f-138)/50);q_=1-sm((f-20)/24);return (near*(1-e)+far*e)*(1-q_)+40.*q_,.14
# ================================================================== one frame
last=[None]
def step(K):
    if last[0]==K: return
    last[0]=K;ps=[]
    for h_ in (-.5,.5):
        P,yw,ti,sz,ht,vis=[a[ix] for a in M.pose(K+h_)];q=sm((sz-.16)/.84);ps.append((P+OFF+(POS-B[:,:3])*q[:,None],ROT+np.c_[ti,np.zeros(n),yw-M.A[ix,3]],SCL*sz[:,None]))
    P,yw,ti,sz,ht,vis=[a[ix] for a in M.pose(K)];age=K-t0;tw=.8+.2*np.sin(K*1.7+ix);a_=K-land;fl=np.clip(a_/2+.6,0,1)*np.clip(1-(a_-3)/13,0,1)*.80
    w_=sm(np.clip((a_+1)/9,0,1))                                                                 # a block flies clear and turns frosty in the nine frames after it is seated
    for O_ in (ICE,COR): O_.pose(K,vis,*ps[0],*ps[1],ht=np.where(a_<0,.45+.23*np.clip(1+a_/4,0,1),np.clip(1-(a_+4)/12,0,1)),fl=fl*w_,hz=hz*(.12+.88*w_),mk=mk*(.25+.75*w_),fr=fr*(.2+.8*w_),em=np.clip(1-(a_+9.5)/3,0,1),br=tw*(.9*np.exp(-np.maximum(age,0)/8)+.42)*np.where(LUCK<.6,1,.35))
    v=ps[1][0]-ps[0][0];sp=np.linalg.norm(v,axis=1);ln=np.clip(sp*3.4+.12,.1,3.6);rt=np.c_[np.zeros(n),-np.arcsin(np.clip(v[:,2]/(sp+1e-9),-1,1)),np.arctan2(v[:,1],v[:,0])];dr=v/(sp+1e-9)[:,None];th=np.full(n,.040);ss=np.c_[ln,th,th]
    TR.pose(K,vis&(age>5)&(a_<-4)&(LUCK<.34),ps[0][0]-dr*ln[:,None]*.5,rt,ss,ps[1][0]-dr*ln[:,None]*.5,br=tw*(1.1*np.exp(-np.maximum(age,0)/9)+.42)*np.clip((-a_-3)/4,0,1))
    k=np.clip(a_/5,0,1);SLU.pose(K,a_>=0,B[:,:3],SR,SS*np.c_[np.ones(n),.70+.30*k,np.ones(n)]);kg=np.clip((a_[GI]+1)/7,0,1);gz=GSC*np.c_[.6+.4*kg,.8+.2*kg,.25+.75*kg];SEAM.pose(K,a_[GI]>=0,GP+np.c_[0*kg,0*kg,.53*gz[:,2]],np.zeros((gn,3)),gz)
    e=sm((K-Cl)/24);CAPS.pose(K,e>.02,CP,CR,CS*np.c_[.7+.3*e,.7+.3*e,.12+.88*e]);e=sm((K-Ql)/45);ICIC.pose(K,e>.03,Q[:,:3],QR,QS*np.c_[.5+.5*e,.5+.5*e,e])
    e=sm((K-CRT)/12);CRU.pose(K,e>.02,CRP,CRR,cs[:,None]*e[:,None]*np.ones(3));FOOT.location.z=-.62*(1-float(sm((K-54)/86)));NOW.outputs[0].default_value=K
    for x_ in NOWGS: x_.outputs[0].default_value=1-float(sm((K-34)/22))
    FIG.hide_render=PAD.hide_render=K<FG.SHOW_AT;FLK.pose(K,np.linalg.norm(flakes(K)-M.CAM[K-1],axis=1)>11,flakes(K-.5),FR,FS[:,None]*np.ones(3),flakes(K+.5));ARMS.set(K);MIR.hide_render=K>46;MIR.color=(1-float(sm((K-26)/18)),)*3+(1,);puffs(K)
    for l,(p,en,t_) in zip(LO,LAMPS): x_=np.clip((K-t_)/9,0,1);l.data.energy=en*float(sm(x_))*(1+.10*math.sin(K*1.3+t_*7)*(1-x_) if x_<1 else 1.)
    e=1-.64*float(sm((K-187)/22))
    SNC[0].data.energy=150000*(1-e)*.95
    for i_,l in enumerate(SNW): l.data.energy=170*float(sm((K-187-i_)/14))
    for l,en in zip(TALL,TALLE): l.data.energy=en*(1-.85*float(sm((K-187)/22)))
    for l,en in zip(COLD,(150000,42000)): l.data.energy=en*e                                      # the eye settles on the lamps, the night steps back
    act=[b for b in SHOW if 0<=K-b[0]<48][-MAXB:]
    for i,l in enumerate(FL):
        l.visible_transmission=False
        if i<len(act): f,c,Rr,_,red=act[i];a=(K-f)*slow(f);l.location=c;l.data.color=(1,.62,.25) if red<.5 else (1,.36,.18);l.data.energy=(9000 if K<40 else 9000+6000*float(sm((K-40)/14)) if K<200 else 13000)*(Rr/13)**2*(1.5*math.exp(-a/4)+.75*float(np.clip((46-a)/26,0,1))*min(1,a/2))*(.92+.08*math.sin(a*2.3))*(1. if f<=204 else float(sm((a+1)/7)))
        else: l.data.energy=2.;l.data.color=GOLD;l.location=(-25+23*i,50,38)          # never fully off: when the number of lamps changes, Cycles shares its rays differently and the whole palace jumps by 3 %
    for l,gp in zip(EM,GR):
        k=np.isin(PA,gp)&(np.abs(a_+1)<5);m_=int(k.sum());l.data.energy=min(m_,70)*1.7
        if m_: l.location=tuple(P[k].mean(0)+[0,-.6,.9])
    for l in LO+SNW+SNC+EM: l.data.energy=max(l.data.energy,1.)                                       # same reason: every lamp is always in the count
    fd,fs=focus(K);cd_.dof.focus_distance=fd;cd_.dof.aperture_fstop=fs
for o_ in list(S.objects)+[x for c_ in bpy.data.collections for x in c_.objects]:
    if o_.name[:4] in('trai','fire','puff','flak','TRA0','PUF0','FLA0','ligh','hous'): o_.visible_shadow=False;o_.visible_diffuse=False
def handler(sc_,dg=None): step(int(round(sc_.frame_current+sc_.frame_subframe)))
bpy.app.handlers.frame_change_pre.append(handler)
def setup(w,h,samples,thr=.02,blur=True):
    I.cycles(S,w,h,samples,thr);r=S.render;r.use_motion_blur=blur;r.motion_blur_shutter=.5;r.fps=24;S.frame_start,S.frame_end=1,M.F;S.cycles.use_light_tree=True
    for o in S.objects:
        if o.name in('fireworks','frost','foot snow','thin snow','table','houses','slush','caps','icicles','crumbs','figures','figure snow'): o.cycles.use_motion_blur=False
def render(frames,path,fmt='PNG',depth='8',tag=''):
    r=S.render;r.image_settings.file_format=fmt
    if fmt=='PNG': r.image_settings.color_mode='RGB';r.image_settings.color_depth=depth
    T=[]
    for f in frames:
        p=path%f
        if os.path.exists(p) and os.path.getsize(p)>1000: continue
        t_=time.time();S.frame_set(f);r.filepath=p;bpy.ops.render.render(write_still=True);T.append(time.time()-t_);print('TIME',tag,f,round(T[-1],1),flush=True)
    return T
