"""Step 3b: the two arched roofs: riveted ribs, purlins, boarded haunches, separate glass panes, fan screens."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
CZ=L.SPRING
def P(r,t,y): return (r*math.cos(t),y,CZ+r*math.sin(t))
def tmin(r): return math.acos(min(1,L.X_WALL/r))
def rib(end=False):
    mb=MB(61); r0,r1=L.RIB_R0,L.R_IN; a=tmin(r0)+.004; N=72; T=np.linspace(a,math.pi-a,N)
    w=.035
    # I-section: inner flange, web, outer flange
    for lo,hi,hw in ((r0,r0+.055,.14),(r0+.055,r1-.05,w),(r1-.05,r1-.004,.14)):
        c=(lo+hi)/2; sec=[(-hw,-(hi-lo)/2+.008),(-hw+.008,-(hi-lo)/2),(hw-.008,-(hi-lo)/2),(hw,-(hi-lo)/2+.008),(hw,(hi-lo)/2-.008),(hw-.008,(hi-lo)/2),(-hw+.008,(hi-lo)/2),(-hw,(hi-lo)/2-.008)]
        mb.tube([P(c,t,0) for t in T],.1,'iron',sec=sec,up=(0,1,0),rnd=.5)
    L_=r0*(math.pi-2*a); n=int(L_/.30)
    for k in range(n):
        t=a+(k+.5)/n*(math.pi-2*a)
        for y in(-.10,.10): mb.dome(P(r0,t,y),(-math.cos(t),0,-math.sin(t)),.021,'iron',6)
        if k%2:
            for s in(-1,1): mb.dome((P(r0+.21,t,0)[0],s*w,P(r0+.21,t,0)[2]),(0,s,0),.03,'iron',6)
    for k in range(5):                                           # fish plates where the rib was joined and glued
        t=math.pi*(k+1)/6
        for s in(-1,1): 
            m=np.array(Matrix.Rotation(-(t-math.pi/2),3,'Y')); mb.box(P(r0+.22,t,s*(w+.012)),(.34,.014,.12),'iron',.008,R=m)
    # feet: leg on the corbel, curved brace and the ring that fills the gap, as in the photos
    for s in(-1,1):
        x=lambda d:s*(L.X_WALL-d)
        mb.box((x(.17),0,CZ+1.06),(.17,.13,1.055),'iron',.02); mb.box((x(.24),0,CZ+.05),(.24,.17,.05),'iron',.015)
        pts=[]
        for u in np.linspace(0,1,18): p0,p1,p2=np.array((.42,.08)),np.array((1.62,3.3)),np.array((1.74,7.42)); q=(1-u)**2*p0+2*u*(1-u)*p1+u*u*p2; pts.append((x(q[0]),0,CZ+q[1]))
        sq=[(-.10,-.05),(-.09,-.06),(.09,-.06),(.10,-.05),(.10,.05),(.09,.06),(-.09,.06),(-.10,.05)]
        mb.tube(pts,.1,'iron',sec=sq,up=(0,1,0),rnd=.5)
        a_=np.linspace(0,TAU,24,endpoint=False); mb.tube([(x(.70)+.33*math.cos(q),0,CZ+3.05+.33*math.sin(q)) for q in a_],.05,'iron',8,closed=True,rnd=.5)
        for z in(.3,.7,1.1,1.5,1.9):
            for y in(-.07,.07): mb.dome((x(.34),y,CZ+z),(-s,0,0),.02,'iron',6)
    return mb
G0,G1=math.radians(47),math.radians(133)      # glazed part of the arch
def bay6():
    """everything between two ribs, y 0..6"""
    mb=MB(63); rng=np.random.default_rng(63); r=L.R_IN
    ts=np.linspace(G0,G1,12)
    for t in list(ts)+[tmin(15.85)+.05,math.radians(30),math.pi-math.radians(30),math.pi-tmin(15.85)-.05]:
        R=np.array(Matrix.Rotation(-(t-math.pi/2),3,'Y')); big=t in(ts[0],ts[-1]); mb.box(P(r-.11,t,3),((.10 if big else .05),2.985,(.12 if big else .075)),'iron',.014,R=R)
    for y in np.arange(.5,6,1.):
        mb.tube([P(r+.02,t,y) for t in np.linspace(G0,G1,34)],.028,'iron',6,rnd=.5)
    n=26
    for a,b in((tmin(r)+.012,G0),(G1,math.pi-tmin(r)-.012)):
        for i in range(n):                                              # painted card boards
            t=a+(b-a)*(i+.5)/n; w=(b-a)/n*r/2; R=np.array(Matrix.Rotation(-(t-math.pi/2)+rng.normal(0,.008),3,'Y'))
            mb.box(P(r+.045+rng.normal(0,.006),t,3),(w-.012,2.995,.028),'board',.01,R=R)
        m=12
        for i in range(m):                                              # outer roofing with seams
            t=a+(b-a)*(i+.5)/m; w=(b-a)/m*r/2; R=np.array(Matrix.Rotation(-(t-math.pi/2)+rng.normal(0,.006),3,'Y'))
            for q in range(2): mb.box(P(r+.165+rng.normal(0,.008),t,1.5+3*q),(w+.02,1.49,.03),'felt',.012,R=R,jit=.004)
    for k in range(2): mb.box((0,1.5+3*k,CZ+r+.19),(.42,1.49,.06),'lead',.02,jit=.004)
    for t in(ts[0],ts[-1]): R=np.array(Matrix.Rotation(-(t-math.pi/2),3,'Y')); mb.box(P(r+.14,t,3),(.13,2.99,.09),'lead',.02,R=R)
    return mb
def panes(seed):
    """one real pane per glazing cell, each set at a slightly different angle"""
    mb=MB(seed); rng=np.random.default_rng(seed); ts=np.linspace(G0,G1,12); r=L.R_IN+.075
    for i in range(11):
        for y in np.arange(-.5,6,1.):
            y0,y1=max(y,0)+.03,min(y+1,6)-.03; e=rng.normal(0,.007,4)
            v=[P(r+e[0],ts[i],y0),P(r+e[1],ts[i],y1),P(r+e[2],ts[i+1],y1),P(r+e[3],ts[i+1],y0)]
            mid=[P(r+.02+(e[0]+e[3])/2,(ts[i]+ts[i+1])/2,y0),P(r+.02+(e[1]+e[2])/2,(ts[i]+ts[i+1])/2,y1)]
            mb.add(v[:2]+mid+v[2:],[(0,1,3,2),(2,3,4,5)],'glass')
    return mb
def fascia():
    mb=MB(65); r=15.98; a=tmin(r)+.01; T=np.linspace(a,math.pi-a,60)
    mb.tube([P(r+.16,t,-39.70) for t in T],.1,'timber',sec=[(-.10,-.30),(-.08,-.32),(.08,-.32),(.10,-.30),(.10,.30),(.08,.32),(-.08,.32),(-.10,.30)],up=(0,1,0))
    for t in np.linspace(a+.1,math.pi-a-.1,22): mb.dome(P(r+.16,t,-40.02),(0,-1,0),.04,'brass',8,.4)
    return mb
def screen():
    mb=MB(67); y=60.2; R=L.R_IN-.02; a=math.asin(.02/R)
    sq=lambda w,d:[(-d,-w+.01),(-d+.01,-w),(d-.01,-w),(d,-w+.01),(d,w-.01),(d-.01,w),(-d+.01,w),(-d,w-.01)]
    for r,w in((R-.16,.16),(10.6,.09),(5.4,.09),(1.3,.12)):
        lim=tmin(r) if r>L.X_WALL else 0; mb.tube([P(r,t,y) for t in np.linspace(lim+.004,math.pi-lim-.004,60)],.1,'iron',sec=sq(w,.11),up=(0,1,0),rnd=.5)
    mb.bb(-15.38,15.38,y-.13,y+.13,CZ+.005,CZ+.24,'iron',.02)
    for k in range(1,16):
        t=math.pi*k/16; r0=1.3 if k%2==0 else 5.4; p,q=np.array(P(r0,t,y)),np.array(P(R-.3,t,y)); mb.cyl(p,q,.055 if k%2==0 else .035,'iron',8)
    for k in range(16):
        t0,t1=math.pi*k/16+.006,math.pi*(k+1)/16-.006
        for r0,r1 in((1.36,5.34),(5.46,10.5),(10.7,R-.32)):
            v=[P(r0,t0,y),P(r0,t1,y)]+[P(r1,t1+(t0-t1)*u,y) for u in np.linspace(0,1,5)]
            v=[p for p in v]; v=[(p[0],p[1]+mb.rng.normal(0,.006),max(p[2],CZ+.2)) for p in v]; mb.add(v,[tuple(range(7))],'glass')
    return mb
def build(ORD,MAG):
    pc=lambda n,f,a=38:cached(n,f,__file__,a)
    R=pc('rib',rib); B=pc('roofbay',bay6); G=[pc(f'panes{i}',lambda i=i:panes(70+i),5) for i in range(3)]; F=pc('fascia',fascia); S=pc('screen',screen)
    rng=np.random.default_rng(9)
    def put(me,name,loc,sx=1):
        o=bpy.data.objects.new(name,me); ORD.objects.link(o);o.location=loc;o.scale=(sx,1,1); both(o,ORD,MAG)
    for cx in(-16,16):
        for y in L.RIBS: put(R,f'rib_{cx}_{y}',(cx,y,0),1 if (y//6)%2 else -1)
        for k in range(-6,10): put(B,f'roofbay_{cx}_{k}',(cx,6*k,0),1 if k%2 else -1); put(G[int(rng.integers(3))],f'panes_{cx}_{k}',(cx,6*k,0),1 if rng.random()<.5 else -1)
        # the short piece at the open end
        o=bpy.data.objects.new(f'roofbay_{cx}_f',B); ORD.objects.link(o); o.location=(cx,-40,0); o.scale=(1,4/6,1); both(o,ORD,MAG)
        o=bpy.data.objects.new(f'panes_{cx}_f',G[0]); ORD.objects.link(o); o.location=(cx,-40,0); o.scale=(1,4/6,1); both(o,ORD,MAG)
        put(F,f'fascia_{cx}',(cx,0,0)); put(S,f'screen_{cx}',(cx,0,0))
if __name__=='__main__':
    import step3_wall
    reset(); sc=bpy.context.scene; O=coll('ORD');M=coll('MAG'); build(O,M); step3_wall.build(O,M); M.hide_render=True
    fl=MB(1); fl.bb(.6,31.4,-40,60,-1,0,'paving'); fl.bb(-31.4,-.6,-40,60,-1,0,'paving'); fl.obj('fl',O,'ord')
    for s in(-1,1): area(O,f'lin{s}',(16*s,10,20),(16*s,10,0),14,26000,(.86,.93,1),98)
    bg(sc,(.6,.68,.78),.5); camera(sc,(-15,-30,2.2),(-15.5,20,8),80); gpu(sc,32,(600,500),.03); sc.render.filepath=os.path.join(HERE,'tests/roof_a.png'); bpy.ops.render.render(write_still=True)
    aim(sc.camera,(-14,-84,29),(0,2,7)); sc.camera.data.angle=math.radians(66); sc.render.filepath=os.path.join(HERE,'tests/roof_b.png'); bpy.ops.render.render(write_still=True)
