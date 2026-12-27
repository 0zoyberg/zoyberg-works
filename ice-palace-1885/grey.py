import bpy,sys,os,math,numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import layout as Y
from mathutils import Vector,Matrix
S=bpy.context.scene
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
c=np.array([[x,y,z] for x in(-.5,.5) for y in(-.5,.5) for z in(-.5,.5)]);fc=np.array([[0,1,3,2],[4,6,7,5],[0,4,5,1],[2,3,7,6],[0,2,6,4],[1,5,7,3]])
me=bpy.data.meshes.new('ice');me.from_pydata(np.zeros((Y.N*8,3)).tolist(),[],(fc[None]+np.arange(Y.N)[:,None,None]*8).reshape(-1,4).tolist())
ob=bpy.data.objects.new('ice',me);S.collection.objects.link(ob);ob.color=(.55,.78,.95,1)
bpy.ops.mesh.primitive_plane_add(size=400,location=(0,0,-.02));bpy.context.object.color=(.10,.09,.10,1)
cam=bpy.data.objects.new('cam',bpy.data.cameras.new('cam'));S.collection.objects.link(cam);S.camera=cam;cam.data.sensor_fit='HORIZONTAL';cam.data.angle=math.radians(Y.HFOV);cam.data.clip_start=.02
def upd(s,d=None):
    f=s.frame_current;P,ti,vis=Y.pose(f);v=c[None]*(Y.A[:,None,4:7]*vis[:,None,None])
    ct,st=np.cos(ti)[:,None],np.sin(ti)[:,None];x,y,z=v[...,0],v[...,1]*ct-v[...,2]*st,v[...,1]*st+v[...,2]*ct
    a,b=np.cos(P[:,3])[:,None],np.sin(P[:,3])[:,None];w=np.stack([x*a-y*b,x*b+y*a,z],-1)+P[:,None,:3]
    w[~vis]=(0,0,-50);me.vertices.foreach_set('co',w.astype('f').ravel());me.update()
    p=Vector(Y.CAM[f-1]);d=(Vector(Y.AIM[f-1])-p).normalized()
    r=Vector((1,0,0)) if d.z>.97 else d.cross(Vector((0,0,1))).normalized()
    e=max(0,min(1,(d.z-.75)/.2));r=(r*(1-e)+Vector((1,0,0))*e).normalized();u=r.cross(d).normalized();r=d.cross(u)
    cam.matrix_world=Matrix.Translation(p)@Matrix((r,u,-d)).transposed().to_4x4()
bpy.app.handlers.frame_change_pre.append(upd)
r=S.render;r.engine='BLENDER_WORKBENCH';r.resolution_x,r.resolution_y=540,676;r.fps=24;S.frame_start,S.frame_end=1,360
s=S.display.shading;s.light='STUDIO';s.color_type='OBJECT';s.show_cavity=True;s.show_shadows=True;s.background_type='VIEWPORT';s.background_color=(.012,.02,.05);S.display.render_aa='5'
r.image_settings.file_format='JPEG';r.filepath=os.path.join(os.path.dirname(os.path.abspath(__file__)),'out/grey/f')
bpy.ops.render.render(animation=True)
