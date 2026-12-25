"""Step 3e: painted model-railway people. Each is one smooth solid (signed distance field) cast as a mesh, then 'painted' by region."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import openvdb as vdb
VX=.0165
class Fig:
    def __init__(s): s.p=[]
    def ell(s,c,r,col,k=.03,R=None): s.p.append(('e',np.array(c,float),np.array(r,float),R,col,k))
    def cap(s,a,b,r0,r1,col,k=.03,fl=1.): s.p.append(('c',np.array(a,float),np.array(b,float),(r0,r1,fl),col,k))
    def box(s,c,h,r,col,k=.008,R=None): s.p.append(('b',np.array(c,float),np.array(h,float),(r,R),col,k))
    def cone(s,z0,z1,r0,r1,ar,col,k=.03,folds=.012,ph=0,cy=0): s.p.append(('k',z0,z1,(r0,r1,ar,folds,ph,cy),col,k))
    @staticmethod
    def bb(q):
        if q[0]=='e': r=q[2].max(); return q[1]-r,q[1]+r
        if q[0]=='c': r=max(q[3][:2]); return np.minimum(q[1],q[2])-r,np.maximum(q[1],q[2])+r
        if q[0]=='b': r=np.linalg.norm(q[2]); return q[1]-r,q[1]+r
        r=max(q[3][:2])+.04; return np.array((-r,-r,q[1])),np.array((r,r,q[2]))
    @staticmethod
    def d(q,P):
        t=q[0]
        if t=='e':
            X=P-q[1]; X=X@q[3] if q[3] is not None else X; k0=np.linalg.norm(X/q[2],axis=1); k1=np.linalg.norm(X/q[2]**2,axis=1); return np.where(k1>1e-9,k0*(k0-1)/np.maximum(k1,1e-9),-q[2].min())
        if t=='c':
            a,b=q[1],q[2]; X=(P-a)*np.array((1,q[3][2],1)); ab=(b-a)*np.array((1,q[3][2],1)); h=np.clip(X@ab/(ab@ab),0,1); return np.linalg.norm(X-h[:,None]*ab,axis=1)-(q[3][0]+(q[3][1]-q[3][0])*h)
        if t=='b':
            X=P-q[1]; r,R=q[3]; X=X@R if R is not None else X; w=np.abs(X)-(q[2]-r); return np.linalg.norm(np.maximum(w,0),axis=1)+np.minimum(w.max(1),0)-r
        z0,z1=q[1],q[2]; r0,r1,ar,fo,ph,cy=q[3]; z=P[:,2]; h=np.clip((z-z0)/(z1-z0),0,1); r=r0+(r1-r0)*h; y=(P[:,1]-cy)/ar; a=np.arctan2(y,P[:,0])
        rr=np.hypot(P[:,0],y)-r-fo*(1-h)*(np.sin(a*7+ph)+.6*np.sin(a*4+2*ph)); w=np.stack([rr*.9,np.maximum(z0-z,z-z1)],1); return np.linalg.norm(np.maximum(w,0),axis=1)+np.minimum(w.max(1),0)
    def build(s,name,seed):
        lo=np.array((-.42,-.40,-.0));hi=np.array((.42,.40,1.98)); n=np.ceil((hi-lo)/VX).astype(int); g=np.stack(np.meshgrid(*[lo[i]+np.arange(n[i])*VX for i in range(3)],indexing='ij'),-1).reshape(-1,3)
        D=None
        for q in s.p:
            k=q[-1]; e=np.full(len(g),.5); b0,b1=Fig.bb(q); m=((g>b0-.09)&(g<b1+.09)).all(1); e[m]=Fig.d(q,g[m])
            if D is None: D=e
            else: h=np.maximum(k-np.abs(D-e),0)/k; D=np.minimum(D,e)-h*h*k*.25
        D+=fbm(g*7+seed*5,3)*.0035                                  # the hand of the carver
        G=vdb.FloatGrid(1.); G.copyFromArray(np.clip(D,-.1,.1).reshape(n).astype(np.float32)); G.transform=vdb.createLinearTransform(VX); v,qd=G.convertToQuads(0.); v=v+lo; 
        E=np.stack([Fig.d(q,v+np.stack([fbm(v*16+j*9+seed,2) for j in range(3)],1)*.007) for q in s.p],1); c=np.array([q[-2] for q in s.p])[E.argmin(1)]
        me=bpy.data.meshes.new(name); me.from_pydata([tuple(p) for p in v],[],[tuple(int(i) for i in q) for q in qd]); me.validate()
        n0=me.polygons[0].normal; 
        import bmesh; bm=bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm,faces=bm.faces); bmesh.ops.smooth_vert(bm,verts=bm.verts,factor=.3,use_axis_x=True,use_axis_y=True,use_axis_z=True); bm.to_mesh(me); bm.free()
        a=me.attributes.new('Col','FLOAT_COLOR','POINT'); a.data.foreach_set('color',np.concatenate([c,np.ones((len(c),1))],1).astype(np.float32).ravel())
        me.polygons.foreach_set('use_smooth',np.ones(len(me.polygons),bool)); me.materials.append(paint()); return me
def paint():
    m=bpy.data.materials.get('figpaint')
    if m: return m
    from materials import miniature,_n
    m=bpy.data.materials.new('figpaint'); m.use_nodes=True; nt=m.node_tree; nt.nodes.clear(); o=_n(nt,'ShaderNodeOutputMaterial'); g=_n(nt,'ShaderNodeGroup'); g.node_tree=miniature(); a=_n(nt,'ShaderNodeAttribute'); a.attribute_name='Col'
    nt.links.new(a.outputs['Color'],g.inputs['Color']); nt.links.new(g.outputs[0],o.inputs[0])
    for k,v in dict(Rough=.52,Var=.22,Bump=.45,Brush=.9,Dust=.22,Wear=.45,Scale=2.5,Coat=.06).items(): g.inputs[k].default_value=v
    g.inputs['Wear Color'].default_value=(.42,.38,.33,1); return m
SK=[(.55,.33,.22),(.62,.40,.28),(.36,.20,.12),(.20,.11,.07),(.58,.36,.25)]; HR=[(.05,.03,.02),(.16,.09,.04),(.30,.22,.13),(.28,.27,.26),(.02,.018,.018),(.25,.09,.04)]
def person(seed,era):
    r=np.random.default_rng(seed*13+(0 if era=='ord' else 777)); F=Fig(); pick=lambda L:L[int(r.integers(len(L)))]
    if era=='ord': C1=[(.025,.035,.075),(.03,.03,.033),(.11,.12,.13),(.09,.10,.06),(.13,.035,.045),(.17,.15,.12),(.04,.09,.12),(.28,.28,.27)]; C2=[(.02,.025,.05),(.025,.025,.028),(.07,.07,.075),(.10,.085,.065)]
    else: C1=[(.13,.075,.04),(.045,.065,.045),(.10,.04,.05),(.05,.05,.06),(.17,.13,.085),(.035,.04,.065),(.20,.10,.05)]; C2=[(.05,.035,.025),(.035,.035,.04),(.09,.07,.05)]
    coat,pant,skin,hair=pick(C1),pick(C2),pick(SK),pick(HR); shoe=(.02,.014,.011); woman=r.random()<.45; long_=r.random()<(.5 if era=='ord' else .75); st=.075+r.uniform(0,.03); lean=r.uniform(-.02,.02)
    fw=[r.uniform(-.05,.05) for _ in range(2)]
    for i,s in enumerate((-1,1)):
        F.ell((s*st,-.045+fw[i],.034),(.047,.105,.042),shoe,.02); skirt=woman and era!='ord'
        F.cap((s*st,fw[i],.07),(s*.078,fw[i]*.4,.44),.050 if not skirt else .036,.063 if not skirt else .045,pant if not skirt else (.16,.12,.10),.02); F.cap((s*.078,fw[i]*.4,.44),(s*.072,0,.82),.066,.09,pant,.03)
    F.ell((0,0,.88),(.155,.115,.13),coat if long_ else pant,.04); F.ell((lean*.4,0,1.04),(.150,.112,.17),coat,.05); F.ell((lean,-.005,1.22),(.180 if not woman else .165,.122,.20),coat,.05)
    if woman: F.ell((lean,-.075,1.235),(.12,.06,.07),coat,.05)
    for s in(-1,1): F.cap((lean+s*.035,.005,1.405),(lean+s*.165,0,1.325),.058,.064,coat,.05)
    F.cone(1.375,1.425,.088,.070,.95,tuple(np.array(coat)*.7),.02,0)
    z0=r.uniform(.42,.60) if long_ else r.uniform(.74,.82)
    if long_ or r.random()<.6: F.cone(z0,1.16,.225 if long_ else .195,.150,.74,coat,.05,.012,r.uniform(0,6)); 
    if long_: F.cone(1.02,1.05,.165,.163,.76,tuple(np.array(coat)*.72),.006,0)     # belt
    [F.ell((lean+.012,-.128+.012*abs(b-2),.94+.10*b),(.009,.008,.009),tuple(np.array(coat)*.35+.01),.002) for b in range(4)]          # buttons
    # arms
    pose=[pick(('down','bag','pocket','phone','fold','down')) for _ in range(2)]
    if pose[0]=='fold' or pose[1]=='fold': pose=['fold','fold']
    for i,s in enumerate((-1,1)):
        sh=np.array((lean+s*.186,0,1.312)); p=pose[i]
        el,wr={'down':((s*.245,.03,1.09),(s*.235,-.045,.84)),'bag':((s*.245,.02,1.08),(s*.25,-.01,.82)),'pocket':((s*.275,.05,1.10),(s*.185,-.09,.93)),'phone':((s*.235,-.03,1.09),(s*.10,-.21,1.24)),'fold':((s*.235,-.03,1.10),(-s*.03,-.155,1.13+.03*s))}[p]
        F.cap(sh,el,.060,.052,coat,.045); F.cap(el,wr,.053,.042,coat,.02); d=np.array(wr)-np.array(el); d/=np.linalg.norm(d)
        if p!='pocket': F.ell(np.array(wr)+d*.045,(.033,.036,.045),skin if (era=='ord' or r.random()<.4) else (.06,.035,.025),.012)
        if p=='phone': F.box(np.array(wr)+d*.05+np.array((0,-.035,.03)),(.022,.008,.042),.004,(.01,.01,.012),.003)
        if p=='bag':
            c=pick([(.09,.045,.025),(.03,.03,.035),(.18,.05,.04),(.06,.07,.09)]); F.box((s*.27,-.01,.60),(.05,.15,.105),.018,c,.004); F.cap((s*.265,-.07,.70),(s*.262,-.01,.775),.012,.012,c,.01); F.cap((s*.265,.05,.70),(s*.262,-.01,.775),.012,.012,c,.01)
    # neck, head, hair
    hx=lean*1.2; F.cap((hx,.012,1.38),(hx,0,1.50),.052,.048,skin,.03); tl=rot('Z',r.uniform(-.5,.5))@rot('X',.42 if 'phone' in pose else r.uniform(-.05,.12)); hc=np.array((hx,-.012,1.595)); h=lambda p:hc+tl@np.array(p,float)
    F.ell(hc,(.070,.086,.100),skin,.02,tl); F.ell(h((0,-.045,-.055)),(.045,.045,.045),skin,.03,tl); F.ell(h((0,-.093,-.012)),(.012,.018,.020),skin,.012,tl)
    for s in(-1,1): F.ell(h((s*.071,.005,-.01)),(.012,.018,.026),skin,.008,tl); F.ell(h((s*.028,-.0815,.012)),(.0105,.008,.0075),(.02,.015,.012),.002,tl); F.ell(h((s*.028,-.081,.034)),(.018,.008,.006),hair,.002,tl)
    F.ell(h((0,-.082,-.047)),(.020,.008,.006),(.35,.12,.10),.002,tl)
    hat=r.random()<(.18 if era=='ord' else .72)
    F.ell(h((0,.016,.026)),(.079,.090,.092),hair,.008,tl)
    if woman: F.ell(h((0,.050,-.045)),(.076,.055,.110 if r.random()<.6 else .07),hair,.02,tl)
    elif r.random()<.25 and era!='ord': F.ell(h((0,-.066,-.068)),(.050,.035,.040),hair,.01,tl)
    if hat:
        c=pick([(.05,.04,.035),(.12,.08,.05),(.04,.05,.055),(.11,.03,.035)] if era!='ord' else [(.03,.03,.035),(.20,.05,.05),(.05,.08,.12)])
        if era=='ord': F.ell(h((0,.008,.050)),(.086,.096,.078),c,.01,tl); F.ell(h((0,0,.012+.02)),(.090,.100,.020),c,.01,tl)
        elif woman: F.ell(h((0,.01,.062)),(.092,.102,.060),c,.01,tl); F.ell(h((0,-.02,.045)),(.108,.125,.019),c,.012,tl)
        else: F.ell(h((0,0,.056)),(.135,.150,.019),c,.012,tl); F.cap(h((0,.004,.06)),h((0,.004,.128)),.078,.066,c,.012); F.cap(h((0,.004,.068)),h((0,.004,.074)),.081,.081,tuple(np.array(c)*.4),.004)
    if r.random()<(.35 if era=='ord' else .7):
        c=pick([(.42,.36,.27),(.17,.05,.045),(.10,.13,.17),(.30,.20,.08)]); 
        for a in np.linspace(0,TAU,11)[:-1]: b=a+TAU/10; F.cap((hx+.075*math.cos(a),.005+.078*math.sin(a),1.435),(hx+.075*math.cos(b),.005+.078*math.sin(b),1.435),.030,.030,c,.02)
        F.cap((hx+.03,-.095,1.42),(hx+.045,-.145,1.16),.026,.030,c,.015,.8)
    if era=='ord' and r.random()<.35: c=pick([(.03,.03,.035),(.16,.04,.04),(.04,.09,.08)]); F.box((lean,.175,1.20),(.115,.065,.165),.035,c,.006); F.box((lean,.245,1.13),(.08,.02,.08),.012,tuple(np.array(c)*.7),.006)
    if era=='ord' and seed%7==3:                         # track worker's vest
        for q in range(len(F.p)):
            if F.p[q][-2]==coat and (F.p[q][0] in('e','k') or F.p[q][2][2]>1.32): F.p[q]=(*F.p[q][:-2],(.52,.60,.05),F.p[q][-1])
        for z in(1.02,1.17): F.cone(z,z+.028,.172,.172,.78,(.6,.6,.56),.004,0)
    return F
def base(seed):
    """the little card disc each figure is glued to"""
    mb=MB(seed); r=np.random.default_rng(seed); mb.lathe((0,0,0),(0,0,1),[(.20,0),(.205,.004),(.198,.012),(0,.013)],'glue' if seed%2 else 'paving',20); mb.ball((r.uniform(-.08,.08),-.13,.012),.03,'glue',8,5,(1.4,1,.4)); return mb
def suitcase(seed,era):
    mb=MB(seed); K='blacksteel'; r=np.random.default_rng(seed)
    if era=='ord': mb.box((0,0,.38),(.17,.105,.27),'leather_ord',.03,jit=.001); [mb.cyl((sx*.12,sy*.06-.02,.05),(sx*.12,sy*.06+.02,.05),.045,K,12) for sx in(-1,1) for sy in(-1,1)]; [mb.cyl((sx*.09,.09,.62),(sx*.09,.09,.98),.009,'oilsteel',6) for sx in(-1,1)]; mb.cyl((-.10,.09,.985),(.10,.09,.985),.016,K,8); [mb.bb(-.17+.055*i,-.155+.055*i,-.111,-.10,.14,.62,'leather_ord',.003) for i in range(1,6)]
    else:
        from step3_platform import trunk; trunk(mb,(0,0,.20),(.27,.13,.20),0,r)
    return mb
def cached_fig(i,era):
    src=open(__file__).read(); key=hashlib.md5((src+inspect.getsource(fbm)).encode()).hexdigest()[:10]; d=os.path.join(HERE,'build/cache'); os.makedirs(d,exist_ok=True); n=f'fig_{era}_{i}'; p=os.path.join(d,f'{n}_{key}.blend')
    if os.path.exists(p):
        with bpy.data.libraries.load(p) as (a,b): b.meshes=list(a.meshes)
        me=b.meshes[0]; me.materials.clear(); me.materials.append(paint()); return me
    for f in os.listdir(d):
        if f.startswith(n+'_'): os.remove(os.path.join(d,f))
    me=person(i,era).build(n,i); mm=me.materials[0]; me.materials.clear(); bpy.data.libraries.write(p,{me}); me.materials.append(mm); return me
def build(ORD,MAG):
    pc=lambda n,f:cached(n,f,__file__)
    from step3_platform import snow_on
    for era,LST,C in(('ord',L.FIG_ORD,ORD),('mag',L.FIG_MAG,MAG)):
        r=np.random.default_rng(3 if era=='ord' else 6)
        for i,(x,y) in enumerate(LST):
            me=cached_fig(i%16,era); a=r.uniform(0,TAU); 
            nb=[(math.dist((x,y),q),q) for j,q in enumerate(LST) if j!=i]; dn,q=min(nb)
            if dn<1.7: a=math.atan2(q[1]-y,q[0]-x)+math.pi/2+r.normal(0,.25)            # people who stand together face each other
            k=r.uniform(.93,1.03)*(.74 if era=='mag' and i in(1,6,12) else 1)
            for n,m,sc in((f'fig_{era}_{i}',me,k),(f'base_{era}_{i}',pc(f'base{i%4}',lambda i=i:base(i%4)),1)):
                o=bpy.data.objects.new(n,m); C.objects.link(o); o.location=(x,y,.010 if n[0]=='f' else .003); o.rotation_euler=(0,0,a); o.scale=(sc,)*3
                if n[0]=='b': o.data=world_mesh(m,era)
            if i%3==0 and dn>.9:
                b=a+.9; o=bpy.data.objects.new(f'case_{era}_{i}',pc(f'case_{era}{i%2}',lambda i=i,era=era:suitcase(i%2+5,era))); C.objects.link(o); o.location=(x+.46*math.cos(b),y+.46*math.sin(b),.003); o.rotation_euler=(0,0,a+r.uniform(-.3,.3))
if __name__=='__main__':
    reset(); sc=bpy.context.scene; O=coll('ORD')
    for era,row in(('ord',0),('mag',1)):
        for i in range(10): o=bpy.data.objects.new('f',cached_fig(i,era)); O.objects.link(o); o.location=((i-4.5)*.72,row*1.3,row*.0); o.rotation_euler=(0,0,(-.3 if i%2 else .35))
    fl=MB(1); fl.bb(-8,8,-6,8,-.3,0,'paving'); fl.obj('fl',O,'ord'); studio(sc,(0,-7.5,3.4),(0,.45,.95),50,'tests/figs.png',(1100,560),32,size=8,strength=1.5)
