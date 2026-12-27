# Steps in brightness, frame by frame, in four fixed zones of a folder of frames. Arguments: pattern, first frame of the hold.
import subprocess as sp,numpy as np,sys
q=sp.run(['ffmpeg','-v','error','-framerate','24','-i',sys.argv[1],'-vf','scale=108:135:flags=area,format=gray','-f','rawvideo','-'],capture_output=True).stdout
v=np.frombuffer(q,np.uint8).reshape(-1,135,108).astype(float);Z=dict(palace=(85,118,8,100),tower=(48,72,44,64),table=(120,134,5,60),sky=(5,40,85,105))
for n,(a,b,c,d) in Z.items():
    m=v[:,a:b,c:d].mean((1,2));s=np.diff(m);k=np.arange(1,len(m));j=np.abs(s-np.convolve(np.pad(s,2,'edge'),np.ones(5)/5,'valid'))
    for lo,hi in ((1,45),(180,240)): w=(k>=lo)&(k<hi);o=np.argsort(-j[w])[:3];print(n,lo,hi,'sudden steps (after frame, levels):',[(int(k[w][i]),round(float(s[w][i]),1)) for i in o])
