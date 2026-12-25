import sys,os; sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import steam,numpy as np,OpenImageIO as oiio
S=steam.Steam
def proj(name,P,frame=230):
    st,first=steam.engine_steam(**P)
    for t in range(max(first,frame-66),frame+1): st.step(t)
    D,lo=st.grid(.07,1); D=D/(.07**3)*1e-6; m=D.sum(0)*.07; h=230; w=300; I=np.zeros((h,w)); a=m.T[::-1]; I[max(0,h-a.shape[0]):, :min(w,a.shape[1])]=a[-h:,:w]; return 1-np.exp(-I*95*.8)
V=[dict(scale=1.2,turb=.09),dict(scale=2.,turb=.09),dict(scale=2.,turb=.12,hf=.8,spread=.04)]
I=np.concatenate([proj(str(i),p) for i,p in enumerate(V)],1); I=np.repeat(np.repeat(I,2,0),2,1).astype(np.float32); o=oiio.ImageOutput.create('tests/steam.png'); o.open('tests/steam.png',oiio.ImageSpec(I.shape[1],I.shape[0],1,'uint8')); o.write_image(np.ascontiguousarray(I[...,None]))
