"""Finale colour: the lit walls read as yellow stone. Between frames 187 and 240 the pale yellow of the ice is pulled to white and slightly blue, the bright spots near the lamps and the fireworks keep their amber.
Usage: python3 grade.py outdir [frames...]"""
import numpy as np,subprocess as sp,sys,os
W,H=1080,1350;R=os.path.dirname(os.path.abspath(__file__));o=sys.argv[1];fr=[int(x) for x in sys.argv[2:]] or range(187,241);os.makedirs(o,exist_ok=True)
def blur(a,s):
    f=np.fft.rfft2(np.pad(a,64,mode='edge'));y=np.fft.fftfreq(H+128)[:,None];x=np.fft.rfftfreq(W+128)[None];return np.fft.irfft2(f*np.exp(-2*(np.pi*s)**2*(x*x+y*y)),(H+128,W+128))[64:-64,64:-64]
Y=np.arange(H)[:,None]/H
for f in fr:
    a=np.frombuffer(sp.run(['ffmpeg','-v','error','-i',R+'/out/film_final/f%04d.png'%f,'-pix_fmt','rgb48le','-f','rawvideo','-'],capture_output=True).stdout,'<u2').reshape(H,W,3)/65535.
    L=a@[.2126,.7152,.0722];sat=(a.max(2)-a.min(2))/np.maximum(a.max(2),1e-4);s=np.clip((f-186)/16,0,1);s=s*s*(3-2*s)
    lit=np.clip((L-.16)/.14,0,1)*np.clip((.68-sat)/.16,0,1)                        # ice, not night, not firework
    hot=np.clip((blur(L,14)-.52)/.2,0,1)                                         # near a lamp
    table=np.clip((Y-.735)/.03,0,1)                                              # wood stays warm
    m=blur(lit*(1-.75*hot)*(1-table)*np.clip((blur(lit,10)-.45)/.25,0,1)*np.clip((Y-.235)/.015,0,1),1.2)[...,None]*s*.8   # thin firework lines are left alone
    grey=L[...,None]*np.array([.955,1.005,1.075]);b=a*(1-m)+grey*m
    b=b+m*.10*(b-blur(b.mean(2),6)[...,None])*3                                  # a little local contrast, wetter look
    sp.run(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb48le','-s','%dx%d'%(W,H),'-i','-','-pix_fmt','rgb48be',o+'/f%04d.png'%f],input=(np.clip(b,0,1)*65535).astype('<u2').tobytes(),check=True)
