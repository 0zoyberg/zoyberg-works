"""honest timing: every render is saved and its noise measured, so a skipped render cannot pass as a fast one"""
import os,sys,time; sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import *; import step4_scene as S, OpenImageIO as oiio
f=230; reset(); sc=S.build(); gpu(sc,16); S.set_frame(f); c=sc.cycles; c.use_adaptive_sampling=False; c.use_denoising=False
def go(n):
    p=os.path.join(HERE,'build/speed.png'); 
    if os.path.exists(p): os.remove(p)
    sc.render.filepath=p; t=time.time(); bpy.ops.render.render(write_still=True); d=time.time()-t; I=oiio.ImageInput.open(p); a=I.read_image('float')[...,:3].mean(2); I.close(); q=a[1300:1500,300:700]; print('SPEED',n,round(d,1),'s  noise',round(float(np.abs(np.diff(q,axis=1)).mean()),4),flush=True)
c.samples=4; go('4 samples, first'); c.samples=16; go('16 samples'); c.samples=32; go('32 samples'); c.samples=16; c.use_denoising=True; go('16 + denoise')
