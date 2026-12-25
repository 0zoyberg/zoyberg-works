import os,sys,time; sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import *; import step4_scene as S, film, OpenImageIO as oiio
a=sys.argv[sys.argv.index('--')+1:]; f=int(a[0]); reset(); sc=S.build(); film.prepare(sc); gpu(sc,12,noise=.01); film.look(sc); r=sc.render; r.resolution_percentage=20; c=sc.cycles
def go(n):
    p=os.path.join(HERE,f'tests/vol_{f}_{n}.png'); r.filepath=p; t=time.time(); bpy.ops.render.render(write_still=True); d=time.time()-t; I=oiio.ImageInput.open(p); q=I.read_image('float')[...,:3]; I.close(); print(f'VOL {f} {n:14s} {d:.1f}s mean {np.round(q.mean((0,1))*255,1)} std {q.std()*255:.1f}',flush=True)
film.frame(sc,f); go('warmup'); go('now')
V=[o for o in bpy.data.objects if o.name in('V_engine','V_dust')]
for o in V: o.hide_render=True
go('only_bank')
for o in V: o.hide_render=False
c.volume_biased=True; c.volume_step_rate=1.; go('march1'); c.volume_step_rate=4.; go('march4'); c.volume_biased=False
P=[n for n in bpy.data.materials['cloud_bank' if f<345 else 'cloud_clear'].node_tree.nodes if n.type=='PRINCIPLED_VOLUME'][0]; col=tuple(P.inputs['Color'].default_value); P.inputs['Color'].default_value=(0,0,0,1); go('no_scatter'); P.inputs['Color'].default_value=col
