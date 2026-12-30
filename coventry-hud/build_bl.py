"""Doors and roof in the solved camera. blender -b -P build_bl.py -- start end step outdir"""
import bpy,sys,math,numpy as np,mathutils,os
a=sys.argv[sys.argv.index('--')+1:];A0,A1,ST,OUT=int(a[0]),int(a[1]),int(a[2]),a[3]
H=os.path.dirname(os.path.abspath(__file__));Z=np.load(H+'/sfm/cam.npz');OS=1.10
bpy.ops.wm.read_factory_settings(use_empty=True);sc=bpy.context.scene;rng=np.random.default_rng(4)
sc.render.engine=[e for e in ('BLENDER_EEVEE','BLENDER_EEVEE_NEXT') if e in {i.identifier for i in sc.render.bl_rna.properties['engine'].enum_items}][0]
sc.eevee.taa_render_samples=24;sc.render.film_transparent=True;sc.render.resolution_x,sc.render.resolution_y=1920,1080
try:sc.eevee.use_raytracing=False;sc.eevee.use_shadows=True
except Exception as e:print(e)
sc.view_settings.view_transform='Standard';sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_mode='RGBA';sc.render.image_settings.compression=30
w=bpy.data.worlds.new('w');sc.world=w;w.use_nodes=True;w.node_tree.nodes['Background'].inputs[0].default_value=(.50,.62,.85,1);w.node_tree.nodes['Background'].inputs[1].default_value=.55
def sun(rot,e,c,ang=.1):
    l=bpy.data.lights.new('s','SUN');l.energy=e;l.color=c;l.angle=ang;o=bpy.data.objects.new('s',l);o.rotation_euler=rot;sc.collection.objects.link(o)
sun((math.radians(62),0,math.radians(-58)),2.4,(1,.86,.68));sun((math.radians(35),0,math.radians(30)),.7,(.75,.85,1),.5)
def mat(n,c,r=.6,m=0,noise=None,em=0,bump=0):
    M=bpy.data.materials.new(n);M.use_nodes=True;N=M.node_tree;b=N.nodes['Principled BSDF'];b.inputs['Base Color'].default_value=(*c,1);b.inputs['Roughness'].default_value=r;b.inputs['Metallic'].default_value=m
    if em:b.inputs['Emission Color'].default_value=(*c,1);b.inputs['Emission Strength'].default_value=em
    if noise:
        tc=N.nodes.new('ShaderNodeTexCoord');mp=N.nodes.new('ShaderNodeMapping');mp.inputs['Scale'].default_value=noise;t=N.nodes.new('ShaderNodeTexNoise');t.inputs['Scale'].default_value=1;t.inputs['Detail'].default_value=8;cr=N.nodes.new('ShaderNodeValToRGB')
        cr.color_ramp.elements[0].position=.32;cr.color_ramp.elements[1].position=.7;cr.color_ramp.elements[0].color=(*[x*.38 for x in c],1);cr.color_ramp.elements[1].color=(*[min(1,x*1.5) for x in c],1)
        N.links.new(tc.outputs['Object'],mp.inputs[0]);N.links.new(mp.outputs[0],t.inputs[0]);N.links.new(t.outputs[0],cr.inputs[0]);out=cr.outputs[0]
        at=N.nodes.new('ShaderNodeAttribute');at.attribute_name='tint';mx=N.nodes.new('ShaderNodeMix');mx.data_type='RGBA';mx.blend_type='MULTIPLY';mx.inputs[0].default_value=1;N.links.new(out,mx.inputs[6]);N.links.new(at.outputs[0],mx.inputs[7]);N.links.new(mx.outputs[2],b.inputs['Base Color'])
        if bump:bp=N.nodes.new('ShaderNodeBump');bp.inputs[0].default_value=bump;bp.inputs[1].default_value=.02;N.links.new(t.outputs[0],bp.inputs['Height']);N.links.new(bp.outputs[0],b.inputs['Normal'])
    return M
OAK=mat('oak',(.30,.135,.05),.55,0,(9,9,.7),0,.6);IRON=mat('iron',(.035,.035,.04),.38,.9);GOLD=mat('gold',(.85,.55,.16),.3,1);SLATE=mat('slate',(.17,.20,.25),.5,.1,(1.6,1.6,1.6),0,.3);BEAM=mat('beam',(.42,.22,.09),.6,0,(3,3,3),0,.3);LEAD=mat('lead',(.30,.32,.35),.4,.6);GLOW=mat('glow',(1,.50,.13),.5,0,None,1.15)
def mesh(n,V,F,m,tint=None,bev=0):
    me=bpy.data.meshes.new(n);me.from_pydata([tuple(map(float,v)) for v in V],[],F);me.materials.append(m)
    at=me.attributes.new('tint','FLOAT_COLOR','POINT');t=np.ones((len(V),4),np.float32)
    if tint is not None:t[:,:3]=np.asarray(tint,np.float32).reshape(-1,1) if np.ndim(tint) else tint
    at.data.foreach_set('color',t.ravel());me.update();o=bpy.data.objects.new(n,me);sc.collection.objects.link(o)
    if bev:b=o.modifiers.new('b','BEVEL');b.width=bev;b.segments=2;b.limit_method='ANGLE'
    return o
BF=[(0,1,2,3),(7,6,5,4),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)]
def prism(n,poly,y0,y1,m,tint=1.,bev=.012): # polygon in XZ, extruded along Y (y0 = front, towards camera)
    k=len(poly);V=[(x,y0,z) for x,z in poly]+[(x,y1,z) for x,z in poly];F=[tuple(range(k)),tuple(range(2*k-1,k-1,-1))]+[(i,i+k,(i+1)%k+k,(i+1)%k) for i in range(k)]
    return mesh(n,V,F,m,tint,bev)
def tube(n,P,r,m,res=3):
    c=bpy.data.curves.new(n,'CURVE');c.dimensions='3D';c.bevel_depth=r;c.bevel_resolution=res;s=c.splines.new('POLY');s.points.add(len(P)-1)
    for q,p in zip(s.points,P):q.co=(*map(float,p),1)
    c.materials.append(m);o=bpy.data.objects.new(n,c);sc.collection.objects.link(o);return o
ez=lambda t,a,b:(lambda u:u*u*(3-2*u))(min(1,max(0,(t-a)/(b-a))))
back=lambda u:1+2.2*(u-1)**3+1.2*(u-1)**2 # small overshoot
anim=[]  # (object, fn(frame)->(offset xyz, visible, scale))
def drop(o,a,b,off):
    off=np.array(off,float)
    def f(n):
        u=min(1,max(0,(n-a)/(b-a)));return off*(1-back(u)) if u>0 else off,u>0
    anim.append((o,f))
# ---------- doors ----------
AX=[-1.2,-1.0,-.6,.1,1.0,1.7,2.4,3.2,4.0,4.6,5.05];AZ=[4.7,5.6,6.9,7.8,8.5,8.75,8.55,8.0,7.1,6.0,4.6];top=lambda x:float(np.interp(x,AX,AZ))
D0=80;XL,XR,XM=-1.2,5.05,1.93;Yd=1.0
def leaf(x0,x1,side):
    n=6;xs=np.linspace(x0,x1,n+1)
    for i in range(n):
        l,r=xs[i]+.02,xs[i+1]-.02;t=np.linspace(l,r,6);poly=[(l,-1.1),(r,-1.1)]+[(x,top(x)-.02) for x in t[::-1]]
        o=prism('plank',poly,Yd,Yd+.14,OAK,rng.uniform(.55,1.3),.03);k=i if side<0 else n-1-i;drop(o,D0+k*6,D0+k*6+22,(0,-.0,-9.5))
    t=np.linspace(x0,x1,12);o=prism('back',[(x0,-1.1),(x1,-1.1)]+[(x,top(x)-.03) for x in t[::-1]],Yd+.15,Yd+.2,IRON,1.,0);drop(o,D0+40,D0+64,(0,0,-9.5))
    for z,hh in ((.08,.30),(4.80,.16)): # carved ledges
        o=prism('ledge',[(x0,z-hh/2),(x1,z-hh/2),(x1,z+hh/2),(x0,z+hh/2)],Yd-.05,Yd+.02,OAK,.75,.025);drop(o,D0+54,D0+70,(side*4.0,0,0))
    for z in (.62,2.5,4.45): # strap hinges
        s=x0 if side<0 else x1;e=x1-.28 if side<0 else x0+.28;d=np.sign(e-s);L=abs(e-s)
        p=[(s,z-.11),(s+d*L*.72,z-.065),(s+d*L*.78,z-.17),(s+d*L*.86,z-.05),(e,z),(s+d*L*.86,z+.05),(s+d*L*.78,z+.17),(s+d*L*.72,z+.065),(s,z+.11)]
        o=prism('strap',p if d>0 else p[::-1],Yd-.045,Yd+.01,IRON,1.,.008);j=(.62,2.5,4.45).index(z);drop(o,D0+58+j*5,D0+72+j*5,(-d*3.4,0,0))
        for q in np.linspace(.08,.66,5):
            bpy.ops.mesh.primitive_uv_sphere_add(segments=12,ring_count=8,radius=.05,location=(s+d*L*q,Yd-.05,z));b=bpy.context.object;b.data.materials.append(GOLD);drop(b,D0+72+j*5+int(q*12),D0+80+j*5+int(q*12),(0,-2.5,0))
    for z in (1.5,3.5):
        for x in (xs[:-1]+xs[1:])/2:
            if z<top(x)-.3:
                bpy.ops.mesh.primitive_uv_sphere_add(segments=10,ring_count=6,radius=.042,location=(x,Yd-.01,z));b=bpy.context.object;b.data.materials.append(IRON);t=D0+78+int(rng.integers(0,14));drop(b,t,t+8,(0,-2,0))
leaf(XL,XM-.02,-1);leaf(XM+.02,XR,1)
o=prism('stile',[(XM-.09,-1.1),(XM+.09,-1.1),(XM+.09,top(XM)-.05),(XM-.09,top(XM)-.05)],Yd-.07,Yd+.02,OAK,.8,.02);drop(o,D0+50,D0+66,(0,0,9))
def lancet(c,w,z0,n=12): # equilateral pointed arch from two circle arcs, with legs
    R=2*w;L=[(c-w,Yd-.03,4.88)]+[(c+w-R*math.cos(t),Yd-.03,z0+R*math.sin(t)) for t in np.linspace(0,math.pi/3,n)];return L+[(2*c-x,y,z) for x,y,z in L[::-1][1:]]
for k,c in enumerate((.42,1.38,2.48,3.44)):
    o=tube('tr',lancet(c,.44,5.25),.045,OAK);drop(o,D0+80+k*3,D0+94+k*3,(0,-3,0));o=tube('tr2',lancet(c,.33,5.25),.022,GOLD);drop(o,D0+84+k*3,D0+98+k*3,(0,-3,0))
    P=[(c+.13*math.cos(t),Yd-.03,5.42+.13*math.sin(t)) for t in np.linspace(0,2*math.pi,25)];o=tube('eye',P,.02,GOLD);drop(o,D0+88+k*3,D0+102+k*3,(0,-3,0))
P=[(XM+.42*math.cos(t),Yd-.05,6.95+.42*math.sin(t)) for t in np.linspace(0,2*math.pi,33)];o=tube('rose',P,.05,GOLD);drop(o,D0+92,D0+106,(0,-3,0))
for q in range(4):
    t=q*math.pi/2+math.pi/4;P=[(XM+.19*math.cos(t)+.17*math.cos(u),Yd-.05,6.95+.19*math.sin(t)+.17*math.sin(u)) for u in np.linspace(0,2*math.pi,21)];o=tube('foil',P,.026,GOLD);drop(o,D0+95+q,D0+108+q,(0,-3,0))
for sx in (-.36,.36):
    P=[(XM+sx+.15*math.sin(t),Yd-.09,1.95+.15*math.cos(t)) for t in np.linspace(0,2*math.pi,25)];o=tube('ring',P,.027,GOLD);drop(o,D0+98,D0+108,(0,-2,0))
    o=prism('plate',[(XM+sx-.07,1.98),(XM+sx+.07,1.98),(XM+sx+.07,2.24),(XM+sx-.07,2.24)],Yd-.06,Yd+.01,IRON);drop(o,D0+96,D0+106,(0,-2,0))
# ---------- roof ----------
B=np.array([.45,10.7]);TP=np.array([5.1,25.3]);SL=np.linalg.norm(TP-B);u=(TP-B)/SL;nn=np.array([-u[1],u[0]]);X0,X1=-16.,20.6;R0=150
S=lambda x,s,h=0:(x,B[0]+u[0]*s+nn[0]*h,B[1]+u[1]*s+nn[1]*h)
def sbox(n,x0,x1,s0,s1,h0,h1,m,t=1.,bev=0):
    V=[S(x0,s0,h1),S(x1,s0,h1),S(x1,s1,h1),S(x0,s1,h1),S(x0,s0,h0),S(x1,s0,h0),S(x1,s1,h0),S(x0,s1,h0)];return mesh(n,V,BF,m,t,bev)
for i,x in enumerate(np.arange(X1-.15,X0,-1.15)):o=sbox('rafter',x-.11,x+.11,0,SL,-.32,-.08,BEAM,rng.uniform(.8,1.2),.02);drop(o,R0+i*1.6,R0+i*1.6+20,(0,3.0,12))
for j,s in enumerate(np.linspace(.6,SL-.3,7)):o=sbox('purlin',X0,X1,s-.09,s+.09,-.09,-.01,BEAM,1.,0);drop(o,R0+34+j*3,R0+52+j*3,(-34,0,0))
tw,ts=.52,.46;rows=int(SL/ts);cols=int((X1-X0)/tw);V=[];F=[];TT=[];tint=[];dirs=[]
for r in range(rows):
    for c in range(cols+1):
        x0=X1-(c+1)*tw+(tw/2 if r%2 else 0);x1=min(X1,x0+tw-.025);x0=max(X0,x0)
        if x1-x0<.05:continue
        s0=r*ts;s1=s0+ts*1.35;hx=rng.uniform(0,.012);k=len(V)
        V+=[S(x0,s0,.075+hx),S(x1,s0,.075+hx),S(x1,s1,.012),S(x0,s1,.012),S(x0,s0,.03+hx),S(x1,s0,.03+hx),S(x1,s1,0),S(x0,s1,0)]
        F+=[tuple(k+q for q in f) for f in BF];TT.append(R0+52+r*1.55+c*.62+rng.uniform(0,7));tint+=[rng.uniform(.6,1.35)]*8;dirs.append((rng.uniform(-1.2,1.2),-rng.uniform(1.5,3.5),rng.uniform(5,9)))
V=np.array(V,np.float32);TT=np.repeat(np.array(TT),8);dirs=np.repeat(np.array(dirs,np.float32),8,0);tiles=mesh('tiles',V,F,SLATE,tint);print('tiles',len(F)//6,'last lands',TT.max()+14)
def tilepos(n):
    q=np.clip((n-TT)/14,0,1);e=1-(1-q)**3;P=V+dirs*(1-e)[:,None];P[q<=0]=(0,60,-60);tiles.data.vertices.foreach_set('co',P.ravel().astype(np.float32));tiles.data.update()
RE=R0+52+rows*1.55+20
o=sbox('eave',X0,X1,-.12,.10,-.05,.16,LEAD,1.,.02);drop(o,R0+46,R0+70,(-36,0,0));o=sbox('eavegold',X0,X1,.10,.15,.02,.17,GOLD);drop(o,R0+56,R0+80,(-36,0,0))
o=sbox('gable',X1-.02,X1+.2,-.1,SL+.1,-.1,.2,LEAD,1.,.02);drop(o,R0+60,R0+85,(0,0,16))
o=sbox('ridge',X0,X1+.2,SL-.12,SL+.16,-.1,.2,LEAD,1.,.03);drop(o,RE,RE+22,(-36,0,0))
for i,x in enumerate(np.arange(X1-.3,X0,-.8)): # ridge crest
    p=S(x,SL+.15,.05);y,z=p[1],p[2];q=[(x-.05,z),(x+.05,z),(x+.05,z+.5),(x+.2,z+.72),(x,z+1.15),(x-.2,z+.72),(x-.05,z+.5)];o=prism('crest',q,y-.04,y+.04,GOLD,1.,0);drop(o,RE+14+i*.9,RE+24+i*.9,(0,0,4))
for i,x in enumerate((17.3,12.6,7.9,3.2,-1.5,-6.2)): # dormers with lit windows
    y0,z0=S(0,3.2)[1:];yf=y0-.35;zt=z0+2.3;wd=.72;yb=y0+2.2;t=RE-26+i*5;of=(0,-5,3)
    parts=[prism('dw',[(x-wd,z0-.2),(x+wd,z0-.2),(x+wd,zt),(x,zt+1.25),(x-wd,zt)],yf,yb,BEAM,.9,.02),
     prism('dg',[(x-.42,z0+.25),(x+.42,z0+.25),(x+.42,z0+1.7),(x+.22,z0+2.15),(x,z0+2.4),(x-.22,z0+2.15),(x-.42,z0+1.7)],yf-.03,yf+.05,GLOW,1.,0),prism('dm',[(x-.03,z0+.2),(x+.03,z0+.2),(x+.03,z0+2.4),(x-.03,z0+2.4)],yf-.07,yf,IRON,1.,0),prism('dm2',[(x-.45,z0+1.15),(x+.45,z0+1.15),(x+.45,z0+1.21),(x-.45,z0+1.21)],yf-.07,yf,IRON,1.,0)]
    for sg in (-1,1):
        q=[(x+sg*(wd+.22),zt-.25),(x,zt+1.3),(x,zt+1.55),(x+sg*(wd+.22),zt+.02)];parts.append(prism('dr',q if sg<0 else q[::-1],yf-.25,yb,SLATE,.9,.01))
    parts.append(tube('fin',[(x,yf-.15,zt+1.4),(x,yf-.15,zt+2.1)],.045,GOLD))
    for o in parts:drop(o,t,t+20,of)
# ---------- camera ----------
cd=bpy.data.cameras.new('c');cam=bpy.data.objects.new('c',cd);sc.collection.objects.link(cam);sc.camera=cam;cd.sensor_width=36;cd.lens=float(Z['f'])/2560*36/OS;cd.clip_end=400
G=np.diag([1,-1,-1.]);os.makedirs(OUT,exist_ok=True);base={o.name:np.array(o.location) for o,_ in anim}
import time;t0=time.time();n=0
for f in range(A0,A1,ST):
    M=np.eye(4);M[:3,:3]=Z['R'][f].T@G;M[:3,3]=Z['C'][f];cam.matrix_world=mathutils.Matrix(M.tolist())
    for o,fn in anim:
        d,v=fn(f);o.location=(base[o.name]+d).tolist();o.hide_render=not v
    tilepos(f);sc.render.filepath=f'{OUT}/{f:04d}.png';bpy.ops.render.render(write_still=True);n+=1
print('RENDERED',n,'sec/frame',(time.time()-t0)/n)
