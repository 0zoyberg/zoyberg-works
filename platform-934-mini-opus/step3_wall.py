"""Step 3a: brick walls. Every brick is a separate chamfered block in Flemish bond; the pier at Y=0 is solid brick all the way through."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
CH,U=.1,.375                      # course height, bond unit (stretcher + header)
SL,HL,JT=.24,.105,.015
SPR,RA,RV=3.0,1.5,.22             # opening spring line, radius, voussoir ring
def bond(y0,y1,z0,z1,opens,rng,full=False,hero=False,shift=0.):
    """returns brick centres/half sizes. x runs -0.6..0.6 in 5 layers of 0.24"""
    C=[];H=[]
    for c in range(int(round((z1-z0)/CH))):
        zl=z0+c*CH; zh=min(zl+CH,z1); gl=int(round(zl/CH)); off=(U/2 if gl%2 else 0)+shift
        for ly in range(5):
            x=-.6+.12+ly*.24; o=off+(U/2 if ly%2 else 0); outer=ly in(0,4); sgn=-1 if ly==0 else 1
            k0=int(math.floor((y0-o)/U))-1; k1=int(math.ceil((y1-o)/U))+1
            for k in range(k0,k1):
                for yb,ln,hd in ((o+k*U+JT/2,SL,0),(o+k*U+SL+JT*1.5,HL,1)):
                    a,b=yb,yb+ln
                    if full or True:
                        if b<=y0+.02 or a>=y1-.02: continue
                        a,b=max(a,y0+.004),min(b,y1-.004)
                    near=full; cut=False
                    for yc in opens:
                        if zl>=4.5+RV: break
                        if zh<=SPR+1e-6: r=RA
                        else:
                            d=max(zl-SPR,0); R=RA+RV+.008
                            r=math.sqrt(max(R*R-d*d,0)) if d<R else 0
                            if zl<SPR: r=RA
                        lo,hi=yc-r,yc+r
                        if r>0 and b>lo and a<hi:
                            if (a+b)/2<yc: b=min(b,lo-.003)
                            else: a=max(a,hi+.003)
                        if r>0 and min(abs(b-lo),abs(a-hi))<.3: near=True
                    if b-a<.03: continue
                    if not(outer or near): continue
                    zc,zhh=(zl+zh)/2,(zh-zl)/2-JT*.42
                    if hd: C.append((x,(a+b)/2,zc));H.append((.1125,(b-a)/2,zhh))
                    else:
                        for q in(-1,1):
                            if not near and q!=sgn: continue
                            C.append((x+q*.06,(a+b)/2,zc));H.append((.0525,(b-a)/2,zhh))
    return np.array(C),np.array(H)
UP=2.52/6.33; HP=.33*UP; SP=UP-HP; QC=(2.76-6*UP-SP)/2
def pier(yc,z0,z1,solid=False,lim=(-99,99)):
    """3 cm pier: corner bricks alternate stretcher/header, queen closers, joints offset by a quarter brick"""
    C=[];H=[]
    def cell(xa,xb,ya,yb,zc,zh): 
        if lim[0]<=yc+(ya+yb)/2<=lim[1]: C.append(((xa+xb)/2,yc+(ya+yb)/2,zc));H.append(((xb-xa)/2-JT/2,(yb-ya)/2-JT/2,zh))
    for c in range(int(round((z1-z0)/CH))):
        zc=z0+(c+.5)*CH; zh=CH/2-JT*.42; odd=int(round((zc-CH/2)/CH))%2
        for s in(-1,1):
            Y=lambda a,b:tuple(sorted((s*(1.5-a),s*(1.5-b))))
            if odd:
                for i in range(5): cell(-.6+.24*i,-.36+.24*i,*Y(0,.12),zc,zh)
            else:
                for x in(-.6,.48): cell(x,x+.12,*Y(0,.24),zc,zh)
                for i in range(4):
                    for r in((0,.12),(.12,.24)) if solid else ((0,.12),): cell(-.48+.24*i,-.24+.24*i,*Y(*r),zc,zh)
        if odd: J=[('C',QC),('S',SP)]+[('H',HP),('S',SP)]*6+[('C',QC)]; y=-1.38
        else: J=[('H',HP)]+[('S',SP),('H',HP)]*6; y=-1.26
        for k,w in J:
            for l in range(5) if solid else (0,4):
                xa=-.6+.24*l
                if k!='S': cell(xa,xa+.24,y,y+w,zc,zh)
                else:
                    for q in(0,1):
                        if solid or q==(0 if l==0 else 1): cell(xa+.12*q,xa+.12*q+.12,y,y+w,zc,zh)
            y+=w
    return np.array(C).reshape(-1,3),np.array(H).reshape(-1,3)
def across(odd): 
    """one course seen end-on across the 1.2 cm wall: 5 stretchers, or half + 4 + half"""
    return [(-.6+.24*i,-.36+.24*i) for i in range(5)] if odd else [(-.6,-.48)]+[(-.48+.24*i,-.24+.24*i) for i in range(4)]+[(.48,.6)]
def voussoirs(yc,rng):
    C=[];H=[];R=[];N=46
    for i in range(N):
        a=math.pi*(i+.5)/N; r=RA+RV/2
        for xa,xb in across(i%2):
            C.append(((xa+xb)/2,yc+r*math.cos(a),SPR+r*math.sin(a)));H.append(((xb-xa)/2-JT/2,RV/2-.004,math.pi*RA/N/2-.006));R.append(np.array(Matrix.Rotation(a,3,'X')))
    return C,H,R
def tilt(n,rng,s):
    e=rng.normal(0,s,(n,3)); R=np.tile(np.eye(3),(n,1,1)); R[:,0,1]=-e[:,2];R[:,1,0]=e[:,2];R[:,0,2]=e[:,1];R[:,2,0]=-e[:,1];R[:,1,2]=-e[:,0];R[:,2,1]=e[:,0]; return R
def core(mb,y0,y1,z0,z1,opens,ins=.017):
    """mortar body, set back behind the brick faces"""
    pts=[(y0,z0)]
    for yc in sorted(opens):
        r=RA+ins
        if yc-r>y0+.01: pts+=[(yc-r,z0)]
        else: pts=[]
        arc=[(yc-r*math.cos(t),SPR+r*math.sin(t)) for t in np.linspace(0,math.pi,33)]
        if yc-r<=y0+.01: arc=[p for p in arc if p[0]>=yc]; pts=[(y0,arc[0][1])]
        if yc+r>=y1-.01: arc=[p for p in arc if p[0]<=yc]; arc.append((y1,arc[-1][1])) if arc[-1][0]<y1-1e-6 else None
        pts+=arc
        if yc+r<y1-.01: pts+=[(yc+r,z0)]
    if not opens or max(opens)+RA+ins<y1-.01: pts.append((y1,z0))
    pts+=[(y1,z1),(y0,z1)]; q=[pts[0]]
    for p in pts[1:]:
        if math.dist(p,q[-1])>1e-4: q.append(p)
    mb.plate(q,(-.6+ins,0,0),(0,1,0),(0,0,1),1.2-2*ins,'mortar',.002)
def place(mb,C,H,rng,mat='brick',R=None,big=1.):
    n=len(C); C=np.array(C,float);H=np.array(H,float)
    C=C+np.stack([rng.normal(0,.0055*big,n),rng.normal(0,.003,n),rng.normal(0,.0025,n)],1); H=H*(1+rng.normal(0,.018,(n,3)))
    T=tilt(n,rng,.012*big); T=T if R is None else np.einsum('nij,njk->nik',np.array(R),T)
    mb.bricks(C,H,mat,.011,T,.0016)
def trim(mb,y0,y1,rng,piers):
    """stone: string course, impost blocks; both faces"""
    for s in(-1,1):
        y=y0
        while y<y1-.05:
            l=min(rng.uniform(1.3,1.7),y1-y); l=l if y1-y-l>.4 else y1-y
            mb.box((s*.635,y+l/2,4.98),(.05,l/2-.008,.075),'stone',.016,jit=.002); mb.box((s*.62,y+l/2,8.62),(.04,l/2-.008,.05),'stone',.014,jit=.002); y+=l
        for p in piers: mb.box((s*.615,p,SPR+.0),(.035,1.53,.07),'stone',.014,jit=.002)
def bay(seed,opens=(-3,3),y0=-3,y1=3,z0=-1.,z1=L.WALL_TOP,piers=(0,)):
    rng=np.random.default_rng(seed); mb=MB(seed); C,H=bond(y0,y1,SPR,z1,opens,rng); place(mb,C,H,rng)
    for p in piers: C,H=pier(p,z0,SPR,False,(y0,y1)); place(mb,C,H,rng)
    if y0<-39: C,H=bond(y0,-37.5,z0,SPR,(),rng); place(mb,C,H,rng)
    for yc in opens:
        c,h,r=voussoirs(yc,rng); k=[i for i,q in enumerate(c) if y0-.001<=q[1]<=y1+.001]; place(mb,[c[i] for i in k],[h[i] for i in k],rng,R=[r[i] for i in k])
    core(mb,y0,y1,z0,z1,opens); trim(mb,y0,y1,rng,piers); return mb
# ---- the hero pier: solid, no core, each brick carries its own mortar, so nothing is hollow when the wall parts
def fine_brick(h,rng,seg=(4,8,4)):
    """subdivided block with rounded, chipped, hand-cut edges"""
    nx,ny,nz=seg; ids={};V=[];F=[]
    def vid(i,j,k):
        if (i,j,k) not in ids: ids[i,j,k]=len(V); V.append((2*i/nx-1,2*j/ny-1,2*k/nz-1))
        return ids[i,j,k]
    for a,(n1,n2,n3) in enumerate(((ny,nz,nx),(nz,nx,ny),(nx,ny,nz))):
        for e in(0,n3):
            for i in range(n1):
                for j in range(n2):
                    q=[]
                    for di,dj in((0,0),(1,0),(1,1),(0,1)):
                        t=[0,0,0]; t[a]=e; t[(a+1)%3]=i+di; t[(a+2)%3]=j+dj; q.append(vid(*t))
                    F.append(tuple(q if e else q[::-1]))
    return np.array(V,float),F
def path_dist(C):
    P=np.array([L.cam_at(f)['location'] for f in range(144,162)]); P=np.concatenate([P[:-1]+(P[1:]-P[:-1])*t for t in np.linspace(0,1,9)]); return np.sqrt(((C[:,None]-P[None])**2).sum(2)).min(1)
def hero(seed=11,loose=None):
    """loose: a list that receives every brick near the camera path as its own block, so step 8 can part them"""
    rng=np.random.default_rng(seed); mb=MB(seed); fV,fF=fine_brick(None,rng)
    C,H=pier(0,-1.,SPR,True)          # the pier: all five layers
    C2,H2=bond(-3,3,SPR,L.WALL_TOP,(-3,3),rng); place(mb,C2,H2,rng)
    n=len(C); C=C+np.stack([np.clip(rng.normal(0,.0045,n),-.007,.009),rng.normal(0,.003,n),rng.normal(0,.0025,n)],1)
    near=(np.abs(C[:,2]-1.45)<1.75); far=~near
    place(mb,C[far],H[far],rng)
    # push the fine lattice to rounded edges
    g=np.sign(fV)*(np.abs(fV)**.62)
    T=tilt(n,rng,.014); info=[]; sel=np.zeros(n,bool)
    if loose is not None: sel=near&(path_dist(C)<1.22)
    for i in np.where(near)[0]:
        h=H[i]*(1+rng.normal(0,.02,3)); p=g*h; b=.013; q=np.sign(p)*np.maximum(np.abs(p)-(h-b),0); l=np.linalg.norm(q,axis=1); k=l>b
        p[k]-= (q[k]/l[k][:,None])*(l[k]-b)[:,None]
        nrm=np.where(np.abs(np.abs(g)-1)<1e-6,np.sign(g),0); nrm/=np.linalg.norm(nrm,axis=1)[:,None]
        w=p+C[i]; p=p+nrm*((fbm(w*9+i*3.1,3)*.0052)+(fbm(w*28,2)*.0022))[:,None]
        if rng.random()<.42:                                                  # a chipped corner
            s=np.array([rng.choice((-1,1)) for _ in range(3)]); c=s*h; d=np.linalg.norm((p-c)*np.array((1,.7,1)),axis=1); rr=rng.uniform(.03,.07); m=d<rr; p[m]-=(s*.6)*((rr-d[m])*.75)[:,None]
        if sel[i]: loose.append((C[i],p@T[i].T,mb.rng.random(),H[i]+np.array((JT*.75,)*3)))
        else: mb.add(p@T[i].T+C[i],fF,'brickhero')
        info.append((*C[i],*H[i]))
    # mortar jackets: one recessed block per cell so the pier is solid between the bricks
    mz=near&~sel; J=H+np.array((JT*.75,JT*.75,JT*.75)); lim=np.array((.6-.027,1.5-.024,99))
    lo=np.maximum(C-J,-lim); hi=np.minimum(C+J,lim); cc=(lo+hi)/2;hh=(hi-lo)/2
    mb.bricks(cc[mz],hh[mz],'mortar',.004,None,.0012)
    core(mb,-1.5,1.5,-1.,-.3,()); core(mb,-3,3,SPR+.2,L.WALL_TOP,(-3,3)) if False else None
    q=[(-1.483,3.2)]; r=RA+.017
    q=[(-1.5+.017,SPR-.001)]+[(-3+r*math.cos(t),SPR+r*math.sin(t)) for t in np.linspace(.02,math.pi/2,18)]+[(-3,L.WALL_TOP),(3,L.WALL_TOP)]+[(3-r*math.sin(t),SPR+r*math.cos(t)) for t in np.linspace(0,math.pi/2-.02,18)]+[(1.5-.017,SPR-.001)]
    mb.plate(q[::-1],(-.583,0,0),(0,1,0),(0,0,1),1.166,'mortar',.002)
    for yc in(-3,3):
        c,h,rr=voussoirs(yc,rng); k=[i for i,p in enumerate(c) if -3<=p[1]<=3]; place(mb,[c[i] for i in k],[h[i] for i in k],rng,R=[rr[i] for i in k])
    trim(mb,-3,3,rng,(0,)); np.save(os.path.join(HERE,'build/hero_bricks.npy'),np.array(info)); return mb
def loose_file(): return os.path.join(HERE,'build/cache/loose_'+hashlib.md5(open(__file__).read().encode()).hexdigest()[:10]+'.npz')
def hero_rest():
    q=[]; m=hero(loose=q); _,F=fine_brick(None,np.random.default_rng(0)); np.savez(loose_file(),c=np.array([a[0] for a in q]),v=np.array([a[1] for a in q]),r=np.array([a[2] for a in q]),j=np.array([a[3] for a in q]),f=np.array([tuple(t) for t in F])); return m
def corbel(mb,x,s,y):
    for dz,w,d in((.0,.32,.55),(.18,.28,.42),(.36,.23,.28)): mb.box((x+s*d/2,y,L.SPRING-.09-dz),(d/2,w,.085),'stone',.018,jit=.002)
    mb.box((x+s*.08,y,L.SPRING-.66),(.08,.17,.12),'stone',.03)
def infill(mb,mats=True):
    """timber window and door that closes an arch in the outer walls (local: opening centred on y=3)"""
    yc=3.; x=-.12
    pts=[(yc-1.49,-1.),(yc+1.49,-1.)]+[(yc+1.49*math.cos(t),SPR+1.49*math.sin(t)) for t in np.linspace(0,math.pi,25)]
    mb.plate(pts,(x-.1,0,0),(0,1,0),(0,0,1),.08,'darkglass',.004)
    fr=[(x,yc+1.42*math.cos(t),SPR+1.42*math.sin(t)) for t in np.linspace(0,math.pi,25)]; sq=[(-.06,-.05),(.06,-.05),(.06,.05),(-.06,.05)]
    mb.tube([(x,yc+1.42,-1)]+fr+[(x,yc-1.42,-1)],.05,'door',sec=sq,up=(1,0,0))
    for z in(1.9,SPR): mb.bb(x-.05,x+.06,yc-1.4,yc+1.4,z-.05,z+.05,'door')
    for y in(-.72,0,.72): mb.bb(x-.05,x+.05,yc+y-.035,yc+y+.035,-1,SPR+math.sqrt(1.42**2-y*y),'door')
    for i in range(4): mb.bb(x-.05,x+.04,yc-1.36+i*.7,yc-1.36+i*.7+.62,-1.,.85,'door')
    for z in(1.35,2.45): mb.bb(x-.03,x+.03,yc-1.4,yc+1.4,z-.015,z+.015,'door',.005)
def build(ORD,MAG):
    pc=lambda n,f:cached(n,f,__file__)
    def one(f):
        def g(): m=MB(5); f(m); return m
        return g
    V=[pc(f'bay{s}',lambda s=s:bay(s)) for s in(21,22,23,24)]; HM=pc('heropier',hero_rest); INF=pc('infill',one(infill)); CB=pc('corbel',one(lambda m:corbel(m,0,1,0)))
    fr=pc('wall_front',lambda:bay(31,(-33,),-39.885,-33,piers=(-36,))); bk=pc('wall_back',lambda:bay(32,(57,),57,60,piers=(60,)))
    n=0
    def put(me,name,loc=(0,0,0),rz=0,sc=(1,1,1)):
        o=bpy.data.objects.new(name,me); ORD.objects.link(o); o.location=loc;o.rotation_euler=(0,0,rz);o.scale=sc; both(o,ORD,MAG); return o
    rng=np.random.default_rng(2)
    for wx in(0,-32,32):
        for k in range(-5,10):
            y=6*k
            if wx==0 and k==0: put(HM,'hero_pier'); continue
            put(V[int(rng.integers(4))],f'bay_{wx}_{y}',(wx,y,0),math.pi if rng.random()<.5 else 0)
        put(fr,f'front_{wx}',(wx,0,0)); put(bk,f'back_{wx}',(wx,0,0))
        if wx:
            for yc in L.OPENINGS: put(INF,f'infill_{wx}_{yc}',(wx,yc-3,0) if wx<0 else (wx,yc+3,0),0 if wx<0 else math.pi)
    # quoins closing the cut front ends, gutters on top
    def quoins():
     q=MB(43)
     for wx in(0,-32,32):
        r=np.random.default_rng(43+wx); e=np.cumsum(np.r_[0,[.085,.17,.17,.18,.17,.17,.17,.085]]); e=e/e[-1]*1.186-.593          # cut end of the plywood core: seven plies, glue between them
        for i in range(8): q.bb(wx+e[i]+.004,wx+e[i+1]-.004,-39.995+r.normal(0,.003),-39.87,-1,L.WALL_TOP,'plyA' if i%2==0 else 'plyB',.004)
        q.bb(wx-.590,wx+.590,-39.982,-39.875,-1,L.WALL_TOP,'glue',.002)
        for y in np.arange(-40,60,4.): q.bb(wx-.62,wx+.62,y+.01,y+3.99,L.WALL_TOP,L.WALL_TOP+.05,'lead',.015)
     return q
    Q=pc('quoins',quoins); put(Q,'quoins')
    for y in L.RIBS:
        for x,s in((.6,1),(-.6,-1),(31.4,-1),(-31.4,1)): put(CB,f'corbel_{x}_{y}',(x,y,0),0 if s>0 else math.pi)
    # end wall across +Y
    def endw():
     e=MB(51); r=np.random.default_rng(51); C,H=bond(-32.6,32.6,-1,6.,(),r); C,H=C[C[:,0]>0],H[C[:,0]>0]; place(e,C,H,r); core(e,-32.6,32.6,-1,6,())
     for i in range(22): e.bb(-.70,.70,-32.6+i*2.964,-32.6+i*2.964+2.95,5.86,6.0,'stone',.016)
     return e
    E=pc('endwall',endw); o=put(E,'endwall',(0,60.4,0),-math.pi/2,(.667,1,1))
if __name__=='__main__':
    reset(); sc=bpy.context.scene; O=coll('ORD');M=coll('MAG'); build(O,M); M.hide_render=True
    fl=MB(1); fl.bb(-20,20,-60,80,-1.2,-1.,'coping'); fl.bb(.6,9,-40,60,-1,0,'paving'); fl.bb(-9,-.6,-40,60,-1,0,'paving'); fl.obj('fl',O,'ord')
    print('TRIS',sum(len(o.data.loops)-2*len(o.data.polygons) for o in O.objects if o.type=='MESH')//1000,'k')
    studio(sc,(-6,-13,2.2),(-.6,-1,2.8),50,'tests/wall_a.png',center=(-3,-2,3),size=12)
    co=sc.camera; aim(co,(-2.4,-1.9,1.55),(-.6,-.1,1.5)); co.data.dof.use_dof=False; sc.render.filepath=os.path.join(HERE,'tests/wall_b.png'); bpy.ops.render.render(write_still=True)
