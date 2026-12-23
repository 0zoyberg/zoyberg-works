import sys, subprocess, itertools; sys.argv=['x','a','b','1']; sys.path.insert(0,'src')
import assemble as A, numpy as np
from PIL import Image
fr=[A.draw(Image.open(f'prev_frames/{f:04d}.png').convert('RGB'),f).tobytes() for f in range(1,361)]
raw=b''.join(fr)
def run(name,*x):
    out=f'test/enc_{name}.mp4'
    subprocess.run(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','540x540','-r','24','-i','-','-vf','scale=out_color_matrix=bt709:out_range=tv','-c:v','libx264','-preset','slow','-pix_fmt','yuv420p','-colorspace','bt709',*x,out],input=raw)
    V=np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',out,'-f','rawvideo','-pix_fmt','rgb24','-'],capture_output=True).stdout,np.uint8).reshape(-1,540,540,3).astype(int)
    d=abs(V[0]-V[-1]); import os
    print('ENC',name,'seam mean %.3f max %d'%(d.mean(),d.max()),'| largest step 300..359 %.3f'%max(abs(V[i]-V[i-1]).mean() for i in range(320,360)),'| MB %.1f'%(os.path.getsize(out)/1e6))
run('z8','-crf','18','-x264-params','keyint=360:scenecut=0:zones=0,0,q=8')
run('z4','-crf','18','-x264-params','keyint=360:scenecut=0:zones=0,0,q=4')
run('z8c16','-crf','16','-x264-params','keyint=360:scenecut=0:zones=0,0,q=8')
