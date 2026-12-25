"""Step 3f: the living room around the model: table, window, tree, candles, a few modelling tools. All seen out of focus."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
WX0,WX1,WZ0,WZ1,WY=-112,-14,14,128,325
def table():
    m=MB(601); r=np.random.default_rng(1); y=-190
    while y<170: w=min(r.uniform(13,17),170-y); x=-150-r.uniform(0,60); 
    # planks with staggered joints
    return m
def table():
    m=MB(601); r=np.random.default_rng(1); e=[-190.]
    while e[-1]<169: e.append(min(e[-1]+r.uniform(12.5,17),170))
    for a,b in zip(e[:-1],e[1:]):
        x=-150.
        while x<149: l=min(r.uniform(90,170),150-x); m.bb(x+.02,x+l-.02,a+.025,b-.025,-4.6,-1.6+r.uniform(-.006,0),'tablewood',.06); x+=l
    return m
def branch(seed):
    m=MB(seed); r=np.random.default_rng(seed); m.tube([(0,0,0),(0,14,-1.2),(0,30,-1)],.5,'bark',5)
    for i in range(34):
        t=(i+1)/35; s=1 if i%2 else -1; p=np.array((0,30*t,-1.2*math.sin(t*3))); a=r.uniform(.6,1.0); l=(1-t)*13+4; d=np.array((s*math.sin(a),math.cos(a),r.uniform(-.25,.2))); tip=p+d*l
        for k in range(15):
            q=p+d*l*(k+.5)/15; n=d*1.2+r.normal(0,1.1,3); n/=np.linalg.norm(n); n*=r.uniform(1.8,3.0); w=np.cross(n,(0,0,1)); w=w/(np.linalg.norm(w)+1e-6)*.20; m.add([q-w,q+w,q+n],[(0,1,2)],'needles')
    return m
def window():
    m=MB(603); y=WY; W='white'
    m.bb(WX0-9,WX0,y-3,y+4,WZ0-8,WZ1+9,W,.6); m.bb(WX1,WX1+9,y-3,y+4,WZ0-8,WZ1+9,W,.6); m.bb(WX0-9,WX1+9,y-3,y+4,WZ1,WZ1+9,W,.6); m.bb(WX0-13,WX1+13,y-10,y+4,WZ0-8,WZ0-2,W,.8)
    cx=(WX0+WX1)/2; m.bb(cx-2.4,cx+2.4,y-1,y+3,WZ0-2,WZ1,W,.4)
    for x in((WX0+cx)/2,(WX1+cx)/2): m.bb(x-1,x+1,y,y+2.4,WZ0-2,WZ1,W,.3)
    for k in(1,2,3): z=WZ0+(WZ1-WZ0)*k/4; m.bb(WX0,WX1,y,y+2.4,z-1,z+1,W,.3)
    m.bb(WX0,WX1,y+3,y+3.4,WZ0-2,WZ1,'roomglass',.05)
    # snow heaped on the outer sill and in the corners of the panes
    X=np.arange(WX0,WX1+1,2.);Y=np.arange(y+4,y+16,2.); gx,gy=np.meshgrid(X,Y,indexing='ij'); q=np.stack([gx.ravel()*.05,gy.ravel()*.05,gx.ravel()*0],1); Z=(WZ0+3+5*fbm(q,3)).reshape(gx.shape); m.add(np.stack([gx.ravel(),gy.ravel(),Z.ravel()],1),[(i*len(Y)+j,(i+1)*len(Y)+j,(i+1)*len(Y)+j+1,i*len(Y)+j+1) for i in range(len(X)-1) for j in range(len(Y)-1)],'snow')
    return m
def curtains():
    m=MB(604)
    for a,b in((WX0-34,WX0+10),(WX1-10,WX1+34)):
        n=90; u=np.linspace(0,1,n); x=a+(b-a)*u; f=np.sin(u*50+np.sin(u*9)*2)*3.4; v=[];zs=(-75,20,80,142)
        for i,z in enumerate(zs): v+=[(p+(0 if i<1 else 0),WY-14+g*(.8+.1*i),z) for p,g in zip(x,f)]
        m.add(v,[(i*n+j,i*n+j+1,(i+1)*n+j+1,(i+1)*n+j) for i in range(3) for j in range(n-1)],'curtain')
    m.cyl((WX0-40,WY-14,144),(WX1+40,WY-14,144),1.6,'brass',14); return m
def shell():
    m=MB(605); m.bb(-420,420,WY+4,WY+8,-75,WZ0-2,'roomwall',.2); m.bb(-420,420,WY+4,WY+8,WZ1,190,'roomwall',.2); m.bb(-420,WX0,WY+4,WY+8,WZ0-2,WZ1,'roomwall',.2); m.bb(WX1,420,WY+4,WY+8,WZ0-2,WZ1,'roomwall',.2)
    m.bb(-420,420,-400,WY+8,-79,-75,'sleeper',.2); m.bb(-420,420,-400,WY+8,190,194,'roomwall',.2)
    m.bb(-424,-420,-400,WY+8,-79,194,'roomwall',.2); m.bb(420,424,-400,WY+8,-79,194,'roomwall',.2); m.bb(-424,424,-404,-400,-79,194,'roomwall',.2)
    m.bb(-420,420,WY,WY+4,-75,-60,'roomwall',.6)
    # picture frame and a low shelf give the dark wall something to blur
    m.bb(16,58,WY,WY+3,62,104,'timber',.8); m.bb(20,54,WY-1,WY+1,66,100,'canvas',.3); m.bb(150,300,WY-30,WY+3,-75,22,'timber',1.); 
    r=np.random.default_rng(3); x=156
    while x<290: w=r.uniform(3,7);h=r.uniform(16,30); m.bb(x,x+w-.3,WY-24,WY-4,22,22+h,'leather',.3); x+=w
    return m
TX,TY=128,238
def candle(h,r0,seed):
    m=MB(seed); m.lathe((0,0,-1.6),(0,0,1),[(4.2,0),(4.6,.5),(4.4,.9),(3.6,.7),(1.8,.8),(1.5,2.2),(1.9,2.6)],'brass',30); m.lathe((0,0,1.0),(0,0,1),[(r0,0),(r0,h),(r0*.9,h+.15),(r0*.45,h-.1),(0,h-.15)],'wax',28); m.cyl((0,0,h+.8),(.05,0,h+1.7),.07,'engblack',6)
    m.lathe((.05,0,h+1.5),(0,0,1),[(.0001,0),(.26,.35),(.34,.8),(.26,1.5),(.12,2.3),(.0001,2.9)],'flame',14); return m
def tools():
    m=MB(608); from step3_engine import sm
    def label(x,y,R,z,s,size,col):                       # letters wrapped round the paper label, facing the camera
        t=MB(1); text(t,s,size,(0,0,0),(1,0,0),(0,0,1),col,.006,'Georgia Bold.ttf'); V=np.concatenate(t.V); a=-math.pi/2+V[:,0]/R+.12; rr=R+.004-V[:,1]; m.add(np.stack([x+rr*np.cos(a),y+rr*np.sin(a),z+V[:,2]],1),t.F,col,.5)
    for x,y,r0,h,c,nm in((-21,-52,1.3,2.5,'crimson','CRIMSON'),(-17.4,-50,1.1,2.0,'slatepaint','SLATE')):
        m.lathe((x,y,-1.6),(0,0,1),[(r0*.96,0),(r0*1.02,.03),(r0*1.02,.09),(r0,.13),(r0,h-.16),(r0*1.03,h-.12),(r0*1.05,h-.03),(r0*1.02,h),(r0*.94,h-.02),(r0*.92,h-.30),(0,h-.30)],'tin',48); m.lathe((x,y,-1.6),(0,0,1),[(r0+.008,h*.15),(r0+.012,h*.16),(r0+.012,h*.78),(r0+.008,h*.79)],'paper',48)
        m.lathe((x,y,-1.6),(0,0,1),[(r0*.915,h-.26),(0,h-.25)],c,30); label(x,y,r0+.014,-1.6+h*.50,nm,.42 if h>2.2 else .40,'engblack')
        for z in(.25,.70): m.lathe((x,y,-1.6),(0,0,1),[(r0+.013,h*z-.02),(r0+.016,h*z),(r0+.013,h*z+.02)],c,48)
        a=-math.pi/2+.62; p=lambda k,z:(x+(r0+k)*math.cos(a+.03*math.sin(z*3)),y+(r0+k)*math.sin(a+.03*math.sin(z*3)),-1.6+z)       # one run of paint down the side
        m.tube(sm([p(-.10,h-.02),p(.05,h+.01),p(.075,h-.10),p(.03,h*.80),p(.035,h*.62),p(.035,h*.42)],6),.055,c,10); m.ball(p(.035,h*.41),.085,c,12,8,(1,1,1.3))
    p,q=np.array((-12.6,-52.2,-1.42)),np.array((-1.4,-49.8,-1.36)); d=(q-p)/np.linalg.norm(q-p)
    m.lathe(p,d,[(.035,0),(.09,.25),(.12,.7),(.115,1.25)],'crimson',14); m.lathe(p+d*1.2,d,[(.125,0),(.135,.1),(.14,1.3),(.12,1.5)],'tin',18); m.lathe(p+d*2.65,d,[(.12,0),(.21,1.2),(.20,2.4),(.11,5.2),(.10,8.4),(.06,8.7),(0,8.75)],'wood_bench',18)
    r=np.random.default_rng(8)
    for x,y,s,c in((-14.2,-52.9,.30,'crimson'),(-13.5,-53.7,.13,'crimson'),(-19.0,-54.6,.20,'crimson'),(-15.1,-51.6,.17,'slatepaint'),(-8.5,-54.8,.11,'slatepaint')): m.ball((x,y,-1.6),s,c,18,7,(1.15,.95,.13))
    for x,y,l,a in((-9,-55.5,6.5,.24),(2.5,-53.5,4.2,-.35),(4,-57,7.5,.52),(-4,-47.2,3.2,-.12)): 
        o=[(x+t*l*math.cos(a)+.05*math.sin(t*5),y+t*l*math.sin(a)+.05*math.sin(t*4+x),-1.5985) for t in np.linspace(-.5,.5,12)]; m.tube(o,.02,'scratch',sec=[(-.022,-.002),(.022,-.002),(.012,.002),(-.012,.002)],up=(1,.3,0))
    for _ in range(26): a=r.uniform(0,6.3); m.box((r.uniform(-24,4),r.uniform(-56,-46),-1.585),(r.uniform(.03,.12),r.uniform(.02,.05),.012),'brick' if r.random()<.6 else 'timber',.005,R=rot('Z',a))
    return m
def build(ROOM):
    pc=lambda n,f:cached(n,f,__file__)
    def put(n,me,loc=(0,0,0),rot_=(0,0,0),s=1):
        o=bpy.data.objects.new(n,me); ROOM.objects.link(o); o.location=loc;o.rotation_euler=rot_;o.scale=(s,)*3; return o
    put('table',pc('table',table)); put('window',pc('window',window)); put('curtains',pc('curtains',curtains)); put('room',pc('shell',shell)); put('tools',pc('tools',tools))
    m=MB(1); m.add([(WX0-90,WY+60,WZ0-60),(WX1+90,WY+60,WZ0-60),(WX1+90,WY+60,WZ1+60),(WX0-90,WY+60,WZ1+60)],[(0,3,2,1)],'snowsky'); m.obj('snowsky',ROOM)
    r=np.random.default_rng(12); B=[pc(f'branch{i}',lambda i=i:branch(610+i)) for i in range(3)]; m=MB(2); m.cyl((TX,TY,-75),(TX,TY,108),3.4,'bark',12,r2=.6); m.obj('trunk_tree',ROOM); bulbs=MB(3); balls=MB(4)
    for i in range(300):
        t=(i+.5)/300; z=-58+166*t**.92; R=62*(1-t)**.85+3; a=i*2.39996+r.normal(0,.2); s=max(R/31,.12)
        put(f'br{i}',B[i%3],(TX,TY,z),(r.normal(-.12,.08),r.normal(0,.15),a-math.pi/2),s)
        if i%2==0: k=r.uniform(.78,1.0); bulbs.ball((TX+R*k*math.cos(a+.1),TY+R*k*math.sin(a+.1),z+r.uniform(-3,2)),.85,'bulb',8,5)
        if i%5==0: b=a+.4; balls.ball((TX+R*.95*math.cos(b),TY+R*.95*math.sin(b),z-5),r.uniform(1.8,2.7),'bauble_r' if i%2 else 'bauble_g',16,10)
    bulbs.obj('bulbs',ROOM); balls.obj('baubles',ROOM)
    for i,(x,y,h,q) in enumerate(((-62,92,9.5,1.6),(-52,102,6.,1.8),(64,110,7.5,1.7))): put(f'candle{i}',pc(f'candle{i}',lambda h=h,q=q,i=i:candle(h,q,620+i)),(x,y,0)); point(ROOM,f'L_candle{i}',(x,y,h+3.2),900,(1,.55,.20),.5)
    for i in range(3): bpy.data.objects[f'candle{i}'].visible_glossy=False          # the flames mirrored in the station roof looked like a warm lamp inside it
    # the two room lights: a soft warm key from the side, cool light from the window
    area(ROOM,'KEY',(-150,-70,115),(0,-5,2),60,150000,(1,.72,.45)); area(ROOM,'WINDOWLIGHT',((WX0+WX1)/2,WY-20,72),(0,20,0),95,260000,(.36,.56,1.),110); point(ROOM,'TREEGLOW',(TX-30,TY-60,20),9000,(1,.56,.24),20)
if __name__=='__main__':
    reset(); sc=bpy.context.scene; R=coll('ROOM'); build(R); bg(sc,(0,0,0),0)
    m=MB(1); m.bb(-34,34,-44,64,-1.6,-1,'base',.05); m.bb(-32,32,-40,60,-1,5,'board'); m.obj('dummy',R,'ord'); c=L.cam_at(1); camera(sc,c['location'],c['look_at'],66,.028,58); gpu(sc,48,(560,630),.03); sc.render.filepath=os.path.join(HERE,'tests/room.png'); bpy.ops.render.render(write_still=True)
