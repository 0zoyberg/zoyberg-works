# River ice for the palace: block meshes, slush joints, materials and the instancer. Used by every later step.
# 1 unit = 1 cm on the table. A block is about 1 x .5 x .5.
import bpy, math, numpy as np
from mathutils import Vector, Matrix

GAP=.011            # half of a horizontal joint: a hull never leaves +-(h/2-GAP)
NL,NS=24,8          # long and short block variants
# ------------------------------------------------------------------ small helpers
def waves(rng,n,f):
    d=rng.normal(size=(n,3));d/=np.linalg.norm(d,axis=1)[:,None];return d*f*rng.uniform(.6,1.5,n)[:,None],rng.uniform(0,6.28,n)
def noise(p,w):
    k,ph=w;return np.sin(p@k.T+ph).sum(1)/math.sqrt(len(ph)/2)/1.6          # about -1..1
def grid(n,edge):
    """n+1 positions in -1..1, denser towards the ends where the edges are"""
    t=np.linspace(-1,1,n+1);return np.sign(t)*(1-(1-np.abs(t))**edge)
def boxgrid(nx,ny,nz,e=1.5):
    ax=[grid(nx,e),grid(ny,e),grid(nz,e)];V=[];F=[];idx={}
    def vid(i,j,k):
        if (i,j,k) not in idx: idx[(i,j,k)]=len(V);V.append((ax[0][i],ax[1][j],ax[2][k]))
        return idx[(i,j,k)]
    N=(nx,ny,nz)
    for a in range(3):
        b,c=(a+1)%3,(a+2)%3
        for side in (0,N[a]):
            for i in range(N[b]):
                for j in range(N[c]):
                    q=[]
                    for u,v in ((0,0),(1,0),(1,1),(0,1)):
                        t=[0,0,0];t[a]=side;t[b]=i+u;t[c]=j+v;q.append(vid(*t))
                    F.append(q if side else q[::-1])
    return np.array(V),np.array(F)
def rounded(P,h,r):
    """cube points -> rounded box with half size h and a radius per point"""
    p=P*h;r=np.minimum(r,h.min()*.9)[:,None];q=np.clip(p,-(h-r),h-r);d=p-q;n=np.linalg.norm(d,axis=1);n[n<1e-9]=1;d/=n[:,None];return q+d*r,d
def scoop(p,c,R):
    d=p-c;n=np.linalg.norm(d,axis=1);k=n<R;p[k]=c+d[k]/n[k,None]*R;return k
# ------------------------------------------------------------------ one block
def block(seed,L,taper=0.):
    """vertices, quads, material per face, vertex attributes. Materials: 0 ice, 1 milk, 2 bubble, 3 crack"""
    g=np.random.default_rng(seed);kind=seed%3                     # 0 clear, 1 plume, 2 milky
    n=(44 if L>.8 else 26);P,F=boxgrid(n,22,22);h=np.array([L/2-.004,.25,.25-GAP])
    base=P*h;w0,w1,w2=waves(g,8,5),waves(g,10,16),waves(g,12,45)
    r=.036*(1+1.0*noise(base,w0)+.55*noise(base,w1));r=np.clip(r,.014,.13)
    v,nr=rounded(P,h,r);dist=np.sort(h-np.abs(base),axis=1)[:,1]                   # distance to the nearest edge
    v-=nr*(.015*(.5+.5*noise(base,w0))+.0075*(.5+.5*noise(base,w1))+.0016*(.5+.5*noise(base,w2)))[:,None]
    tw=np.clip(g.normal(0,.022,2),-.045,.045);v[:,1]*=1+tw[0]*v[:,2]/.25-abs(tw[0]);v[:,2]*=1-abs(tw[1])+tw[1]*v[:,0]/(L/2)       # hand cut, not square; only ever smaller
    chip=np.zeros(len(v))
    for _ in range(g.integers(5,11)):
        s=g.choice([-1,1],3).astype(float)
        if g.random()<.6: t=g.integers(0,3);s[t]=g.uniform(-.9,.9)                    # chip on an edge, else on a corner
        R=g.uniform(.08,.34);dep=g.uniform(.012,.05)+(.05 if g.random()<.18 else 0);o=s*h;out=np.where(np.abs(s)>.99,s,0)+g.normal(0,.25,3);out/=np.linalg.norm(out)
        c=o+out*(R-dep);k=scoop(v,c,R);chip[k]=1
    parts=[(v,F,0,dist,chip)]
    def lump(c,s,amp,mat,nu=20,nv=12,fr=7):
        u=np.linspace(0,2*np.pi,nu,endpoint=False);t=np.linspace(0,np.pi,nv+1)[1:-1];S=[(0,0,1)]+[(math.sin(b)*math.cos(a),math.sin(b)*math.sin(a),math.cos(b)) for b in t for a in u]+[(0,0,-1)]
        S=np.array(S);q=S*(1+amp*noise(S*s,waves(g,10,fr))[:,None]) if amp else S.copy();f=[]
        for j in range(len(t)-1):
            for i in range(nu): a=1+j*nu+i;b=1+j*nu+(i+1)%nu;f.append((a,a+nu,b+nu,b))
        for i in range(nu): f.append((0,1+i,1+(i+1)%nu,0));e=len(S)-1;l=1+(len(t)-1)*nu;f.append((e,l+(i+1)%nu,l+i,e))
        q=np.clip(q*s+c,-(h-.03),h-.03);parts.append((q,np.array(f),mat,np.ones(len(q)),np.zeros(len(q))))
    m1,m2=(25 if L>.8 else 15),13;X,Z=np.meshgrid(grid(m1-1,1.),grid(m2-1,1.));X,Z=X.ravel()*(h[0]-.035),Z.ravel()*(h[2]-.03);f=np.array([(j*m1+i,j*m1+i+1,j*m1+m1+i+1,j*m1+m1+i) for j in range(m2-1) for i in range(m1-1)])
    ed=np.clip(np.minimum(h[0]-.035-np.abs(X),h[2]-.03-np.abs(Z))/.10,0,1);an=g.uniform(0,np.pi);px,pz=g.uniform(-.25,.25)*L,g.uniform(-.08,.08);wv=waves(g,8,9);wy=waves(g,6,5)
    for y in np.linspace(-.15,.15,4)+g.normal(0,.016,4):                     # milk: four bent veils of trapped air, thin at the border, dense in the middle
        P3=np.c_[X,X*0+y,Z];dep=math.sqrt(max(0,1-(y/.2)**2));b=noise(P3,wv)
        if kind==0: env=ed*.24*(1+.9*b)
        elif kind==1: ds=np.abs((X-px)*math.sin(an)-(Z-pz)*math.cos(an));env=ed*np.maximum(.22+.18*b,dep*np.exp(-(ds/(.075+.05*b))**2))
        else: env=ed*np.maximum(dep,.5)*(.72+.40*b)
        parts.append((np.c_[X,np.clip(y+.022*noise(P3,wy),-.2,.2),Z],f,1,np.clip(env,0,1),np.zeros(len(X))))
    ax=g.normal(size=3)*[.3,.6,1];ax/=np.linalg.norm(ax)              # bubbles froze in lines, all one way inside one block
    for _ in range(g.integers(3,7) if L>.8 else g.integers(2,4)):
        o=g.uniform(-.8,.8,3)*h
        for t in np.cumsum(g.uniform(.018,.06,g.integers(4,11))):
            c=o+ax*(t-.15)+g.normal(0,.004,3);rr=g.uniform(.0035,.011)
            if (np.abs(c)<h-.035).all(): lump(c,rr*(1+np.abs(ax)*g.uniform(0,2.2)),0,2,6,4)
    for _ in range(g.integers(0,3)):                                  # a crack: thin bent sheet
        m=9;a=np.linspace(-1,1,m);X,Y=np.meshgrid(a,a);X,Y=X.ravel(),Y.ravel();w=waves(g,5,3);Z=.12*noise(np.c_[X,Y,X*0],w)
        M=np.linalg.qr(g.normal(size=(3,3)))[0];q=np.c_[X,Y,Z]@M.T*g.uniform(.09,.2)+g.uniform(-.5,.5,3)*h
        f=[(j*m+i,j*m+i+1,j*m+m+i+1,j*m+m+i) for j in range(m-1) for i in range(m-1)];parts.append((np.clip(q,-(h-.02),h-.02),np.array(f),3,np.clip(1-np.hypot(X,Y),0,1),np.zeros(m*m)))
    if taper: parts=[(v*np.c_[1-taper*v[:,1],np.ones(len(v)),np.ones(len(v))],f,m,e,c) for v,f,m,e,c in parts]          # ring blocks are cut as wedges
    return parts
def tomesh(name,parts,mats):
    V=[];F=[];M=[];E=[];C=[];o=0
    for v,f,m,e,c in parts: V.append(v);F+=[tuple(dict.fromkeys((np.asarray(q)+o).tolist())) for q in f];M+=[m]*len(f);E.append(e);C.append(c);o+=len(v)
    V=np.concatenate(V);me=bpy.data.meshes.new(name);me.from_pydata(V.tolist(),[],F);me.polygons.foreach_set('material_index',M);me.polygons.foreach_set('use_smooth',[True]*len(F))
    a=me.attributes.new('lp','FLOAT_VECTOR','POINT');a.data.foreach_set('vector',V.astype('f').ravel())
    a=me.attributes.new('edge','FLOAT','POINT');a.data.foreach_set('value',np.concatenate(E).astype('f'));a=me.attributes.new('chip','FLOAT','POINT');a.data.foreach_set('value',np.concatenate(C).astype('f'))
    for m in mats: me.materials.append(m)
    me.update();return me
def slush(seed,L,end=True):
    """frozen slush under a block and at one end of it: thin, uneven, squeezed out in places"""
    g=np.random.default_rng(900+seed);out=[]
    for ax,n,h,c in ((2,(70,10,3),(L/2,.25,GAP+.004),(0,0,-.25)),(0,(3,10,34),(.0095,.25,.25),(L/2+.0075,0,0))):
        if ax==0 and not end: continue
        P,F=boxgrid(*n,1.3);h=np.array(h);b=P*h;w0,w1=waves(g,8,7),waves(g,12,30);v=b.copy()
        s=np.sign(b[:,1])*np.clip(np.abs(P[:,1])*1.5-.5,0,1);v[:,1]+=s*(-.040+.030*noise(b*[1,.2,1],w0)+.016*noise(b*[1,.2,1],w1))
        ov=np.clip((noise(b*[1,.1,1]+3,w0)+.5*noise(b*[1,.1,1],w1)-.55)*1.6,0,1)*np.abs(s);v[:,1]+=s*.055*ov;v[:,ax]*=1+1.3*ov
        v[:,ax]*=1+.30*noise(b*[1,1,1],w1)*(np.abs(P[:,1])>.6)
        out.append((v+c,F,0,np.ones(len(v)),np.zeros(len(v))))
    return out
# ------------------------------------------------------------------ materials
class NT:
    """short way to write node trees"""
    def __init__(s,t): s.t=t;s.n=t.nodes;s.l=t.links
    def __call__(s,kind,*a,out=0,**k):
        n=s.n.new(kind)
        for key,v in k.items():
            if key.startswith('_'): s.put(n.inputs[key[1:].replace('_',' ')],v)
            else: setattr(n,key,v)
        for i,v in enumerate(a):
            if v is not None: s.put(n.inputs[i],v)
        return n.outputs[out]
    def put(s,i,v):
        if isinstance(v,bpy.types.NodeSocket): s.l.new(v,i)
        else: i.default_value=v
    def m(s,op,a,b=None,c=None,clamp=False): return s('ShaderNodeMath',a,b,c,operation=op,use_clamp=clamp)
    def ramp(s,x,a,b,c=0.,d=1.): return s('ShaderNodeMapRange',x,a,b,c,d,interpolation_type='SMOOTHSTEP')
    def att(s,name,inst=False,out=2): return s('ShaderNodeAttribute',attribute_name=name,attribute_type='INSTANCER' if inst else 'GEOMETRY',out=out)
    def mix(s,f,a,b): return s('ShaderNodeMixShader',f,a,b)
    def add(s,a,b): return s('ShaderNodeAddShader',a,b)
    def noise(s,v,sc,det=2.,rough=.5,dist=0.): return s('ShaderNodeTexNoise',_Vector=v,_Scale=sc,_Detail=det,_Roughness=rough,_Distortion=dist)
    def col(s,f,a,b):
        n=s.n.new('ShaderNodeMix');n.data_type='RGBA';s.put(n.inputs[0],f);s.put(n.inputs[6],a);s.put(n.inputs[7],b);return n.outputs[2]
def newmat(name):
    m=bpy.data.materials.new(name);m.use_nodes=True;m.node_tree.nodes.clear();t=NT(m.node_tree);o=t.n.new('ShaderNodeOutputMaterial');return m,t,o.inputs['Surface']
WHITE=(.86,.93,.97,1)
def materials():
    out={}
    # ---- the ice itself
    m,t,o=newmat('ice');q=t('ShaderNodeVectorMath',t.att('lp',out=1),t('ShaderNodeCombineXYZ',t.m('MULTIPLY',t.att('sd',1),37.),t.m('MULTIPLY',t.att('sd',1),91.),t.m('MULTIPLY',t.att('sd',1),53.)),operation='ADD')
    fr,ti,ht,fl=t.att('fr',1),t.att('ti',1),t.att('ht',1),t.att('fl',1);edge,chip=t.att('edge'),t.att('chip')
    n1=t.noise(q,3.2,2.);n2=t.noise(q,17.,3.,.62);n3=t.noise(q,60.,1.,.6)
    sep=t('ShaderNodeSeparateXYZ',q);saw=t('ShaderNodeTexWave',_Vector=t('ShaderNodeVectorRotate',q,rotation_type='EULER_XYZ',_Rotation=(0,.35,0)),_Scale=21.,_Distortion=1.1,_Detail=3.,_Detail_Scale=1.2,_Detail_Roughness=.7,bands_direction='X',out=1)
    sawm=t.m('MULTIPLY',t.m('MULTIPLY',t.ramp(n1,.50,.66),t.m('SUBTRACT',1.,chip)),t.m('LESS_THAN',t.m('FRACT',t.m('MULTIPLY',t.att('sd',1),17.)),.34))                                      # saw marks only in some places, never on a fresh chip
    e=t.m('ADD',edge,t.m('MULTIPLY',t.m('SUBTRACT',n2,.5),.10));rim=t.m('SUBTRACT',1.,t.ramp(e,0.,t.m('ADD',.012,t.m('MULTIPLY',t.m('MULTIPLY',fr,.15),t.ramp(n1,.34,.66)))))                          # white frost along the edges
    patch=t.m('MULTIPLY',t.ramp(t.m('ADD',n1,t.m('MULTIPLY',t.m('SUBTRACT',t.m('ADD',t.m('MULTIPLY',n2,.7),t.m('MULTIPLY',n3,.3)),.5),.75)),t.m('SUBTRACT',.86,t.m('MULTIPLY',fr,.42)),t.m('SUBTRACT',1.02,t.m('MULTIPLY',fr,.42))),.75)
    F=t.m('MAXIMUM',t.m('MULTIPLY',rim,.8),patch);F=t.m('MAXIMUM',F,t.m('MULTIPLY',t.m('MULTIPLY',t.m('MULTIPLY',t.ramp(saw,.55,.95),t.ramp(n2,.46,.68)),sawm),.20));F=t.m('MAXIMUM',t.m('MAXIMUM',F,t.m('MULTIPLY',t.ramp(n2,.35,.8),.08)),fl,clamp=True)
    h=t.m('ADD',t.m('MULTIPLY',n1,.55),t.m('ADD',t.m('MULTIPLY',n2,.16),t.m('MULTIPLY',t.m('MULTIPLY',saw,sawm),.008)))
    bu=t('ShaderNodeBump',_Strength=.55,_Distance=.045,_Height=h);ro=t.m('ADD',.03,t.m('MULTIPLY',t.ramp(n1,.38,.72),.20))
    hot=t.ramp(t.att('ht',1),.05,.60);rimh=t.ramp(t.att('edge'),.075,.0);tint=t.col(hot,t.col(ti,(.985,.995,.994,1),(.935,.978,.972,1)),(1,.80,.42,1));WH=t.col(hot,WHITE,(.70,.40,.13,1))          # while a block still holds heat it is gold all through, so cold light cannot turn it pink
    glass=t('ShaderNodeBsdfGlass',_Color=tint,_Roughness=ro,_IOR=1.31,_Normal=bu)
    frost=t.mix(.52,t('ShaderNodeBsdfDiffuse',WH,_Normal=bu),t('ShaderNodeBsdfTranslucent',WH,_Normal=bu))
    frost=t.mix(t.m('MULTIPLY',t('ShaderNodeFresnel',1.33,bu),.8),frost,t('ShaderNodeBsdfAnisotropic',(1,1,1,1),_Roughness=.12,_Normal=bu))         # a wet film over the frost
    bf=t('ShaderNodeNewGeometry',out=6);s=t.mix(t.m('MAXIMUM',F,t.m('MULTIPLY',t.m('MULTIPLY',bf,t.att('hz',1)),t.m('ADD',.08,t.m('MULTIPLY',n1,.42)),clamp=True)),glass,frost);lp=t.n.new('ShaderNodeLightPath')
    s=t.mix(t.m('MULTIPLY',t.m('MULTIPLY',t('ShaderNodeFresnel',1.5,bu),t.m('SUBTRACT',1.,bf)),t.ramp(n1,.30,.50,.45,1.)),s,t('ShaderNodeBsdfAnisotropic',(1,1,1,1),_Roughness=.06,_Normal=bu))
    f2=t.mix(.52,t('ShaderNodeBsdfDiffuse',WH),t('ShaderNodeBsdfTranslucent',WH));s2=t.mix(t.m('ADD',.24,t.m('MULTIPLY',t.att('hz',1),.12)),t('ShaderNodeBsdfGlass',tint,_Roughness=.12,_IOR=1.31),f2)          # same ice without textures, for rays that already went through a block
    s=t.mix(t.m('GREATER_THAN',lp.outputs['Ray Depth'],2.5),s,s2);s=t.mix(t.m('GREATER_THAN',lp.outputs['Ray Depth'],5.5),s,f2)
    sh=t('ShaderNodeBsdfTransparent',t.col(t.ramp(edge,.07,.0),(.80,.815,.81,1),(.42,.44,.45,1)))          # what one ice surface lets through to a shadow ray, core included
    fz=t.m('ADD',.55,t.m('MULTIPLY',t('ShaderNodeSeparateXYZ',t('ShaderNodeNewGeometry',out=1),out=2),.55))          # an ember is brighter on top, so a falling block keeps its shape
    s=t.add(s,t('ShaderNodeEmission',(1,.36,.02,1),t.m('MULTIPLY',t.m('MULTIPLY',t.m('MULTIPLY',t.m('POWER',ht,1.6),t.m('ADD',.30,t.m('MULTIPLY',rimh,2.6))),fz),t.m('SUBTRACT',1.,lp.outputs['Is Diffuse Ray']))))
    s=t.mix(t.m('MULTIPLY',t.att('em',1),.70),s,t('ShaderNodeEmission',t.col(t.ramp(ht,.6,1.),(1,.35,.02,1),(1,.50,.08,1)),t.m('MULTIPLY',t.m('SUBTRACT',1.,lp.outputs['Is Diffuse Ray']),t.m('MULTIPLY',t.m('MULTIPLY',t.att('br',1),t.m('ADD',.40,t.m('MULTIPLY',rimh,5.))),fz))));s=t.mix(lp.outputs['Is Shadow Ray'],s,sh);t.put(o,s);m.cycles.emission_sampling='NONE';out['ice']=m
    # ---- milk: tiny trapped air, soft at its border, holds the ember while the block is young
    m,t,o=newmat('milk');mk,ht=t.att('mk',1),t.att('ht',1);q=t('ShaderNodeVectorMath',t.att('lp',out=1),t('ShaderNodeCombineXYZ',t.m('MULTIPLY',t.att('sd',1),37.),t.m('MULTIPLY',t.att('sd',1),91.),0.),operation='ADD')
    st=t('ShaderNodeVectorMath',q,(.8,1.8,1.5),operation='MULTIPLY');n=t.noise(st,8.,4.,.72);env=t.att('edge')
    d=t.m('MULTIPLY',t.m('MULTIPLY',env,t.ramp(n,.32,.66,.10,1.)),mk,clamp=True)
    s=t.mix(.55,t('ShaderNodeBsdfDiffuse',(.90,.95,.97,1)),t('ShaderNodeBsdfTranslucent',(.90,.95,.97,1)));s=t.mix(t.m('MULTIPLY',d,.66),t('ShaderNodeBsdfTransparent',(1,1,1,1)),s);lp=t.n.new('ShaderNodeLightPath');s=t.add(s,t('ShaderNodeEmission',(1,.37,.02,1),t.m('MULTIPLY',t.m('MULTIPLY',t.m('POWER',ht,1.5),2.7),t.m('MULTIPLY',t.m('ADD',env,.16),t.m('SUBTRACT',1.,lp.outputs['Is Diffuse Ray'])))));m.cycles.emission_sampling='NONE'
    s=t.mix(lp.outputs['Is Shadow Ray'],s,t('ShaderNodeBsdfTransparent',t.col(t.m('MULTIPLY',t.m('MULTIPLY',env,mk),.42),(1,1,1,1),(.10,.11,.11,1))));t.put(o,s);out['milk']=m
    # ---- bubbles: bright rim, clear middle
    m,t,o=newmat('bubble');lw=t('ShaderNodeLayerWeight',.35,out=1)
    s=t.mix(.5,t('ShaderNodeBsdfDiffuse',(.95,.97,1,1)),t('ShaderNodeBsdfTranslucent',(.95,.97,1,1)));s=t.mix(t.ramp(lw,.1,.7,.18,.95),t('ShaderNodeBsdfTransparent',(1,1,1,1)),s);t.put(o,s);out['bubble']=m
    # ---- cracks: a silver sheet that shows only in parts
    m,t,o=newmat('crack');n=t.noise(t.att('lp',out=1),14.,4.,.7);d=t.m('MULTIPLY',t.ramp(n,.48,.62),t.ramp(t.att('edge'),.0,.5),clamp=True)
    s=t.mix(.45,t('ShaderNodeBsdfAnisotropic',(.9,.95,1,1),_Roughness=.2),t.mix(.5,t('ShaderNodeBsdfDiffuse',WHITE),t('ShaderNodeBsdfTranslucent',WHITE)));s=t.mix(t.m('MULTIPLY',d,.55),t('ShaderNodeBsdfTransparent',(1,1,1,1)),s);t.put(o,s);out['crack']=m
    # ---- slush in the joints
    m,t,o=newmat('slush');p=t('ShaderNodeNewGeometry');n=t.noise(p,22.,4.,.65);bu=t('ShaderNodeBump',_Strength=.7,_Distance=.02,_Height=n)
    c=t.col(n,(.88,.93,.95,1),(.96,.985,.99,1));s=t.mix(.30,t('ShaderNodeBsdfDiffuse',c,_Normal=bu),t('ShaderNodeBsdfTranslucent',c,_Normal=bu));s=t.mix(t.m('MULTIPLY',t('ShaderNodeFresnel',1.31,bu),.6),s,t('ShaderNodeBsdfAnisotropic',(1,1,1,1),_Roughness=.25,_Normal=bu));ga=t.ramp(t.noise(t('ShaderNodeVectorMath',p,t.att('sd',1),operation='ADD'),3.4,3.,.6),.42,.50);ga=t.m('MAXIMUM',ga,t.m('LESS_THAN',t.m('ABSOLUTE',t('ShaderNodeSeparateXYZ',t.att('lp',out=1),out=1)),.195));s=t.mix(ga,t('ShaderNodeBsdfTransparent',(1,1,1,1)),s);lp=t.n.new('ShaderNodeLightPath');s=t.mix(lp.outputs['Is Shadow Ray'],s,t('ShaderNodeBsdfTransparent',(.52,.53,.54,1)));t.put(o,s);out['slush']=m
    return out
def water():
    m,t,o=newmat('water');p=t('ShaderNodeNewGeometry');bu=t('ShaderNodeBump',_Strength=.15,_Distance=.02,_Height=t.noise(p,6.));lp=t.n.new('ShaderNodeLightPath')
    t.put(o,t.mix(lp.outputs['Is Shadow Ray'],t('ShaderNodeBsdfGlass',(.98,.99,1,1),_Roughness=.0,_IOR=1.33,_Normal=bu),t('ShaderNodeBsdfTransparent',(.95,.97,.98,1))));return m
def puddle(A,seed,mat,scene,reach=.10,top=.016,step=.012):
    """meltwater round the foot of the blocks in A (x y z yaw length width ..): one flat skin with a rounded, uneven outline"""
    g=np.random.default_rng(seed);lo,hi=A[:,:2].min(0)-1,A[:,:2].max(0)+1;n,m=[int(k) for k in np.ceil((hi-lo)/step)]
    X,Y=np.meshgrid(lo[0]+np.arange(n)*step,lo[1]+np.arange(m)*step);X,Y=X.ravel(),Y.ravel();P=np.c_[X,Y,X*0];d=np.full(len(X),9.)
    for a in A:
        c,s_=math.cos(a[3]),math.sin(a[3]);x,y=X-a[0],Y-a[1];d=np.minimum(d,np.hypot(np.maximum(np.abs(x*c+y*s_)-a[4]/2,0),np.maximum(np.abs(y*c-x*s_)-a[5]/2,0)))
    w=reach*(1+.9*noise(P,waves(g,8,4))+.35*noise(P,waves(g,8,13)))-d;z=top*np.sqrt(np.clip(w/.05,0,1))
    f=(np.arange(m-1)[:,None]*n+np.arange(n-1)[None]).ravel();f=np.c_[f,f+1,f+n+1,f+n];f=f[(z[f]>0).any(1)];u,q=np.unique(f,return_inverse=True)
    me=bpy.data.meshes.new('water');me.from_pydata(np.c_[X,Y,z+.0008][u].tolist(),[],q.reshape(-1,4).tolist());me.polygons.foreach_set('use_smooth',[True]*len(f));me.materials.append(mat);o=bpy.data.objects.new('water',me);scene.collection.objects.link(o);return o
def snowmat():
    m,t,o=newmat('snow');p=t('ShaderNodeNewGeometry');bu=t('ShaderNodeBump',_Strength=1.,_Distance=.03,_Height=t.m('ADD',t.noise(p,48.,4.,.75),t.noise(p,12.,3.)));c=t.col(t.m('MULTIPLY',t.ramp(t.noise(p,26.,4.,.7),.36,.60),t.ramp(t.noise(p,7.,3.,.6),.25,.50,.55,1.)),(.55,.60,.66,1),(.96,.98,1,1))
    t.put(o,t.mix(.28,t('ShaderNodeBsdfDiffuse',c,_Normal=bu),t('ShaderNodeBsdfTranslucent',c,_Normal=bu)));return m
def snow(A,seed,mat,scene,cover=.6,top=.085,step=.018,z0=None):
    """soft uneven snow on the tops of the blocks in A, thicker in places, missing in others"""
    g=np.random.default_rng(seed);w0,w1,w2=waves(g,10,2.2),waves(g,12,9),waves(g,12,34);V=[];F=[];o=0
    for a in A:
        n,m=int(a[4]/step)+1,int(a[5]/step)+1;X,Y=np.meshgrid(np.linspace(-a[4]/2,a[4]/2,n),np.linspace(-a[5]/2,a[5]/2,m));X,Y=X.ravel(),Y.ravel();c,s_=math.cos(a[3]),math.sin(a[3]);x,y=X*c-Y*s_+a[0],X*s_+Y*c+a[1];P=np.c_[x,y,x*0+a[2]]
        e=np.minimum(a[4]/2-np.abs(X),a[5]/2-np.abs(Y));q=np.clip((e-.018-.025*(1+noise(P,w1)))/.07,-1,1);h=top*(.75+.6*noise(P,w0)+.22*noise(P,w1)+.05*noise(P,w2))-top*(1-cover)*1.1
        z=np.minimum(h,top*2)*np.sqrt(np.clip(q,0,1))-.02*(q<=0);f=(np.arange(m-1)[:,None]*n+np.arange(n-1)[None]).ravel();f=np.c_[f,f+1,f+n+1,f+n];f=f[(z[f]>.004).any(1)];V.append(np.c_[x,y,z+(a[2]+a[6]/2-.012 if z0 is None else z0)]);F.append(f+o);o+=len(X)
    V=np.concatenate(V);F=np.concatenate(F);u,q=np.unique(F,return_inverse=True);me=bpy.data.meshes.new('snow');me.from_pydata(V[u].tolist(),[],q.reshape(-1,4).tolist());me.polygons.foreach_set('use_smooth',[True]*len(F));me.materials.append(mat);b=bpy.data.objects.new('snow',me);scene.collection.objects.link(b);return b
# ------------------------------------------------------------------ instancer
TAPER=((.145,4),(.40,10),(.56,4),(.80,3),(1.30,2),(1.96,2))          # 1/radius of a ring, number of meshes
def library(mats):
    """two hidden collections: ice variants (long, short, then wedges) and slush variants"""
    ic=bpy.data.collections.new('ICE');co=bpy.data.collections.new('CORE');mm=[mats[k] for k in('ice','milk','bubble','crack')];spec=[(i,1. if i<NL else .5,0.) for i in range(NL+NS)]
    for k,n in TAPER: spec+=[(100+len(spec)+q,1.,k) for q in range(n)]
    for i,(sd,L,k) in enumerate(spec): p=block(sd,L,k);ic.objects.link(bpy.data.objects.new('ICE%03d'%i,tomesh('ICE%03d'%i,p[:1],mm)));c=bpy.data.objects.new('CORE%03d'%i,tomesh('CORE%03d'%i,p[1:],mm));c.visible_shadow=False;co.objects.link(c)
    sc=bpy.data.collections.new('SLUSH')
    for i in range(18): sc.objects.link(bpy.data.objects.new('SLUSH%03d'%i,tomesh('SLUSH%03d'%i,slush(i%9,1. if i%9<6 else .5,i<9),[mats['slush']])))          # 9 to 17: no end joint
    return ic,co,sc
def choose(length,rng,clear=.66,plume=.19,taper=None):
    """variant number per block: kind by share, long or short mesh by length, wedge mesh by ring radius"""
    n=len(length);u=rng.random(n);kind=np.where(u<clear,0,np.where(u<clear+plume,1,2));short=length<.72
    lo=[np.arange(k,NL,3) for k in range(3)];sh=[np.array([i for i in range(NL,NL+NS) if i%3==k]) for k in range(3)]
    v=np.array([rng.choice(sh[k] if s else lo[k]) for k,s in zip(kind,short)]);base=np.where(short,.5,1.)
    if taper is not None:
        cl=np.array([k for k,_ in TAPER]);off=NL+NS+np.r_[0,np.cumsum([m for _,m in TAPER])];w=np.where(taper>0)[0];c=np.abs(np.log(taper[w][:,None]/cl)).argmin(1)
        v[w]=off[c]+(rng.random(len(w))*np.array([m for _,m in TAPER])[c]).astype(int);kind[w]=np.array([(100+q)%3 for q in range(off[-1])])[v[w]];base[w]=1.
    return v,kind,base
def instancer(name,coll,pos,rot,scl,var,attrs,scene):
    n=len(pos);me=bpy.data.meshes.new(name);me.from_pydata(np.asarray(pos).tolist(),[],[])
    for k,v in dict(rot=rot,scl=scl).items(): me.attributes.new(k,'FLOAT_VECTOR','POINT').data.foreach_set('vector',np.asarray(v,'f').ravel())
    me.attributes.new('var','INT','POINT').data.foreach_set('value',np.asarray(var,'i'))
    for k,v in attrs.items(): me.attributes.new(k,'FLOAT','POINT').data.foreach_set('value',np.asarray(v,'f'))
    ob=bpy.data.objects.new(name,me);scene.collection.objects.link(ob)
    ng=bpy.data.node_groups.new(name,'GeometryNodeTree');ng.interface.new_socket('Geometry',in_out='INPUT',socket_type='NodeSocketGeometry');ng.interface.new_socket('Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    N,L=ng.nodes,ng.links;i=N.new('NodeGroupInput');o=N.new('NodeGroupOutput');ip=N.new('GeometryNodeInstanceOnPoints');ci=N.new('GeometryNodeCollectionInfo');ci.inputs['Collection'].default_value=coll;ci.inputs['Separate Children'].default_value=True;ci.inputs['Reset Children'].default_value=True
    def na(nm,ty):
        a=N.new('GeometryNodeInputNamedAttribute');a.data_type=ty;a.inputs['Name'].default_value=nm;return next(s for s in a.outputs if s.enabled)
    e=N.new('FunctionNodeEulerToRotation');L.new(na('rot','FLOAT_VECTOR'),e.inputs[0])
    L.new(i.outputs[0],ip.inputs['Points']);L.new(ci.outputs[0],ip.inputs['Instance']);ip.inputs['Pick Instance'].default_value=True;L.new(na('var','INT'),ip.inputs['Instance Index']);L.new(e.outputs[0],ip.inputs['Rotation']);L.new(na('scl','FLOAT_VECTOR'),ip.inputs['Scale']);L.new(ip.outputs[0],o.inputs[0])
    ob.modifiers.new('inst','NODES').node_group=ng;return ob
class Moving:
    """points with two poses per frame; the geometry nodes blend them with the exact sub-frame time"""
    def __init__(s,name,coll,n,scene,var,**attrs):
        me=bpy.data.meshes.new(name);me.from_pydata(np.zeros((n,3)).tolist(),[],[]);s.me=me;s.n=n
        for k in ('p0','p1','r0','r1','s0','s1'): me.attributes.new(k,'FLOAT_VECTOR','POINT')
        for k in ('kf','on'): me.attributes.new(k,'FLOAT','POINT')
        me.attributes.new('var','INT','POINT');me.attributes['var'].data.foreach_set('value',np.asarray(var,'i'))
        for k,v in attrs.items(): me.attributes.new(k,'FLOAT','POINT');s.put(k,v)
        s.ob=ob=bpy.data.objects.new(name,me);scene.collection.objects.link(ob)
        ng=bpy.data.node_groups.new(name,'GeometryNodeTree');ng.interface.new_socket('Geometry',in_out='INPUT',socket_type='NodeSocketGeometry');ng.interface.new_socket('Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry');N,L=ng.nodes,ng.links
        def na(nm,ty='FLOAT_VECTOR'):
            a=N.new('GeometryNodeInputNamedAttribute');a.data_type=ty;a.inputs['Name'].default_value=nm;return next(x for x in a.outputs if x.enabled)
        def vm(op,a,b=None,sc=None):
            q=N.new('ShaderNodeVectorMath');q.operation=op;L.new(a,q.inputs[0])
            if b is not None: L.new(b,q.inputs[1])
            if sc is not None: L.new(sc,q.inputs['Scale'])
            return q.outputs[0]
        tm=N.new('GeometryNodeInputSceneTime');f=N.new('ShaderNodeMath');f.operation='SUBTRACT';L.new(tm.outputs['Frame'],f.inputs[0]);L.new(na('kf','FLOAT'),f.inputs[1]);g=N.new('ShaderNodeMath');g.operation='ADD';g.use_clamp=True;L.new(f.outputs[0],g.inputs[0]);g.inputs[1].default_value=.5
        mix=lambda a,b: vm('ADD',na(a),vm('SCALE',vm('SUBTRACT',na(b),na(a)),sc=g.outputs[0]))
        i=N.new('NodeGroupInput');o=N.new('NodeGroupOutput');sp=N.new('GeometryNodeSetPosition');ip=N.new('GeometryNodeInstanceOnPoints');ci=N.new('GeometryNodeCollectionInfo');ci.inputs['Collection'].default_value=coll;ci.inputs['Separate Children'].default_value=True;ci.inputs['Reset Children'].default_value=True
        L.new(i.outputs[0],sp.inputs['Geometry']);L.new(mix('p0','p1'),sp.inputs['Position']);L.new(sp.outputs[0],ip.inputs['Points']);L.new(ci.outputs[0],ip.inputs['Instance']);ip.inputs['Pick Instance'].default_value=True;L.new(na('var','INT'),ip.inputs['Instance Index'])
        c=N.new('FunctionNodeCompare');c.data_type='FLOAT';c.operation='GREATER_THAN';fl=[x for x in c.inputs if x.enabled];L.new(na('on','FLOAT'),fl[0]);fl[1].default_value=.5;L.new(c.outputs[0],ip.inputs['Selection'])
        e=N.new('FunctionNodeEulerToRotation');L.new(mix('r0','r1'),e.inputs[0]);L.new(e.outputs[0],ip.inputs['Rotation']);L.new(mix('s0','s1'),ip.inputs['Scale']);L.new(ip.outputs[0],o.inputs[0]);ob.modifiers.new('inst','NODES').node_group=ng
    def put(s,k,v):
        d=s.me.attributes[k].data;v=np.asarray(v,'f');d.foreach_set('vector' if v.ndim==2 else 'value',v.ravel())
    def pose(s,kf,on,p0,r0,s0,p1=None,r1=None,s1=None,**attrs):
        for k,v in dict(p0=p0,r0=r0,s0=s0,p1=p0 if p1 is None else p1,r1=r0 if r1 is None else r1,s1=s0 if s1 is None else s1,kf=np.full(s.n,float(kf)),on=on,**attrs).items(): s.put(k,v)
        s.me.vertices.foreach_set('co',np.asarray(p0,'f').ravel());s.me.update_tag();s.me.update()
def build(A,scene,seed=7,**over):
    """A: rows of x y z yaw length thickness height. Returns the two instancer objects."""
    g=np.random.default_rng(seed);n=len(A);mats=materials();ic,co,sc=library(mats);var,kind,base=choose(A[:,4],g)
    flip=g.integers(0,2,(n,2))*np.pi                                      # every mesh can stand four ways
    rot=np.c_[flip[:,0]+np.clip(g.normal(0,.010,n),-.016,.016),np.clip(g.normal(0,.007,n),-.012,.012),A[:,3]+flip[:,1]+np.clip(g.normal(0,.016,n),-.028,.028)];pos=A[:,:3].copy();out=np.clip(g.normal(0,.016,n),-.03,.03);pos[:,0]-=np.sin(A[:,3])*out;pos[:,1]+=np.cos(A[:,3])*out
    scl=np.c_[A[:,4]/base/.985*.975,A[:,5]/.5*g.uniform(.95,1.0,n),A[:,6]/.5*np.ones(n)]
    hz=np.where(kind>0,1.,np.where(g.random(n)<.45,g.uniform(.12,.4,n),g.uniform(.7,1.2,n)))        # .45 of the clear kind is really clear
    at=dict(hz=hz,sd=g.random(n),fr=np.clip(g.normal(.58,.24,n),.14,1.1),ti=g.beta(1.6,2.4,n),br=np.ones(n),em=np.zeros(n),mk=np.where(kind==2,g.uniform(.65,1,n),g.uniform(.65,1,n)*hz),ht=np.zeros(n),fl=np.zeros(n));at.update(over)
    a=instancer('ice',ic,pos,rot,scl,var,at,scene);instancer('core',co,pos,rot,scl,var,at,scene).visible_shadow=False
    sv=np.where(A[:,4]<.72,6+g.integers(0,3,n),g.integers(0,6,n));sl=np.where(A[:,4]<.72,.5,1.)
    b=instancer('slush',sc,A[:,:3],np.c_[np.zeros((n,2)),A[:,3]],np.c_[A[:,4]/.985/sl,A[:,5]/.5,A[:,6]/.5],sv,dict(sd=g.random(n)),scene);return a,b
# ------------------------------------------------------------------ scene, render
def reset():
    for c in (bpy.data.objects,bpy.data.meshes,bpy.data.materials,bpy.data.lights,bpy.data.cameras,bpy.data.collections):
        for x in list(c): c.remove(x)
    return bpy.context.scene
def camera(S,p,a,hfov,focus,fstop):
    c=bpy.data.objects.new('cam',bpy.data.cameras.new('cam'));S.collection.objects.link(c);S.camera=c;c.data.sensor_fit='HORIZONTAL';c.data.angle=math.radians(hfov);c.data.clip_start=.02;c.data.clip_end=2000
    p=Vector(p);d=(Vector(a)-p).normalized();r=d.cross(Vector((0,0,1))).normalized();u=r.cross(d);c.matrix_world=Matrix.Translation(p)@Matrix((r,u,-d)).transposed().to_4x4()
    c.data.dof.use_dof=True;c.data.dof.focus_distance=focus;c.data.dof.aperture_fstop=fstop;c.data.dof.aperture_blades=9;return c
def light(S,kind,loc,energy,col,size=.3,aim=None,seen=False,**k):
    l=bpy.data.lights.new('L',kind);l.energy=energy;l.color=col
    if kind=='AREA': l.size=size
    else: l.shadow_soft_size=size
    for a,b in k.items(): setattr(l,a,b)
    o=bpy.data.objects.new('L',l);S.collection.objects.link(o);o.location=loc
    if aim is not None: o.rotation_euler=(Vector(aim)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
    o.visible_camera=False;o.visible_transmission=seen;o.visible_glossy=seen;return o             # a lamp is felt, never seen
def cycles(S,w,h,samples,thr=.02):
    p=bpy.context.preferences.addons['cycles'].preferences;p.compute_device_type='METAL';p.get_devices()
    for d in p.devices: d.use=d.type!='CPU'
    r=S.render;r.engine='CYCLES';c=S.cycles;c.device='GPU';r.resolution_x,r.resolution_y,r.resolution_percentage=w,h,100;c.samples=samples;c.use_adaptive_sampling=True;c.adaptive_threshold=thr
    c.max_bounces=9;c.transmission_bounces=8;c.diffuse_bounces=2;c.glossy_bounces=3;c.transparent_max_bounces=20;c.caustics_reflective=c.caustics_refractive=False;c.sample_clamp_indirect=4.;c.sample_clamp_direct=0.
    c.use_denoising=True;c.denoiser='OPENIMAGEDENOISE';c.denoising_input_passes='RGB_ALBEDO_NORMAL';r.use_persistent_data=True;S.view_settings.view_transform='AgX';S.view_settings.look='AgX - Medium High Contrast'
