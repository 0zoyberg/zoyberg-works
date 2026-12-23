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
run('crf18','-crf','18'); run('crf16','-crf','16'); run('crf16_ip1','-crf','16','-x264-params','ipratio=1.0:pbratio=1.0:mbtree=0')
run('crf16_ip1_g','-crf','16','-x264-params','ipratio=1.0:pbratio=1.0:mbtree=0:keyint=24:min-keyint=24:scenecut=0'); run('crf12_ip1','-crf','12','-x264-params','ipratio=1.0:pbratio=1.0:mbtree=0')
# audio seam per encoder
import wave
w=np.frombuffer(wave.open('out/sound.wav').readframes(720000),'<i2').reshape(-1,2)/32768
def seam(a): q=np.concatenate([a[-2400:],a[:2400]]); s=abs(np.diff(q,axis=0)).max(1); return 'seam step %.5f, local max %.5f'%(s[2399],np.delete(s,2399).max())
print('AUD wav',seam(w))
for n,x in (('aac',['-c:a','aac']),('aac_fast',['-c:a','aac','-aac_coder','fast']),('aac_at',['-c:a','aac_at'])):
    subprocess.run(['ffmpeg','-v','error','-y','-i','out/sound.wav',*x,'-b:a','192k',f'test/a_{n}.m4a'])
    a=np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',f'test/a_{n}.m4a','-f','f32le','-'],capture_output=True).stdout,np.float32).reshape(-1,2)
    print('AUD',n,len(a),seam(a[:720000]))
