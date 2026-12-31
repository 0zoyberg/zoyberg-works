# Soundtrack made from code only, timed to the charges and shells in common.py. usage: python sound.py -> out/audio.wav
import numpy as np, os, wave, common as C
SR=48000;D=15.0;N=int(SR*D);t=np.arange(N)/SR;R=np.random.default_rng(27);mix=np.zeros((N,2))
def band(n,lo,hi):
    F=np.fft.rfft(R.standard_normal(n));f=np.fft.rfftfreq(n,1/SR);F*=np.exp(-(lo/np.maximum(f,1))**4)*np.exp(-(f/hi)**2);x=np.fft.irfft(F,n);return x/np.abs(x).max()
def add(x,at,g,p=0.):
    i=int(at*SR);n=min(len(x),N-i)
    if n>0:mix[i:i+n,0]+=x[:n]*g*np.sqrt((1-p)/2)*1.414;mix[i:i+n,1]+=x[:n]*g*np.sqrt((1+p)/2)*1.414
T=lambda d:np.arange(int(SR*d))/SR
def boom(d,f0,dec):q=T(d);return np.sin(2*np.pi*(f0*q+f0*.12*(1-np.exp(-q*14))))*np.exp(-q/dec)
def bell(f,d):q=T(d);return sum(a*np.sin(2*np.pi*f*k*q)*np.exp(-q*b) for k,a,b in((.5,.3,.7),(1,1,.9),(1.19,.5,1.3),(1.5,.35,1.5),(2,.45,1.9),(2.74,.2,3)))*np.minimum(1,q/.004)
w=band(N,120,900)*(.7+.3*np.sin(2*np.pi*.13*t));add(w,0,.035);add(band(N,120,900),0,.025,.5)
for i in range(5):                                             # countdown ticks, the pitch climbs
    q=T(.5);f=660*(1+.06*i);add((np.sin(2*np.pi*f*q)+.35*np.sin(4*np.pi*f*q))*np.exp(-q/.09)*np.minimum(1,q/.002),i,.07+.012*i);add(boom(.4,58,.12),i,.22+.05*i)
q=T(1.6);add(band(len(q),300,5000)*(q/1.6)**3,3.4,.16)         # breath in before zero
for a,x,y,z,s in C.charges():                                  # charges
    p=min(.8,x/110);q=T(.7);add(band(len(q),60,7000)*np.exp(-q/.05),a,.55*s,p);add(boom(.9,52+R.uniform(-6,6),.2),a,.4*s,p*.4)
add(boom(3.2,36,.9),5.02,.95)
q=T(6.2);e=np.minimum(1,q/.5)*np.exp(-np.maximum(0,q-1.7)/1.15);add(band(len(q),25,260)*e,5.2,.95,.25);add(band(len(q),200,2600)*e,5.3,.26,.5)
for _ in range(150):                                           # slabs and grit
    a=5.5+R.gamma(2.2,.6);d=R.uniform(.05,.22);q=T(d);add(band(len(q),R.uniform(90,500),R.uniform(900,4200))*np.exp(-q/(d/4)),min(a,10),R.uniform(.03,.16),R.uniform(0,.8))
q=T(2.4);add(sum(np.sin(2*np.pi*f*q)*(q/2.4)**2 for f in(130.8,196,261.6))*np.minimum(1,(2.4-q)/.08),8.8,.07)
# ---- "Auld Lang Syne" (traditional, public domain), played by code. 120 bpm, so every second beat is a countdown tick
NN={'C':261.63,'D':293.66,'E':329.63,'F':349.23,'G':392.,'A':440.,'Bb':466.16,'c':523.25,'d':587.33}
def box(f,d=1.8):                                              # music box
    q=T(d);return (np.sin(2*np.pi*f*q)*np.exp(-q/.55)+.45*np.sin(2*np.pi*2*f*q)*np.exp(-q/.3)+.16*np.sin(2*np.pi*5.4*f*q)*np.exp(-q/.06))*np.minimum(1,q/.003)
def strings(f,d,a=.09,rel=.25,cut=3.2):                        # soft ensemble: detuned saw partials, vibrato
    q=T(d+rel);v=np.zeros(len(q))
    for det in(-.0045,-.0018,.0011,.0042):
        ph=R.uniform(0,6.28);w=2*np.pi*f*(1+det)*q+.0045*f/5.2*np.sin(2*np.pi*5.2*q+ph)
        for h in range(1,13):
            if h*f<9000:v+=np.sin(h*(w+ph))/h*np.exp(-h/cut)
    return v/4*np.minimum(1,q/a)*np.minimum(1,(d+rel-q)/rel)
def tune(L,at,beat):
    for n,d in L:yield n,at,d*beat;at+=d*beat
M=np.zeros_like(mix);keep=mix;mix=M
for n,at,d in tune([('F',1.5),('F',.5),('F',1),('A',1),('G',1.5),('F',.5),('G',1),('A',1),('F',1.5),('F',.5)],0,.5):
    x=box(NN[n]*2);x=x[:int((5.0-at)*SR)];x[-240:]*=np.linspace(1,0,240) if len(x)>240 else 1;add(x,at,.30,.15 if n in 'FA' else -.15)
for ch,at,d in((('F','A','c'),0,2),(('E','G','c'),2,2),(('F','A','c'),4,.95)):
    for i,n in enumerate(ch):add(strings(NN[n]/2,d,.35,.05 if at==4 else .3),at,.075,(-.4,0,.4)[i])
add(strings(NN['d'],.45,.2,.1),10.7,.10)                       # pick-up note "for"
END=[('c',1.5),('A',.5),('A',1),('F',1),('G',1.5),('G',.5),('F',1.7)]
for n,at,d in tune(END,11.2,.5):
    add(strings(NN[n],d,.03,.18,4.5),at,.30,-.15);add(strings(NN[n]*2,d,.04,.18),at,.13,.25);add(bell(NN[n]*2,1.6 if n=='F' else .7),at,.11 if n=='F' else .07,.1)
for ch,bs,at,d in((('F','A','c'),NN['F']/4,11.2,1.),(('F','A','d'),NN['D']/4,12.2,1.),(('E','G','Bb'),NN['C']/4,13.2,1.),(('F','A','c'),NN['F']/4,14.2,.8)):
    for i,n in enumerate(ch):add(strings(NN[n]/2,d,.04,.15,4),at,.13,(-.6,0,.6)[i])
    add(strings(bs,d,.03,.12,5),at,.26);add(boom(1.,bs if bs>70 else bs*2,.35),at,.24)
MUS=mix;mix=keep;mix+=MUS*float(os.environ.get('MUSIC','1'))
for a,x,y,z,r,c,k in C.shells():                               # shells: whistle, pop, crackle
    p=np.clip(x/120,-.8,.8);q=T(.6);add(np.sin(2*np.pi*(900*q+900*q*q))*(q/.6)**2*np.exp(-((q-.5)/.3)**2),a-.62,.014,p)
    q=T(1.1);add(band(len(q),50,1500)*np.exp(-q/.13),a+.04,.26,p);add(boom(.8,66,.17),a+.04,.20,p*.5)
    if k=='willow':
        for _ in range(45):q=T(.012);add(band(len(q),2500,11000)*np.exp(-q/.003),a+.45+R.gamma(2,.22),R.uniform(.02,.07),np.clip(p+R.uniform(-.3,.3),-1,1))
wet=np.zeros_like(mix)                                         # short echo off the city blocks
for d,g in((.083,.20),(.171,.15),(.29,.11),(.47,.07),(.71,.045)):n=int(d*SR);wet[n:]+=mix[:-n,::-1]*g
mix=np.tanh((mix+wet)*1.05);mix*=np.minimum(1,np.minimum(t/.01,(D-t)/.25))[:,None];mix*=.89/np.abs(mix).max()
os.makedirs('out',exist_ok=True);o=wave.open('out/audio.wav','wb');o.setnchannels(2);o.setsampwidth(2);o.setframerate(SR);o.writeframes((mix*32767).astype('<i2').tobytes());o.close()
np.save('out/music.npy',MUS)
