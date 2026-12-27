# After the film render, plain python3: contact sheet, flicker check, film.mp4 with light grain. Nothing is rendered here.
import subprocess as sp,os,sys,json
R=os.path.dirname(os.path.abspath(__file__));F=R+'/out/film/f%04d.png';ff=['ffmpeg','-v','error','-y']
miss=[f for f in range(1,241) if not os.path.exists(F%f)]
if miss: sys.exit('missing frames: %d, first %s'%(len(miss),miss[:5]))
sp.run(ff+['-framerate','24','-start_number','1','-i',F,'-vf',"select='not(mod(n,8))',scale=270:-1,tile=6x5",'-frames:v','1','-q:v','2',R+'/out/contact_sheet.jpg'],check=True)
for a,b in ((200,220),(221,240)): sp.run(ff+['-framerate','24','-start_number',str(a),'-i',F,'-frames:v','1','-vf','scale=300:-1,tile=7x3','-q:v','2',R+'/out/hold_%d.jpg'%a],check=True)
# flicker: mean brightness of the seated ice (a crop of the towers and walls) frame by frame in the last hold
q=sp.run(['ffmpeg','-v','error','-framerate','24','-start_number','186','-i',F,'-vf','crop=900:300:90:680,scale=1:1:flags=area,format=gray16le','-f','rawvideo','-'],capture_output=True).stdout
v=[int.from_bytes(q[i:i+2],'little')/65535 for i in range(0,len(q),2)];d=[abs(v[i+1]-2*v[i]+v[i-1]) for i in range(1,len(v)-1)]
print('hold 186-240: brightness',[round(x,3) for x in v[::6]],'largest jump against the trend',round(max(d),4),'at frame',187+d.index(max(d)))
# The last hold only: the camera drifts under half a pixel a frame, so what is left of the render noise is averaged over 5 frames from 209 and over 7 from 213.
# Pixels that change more than 5 % (sparks, snow) are left alone. Frames 1 to 208 are the render itself. out/film_final/ holds links to the render and the smoothed frames.
import shutil
G=R+'/out/film_final';shutil.rmtree(G,ignore_errors=True);os.makedirs(G+'/a');os.makedirs(G+'/b')
P=[sp.Popen(ff+['-start_number',str(a),'-i',F,'-frames:v',str(n),'-vf','format=gbrp16le,atadenoise='+':'.join('%da=.05:%db=%s'%(k,k,b) for k in range(3))+':s=%d'%w,'-pix_fmt','rgb48be','-start_number',str(a),G+'/%s/f%%04d.png'%d]) for a,n,w,b,d in ((204,14,5,.1,'a'),(208,33,7,.15,'b'))]
if any(p.wait() for p in P): sys.exit('smoothing failed')
for f in range(1,241):
    if f<209: os.symlink('../film/f%04d.png'%f,G+'/f%04d.png'%f)
    else: os.rename(G+'/%s/f%04d.png'%('a' if f<213 else 'b',f),G+'/f%04d.png'%f)
shutil.rmtree(G+'/a');shutil.rmtree(G+'/b')
sp.run(ff+['-framerate','24','-start_number','1','-i',G+'/f%04d.png','-vf','noise=c0s=5:c0f=t+u:c1s=2:c1f=t+u:c2s=2:c2f=t+u,format=yuv420p','-frames:v','240','-c:v','libx264','-preset','slow','-crf','14','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-movflags','+faststart','-an',R+'/out/film.mp4'],check=True)
print(sp.run(['ffprobe','-v','error','-count_frames','-show_entries','stream=codec_name,width,height,pix_fmt,r_frame_rate,nb_read_frames,duration','-of','json',R+'/out/film.mp4'],capture_output=True,text=True).stdout,os.path.getsize(R+'/out/film.mp4')//1000,'kB')
