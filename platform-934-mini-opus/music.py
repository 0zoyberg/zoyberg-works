import numpy as np, wave, sys
SR=48000; D=15.0; N=int(SR*D); L=np.zeros(N+SR*4); R=np.zeros(N+SR*4); rng=np.random.default_rng(7)
hz=lambda m:440*2**((m-69)/12)
def add(t,s,g,p=0.):
    i=int(t*SR); L[i:i+len(s)]+=s*g*np.sqrt((1-p)/2); R[i:i+len(s)]+=s*g*np.sqrt((1+p)/2)
def cel(m,d=1.6):
    t=np.arange(int(SR*d))/SR; f=hz(m)
    return (np.sin(2*np.pi*f*t)*np.exp(-3.2*t)+.35*np.sin(2*np.pi*2*f*t)*np.exp(-5*t)+.22*np.sin(2*np.pi*4*f*t)*np.exp(-9*t)+.08*np.sin(2*np.pi*6.3*f*t)*np.exp(-22*t))*np.minimum(1,t/.002)*np.minimum(1,(d-t)/.1)
def pizz(m,d=.6):
    t=np.arange(int(SR*d))/SR; f=hz(m)
    return sum(np.sin(2*np.pi*f*k*t)/k**1.3*np.exp(-(7+3*k)*t) for k in range(1,7))*np.minimum(1,t/.003)
def strs(m,d):
    t=np.arange(int(SR*d))/SR; f=hz(m); s=0
    for det in(-.004,0,.0035):
        ph=2*np.pi*f*(1+det)*t+.6*np.sin(2*np.pi*5.1*t+det*900)*.5
        s=s+sum(np.sin(k*ph)/k**1.9 for k in range(1,7))
    return s*np.minimum(1,t/.7)*np.minimum(1,(d-t)/.9)
def sleigh():
    t=np.arange(int(SR*.16))/SR
    return sum(np.sin(2*np.pi*f*t+rng.random()*6) for f in rng.uniform(5200,9800,9))/9*np.exp(-26*t)
u=.13; bar=8*u; t0=.05
# Tchaikovsky, Dance of the Sugar Plum Fairy (public domain), own synthesis
mel=[(0,1,91),(1,1,88),(2,2,91),(4,2,90),(6,2,87),(8,2,88),(10,1,86),(11,1,86),(12,2,86),(14,1,85),(15,1,85),(16,2,85),(18,1,84),(19,1,84),(20,2,84),(22,1,83),(23,1,88),(24,1,84),(25,1,88),(26,3,83)]
start=t0+bar*1.75
for r in range(3):
    b=start+r*32*u
    if b>D-1: break
    for a,d,m in mel:
        x=b+a*u
        if x>13.6: break
        add(x,cel(m),.30,.15); 
        if r: add(x,cel(m-12),.16,-.25)
low=[40,40,40,40,38,37,36,35]
k=0; x=t0
while x<13.4:
    c=[52,55,59] if (k//2)%8<4 else [51,54,59]
    if k%2==0: add(x,pizz(low[(k//2)%8]+0),.30,-.1)
    else:
        for m in c: add(x,pizz(m+12),.085,.2)
    add(x,sleigh(),.05 if k%2 else .09,.35)
    x+=2*u*2/2; k+=1
for a,ch,d in((0,[52,59,64],5),(4.2,[52,55,64,71],5),(8.4,[48,55,64,72],3.4),(11.2,[47,54,63,71],2.6),(13.2,[52,59,64,71,76],2.4)):
    for m in ch: add(a,strs(m,d),.030,rng.uniform(-.5,.5))
for i,m in enumerate([76,79,83,88,91,95,100]): add(13.25+i*.055,cel(m,2),.2,-.4+i*.13)
# hall reverb
n=int(SR*2.0); tt=np.arange(n)/SR
def rev(s):
    ir=rng.standard_normal(n)*np.exp(-3.1*tt); ir[1:]=.5*(ir[1:]+ir[:-1]); ir/=np.sqrt((ir**2).sum())
    M=len(s)+n; return np.fft.irfft(np.fft.rfft(s,M)*np.fft.rfft(ir,M),M)[:len(s)]
o=np.stack([L+.30*rev(L),R+.30*rev(R)],1)[:N]
f=np.ones(N); q=int(SR*.35); f[-q:]=np.linspace(1,0,q); o*=f[:,None]; o=np.tanh(o/np.abs(o).max()*1.25)*.8
w=wave.open(sys.argv[1],'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((o*32767).astype('<i2').tobytes())
