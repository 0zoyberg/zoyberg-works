"""Final film: python film.py still 0,130,... | python film.py seg a b out.mp4"""
from scene import *
import sys,subprocess,os
from PIL import Image,ImageDraw,ImageFont
from functools import lru_cache
S_=.75;OW,OH,SS=1350,1080,2;BL_DIR=os.environ.get('BL','out/bl');OSC=1.10;NF=820;END=os.environ.get('END','REBUILT')
HN='/System/Library/Fonts/HelveticaNeue.ttc'
@lru_cache(None)
def F(s,i=0):return ImageFont.truetype(HN,int(s*SS),index=i)
GR,RD,YL,BLU,WH=(94,255,160),(255,82,82),(255,210,70),(140,200,255),(255,255,255)
def ez(t,a,b):
    u=float(np.clip((t-a)/(b-a),0,1));return u*u*(3-2*u)
off=lambda n:500*ez(n,455,650)
# ---- undistort map for the Blender render
xx,yy=np.meshgrid(np.arange(1920,dtype=np.float32),np.arange(1080,dtype=np.float32));U=cv2.undistortPoints(np.stack([xx/S_,yy/S_],-1).reshape(-1,1,2).astype(np.float64),K,DD).reshape(1080,1920,2);fr_=f*S_/OSC
MX=(960+U[...,0]*fr_).astype(np.float32);MY=(540+U[...,1]*fr_).astype(np.float32)
def polyXZ(P,Y,n,sub=6):
    Q=[]
    for a,b in zip(P,P[1:]+P[:1]):
        for t in np.linspace(0,1,sub,endpoint=False):Q.append((a[0]+(b[0]-a[0])*t,Y,a[1]+(b[1]-a[1])*t))
    q,z=proj(Q,n);return (q*S_,z.min())
def fillp(q):
    m=np.zeros((1080,1920),np.float32);cv2.fillPoly(m,[np.int32(np.clip(q,-9000,9000)*16)],1.,cv2.LINE_AA,4);return m
# ---- windows on plane y=.33
WP={'w1':[(40,975),(20,900),(330,150),(395,100),(475,185),(565,325),(612,465),(612,625),(568,725),(497,1022)],'w2':[(1288,740),(1324,682),(1375,668),(1430,735),(1482,845),(1514,1000),(1512,1230),(1305,1200)],'w3':[(1586,850),(1620,815),(1678,915),(1713,1050),(1724,1215),(1632,1192)]}
WX={k:[tuple(on(p,0,.33)[[0,2]]) for p in v] for k,v in WP.items()}
for k,v in WX.items(): # grow the pane behind the stone; the brightness key trims it
    a=np.array(v);c_=(a.max(0)+a.min(0))/2;h_=(a.max(0)-a.min(0))/2;g_=(.10 if k=='w1' else .30);WX[k]=[(p[0]-({'w1':0,'w2':1.1,'w3':2.4}[k] if p[0]<c_[0] else 0),p[1]-(.7 if k=='w3' and p[1]<c_[1] else 0)) for p in c_+(a-c_)*(1+g_/h_)]
def glass(x0,x1,z0,z1,lights,seed):
    r=np.random.default_rng(seed);D=150;w,h=int((x1-x0)*D),int((z1-z0)*D);im=Image.new('RGB',(w,h),(20,24,60));d=ImageDraw.Draw(im);lw=w/lights
    blues=[(24,52,150),(32,72,180),(18,38,118),(44,96,200),(30,60,160)];rub=[(150,18,26),(178,30,34),(120,12,22)];acc=[(232,178,62),(238,214,150),(40,120,84),(226,226,214)]
    q=lw/3.2
    for j in range(-1,int(h/q)+2):
        for i in range(-1,int(w/q)*1+2):
            cx,cy=(i+(j%2)*.5)*q,j*q*.62;c=blues[r.integers(5)] if r.random()>.16 else acc[r.integers(4)];c=tuple(int(v*r.uniform(.82,1.15)) for v in c);d.polygon([(cx,cy-q*.62),(cx+q*.5,cy),(cx,cy+q*.62),(cx-q*.5,cy)],fill=c,outline=(12,12,14))
    for i in range(lights):
        a=i*lw;b=a+lw
        for y in np.arange(0,h,lw*.22): # ruby and gold borders
            for s in (a+lw*.10,b-lw*.20):d.rectangle([s,y,s+lw*.10,y+lw*.22],fill=(rub if int(y/(lw*.22))%3 else acc[:2])[r.integers(2)],outline=(12,12,14))
        y=lw*(.7+.45*(i%2))
        while y<h:
            c=(a+b)/2;R=lw*.31;e=lambda rr,f_,cx=c,cy=y:d.ellipse([cx-rr,cy-rr,cx+rr,cy+rr],fill=f_,outline=(12,12,14),width=2)
            e(R*1.12,acc[0]);e(R*.95,rub[(i+int(y))%3]);e(R*.66,(30,64,170))
            for k in range(6):t=k*np.pi/3+i;e(R*.2,(236,220,170),c+R*.43*np.cos(t),y+R*.43*np.sin(t))
            e(R*.27,acc[3]);y+=lw*1.55
    return cv2.cvtColor(np.asarray(im),cv2.COLOR_RGB2BGR).astype(np.float32)
GL={}
for k,nl,sd,t0,t1 in (('w1',5,3,4,52),('w2',6,5,40,84),('w3',4,9,58,98)):
    P=np.array(WX[k]);x0,z0=P.min(0);x1,z1=P.max(0);GL[k]=(glass(x0,x1,z0,z1,nl,sd),(x0,x1,z0,z1),t0,t1)
# ---- door opening on plane y=1
DO=[(-.62,-.12),(-.66,2.0),(-.68,4.9),(-.45,6.05),(.05,6.95),(.75,7.55),(1.6,7.95),(2.5,7.62),(3.35,6.85),(4.02,5.9),(4.42,4.75),(4.52,3.6),(4.60,-.12)]
GT,_g=vline([((617,900),240),((600,1000),240),((400,760),330),((370,880),330),((205,690),400),((155,830),400)])
LE,_e=vline([((788,1175),0),((784,1215),0),((800,1000),0),((197,1000),180),((192,1080),180),((205,960),180)])
ST={100:(474,887,658,915),140:(269,858,608,910),170:(147,847,585,901),210:(0,813,504,884),250:(0,815,439,875),290:(0,831,348,872),330:(0,821,250,854),370:(0,838,155,852)}
def front(P,n):
    u,z=proj(P,n);return u[z>.6]*S_
def _ref(n,x):u=front([(X,1.,-.1) for X in np.linspace(-6,9,90)],n);k=(u[-1,1]-u[-8,1])/(u[-1,0]-u[-8,0]);return np.interp(x,u[:,0],u[:,1]) if x<=u[-1,0] else u[-1,1]+k*(x-u[-1,0])
RS=np.array([*[(n,a[1]+(300-a[0])*k-_ref(n,300),k) for n,a in ST.items() for k in [(a[3]-a[1])/(a[2]-a[0])]],(420,-30,.09)])
def step(n):
    x=np.linspace(-300,1000,14)
    if n>=370:return x,np.interp(n,[370,410],[838,829])+x*.09
    y=_ref(n,300)+np.interp(n,RS[:,0],RS[:,1]);return x,y+(x-300)*np.interp(n,RS[:,0],RS[:,2])
def seg_mask(n,segs,r,wide):
    m=np.zeros((1080,1920),np.uint8)
    for a,b in segs:
        P=np.linspace(a,b,30);u,z=proj(P,n)
        for i in range(29):
            if z[i]>1.2 and z[i+1]>1.2 and np.abs(u[i:i+2]).max()<6000:
                w=max(2,int(round(2*r*f*S_/z[i]+wide)));cv2.line(m,tuple(np.int32(u[i]*S_*16)),tuple(np.int32(u[i+1]*S_*16)),255,w,cv2.LINE_AA,4)
    return m.astype(np.float32)/255
A3b=None
def plate(n,fr0):
    fr=fr0.astype(np.float32);lum=fr.mean(2);out=fr.copy();glow=np.zeros_like(fr);br=np.clip((cv2.GaussianBlur(lum,(0,0),.6)-128)/40,0,1)
    # stained glass
    pl,z=proj([(PV[0],PV[1],zz) for zz in np.linspace(-4,16,20)],n);pm=np.ones((1080,1920),np.float32)
    if (z>.5).all():cv2.fillPoly(pm,[np.int32(np.vstack([pl*S_+[-5,0],[[pl[-1,0]*S_-5,-4000],[9000,-4000],[9000,5000],[pl[0,0]*S_-5,5000]]]).clip(-9000,9000))],0.)
    rg=1. if n>=250 else (1-np.clip(seg_mask(n,R3,.04,3),0,1) if n>230 else 1.);gu=np.zeros((1080,1920),np.float32)
    if n<560:
        for k,(tx,(x0,x1,z0,z1),t0,t1) in GL.items():
            p=ez(n,t0,t1)
            if p<=0:continue
            q,zm=polyXZ(WX[k],.33,n)
            if zm<1 or q[:,0].max()<0:continue
            m=fillp(q)*br*pm*rg;c,zc=proj([(x0,.33,z1),(x1,.33,z1),(x1,.33,z0),(x0,.33,z0)],n)
            if zc.min()<1:continue
            h,w=tx.shape[:2];M=cv2.getPerspectiveTransform(np.float32([[0,0],[w,0],[w,h],[0,h]]),np.float32(c*S_));g=cv2.warpPerspective(tx,M,(1920,1080),flags=cv2.INTER_AREA)
            yy_=np.repeat((np.arange(h,dtype=np.float32)/h)[:,None],w,1);e=yy_-(1-p*1.1);rv=cv2.warpPerspective(np.clip(e/.03,0,1),M,(1920,1080));ed=cv2.warpPerspective(np.exp(-(e/.025)**2),M,(1920,1080))*m*(p<1)
            m=m*rv;al=(m*.95)[...,None];gu=np.maximum(gu,m);out=out*(1-al)+g*1.5*al;glow+=g*al*.9+ed[...,None]*np.array([150,230,255])
    if 250<=n<520: # railings redrawn over the glass
        gu=cv2.GaussianBlur(cv2.dilate(gu,np.ones((5,5))),(0,0),1)
        for S4 in (RR[3],RR[2]):
            for part,rad,col_ in ((S4[5:]+S4[4:5],.024,(120,108,98)),(S4[:4],.030,(205,188,172))):
                m_=(seg_mask(n,part,rad,0)*gu)[...,None];out=out*(1-m_)+np.array(col_)*m_;glow*=1-m_
    B=f'{BL_DIR}/{n:04d}.png'
    if os.path.exists(B):
        R=cv2.imread(B,-1).astype(np.float32);R[...,:3]*=R[...,3:]/255;R=cv2.remap(R,MX,MY,cv2.INTER_LINEAR,borderValue=0);ra=R[...,3]/255;rc=R[...,:3]
        # split door / roof by the parapet line
        q,z=polyXZ(DO,1.,n)
        if n<485 and z>.3 and q[:,0].max()>0:
            le,lz=proj([(LE[0],LE[1],zz) for zz in np.linspace(-1,9,12)],n);le=le*S_
            lm=np.ones((1080,1920),np.float32);cv2.fillPoly(lm,[np.int32(np.vstack([le,[[-9000,le[-1,1]],[-9000,le[0,1]]]]).clip(-9000,9000))],0.)
            if n>300:lm[:]=1
            hi,_=polyXZ([(x+(.35 if x>1.6 else -.35),z_+(.45 if z_>4 else 0)) for x,z_ in DO],1.,n);wide=fillp(hi);brs=np.clip((lum-112)/45,0,1)
            ge,gz=proj([(GT[0],GT[1],zz) for zz in np.linspace(-.5,4,12)],n);tq=front([(x,1.,3.1) for x in np.linspace(-1.4,4.9,60)],n);tq=np.vstack([[[-600,min(tq[0,1],300)]],tq]) if n>330 else tq;xb,yb=step(n);bq=np.stack([xb,yb],1)[::-1];low=fillp(np.vstack([tq,bq]))*lm
            if gz.min()>1:
                ge=ge*S_;gm=np.zeros((1080,1920),np.float32);cv2.fillPoly(gm,[np.int32(np.vstack([ge,[[-9000,ge[-1,1]],[-9000,ge[0,1]]]]).clip(-9000,9000))],1.);low=low*gm
            clip=np.maximum(low,wide*brs)
            fm=cv2.dilate(wide,np.ones((25,25)))*np.clip((150-lum)/30,0,1);tb=np.minimum(out[...,0],np.maximum(out[...,1],out[...,2])*1.02+3);out[...,0]+=(tb-out[...,0])*fm # purple fringe
            clip=cv2.GaussianBlur(clip,(0,0),.7)
            a=(ra*clip)[...,None];cc=rc/np.maximum(ra,1e-3)[...,None];cc=cc*np.array([.86,.80,.78]);
            for S4 in [r for r,e_ in zip(RR,(190,330,440,0)) if n<e_][::-1]: # rails redrawn in front of the door, back to front
                for part,rad,col_ in ((S4[5:]+S4[4:5],.024,(50,45,42)),(S4[:4],.030,(98,86,74))):
                    m_=seg_mask(n,part,rad,0)[...,None];cc=cc*(1-m_)+np.array(col_)*m_
                m_=seg_mask(n,[(p+[0,0,.022],q_+[0,0,.022]) for p,q_ in S4[:4]],.009,0)[...,None]*.7;cc=cc*(1-m_)+np.array((178,160,140))*m_
            out=out*(1-a)+cc*a;dz=wide
        else:dz=np.zeros((1080,1920),np.float32)
        b_,g_,r_=fr[...,0],fr[...,1],fr[...,2];sky=np.clip((b_-r_-28)/22,0,1)*np.clip((lum-95)/30,0,1)
        q,z=proj([(x,-.2,12.75) for x in np.linspace(12.5,21,30)],n);ab=np.zeros((1080,1920),np.float32);v=(z>1)
        if v.sum()>3 and n<440:
            L=q[v]*S_;cv2.fillPoly(ab,[np.int32(np.vstack([L,[[L[-1,0]+400,-3000],[L[0,0],-3000]]]).clip(-9000,9000))],1.)
        k=np.maximum(sky,ab)*pm*(1-dz);k=cv2.GaussianBlur(k,(0,0),.6);a=(ra*k)[...,None];cc=rc/np.maximum(ra,1e-3)[...,None];cc=cc*.93+np.array([26,18,12]);out=out*(1-a)+cc*a
        lit=np.clip((cc[...,2]-205)/50,0,1)[...,None]*a;glow+=cc*lit*.8
    out=out+cv2.GaussianBlur(glow,(0,0),9)*.30+cv2.GaussianBlur(glow,(0,0),30)*.22
    for t0,t1,d_ in SC:
        if t0<=n<t1:
            u=(n-t0)/(t1-t0);X=-200+2320*(u if d_>0 else 1-u);g=np.exp(-((xx-X)*d_/((170 if True else 1)))**2)*((xx-X)*d_<0)+np.exp(-((xx-X)/5)**2)*.5
            e=cv2.cvtColor(fr0,cv2.COLOR_BGR2GRAY);e=cv2.Canny(cv2.GaussianBlur(e,(0,0),1.2),45,110).astype(np.float32)/255;e=np.minimum(1,cv2.GaussianBlur(e,(0,0),.8)*1.6+cv2.GaussianBlur(e,(0,0),5)*1.3)
            out=out+(e*g*.95+g*.07)[...,None]*np.array([190,255,120])
    return np.clip(out,0,255)
SC=((0,34,1),(452,520,1),(566,640,-1))
PV,_=vline([((1680,20),0),((1720,200),0),((1770,400),0),((1820,600),0),((1865,800),0),((1567,20),180),((1605,200),180),((1645,420),180),((1700,900),180)])
SP=on((1590,300),0,20.4);
def trk(n,A):
    a=np.array(A,float);return np.array([np.interp(n,a[:,0],a[:,1]),np.interp(n,a[:,0],a[:,2])])
RU=[(480,1458,560),(560,1101,613),(620,809,503),(660,678,440)]
HT=[(660,1084,412),(700,1025,361),(740,995,266),(780,972,222),(819,953,222)];CH=[(620,1790,446),(660,1664,437),(700,1594,406),(740,1569,319),(780,1552,249),(819,1539,228)]
def hud(n,im):
    o=off(n);ov=Image.new('RGBA',(OW*SS,OH*SS),(0,0,0,0));d=ImageDraw.Draw(ov)
    def P(X):
        if isinstance(X,list):q=trk(n,X);return (q-[o,0])*SS,9.
        q,z=proj([X],n);return (q[0]*S_-[o,0])*SS,z[0]
    col=lambda c,a,z=255:(*c,int(z*a))
    def tag(X,of,a,b,bc,t0,t1,dot=True):
        al=ez(n,t0,t0+9)*(1-ez(n,t1,t1+9))
        if al<=0:return
        (x0,y0),z=P(X)
        if z<1 or x0<-60*SS or x0>(OW+20)*SS:return
        fa,fb=F(26,10),F(26);wa=d.textlength(a,fa);w=wa+d.textlength(b,fb)+40*SS;h=44*SS;gx=ez(n,t0,t0+14)
        x=np.clip(x0+of[0]*SS-w/2,20*SS,OW*SS-w-20*SS);y=np.clip(y0+of[1]*SS-h/2,(96 if x+w>1080*SS else 20)*SS,880*SS);lx=np.clip(x0,x+14*SS,x+w-14*SS);y1=y+h if y0>y else y
        d.line([(x0,y0),(x0+(lx-x0)*gx,y0+(y1-y0)*gx)],fill=col(WH,al,225),width=2*SS);r=5.5*SS;d.ellipse([x0-r,y0-r,x0+r,y0+r],outline=col(WH,al),width=2*SS)
        d.rounded_rectangle([x,y,x+w,y+h],9*SS,fill=col((18,27,36),al,215));d.text((x+15*SS,y+h/2),a,font=fa,fill=col(WH,al),anchor='lm');d.text((x+wa+25*SS,y+h/2),b,font=fb,fill=col(bc,al),anchor='lm')
    def pill(X,of,s_,c,fg,t0,t1,sz=28,line=None):
        al=ez(n,t0,t0+8)*(1-ez(n,t1,t1+8))
        if al<=0:return
        (x,y),z=P(X)
        if z<1:return
        fo=F(sz,1);w=d.textlength(s_,fo)/2+16*SS;h=sz*.84*SS;x0,y0=x,y;x=np.clip(x+of[0]*SS,w+20*SS,OW*SS-w-20*SS);y=max(y+of[1]*SS,h+18*SS)
        if line:d.line([(x0,y0),(x,y)],fill=col(c,al),width=3*SS)
        d.rounded_rectangle([x-w,y-h,x+w,y+h],9*SS,fill=col(c,al,250));d.text((x,y),s_,font=fo,fill=col(fg,al),anchor='mm')
    # door outline while it is missing
    al=1-ez(n,74,90)
    if al>0:
        q,z=polyXZ(DO,1.,n,8);q=[tuple((p-[o,0])*SS) for p in q];q=q[8*4+3:];L=[]
        for a,b in zip(q,q[1:]):
            k=max(1,int(np.hypot(b[0]-a[0],b[1]-a[1])/(3*SS)));L+=[(a[0]+(b[0]-a[0])*j/k,a[1]+(b[1]-a[1])*j/k) for j in range(k)]
        ph=int(n*.35)%9
        for j in range(-ph,len(L)-5,9):
            if j>=0:d.line(L[j:j+6],fill=col(YL,al),width=int(3.5*SS))
    pill((1.93,1,4.6),(0,0),'Doors: missing',YL,(40,30,0),-20,74)
    rl=ez(n,20,28)*(1-ez(n,150,162))
    if rl>0:
        q,z=proj([(x,-.3,11.9) for x in np.linspace(-1,20,20)],n);q=(q*S_-[o,0])*SS;e=max(2,int(20*ez(n,20,42)));d.line([tuple(p) for p in q[:e]],fill=col(RD,rl),width=5*SS,joint='curve')
    pill((8.,-.3,12.2),(70,-120),'Roof: not found',RD,WH,24,150,30,True)
    tag(on((500,345),0,.33),(60,-110),'Glass shards','still here',BLU,-20,74);tag(SP,(-150,-20),'Spire','survived 1940',BLU,166,300)
    tag((9.8,.33,5.4),(30,-265),'Glass','put back',GR,78,360)
    tag((3.0,.95,6.0),(150,-150),'Oak doors','12 planks',GR,176,330)
    import math
    laid=int(np.clip((n-202)/112,0,1)**1.0*2343);tag((11.5,1.8,15.),(10,-150),'Roof',f'{laid:,} slates',GR,206,430)
    tag(RU,(-60,-150),'Old walls','kept as a memorial',BLU,508,650);tag(HT,(-215,40),'Holy Trinity Church','survived 1940',BLU,668,2000);tag(CH,(-40,-190),'New cathedral','opened 1962',GR,684,2000)
    # corner
    d.rounded_rectangle([1096*SS,18*SS,1332*SS,80*SS],13*SS,fill=(14,22,30,165));pu=.65+.35*math.sin(n/7);r=11*SS;d.ellipse([(1129-11)*SS,38*SS,(1129+11)*SS,60*SS],fill=col(GR,pu));d.text((1150*SS,49*SS),'Opus 5.6',font=F(38,1),fill='white',anchor='lm')
    # year block
    grd=Image.linear_gradient('L').resize((OW*SS,250*SS)).point(lambda v:int(v*.62));sh=Image.new('RGBA',grd.size,(6,10,16,255));sh.putalpha(grd);bs=Image.new('RGBA',ov.size,(0,0,0,0));bs.paste(sh,(0,(OH-250)*SS));ov=Image.alpha_composite(bs,ov);d=ImageDraw.Draw(ov)
    if n<672:yr,wd='1940','bombed'
    else:yr=str(int(round(1940+22*ez(n,672,706))));wd=('rebuilt next door' if END=='PASSED' else 'new one next door') if n>700 else ''
    if n>=600 and n<672:wd='survived'
    fy=F(92,7);d.text((44*SS,1000*SS),yr,font=fy,fill='white',anchor='ls');d.text((44*SS+d.textlength(yr,fy)+16*SS,1000*SS),wd,font=F(31),fill='white',anchor='ls')
    k=sum(n>=t for t in (98,188,322,632,694));s_=f'Architecture exam: {k} of 5';d.text((46*SS,1046*SS),s_,font=F(29,10),fill=GR if k==5 else BLU,anchor='ls');x=46*SS+d.textlength(s_,F(29,10))+18*SS
    for i in range(5):d.rounded_rectangle([x+i*30*SS,1028*SS,x+i*30*SS+22*SS,1040*SS],6*SS,fill=col(GR if i<k else WH,1,255 if i<k else 80))
    if n>=716:
        e=ez(n,716,726);fo=F(46*(1.5-.5*e),1);t=END;X,Y=x+(5*30+(112 if END=='PASSED' else 122))*SS,1034*SS;d.text((X,Y),t,font=fo,fill=col(GR,e),anchor='mm')
    d.text((1306*SS,1046*SS),'concept',font=F(23),fill=(255,255,255,190),anchor='rs')
    return Image.alpha_composite(im.convert('RGBA'),ov.resize((OW,OH),Image.LANCZOS)).convert('RGB')
def frame(n,fr):
    p=plate(n,fr);o=off(n);M=np.float32([[1,0,-o],[0,1,0]]);p=cv2.warpAffine(p,M,(OW,OH),flags=cv2.INTER_LINEAR).clip(0,255).astype(np.uint8);return hud(n,Image.fromarray(cv2.cvtColor(p,cv2.COLOR_BGR2RGB)))
def reader(a,b):
    p=subprocess.Popen(['ffmpeg','-v','error','-ss',f'{a/30:.4f}','-i','src/coventry-1440.mp4','-frames:v',str(b-a),'-vf','scale=1920:1080:flags=lanczos','-f','rawvideo','-pix_fmt','bgr24','-'],stdout=subprocess.PIPE)
    for n in range(a,b):yield n,np.frombuffer(p.stdout.read(1920*1080*3),np.uint8).reshape(1080,1920,3)
if __name__=='__main__':
    if sys.argv[1]=='still':
        for n in map(int,sys.argv[2].split(',')):
            for i,fr in reader(n,n+1):frame(i,fr).save(f'{sys.argv[3]}/s{n:03d}.png')
    else:
        a,b=int(sys.argv[2]),int(sys.argv[3]);cv2.setNumThreads(2)
        o=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{OW}x{OH}','-r','30','-i','-','-c:v','libx264','-crf','10','-preset','veryfast','-pix_fmt','yuv420p',sys.argv[4]],stdin=subprocess.PIPE)
        for i,fr in reader(a,b):o.stdin.write(frame(i,fr).tobytes())
        o.stdin.close();o.wait()
