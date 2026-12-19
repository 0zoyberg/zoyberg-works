import sys, os, time; R=os.path.expanduser('~/zoyberg-work/smilodon-opus'); sys.path.insert(0, R)
import bpy, numpy as np
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
import refgeo
from smil import sdf, body, accuracy
t0=time.time()
rg=refgeo.RefGeo(); bm=body.BodyModel(rg); print('profiles',time.time()-t0)
g=bm.build_grid(vs=0.005); print('grid',g.n,time.time()-t0)
v,q=g.mesh_arrays(); me=sdf.mesh_from_arrays('body',v,q); o=bpy.data.objects.new('body',me); bpy.context.scene.collection.objects.link(o)
print('mesh',len(v),time.time()-t0)
sdf.apply_modifiers(o,[('SMOOTH',dict(factor=0.6,iterations=4))])
for k in ('FL','HL','HR'):
    print(k, [tuple(np.round(bm.leg_at(k,z),3)) for z in (0.02,0.12,0.25,0.4)])
sr=accuracy.SilhouetteRenderer(600)
res=accuracy.measure(sr,[o],1,os.path.join(R,'dev','acc_body.png'),'BODY TEST')
print('ACC',{k:round(v*100,1) for k,v in res.items()}, time.time()-t0)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(R,'dev','body_test.blend'))
