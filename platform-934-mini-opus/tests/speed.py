"""what makes a frame slow: same frame, 24 samples, one thing changed at a time"""
import os,sys,time; sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import *; import step4_scene as S
f=int(sys.argv[-1]); reset(); sc=S.build(); gpu(sc,24); S.set_frame(f); c=sc.cycles; c.use_adaptive_sampling=False
sc.render.filepath='/tmp/speed.png'; sc.render.filepath=os.path.join(HERE,'build/speed.png')
def go(n): t=time.time(); bpy.ops.render.render(write_still=False); print('SPEED',f,n,round(time.time()-t,1),flush=True)
go('first (with sync)'); go('again, data kept'); c.max_bounces,c.diffuse_bounces,c.glossy_bounces,c.transmission_bounces,c.transparent_max_bounces=6,2,3,4,8; go('fewer bounces')
for o in bpy.data.objects:
    if o.type=='VOLUME': o.hide_render=True
go('no steam')
