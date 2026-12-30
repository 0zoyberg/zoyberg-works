"""Put the solve into wall coordinates: X along the wall (right in picture), Y away from the camera (into the church), Z up; arch width scaled to 4.0 units (arbitrary metres)."""
import pycolmap,numpy as np,cv2,json,glob,sys
from scipy.spatial.transform import Rotation as Ro,Slerp
R=max((pycolmap.Reconstruction(p) for p in glob.glob('sfm/out/*') if p.split('/')[-1].isdigit()),key=lambda r:r.num_reg_images())
cam=list(R.cameras.values())[0];f,cx,cy,k=cam.params;K=np.array([[f,0,cx],[0,f,cy],[0,0,1]]);S=1600/2560
im={int(i.name[:4])*4:i for i in R.images.values() if i.has_pose};fr=sorted(im);print('registered',len(fr),'of 206, frames',fr[0],fr[-1],'f',f,'k',k,'reproj',R.compute_mean_reprojection_error())
pose={n:im[n].cam_from_world().matrix() for n in fr}
W=np.array([p.xyz for p in R.points3D.values()]);ln=np.array([p.track.length() for p in R.points3D.values()])
def proj(P,n):
    c=(pose[n]@np.c_[P,np.ones(len(P))].T).T;return cv2.projectPoints(c.reshape(-1,1,3),np.zeros(3),np.zeros(3),K,np.array([k,0,0,0.]))[0][:,0]/S,c[:,2]
# wall face points seen in frame 0
poly=np.int32([(600,60),(780,160),(860,240),(1200,490),(1290,600),(1520,700),(1540,850),(1470,740),(1380,640),(1290,700),(1240,760),(1190,760),(1100,560),(960,420),(840,440),(800,560),(720,500),(660,380)])
m=np.zeros((1440,2560),np.uint8);cv2.fillPoly(m,[poly],1)
q,z=proj(W,fr[0]);ok=(z>0)&(q>0).all(1)&(q[:,0]<2560)&(q[:,1]<1440)&(ln>5);qi=q[ok].astype(int);sel=np.where(ok)[0][m[qi[:,1],qi[:,0]]>0];P=W[sel]
best=0;rg=np.random.default_rng(0);sc=np.median(np.linalg.norm(P-P.mean(0),axis=1))
for _ in range(3000):
    a=P[rg.choice(len(P),3,False)];nn=np.cross(a[1]-a[0],a[2]-a[0]);nn/=np.linalg.norm(nn)+1e-12;d=np.abs((P-a[0])@nn)<.012*sc
    if d.sum()>best:best=d.sum();I=d
c=P[I].mean(0);nn=np.linalg.svd(P[I]-c)[2][2];print('wall pts',len(P),'plane inliers',best)
C={n:-pose[n][:,:3].T@pose[n][:,3] for n in fr}
if nn@(C[fr[0]]-c)>0:nn=-nn
def ray(p,n):
    u=cv2.undistortPoints(np.float64([[np.array(p)*S]]),K,np.array([k,0,0,0.]))[0,0];return pose[n][:,:3].T@np.array([*u,1.])
def hit(p,n):
    d=ray(p,n);return C[n]+d*((c-C[n])@nn)/(d@nn)
# horizontal: string course under the parapet (frame 0)
a,b=hit((870,232),fr[0]),hit((1190,478),fr[0]);X=b-a;X/=np.linalg.norm(X);Z=np.cross(X,nn);Z/=np.linalg.norm(Z)
if Z@(C[fr[0]]-a)>0:Z=-Z
o=hit((797,1150),fr[0]);wd=(hit((1112,872),fr[0])-hit((822,600),fr[0]))@X;s=4./wd;A=np.stack([X,nn,Z])*s
tow=lambda p:A@(p-o)
print('det',np.linalg.det(A/s));json.dump(dict(A=A.tolist(),o=o.tolist(),s=s),open('sfm/align.json','w'))
for n in (0,60,120,180,240,320,400,500,600,700,800):
    if n in C:print(n,'cam',tow(C[n]).round(2))
F=lambda p,n=0:tow(hit(p,n)).round(2)[[0,2]].tolist()
print('jamb check left',F((797,1150)),F((815,820)),'right',F((1064,1200)),F((1112,872)))
print('arch',[F(p) for p in [(797,1140),(832,600),(822,520),(868,480),(930,471),(965,477),(1010,520),(1050,590),(1085,680),(1105,790),(1110,870)]])
print('f180 arch',[F(p,180) for p in [(178,1100),(225,880),(275,690),(370,405),(440,310),(540,283),(640,296),(702,378),(758,470),(800,560),(818,680),(815,760),(712,1190)]])
print('cornice',F((870,232)),F((1190,478)),F((960,290),180),F((560,40),180),'battlement tops',F((1210,400)),F((1400,540)),F((975,245),180),F((1340,495),180),'corner',F((1705,810)),F((1560,760),180))
# interpolate every frame, light smoothing
from scipy.ndimage import gaussian_filter1d
al=np.arange(fr[-1]+1);cc=np.array([tow(C[n]) for n in fr]);RR=np.stack([pose[n][:,:3]@(A/s).T for n in fr])
ci=np.stack([np.interp(al,fr,cc[:,j]) for j in range(3)],1);rr=Slerp(fr,Ro.from_matrix(RR))(al).as_matrix()
np.savez('sfm/cam.npz',C=ci,R=rr,f=f/S,cx=cx/S,cy=cy/S,k=k)
pt=np.array([tow(p) for p in W[ln>8]]);np.save('sfm/pts.npy',pt)
