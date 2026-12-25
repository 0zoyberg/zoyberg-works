"""how much does the denoised picture change from noise alone? same frame, two seeds, centre crops at full size"""
import os,sys,time; sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import *; import step4_scene as S, film, OpenImageIO as oiio
a=sys.argv[sys.argv.index('--')+1:]; fr=[int(x) for x in a[0].split(',')]; ns=[int(x) for x in a[1].split(',')]; reset(); sc=S.build(); film.prepare(sc); gpu(sc,16,noise=.01); film.look(sc); r=sc.render; c=sc.cycles; c.use_animated_seed=False
r.use_border=r.use_crop_to_border=True; r.border_min_x,r.border_max_x,r.border_min_y,r.border_max_y=.05,.55,.30,.62
print('SEED denoise gpu',getattr(c,'denoising_use_gpu',None),c.denoising_prefilter,c.denoising_quality if hasattr(c,'denoising_quality') else '')
for f in fr:
    film.frame(sc,f)
    for n in ns:
        c.samples=n; A=[]
        for sd in(1,2):
            c.seed=sd; p=os.path.join(HERE,f'tests/seed_{f}_{n}_{sd}.png'); r.filepath=p; t=time.time(); bpy.ops.render.render(write_still=True); d=time.time()-t; I=oiio.ImageInput.open(p); A.append(I.read_image('float')[...,:3]*255); I.close()
        D=(A[0]-A[1]).mean(2); h,w=(x//16*16 for x in D.shape); B=D[:h,:w].reshape(h//16,16,w//16,16).mean((1,3)); print(f'SEED {f} n{n} {d:.1f}s pixel rms {D.std():.2f} patch rms {B.std():.2f} patch max {np.abs(B).max():.1f}',flush=True)
