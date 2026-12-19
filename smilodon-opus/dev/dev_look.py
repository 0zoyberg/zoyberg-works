# usage: blender -b file.blend -P dev_look.py -- out.png az elev [objects...]
import bpy, sys, os, numpy as np
from mathutils import Vector
a=sys.argv[sys.argv.index('--')+1:]; out=a[0]; az=float(a[1]); el=float(a[2]); names=a[3:]
sc=bpy.data.scenes[0]
for o in sc.objects:
    if names and o.type=='MESH': o.hide_render = o.name not in names
mat=bpy.data.materials.new('clay'); mat.use_nodes=True; nt=mat.node_tree; nt.nodes.clear(); p=nt.nodes.new('ShaderNodeBsdfPrincipled'); oo=nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(p.outputs[0],oo.inputs[0]); p.inputs['Base Color'].default_value=(0.35,0.37,0.4,1); p.inputs['Roughness'].default_value=0.6
for o in sc.objects:
    if o.type=='MESH' and not o.data.materials: o.data.materials.append(mat)
cd=bpy.data.cameras.new('lc'); cd.lens=50; c=bpy.data.objects.new('lc',cd); sc.collection.objects.link(c); sc.camera=c
t=Vector((0,0.02,0.55)); r=4.2; A=np.radians(az); E=np.radians(el)
c.location=t+Vector((np.sin(A)*np.cos(E)*r,-np.cos(A)*np.cos(E)*r,np.sin(E)*r)); c.rotation_euler=(t-c.location).to_track_quat('-Z','Y').to_euler()
for n,rot,e in (('k',(50,0,-40),3.5),('f',(70,0,140),1.0)):
    L=bpy.data.lights.new(n,'SUN'); L.energy=e; lo=bpy.data.objects.new(n,L); lo.rotation_euler=[np.radians(x) for x in rot]; sc.collection.objects.link(lo)
if sc.world is None: sc.world=bpy.data.worlds.new('w')
sc.world.color=(0.05,0.05,0.06)
sc.render.engine='BLENDER_EEVEE'; sc.render.resolution_x=900; sc.render.resolution_y=700; sc.eevee.taa_render_samples=8
sc.render.film_transparent=False; sc.view_layers[0].material_override=None
sc.render.filepath=out; bpy.ops.render.render(write_still=True)
