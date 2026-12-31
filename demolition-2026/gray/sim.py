# Gray test: rigid-body demolition of the "6". blender -b --factory-startup --python sim.py -- THRESH OUT
import bpy,sys,numpy as np,random
a=sys.argv[sys.argv.index('--')+1:];TH=float(a[0]);OUT=a[1]
C=3.0;COLS,ROWS,DEP=12,30,4;S=3;FPS=24;T0=121;END=265   # charges at 5.0 s
def six(c,r):
    top=r>=ROWS-S;bot=r<S;mid=ROWS//2-1<=r<ROWS//2+2;left=c<S;right=c>=COLS-S
    return top or bot or mid or left or (right and r<ROWS//2)
s=bpy.context.scene
for o in list(bpy.data.objects):bpy.data.objects.remove(o)
s.render.fps=FPS;s.frame_start=1;s.frame_end=END-T0+1   # sim clock starts at the charges
bpy.ops.rigidbody.world_add();w=s.rigidbody_world;w.substeps_per_frame=12;w.solver_iterations=30
w.point_cache.frame_start=1;w.point_cache.frame_end=s.frame_end
col=bpy.data.collections.new('rb');s.collection.children.link(col);w.collection=col
cc=bpy.data.collections.new('con');s.collection.children.link(cc);w.constraints=cc
bpy.ops.mesh.primitive_plane_add(size=600);g=bpy.context.object;g.location.z=-88;s.gravity=(0,0,-11);col.objects.link(g);g.rigid_body.type='PASSIVE';g.rigid_body.friction=.9
bpy.ops.mesh.primitive_cube_add(size=C*.985);base=bpy.context.object;me=base.data;bpy.data.objects.remove(base)
random.seed(7);cut=set();B={};drop=[]
for c in range(COLS):
  for r in range(ROWS):
    if not six(c,r):continue
    for d in range(DEP):
      p=((c-(COLS-1)/2)*C,(d-(DEP-1)/2)*C,(r+.5)*C)
      if r in cut:drop.append((c,r,d));continue
      o=bpy.data.objects.new(f'b{c}_{r}_{d}',me);o.location=p;col.objects.link(o);B[c,r,d]=o
      o.rigid_body.mass=50;o.rigid_body.friction=.7;o.rigid_body.restitution=.02;o.rigid_body.collision_shape='BOX';o.rigid_body.collision_margin=.02;o.rigid_body.use_margin=True
for (c,r,d),o in B.items():   # charges: left to right, then the waist, then the top
    t=.30*c/(COLS-1)+(.0 if r<12 else .22 if r<20 else .42)+random.uniform(0,.05)
    rb=o.rigid_body;rb.kinematic=True;rb.keyframe_insert('kinematic',frame=1);rb.kinematic=False;rb.keyframe_insert('kinematic',frame=2+round(t*FPS))
n=0
for (c,r,d),o in B.items():
  for dc,dr,dd in((1,0,0),(0,1,0),(0,0,1)):
    q=B.get((c+dc,r+dr,d+dd))
    if not q:continue
    e=bpy.data.objects.new(f'k{n}',None);e.location=(o.location+q.location)/2;cc.objects.link(e);n+=1
    k=e.rigid_body_constraint
    k.type='FIXED';k.object1=o;k.object2=q;k.use_breaking=True;k.breaking_threshold=TH*random.uniform(.6,1.4);k.disable_collisions=False
keys=list(B);P=[]
for f in range(1,s.frame_end+1):
    s.frame_set(f);dg=bpy.context.evaluated_depsgraph_get()
    P.append([[v for row in B[k].evaluated_get(dg).matrix_world for v in row] for k in keys])
P=np.array(P,dtype=np.float32).reshape(len(P),len(keys),4,4);np.savez_compressed(OUT,P=P,keys=np.array(keys),drop=np.array(drop))
L=P[:,:,:3,3]
print('RESULT th',TH,'blocks',len(keys),'cons',n,*[f't{(f)/24:.1f}s top{L[f,:,2].max():.0f} xs{np.abs(L[f,:,0]).max():.0f} ys{np.abs(L[f,:,1]).max():.0f} moved{(np.linalg.norm(L[f]-L[0],axis=1)>3).mean():.2f}' for f in(24,48,72,96,143)])
