"""Step 3d: platforms, track, ballast, the modern train, lamps, luggage, buffers, signs, lying snow."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from mathutils.bvhtree import BVHTree
def slabs(seed,x0,x1,cop):
    """6 cm of platform. cop = list of (edge x, direction inwards)"""
    mb=MB(seed); r=np.random.default_rng(seed); a,b=x0,x1
    for e,d in cop:
        if d>0: a=e+.52
        else: b=e-.52
        for i in range(6): mb.box((e+d*.26,.5+i,-.055+r.normal(0,.002)),(.252,.488,.055),'coping',.014,jit=.0025)
        for i in range(4): mb.box((e+d*.045,.75+1.5*i,.0015),(.04+r.normal(0,.002),.746,.002),'edge',.001)
        for i in range(3): mb.box((e+d*.72+r.normal(0,.004),1+2*i,.003),(.075+r.normal(0,.004),.996,.0025),'line',.001,jit=.0012)
        mb.bb(min(e+d*.06,e+d*.4),max(e+d*.06,e+d*.4),0,6,-1,-.11,'coping',.004)
        for i in range(12):                                   # brick-like facing blocks under the edge
            for z in range(3): mb.box((e+d*.055,.25+i*.5+(.25 if z%2 else 0)-.12,-.25-z*.25),(.05,.238,.115),'stone',.012,jit=.002)
    n=int(round((b-a)/.92)); w=(b-a)/n
    for j in range(10):
        o=(j%2)*.5; e=[a]+[a+w*(i+o) for i in range(0 if o else 1,n+(0 if not o else 0))]+[b]
        for p,q in zip(e[:-1],e[1:]):
            if q-p>.03: mb.box(((p+q)/2,.3+.6*j,-.03+r.normal(0,.0022)),((q-p)/2-.007,.293,.03),'paving',.007,R=rot('X',r.normal(0,.003)),jit=.0012)
    mb.bb(a-.1,b+.1,0,6,-1,-.018,'mortar',.002); return mb
def track(seed,stones=True):
    """12 cm of track centred on x=0, z=0 is the baseboard"""
    mb=MB(seed); r=np.random.default_rng(seed)
    for i in range(18): mb.box((r.normal(0,.02),.333+i*.6667,.016),(1.24,.115,.019),'sleeper' if stones else 'stripsleeper',.008,R=rot('Z',r.normal(0,.012)),jit=.002)
    for s in(-1,1):
        x=s*.7525; mb.bb(x-.034,x+.034,.012,11.988,.062,.08,'rail',.006); mb.bb(x-.014,x+.014,.012,11.988,.04,.064,'railside',.001); mb.bb(x-.045,x+.045,.012,11.988,.034,.042,'railside',.002)
        for i in range(18): mb.box((x,.333+i*.6667,.041),(.085,.045,.008),'railside',.004); mb.dome((x+s*.062,.333+i*.6667,.05),(0,0,1),.013,'railside',5); mb.dome((x-s*.062,.333+i*.6667,.05),(0,0,1),.013,'railside',5)
        for d in(.1,11.9): mb.bb(x+s*.014,x+s*.022,max(d-.2,.01),min(d+.2,11.99),.044,.062,'oilsteel',.002)
    return mb
def ballast(seed,end=False):
    """6 cm of stones, x 0..7.35 (between platform edge and wall). end: loose edge that thins out onto the bare board"""
    mb=MB(seed); r=np.random.default_rng(seed); n=15000; x=r.uniform(.05,7.3,n);y=r.uniform(0,6,n); rail=np.zeros(n,bool)
    for c in(1.5,5.2):
        for s in(-1,1): rail|=np.abs(x-c-s*.7525)<.095
    k=~rail; e=None; dy=np.abs((y-.3333+.3333)%.6667-.3333); on=np.zeros(n,bool)
    for c in(1.5,5.2): on|=(np.abs(x-c)<1.23)&(dy<.108)
    k&=~on|(r.random(n)<.05)
    if end:
        e=lambda x:.75+.30*np.sin(x*1.3+.6)*np.cos(x*.47)+.10*np.sin(x*5.1+1); d=y-e(x); k&=(d>0)&(r.random(n)<np.clip(.25+d/.45,0,1))|(r.random(n)<.035)&(d<=0)&(d>-.75)
    x,y=x[k],y[k]; n=len(x); H=r.uniform(.013,.031,(n,3)); H[:,2]*=.66; z=r.uniform(0,.020,n)
    if end: d=y-e(x); z=z*np.clip(d/.5,0,1)-.010*np.clip(1-d/.3,0,1)
    R=np.array([np.array(Matrix.Rotation(r.uniform(0,6.3),3,Vector(r.normal(size=3)*np.array((.4,.4,1))).normalized())) for _ in range(n)])
    mb.bricks(np.stack([x,y,z],1),H,'ballast',.009,R,.003)
    if end:
        X=np.linspace(0,7.35,60); q=[(x_,float(e(x_))+.28) for x_ in X]+[(7.35,6),(0,6)]; mb.plate(q,(0,0,-.012),(1,0,0),(0,1,0),.018,'ballast',.001)
    else: mb.bb(0,7.35,0,6,-.012,.006,'ballast',.001,rnd=.1)
    return mb
# ---------------------------------------------------------------- the modern train (no real operator, no logo)
def emu(front=True,ln=22.):
    mb=MB(200); W=1.385
    sec=lambda k,zt,z0=.36:[(x*k,z) for x,z in rrect(-W,W,z0,zt,(.12,.12,.55,.55),8)]
    y0=2.7 if front else .06
    low=[(1.33,.36),(1.38,.5),(1.395,1.0),(1.395,1.62)]; up=[(1.395,2.42),(1.385,2.7),(1.34,3.02)]
    for s in(-1,1):
        for q in(low,up): c=[(x*s,z) for x,z in q]+[((x-.05)*s,z) for x,z in q[::-1]]; loft(mb,[[(x,y,z) for x,z in c] for y in(y0,y0+.01,ln-.06,ln-.05)],'emuwhite')
        e=y0; items=[]; y=y0+1.1
        while y<ln-1.6:
            items.append((y,.42,'d')); y+=1.35
            for _ in range(4):
                if y<ln-2.2: items.append((y+.1,.68,'w')); y+=1.62
            y+=.05
        for yc,w,k in items+[(ln+5,1,'e')]:
            b=min(yc-w,ln-.05); mb.bb(min(s*1.345,s*1.395),max(s*1.345,s*1.395),e,b,1.62,2.42,'emuwhite',.004); e=yc+w
            if k=='e': break
            if k=='w':
                mb.bb(min(s*1.33,s*1.375),max(s*1.33,s*1.375),yc-w,yc+w,1.62,2.42,'darkglass',.01)
                for a in((yc-w,yc+w,1.615,1.645),(yc-w,yc+w,2.395,2.425),(yc-w-.004,yc-w+.025,1.62,2.42),(yc+w-.025,yc+w+.004,1.62,2.42)): mb.bb(s*1.39-.012,s*1.39+.012,*a,'emugrey',.004)
                mb.bb(s*1.38-.005,s*1.38+.005,yc-w,yc+w,2.2,2.215,'emugrey',.001)
            else:
                mb.bb(min(s*1.36,s*1.402),max(s*1.36,s*1.402),yc-w,yc+w,.55,2.62,'emured',.012)
                for d in(-1,1): mb.bb(min(s*1.38,s*1.406),max(s*1.38,s*1.406),yc+d*.21-.13,yc+d*.21+.13,1.55,2.4,'darkglass',.01)
                mb.bb(s*1.402-.003,s*1.402+.003,yc-.006,yc+.006,.55,2.62,'blacksteel',.001); mb.bb(s*1.402-.002,s*1.402+.006,yc+w+.08,yc+w+.15,1.5,1.62,'blacksteel',.004)
        mb.bb(s*1.397-.002,s*1.397+.002,y0,ln-.06,.98,1.10,'emugrey',.001); mb.bb(s*1.397-.002,s*1.397+.002,y0,ln-.06,.86,.90,'emured',.001)
        for yy in(4.2,ln-4.2):
            mb.bb(s*1.05-.06,s*1.05+.06,yy-1.6,yy+1.6,.28,.52,'emugrey',.03)
            for d in(-1.2,1.2): mb.cyl((s*.68,yy+d,.42),(s*.83,yy+d,.42),.42,'railside',24); mb.box((s*1.1,yy+d,.42),(.06,.15,.12),'blacksteel',.02)
        mb.bb(min(s*.6,s*1.2),max(s*.6,s*1.2),7,ln-7,.22,.5,'emugrey',.03)
    r0=[(1.36*math.cos(t),2.98+.80*math.sin(t)) for t in np.linspace(.0,math.pi,17)]; loft(mb,[[(x,y,z) for x,z in r0+[(-1.3,2.9),(1.3,2.9)]] for y in(y0,y0+.01,ln-.07,ln-.05)],'emugrey')
    for y in np.arange(4.5,ln-2,4.3): mb.box((0,y,3.79),(.62,1.1,.05),'blacksteel',.03); [mb.bb(-.55,.55,y-1+i*.2,y-.95+i*.2,3.83,3.85,'emugrey',.004) for i in range(10)]
    mb.bb(-1.3,1.3,y0,ln-.1,.40,.5,'emugrey',.01); 
    for y in(ln-.12,)+(() if front else(.06,)): mb.plate([(x,z) for x,z in sec(.99,3.6)],(0,y,0),(1,0,0),(0,0,1),.05,'emugrey',.01)
    if not front: mb.bb(-.5,.5,-.2,.1,.8,3.0,'blacksteel',.03)
    if front:
        S=[(.0,.86,2.0,.50),(.05,.90,2.08,.46),(.45,.955,2.42,.38),(1.1,.985,3.02,.36),(1.8,.995,3.5,.36),(2.35,1.0,3.74,.36),(2.72,1.0,3.78,.36)]
        rg=lambda y,k,zt,z0:[(x,y,z) for x,z in sec(k,zt,z0)]
        loft(mb,[rg(*q) for q in S[:3]],'emuyellow'); loft(mb,[rg(*q) for q in S[2:]],'emuwhite')
        # windscreen lies on the slope, wipers, lamps, coupler
        mb.plate([(-1.02,0),(1.02,0),(.92,1.16),(-.92,1.16)],(0,.47,2.46),(1,0,0),(0,.735,.678),.03,'darkglass',.01); mb.bb(-.012,.012,.6,1.2,2.6,3.12,'blacksteel',.002) if False else None
        for s in(-1,1): mb.tube([(s*.1,.50,2.44),(s*.42,.80,2.80),(s*.55,1.0,3.0)],.014,'blacksteel',6); mb.box((s*.82,.02,1.35),(.20,.05,.10),'blacksteel',.02); mb.cyl((s*.88,-.02,1.35),(s*.88,-.045,1.35),.07,'globe_off',16); mb.cyl((s*.72,-.02,1.35),(s*.72,-.04,1.35),.05,'tail',14)
        rr=np.random.default_rng(207)
        def ring(k,zt,z0,y,wob,rad,mt):                                     # a line round the body: glued seam or painted edge
            q=np.array(sec(k,zt,z0)+sec(k,zt,z0)[:1]); d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(q,axis=0),axis=1))]; t=np.linspace(0,d[-1],150)[:-1]; w=np.convolve(np.r_[rr.normal(size=160)],np.ones(7)/7,'same')[:149]*wob*2.2
            mb.tube([(np.interp(a,d,q[:,0]),y+w[i],np.interp(a,d,q[:,1])) for i,a in enumerate(t)],rad,mt,6,closed=True)
        ring(.957,2.424,.38,.455,.020,.018,'emuyellow'); ring(1.0,3.782,.36,2.70,.003,.011,'blacksteel'); ring(.9965,3.62,.36,2.05,.002,.006,'blacksteel') if False else None
        for s in(-1,1):
            X=lambda y:s*(1.385*np.interp(y,(.45,1.1,1.8,2.35,2.72),(.955,.985,.995,1.0,1.0))+.002)
            for ya,yb,za,zb in((1.50,1.526,.62,2.62),(2.14,2.166,.62,2.62),(1.50,2.166,2.60,2.626),(1.50,2.166,.62,.646)): mb.tube([(X(ya if za!=zb and yb-ya<.1 else ya),ya,za),(X(yb),yb if yb-ya>.1 else ya,zb if yb-ya<.1 else za)],.013,'blacksteel',6)          # cab door
            mb.bb(min(X(1.83)-.006,X(1.83)+.006),max(X(1.83)-.006,X(1.83)+.006),1.62,2.04,1.72,2.36,'darkglass',.004)
            for y in(1.42,2.25): mb.tube([(X(y),y,.95),(X(y)+s*.045,y,1.0),(X(y)+s*.045,y,2.0),(X(y),y,2.05)],.012,'oilsteel',6)
            mb.box((X(1.83)+s*.01,1.83,.52),(.05,.26,.018),'blacksteel',.006); mb.bb(X(1.0)-.004,X(1.0)+.004,.75,1.25,1.05,1.32,'emugrey',.002)
            for y in(6.1,12.7,18.2): mb.bb(s*1.397-.004,s*1.397+.004,y-.009,y+.009,.40,3.0,'blacksteel',.001)
        mb.box((0,.02,.62),(.75,.12,.13),'blacksteel',.03); mb.cyl((0,.05,.62),(0,-.0,.62),.12,'emugrey',14); text(mb,'3 07',.16,(0,-.01,1.78),(1,0,0),(0,0,1),'blacksteel',.01)
    return mb
# ---------------------------------------------------------------- furniture; every item stands on z=0 at the origin
def totem(n='7'):
    mb=MB(210); mb.bb(-.42,.42,-.05,.05,1.25,3.05,'blacksteel',.02); mb.bb(-.40,.40,-.062,.062,2.15,2.98,'blueplate',.008); 
    for s in(-1,1): mb.bb(s*.34-.045,s*.34+.045,-.05,.05,0,1.3,'blacksteel',.012); mb.bb(s*.34-.09,s*.34+.09,-.10,.10,0,.03,'blacksteel',.01)
    for d in(-1,1): text(mb,n,.62,(0,d*.063,2.55),(-d,0,0),(0,0,1),'white',.008); [mb.bb(-.32,.32 if i%2 else .1,d*.052-.002,d*.052+.002,1.98-i*.12,2.03-i*.12,'screenblue' if i else 'white',.001) for i in range(5)]
    return mb
def bench():
    mb=MB(212)
    for i in range(4): mb.bb(-.30+i*.13,-.19+i*.13,-.95,.95,.44,.475,'wood_bench',.01)
    for i in range(3): mb.box((-.33-.02*i,0,.58+i*.12),(.016,.95,.045),'wood_bench',.01)
    for y in(-.8,0,.8):
        mb.bb(-.32,.24,y-.03,y+.03,.40,.44,'blacksteel',.01); mb.bb(-.30,-.24,y-.03,y+.03,0,.42,'blacksteel',.01); mb.bb(.15,.21,y-.03,y+.03,0,.42,'blacksteel',.01); mb.tube([(-.30,y,.42),(-.36,y,.85)],.025,'blacksteel',6)
    return mb
def binn():
    mb=MB(213); mb.cyl((0,0,0),(0,0,.80),.17,'blacksteel',20); mb.cyl((0,0,.80),(0,0,.92),.185,'emugrey',20); mb.cyl((0,0,.921),(0,0,.925),.10,'blacksteel',16); return mb
def post():
    mb=MB(214); K='blacksteel'; t=np.array((.022,.030)); at=lambda z:(t[0]*z*.6,t[1]*z*.6,z)          # planted by hand, a degree or so off plumb
    mb.lathe((0,0,0),(0,0,1),[(.135,0),(.135,.03),(.10,.05),(.078,.09),(.072,.42),(.085,.44),(.085,.48),(.05,.52)],K,18); mb.ball((.03,-.10,.004),.09,'glue',12,6,(1.2,.8,.10))
    mb.tube([at(.45),at(2.),at(4.02)],.043,K,12); mb.tube([at(3.86),(at(3.95)[0],at(3.95)[1]-.10,4.05),(at(4.)[0],at(4.)[1]-.20,4.06)],.02,K,8); mb.tube([at(3.86),(at(3.95)[0],at(3.95)[1]+.10,4.05),(at(4.)[0],at(4.)[1]+.20,4.06)],.02,K,8)
    for s in(-1,1): c=at(4.)[1]+s*.21; mb.lathe((at(4.)[0],c,3.97),(0,0,1),[(.115,0),(.12,.015),(.075,.07),(.03,.10),(0,.105)],'emugrey',16); mb.ball((at(4.)[0],c,3.965),.055,'globe_off',12,8,(1,1,.6))
    mb.box((at(2.7)[0],at(2.7)[1]-.055,2.7),(.075,.012,.11),'emugrey',.006); return mb
def globe(on):
    mb=MB(215+on); g='globe_on' if on else 'globe_off'; K='blacksteel'
    mb.cyl((.0,0,3.30),(.035,0,3.30),.11,K,16); mb.tube([(.02,0,3.30),(.22,0,3.24),(.40,0,3.27),(.46,0,3.40)],.022,K,8); mb.tube([(.02,0,3.52),(.12,0,3.42),(.20,0,3.26)],.014,K,6)
    mb.cyl((.46,0,3.38),(.46,0,3.44),.075,K,16); mb.ball((.46,0,3.60),.175,g,20,13); mb.lathe((.46,0,3.765),(0,0,1),[(.07,0),(.06,.03),(.02,.06),(0,.09)],K,14); return mb
def lamppost():
    mb=MB(217); K='greenpaint'
    mb.lathe((0,0,0),(0,0,1),[(.17,0),(.17,.05),(.12,.08),(.115,.40),(.135,.43),(.135,.48),(.06,.56),(.048,2.8),(.07,2.84),(.07,2.89),(.04,2.94),(.035,3.05)],K,18)
    mb.tube([(-.20,0,2.72),(.20,0,2.72)],.018,K,8)
    mb.lathe((0,0,3.03),(0,0,1),[(.05,0),(.105,.05),(.11,.08)],K,12)
    for i in range(6): a=TAU*i/6; mb.tube([(.105*math.cos(a),.105*math.sin(a),3.1),(.20*math.cos(a),.20*math.sin(a),3.58)],.012,K,5)
    mb.lathe((0,0,3.11),(0,0,1),[(.095,0),(.188,.46)],'cleanglass',6); mb.ball((0,0,3.33),.075,'globe_on',14,9,(1,1,1.4)); mb.lathe((0,0,3.57),(0,0,1),[(.235,0),(.235,.02),(.10,.16),(.05,.20),(.05,.25),(.02,.30),(0,.34)],K,12); return mb
def hang():
    mb=MB(218); mb.lathe((0,0,9.45),(0,0,1),[(.42,0),(.425,.01),(.40,.03),(.18,.20),(.09,.27),(.05,.36),(0,.38)],'greenpaint',28); mb.lathe((0,0,9.455),(0,0,1),[(.40,0),(.385,.02),(.17,.18),(0,.2)],'white',28); mb.ball((0,0,9.52),.085,'globe_on',14,9); return mb
def trunk(mb,c,h,rz,r):
    R=rot('Z',rz); q=r.random(); c=np.array(c,float); mb.box(c,h,'leather',.03,R=R,rnd=q,jit=.003); f=lambda p:c+R@np.array(p,float)
    for t in(-.55,.55): mb.box(f((t*h[0],0,0)),(.03,h[1]+.008,h[2]+.008),'leather',.008,R=R,rnd=(q+.35)%1)
    mb.box(f((0,0,h[2]*.35)),(h[0]+.006,h[1]+.006,.012),'blacksteel',.004,R=R)
    for a in(-1,1):
        for b in(-1,1): 
            for e in(-1,1): mb.box(f((a*(h[0]-.03),b*(h[1]-.03),e*(h[2]-.03))),(.045,.045,.045),'brass',.012,R=R)
    for s in(-1,1): mb.box(f((0,s*(h[1]+.008),h[2]*.3)),(.05,.012,.05),'brass',.006,R=R); mb.tube([f((s*(h[0]+.005),-.08,0)),f((s*(h[0]+.05),-.05,.0)),f((s*(h[0]+.05),.05,.0)),f((s*(h[0]+.005),.08,0))],.014,'leather',6)
def trunks(seed,w=.45,d=.4):
    mb=MB(seed); r=np.random.default_rng(seed); z=0
    for i in range(3 if seed%2 else 2):
        hz=r.uniform(.12,.21); hx=(w-.05)*r.uniform(.72,.95)*(1-.15*i); hy=min(d-.06,.26)*r.uniform(.8,1); trunk(mb,(r.normal(0,.02),r.normal(0,.02),z+hz),(hx,hy,hz),r.normal(0,.06),r); z+=2*hz+.004
    return mb
def trolley(seed):
    mb=MB(seed); r=np.random.default_rng(seed); 
    for i in range(6): mb.bb(-.62+i*.21,-.43+i*.21,-.98,.98,.40,.445,'wood_bench',.01)
    for y in(-.6,.6):
        mb.cyl((-.62,y,.2),(.62,y,.2),.025,'blacksteel',8)
        for s in(-1,1): 
            mb.lathe((s*.54,y,.2),(s,0,0),[(.16,0),(.2,0),(.2,.05),(.16,.05),(.16,0)],'blacksteel',22)
            for k in range(6): a=TAU*k/6; mb.tube([(s*.565,y,.2),(s*.565,y+.17*math.cos(a),.2+.17*math.sin(a))],.012,'greenpaint',5)
            mb.bb(s*.45-.02,s*.45+.02,y-.05,y+.05,.18,.41,'blacksteel',.008)
    for s in(-1,1): mb.tube([(s*.55,.95,.44),(s*.55,1.02,1.1),(s*.45,1.03,1.18),(0,1.03,1.2)],.022,'greenpaint',8)
    for z in(.65,.9): mb.tube([(-.55,.98,z),(.55,.98,z)],.014,'greenpaint',6)
    for x,y in((-.28,-.55),(.3,-.5),(-.3,.15),(.28,.22)):
        z=.447
        for i in range(int(r.integers(1,4))):
            hz=r.uniform(.10,.17); trunk(mb,(x+r.normal(0,.015),y+r.normal(0,.02),z+hz),(r.uniform(.2,.255),r.uniform(.2,.28),hz),r.normal(0,.07),r); z+=2*hz+.004
            if z>1.25: break
    return mb
def buffer():
    mb=MB(230); R='redpaint'
    for s in(-1,1): mb.box((s*.55,.45,.6),(.07,.42,.07),R,.015); mb.tube([(s*.55,.85,.08),(s*.55,.12,1.05)],.06,R,sec=[(-.05,-.05),(.05,-.05),(.05,.05),(-.05,.05)]); mb.bb(s*.55-.06,s*.55+.06,.10,.22,.08,1.3,R,.012); mb.cyl((s*.86,.10,1.03),(s*.86,.02,1.03),.17,'bufferface',18)
    mb.bb(-1.15,1.15,.10,.24,.88,1.22,R,.02); mb.bb(-.7,.7,.74,.86,.08,.2,R,.015); mb.cyl((0,.08,1.42),(0,.16,1.42),.08,'tail',14); mb.bb(-.04,.04,.12,.18,1.22,1.36,R,.01); return mb
def sign():
    """iron plate, cream numerals; the fraction is assembled from a 3, a bar and a 4"""
    mb=MB(240); K='iron_sign'; cx,cz=0,5.42; w,h=1.52,.80
    P=[(x,z) for x,z in rrect(-w,w,cz-h,cz+h,.20,7)]; mb.plate(P,(0,.05,0),(1,0,0),(0,0,1),.10,K,.02)
    for d in(-1,1):
        u=(-d,0,0) if d>0 else (1,0,0); q=rrect(-w+.09,w-.09,cz-h+.09,cz+h-.09,.14,7); mb.tube([(x,d*.052,z) for x,z in q],.022,'signcream',6,closed=True,rnd=.5)
        sx=-d if d>0 else 1; t=lambda s,sz,x,z,b:text(mb,s,sz,(sx*x,d*.05,z),u,(0,0,1),'signcream',.045,'Georgia Bold.ttf',bold=b)
        t('9',1.62,-.62,cz+.03,.0); t('3',.90,.27,cz+.27,.008); t('4',.90,.98,cz-.29,.008); mb.box((sx*.63,d*.072,cz),(.035,.022,.62),'signcream',.01,R=rot('Y',(.62 if sx>0 else -.62)))
        for x in(-1.36,1.36):
            for z in(-.64,.64): mb.dome((x,d*.05,cz+z),(0,d,0),.045,'brass',8)
    # scrolls, eyes and rods up to the rib
    for s in(-1,1):
        mb.tube([(s*(1.2-.42*t*math.cos(5.2*t)*.9),0,cz+h+.05+.34*t*abs(math.sin(5.2*t))+.02) for t in np.linspace(0,1,26)],.024,K,6)
        mb.lathe((s*1.2,-.03,cz+h+.10),(0,1,0),[(.05,0),(.09,0),(.09,.06),(.05,.06),(.05,0)],K,14); x=s*1.2; zt=6+math.sqrt(L.RIB_R0**2-(16-5.8-x)**2); mb.cyl((x,0,cz+h+.18),(x,0,zt+.02),.022,K,8); mb.box((x,0,zt-.02),(.09,.12,.03),K,.01)
        for i,z in enumerate((8.6,11.4)): mb.cyl((x,0,z-.09),(x,0,z+.09),.04,K,10)
    mb.tube([(-1.2,0,8.6),(1.2,0,8.6)],.016,K,6)
    for s in(-1,1):                                         # two small shades light the plate
        for x in(-.7,.7): mb.tube([(x,0,cz+h),(x,s*.18,cz+h+.22),(x,s*.42,cz+h+.22),(x,s*.50,cz+h+.13)],.016,K,6); mb.lathe((x,s*.50,cz+h+.02),(0,-s*.35,1),[(.115,0),(.10,.04),(.05,.10),(.02,.14)],'greenpaint',14); mb.ball((x,s*.49,cz+h+.045),.045,'globe_on',10,7)
    return mb
# ---------------------------------------------------------------- lying snow
def snow_on(me,seed=1,cell=.04,T=.07,step=.07,sink=.0,mask=None,box=None,soft=1.6,grow=5):
    """thick snow with rounded, broken edges on everything that faces up in this mesh"""
    V=np.zeros(len(me.vertices)*3,np.float32); me.vertices.foreach_get('co',V); V=V.reshape(-1,3); bv=BVHTree.FromPolygons([tuple(v) for v in V],[tuple(p.vertices) for p in me.polygons])
    a,b=V.min(0)-cell,V.max(0)+cell
    if box: a[0],b[0],a[1],b[1]=box
    X=np.arange(a[0],b[0]+cell,cell);Y=np.arange(a[1],b[1]+cell,cell); H=np.full((len(X),len(Y)),np.nan)
    for i,x in enumerate(X):
        for j,y in enumerate(Y):
            h=bv.ray_cast((x,y,b[2]+1),(0,0,-1))
            if h[0] is not None and h[1].z>.35: H[i,j]=h[0].z
    ok=~np.isnan(H)
    if mask is not None: gx,gy=np.meshgrid(X,Y,indexing='ij'); ok&=mask(gx,gy,np.nan_to_num(H,nan=-99)); H[~ok]=np.nan
    d=np.zeros_like(H); cur=ok.copy(); h0=np.nan_to_num(H,nan=-99)
    for s in(1,-1):
        for ax in(0,1): cur&=np.abs(np.roll(h0,s,ax)-h0)<step
    e=cur.copy(); lay=e.astype(float)
    for k in range(grow):
        for s in(1,-1):
            for ax in(0,1): e=e&np.roll(e,s,ax)
        lay+=e
    gx,gy=np.meshgrid(X,Y,indexing='ij'); q=np.stack([gx.ravel(),gy.ravel(),np.full(gx.size,seed*3.7)],1); n=fbm(q*2.3,3).reshape(H.shape); n2=fbm(q*9,2).reshape(H.shape)
    t=T*(1-np.exp(-(lay-.6*(soft>2))/soft))*np.clip(.85+1.1*n+.3*n2,0,1.7)*(lay>0); t[t<.012]=0; Z=h0+t-.004; Z=np.where(t>0,Z,h0-.012); keep=ok&(lay>0)
    return grid_mesh(X,Y,Z,keep&(t>0),seed)
def grid_mesh(X,Y,Z,K,seed=1):
    mb=MB(seed); nx,ny=len(X),len(Y); C=K[:-1,:-1].astype(int)+K[1:,:-1]+K[1:,1:]+K[:-1,1:]; I=np.argwhere(C>=2); ids=-np.ones((nx,ny),int); f=[];v=[]
    bad=Z<-50
    for i,j in I:
        c=((i,j),(i+1,j),(i+1,j+1),(i,j+1))
        if any(bad[p] for p in c): continue
        for p in c:
            if ids[p]<0: ids[p]=len(v); v.append((X[p[0]],Y[p[1]],Z[p]))
        f.append(tuple(ids[p] for p in c))
    if f: mb.add(v,f,'snow')
    return mb
def snow_field(seed,x0,x1,y0,y1,fn,cell=.07):
    X=np.arange(x0,x1+1e-6,cell);Y=np.arange(y0,y1+1e-6,cell); gx,gy=np.meshgrid(X,Y,indexing='ij'); q=np.stack([gx.ravel(),gy.ravel(),np.full(gx.size,seed*2.3)],1)
    n=fbm(q*np.array((.55,.30,1)),4).reshape(gx.shape); m=fbm(q*2.6,3).reshape(gx.shape); f=fbm(q*8,2).reshape(gx.shape); t=fn(gx,gy,n,m,f); t=np.minimum(t,.22); return X,Y,t
def platform_snow():
    def fn(x,y,n,m,f):
        wall=np.exp(-(x-.6)/.55)*.20; edge=np.exp(-((x-8.3)/.38)**2)*.055; t=wall+edge-.030+.075*n+.045*m+.010*f
        t-=.05*np.exp(-((x-4.2)/1.7)**2)                                     # the trodden middle
        for p,q in L.FIG_MAG: t-=.06*np.exp(-((x-p)**2+(y-q)**2)/.18)
        for k in L.OPENINGS: t-=np.exp(-((y-k)/1.25)**6)*np.exp(-(x-.6)/.7)*.07
        return t
    X,Y,t=snow_field(3,.615,8.93,-39.95,59.9,fn); return grid_mesh(X,Y,np.where(t>0,t,-.01),t>.004,3)
def platformB_snow():
    X,Y,t=snow_field(5,16.05,23.95,-39.95,59.9,lambda x,y,n,m,f:.012+.08*n+.04*m+.01*f+.05*np.exp(-(24-x)/.6),.11); return grid_mesh(X,Y,np.where(t>0,t,-.01),t>.004,5)
def track_snow(x0,x1,c):
    def fn(x,y,n,m,f):
        t=.040+.075*n+.008*m+.10*np.exp(-(x-x0)/.25)+.10*np.exp(-(x1-x)/.3)
        for q in c:
            for s in(-1,1): t-=.09*np.exp(-((x-q-s*.7525)/.12)**2)
        if abs(c[0]-10.5)<.1: t-=.03*np.exp(-((x-10.5)/1.0)**4)                # the engine's own track is mostly clear
        u=np.clip((t+.004)/.035,0,1); sl=sum(np.exp(-(((y-.3333+.3333)%.6667-.3333)/.12)**2)*(1/(1+np.exp((np.abs(x-q)-1.2)/.05))) for q in c); return np.where(t>-.004,u*u*(3-2*u)*(.046+.8*np.clip(t,0,1)+.034*sl+.016*m+.006*f),-.01)      # either bare stones or a real layer, no thin film they poke through
    X,Y,t=snow_field(int(x0),x0,x1,-43.9,58.9,fn,.06); return grid_mesh(X,Y,np.where(t>0,t-.97,-1.01),t>.012,int(x0))
def build(BOTH,ORD,MAG,LAMPS=True):
    b_=MB(77); b_.bb(20.,31.4,60.30,60.38,-1.,17.,'emugrey',.01); o_=b_.obj('blind_B',ORD)          # card behind hall B's far glass: the room's fairy lights must not look like a hint of magic
    import json; pc=lambda n,f,a=38:cached(n,f,__file__,a); P=json.load(open(os.path.join(HERE,'parts.json')))['parts']; rng=np.random.default_rng(4)
    def put(me,n,loc,cols,rz=0,sc=(1,1,1)):
        o=bpy.data.objects.new(n,me); cols[0].objects.link(o); o.location=loc;o.rotation_euler=(0,0,rz);o.scale=sc
        if len(cols)==2: both(o,*cols)
        elif any(m.name in WORLD_MATS for m in me.materials): 
            w='ord' if cols[0]==ORD else 'mag'
            o.data=world_mesh(me,w)
        return o
    W=(ORD,MAG)
    A=[pc(f'slabA{i}',lambda i=i:slabs(300+i,.6,9,[(9,-1)])) for i in range(4)]; B=[pc(f'slabB{i}',lambda i=i:slabs(310+i,16,24,[(16,1),(24,-1)])) for i in range(3)]
    T=[pc(f'track{i}',lambda i=i:track(320+i)) for i in range(2)]; TS=pc('trackstrip',lambda:track(329,False)); S=[pc(f'ballast{i}',lambda i=i:ballast(330+i)) for i in range(3)]
    for s in(-1,1):
        for k in range(-7,10):
            y=6*k; y0=max(y,-40); l=(y+6-y0)/6
            put(A[int(rng.integers(4))],f'platA_{s}_{k}',(0,y0,0),W,0,(s,l,1)); put(B[int(rng.integers(3))],f'platB_{s}_{k}',(0,y0,0),W,0,(s,l,1))
            y0=max(y,-43.9)
            for j,x in enumerate((9.0,24.0)): put(pc('ballast_end',lambda:ballast(340,True)) if k==-7 else S[int(rng.integers(3))],f'bal_{s}_{k}_{j}',(s*x,y,-1),W,0,(s,1,1)) if y>-42.1 else None
        for i,t in enumerate(L.TRACKS):
            c=t*s if s>0 else -(10.55 if i==0 else t)
            for k in range(-4,5):
                y=12*k+4 if False else -44+12*(k+4)
                if y<59: l=min(12,59-y)/12; put(T[(k+i)%2],f'trk_{s}_{i}_{k}',(c,y,-1),W,0,(1,l,1))
            put(pc('buffer',buffer),f'buf_{s}_{i}',(c,59.03,L.RAIL_Z-.0),W)
    for k in range(10): y=-44-12*(k+1); l=1 if y>-160 else (160-44-12*k)/12; put(TS,f'strip_{k}',(L.ENG_X,max(y,-160),-1),W,0,(1,l,1))
    for p in P:
        if p['shape']!='box': continue
        i=p['id']; c=[(p['min'][k]+p['max'][k])/2 for k in range(3)]; z=max(p['min'][2],0)
        if i.startswith('totem'): put(pc('totem',totem),i,(c[0],c[1],0),(ORD,))
        elif i.startswith('benchBo') or i.startswith('bench_'): put(pc('bench',bench),i,(c[0]+(.02 if c[0]>-5 else 0),c[1],0),(ORD,),math.pi if c[0]>-5 else 0)
        elif i.startswith('bin_'): put(pc('bin',binn),i,(c[0],c[1],0),(ORD,))
        elif i.startswith('post'): put(pc('post',post),i,(c[0],c[1],0),(ORD,))
        elif i.startswith(('lamp_post','lampB')):
            put(pc('lamppost',lamppost),i,(c[0],c[1],0),(MAG,)); put(pc('snow_lamppost',lambda:snow_on(pc('lamppost',lamppost),2,.022,.05,.12)),'sn_'+i,(c[0],c[1],0),(MAG,))
            if LAMPS: point(MAG,'L_'+i,(c[0],c[1],3.33),62,(1,.50,.19),.085); pool(MAG,'P_'+i,(c[0],c[1],3.33),62,(1,.50,.19),.085)
        elif i.startswith('globe'):
            on=p['world']=='mag'; s=1 if c[0]>0 else -1; put(pc('globe1' if on else 'globe0',lambda:globe(1 if on else 0)),i,(.605*s,c[1],0),(MAG if on else ORD,),0 if s>0 else math.pi)
            if on and LAMPS: point(MAG,'L_'+i,(1.065,c[1],3.60),34,(1,.60,.27),.18)
            if not on and LAMPS: point(ORD,'G_'+i,(1.065*s,c[1],3.60),34,(.93,.97,1.),.18); w_=pool(ORD,'W_'+i,(1.065*s,c[1],3.60),34,(.93,.97,1.),.16,140,1.); aim(w_,(1.065*s,c[1],3.60),(0,c[1],3.45))
        elif i.startswith('hang'):
            put(pc('hang',hang),i,(c[0],c[1],0),(MAG,)); zt=6+math.sqrt(L.RIB_R0**2-(c[0]-16)**2); m=MB(1); m.cyl((0,0,9.82),(0,0,zt+.03),.018,'blacksteel',6); o=m.obj('rod_'+i,MAG); o.location=(c[0],c[1],0)
            if LAMPS: point(MAG,'L_'+i,(c[0],c[1],9.50),95,(1,.64,.32),.09)
        elif i.startswith('trolley'):
            n=int(i[-1]); f=lambda n=n:trolley(400+n); put(pc(f'trolley{n}',f),i,(c[0],c[1],0),(MAG,)); put(pc(f'snow_trolley{n}',lambda:snow_on(pc(f'trolley{n}',f),n,.035,.06)),'sn_'+i,(c[0],c[1],0),(MAG,))
        elif i.startswith('trunks'):
            n=int(i[-1])+(10 if 'B' in i else 0); w,d=(p['size'][0]/2,p['size'][1]/2); f=lambda n=n:trunks(420+n,w,d); put(pc(f'trunks{n}',f),i,(c[0],c[1],0),(MAG,)); put(pc(f'snow_trunks{n}',lambda:snow_on(pc(f'trunks{n}',f),n,.03,.06)),'sn_'+i,(c[0],c[1],0),(MAG,))
    put(pc('sign',sign),'sign_934',(5.8,18,0),(MAG,)); put(pc('snow_sign',lambda:snow_on(pc('sign',sign),7,.03,.07,.2)),'sn_sign',(5.8,18,0),(MAG,))
    if LAMPS:
        for x in(-.7,.7): point(MAG,f'L_sign{x}',(5.8+x,17.50,6.22),7,(1,.68,.36),.05); 
    for i,p in enumerate((-8,14.25,36.45)): ln=(22,21.95,21.95)[i]; put(pc(f'emu{int(i==0)}',lambda:emu(i==0,22.)),f'emu_{i}',(-10.55,p,L.RAIL_Z),(ORD,))
    put(pc('snow_platA',platform_snow,60),'sn_platA',(0,0,0),(MAG,)); put(pc('snow_platB',platformB_snow,60),'sn_platB',(0,0,0),(MAG,))
    put(pc('snow_tr1',lambda:track_snow(9.02,15.95,(10.5,14.2)),60),'sn_tr1',(0,0,0),(MAG,)); put(pc('snow_tr2',lambda:track_snow(24.02,31.38,(25.9,29.5)),60),'sn_tr2',(0,0,0),(MAG,))
    for s in(-1,1): put(pc('snow_buffer',lambda:snow_on(pc('buffer',buffer),4,.03,.07)),f'sn_buf_{s}',(L.TRACKS[0] if s>0 else L.TRACKS[1],59.03,L.RAIL_Z),(MAG,))
    # baseboard of planed planks, strip, glue marks
    def base():
        m=MB(500); r=np.random.default_rng(5); e=np.linspace(-34,34,10)
        for a,b in zip(e[:-1],e[1:]): m.bb(a+.012,b-.012,-44,64,-1.6,-1.004,'base',.03,jit=.004)
        m.bb(-34.0,34.0,-44.0,-43.6,-1.6,-1.0,'base',.03); y=-44
        while y>-159.9: l=min(23.2,y+160); m.bb(8.7,12.3,y-l+.03,y-.02,-1.6,-1.0,'timber',.03,jit=.003); y-=l
        for _ in range(60): m.ball((r.uniform(-33,33),r.uniform(-43.5,-41),-1.0),r.uniform(.05,.14),'glue',10,5,(1,1.3,.16))
        text(m,'KING\u2019S CROSS  1:100',1.0,(-24,-44.0,-1.30),(1,0,0),(0,0,1),'brass',.03) if False else None
        return m
    put(pc('baseboard',base),'baseboard',(0,0,0),W)
if __name__=='__main__':
    reset(); sc=bpy.context.scene; B=coll('BOTH');O=coll('ORD');M=coll('MAG'); build(B,O,M); M.hide_render=True
    for s in(-1,1): area(O,f'lin{s}',(16*s,10,20),(16*s,10,0),14,9000,(.86,.93,1),98)
    bg(sc,(.6,.68,.78),.5); c=L.cam_at(118); camera(sc,c['location'],c['look_at'],66); gpu(sc,32,(560,630),.03); R=lambda n:(setattr(sc.render,'filepath',os.path.join(HERE,f'tests/{n}.png')),bpy.ops.render.render(write_still=True))
    R('plat_ord'); c=L.cam_at(80); aim(sc.camera,(-14.5,-17,4.5),(-10.5,-6,1.0)); R('plat_emu')
    M.hide_render=False;O.hide_render=True; bg(sc,(.10,.16,.32),.35); c=L.cam_at(230); aim(sc.camera,c['location'],c['look_at']); R('plat_mag'); aim(sc.camera,(5.0,11.5,5.4),(5.8,18,5.5)); sc.camera.data.angle=.8; R('plat_sign')
