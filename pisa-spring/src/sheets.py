"""Contact sheets and the loop check on the encoded preview."""
import sys, subprocess, wave; sys.argv=['x','a','b','1']; sys.path.insert(0,'src')
import assemble as A, numpy as np
from PIL import Image
I=lambda f,d='prev_frames':A.draw(Image.open(f'{d}/{f:04d}.png').convert('RGB'),f)
S=Image.new('RGB',(6*324,4*324))
for k in range(24):
    f=1+k*15; S.paste(I(f).resize((320,320),Image.LANCZOS),((k%6)*324,(k//6)*324))
S.save('out/contact_24.png')
S=Image.new('RGB',(6*330,3*330))
for k,f in enumerate(range(134,151)): S.paste(I(f).crop((90,30,480,420)).resize((326,326),Image.LANCZOS),((k%6)*330,(k//6)*330))
S.save('test/f134_150.png')
# blind pair for the dust: same frames, two versions
import os
for name,d in (('A','prev_frames'),('B','test/prev_old')):
    T=Image.new('RGB',(3*604,604))
    for k,f in enumerate((141,147,160)): T.paste(I(f,d).crop((150,30,480,360)).resize((600,600),Image.LANCZOS),(k*604,0))
    os.makedirs('test/blind2',exist_ok=True); T.save(f'test/blind2/{name}.png')
# the encoded file played twice through the seam
r=subprocess.run(['ffmpeg','-v','error','-stream_loop','2','-i','out/preview.mp4','-map','0:v','-f','rawvideo','-pix_fmt','rgb24','-'],capture_output=True).stdout
V=np.frombuffer(r,np.uint8).reshape(-1,540,540,3); print('LOOP frames decoded',len(V))
d=lambda i,j:abs(V[i].astype(int)-V[j]).mean()
for s in (360,720):
    if s<len(V): print('LOOP seam',s,'steps',[round(d(i-1,i),3) for i in range(s-4,s+5)],'(5th value is the seam)')
S=Image.new('RGB',(6*324,324))
for k,i in enumerate((357,358,359,360,361,362)): S.paste(Image.fromarray(V[i]).resize((320,320)),(k*324,0))
S.save('test/loop.png')
a=np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i','out/preview.mp4','-map','0:a','-f','f32le','-ac','2','-'],capture_output=True).stdout,np.float32).reshape(-1,2)[:720000]
q=np.concatenate([a[-2400:],a[:2400]]); st=abs(np.diff(q,axis=0)).max(1)
print('AUDIO seam step %.5f, largest step in the 50 ms around it %.5f, samples %d'%(st[2399],np.delete(st,2399).max(),len(a)))
