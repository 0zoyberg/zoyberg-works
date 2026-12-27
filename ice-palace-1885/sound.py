"""Synthesised sound for the ice palace, no samples: fireworks, ice blocks, winter air, a small music-box tune. 240 frames, 24 fps.
Usage: Blender's python (needs numpy): python3 sound.py out.wav"""
import numpy as np, wave, sys
import motion as M
SR,FPS,N=48000,24,240
L=int(N/FPS*SR);rng=np.random.default_rng(1885);dry=np.zeros((L+SR*3,2));wet=np.zeros_like(dry)
def band(x,lo,hi):
    F=np.fft.rfft(x);f=np.fft.rfftfreq(len(x),1/SR);return np.fft.irfft(F/(1+(lo/np.maximum(f,1))**4)/(1+(f/hi)**4),len(x))
def noise(d,lo,hi):
    x=band(rng.standard_normal(int(d*SR)),lo,hi);return x/np.abs(x).max()
def t_(d): return np.arange(int(d*SR))/SR
def dec(d,tau,att=.002): t=t_(d);return np.minimum(t/att,1)*np.exp(-t/tau)
def put(x,frame,g,pan=0.,rev=.3):
    i=max(0,int((frame-1)/FPS*SR));x=x[:len(dry)-i];pan=np.clip(pan,-.9,.9)
    for b,k in((dry,g),(wet,g*rev)):
        b[i:i+len(x),0]+=x*k*(1-pan)**.5;b[i:i+len(x),1]+=x*k*(1+pan)**.5
# fireworks: deep thump, air, then crackle that falls
def boom(f,g,pan):
    t=t_(1.6);put(np.sin(2*np.pi*(38*t+26*.09*(1-np.exp(-t/.09))))*dec(1.6,.33,.004),f,g,pan,.5)
    put(noise(1.4,60,700)*dec(1.4,.22,.003),f,g*.55,pan,.7)
    for _ in range(int(70*g)+18):
        dt=rng.gamma(2.2,.23);put(noise(.018,1800,9000)*dec(.018,.004,.0005),f+3+dt*FPS,g*.09*rng.uniform(.3,1)*np.exp(-dt/1.1),pan+rng.normal(0,.35),.5)
for f,g,p in((1,.55,-.1),(4,.35,.4),(25,.4,.2),(49,.42,-.2),(73,.42,.2),(97,.36,.4),(121,.36,-.1),(145,.36,.2),(205,.95,-.15),(209,.3,-.7),(213,.28,.5)): boom(f,g,p)
# ice blocks: a glassy click for a sample of the blocks, exactly when they touch down, thicker where more land
pick=rng.choice(M.N,420,replace=False)
for i in pick:
    k=rng.uniform(.8,1.35);d=.16;t=t_(d);x=sum(a*np.sin(2*np.pi*f*k*t)*np.exp(-t/tau) for f,a,tau in((1650,1,.018),(2930,.7,.026),(4480,.4,.016),(620,.8,.012)))
    near=1/(1+max(0,M.T[i,1]+4)/14);put(x*np.minimum(t/.0006,1),M.land[i],.05*near*rng.uniform(.4,1),M.T[i,0]/22,.45)
# falling sparks: soft hiss with the build
e=np.interp(np.arange(L)/SR*FPS+1,[1,36,60,90,150,186,192,240],[0,0,.7,1,.6,0,0,0]);h=np.r_[noise(N/FPS,2500,8000)*e,np.zeros(SR*3)];dry+=h[:,None]*.018
# winter air, loops without a seam
a=band(rng.standard_normal(L),120,900);a/=np.abs(a).max();dry[:L]+=(a*.022)[:,None]
# lamps: warm swell from 187
t=t_(2.4);put(sum(np.sin(2*np.pi*f*t) for f in(146.83,220,293.66,369.99))/4*np.sin(np.pi*np.clip(t/2.4,0,1))**1.5,186,.16,0,.6)
# music box, D major, 120 bpm: one note every 6 frames, own tune
hz=lambda n:440*2**((n-69)/12)
def bell(n,g,f,pan=0.):
    t=t_(1.8);x=np.sin(2*np.pi*hz(n)*t)*np.exp(-t/.55)+.35*np.sin(2*np.pi*hz(n)*3.01*t)*np.exp(-t/.16)+.15*np.sin(2*np.pi*hz(n)*6.2*t)*np.exp(-t/.05);put(x*np.minimum(t/.002,1),f,g,pan,.7)
tune=[74,78,81,78,83,81,78,None,76,79,83,79,85,83,79,None,78,81,86,81,85,83,81,79,78,79,81,83,85,86]
for j,n in enumerate(tune):
    if n: bell(n,.075+.03*j/30,13+6*j-(6 if j>=30 else 0),.25*np.sin(j))
for j,(b,f) in enumerate(((50,13),(55,61),(47,109),(57,157))):                   # soft low notes
    t=t_(2.2);put(np.sin(2*np.pi*hz(b)*t)*np.minimum(t/.08,1)*np.exp(-t/1.1),f,.10,0,.4)
for j,n in enumerate((62,69,74,78,81,86,90)): bell(n,.13,204+j*.8,(j-3)/6)       # the finale chord
for j,n in enumerate((93,90,86)): bell(n,.05,219+6*j,.3*(-1)**j)
# room: a short soft outdoor tail
ir=rng.standard_normal((int(1.6*SR),2))*np.exp(-np.arange(int(1.6*SR))/SR/.38)[:,None];n=len(wet)+len(ir)
for c in(0,1):
    r=band(ir[:,c],200,5000);r/=np.sqrt((r**2).sum());dry[:,c]+=np.fft.irfft(np.fft.rfft(wet[:,c],n)*np.fft.rfft(r,n),n)[:len(dry)]
out=dry[:L];out=np.tanh(out*1.5)/1.5;g=np.ones(L);k=int(.35*SR);g[-k:]=np.cos(np.linspace(0,np.pi/2,k));k=int(.004*SR);g[:k]=np.linspace(0,1,k);out*=g[:,None];out*=.84/np.abs(out).max()
w=wave.open(sys.argv[1],'wb');w.setnchannels(2);w.setsampwidth(2);w.setframerate(SR);w.writeframes((out*32767).astype('<i2').tobytes());w.close()
print('seconds',L/SR,'per-second rms',[round(float(np.sqrt((out[i*SR:(i+1)*SR]**2).mean())),3) for i in range(10)])
