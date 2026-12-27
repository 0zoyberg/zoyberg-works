import sys,os,time;R=os.path.expanduser('~/zoyberg-work/ice-palace-1885');sys.path.insert(0,R)
src=open(R+'/grey_firework.py').read().split("r=S.render;r.engine")[0].replace("os.path.dirname(os.path.abspath(__file__))","'"+R+"'");exec(src)
def mat(n):
    m=bpy.data.materials.new(n);m.use_nodes=True;return m,m.node_tree.nodes,m.node_tree.links,m.node_tree.nodes['Principled BSDF']
m,n,l,b=mat('ice');b.inputs['Transmission Weight'].default_value=.85;b.inputs['Roughness'].default_value=.12;b.inputs['IOR'].default_value=1.31;b.inputs['Base Color'].default_value=(.75,.9,.97,1)
no=n.new('ShaderNodeTexNoise');no.inputs['Scale'].default_value=3;bu=n.new('ShaderNodeBump');bu.inputs['Strength'].default_value=.4;l.new(no.outputs[0],bu.inputs['Height']);l.new(bu.outputs[0],b.inputs['Normal'])
me.materials.append(m)
t,_,_,b=mat('wood');b.inputs['Base Color'].default_value=(.05,.035,.025,1);b.inputs['Roughness'].default_value=.4
for o in S.objects:
    if o.type=='MESH' and o.name.startswith('Plane'):o.data.materials.append(t)
for x,y,z in((-9,3,1),(0,14,4),(0,14,12),(0,14,24),(10,13,5),(-24,2,2),(10,1,3),(22,4,3),(-13.6,0,3),(-4.4,0,3)):
    bpy.ops.object.light_add(type='POINT',location=(x,y,z));q=bpy.context.object.data;q.energy=900;q.color=(1,.6,.25);q.shadow_soft_size=.4
w=bpy.data.worlds.new('w');S.world=w;w.use_nodes=True;w.node_tree.nodes['Background'].inputs[0].default_value=(.02,.04,.09,1)
cam.data.dof.use_dof=True;cam.data.dof.focus_distance=30;cam.data.dof.aperture_fstop=.06
pr=bpy.context.preferences.addons['cycles'].preferences;pr.compute_device_type='METAL';pr.get_devices()
for d in pr.devices:d.use=d.type!='CPU'
r=S.render;r.engine='CYCLES';S.cycles.device='GPU';r.resolution_x,r.resolution_y=1080,1350;S.cycles.samples=96;S.cycles.adaptive_threshold=.015;S.cycles.max_bounces=16;S.cycles.transmission_bounces=14;S.cycles.use_denoising=True;r.use_persistent_data=True;r.use_motion_blur=False;S.cycles.caustics_refractive=False;S.cycles.caustics_reflective=False
r.image_settings.file_format='JPEG'
for f in (210,80):
    S.frame_set(f);r.filepath='%s/out/speed%d.jpg'%(R,f);a=time.time();bpy.ops.render.render(write_still=True);print('TIME',f,round(time.time()-a,1),flush=True)
