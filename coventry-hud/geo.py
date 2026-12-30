import numpy as np,cv2
Z=np.load('sfm/cam.npz');Cc,Rr,f,cx,cy,kk=Z['C'],Z['R'],float(Z['f']),float(Z['cx']),float(Z['cy']),float(Z['k'])
K=np.array([[f,0,cx],[0,f,cy],[0,0,1.]]);DD=np.array([kk,0,0,0.])
def proj(P,n):
    P=np.atleast_2d(np.float64(P));c=(P-Cc[n])@Rr[n].T;return cv2.projectPoints(c.reshape(-1,1,3),np.zeros(3),np.zeros(3),K,DD)[0][:,0],c[:,2]
def ray(p,n):
    u=cv2.undistortPoints(np.float64([[p]]),K,DD)[0,0];d=Rr[n].T@np.array([*u,1.]);return d/np.linalg.norm(d)
def tri(*o): # (pixel,frame)...
    A=np.zeros((3,3));b=np.zeros(3)
    for p,n in o:d=ray(p,n);M=np.eye(3)-np.outer(d,d);A+=M;b+=M@Cc[n]
    X=np.linalg.solve(A,b);return X,max(np.linalg.norm(proj(X,n)[0][0]-p) for p,n in o)
def on(p,n,Y): # hit plane y=Y
    d=ray(p,n);return Cc[n]+d*(Y-Cc[n][1])/d[1]
