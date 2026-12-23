"""Reads the final mp4 back: format, 12 frames, loop seam. Also writes the three stills."""
import sys, subprocess; sys.argv=['x','a','b','1']; sys.path.insert(0,'src')
import assemble as A, numpy as np
from PIL import Image
v='out/pisa_spring_1x1.mp4'
for k,f in enumerate((1,135,146)): A.draw(Image.open(f'frames/{f:04d}.png').convert('RGB'),f).save(f'out/still_{k+1}.png')
pick=(1,46,92,120,135,138,141,147,170,215,290,360)
S=Image.new('RGB',(4*484,3*484)); n=0; keep={}
p=subprocess.Popen(['ffmpeg','-v','error','-i',v,'-map','0:v','-f','rawvideo','-pix_fmt','rgb24','-'],stdout=subprocess.PIPE)
while len(b:=p.stdout.read(1080*1080*3))==1080*1080*3:
    n+=1; a=np.frombuffer(b,np.uint8).reshape(1080,1080,3)
    if n in pick: k=pick.index(n); S.paste(Image.fromarray(a).resize((480,480),Image.LANCZOS),((k%4)*484,(k//4)*484))
    if n in (1,2,359,360): keep[n]=a.astype(int)
S.save('test/final_12.png')
d=lambda i,j:(abs(keep[i]-keep[j]).mean(),abs(keep[i]-keep[j]).max())
print('FINAL frames',n,'| 359->360 %.3f max %d | seam 360->1 %.3f max %d | 1->2 %.3f max %d'%(*d(359,360),*d(360,1),*d(1,2)))
r=lambda f:np.asarray(Image.open(f'frames/{f:04d}.png').convert('RGB')).astype(int); q=abs(r(360)-r(1)); print('FINAL rendered frames 360 vs 1: mean %.3f max %d'%(q.mean(),q.max()))
a=np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',v,'-map','0:a','-f','f32le','-ac','2','-'],capture_output=True).stdout,np.float32).reshape(-1,2)[:720000]
s=abs(np.diff(np.concatenate([a[-2400:],a[:2400]]),axis=0)).max(1); print('FINAL audio seam step %.5f, local max %.5f'%(s[2399],np.delete(s,2399).max()))
