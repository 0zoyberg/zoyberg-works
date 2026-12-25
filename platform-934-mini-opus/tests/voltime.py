"""what makes the dust and steam frames slow? same frame, different volume settings"""
import os,sys,time; sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import *; import step4_scene as S, film, OpenImageIO as oiio
a=sys.argv[sys.argv.index('--')+1:]; f=int(a[0]); reset(); sc=S.build(); film.prepare(sc); gpu(sc,24,noise=.01); film.look(sc); r=sc.render; r.resolution_percentage=25; c=sc.cycles
print('VOL props',[p.identifier for p in c.bl_rna.properties if 'volume' in p.identifier],c.volume_bounces)
def go(n):
    p=os.path.join(HERE,f'tests/vol_{n}.png'); r.filepath=p; t=time.time(); bpy.ops.render.render(write_still=True); d=time.time()-t; I=oiio.ImageInput.open(p); q=I.read_image('float')[...,:3]; I.close(); print(f'VOL {f} {n:12s} {d:.1f}s mean {np.round(q.mean((0,1))*255,1)}',flush=True)
film.frame(sc,f); go('warmup'); go('now')
c.volume_bounces=0; go('bounces0')
for o in [o for o in bpy.data.objects if o.name.startswith('V_')]: o.hide_render=True
go('no_volume'); r.use_motion_blur=False; go('no_blur')
for o in [o for o in bpy.data.objects if o.name.startswith('V_')]: o.hide_render=False
if hasattr(c,'volume_biased'):
    c.volume_bounces=2; r.use_motion_blur=True; c.volume_biased=True; go('biased')
