# Fifteen painted figures, 1.7 cm tall, winter coats of 1885. One mesh, colour per vertex.
import numpy as np, math
def lathe(prof,n=18,sx=1.,sy=.78,dy=None):
    P=np.array(prof,float);a=np.arange(n)/n*2*np.pi;V=np.stack([np.cos(a)[None]*P[:,:1]*sx,np.sin(a)[None]*P[:,:1]*sy,np.broadcast_to(P[:,1:2],(len(P),n))],-1)
    if dy is not None: V[...,1]+=np.array(dy)[:,None]*np.clip(np.sin(a),0,1)[None]
    F=[(k*n+i,k*n+(i+1)%n,(k+1)*n+(i+1)%n,(k+1)*n+i) for k in range(len(P)-1) for i in range(n)];return V.reshape(-1,3),F
def tube(p,q,r0,r1,n=8):
    p,q=np.array(p,float),np.array(q,float);d=(q-p)/np.linalg.norm(q-p);u=np.cross(d,[.3,.9,.1]);u/=np.linalg.norm(u);v=np.cross(d,u);a=np.arange(n)/n*2*np.pi;T=np.array([-.02,.15,.85,1.02]);R=np.array([.3*r0,r0,r1,.3*r1]);L=np.linalg.norm(q-p)
    V=np.concatenate([p+d*t*L+r*(np.cos(a)[:,None]*u+np.sin(a)[:,None]*v) for t,r in zip(T,R)]);F=[(k*n+i,k*n+(i+1)%n,(k+1)*n+(i+1)%n,(k+1)*n+i) for k in range(3) for i in range(n)];return V,F
SKIN=(.55,.30,.20);COATS=[(.012,.012,.016),(.020,.030,.055),(.030,.045,.028),(.075,.040,.020),(.045,.042,.045),(.10,.055,.022)];DRESS=[(.16,.018,.022),(.022,.060,.042),(.030,.045,.11),(.10,.035,.06),(.13,.075,.022)];SHAWL=[(.22,.12,.035),(.10,.02,.02),(.16,.15,.13),(.03,.05,.09)]
def person(woman,q):
    parts=[];add=lambda vf,c:parts.append((vf[0],vf[1],c));hd=1.45 if not woman else 1.40
    if woman:
        c=DRESS[q.integers(len(DRESS))];sh=SHAWL[q.integers(len(SHAWL))]
        add(lathe([(.30,.0),(.335,.03),(.31,.25),(.24,.55),(.16,.82),(.105,.95),(.125,1.05),(.15,1.16),(.145,1.24),(.06,1.31)],22,1,.92,[.10,.10,.12,.13,.10,.03,0,0,0,0]),c)
        add(lathe([(.235,.78),(.225,.86),(.20,1.02),(.175,1.18),(.13,1.27),(.055,1.33)],18,1,.85),sh);add(tube((-.15,0,1.18),(-.05,-.19,.92),.055,.045),sh);add(tube((.15,0,1.18),(.05,-.19,.92),.055,.045),sh);add(tube((-.09,-.20,.92),(.09,-.20,.92),.06,.06),(.05,.035,.03))
        add(lathe([(.02,hd-.10),(.07,hd-.05),(.083,hd),(.07,hd+.05),(.02,hd+.085)],14,1,1),SKIN);add(lathe([(.075,hd-.06),(.115,hd-.02),(.12,hd+.04),(.105,hd+.11),(.05,hd+.155),(.01,hd+.165)],16,1,1.,[.03]*6),c)
    else:
        c=COATS[q.integers(len(COATS))]
        for s in (-1,1): add(tube((s*.075,0,.02),(s*.07,0,.52),.062,.075),(.012,.011,.012));add(tube((s*.075,-.09,.03),(s*.075,.06,.035),.04,.045),(.008,.007,.006))
        add(lathe([(.20,.36),(.215,.40),(.185,.70),(.150,.93),(.165,1.08),(.195,1.20),(.175,1.28),(.07,1.35)],18),c);add(lathe([(.075,1.29),(.10,1.32),(.085,1.37)],14,1,1),SHAWL[q.integers(len(SHAWL))])
        b=q.random();add(tube((-.19,0,1.22),(-.24,-.05,.90),.060,.052),c);add(tube((-.24,-.05,.92),(-.20,-.14,.70),.052,.042),c);
        if b<.35: add(tube((.19,0,1.22),(.30,-.12,1.02),.06,.05),c);add(tube((.30,-.12,1.02),(.27,-.26,1.22),.05,.04),c);add(tube((.33,-.27,.02),(.27,-.27,1.22),.013,.013),(.05,.03,.015))
        else: add(tube((.19,0,1.22),(.24,-.05,.90),.060,.052),c);add(tube((.24,-.05,.92),(.20,-.14,.70),.052,.042),c)
        add(lathe([(.02,hd-.10),(.07,hd-.05),(.082,hd),(.075,hd+.05),(.05,hd+.08)],14,1,1),SKIN);hat=(.008,.008,.010);add(lathe([(.085,hd+.045),(.150,hd+.05),(.150,hd+.062),(.088,hd+.066),(.086,hd+.20),(.092,hd+.255),(.0,hd+.258)],18,1,1.05),hat)
    return parts
# x, y, woman. Every place is outside the picture around frame 80 (measured), so nobody pops in
PLACES=[(-.9,-6.3,0),(-.1,-5.9,1),(.7,-6.5,0),(.15,-7.0,0),(1.5,-5.9,1),(4.6,-5.0,0),(5.4,-4.7,1),(6.1,-5.2,0),(5.2,-5.7,1),(-16.6,-5.4,0),(-17.4,-5.0,1),(-17.9,-5.7,0),(-17.0,-6.1,0),(10.6,-5.4,0),(11.4,-5.7,1)]
SHOW_AT=80
def build():
    q=np.random.default_rng(18);V=[];F=[];C=[];o=0;G=[(-.0,-6.3),(5.3,-5.1),(-17.2,-5.5),(11,-5.5)]
    for x,y,w in PLACES:
        gx,gy=min(G,key=lambda p:abs(p[0]-x));a=math.atan2(gy-y,gx-x)+math.pi/2+q.normal(0,.5) if q.random()<.6 else math.pi+q.normal(0,.5);s=q.uniform(.94,1.04);c_,s_=math.cos(a),math.sin(a);tl=q.normal(0,.03,2)
        for v,f,c in person(w,q):
            v=v*s;v=v+np.c_[v[:,2]*tl[0],v[:,2]*tl[1],v[:,2]*0];v=np.c_[v[:,0]*c_-v[:,1]*s_+x,v[:,0]*s_+v[:,1]*c_+y,v[:,2]+.035];V.append(v);F+=[tuple(int(i)+o for i in p) for p in f];C.append(np.tile(np.array(c)*q.uniform(.85,1.2),(len(v),1)));o+=len(v)
    return np.concatenate(V),F,np.concatenate(C)
