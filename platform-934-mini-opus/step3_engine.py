"""Step 3c: the 4-6-0, its tender and one carriage. Local frame: y=0 at the front buffers, z=0 on the rail, forward is -Y."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
RD,RB,RT,THROW=.915,.457,.63,.38
DR=(5.53,7.66,10.02); BG=(1.75,3.88); TN=(13.5,15.79,18.08); CB=(21.0,23.6,34.1,36.7)
ZB=2.58; CROD=3.25; ZC=.94
def wheelset(r,spokes,crank=False,seed=1,outer=False):
    mb=MB(seed); 
    for s in(-1,1):
        x=lambda q:(s*q,0,0); D=(s,0,0); w='engblack'
        prof=[(r-.075,.665),(r+.026,.665),(r+.030,.675),(r+.026,.690),(r+.004,.705),(r,.715),(r-.002,.80),(r-.012,.815),(r-.075,.815)]
        k=len(mb.V); mb.lathe((0,0,0),D,prof+[(r-.075,.665)],'oilsteel',48,.5)
        mb.lathe((0,0,0),D,[(r-.075,.68),(r-.075,.80),(r-.085,.808),(r-.135,.80),(r-.135,.69),(r-.075,.68)],w,48,.5)
        hub=.17 if crank else r*.24
        mb.lathe((0,0,0),D,[(hub,.67),(hub,.825),(hub-.02,.84),(hub*.55,.845),(hub*.5,.86),(0,.86)],w,20,.5)
        for i in range(spokes):
            a=TAU*(i+.5)/spokes; d=np.array((0,math.cos(a),math.sin(a))); mb.tube([np.array(x(.745))+d*(hub-.02),np.array(x(.745))+d*((r+hub)/2),np.array(x(.745))+d*(r-.11)],.03,w,sec=[(-.034,-.012),(-.02,-.02),(.02,-.02),(.034,-.012),(.034,.012),(.02,.02),(-.02,.02),(-.034,.012)],up=(1,0,0),rnd=.5)
        if crank:
            a0=0 if s<0 else math.pi/2
            cy,cz=THROW*math.cos(a0),THROW*math.sin(a0); mb.cyl((s*.70,cy,cz),(s*.86,cy,cz),.125,w,16); mb.box((s*.77,cy/2,cz/2),(.06,.22,.11),w,.02,R=rot('X',a0))
            mb.cyl((s*.84,cy,cz),(s*(1.20 if crank=='main' else 1.045),cy,cz),.055,'oilsteel',12)
            if crank=='main': mb.cyl((s*1.19,cy,cz),(s*1.215,cy,cz),.075,'oilsteel',12)
            pts=[]; R1=r-.12                                         # balance weight opposite the pin
            for t in np.linspace(-.62,.62,12): pts.append((R1*math.cos(a0+math.pi+t),R1*math.sin(a0+math.pi+t)))
            mb.plate(pts,(s*.72 if s>0 else s*.805,0,0),(0,1,0),(0,0,1),.085,w,.008)
    mb.cyl((-.7,0,0),(.7,0,0),.085,'engblack',14); return mb
def rod(mb,x,y0,y1,s,h0=.075,h1=.075,wd=.032,eye=.105,m='oilsteel'):
    L_=y1-y0; mb.plate([(y0,-h0),(y1,-h1),(y1,h1),(y0,h0)],(x-wd,0,0),(0,1,0),(0,0,1),2*wd,m,.008)
    mb.plate([(y0+.2,-h0*.45),(y1-.2,-h1*.45),(y1-.2,h1*.45),(y0+.2,h0*.45)],(x+s*(wd-.004) if s>0 else x-wd-.006,0,0),(0,1,0),(0,0,1),.01,'engblack',.002)
def coupling():
    """origin on the pin of the middle driver"""
    mb=MB(8); s=1; o=DR[1]
    for a,b in((DR[0]-o,0),(0,DR[2]-o)): rod(mb,0,a,b,1)
    for y in(DR[0]-o,0,DR[2]-o): mb.cyl((-.045,y,0),(.045,y,0),.115,'oilsteel',18); mb.cyl((.04,y,0),(.062,y,0),.05,'brass',10); mb.cyl((0,y,.10),(0,y,.17),.03,'brass',8)
    return mb
def conrod():
    mb=MB(9); rod(mb,0,-CROD,0,1,.06,.09,.03); mb.cyl((-.05,0,0),(.05,0,0),.14,'oilsteel',18); mb.cyl((.045,0,0),(.068,0,0),.055,'brass',10); mb.cyl((-.045,-CROD,0),(.045,-CROD,0),.09,'oilsteel',16); mb.cyl((0,0,.12),(0,0,.2),.03,'brass',8); return mb
def crosshead():
    mb=MB(10); mb.box((0,0,0),(.05,.16,.10),'oilsteel',.015); 
    for z in(-.155,.155): mb.box((0,0,z),(.06,.20,.045),'engblack',.01)
    mb.cyl((0,-.1,0),(0,-1.45,0),.04,'oilsteel',12); mb.cyl((.04,0,0),(.09,0,0),.05,'oilsteel',12); return mb
def rivets(mb,p,q,n,d,m,r=.016):
    p,q=np.array(p,float),np.array(q,float)
    for i in range(n): mb.dome(p+(q-p)*(i/(max(n-1,1))),d,r,m,6)
def line_rect(mb,x,y0,y1,z0,z1,s,m='gold',w=.011,h=.004):
    for a in((y0,y1,z0-w,z0+w),(y0,y1,z1-w,z1+w),(y0-w,y0+w,z0,z1),(y1-w,y1+w,z0,z1)): mb.bb(min(x,x+s*h),max(x,x+s*h),*a,m,.001)
def section(y,r,z=ZB,n=48): return [(r*math.cos(a),y,z+r*math.sin(a)) for a in np.arange(n)/n*TAU]
def firebox_ring(y,w,top,bot,wb):
    pts=[]; c=.24
    pts+=[(wb,bot),(w,2.3)]
    for a in np.linspace(0,math.pi/2,7): pts.append((w-c+c*math.cos(a),top-c-.05+c*math.sin(a)))
    for u in np.linspace(.75,-.75,7): pts.append(((w-c)*u,top-.05+.05*(1-u*u)))
    for a in np.linspace(math.pi/2,math.pi,7): pts.append((-w+c+c*math.cos(a),top-c-.05+c*math.sin(a)))
    pts+=[(-w,2.3),(-wb,bot)]; return [(x,y,z) for x,z in pts]
def sm(p,n=8):
    P=np.array([p[0]]+list(p)+[p[-1]],float); o=[]
    for i in range(1,len(P)-2):
        for t in np.linspace(0,1,n,endpoint=False): a,b,c,d=P[i-1:i+3]; o.append(.5*(2*b+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t**3))
    return np.array(o+[P[-1]])
def loco():
    mb=MB(100); K='engblack'; C='crimson'
    # --- buffer beam
    mb.bb(-1.25,1.25,.52,.60,.74,1.28,'beamred',.012)
    for x in np.linspace(-1.19,1.19,20):
        for z in(.79,1.23): mb.dome((x,.52,z),(0,-1,0),.027,'beamworn')
    for x in(-1.17,-.42,.42,1.17): rivets(mb,(x,.52,.88),(x,.52,1.14),3,(0,-1,0),'beamworn',.026)
    for s in(-1,1):
        p=(s*.87,.52,1.03); mb.lathe(p,(0,-1,0),[(.19,0),(.19,.03),(.135,.05),(.125,.30),(.14,.32),(.14,.34),(.10,.345)],'beamred',20)
        for a in range(4): mb.dome((s*.87+.16*math.cos(a*TAU/4+.78),.49,1.03+.16*math.sin(a*TAU/4+.78)),(0,-1,0),.022,'beamred')
        mb.lathe((s*.87,.2,1.03),(0,-1,0),[(.085,0),(.085,.14),(.215,.158),(.232,.172),(.228,.19),(.15,.199),(0,.20)],'bufferface',36); mb.lathe((s*.87,.2,1.03),(0,-1,0),[(.219,.176),(.236,.176),(.233,.193),(.214,.1955),(.205,.193)],'oilsteel',40); mb.lathe((s*.87,.2,1.03),(0,-1,0),[(.118,.199),(.112,.2025),(.095,.2025),(.088,.199)],'oilsteel',32); mb.lathe((s*.87,.2,1.03),(0,-1,0),[(.045,.199),(.035,.204),(0,.205)],'oilsteel',20)
        # lamp irons and small side lamps
        mb.bb(s*.95-.02,s*.95+.02,.63,.65,1.28,1.46,K); mb.box((s*.95,.72,1.44),(.075,.07,.10),'white',.012); mb.cyl((s*.95,.65,1.44),(s*.95,.63,1.44),.05,'darkglass',14); mb.cyl((s*.95,.72,1.54),(s*.95,.72,1.58),.05,K,12)
        # guard irons
        mb.tube([(s*.72,.62,.74),(s*.74,.75,.5),(s*.74,.92,.14)],.03,K,sec=[(-.04,-.015),(.04,-.015),(.04,.015),(-.04,.015)],up=(1,0,0))
    # hook, screw coupling, vacuum hose
    mb.box((0,.45,1.02),(.10,.07,.10),K,.02); mb.tube([(0,.44,1.02),(0,.34,1.04),(0,.27,1.10),(0,.22,1.05),(0,.25,.98)],.035,K); 
    for dx in(-.05,.05): mb.tube([(dx,.33,1.0),(dx,.32,.85),(dx,.36,.7)],.016,K,6)
    mb.tube([(0,.32,.72),(0,.34,.55),(0,.40,.5)],.028,K,8)
    mb.tube(sm([(.36,.60,.9),(.36,.48,1.0),(.36,.45,1.25),(.36,.45,1.52),(.33,.42,1.62),(.25,.36,1.60),(.19,.33,1.42),(.18,.36,1.16)]),.042,K,10); mb.cyl((.18,.36,1.24),(.18,.36,1.15),.06,'brass',12)
    # --- footplate: front drop plate, curve, running boards
    prof=[(.55,1.28),(1.0,1.28),(1.18,1.30),(1.34,1.38),(1.46,1.50),(1.60,1.575),(1.8,1.58)]
    top=[(y,z+.035) for y,z in prof]; mb.plate(prof+top[::-1],(-1.29,0,0),(0,1,0),(0,0,1),2.58,K,.008)
    for y,z in((.68,1.315),(.95,1.315)): rivets(mb,(-1.2,y,z),(1.2,y,z),18,(0,0,1),'smokeworn',.022)
    for s in(-1,1):
        a,b=sorted((s*.66,s*1.30)); mb.bb(a,b,1.78,10.45,1.58,1.615,K,.008); rivets(mb,(s*1.25,1.9,1.615),(s*1.25,10.3,1.615),46,(0,0,1),K,.012)
        mb.plate([(.6,1.14),(1.05,1.14),(1.22,1.17),(1.36,1.25),(1.5,1.38),(1.66,1.46),(10.45,1.46),(10.45,1.58),(1.6,1.58),(1.42,1.49),(1.28,1.36),(1.12,1.28),(.6,1.28)],(s*1.285-.015,0,0),(0,1,0),(0,0,1),.03,C,.006)
        rivets(mb,(s*1.30,1.9,1.52),(s*1.30,10.3,1.52),40,(s,0,0),C,.012)
        mb.bb(s*.60-.025,s*.60+.025,1.62,12.3,.98,1.58,K,.01); mb.bb(s*.60-.025,s*.60+.025,.60,1.62,.80,1.27,K,.01); mb.bb(s*.60-.025,s*.60+.025,4.7,11.6,.62,1.0,K,.01)
        # bogie frame, springs, stays
        mb.bb(s*.56-.02,s*.56+.02,1.05,4.6,.30,.60,K,.01); mb.tube([(s*.5,1.1,.35),(s*.5,2.8,.22),(s*.5,4.5,.35)],.03,K); mb.bb(s*.6-.06,s*.6+.06,2.5,3.1,.42,.70,K,.02)
        # cylinder block with valve chest, covers and bolts
        P=[(x*s,z) for x,z in rrect(.86,1.33,.62,1.50,(.10,.24,.10,.05))]; loft(mb,[[(x,y,z) for x,z in P] for y in(2.30,2.32,3.34,3.36)],K)
        for y,d in((2.30,-1),(3.36,1)):
            mb.lathe((s*1.10,y,ZC),(0,d,0),[(.215,0),(.215,.03),(.20,.045),(.10,.06),(.09,.09),(0,.095)],K,24)
            for i in range(10): mb.dome((s*1.10+.185*math.cos(i*TAU/10),y+d*.04,ZC+.185*math.sin(i*TAU/10)),(0,d,0),.018,'oilsteel')
            mb.lathe((s*1.02,y,1.33),(0,d,0),[(.12,0),(.12,.04),(.10,.055),(0,.06)],K,18)
        rivets(mb,(s*1.335,2.38,1.42),(s*1.335,3.28,1.42),8,(s,0,0),K,.014); rivets(mb,(s*1.31,2.38,.74),(s*1.31,3.28,.74),8,(s,0,0),K,.014)
        for y in(2.45,3.2): mb.tube([(s*1.1,y,.64),(s*1.1,y,.52),(s*1.0,y-.1,.40)],.018,'copper',6)
        # slide bars and bracket, valve rod
        for z in(ZC-.245,ZC+.245): mb.bb(s*1.12-.05,s*1.12+.05,3.36,5.05,z-.03,z+.03,'oilsteel',.008)
        mb.bb(min(s*.6,s*1.2),max(s*.6,s*1.2),4.98,5.06,ZC-.29,1.58,K,.012); mb.cyl((s*1.02,3.4,1.33),(s*1.02,4.98,1.33),.028,'oilsteel',10)
        # steam pipe from the smokebox to the cylinder
        mb.tube(sm([(s*.55,2.95,2.35),(s*.76,2.93,2.20),(s*.90,2.88,1.95),(s*1.0,2.85,1.60)]),.115,K,16); mb.lathe((s*.98,2.855,1.68),(s*.32,-.1,-1),[(.17,0),(.17,.05),(.12,.07)],K,18)
        mb.lathe((s*.70,2.94,2.24),(s*.8,-.05,-.5),[(.18,0),(.17,.04),(.12,.06)],K,18)
        # splashers with brass beading
        for y in DR:
            e=[(y+1.0*math.cos(t),.915+1.0*math.sin(t)) for t in np.linspace(math.radians(44.5),math.radians(135.5),18)]
            mb.plate([(p[0],max(p[1],1.612)) for p in e],(min(s*.63,s*1.02),0,0),(0,1,0),(0,0,1),.39,C,.008)
            mb.tube([(s*1.022,p[0],p[1]) for p in e],.018,'brass',8,rnd=.5); mb.tube([(s*1.024,y+.90*math.cos(t),.915+.90*math.sin(t)) for t in np.linspace(math.radians(52),math.radians(128),14)],.007,'gold',5)
        # sand boxes, brake gear, injector pipes, steps
        mb.box((s*.80,4.6,1.76),(.14,.22,.14),C,.03); mb.tube([(s*.8,4.6,1.5),(s*.80,4.62,1.2),(s*.78,4.62,.25)],.02,K,6)
        for y in DR: mb.box((s*.76,y+1.02,.86),(.045,.05,.24),K,.012); mb.tube([(s*.76,y+1.06,1.4),(s*.76,y+1.08,.5)],.025,K,6)
        mb.tube([(s*1.06,10.6,1.5),(s*1.08,10.2,1.30),(s*1.08,8.9,1.34),(s*1.02,8.4,1.42)],.03,'copper',8); mb.tube([(s*1.1,11.6,1.3),(s*1.12,11.3,1.0),(s*1.1,11.0,.7),(s*1.0,10.9,.45)],.035,'copper',8); mb.cyl((s*1.1,11.55,1.0),(s*1.1,11.25,1.0),.07,'brass',12)
        for z in(.48,.92): mb.bb(min(s*.95,s*1.30),max(s*.95,s*1.30),11.75,12.15,z-.015,z+.015,K,.008)
        for y in(11.77,12.13): mb.bb(s*1.1-.12,s*1.1+.12,y-.012,y+.012,.48,1.45,K,.006)
        # diagonal stay in front of the first splasher
        mb.plate([(3.72,2.12),(4.75,1.62),(3.72,1.62)][::-1],(s*.66-.01,0,0),(0,1,0),(0,0,1),.02,C,.004)
    # --- smokebox, saddle, door
    S='engsmoke'
    mb.lathe((0,1.62,ZB),(0,1,0),[(.60,0),(.80,.0),(.865,.02),(.875,.05),(.875,.09),(.845,.11),(.845,1.84),(.865,1.85),(.865,1.92),(.84,1.93)],S,56)
    for i in range(40): a=TAU*i/40; mb.dome((.832*math.cos(a),1.620,ZB+.832*math.sin(a)),(0,-1,0),.027,'smokeworn')
    for y in(1.80,3.30,3.50):
        for i in range(44):
            a=TAU*i/44
            if math.sin(a)>-.8: mb.dome((.845*math.cos(a) if y<3.4 else .865*math.cos(a),y,ZB+(.845 if y<3.4 else .865)*math.sin(a)),(math.cos(a),0,math.sin(a)),.022,'smokeworn')
    mb.plate([(-.62,1.5),(.62,1.5),(.60,1.72),(.72,2.02),(.5,2.0),(-.5,2.0),(-.72,2.02),(-.60,1.72)],(0,3.42,0),(1,0,0),(0,0,1),1.28,S,.012)
    mb.lathe((0,1.625,ZB),(0,-1,0),[(.70,-.02),(.70,.02),(.685,.035),(.62,.055),(.45,.10),(.22,.128),(0,.135)],S,48)
    for z in(-.24,.24):
        x1=.80; mb.tube([(.80,1.595,ZB+z),(.5,1.555,ZB+z),(.1,1.52,ZB+z),(-.12,1.52,ZB+z)],.03,'blacksteel',sec=[(-.028,-.012),(.028,-.012),(.028,.012),(-.028,.012)],up=(0,0,1)); mb.cyl((.80,1.58,ZB+z-.06),(.80,1.58,ZB+z+.06),.03,'blacksteel',10)
    mb.cyl((0,1.50,ZB),(0,1.44,ZB),.045,'oilsteel',12); mb.tube([(0,1.45,ZB),(-.17,1.43,ZB+.03)],.017,'oilsteel',8); mb.tube([(0,1.42,ZB),(-.03,1.41,ZB-.20)],.017,'oilsteel',8); mb.cyl((0,1.46,ZB),(0,1.40,ZB),.026,'brass',10)
    # front number plate 934
    mb.box((0,1.525,ZB+.41),(.27,.014,.10),K,.006); text(mb,'934',.20,(0,1.51,ZB+.408),(1,0,0),(0,0,1),'white',.01,bold=.004)
    # headlamp on its iron, lit
    mb.bb(-.03,.03,1.30,1.33,1.38,1.60,K,.006); mb.lathe((0,1.38,1.78),(0,-1,0),[(.12,0),(.165,.02),(.165,.20),(.18,.21),(.18,.25),(.155,.255)],'brass',28); mb.lathe((0,1.15,1.78),(0,-1,0),[(.152,0),(.145,.012),(.118,.022),(.112,.014),(.084,.034),(.078,.026),(.052,.044),(0,.048)],'headlamp',30); mb.lathe((0,1.15,1.78),(0,-1,0),[(.112,.013),(.118,.030),(.108,.030),(.104,.013)],'brass',30); mb.ball((0,1.098,1.78),.034,'lampbulb',14,9); mb.cyl((0,1.26,1.94),(0,1.26,2.0),.05,'brass',12); mb.bb(-.09,.09,1.16,1.36,1.58,1.62,K,.01)
    # --- boiler barrel, taper, bands
    for a,b,r,q in((3.55,5.05,.80,.805),(5.05,7.82,.805,.885)): loft(mb,[section(a,r),section(b,q)],C)
    rr=lambda y:.80+.005*min((y-3.55)/1.5,1)+(.08*(y-5.05)/2.77 if y>5.05 else 0)
    for y in(3.60,4.35,5.05,6.0,6.95,7.76): mb.lathe((0,y-.03,ZB),(0,1,0),[(rr(y)-.01,0),(rr(y)+.011,.004),(rr(y)+.011,.056),(rr(y)-.01,.06)],C,56); mb.lathe((0,y-.036,ZB),(0,1,0),[(rr(y),0),(rr(y)+.013,.002),(rr(y)+.013,.012),(rr(y),.014)],'gold',56); mb.lathe((0,y+.022,ZB),(0,1,0),[(rr(y),0),(rr(y)+.013,.002),(rr(y)+.013,.012),(rr(y),.014)],'gold',56)
    # Belpaire firebox
    loft(mb,[firebox_ring(7.80,.84,3.40,1.62,.70),firebox_ring(7.86,.885,3.455,1.62,.74),firebox_ring(9.2,.90,3.475,1.62,.76),firebox_ring(10.42,.915,3.49,1.62,.78)],C)
    for y in(8.35,9.1,9.85):
        for s in(-1,1):
            for z in(2.35,2.6,2.85,3.05): mb.dome((s*.90,y,z),(s,0,0),.02,C)
    for s in(-1,1): 
        for y in(8.1,8.75,9.4,10.05): mb.cyl((s*.62,y,3.42),(s*.64,y,3.475),.035,'brass',10)
    # chimney with copper cap, safety valve cover, top feed
    mb.lathe((0,2.72,3.30),(0,0,1),[(.50,-.02),(.42,.05),(.33,.12),(.285,.20),(.265,.32),(.262,.44),(.275,.455)],S,36); mb.lathe((0,2.72,3.755),(0,0,1),[(.275,0),(.28,.03),(.33,.07),(.355,.10),(.35,.125),(.31,.135),(.27,.14)],'copper',36); mb.lathe((0,2.72,3.895),(0,0,1),[(.285,0),(.285,.03),(.225,.03),(.215,-.25),(0,-.26)],'engsmoke',36)
    mb.lathe((0,6.35,3.36),(0,0,1),[(.36,-.02),(.30,.05),(.235,.13),(.20,.24),(.195,.36),(.215,.40),(.235,.42),(.23,.435),(.19,.44),(.17,.40),(0,.38)],'brass',32)
    for s in(-1,1): mb.ball((s*.30,6.38,3.46),.17,C,14,9,(1,1.1,.95)); mb.tube(sm([(s*.42,6.40,3.44),(s*.66,6.42,3.2),(s*.84,6.44,2.75),(s*.88,6.5,2.2),(s*.84,6.6,1.65)]),.04,C,10)
    # handrails run round the smokebox front
    hr=[(.90,10.42,2.98),(.90,6,2.98),(.895,2.2,2.98),(.88,1.75,2.98),(.80,1.56,3.02),(.62,1.52,3.20),(.35,1.52,3.38)]
    for s in(-1,1):
        mb.tube(sm([(s*x,y,z) for x,y,z in hr]),.014,'oilsteel',8)
        for y in(2.1,3.2,4.4,5.7,7.0,8.3,9.6): mb.cyl((s*.72,y,2.95),(s*.90,y,2.98),.022,'oilsteel',8); mb.ball((s*.90,y,2.98),.034,'oilsteel',8,6)
        mb.tube([(s*.88,3.6,2.70),(s*.90,7.0,2.72),(s*.93,10.4,2.75)],.014,'copper',6)
    mb.tube(sm([(-.35,1.52,3.38),(-.17,1.52,3.455),(.17,1.52,3.455),(.35,1.52,3.38)]),.014,'oilsteel',8)
    # --- cab
    for s in(-1,1):
        x=s*1.30-.02; f=lambda q,m=C,t=.04:mb.plate(q,(x,0,0),(0,1,0),(0,0,1),t,m,.007)
        f([(10.42,1.30),(12.22,1.30),(12.22,2.28),(12.12,2.33),(11.78,2.36),(10.42,2.36)]); f([(10.42,2.36),(10.60,2.36),(10.60,3.18),(10.42,3.18)]); f([(11.40,2.36),(11.70,2.36),(11.62,2.62),(11.62,2.95),(11.80,3.18),(11.40,3.18)]); f([(10.60,3.04),(11.40,3.04),(11.40,3.18),(10.60,3.18)])
        mb.plate([(10.60,2.36),(11.40,2.36),(11.40,3.04),(10.60,3.04)],(x+.012,0,0),(0,1,0),(0,0,1),.01,'cleanglass',.001)
        X=s*1.322; line_rect(mb,X,10.60,12.08,1.44,2.24,s); line_rect(mb,X-s*.002,10.565,12.115,1.405,2.275,s,K,.008)
        for q in((10.60,11.40,2.355,2.375),(10.60,11.40,3.025,3.045),(10.595,10.615,2.36,3.04),(11.385,11.405,2.36,3.04)): mb.bb(X-.012,X+.012,*q,'brass',.003)
        rivets(mb,(s*1.32,10.47,1.36),(s*1.32,10.47,3.12),16,(s,0,0),C,.013); rivets(mb,(s*1.32,12.17,1.36),(s*1.32,12.17,2.2),8,(s,0,0),C,.013)
        mb.box((s*1.327,11.34,1.86),(.012,.27,.125),'brass',.006); mb.box((s*1.333,11.34,1.86),(.011,.25,.105),K,.004); text(mb,'934',.19,(s*1.343,11.34,1.858),(0,s,0),(0,0,1),'brass',.01,bold=.004)
        mb.tube([(s*1.34,12.26,1.45),(s*1.36,12.27,1.55),(s*1.36,12.27,2.5),(s*1.34,12.26,2.6)],.016,'oilsteel',8)
    # front sheet with two spectacle windows
    for q in([(-1.28,1.62),(-.93,1.62),(-.93,3.30),(-1.05,3.36),(-1.28,3.18)],[(1.28,1.62),(1.28,3.18),(1.05,3.36),(.93,3.30),(.93,1.62)]): mb.plate(q,(0,10.46,0),(1,0,0),(0,0,1),.04,C,.006)
    a=np.linspace(math.radians(152),math.radians(28),15); rf=lambda R,h:[(R*math.cos(t),h+R*math.sin(t)) for t in a]
    ar=rf(1.49,2.24); mb.plate(ar+[(1.28,3.12),(.93,3.36),(.6,3.44),(-.6,3.44),(-.93,3.36),(-1.28,3.12)],(0,10.46,0),(1,0,0),(0,0,1),.04,C,.004)
    out=rf(1.535,2.265); inn=rf(1.50,2.265)
    mb.plate(out+inn[::-1],(0,12.72,0),(1,0,0),(0,0,1),2.52,'roofgrey',.006)
    for y in(10.30,10.95,11.6,12.25,12.62):
        for t in a[1:-1]: mb.dome((1.535*math.cos(t),y,2.265+1.535*math.sin(t)),(math.cos(t),0,math.sin(t)),.017,'roofgrey')
    mb.bb(-1.27,1.27,10.5,12.5,1.60,1.64,'sleeper',.01)
    # backhead: fire door, gauges, regulator, pipes
    mb.plate([(p[0]*.98,p[2]) for p in firebox_ring(0,.90,3.42,1.64,.78)],(0,10.62,0),(1,0,0),(0,0,1),.12,K,.02); mb.box((0,10.64,2.08),(.17,.02,.12),'fire',.01); mb.box((-.22,10.66,2.08),(.10,.02,.14),K,.01); mb.box((.24,10.66,2.08),(.08,.02,.14),K,.01)
    for x,z,r in((-.35,3.02,.09),(.05,3.10,.10),(.38,3.0,.09),(-.6,2.8,.07)): mb.cyl((x,10.62,z),(x,10.70,z),r,'brass',18); mb.cyl((x,10.70,z),(x,10.705,z),r*.8,'signcream',18)
    mb.tube([(-.3,10.70,2.7),(.05,10.76,2.62),(.42,10.70,2.55)],.022,'oilsteel',8)
    for x in(-.5,-.15,.25,.55): mb.tube([(x,10.64,2.95),(x,10.70,2.7),(x*1.1,10.68,2.35),(x*1.1,10.64,2.2)],.014,'copper',6)
    for s in(-1,1): mb.box((s*.95,11.2,1.95),(.22,.3,.32),'leather',.03)
    return mb
def tender():
    mb=MB(120); K='engblack';C='crimson'
    mb.bb(-1.24,1.24,12.62,18.52,1.24,1.36,K,.012); mb.bb(-1.27,1.27,18.50,18.58,.76,1.34,'beamred',.012)
    P=lambda s:[(1.265*s,1.36),(1.265*s,2.72),(1.28*s,2.80),(1.315*s,2.86),(1.32*s,3.12)]
    for s in(-1,1):
        q=P(s); inn=[(x-s*.045,z) for x,z in q]; sec=q+inn[::-1]
        ys=(12.66,18.46); mb_top=[]
        hh=lambda y,z:z if z<3.0 else z-(.22 if y>17.3 else (.22*max(0,(y-16.9)/.4)))
        Y=[12.66,16.9,17.1,17.3,18.46]; loft(mb,[[(x,y,hh(y,z)) for x,z in sec] for y in Y],C)
        mb.tube([(s*1.30,y,hh(y,3.12)+.004) for y in Y],.018,C,8)
        X=s*1.267; line_rect(mb,X,12.84,18.28,1.56,2.60,s); line_rect(mb,X-s*.001,12.79,18.33,1.51,2.65,s,K,.012); 
        for y in np.arange(13.35,18.2,.80): rivets(mb,(X,y,1.62),(X,y,2.54),12,(s,0,0),C,.0105)
        rivets(mb,(X,12.72,1.42),(X,18.42,1.42),52,(s,0,0),C,.012); rivets(mb,(s*1.318,12.8,2.93),(s*1.318,18.3,2.93) ,40,(s,0,0),C,.0105); rivets(mb,(X,12.72,2.70),(X,18.42,2.70),52,(s,0,0),C,.0105)
        # outside frames, axle boxes, springs, hangers
        fr=[(12.75,1.24),(18.5,1.24),(18.5,1.0)]
        for y in TN[::-1]: fr+=[(y+.62,.95),(y+.36,.62),(y-.36,.62),(y-.62,.95)]
        fr+=[(12.75,1.0)]; mb.plate(fr,(s*.99-.02,0,0),(0,1,0),(0,0,1),.04,K,.008)
        for y in TN:
            mb.box((s*1.07,y,.60),(.075,.14,.17),K,.025); mb.cyl((s*1.14,y,.62),(s*1.165,y,.62),.075,K,14)
            for i in range(5): mb.bb(s*1.06-.045,s*1.06+.045,y-.46+i*.075,y+.46-i*.075,.86+i*.032,.888+i*.032,K,.005)
            for d in(-.46,.46): mb.cyl((s*1.06,y+d,.87),(s*1.06,y+d,1.22),.022,K,8)
            mb.tube([(s*.88,y+.72,1.2),(s*.88,y+.70,.35)],.028,K,6)
        for z in(.50,.92): mb.bb(min(s*1.0,s*1.30),max(s*1.0,s*1.30),12.62,12.98,z-.015,z+.015,K,.008)
        for y in(12.64,12.96): mb.bb(s*1.13-.12,s*1.13+.12,y-.012,y+.012,.50,1.24,K,.006)
        p=(s*.87,18.58,1.03); mb.lathe(p,(0,1,0),[(.18,0),(.18,.03),(.13,.05),(.12,.2),(.08,.21),(.08,.27),(.21,.29),(.225,.31),(.22,.36),(.1,.385),(0,.388)],'beamred',20)
        mb.tube([(s*1.30,12.60,1.5),(s*1.33,12.58,1.6),(s*1.33,12.58,2.75),(s*1.30,12.60,2.85)],.017,'oilsteel',8)
    mb.plate([(-1.265,1.36),(1.265,1.36),(1.265,2.72),(1.315,2.88),(-1.315,2.88),(-1.265,2.72)],(0,18.50,0),(1,0,0),(0,0,1),.045,C,.008); mb.plate([(-1.25,1.36),(1.25,1.36),(1.25,2.45),(-1.25,2.45)],(0,12.72,0),(1,0,0),(0,0,1),.05,K,.008)
    mb.bb(-1.22,1.22,12.8,18.45,2.30,2.42,K,.01); mb.box((0,17.95,2.68),(.55,.42,.26),K,.10); mb.cyl((0,17.95,2.92),(0,17.95,2.99),.24,K,20)
    for s in(-1,1): mb.box((s*.95,13.2,2.62),(.22,.35,.2),K,.03)
    rng=np.random.default_rng(5); n=1500; x=rng.uniform(-1.14,1.14,n); y=rng.uniform(13.3,17.4,n); hz=2.42+.60*np.clip(1-(np.abs(x)/1.35)**2.4,0,1)*np.clip((17.75-y)/1.3,0,1)*np.clip((y-12.9)/.7,0,1)
    z=hz*1-rng.uniform(0,.10,n); R=np.array([np.array(Matrix.Rotation(rng.uniform(0,6.3),3,Vector(rng.normal(size=3)).normalized())) for _ in range(n)]); H=rng.uniform(.03,.085,(n,3)); mb.bricks(np.stack([x,y,np.maximum(z,2.46)],1),H,'coal',.02,R,.008)
    mb.bb(-1.2,1.2,13.0,17.5,2.40,2.47,'coal',.01); return mb
def coach():
    mb=MB(130); C='crimson_coach';K='engblack'; y0,y1=19.55,38.5
    side=[(1.24,1.02),(1.31,1.25),(1.335,1.7),(1.335,2.6),(1.30,3.0)]; roof=[(1.25*math.cos(t)**.8 if math.cos(t)>0 else 0,3.05+.66*math.sin(t)) for t in np.linspace(.12,math.pi/2,9)]
    # window band is built from posts and rails so the glass is really recessed
    W=[]; y=y0+.75; doors=[]
    kinds='dwwwwwwdwwwwwwd'; pit=(y1-y0-.9)/len(kinds)
    for i,k in enumerate(kinds): W.append((y0+.45+pit*(i+.5),.30 if k=='d' else .46,k))
    for s in(-1,1):
        q=[(x*s,z) for x,z in side[:4]]; low=[(1.24,1.02),(1.31,1.25),(1.335,1.7),(1.335,1.98)]; up=[(1.335,2.68),(1.325,2.85),(1.30,3.02)]
        for L_ in(low,up): sec=[(x*s,z) for x,z in L_]+[((x-.04)*s,z) for x,z in L_[::-1]]; loft(mb,[[(x,y,z) for x,z in sec] for y in(y0,y0+.01,y1-.01,y1)],C)
        e=y0
        for yc,w,k in W+[(y1+1,1,'e')]: 
            b=min(yc-w,y1); mb.bb(min(s*1.295,s*1.335),max(s*1.295,s*1.335),e,b,1.98,2.68,C,.004); e=yc+w
            if k=='e': break
            mb.bb(min(s*1.285,s*1.30),max(s*1.285,s*1.30),yc-w,yc+w,1.98,2.68,'cleanglass',.002)
            for a in((yc-w,yc+w,1.975,2.0),(yc-w,yc+w,2.66,2.685),(yc-w-.004,yc-w+.02,1.98,2.68),(yc+w-.02,yc+w+.004,1.98,2.68)): mb.bb(s*1.325-.014,s*1.325+.014,*a,'brass' if k!='d' else C,.004)
            if k=='w': mb.bb(s*1.31-.01,s*1.31+.01,yc-w,yc+w,2.46,2.485,C,.003)
            else:
                for yy in(yc-w-.13,yc+w+.13): mb.bb(s*1.335-.002,s*1.335+.004,yy-.006,yy+.006,1.1,2.95,K,.001)
                mb.cyl((s*1.335,yc+w+.07,1.86),(s*1.37,yc+w+.07,1.86),.022,'brass',8); mb.tube([(s*1.37,yc+w+.05,1.86),(s*1.37,yc+w-.1,1.86)],.012,'brass',6); mb.tube([(s*1.34,yc-w-.2,1.5),(s*1.37,yc-w-.2,1.55),(s*1.37,yc-w-.2,2.3),(s*1.34,yc-w-.2,2.35)],.012,'brass',6)
        for z in(1.80,1.86,2.80): mb.bb(min(s*1.334,s*1.341),max(s*1.334,s*1.341),y0+.03,y1-.03,z-.010,z+.010,'gold',.001)
        # curtains
        for yc,w,k in W:
            if k=='w':
                for d in(-1,1): mb.plate([(yc+d*w,2.0),(yc+d*(w-.13),2.0),(yc+d*(w-.10),2.35),(yc+d*(w-.18),2.66),(yc+d*w,2.66)],(s*1.24-.01,0,0),(0,1,0),(0,0,1),.02,'canvas',.004)
    full=[(-x,z) for x,z in roof]+[(x,z) for x,z in roof[::-1][1:]]; full=[(-1.33,3.0)]+full+[(1.33,3.0)]
    loft(mb,[[(x*k,y,3.0+(z-3.0)*k) for x,z in full] for y,k in((y0-.03,.97),(y0+.02,1),(y1-.02,1),(y1+.0,.97))],'roofgrey')
    for i,y in enumerate(np.linspace(y0+1.2,y1-1.2,9)): s=(-1)**i; mb.lathe((s*.45,y,3.60),(0,0,1),[(.10,-.03),(.10,.05),(.13,.06),(.12,.10),(0,.13)],'roofgrey',14)
    for y in np.linspace(y0+2.1,y1-2.1,8): mb.tube([(x,y,z+.004) for x,z in full[1:-1]],.012,'roofgrey',6)
    # ends, gangway, floor, partitions
    pr=[(x,z) for x,z in side]; endp=[(-x,z) for x,z in pr]+[(x,z) for x,z in full[1:-1]]+[(x,z) for x,z in pr[::-1]]
    for y in(y0+.05,y1): mb.plate(endp,(0,y,0),(1,0,0),(0,0,1),.05,C,.006)
    for y,d in((y0,-1),): mb.bb(-.46,.46,y-.14,y,1.15,3.1,'canvas',.03); mb.bb(-.32,.32,y-.15,y-.13,1.25,2.95,K,.01)
    mb.bb(-1.2,1.2,y0+.05,y1-.05,1.02,1.12,'sleeper',.01)
    for i in range(1,len(kinds)): 
        yy=y0+.45+pit*i; mb.bb(-1.24,.35,yy-.02,yy+.02,1.12,2.95,'wood_bench',.005); mb.bb(-1.2,.3,yy+.03,yy+.26,1.12,1.95,'curtain',.05)
    mb.bb(.36,.40,y0+1.6,y1-1.6,1.12,2.0,'wood_bench',.005)
    # underframe
    for s in(-1,1): 
        mb.bb(s*1.18-.03,s*1.18+.03,y0+.1,y1-.1,.92,1.02,K,.01); p=(s*.87,y0+.02,1.03); mb.lathe(p,(0,-1,0),[(.14,0),(.12,.03),(.11,.18),(.07,.19),(.07,.24),(.21,.26),(.225,.28),(.22,.32),(0,.345)],K,18)
        mb.tube([(s*1.1,y0+4.6,.92),(s*1.1,y0+6.6,.5),(s*1.1,y1-6.6,.5),(s*1.1,y1-4.6,.92)],.025,K,6)
        for yy in(y0+6.6,y1-6.6): mb.cyl((s*1.1,yy,.5),(s*1.1,yy,.95),.02,K,6)
        mb.box((s*.95,(y0+y1)/2-.9,.66),(.22,.55,.22),K,.03); mb.box((s*.95,(y0+y1)/2+.8,.70),(.22,.4,.18),K,.03)
        for c in((CB[0]+CB[1])/2,(CB[2]+CB[3])/2):
            mb.plate([(c-1.85,.42),(c-1.6,.36),(c-1.0,.56),(c-.5,.34),(c+.5,.34),(c+1.0,.56),(c+1.6,.36),(c+1.85,.42),(c+1.85,.60),(c+.8,.78),(c-.8,.78),(c-1.85,.60)],(s*.98-.025,0,0),(0,1,0),(0,0,1),.05,K,.01)
            for y in(c-1.3,c+1.3): mb.box((s*1.03,y,.47),(.07,.13,.13),K,.02)
            for y in(c-.25,c+.25): mb.tube([(s*1.02+.05*math.cos(t),y+.05*math.sin(t),.36+.012*t) for t in np.linspace(0,30,60)],.014,K,5)
            mb.cyl((s*.6,c,.55),(s*.95,c,.55),.06,K,10)
    for c in((CB[0]+CB[1])/2,(CB[2]+CB[3])/2): mb.box((0,c,.62),(.95,.25,.12),K,.03); mb.cyl((0,c,.7),(0,c,.95),.25,K,16)
    # chain coupling to the tender
    for dx in(-.04,.04): mb.tube([(dx,18.55,1.0),(dx,18.9,.86),(dx,19.3,.86),(dx,19.55,1.0)],.018,K,6)
    mb.tube([(-.3,18.58,1.2),(-.3,18.75,1.25),(-.3,18.95,.85),(-.3,19.2,.85),(-.3,19.4,1.25),(-.3,19.56,1.2)],.04,K,8); return mb
def loco_snow():
    """snow that settled on the cold front end: footplate, running boards, buffer tops. The hot boiler stays bare"""
    from step3_platform import snow_on
    def mask(X,Y,H):
        q=np.stack([X.ravel(),Y.ravel(),np.full(X.size,5.1)],1); n=fbm(q*2.6,3).reshape(X.shape)
        fp=(Y>.50)&(Y<1.12)&(H<np.where(Y<1.15,1.355,1.64))&(n>.02+.25*np.exp(-(X/.35)**2)); rb=(Y>=1.62)&(Y<11.)&(np.abs(X)>.93)&(H<1.70)&(n>.08); bf=(Y<.36)&(np.abs(np.abs(X)-.87)<.24)&(H>1.12)
        return fp|rb|bf
    return snow_on(cached('loco',loco,__file__),12,.018,.075,.05,mask=mask,box=(-1.35,1.35,-.02,11.1),soft=4.5,grow=12)
def build(MAG,at=(L.ENG_X,L.ENG_Y,L.RAIL_Z)):
    pc=lambda n,f:cached(n,f,__file__); T=bpy.data.objects.new('TRAIN',None); T.location=at; MAG.objects.link(T)
    def put(n,me,loc=(0,0,0),rz=0):
        o=bpy.data.objects.new(n,me); MAG.objects.link(o); o.parent=T; o.location=loc; o.rotation_euler=(0,0,rz); return o
    put('ENG_loco',pc('loco',loco)); put('ENG_snow',pc('loco_snow',loco_snow)); put('ENG_tender',pc('tender',tender)); put('ENG_coach',pc('coach',coach))
    d=pc('w_drive',lambda:wheelset(RD,20,True,1)); dm=pc('w_main',lambda:wheelset(RD,20,'main',1)); b=pc('w_bogie',lambda:wheelset(RB,10,False,2)); t=pc('w_tender',lambda:wheelset(RT,14,False,3))
    for i,y in enumerate(DR): put(f'WD{i}',dm if i==1 else d,(0,y,RD))
    for i,y in enumerate(BG): put(f'WB{i}',b,(0,y,RB))
    for i,y in enumerate(TN): put(f'WT{i}',t,(0,y,RT))
    for i,y in enumerate(CB): put(f'WC{i}',b,(0,y,RB))
    c=pc('coupling',coupling); r=pc('conrod',conrod); h=pc('crosshead',crosshead)
    for s in(-1,1):
        put(f'ROD_c{s}',c,rz=0); put(f'ROD_m{s}',r); put(f'ROD_x{s}',h)
        if s<0: 
            for n in('ROD_c','ROD_m','ROD_x'): bpy.data.objects[f'{n}{s}'].scale=(-1,1,1)
    # working lamps carried by the engine
    for n,p,e,col,rr in(('L_cab',(0,11.3,2.45),70,(1,.42,.12),.12),('L_fire',(0,10.85,2.05),34,(1,.30,.06),.10),('L_head',(0,1.02,1.80),26,(1,.80,.50),.10)):
        l=point(MAG,n,p,e,col,rr); l.parent=T
    for i,y in enumerate(np.linspace(20.9,37.2,7)): l=point(MAG,f'L_coach{i}',(0.55,y,2.72),16,(1,.60,.25),.12); l.parent=T
    pose(0.); return T
def pose(shift):
    """put train, wheels and rods where they belong for this train_shift_y; returns the values for keying"""
    d=-shift; O=bpy.data.objects; O['TRAIN'].location=(L.ENG_X,L.ENG_Y+shift,L.RAIL_Z)
    for k,n,r in(('WD',3,RD),('WB',2,RB),('WT',3,RT),('WC',4,RB)):
        for i in range(n): O[f'{k}{i}'].rotation_euler.x=d/r+(PH if k=='WD' else 0)
    for s in(-1,1):
        a=d/RD+PH+(0 if s<0 else math.pi/2); y,z=DR[1]+THROW*math.cos(a),RD+THROW*math.sin(a)
        O[f'ROD_c{s}'].location=(s*.985,y,z); O[f'ROD_m{s}'].location=(s*1.12,y,z); g=math.asin((z-ZC)/CROD); O[f'ROD_m{s}'].rotation_euler.x=g
        O[f'ROD_x{s}'].location=(s*1.12,y-CROD*math.cos(g),ZC)
PH=math.radians(200)
if __name__=='__main__':
    reset(); sc=bpy.context.scene; M=coll('MAG'); build(M,(0,0,0)); O=bpy.data.objects
    O['TRAIN'].location=(0,0,0)
    fl=MB(1); fl.bb(-30,30,-30,60,-.3,-.09,'coping')
    for s in(-1,1): fl.bb(s*.7525-.035,s*.7525+.035,-20,50,-.09,0,'rail')
    fl.obj('fl',M,'ord')
    for l in [o for o in O if o.type=='LIGHT']: l.data.energy*=.25
    print('TRIS',sum(len(o.data.loops)-2*len(o.data.polygons) for o in M.objects if o.type=='MESH')//1000,'k')
    studio(sc,(5.2,-7.2,3.0),(-.1,3.6,1.75),44,'tests/engine_a.png',(960,720),40,center=(0,5,2),size=14,strength=1.6)
    aim(sc.camera,(13,3.5,4.2),(0,10.6,1.7)); sc.camera.data.angle=math.radians(62); sc.render.filepath=os.path.join(HERE,'tests/engine_b.png'); bpy.ops.render.render(write_still=True)
