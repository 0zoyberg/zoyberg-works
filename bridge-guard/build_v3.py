"""v3 (no sound, no call timer): four AIs on an emergency call watch the real 1940 bridge film. Reactions are scripted."""
import subprocess, numpy as np, wave, sys, functools
from PIL import Image, ImageDraw, ImageFont
W,H,TOP,FH,FPS=1080,1350,78,700,30
HN='/System/Library/Fonts/HelveticaNeue.ttc'; MN='/System/Library/Fonts/Menlo.ttc'
@functools.lru_cache(None)
def F(p,s,i): return ImageFont.truetype(p,s,index=i)
COL={'ChatGPT':(255,107,107),'Claude':(255,164,92),'Gemini':(110,160,255),'Grok':(94,234,190)}
R,Y=(255,85,85),(255,214,90); O,C='OPEN','CLOSED'; G,K,M,X='ChatGPT','Claude','Gemini','Grok'
# lines: speaker, percent, gate, text, seconds (0 = share what is left). speaker None = nobody talks
SC=[
(163.6,169.6,None,[(None,0,O,'4 AIs. One job: close the gate.',1.3),(G,91,O,'Calling 911',1.1),(K,64,O,'Is anyone on it?',1.1),(M,38,O,'Try Google Maps.',1.1),(X,2,O,'10/10, would drive',0)]),
(170.0,177.0,None,[(G,99,C,'Sir, leave the bridge',0),(K,88,C,'Someone go get him',0),(M,52,O,'Walking route found',0),(X,4,O,'He looks calm',0)]),
(177.5,182.7,None,[(G,100,C,'Sir. SIR.',1.4),(K,93,C,'He went back for someone',2.1),(X,3,O,'Absolute legend',0)]),
(183.0,189.4,None,[(G,100,C,'Requesting a helicopter',1.6),(K,100,C,'Nobody told me that',1.4),(M,66,O,'Dog parks near you',1.4),(X,99,C,'WHO LEFT THE DOG',0)]),
(191.0,197.6,None,[(G,100,C,'I said close it',0),(K,100,C,'Please be off it',0),(M,89,O,'Slight delay ahead',0),(X,100,C,'ok this is bad',0)]),
(199.95,209.4,None,[(None,0,C,'. . .',2.3),(G,100,C,'Evacuating Washington',0),(K,100,C,'Is everyone okay?',0),(M,100,C,'Permanently closed',0),(X,100,C,'0/10, would not drive',0)]),
(224.4,231.7,'No people died. One dog did.',[(G,0,C,'Report filed',1.2),(K,0,C,"I'm sorry, Tubby",1.5),(M,0,C,'Bridge removed from Maps',1.5),(X,0,C,'He was a good boy',2.0),(None,0,C,'Call ended',0)]),
]
def grid(step,pts,hw,hh): return [(i*step,2*x-hw,2*y-hh,2*x+hw,2*y+hh) for i,(x,y) in enumerate(pts)]
MAN=[(0,125,245,98),(.2,135,245,70),(.4,140,255,78),(.6,155,285,70),(.8,145,280,80),(1,140,275,70),(1.2,78,213,48),(1.4,65,215,53),(1.6,60,208,48),(1.8,75,235,64),(2,80,240,55),(2.2,70,228,66),(2.4,55,215,54),(2.6,45,208,61),(2.8,15,155,80)]
MAN2=[(3.95,0,105,58),(4.2,0,122,68),(4.4,40,200,45),(4.6,85,250,38),(4.8,145,330,22)]
man=lambda a:[(t,3*x0-8,3*y-12,3*x1+8,3*y+330) for t,x0,x1,y in a]
# scene -> label, colour, first s, last s, keyframes in the 1080x790 picture
BOX={0:[('CAR',Y,0,99,grid(.5,[(250,152),(263,155),(265,172),(253,183),(255,182),(263,165),(250,150),(255,158),(260,173),(255,184),(260,186),(265,172)],50,40))],
1:[('PERSON 2',Y,0,99,grid(.5,[(242,136),(245,137),(244,133),(243,133),(243,132),(242,132),(243,137),(245,136),(246,137),(245,138),(246,138),(246,134),(246,136),(246,136)],30,32)),
   ('PERSON 1',R,0,3.4,[(t,2*x-46,2*y-6,2*x+46,787) for t,x,y in ((0,403,358),(.5,409,362),(1,414,366),(1.5,426,366),(2,427,367),(2.5,434,373),(3,442,373),(3.5,444,375))])],
2:[('STILL ON THE BRIDGE',R,0,2.8,man(MAN)),('STILL ON THE BRIDGE',R,3.95,4.85,man(MAN2))],
3:[('CAR: DOG INSIDE',R,.0,99,grid(.5,[(318,165),(315,150),(313,143),(317,152),(325,160),(320,170),(320,175),(317,165),(317,145),(310,143),(318,150),(325,160),(322,170)],70,52))]}
def lines(k):
    s=SC[k]; T=s[1]-s[0]; z=[l for l in s[3] if not l[4]]; rest=(T-sum(l[4] for l in s[3]))/max(len(z),1); t=0; o=[]
    for l in s[3]: d=l[4] or rest; o.append((t,t+d)+l[:4]); t+=d
    return o
LN=[lines(k) for k in range(len(SC))]
durs=[round((s[1]-s[0])*FPS)/FPS for s in SC]; starts=np.cumsum([0]+durs)
def footage(a,b):
    n=round((b-a)*FPS); w=W*FH*3
    p=subprocess.Popen(['ffmpeg','-v','error','-ss',str(a),'-i','src_1940.mp4','-vf',f'fps={FPS},crop=600:439:20:22,scale={W}:790:flags=lanczos,crop={W}:{FH}:0:90,eq=contrast=1.06','-frames:v',str(n),'-f','rawvideo','-pix_fmt','rgb24','-'],stdout=subprocess.PIPE)
    last=None
    for _ in range(n):
        d=p.stdout.read(w); last=d if len(d)==w else last; yield Image.frombytes('RGB',(W,FH),last)
def boxes(d,k,t):
    for lab,c,a,b,kf in BOX.get(k,[]):
        if not a<=t<=b: continue
        kt=[q[0] for q in kf]; x0,y0,x1,y1=[float(np.interp(t,kt,[q[i] for q in kf])) for i in (1,2,3,4)]
        x0,x1=max(x0,6),min(x1,W-7); y0+=TOP-90; y0=max(y0,TOP+104); y1=min(y1+TOP-90,TOP+FH-5); l=min(34,(x1-x0)//3,(y1-y0)//3)
        for x,y,dx,dy in ((x0,y0,1,1),(x1,y0,-1,1),(x0,y1,1,-1),(x1,y1,-1,-1)):
            d.line((x,y,x+dx*l,y),fill=c,width=5); d.line((x,y,x,y+dy*l),fill=c,width=5)
        f=F(MN,24,1); w=d.textlength(lab,font=f); lx=min(max(x0,8),W-w-24)
        d.rectangle((lx,y0-42,lx+w+16,y0-8),fill=c); d.text((lx+8,y0-39),lab,font=f,fill=(10,10,10))
def ctext(d,cx,y,s,f,c): d.text((cx-d.textlength(s,font=f)/2,y),s,font=f,fill=c)
def frame(img,k,t):
    T=starts[k]+t; ln=LN[k]; j=max(i for i,l in enumerate(ln) if t>=l[0]-1e-6); a,b,who,_,_,txt=ln[j]
    val={n:0 for n in COL}; gate={n:O for n in COL}; left=set()
    for kk in range(k+1):
        for i,l in enumerate(LN[kk]):
            if kk==k and i>j: break
            if l[2]:
                e=1 if (kk,i)!=(k,j) else 1-(1-min((t-a)/.35,1))**3
                val[l[2]]+=(l[3]-val[l[2]])*e; gate[l[2]]=l[4]
                if kk==len(SC)-1 and (kk,i)!=(k,j): left.add(l[2])
    over=k==len(SC)-1 and who is None
    im=Image.new('RGB',(W,H),(14,16,20)); im.paste(img,(0,TOP)); d=ImageDraw.Draw(im)
    if over or int(T*2)%2==0: d.ellipse((30,31,46,47),fill=(120,125,132) if over else (255,70,70))
    d.text((58,22),'CALL ENDED' if over else 'EMERGENCY CALL',font=F(HN,30,1),fill='white')
    boxes(d,k,t)
    s='Bridge camera, 1940 (real footage)'; f=F(HN,22,1); w=d.textlength(s,font=f)
    d.rounded_rectangle((20,TOP+16,44+w,TOP+52),8,fill=(0,0,0)); d.text((32,TOP+21),s,font=f,fill='white')
    if SC[k][2]:
        f=F(HN,48,1); w=d.textlength(SC[k][2],font=f); y=TOP+FH-104
        d.rounded_rectangle(((W-w)/2-26,y,(W+w)/2+26,y+80),12,fill=(0,0,0)); ctext(d,W/2,y+10,SC[k][2],f,'white')
    y=TOP+FH+14; tw=(W-5*14)//4; th=218
    for i,n in enumerate(COL):
        x=14+i*(tw+14); on=n==who; c=COL[n]; cx=x+tw/2; gone=n in left
        fill=(18,20,24) if gone else tuple(18+q//(5 if on else 11) for q in c)
        d.rounded_rectangle((x,y,x+tw,y+th),18,fill=fill,outline=(80,230,120) if on else (45,50,58),width=7 if on else 2)
        ctext(d,cx,y+18,n,F(HN,32,1),(85,90,98) if gone else c)
        if gone: ctext(d,cx,y+88,'left the call',F(HN,30,0),(110,116,124)); continue
        v=round(val[n]); idle=T<LN[0][1+i][0]
        ctext(d,cx,y+54,'–' if idle else f'{v}%',F(HN,74,1),(110,116,124) if idle else R if v>60 else (94,234,190))
        ctext(d,cx,y+141,'danger',F(HN,21,0),(150,160,170))
        cl=gate[n]==C; ctext(d,cx,y+176,'GATE '+gate[n],F(MN,22,1),(255,130,130) if cl else (150,160,170))
    c=COL.get(who,(110,116,124)); y2=y+th+16; d.rounded_rectangle((14,y2,W-14,H-50),18,fill=tuple(q//7+10 for q in c))
    if who:
        f=F(HN,32,1); s=who+' says:'; d.text((44,y2+22),s,font=f,fill=c); x=58+d.textlength(s,font=f)
        for i in range(6):   # voice level
            h=4+13*abs(np.sin(T*9+i*1.7)*np.sin(T*5.3+i)); d.rounded_rectangle((x+i*11,y2+42-h,x+i*11+6,y2+42+h),3,fill=c)
    f=F(HN,84,1)
    while d.textlength(txt,font=f)>W-90: f=F(HN,f.size-2,1)
    up=round(14*(1-min((t-a)/.12,1))); ctext(d,W/2,y2+(88 if who else 78)+(84-f.size)//2+up,txt,f,'white')
    f=F(MN,22,0); d.text((20,H-34),'scripted reactions',font=f,fill=(165,173,182)); s='@0ai_zoyberg'; d.text((W-20-d.textlength(s,font=f),H-34),s,font=f,fill=(165,173,182))
    return im
def sound():
    sr=48000; L=int(starts[-1]*sr); rng=np.random.default_rng(7); t=np.arange(L)/sr
    def band(n,lo,hi):
        X=np.fft.rfft(rng.standard_normal(n)); f=np.fft.rfftfreq(n,1/sr); X*=np.exp(-((np.log2((f+1)/np.sqrt(lo*hi)))/np.log2(hi/lo)*1.6)**2); x=np.fft.irfft(X,n); return x/np.abs(x).max()
    gust=0.55+0.3*np.sin(2*np.pi*t/5.3)+0.15*np.sin(2*np.pi*t/2.1+1); end=starts[6]
    a=(band(L,120,700)*.30+band(L,900,2600)*gust*.06)*gust*np.where(t>end,np.exp(-(t-end)*1.2)*.8+.2,1)
    def add(x,at): i=int(at*sr); n=min(len(x),L-i); a[i:i+n]+=x[:n]
    def tone(fs,dur,dec,g): n=int(dur*sr); u=np.arange(n)/sr; return sum(np.sin(2*np.pi*f*u) for f in fs)*np.exp(-u*dec)*np.minimum(1,u*400)*np.minimum(1,(dur-u)*200)*g
    n=int(1.0*sr); u=np.arange(n)/sr; add((np.sin(2*np.pi*440*u)+np.sin(2*np.pi*480*u))*(np.sin(2*np.pi*10*u)>-.2)*np.minimum(1,u*200)*np.minimum(1,(1-u)*60)*.20,.05)   # ring
    for c in np.arange(1.6,starts[5]-.5,2.4):
        n=int(1.7*sr); u=np.arange(n)/sr; f0=rng.uniform(62,95); ph=2*np.pi*np.cumsum(f0*(1+.18*np.sin(2*np.pi*.6*u))+6*np.sin(2*np.pi*23*u))/sr
        add(sum(np.sin(ph*m)/m for m in (1,2.76,5.4))*np.sin(np.pi*u/1.7)**2*(.05+.09*c/starts[5]),c)
    c=starts[5]; n=int(7*sr); u=np.arange(n)/sr
    add(band(n,35,160)*np.exp(-u*.7)*(1-np.exp(-u*18))*.95,c); add(band(n,400,5000)*np.exp(-((u-1.6)/1.3)**2)*.32,c)
    P={G:(660,),K:(523,),M:(587,),X:(784,)}
    for k,ln in enumerate(LN):
        for i,l in enumerate(ln):
            at=starts[k]+l[0]
            if l[2]: add(tone((1175,1568) if (k,l[2])==(3,X) else P[l[2]],.13,28,.24),at)
            if k==6 and i>0: add(tone((480,),.12,4,.16),at-.10 if i<5 else at); 
    for i in range(3): add(tone((480,620),.18,1,.09),starts[6]+LN[6][-1][0]+.1+i*.36)   # hang-up
    n=int(6*sr); u=np.arange(n)/sr
    for f,dl in ((220,0),(261.6,.5),(329.6,1.0)): add(np.sin(2*np.pi*f*u)*np.exp(-u*.6)*(1-np.exp(-u*9))*.10,starts[6]+dl)
    a[-int(.3*sr):]*=np.linspace(1,0,int(.3*sr)); a=np.tanh(a*1.2); a/=np.abs(a).max()/.89
    with wave.open('out/audio-v2.wav','wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((a*32767).astype('<i2').tobytes())
if __name__=='__main__':
    out=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-an','-c:v','libx264','-crf','17','-preset','medium','-pix_fmt','yuv420p','-movflags','+faststart','-map_metadata','-1','out/bridge-guard-v3.mp4'],stdin=subprocess.PIPE)
    for k,s in enumerate(SC):
        for j,img in enumerate(footage(s[0],s[1])): out.stdin.write(frame(img,k,j/FPS).tobytes())
    out.stdin.close(); print('ffmpeg',out.wait(),'dur',starts[-1])
