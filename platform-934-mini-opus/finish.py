"""Step 8d: grain, encode, checks. usage: finish.py film|clay|sheet|check|measure"""
import os, sys, json, subprocess, time; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, OpenImageIO as oiio, layout as L
HERE=L.HERE; W,H=1440,1620; raw=lambda f:os.path.join(HERE,f'build/film/raw_{f:03d}.png'); clay=lambda f:os.path.join(HERE,f'build/clay/clay_{f:03d}.png')
def final(f):
    """the newest version of a frame: smoothed, then cleaned, then as rendered"""
    return next(p for p in (os.path.join(HERE,f'build/smooth/smooth_{f:03d}.png'),os.path.join(HERE,f'build/clean/clean_{f:03d}.png'),raw(f)) if os.path.exists(p) or p==raw(f))
def read(p): I=oiio.ImageInput.open(p); a=I.read_image('float')[...,:3]; I.close(); return a
def grain(a,f,amt=.011):
    """light film grain, the same recipe as the stills: soft, strongest in the mid-tones, new on every frame"""
    r=np.random.default_rng(9000+f); h,w,_=a.shape; n=r.normal(size=(h,w,1))*.85+r.normal(size=(h,w,3))*.35; n=(n*2+np.roll(n,1,0)+np.roll(n,1,1))/6**.5; y=a.mean(2,keepdims=True); return np.clip(a+n*amt*(.35+2.6*y*(1-y))*np.clip((1-y)*14,0,1),0,1)
def encode(src,out,fx=None):
    cmd=['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb48le','-s',f'{W}x{H}','-r','24','-i','-','-an','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-c:v','libx264','-preset','slow','-crf','14','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-movflags','+faststart',out]
    p=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    for f in range(1,361): a=read(src(f)); a=fx(a,f) if fx else a; p.stdin.write((a*65535+.5).astype('<u2').tobytes())
    p.stdin.close(); print('ENCODED',out,p.wait())
def sheet(fr,cols,out,src=final,k=5):
    T=[read(src(f))[::k,::k] for f in fr if os.path.exists(src(f))]; h,w,_=T[0].shape; rows=-(-len(T)//cols); S=np.zeros((rows*(h+4),cols*(w+4),3),np.float32)
    for i,t in enumerate(T): y,x=divmod(i,cols); S[y*(h+4):y*(h+4)+h,x*(w+4):x*(w+4)+w]=t
    o=oiio.ImageOutput.create(out); o.open(out,oiio.ImageSpec(S.shape[1],S.shape[0],3,'uint8')); o.write_image(np.ascontiguousarray(S)); o.close(); print('SHEET',out,len(T))
def flicker(fr):
    """brightness jumps between neighbours, and how far each frame is from the mean of the two around it"""
    A={f:read(final(f))[2::6,2::6] for f in fr if os.path.exists(final(f))}; R=[]
    for f in sorted(A):
        if f-1 in A and f+1 in A: R.append((f,float(A[f].mean()),float((A[f]-(A[f-1]+A[f+1])/2).mean())*255,float(np.abs(A[f]-(A[f-1]+A[f+1])/2).mean())*255))
    return R
if __name__=='__main__':
    for k in sys.argv[sys.argv.index('--')+1:]:
        if k=='film': encode(final,os.path.join(HERE,'out/film.mp4'),grain)
        if k=='clay': encode(clay,os.path.join(HERE,'out/clay.mp4'),lambda a,f:np.repeat(a.mean(2,keepdims=True),3,2))
        if k=='sheet': sheet(range(1,361,12),6,os.path.join(HERE,'build/sheet_12.png')); sheet(range(138,165),6,os.path.join(HERE,'build/sheet_wall.png')); sheet(range(330,361),6,os.path.join(HERE,'build/sheet_white.png'))
        if k=='check':
            R=flicker(range(1,361)); json.dump(R,open(os.path.join(HERE,'build/flicker.json'),'w')); print('WORST brightness steps',[(r[0],round(r[2],2)) for r in sorted(R,key=lambda r:-abs(r[2]))[:14]]); w=[read(final(f)).min()*255 for f in range(342,348)]; print('WHITE min 342-347',np.round(w,1)); a,b=read(final(360)),read(final(1)); print('LOOP 360 vs 1 mean abs',round(float(np.abs(a-b).mean())*255,2),'359 vs 360',round(float(np.abs(read(final(359))-a).mean())*255,2),'1 vs 2',round(float(np.abs(read(final(2))-b).mean())*255,2))
