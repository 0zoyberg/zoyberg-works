"""Step 5: full-quality stills. usage: ./run.sh step5_stills.py 118[,230] [samples]"""
import os, sys, time, json, resource; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import step4_scene as S, OpenImageIO as oiio
NAMES={1:'still_table',118:'still_ordinary',230:'still_magic'}
def grain(src,dst,f,amt=.011):
    """light film grain: soft, strongest in the mid-tones, different on every frame"""
    I=oiio.ImageInput.open(src); a=I.read_image('float')[...,:3]; I.close(); r=np.random.default_rng(9000+f); h,w,_=a.shape; n=r.normal(size=(h,w,1))*.85+r.normal(size=(h,w,3))*.35; n=(n*2+np.roll(n,1,0)+np.roll(n,1,1))/6**.5
    y=a.mean(2,keepdims=True); a=np.clip(a+n*amt*(.35+2.6*y*(1-y)),0,1).astype(np.float32); o=oiio.ImageOutput.create(dst); o.open(dst,oiio.ImageSpec(w,h,3,'uint16')); o.write_image(np.ascontiguousarray(a)); o.close()
if __name__=='__main__':
    a=sys.argv[sys.argv.index('--')+1:]; fr=[int(x) for x in a[0].split(',')]; sm=int(a[1]) if len(a)>1 else 512; reset(); sc=S.build(); gpu(sc,sm)
    for f in fr:
        t=time.time(); S.set_frame(f); p=os.path.join(HERE,f'build/raw_{f:03d}.png'); sc.render.filepath=p; bpy.ops.render.render(write_still=True); d=time.time()-t; grain(p,os.path.join(HERE,f'out/{NAMES[f]}.png'),f)
        q=os.path.join(HERE,'build/still_times.json'); T=json.load(open(q)) if os.path.exists(q) else {}; T[str(f)]=dict(seconds=round(d,1),samples=sm,peak_GB=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/2**30,2)); json.dump(T,open(q,'w'),indent=1); print('STILL',f,T[str(f)],flush=True)
