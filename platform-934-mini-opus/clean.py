"""Step 8d-0: frames in the brick dust only. The denoiser leaves small dark dots there; everything in these frames is far out of focus, so a dot of a few
pixels cannot be real. Dots are replaced with the median around them, nothing else is touched."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, OpenImageIO as oiio
import finish as F
DUST=range(144,167); OUT=os.path.join(F.HERE,'build/clean'); path=lambda f:os.path.join(OUT,f'clean_{f:03d}.png')
def med(a,k): b=oiio.ImageBuf(np.ascontiguousarray(a.astype(np.float32))); return oiio.ImageBufAlgo.median_filter(b,k,k,nthreads=2).get_pixels('float').reshape(a.shape)
def blur(a,k):
    r=k//2; q=np.pad(a,((r+1,r),(r+1,r),(0,0)),'edge').cumsum(0,dtype=np.float64).cumsum(1); return ((q[k:,k:]-q[:-k,k:]-q[k:,:-k]+q[:-k,:-k])/(k*k)).astype(np.float32)
def half(a): return (a[::2,::2]+a[1::2,::2]+a[::2,1::2]+a[1::2,1::2])/4
def up(a): return blur(a.repeat(2,0).repeat(2,1),3)
def clean(a):
    m=up(med(half(a),13)); d=(a-m).mean(2,keepdims=True); s=.003+.018*m.mean(2,keepdims=True); hit=(np.abs(d)>s).astype(np.float32)
    big=blur(blur(hit,31),31)                                 # share of hits around: dots are sparse, real edges are not
    w=np.clip(blur(blur(hit*(big<.14),5),5)*4,0,1); return a*(1-w)+m*w, float((w>.5).mean())
LIFT={150:1.62,151:1.24}                                      # these two came out darker than their neighbours: one frame of blinking. Graded, not re-rendered
def lift(a,f): return 1-(1-np.clip(a,0,1))**LIFT[f] if f in LIFT else a
def save(p,a): o=oiio.ImageOutput.create(p); h,w,_=a.shape; o.open(p,oiio.ImageSpec(w,h,3,'uint16')); o.write_image(np.ascontiguousarray(np.clip(a,0,1).astype(np.float32))); o.close()
if __name__=='__main__':
    os.makedirs(OUT,exist_ok=True)
    for f in ([int(x) for x in sys.argv[1:]] or DUST): b,s=clean(F.read(F.raw(f))); save(path(f),lift(b,f)); print('CLEAN',f,round(s*100,2),'% changed',flush=True)
