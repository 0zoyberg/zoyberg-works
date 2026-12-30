"""Synthesised soundtrack, 48 kHz stereo, synced to film.py frames."""
import numpy as np,wave
from scipy.signal import fftconvolve,butter,sosfilt
SR=48000;T=820/30;N=int(T*SR);r=np.random.default_rng(1);L=np.zeros((N+SR*4,2))
def bp(x,a,b):return sosfilt(butter(2,[a,b],'band',fs=SR,output='sos'),x)
def lp(x,a):return sosfilt(butter(2,a,'low',fs=SR,output='sos'),x)
def put(fr,x,g=1.,pan=0.):
    i=int(fr/30*SR);
    if i<0:x=x[-i:];i=0
    x=x[:len(L)-i];L[i:i+len(x),0]+=x*g*np.sqrt((1-pan)/2)*1.4;L[i:i+len(x),1]+=x*g*np.sqrt((1+pan)/2)*1.4
t_=lambda d:np.arange(int(d*SR))/SR
hz=lambda m:440*2**((m-69)/12)
def pad(m,d,at,rel,b=1.):
    t=t_(d+rel);x=sum(np.sin(2*np.pi*hz(m)*h*(1+dt)*t+r.random()*6)*a for h,a in((1,1),(2,.45*b),(3,.22*b),(4,.12*b),(5,.05*b)) for dt in(-.0022,.0018))
    return x*np.minimum(1,t/at)*np.clip((d+rel-t)/rel,0,1)*(1+.12*np.sin(2*np.pi*4.6*t+m))
def bell(m,d=4):
    t=t_(d);return sum(np.sin(2*np.pi*hz(m)*h*t)*a*np.exp(-t*k) for h,a,k in((.5,.5,.8),(1,1,1.2),(1.19,.5,1.8),(1.5,.35,2.2),(2,.5,2.6),(2.74,.25,4),(3.76,.12,6)))
def thud(f=70,d=.45,cl=.5):
    t=t_(d);return np.sin(2*np.pi*(f*t+f*.35*(1-np.exp(-t*28))/28*3))*np.exp(-t*11)+cl*bp(r.normal(size=len(t)),400,2600)*np.exp(-t*55)*2
def tick(f=3200,d=.05):
    t=t_(d);return bp(r.normal(size=len(t)),f*.7,min(20000,f*1.4))*np.exp(-t*110)
def whoosh(d,a,b):
    t=t_(d);x=r.normal(size=len(t));u=t/d;lo=bp(x,a,a*3);hi=bp(x,b,b*2.2);return (lo*(1-u)+hi*u)*np.sin(np.pi*u)**2
def pluck(m,d=.9):
    t=t_(d);return sum(np.sin(2*np.pi*hz(m)*h*t)/h**1.6 for h in range(1,7))*np.exp(-t*5.5)*np.minimum(1,t/.004)
# chords: Dm Bb F C (hold) ... lift to D major at PASSED
CH=[(0,74,(38,50,57,62,65)),(74,150,(34,46,58,62,65)),(150,250,(41,53,57,60,69)),(250,345,(36,48,60,64,67)),(345,455,(38,50,62,65,69)),(455,560,(34,46,58,65,70)),(560,640,(31,43,58,62,67)),(640,716,(33,45,57,64,69)),(716,820,(38,50,62,66,69,74))]
for k,(a,b,c) in enumerate(CH):
    g=.045+.02*min(k,4)/4+(.02 if k==8 else 0)
    for i,m in enumerate(c):put(a-4,pad(m,(b-a)/30,.35 if k<8 else .06,.9 if k<8 else 2.,.6+.08*k),g*(1.5 if i<2 else .8),(-.5,.5,-.25,.25,0,.1)[i])
q=7.5 # 120 bpm eighths
for j in range(int(820/q)):
    fr=j*q
    if 74<=fr<455 or 560<=fr<712:
        c=next(c for a,b,c in CH if a<=fr<b);up=c[2:];put(fr,pluck(up[(j*2+j//3)%len(up)]+12),.055 if fr<150 else .085,.6*np.sin(j))
        if fr>=150 and j%2==0:put(fr,thud(48,.3,.1),.30)
ti=t_(1)
for k in range(12): # door planks: two leaves land together
    if k<6:put(80+k*6+20,thud(82-k*4,.5,.9),.42,-.4);put(80+k*6+21,thud(76-k*4,.5,.9),.34,.3)
for a in(80,):put(a,whoosh(1.6,200,900),.25)
put(150,thud(52,.8,1.),.55)
for j in range(3):put(152+j*5,thud(130,.25,1.6),.28,(-.4,.4,0)[j]);put(160+j*5,tick(2400,.08),.5,.3)
put(186,bell(81,3),.09);put(4,whoosh(1.6,900,5000),.10,-.6)
for i in range(16):put(6+i*5+r.uniform(0,3),bell(int(r.choice((86,89,93,98))),.8),.022,r.uniform(-.8,.6)) # glass
for i in range(24):put(168+i*1.6,thud(150+r.uniform(-20,40),.16,1.2),.13,r.uniform(-.5,.8)) # rafters
for i in range(900):
    u=r.beta(1.6,1.6);put(208+u*112,tick(r.uniform(2200,6000),.04),r.uniform(.05,.17),r.uniform(-.7,.9)) # slates
put(200,whoosh(4.2,300,2600),.22);put(335,whoosh(.7,500,4000),.3);put(345,thud(46,1.2,.6),.7);put(345,bell(74,4),.12)
put(0,whoosh(1.2,1500,7000),.16);put(452,whoosh(2.4,900,6000),.16);put(566,whoosh(2.5,6000,1200),.15)
for f_ in(98,188,322,632,694):put(f_,bell(88,.9),.05);put(f_+2,bell(93,.9),.05)
for f_ in np.linspace(672,706,22):put(f_,tick(1800,.05),.45)
put(676,whoosh(1.35,300,5000)*np.linspace(0,1,int(1.35*SR))**1.5,.5)
put(716,thud(44,1.6,1.),.95);put(716,bell(62,5),.20);put(716,bell(74,5),.12);put(718,bell(81,4),.07)
ir=np.random.default_rng(2).normal(size=(int(2.8*SR),2))*np.exp(-t_(2.8)*2.3)[:,None];ir=np.stack([lp(ir[:,c],5200) for c in(0,1)],1);ir/=np.sqrt((ir**2).sum(0))
W=np.stack([fftconvolve(L[:,c],ir[:,c])[:len(L)] for c in(0,1)],1);X=L*.85+W*.32;X=X[:N]
X=np.stack([sosfilt(butter(2,28,'high',fs=SR,output='sos'),X[:,c]) for c in(0,1)],1);X/=np.percentile(np.abs(X),99.7)*1.25;X=np.tanh(X)*.85
fo=np.ones(N);n=int(.9*SR);fo[-n:]=np.linspace(1,0,n)**1.3;fo[:480]=np.linspace(0,1,480);X*=fo[:,None]
w=wave.open('out/sound.wav','wb');w.setnchannels(2);w.setsampwidth(2);w.setframerate(SR);w.writeframes((X*32767).astype('<i2').tobytes());w.close()
for a in range(0,820,60):print(a,round(20*np.log10(np.sqrt((X[int(a/30*SR):int((a+60)/30*SR)]**2).mean())+1e-9),1),end=' | ')
