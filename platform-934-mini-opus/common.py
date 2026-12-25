"""Shared helpers: mesh builder, numpy noise, materials with one common wear/dust group, render set-up."""
import bpy, math, os, sys
import numpy as np
from mathutils import Matrix, Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layout as L
HERE = L.HERE
TAU = math.tau

# ---------------------------------------------------------------- noise
_P = np.random.default_rng(7).permutation(256); _P = np.concatenate([_P,_P,_P])
_G = np.random.default_rng(8).normal(size=(256,3)); _G /= np.linalg.norm(_G,axis=1)[:,None]
def perlin(p):
    p=np.asarray(p,float); i=np.floor(p).astype(int); f=p-i; i&=255
    u=f*f*f*(f*(f*6-15)+10); out=0
    for dx in(0,1):
        for dy in(0,1):
            for dz in(0,1):
                h=_P[_P[_P[(i[:,0]+dx)&255]+((i[:,1]+dy)&255)]+((i[:,2]+dz)&255)]
                g=(_G[h]*(f-np.array([dx,dy,dz]))).sum(1)
                w=(u[:,0] if dx else 1-u[:,0])*(u[:,1] if dy else 1-u[:,1])*(u[:,2] if dz else 1-u[:,2]); out=out+w*g
    return out*1.6
def fbm(p,oct=4,gain=.5):
    p=np.asarray(p,float); a=1;s=0
    for k in range(oct): s=s+a*perlin(p*2**k+k*17.3); a*=gain
    return s

# ---------------------------------------------------------------- mesh builder
def rot(axis,a): return np.array(Matrix.Rotation(a,3,axis))
def basis(d,up=(0,0,1)):
    d=np.array(d,float); d/=np.linalg.norm(d); u=np.array(up,float)
    if abs(d@u)>.95: u=np.array((1.,0,0))
    x=np.cross(u,d); x/=np.linalg.norm(x); y=np.cross(d,x); return x,y,d
class MB:
    """Accumulates vertices, polygons, a material index and a per-part random value."""
    def __init__(s,seed=1): s.V=[];s.n=0;s.F=[];s.M=[];s.R=[];s.C=[];s.rng=np.random.default_rng(seed);s.mats=[]
    def m(s,name):
        if name not in s.mats: s.mats.append(name)
        return s.mats.index(name)
    def add(s,v,f,mat,rnd=None):
        v=np.asarray(v,float).reshape(-1,3); k=s.n; s.V.append(v); s.n+=len(v); mi=s.m(mat)
        r=s.rng.random() if rnd is None else rnd
        for q in f: s.F.append(tuple(k+i for i in q))
        s.M+= [mi]*len(f); s.R+=[r]*len(f)
    # chamfered box; c centre, h half size, R rotation matrix
    def box(s,c,h,mat,b=.01,R=None,rnd=None,jit=0):
        h=np.array(h,float); b=min(b,*(h*.45)); v=[]
        for sx in(-1,1):
            for sy in(-1,1):
                for sz in(-1,1):
                    S=np.array((sx,sy,sz))
                    for a in range(3):
                        q=S*(h-b); q[a]=S[a]*h[a]; v.append(q)
        v=np.array(v)
        if jit: v=v+s.rng.normal(0,jit,v.shape)
        if R is not None: v=v@np.asarray(R).T
        s.add(v+np.array(c,float),BOXF,mat,rnd)
    def bb(s,x0,x1,y0,y1,z0,z1,mat,b=.01,**k): s.box(((x0+x1)/2,(y0+y1)/2,(z0+z1)/2),((x1-x0)/2,(y1-y0)/2,(z1-z0)/2),mat,b,**k)
    # surface of revolution: prof [(r, t)] along axis d from p
    def lathe(s,p,d,prof,mat,n=24,rnd=None,a0=0,sq=1.0):
        X,Y,D=basis(d); p=np.array(p,float); v=[];f=[]
        a=a0+np.arange(n)/n*TAU; ca,sa=np.cos(a),np.sin(a)*sq
        for r,t in prof: v.append(p+D*t+r*(ca[:,None]*X+sa[:,None]*Y))
        m=len(prof)
        for i in range(m-1):
            for j in range(n):
                k=(j+1)%n; f.append((i*n+j,i*n+k,(i+1)*n+k,(i+1)*n+j))
        if prof[0][0]>1e-6: f.append(tuple(range(n-1,-1,-1)))
        if prof[-1][0]>1e-6: f.append(tuple((m-1)*n+j for j in range(n)))
        s.add(np.concatenate(v),f,mat,rnd)
    def cyl(s,p,q,r,mat,n=16,b=None,r2=None,rnd=None):
        p=np.array(p,float);q=np.array(q,float);l=np.linalg.norm(q-p); r2=r if r2 is None else r2
        b=min(.012,r*.3,l*.3) if b is None else b
        s.lathe(p,q-p,[(r-b,0),(r,b),(r2,l-b),(r2-b,l)] if b>0 else [(r,0),(r2,l)],mat,n,rnd)
    def ball(s,c,r,mat,n=12,m=7,sz=(1,1,1),d=(0,0,1),rnd=None):
        X,Y,D=basis(d); c=np.array(c,float); prof=[(max(r*math.sin(math.pi*i/(m-1)),1e-5),-r*math.cos(math.pi*i/(m-1))) for i in range(m)]
        k=len(s.V); s.lathe((0,0,0),d,prof,mat,n,rnd); s.V[k]=s.V[k]*np.array(sz)+c
    def dome(s,p,d,r,mat,n=6,flat=.6,rnd=.5):
        s.lathe(p,d,[(r,-r*.1),(r*.8,r*flat*.6),(r*.35,r*flat)],mat,n,rnd)
    # tube along points
    def tube(s,pts,r,mat,n=8,closed=False,sec=None,up=(0,0,1),rnd=None):
        P=np.array(pts,float); N=len(P); T=np.gradient(P,axis=0) if not closed else np.roll(P,-1,0)-np.roll(P,1,0)
        T/=np.linalg.norm(T,axis=1)[:,None]; v=[]
        if sec is None: a=np.arange(n)/n*TAU; sec=np.stack([np.cos(a)*r,np.sin(a)*r],1)
        sec=np.asarray(sec,float); n=len(sec); x,y,_=basis(T[0],up); 
        for i in range(N):
            x=x-T[i]*(x@T[i]); x/=np.linalg.norm(x); y=np.cross(T[i],x)
            v.append(P[i]+sec[:,:1]*x+sec[:,1:]*y)
        f=[]
        for i in range(N if closed else N-1):
            k=(i+1)%N
            for j in range(n): l=(j+1)%n; f.append((i*n+j,i*n+l,k*n+l,k*n+j))
        if not closed: f+= [tuple(range(n-1,-1,-1)),tuple((N-1)*n+j for j in range(n))]
        s.add(np.concatenate(v),f,mat,rnd)
    # chamfered extrusion of a 2D polygon. axes: u,v unit vectors, w = thickness direction
    def plate(s,poly,o,u,v,t,mat,b=.01,rnd=None):
        q=np.array(poly,float); A=np.sum(q[:,0]*np.roll(q[:,1],-1)-np.roll(q[:,0],-1)*q[:,1])
        if A<0: q=q[::-1]
        u=np.array(u,float);v=np.array(v,float);w=np.cross(u,v);o=np.array(o,float)
        e=np.roll(q,-1,0)-q; e/=np.maximum(np.linalg.norm(e,axis=1),1e-9)[:,None]; nr=np.stack([-e[:,1],e[:,0]],1)
        pn=np.roll(nr,1,0); mi=nr+pn; mi/=np.maximum((mi*nr).sum(1),.35)[:,None]; ins=q+mi*b
        n=len(q); rings=[(ins,0),(q,b),(q,t-b),(ins,t)]
        V=np.concatenate([o+r[:,:1]*u+r[:,1:]*v+w*h for r,h in rings]); f=[tuple(range(n-1,-1,-1)),tuple(3*n+j for j in range(n))]
        for i in range(3):
            for j in range(n): k=(j+1)%n; f.append((i*n+j,i*n+k,(i+1)*n+k,(i+1)*n+j))
        s.add(V,f,mat,rnd)
    def bricks(s,C,H,mat,b=.012,R=None,jit=0,rnd=None):
        """many chamfered boxes at once. C,H (n,3); R optional (n,3,3)"""
        C=np.asarray(C,float);H=np.asarray(H,float);n=len(C)
        if n==0: return
        S=np.array([(x,y,z) for x in(-1,1) for y in(-1,1) for z in(-1,1)],float); v=np.zeros((n,24,3)); bb=np.minimum(b,H.min(1)*.4)[:,None]
        for i in range(8):
            for a in range(3):
                q=S[i]*(H-bb); q[:,a]=S[i][a]*H[:,a]; v[:,i*3+a]=q
        if jit: v+=s.rng.normal(0,jit,v.shape)
        if R is not None: v=np.einsum('nij,nkj->nki',R,v)
        v+=C[:,None]; k=s.n; s.V.append(v.reshape(-1,3)); s.n+=24*n; mi=s.m(mat); rn=s.rng.random(n) if rnd is None else rnd
        for i in range(n):
            o=k+24*i; s.F+=[tuple(o+j for j in q) for q in BOXF]
        s.M+=[mi]*(len(BOXF)*n); s.R+=list(np.repeat(rn,len(BOXF)))
    def merge(s,o,M=None):
        """copy another builder in, with an optional 4x4 matrix"""
        k=s.n; V=np.concatenate(o.V)
        if M is not None: M=np.array(M); V=V@M[:3,:3].T+M[:3,3]
        s.V.append(V); s.n+=len(V); s.F+=[tuple(k+i for i in f) for f in o.F]; mp=[s.m(x) for x in o.mats]
        s.M+=[mp[i] for i in o.M]; s.R+=o.R
    def mesh(s,name,angle=38):
        me=bpy.data.meshes.new(name); V=np.concatenate(s.V)
        ls=np.array([len(f) for f in s.F]); idx=np.fromiter((i for f in s.F for i in f),np.int32,int(ls.sum()))
        me.vertices.add(len(V)); me.vertices.foreach_set('co',V.astype(np.float32).ravel())
        me.loops.add(len(idx)); me.loops.foreach_set('vertex_index',idx)
        st=np.concatenate([[0],np.cumsum(ls)[:-1]]).astype(np.int32)
        me.polygons.add(len(ls)); me.polygons.foreach_set('loop_start',st)
        me.polygons.foreach_set('material_index',np.array(s.M,np.int32))
        a=me.attributes.new('rnd','FLOAT','FACE'); a.data.foreach_set('value',np.array(s.R,np.float32))
        me.update(calc_edges=True); me.validate()
        me.polygons.foreach_set('use_smooth',np.ones(len(me.polygons),bool)); me.set_sharp_from_angle(angle=math.radians(angle))
        return me
    def obj(s,name,col,world='',angle=38):
        me=s.mesh(name,angle)
        for m in s.mats: me.materials.append(mat(m+world_suffix(m,world)))
        o=bpy.data.objects.new(name,me); col.objects.link(o); return o
def _boxf():
    id=lambda x,y,z,a:((x*4+y*2+z)*3+a); f=[]
    f+= [(id(0,0,0,0),id(0,0,1,0),id(0,1,1,0),id(0,1,0,0)),(id(1,0,0,0),id(1,1,0,0),id(1,1,1,0),id(1,0,1,0)),
         (id(0,0,0,1),id(1,0,0,1),id(1,0,1,1),id(0,0,1,1)),(id(0,1,0,1),id(0,1,1,1),id(1,1,1,1),id(1,1,0,1)),
         (id(0,0,0,2),id(0,1,0,2),id(1,1,0,2),id(1,0,0,2)),(id(0,0,1,2),id(1,0,1,2),id(1,1,1,2),id(0,1,1,2))]
    for z in(0,1):
        for y in(0,1): q=(id(0,y,z,1),id(1,y,z,1),id(1,y,z,2),id(0,y,z,2)); f.append(q if (y==1)==(z==1) and False or (y^z) else q[::-1])
        for x in(0,1): q=(id(x,0,z,0),id(x,1,z,0),id(x,1,z,2),id(x,0,z,2)); f.append(q if not (x^z) else q[::-1])
    for x in(0,1):
        for y in(0,1): q=(id(x,y,0,0),id(x,y,1,0),id(x,y,1,1),id(x,y,0,1)); f.append(q if not (x^y) else q[::-1])
    for x in(0,1):
        for y in(0,1):
            for z in(0,1): q=(id(x,y,z,0),id(x,y,z,1),id(x,y,z,2)); f.append(q if not (x^y^z) else q[::-1])
    # make every face point outwards
    P=np.zeros((24,3))
    for x in(0,1):
        for y in(0,1):
            for z in(0,1):
                S=np.array((x,y,z))*2-1
                for a in range(3): v=S*.8; v[a]=S[a]; P[id(x,y,z,a)]=v
    out=[]
    for q in f:
        p=P[list(q)]; n=np.cross(p[1]-p[0],p[2]-p[0]); out.append(q if n@p.mean(0)>0 else q[::-1])
    return out
BOXF=_boxf()

# ---------------------------------------------------------------- collections
def coll(name,parent=None):
    c=bpy.data.collections.get(name)
    if not c: c=bpy.data.collections.new(name); (parent or bpy.context.scene.collection).children.link(c)
    return c
WORLD_MATS={'brick','brickhero','mortar','stone','iron','board','felt','glass','paving','coping','lead','ballast','sleeper','timber','door','line','edge','base'}
def world_suffix(m,w): return ('_'+w) if (w and m in WORLD_MATS) else ''
def world_mesh(me,w):
    """one shared mesh copy per world. Materials sit on the mesh, not on the object: object-level slots make Cycles store every copy in full"""
    n=f'{me.name}|{w}'; q=bpy.data.meshes.get(n)
    if q: return q
    q=me.copy(); q.name=n
    for i,m in enumerate(me.materials): q.materials[i]=mat(m.name+world_suffix(m.name,w))
    return q
def both(o,ORD,MAG):
    """the same part in both worlds, only the materials differ"""
    me=o.data; q=o.copy(); MAG.objects.link(q); o.data=world_mesh(me,'ord'); q.data=world_mesh(me,'mag'); return o
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
from materials import mat
# ---------------------------------------------------------------- render set-up shared by all steps
def gpu(sc,samples=64,res=(1440,1620),noise=.01):
    p=bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type='METAL'; p.get_devices()
    for d in p.devices: d.use=d.type=='METAL'
    sc.render.engine='CYCLES'; c=sc.cycles; c.device='GPU'; c.samples=samples; c.use_adaptive_sampling=True; c.adaptive_threshold=noise
    c.use_denoising=True; c.denoiser='OPENIMAGEDENOISE'; c.denoising_input_passes='RGB_ALBEDO_NORMAL'; c.denoising_prefilter='ACCURATE'; c.use_light_tree=True
    c.max_bounces=8;c.diffuse_bounces=3;c.glossy_bounces=4;c.transmission_bounces=4;c.transparent_max_bounces=24;c.volume_bounces=2;c.caustics_reflective=False;c.caustics_refractive=False;c.sample_clamp_indirect=6.
    sc.render.use_persistent_data=True; sc.render.resolution_x,sc.render.resolution_y=res; sc.render.resolution_percentage=100
    sc.view_settings.view_transform='AgX'; sc.view_settings.look='None'; sc.render.image_settings.file_format='PNG'; sc.render.image_settings.color_depth='16'
def camera(sc,loc,look,fov=66,f=None,focus=None):
    cd=bpy.data.cameras.new('cam');co=bpy.data.objects.new('cam',cd);sc.collection.objects.link(co);sc.camera=co
    cd.sensor_fit='HORIZONTAL';cd.sensor_width=36;cd.angle=math.radians(fov);cd.clip_start=.02;cd.clip_end=3000
    aim(co,loc,look)
    if f: cd.dof.use_dof=True;cd.dof.aperture_fstop=f;cd.dof.focus_distance=focus or (Vector(look)-Vector(loc)).length
    return co
def aim(co,loc,look): co.location=loc; co.rotation_euler=(Vector(look)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
def area(col,name,loc,look,size,energy,color,sy=None):
    l=bpy.data.lights.new(name,'AREA'); l.energy=energy;l.color=color;l.size=size
    if sy: l.shape='RECTANGLE'; l.size_y=sy
    o=bpy.data.objects.new(name,l);col.objects.link(o);aim(o,loc,look);o.visible_camera=False;return o
def along(o,loc,look):
    """aim an area light but keep its long side (local Y) along the station's Y axis"""
    z=(Vector(loc)-Vector(look)).normalized(); y=(Vector((0,1,0))-z*z.y).normalized(); x=y.cross(z); m=Matrix((x,y,z)).transposed().to_4x4(); m.translation=loc; o.matrix_world=m; return o
def point(col,name,loc,energy,color,r=.1):
    l=bpy.data.lights.new(name,'POINT');l.energy=energy;l.color=color;l.shadow_soft_size=r;o=bpy.data.objects.new(name,l);o.location=loc;col.objects.link(o);return o
def pool(col,name,loc,energy,color,r=.1,cone=104,blend=.85):
    """lantern with an opaque cap: light thrown down in a soft-edged cone"""
    l=bpy.data.lights.new(name,'SPOT');l.energy=energy;l.color=color;l.shadow_soft_size=r;l.spot_size=math.radians(cone);l.spot_blend=blend;o=bpy.data.objects.new(name,l);o.location=loc;col.objects.link(o);return o
def bg(sc,c,s=1):
    w=bpy.data.worlds.new('w');sc.world=w;w.use_nodes=True;b=w.node_tree.nodes['Background'];b.inputs[0].default_value=(*c,1);b.inputs[1].default_value=s
def studio(sc,loc,look,fov,path,res=(900,700),samples=48,f=None,center=None,size=10,strength=1.):
    """neutral test light for looking at one part next to its photo"""
    bg(sc,(.55,.6,.68),.35*strength); c=Vector(center or look); T=coll('TEST')
    area(T,'key',c+Vector((-size*1.2,-size,size*1.6)),c,size*.9,size*size*9*strength,(1,.95,.88)); area(T,'rim',c+Vector((size,size*.6,size)),c,size*.7,size*size*4*strength,(.8,.88,1))
    camera(sc,loc,look,fov,f); gpu(sc,samples,res,.03); sc.render.filepath=os.path.join(HERE,path); bpy.ops.render.render(write_still=True)
# ---------------------------------------------------------------- mesh cache: a part is rebuilt only when its source changes
import hashlib, inspect
def cached(name,fn,src,ang=38):
    """fn() -> MB. Returns a mesh with material slots filled in."""
    mk=inspect.getsource(MB)+open(src).read()+inspect.getsource(perlin); key=hashlib.md5((mk+name+str(ang)).encode()).hexdigest()[:10]
    d=os.path.join(HERE,'build/cache'); os.makedirs(d,exist_ok=True); p=os.path.join(d,f'{name}_{key}.blend')
    if os.path.exists(p):
        with bpy.data.libraries.load(p) as (a,b): b.meshes=list(a.meshes)
        me=b.meshes[0]; mats=me['mats'].split('|')
    else:
        for f in os.listdir(d):
            if f.rsplit('_',1)[0]==name: os.remove(os.path.join(d,f))
        mb=fn(); me=mb.mesh(name,ang); mats=mb.mats; me['mats']='|'.join(mats); bpy.data.libraries.write(p,{me},compress=False)
    for m in mats: me.materials.append(mat(m))
    return me
def text(mb,s,size,o,u,v,mat_,depth=.012,font='GillSans.ttc',align='CENTER',rnd=.5,bold=.0):
    """solid lettering cut from a system font. o centre, u reading direction, v up"""
    c=bpy.data.curves.new('t','FONT'); c.body=s; c.size=size; c.align_x=align; c.align_y='CENTER'; c.extrude=depth/2; c.offset=bold; c.resolution_u=4; c.bevel_depth=min(.004,depth/5); c.bevel_resolution=0
    p='/System/Library/Fonts/Supplemental/'+font
    if os.path.exists(p): c.font=bpy.data.fonts.load(p,check_existing=True)
    ob=bpy.data.objects.new('t',c); bpy.context.scene.collection.objects.link(ob); bpy.context.view_layer.update()
    me=ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); u=np.array(u,float);v=np.array(v,float);w=np.cross(u,v)
    V=np.array([tuple(q.co) for q in me.vertices]); F=[tuple(q.vertices) for q in me.polygons]
    mb.add(np.array(o,float)+V[:,:1]*u+V[:,1:2]*v+(V[:,2:]+depth/2)*w,F,mat_,rnd); bpy.data.objects.remove(ob); bpy.data.curves.remove(c)
def loft(mb,secs,mat_,cap=True,rnd=.5):
    """secs: list of equal-length rings of 3D points"""
    n=len(secs[0]); V=np.concatenate([np.array(s,float) for s in secs]); f=[]
    for i in range(len(secs)-1):
        for j in range(n): k=(j+1)%n; f.append((i*n+j,i*n+k,(i+1)*n+k,(i+1)*n+j))
    if cap: f+=[tuple(range(n-1,-1,-1)),tuple((len(secs)-1)*n+j for j in range(n))]
    p=V[list(f[0])]; ctr=V[:n].mean(0); nn=np.cross(p[1]-p[0],p[2]-p[0])
    if nn@(p.mean(0)-(V[:n].mean(0)+V[n:2*n].mean(0))/2)<0: f=[q[::-1] for q in f]
    mb.add(V,f,mat_,rnd)
def rrect(x0,x1,z0,z1,r,n=5):
    """rounded rectangle, r = one radius or (bl,br,tr,tl)"""
    r=(r,)*4 if isinstance(r,(int,float)) else r; o=[]
    for (cx,cz,a0),q in zip(((x0+r[0],z0+r[0],math.pi),(x1-r[1],z0+r[1],1.5*math.pi),(x1-r[2],z1-r[2],0),(x0+r[3],z1-r[3],.5*math.pi)),r):
        for i in range(n): a=a0+i/(n-1)*math.pi/2; o.append((cx+q*math.cos(a),cz+q*math.sin(a)))
    return o
