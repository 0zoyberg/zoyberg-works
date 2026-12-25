"""Step 8d-2: takes the slow boiling of the denoiser out. Each frame is split into soft (1/4 size) and detail. The soft part is averaged with the
frames next to it, moved along the pixel motion from vectors.py; the detail stays that of the frame itself. A neighbour counts only where it
agrees, so steam, snow and edges do not smear. usage: smooth.py [rounds] [first last]"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, OpenImageIO as oiio, finish as F, clean as C
OUT=os.path.join(F.HERE,'build/smooth'); out=lambda f:os.path.join(OUT,f'smooth_{f:03d}.png'); vecp=lambda f:os.path.join(F.HERE,f'build/vec/vec_{f:03d}.exr')
SHOTS=[(1,140),(166,316)]                                     # not in the wall, and not in the big cloud (317-360): it changes too fast and pumps
def low(a): h,w,c=a.shape; return a.reshape(h//4,4,w//4,4,c).mean((1,3))
def bil(a,x,y):
    x=np.clip(x,0,a.shape[1]-1.001); y=np.clip(y,0,a.shape[0]-1.001); i=x.astype(np.int32); j=y.astype(np.int32); u=(x-i)[...,None].astype(np.float32); v=(y-j)[...,None].astype(np.float32); return (a[j,i]*(1-u)+a[j,i+1]*u)*(1-v)+(a[j+1,i]*(1-u)+a[j+1,i+1]*u)*v
def vec(f):
    I=oiio.ImageInput.open(vecp(f)); I.seek_subimage(2,0); n=list(I.spec().channelnames); a=I.read_image('float'); I.close(); return np.nan_to_num(a[...,[next(i for i,q in enumerate(n) if q.endswith('Vector.'+c)) for c in 'XYZW']])
def warp(a,v,side,sg=(1,-1)):
    """neighbour picture a moved onto this frame. side 0 = previous, 1 = next. Cycles stores (previous-this) and (this-next), y up"""
    h,w,_=a.shape; Y,X=np.mgrid[0:h,0:w].astype(np.float32); s=1 if side==0 else -1; return bil(a,X+sg[0]*s*v[...,2*side],Y+sg[1]*s*v[...,2*side+1])
def agree(p,q): d=C.blur(np.abs(p-q).mean(2,keepdims=True),3); return np.exp(-(d/(.010+.09*p.mean(2,keepdims=True)))**2)
def rounds(A,V,lo,hi,n):
    for _ in range(n):
        B={}
        for f in range(lo,hi+1):
            s=A[f].copy(); t=np.ones(s.shape[:2]+(1,),np.float32)
            for g,k in((f-1,0),(f+1,1)):
                if g in A: q=warp(A[g],V[f],k); w=agree(A[f],q); s+=q*w; t+=w
            B[f]=s/t
        A=B
    return A
def boil(A,V,lo,hi): return float(np.mean([np.abs(A[f]-(warp(A[f-1],V[f],0)+warp(A[f+1],V[f],1))/2).mean() for f in range(lo+1,hi)]))*255
if __name__=='__main__':
    a=[int(x) for x in sys.argv[1:]]; n=a[0] if a else 3; os.makedirs(OUT,exist_ok=True)
    for lo,hi in ([(a[1],a[2])] if len(a)>2 else SHOTS):
        src=lambda f: C.path(f) if os.path.exists(C.path(f)) else F.raw(f); A={f:low(F.read(src(f))) for f in range(lo,hi+1)}; V={f:vec(f) for f in A}; B=rounds(A,V,lo,hi,n); print(f'SMOOTH {lo}-{hi} boil {boil(A,V,lo,hi):.3f} -> {boil(B,V,lo,hi):.3f}',flush=True)
        for f in A: d=np.clip(B[f]-A[f],-.05,.05); C.save(out(f),F.read(src(f))+C.blur(C.blur(d.repeat(4,0).repeat(4,1),5),5))
