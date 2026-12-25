"""where a sample's time goes: 16 samples at full size, one change at a time (output is flushed)"""
import os,sys,time; sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import *; import step4_scene as S
f=230; reset(); sc=S.build(); gpu(sc,16); S.set_frame(f); c=sc.cycles; c.use_adaptive_sampling=False; c.use_denoising=False
def go(n): t=time.time(); bpy.ops.render.render(write_still=False); print('SPEED',n,round(time.time()-t,1),flush=True)
c.samples=1; go('sync only'); c.samples=16; go('base 16'); c.use_light_tree=False; go('no light tree'); c.use_light_tree=True
sc.view_layers[0].material_override=bpy.data.materials.new('clay'); go('plain clay material')
