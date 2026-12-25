"""warm-frame overhead for both BVH types: tiny picture, 1 sample"""
import os,sys,time; sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import *; import step4_scene as S
reset(); sc=S.build(); gpu(sc,1,noise=.5); r=sc.render; r.resolution_percentage=5; r.filepath=os.path.join(HERE,'tests/sync.png'); O=bpy.data.objects
print('SYNC bvh types',[e.identifier for e in sc.cycles.bl_rna.properties['debug_bvh_type'].enum_items] if 'debug_bvh_type' in sc.cycles.bl_rna.properties else None, sc.cycles.debug_bvh_type)
sc.cycles.debug_bvh_type=sys.argv[-1]
def go(n): t=time.time(); bpy.ops.render.render(write_still=True); print(f'SYNC {n:14s} {time.time()-t:.1f}s',flush=True)
S.set_frame(230,steam_on=False); go('first')
S.set_frame(231,steam_on=False); go('next frame')
S.set_frame(232,steam_on=False); go('next frame')
import resource; print('SYNC peak GB',round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/2**30,2))
