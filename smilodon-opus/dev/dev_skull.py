import sys, os, time; sys.path.insert(0, os.path.expanduser('~/zoyberg-work/smilodon-opus'))
import bpy, numpy as np
from mathutils import Vector, Matrix
from smil import sdf, skull
bpy.ops.wm.read_factory_settings(use_empty=True)
t0=time.time()
sb=skull.SkullBuilder(0.34)
objs=[]
for name,g in (('skull',sb.skull_grid()),('mandible',sb.mandible_grid())):
    v,q=g.mesh_arrays(); me=sdf.mesh_from_arrays(name,v,q); o=bpy.data.objects.new(name,me); bpy.context.scene.collection.objects.link(o); objs.append(o); print(name,len(v),time.time()-t0)
OPEN=float(os.environ.get('OPEN','0'))
md=bpy.data.objects['mandible']; h=sb.hinge(); md.matrix_world=Matrix.Translation(h)@Matrix.Rotation(np.radians(OPEN),4,'X')@Matrix.Translation(-h)
for s in (1,-1):
    g,pts=sb.sabre_grid(s); v,q=g.mesh_arrays(); v=skull.serrate(v.astype(np.float64),pts,0.0004,0.0025)
    me=sdf.mesh_from_arrays('sabre',v,q); o=bpy.data.objects.new('sabre',me); bpy.context.scene.collection.objects.link(o)
mat=bpy.data.materials.new('ivory'); mat.use_nodes=True; mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(0.8,0.72,0.55,1)
for o in bpy.context.scene.objects: o.data.materials.append(mat)
sc=bpy.context.scene
cam=bpy.data.cameras.new('c'); cam.type='ORTHO'; cam.ortho_scale=1280*0.34/770
co=bpy.data.objects.new('cam',cam); sc.collection.objects.link(co); sc.camera=co
view=sys.argv[-1] if sys.argv[-1] in ('side','top','front','three') else 'side'
if view=='side': co.location=(1.5,(640-20)*0.34/770,-(432-290)*0.34/770); co.rotation_euler=(np.pi/2,0,np.pi/2)
elif view=='front': co.location=(0,-1.5,0); co.rotation_euler=(np.pi/2,0,0)
elif view=='top': co.location=(0,0.16,1.5); co.rotation_euler=(0,0,0)
else: co.location=(0.9,-0.6,0.3); co.rotation_euler=(np.radians(80),0,np.radians(55)); cam.ortho_scale=1280*0.34/770

L=bpy.data.lights.new('k','SUN'); L.energy=4; lo=bpy.data.objects.new('k',L); lo.rotation_euler=(np.radians(50),0,np.radians(60)); sc.collection.objects.link(lo)
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(0.1,0.25,0.6,1)
sc.render.resolution_x=1280; sc.render.resolution_y=864
sc.render.filepath=os.path.expanduser(f'~/zoyberg-work/smilodon-opus/dev/skull_{view}.png'); sc.eevee.taa_render_samples=8
bpy.ops.render.render(write_still=True); print('done',time.time()-t0)
