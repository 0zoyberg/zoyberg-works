import sys,os; sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, OpenImageIO as oiio
H=os.path.dirname(os.path.abspath(__file__)); R=[]
for f in sys.argv[sys.argv.index('--')+1].split(','):
    A=[]
    for s in(1,2): I=oiio.ImageInput.open(f'{H}/seed_{f}_40_{s}.png'); A.append(I.read_image('float')[...,:3]); I.close()
    d=(A[0]-A[1]).mean(2); k=9; c=np.cumsum(np.cumsum(np.pad(d,((k,0),(k,0))),0),1); b=(c[k:,k:]-c[:-k,k:]-c[k:,:-k]+c[:-k,:-k])/k/k; b=np.pad(b,((0,d.shape[0]-b.shape[0]),(0,d.shape[1]-b.shape[1]))); R.append(np.concatenate([A[0],A[1],np.repeat(np.clip(np.abs(b)[...,None]*12,0,1),3,2)],1))
S=np.concatenate(R,0)[::1,::1].astype(np.float32); o=oiio.ImageOutput.create(f'{H}/look.png'); o.open(f'{H}/look.png',oiio.ImageSpec(S.shape[1],S.shape[0],3,'uint8')); o.write_image(np.ascontiguousarray(S)); o.close()
