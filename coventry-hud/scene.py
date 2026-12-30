from geo import *
from scipy.optimize import least_squares
def T(*o):return tri(*o)[0]
# railings: (pixel, frame) pairs measured by hand
ap1=T(((702,1013),0),((490,955),72));p1=T(((885,1115),0),((652,1060),72));p2=T(((1038,1195),0),((795,1145),72));b1=T(((565,1080),0),((367,1030),72));la1=T(((690,1135),0),((475,1080),72));pz=T(((765,1052),0),((545,995),72))
ap2=T(((1035,1080),0),((490,948),180));b2=T(((1000,1090),0),((462,962),180));q2=T(((1110,1115),0),((545,990),180));la2=T(((1030,1190),0),((475,1072),180))
def rail(ap,b,p,la,posts):
    d=(p-ap);d=d/np.linalg.norm(d);S=[(b,ap),(ap,ap+d*7)];lo=la-ap;S+=[(b+lo,ap+lo),(ap+lo,ap+lo+d*7),(b,b-[0,0,1.25])]
    for t in posts:c=ap+d*t;S.append((c,c-[0,0,1.25]))
    return S
def tt(ap,p,x):d=(p-ap)/np.linalg.norm(p-ap);return (x-ap)@d
RAILS=rail(ap1,b1,p2,la1,[tt(ap1,p2,x) for x in(pz,p1,p2)]+[tt(ap1,p2,p2)+k*(tt(ap1,p2,p2)-tt(ap1,p2,p1)) for k in(1,2)])
st=tt(ap2,q2,q2);p3=T(((643,1055),180),((830,1130+8),72)) if False else None
RAILS+=rail(ap2,b2,q2,la2,[st,st+1.0*1.25,st+2.5,st+3.75])
ap3=T(((855,1030),180),((672,987),240),((312,915),330));b3=T(((820,1040),180),((637,1003),240),((280,930),330));q3=T(((855,1098),240),((538,1108),330));m3=T(((737,1028),240),((425,1020),330));la3=T(((845,1138),180),((650,1102),240),((265,1040),330))
_s=tt(ap3,q3,m3);_g=tt(ap3,q3,q3)-_s;R3=rail(ap3,b3,q3,la3,[_s,_s+_g,_s+2*_g,_s+3*_g]);RAILS+=R3
def T9(k,D):return tri(*[(np.array(v[k])/.75,n) for n,v in D.items()])
D2={170:((391,719),(370,727),(435,750),(380,812),(353,820)),210:((271,680),(252,695),(308,718),(255,780),(233,790),(369,764)),250:((145,652),(130,666),(167,685),(121,754),(98,767),(212,734))}
D3={290:((357,711),(338,728),(401,743),(338,805),(313,815),(468,795)),370:((92,655),(71,672),(101,685),(42,758),(25,773),(154,739)),240:((504,740),(478,752),(553,771),(488,826),(463,835),(641,823))}
D4={330:((543,755),(518,762),(591,783),(528,839),(499,845)),370:((445,737),(422,749),(489,762),(425,827),(401,837)),410:((318,705),(297,718),(355,738),(293,802),(269,812))}
RR=[RAILS[:len(rail(ap1,b1,p2,la1,[1]*5))]];ER=[]
for D in(D2,D3,D4):
    q=[T9(k,D) for k in range(5)];ER.append(round(max(e for _,e in q),1));ap,b_,p_,la_=[q[k][0] for k in range(4)];P2=T9(5,{n:v for n,v in D.items() if len(v)>5})[0] if D is not D4 else p_+(p_-ap)*2
    t1=tt(ap,P2,p_);t2=tt(ap,P2,P2);RR.append(rail(ap,b_,P2,la_,[t1,t2,2*t2-t1,3*t2-2*t1]))
R3=RR[2]+RR[3];RAILS=sum(RR,[])
def vline(ob):
    def r(v):
        e=[]
        for p,n in ob:
            d=ray(p,n);t=((v[0]-Cc[n][0])*d[0]+(v[1]-Cc[n][1])*d[1])/(d[0]**2+d[1]**2);X=Cc[n]+t*d;e+=[(X[0]-v[0]),(X[1]-v[1])]
        return e
    s=least_squares(r,[10,-7]);return s.x,np.abs(s.fun).max()
if __name__=='__main__':
    print('rail fit err px',ER)
    for n,s in(('rail1',(ap1,b1,p1,p2,la1)),('rail2',(ap2,b2,q2,la2)),('rail3',(ap3,b3,m3,q3,la3))):print(n,np.round(s,2).tolist())
    pv,e=vline([((1680,20),0),((1720,200),0),((1770,400),0),((1820,600),0),((1865,800),0),((1567,20),180),((1605,200),180),((1645,420),180),((1700,900),180)]);print('pillar edge',pv,e)
    im=[]
    for n,fn in((0,'r0.png'),(72,'n72.png'),(180,'r6.png'),(240,'n240.png'),(330,'n330.png')):
        f=cv2.imread('debug/'+fn)
        def L(a,b,c,w=3):
            P=np.linspace(a,b,24);u,z=proj(P,n)
            for i in range(23):
                if z[i]>.5 and z[i+1]>.5 and abs(u[i]).max()<9000:cv2.line(f,tuple(np.int32(u[i])),tuple(np.int32(u[i+1])),c,w,cv2.LINE_AA)
        for a,b in RAILS:L(a,b,(0,0,255))
        L((pv[0],pv[1],-3),(pv[0],pv[1],14),(255,0,255),5)
        for x in np.arange(-6,21.1,3):L((x,.5,11),(x,5.1,25.3),(0,255,255))
        L((-6,.5,11),(20.7,.5,11),(0,255,255));L((-6,5.1,25.3),(20.7,5.1,25.3),(0,255,255),5)
        for y in(1.,):
            A=[(-.6,-.1),(-.6,5.2),(-.3,6.4),(.5,7.4),(1.6,8.0),(2.6,7.6),(3.7,6.6),(4.4,5.2),(4.6,-.1),(-.6,-.1)]
            for a,b in zip(A,A[1:]):L((a[0],y,a[1]),(b[0],y,b[1]),(0,255,0),4)
        im.append(cv2.resize(f,(1100,619)))
    im.append(im[0]*0);cv2.imwrite('debug/geo.jpg',np.vstack([np.hstack(im[i:i+2]) for i in(0,2,4)]))
