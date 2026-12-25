import os,sys,time; sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import *; import step4_scene as S, film, OpenImageIO as oiio
a=sys.argv[sys.argv.index('--')+1:]; f=int(a[0]); reset(); sc=S.build(); film.prepare(sc); gpu(sc,16,noise=.01); film.look(sc); r=sc.render; r.resolution_percentage=20; c=sc.cycles; c.use_animated_seed=False; A={}
def go(n):
    p=os.path.join(HERE,f'tests/vol_{f}_{n}.png'); r.filepath=p; t=time.time(); bpy.ops.render.render(write_still=True); d=time.time()-t; I=oiio.ImageInput.open(p); q=I.read_image('float')[...,:3]; I.close(); A[n]=q; print(f'VOL {f} {n:10s} {d:.1f}s mean {np.round(q.mean((0,1))*255,1)} diff to first {np.abs(q-A["track"]).mean()*255 if "track" in A else 0:.2f}',flush=True)
film.frame(sc,f); go('track'); go('track')
c.volume_biased=True
for s in(4.,10.): c.volume_step_rate=s; go(f'march{s:.0f}')
