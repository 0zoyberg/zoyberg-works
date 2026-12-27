# Trims layout.py so that seated blocks never cut into each other. layout.py itself stays as it is.
# Gives: B (blocks x y z yaw length thick height, same order as layout.A), ON (block is used), K (taper of ring blocks), CAP (snow places), ICI (icicle places)
import numpy as np, os
import layout as Y
A,PART,N=Y.A,Y.PART,Y.N;B=A.copy();ON=np.ones(N,bool);K=np.zeros(N);rng=np.random.default_rng(5)
row=np.round((A[:,2]-.25)/.5).astype(int);yaw=A[:,3];ALONG=np.abs(np.cos(yaw))>.7
# ring blocks become wedges: 1/radius
ringR=np.zeros(N)
for cx,cy,p in ((Y.GX-4.6,0,'gate'),(Y.GX+4.6,0,'gate'),(14.5,6,'right')):
    dx,dy=A[:,0]-cx,A[:,1]-cy;r=np.hypot(dx,dy);a=np.arctan2(dy,dx)+np.pi/2;k=(PART==p)&(np.abs(np.sin(a-yaw))<1e-3)&(np.cos(a-yaw)>.99)&(r>.3)&((r<2.8) if p=='gate' else (np.abs(r-7)<.01));ringR[k]=r[k]
RING=ringR>0;K[RING]=1/ringR[RING];cone=(PART=='gate')&(A[:,4]==.6)
# who keeps its full length where two parts meet: small number wins
rank=np.full(N,1);rank[PART=='side']=3;rank[(PART=='gate')&~RING&~cone]=4;rank[PART=='back']=6;rank[(PART=='right')&RING]=5
rank[((PART=='left')|(PART=='right'))&(np.abs(A[:,1]-1)<.01)&ALONG&(A[:,0]>-23.2)&(A[:,0]<7)]=4;rank[(PART=='gate')&(RING|cone)]=0
tur=(PART=='top')&(A[:,2]>28)&(np.abs(np.abs(A[:,0])-4.6)<1.15)&(np.minimum(np.abs(A[:,1]-9.4),np.abs(A[:,1]-18.6))<1.15);tur&=~((np.abs(np.abs(A[:,0])-4.9)<.01)&~ALONG|((np.abs(A[:,1]-9.1)<.01)|(np.abs(A[:,1]-18.9)<.01))&ALONG);rank[(PART=='top')&~tur]=2
U=lambda i:np.array([np.cos(B[i,3]),np.sin(B[i,3])])
rows=[np.where(row==k)[0] for k in range(row.max()+1)]
def pairs():
    for q in rows:
        q=q[ON[q]];D=np.hypot(B[q,0][:,None]-B[q,0],B[q,1][:,None]-B[q,1]);R=(B[q,4][:,None]+B[q,4])/2+.5;i,j=np.where((D<R)&(np.arange(len(q))[:,None]<np.arange(len(q))))
        yield from zip(q[i],q[j])
ends=0
for i,j in list(pairs()):                                   # L corners: one wall runs through on even courses, the other on odd ones
    if rank[i]!=rank[j] or RING[i] or RING[j] or ALONG[i]==ALONG[j]: continue
    a,b=(i,j) if ALONG[i] else (j,i);c=np.array([B[b,0],B[a,1]]);sa=(c-B[a,:2])@U(a);sb=(c-B[b,:2])@U(b)
    if abs(abs(sa)-A[a,4]/2)<.03 and abs(abs(sb)-A[b,4]/2)<.03:
        w,s=(a,sa) if row[i]%2==0 else (b,sb);B[w,:2]+=U(w)*np.sign(s)*.125;B[w,4]+=.25;ends+=1
def rect(i,g=0): 
    u=U(i);v=np.array([-u[1],u[0]]);l,t=B[i,4]/2+g,B[i,5]/2+g;return np.array([B[i,:2]+u*x*l+v*y*t for x,y in((-1,-1),(1,-1),(1,1),(-1,1))])
def urange(win,los):
    """part of the loser's length that lies inside the winner"""
    u=U(los);v=np.array([-u[1],u[0]]);P=rect(win)-B[los,:2];P=np.c_[P@u,P@v];w=B[los,5]/2-.012
    for s in (1,-1):
        Q=[]
        for k in range(len(P)):
            p,q=P[k],P[(k+1)%len(P)];a,b=w-s*p[1],w-s*q[1]
            if a>=0: Q.append(p)
            if a*b<0: Q.append(p+(q-p)*a/(a-b))
        P=np.array(Q)
        if len(P)<3: return None
    a,b=max(P[:,0].min(),-B[los,4]/2),min(P[:,0].max(),B[los,4]/2);return (a,b) if b-a>.012 else None
cut=0
for it in range(8):
    n=0
    for i,j in list(pairs()):
        if not(ON[i] and ON[j]) or (RING[i] and RING[j]): continue
        if rank[i]!=rank[j]: w,l=(i,j) if rank[i]<rank[j] else (j,i)
        elif ALONG[i]!=ALONG[j]: w,l=(i,j) if ALONG[i]==(row[i]%2==0) else (j,i)
        else: w,l=i,j
        r=urange(w,l)
        if r is None: continue
        L=B[l,4]/2;left,right=r[0]+L,L-r[1];n+=1
        if max(left,right)<.2: ON[l]=False;continue
        s0,s1=(-L,r[0]-.006) if left>right else (r[1]+.006,L);B[l,:2]+=U(l)*(s0+s1)/2;B[l,4]=s1-s0
    cut+=n
    if not n: break
def cover(up):
    """share of the top (or bottom) of every block that has no block on it, as a 9 x 5 grid"""
    u,v=np.meshgrid(np.linspace(-.46,.46,9),np.linspace(-.46,.46,5));u,v=u.ravel(),v.ravel();out=np.ones((N,45),bool)
    for k in range(len(rows)):
        q=rows[k][ON[rows[k]]];o=k+(1 if up else -1)
        if not len(q) or not 0<=o<len(rows): continue
        p=rows[o][ON[rows[o]]]
        if not len(p): continue
        c,s=np.cos(B[q,3])[:,None],np.sin(B[q,3])[:,None];x=B[q,0][:,None]+c*u*B[q,4][:,None]-s*v*.5;y=B[q,1][:,None]+s*u*B[q,4][:,None]+c*v*.5
        dx,dy=x[...,None]-B[p,0],y[...,None]-B[p,1];c,s=np.cos(B[p,3]),np.sin(B[p,3]);out[q]=~((np.abs(dx*c+dy*s)<B[p,4]/2+.02)&(np.abs(-dx*s+dy*c)<.27)).any(-1)
    return out,u,v
def inside(p,z0,z1):
    """is there a block over the plan point p between two heights"""
    k=ON&(B[:,2]>z0)&(B[:,2]<z1)&(np.abs(B[:,0]-p[0])<1)&(np.abs(B[:,1]-p[1])<1);d=p-B[k,:2];c,s=np.cos(B[k,3]),np.sin(B[k,3]);return bool(((np.abs(d[:,0]*c+d[:,1]*s)<B[k,4]/2)&(np.abs(-d[:,0]*s+d[:,1]*c)<.25)).any())
# a joint at the +x end only where a neighbour stands there; a free end stays bare ice
JOIN=np.array([ON[i] and inside(B[i,:2]+U(i)*(B[i,4]/2+.09),B[i,2]-.1,B[i,2]+.1) for i in range(N)])
top,u,v=cover(True);bot,_,_=cover(False);CAP=[];ICI=[]
for i in np.where(ON)[0]:
    e=top[i]
    if e.mean()>.16:                                          # snow: x y z yaw length width block
        a,b,c,d=u[e].min(),u[e].max(),v[e].min(),v[e].max();l,w=(b-a+.08)*B[i,4],(d-c+.08)*.5;m=np.array([(a+b)/2*B[i,4],(c+d)/2*.5]);t=U(i)
        p=B[i,:2]+t*m[0]+np.array([-t[1],t[0]])*m[1]
        if w>.1 and l>.15 and not inside(p,B[i,2]+.6,40): CAP.append((*p,B[i,2]+.25,B[i,3],l,w,i))
    e=bot[i]&(np.abs(v)>.2)
    if row[i]>1 and e.any():
        long=RING[i] or B[i,2]>15.5
        for _ in range(rng.integers(0,4)):
            q=rng.choice(np.where(e)[0]);t=U(i);m=np.array([(u[q]+rng.uniform(-.06,.06))*B[i,4],np.sign(v[q])*rng.uniform(.17,.21)]);ICI.append((*(B[i,:2]+t*m[0]+np.array([-t[1],t[0]])*m[1]),B[i,2]-.235,rng.uniform(0,6.28),min(1.5,.10+rng.gamma(1.5,.24))*(1 if long else .4),rng.uniform(.7,1.3),i))
CAP=np.array(CAP);ICI=np.array(ICI)
if __name__=='__main__':
    print('blocks',N,'used',ON.sum(),'removed',(~ON).sum(),'corners bonded',ends,'cuts',cut,'passes',it+1);print('largest shift',np.hypot(*(B-A)[ON,:2].T).max().round(3),'length',B[ON,4].min().round(3),B[ON,4].max().round(3));print('ring blocks',RING.sum(),'snow caps',len(CAP),'icicles',len(ICI),'longest',ICI[:,4].max().round(2),'blocks with an end joint',JOIN.sum())
    left=[(int(i),int(j)) for i,j in pairs() if not(RING[i] and RING[j]) and urange(i,j)];print('pairs left',len(left),left[:5])
