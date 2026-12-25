import os,sys,time; sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import *; import step4_scene as S, film, OpenImageIO as oiio
reset(); sc=S.build(); film.prepare(sc); gpu(sc,4,noise=.01); film.look(sc); r=sc.render; c=sc.cycles; c.use_animated_seed=False; film.frame(sc,230); A=[]
for g in(False,False,True,True):
    c.denoising_use_gpu=g; r.filepath=os.path.join(HERE,'tests/dn.png'); t=time.time(); bpy.ops.render.render(write_still=True); d=time.time()-t; I=oiio.ImageInput.open(r.filepath); A.append(I.read_image('float')[...,:3]); I.close(); print(f'DN gpu={g} {d:.1f}s diff {np.abs(A[-1]-A[0]).mean()*255:.3f}',flush=True)
import resource; print('DN peak',round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/2**30,2))
