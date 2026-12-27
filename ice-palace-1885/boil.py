# Boiling: change from frame to frame inside patches of 6x6 pixels, camera drift removed by shifting each frame onto the middle one. Arguments: source (pattern or mp4), first frame, count.
import subprocess as sp,numpy as np,sys
src,a,n=sys.argv[1],int(sys.argv[2]),int(sys.argv[3])
inp=['-ss',str((a-1)/24+.001),'-i',src] if src.endswith('mp4') else ['-start_number',str(a),'-i',src]
q=sp.run(['ffmpeg','-v','error']+inp+['-frames:v',str(n),'-vf','format=gray','-f','rawvideo','-'],capture_output=True).stdout
v=np.frombuffer(q,np.uint8).reshape(-1,1350,1080).astype(np.float32);Z=dict(lit_tower=(270,820,110,190),wall=(630,850,120,120),great_tower=(495,440,140,90),cap=(270,680,110,60),table=(300,1090,500,50))
for nm,(x,y,w,h) in Z.items():
    c=v[:,y-8:y+h+8,x-8:x+w+8];r=c[n//2];A=[];sh=[]
    for f in c:   # shift by phase correlation, to a tenth of a pixel, applied in the Fourier domain
        W=np.outer(np.hanning(f.shape[0]),np.hanning(f.shape[1]));F,G=np.fft.fft2((f-f.mean())*W),np.fft.fft2((r-r.mean())*W);X=G*np.conj(F);X/=np.abs(X)+1e-3*np.abs(X).max();ky=np.fft.fftfreq(f.shape[0])[:,None];kx=np.fft.fftfreq(f.shape[1])[None]
        p=np.fft.ifft2(X).real;i=np.unravel_index(p.argmax(),p.shape);cy=i[0]-f.shape[0]*(i[0]>f.shape[0]//2);cx=i[1]-f.shape[1]*(i[1]>f.shape[1]//2);m=(np.abs(ky)<.2)&(np.abs(kx)<.2)
        best=max(((X*np.exp(2j*np.pi*(ky*(cy+dy)+kx*(cx+dx))))[m].real.sum(),cy+dy,cx+dx) for dy in np.arange(-.6,.61,.1) for dx in np.arange(-.6,.61,.1))
        sh.append((round(float(best[1]),1),round(float(best[2]),1)));A.append(np.fft.ifft2(np.fft.fft2(f)*np.exp(-2j*np.pi*(ky*best[1]+kx*best[2]))).real[8:-8,8:-8])
    b=np.array(A)[:,:h//6*6,:w//6*6].reshape(n,h//6,6,w//6,6).mean((2,4));print('%-12s mean %.0f  step %.2f  back-and-forth %.2f  99th %.1f  shift first..last'%(nm,b.mean(),np.abs(np.diff(b,axis=0)).mean(),np.abs(b[2:]-2*b[1:-1]+b[:-2]).mean(),np.percentile(np.abs(np.diff(b,axis=0)),99)),sh[0],sh[-1])
