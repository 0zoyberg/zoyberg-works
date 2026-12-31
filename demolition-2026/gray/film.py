# Gray film. blender -b --factory-startup --python film.py -- SIM.npz OUTDIR START END STEP
import bpy,sys,math,random,os,numpy as np
from mathutils import Matrix,Vector
a=sys.argv[sys.argv.index('--')+1:];Z=np.load(a[0]);P=Z['P'];OUT=a[1];F0,F1,ST=map(int,a[2:5])
C=3.;COLS,ROWS,DEP,S=12,30,4,3;W=36;GAP=10;T0=121
SEG={'2':'abged','0':'abcdef','6':'afgedc','7':'abc'}
def on(ch,c,r):
    q=SEG[ch];hi=r>=ROWS//2
    return ('a' in q and r>=ROWS-S) or ('d' in q and r<S) or ('g' in q and ROWS//2-1<=r<ROWS//2+2) or (c<S and(('f' in q and hi) or('e' in q and not hi))) or (c>=COLS-S and(('b' in q and hi) or('c' in q and not hi)))
s=bpy.context.scene
for o in list(bpy.data.objects):bpy.data.objects.remove(o)
def mat(n,c):
    m=bpy.data.materials.new(n);m.diffuse_color=(*c,1);return m
con=mat('con',(.33,.34,.37));dark=mat('dark',(.05,.06,.08));lit=mat('lit',(1,.72,.3));dust=mat('dust',(.55,.52,.5));gr=mat('gr',(.12,.13,.15));fl=mat('fl',(1,.9,.55))
def cubes(name,L,size,m):   # many boxes in one mesh
    V=[];Fc=[];sx,sy,sz=[k/2 for k in size]
    for x,y,z in L:
        b=len(V);V+=[(x+i*sx,y+j*sy,z+k*sz) for i in(-1,1) for j in(-1,1) for k in(-1,1)]
        Fc+=[(b,b+1,b+3,b+2),(b+4,b+6,b+7,b+5),(b,b+4,b+5,b+1),(b+2,b+3,b+7,b+6),(b,b+2,b+6,b+4),(b+1,b+5,b+7,b+3)]
    me=bpy.data.meshes.new(name);me.from_pydata(V,[],Fc);me.materials.append(m);o=bpy.data.objects.new(name,me);s.collection.objects.link(o);return o
X=[(i-1.5)*(W+GAP) for i in range(4)]
def digit(ch,cx,nm):
    b=[(cx+(c-(COLS-1)/2)*C,(d-(DEP-1)/2)*C,(r+.5)*C) for c in range(COLS) for r in range(ROWS) if on(ch,c,r) for d in range(DEP)]
    w=[(x,y-C/2,z) for x,y,z in b if y<-3.5*C/3*.9]
    return cubes(nm,b,(C,C,C),con),w
random.seed(3);wins=[]
for ch,cx,nm in(('2',X[0],'d1'),('0',X[1],'d2'),('2',X[2],'d3')):
    _,w=digit(ch,cx,nm);wl=[p for p in w if random.random()<.55];cubes(nm+'l',wl,(1.9,.3,1.5),lit);cubes(nm+'k',[p for p in w if p not in wl],(1.9,.3,1.5),dark)
o7,w7=digit('7',X[3],'d7');rows7={}
for p in w7:rows7.setdefault(round(p[2],1),[]).append(p)
L7=[(z,cubes(f'w7{i}',q,(1.9,.3,1.5),lit)) for i,(z,q) in enumerate(sorted(rows7.items()))];k7=cubes('w7k',w7,(1.85,.25,1.45),dark)
bpy.ops.mesh.primitive_cube_add(size=C*.985);bm=bpy.context.object;me=bm.data;me.materials.append(con);bpy.data.objects.remove(bm)
six=[]
keys=[tuple(k) for k in Z['keys']]
for k in keys:
    o=bpy.data.objects.new('s',me);s.collection.objects.link(o);six.append(o)
fw=[i for i,k in enumerate(keys) if k[2]==0];wm=cubes('winmesh',[(0,-C/2,0)],(1.9,.3,1.5),lit);wme=wm.data;bpy.data.objects.remove(wm)
sw=[(i,bpy.data.objects.new('sw',wme)) for i in fw if random.random()<.55]
for _,o in sw:s.collection.objects.link(o)
bpy.ops.mesh.primitive_plane_add(size=1500);bpy.context.object.data.materials.append(gr)
sky=[(random.uniform(-260,260),random.uniform(130,300),0) for _ in range(70)]
for i,(x,y,_) in enumerate(sky):
    h=random.uniform(14,48);cubes(f'c{i}',[(x,y,h/2)],(random.uniform(12,24),14,h),gr)
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2,radius=1);pm=bpy.context.object;pme=pm.data;pme.materials.append(dust);bpy.data.objects.remove(pm)
PF=[]
for i in range(420):   # dust puffs: born at the base, roll outwards, then sink
    o=bpy.data.objects.new('p',pme);s.collection.objects.link(o)
    h=random.random()**1.25;PF.append((o,h*2.1+random.uniform(0,.45),random.uniform(-1,1),random.uniform(-1,1),h,random.uniform(.7,1.3)))
FW=[]
for k in range(6):
    c=Vector((random.uniform(-75,75),random.uniform(60,120),random.uniform(125,185)));t=11.2+k*.5
    for j in range(46):
        o=bpy.data.objects.new('f',pme.copy());o.data.materials[0]=fl;s.collection.objects.link(o)
        v=Vector((random.gauss(0,1),random.gauss(0,1),random.gauss(0,1))).normalized()*random.uniform(26,32);FW.append((o,c,v,t))
cx=[]
for n in range(5,0,-1):
    cu=bpy.data.curves.new('t','FONT');cu.body=str(n);cu.size=34;cu.align_x='CENTER';cu.extrude=.4;o=bpy.data.objects.new('t',cu);cu.materials.append(fl);o.location=(0,0,118);o.rotation_euler=(math.pi/2,0,0);s.collection.objects.link(o);cx.append((5-n,o))
ca=bpy.data.cameras.new('c');cam=bpy.data.objects.new('c',ca);s.collection.objects.link(cam);s.camera=cam;ca.sensor_fit='VERTICAL';ca.sensor_height=24;ca.lens=27;ca.clip_end=3000
r=s.render;r.engine='BLENDER_WORKBENCH';r.resolution_x=540;r.resolution_y=676;r.fps=24;sh=s.display.shading;sh.light='STUDIO';sh.color_type='MATERIAL';sh.show_cavity=True;sh.show_shadows=True;s.display.render_aa='FXAA'
s.world=bpy.data.worlds.new('w');sh.background_type='VIEWPORT';sh.background_color=(.03,.04,.07);r.image_settings.file_format='PNG';s.view_settings.view_transform='Standard'
sm=lambda x:max(0,min(1,x))**2*(3-2*max(0,min(1,x)))
for f in range(F0,F1+1,ST):
    t=(f-1)/24;fs=max(0,min(len(P)-1,f-T0));swap=t>=8.9
    for i,o in enumerate(six):
        o.hide_render=bool(swap or P[fs,i,2,3]<-3)
        if not o.hide_render:o.matrix_world=Matrix.Translation((X[3],0,0))@Matrix(P[fs,i].tolist())
    for i,o in sw:
        o.hide_render=six[i].hide_render or t>5.0
        if not o.hide_render:o.matrix_world=six[i].matrix_world
    o7.hide_render=k7.hide_render=not swap
    for i,(z,o) in enumerate(L7):o.hide_render=t<10.9+i*.03
    for o,b,ux,uy,h,q in PF:
        g=t-5.1-b;L=9
        o.hide_render=not 0<g<L
        if o.hide_render:continue
        e=1-math.exp(-g*1.1);dn=sm((t-9.5-(1-h)*1.3)/1.5);R=q*(4+15*e)*(1-dn)
        o.location=(X[3]+ux*(15+(8+34*(1-h))*e),uy*(8+(10+40*(1-h))*e)-6,(4+h*(70+28*e))*(1-.35*dn));o.scale=(R,R,R*.85)
    for o,c,v,b in FW:
        g=t-b;o.hide_render=not 0<g<1.7
        if o.hide_render:continue
        o.location=c+v*(1-math.exp(-2.2*g))+Vector((0,0,-4*g*g));o.scale=[.85*(1-g/1.7)]*3
    for n,o in cx:o.hide_render=not n<=t<n+1
    k=max(0,t-5);A=.9*math.exp(-1.3*k)*(t>5);pu=sm(t/15)
    pos=Vector((A*math.sin(41*k),-318+16*pu,7+A*math.sin(53*k)));cam.location=pos;cam.rotation_euler=(Vector((0,0,76))-pos).to_track_quat('-Z','Y').to_euler()
    r.filepath=f'{OUT}/{f:04d}.png';bpy.ops.render.render(write_still=True)
print('DONE')
