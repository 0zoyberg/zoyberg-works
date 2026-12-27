# Step 5: motion test of all 240 frames at 540x676, few samples. Resumes: frames that exist are skipped. Then out/motion_test.mp4.
import sys,os,time,subprocess;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import palace as P
os.makedirs(P.R+'/out/test',exist_ok=True);P.setup(540,676,8,.06);P.S.render.image_settings.quality=92
order=list(range(180,241))+list(range(1,46))+list(range(48,180,4))+[f for f in range(46,180) if f%4];T=P.render(order,P.R+'/out/test/f%04d.jpg','JPEG')
if T: print('MEAN',sum(T)/len(T))
if all(os.path.exists(P.R+'/out/test/f%04d.jpg'%f) for f in range(1,241)): subprocess.run(['ffmpeg','-v','error','-y','-framerate','24','-i',P.R+'/out/test/f%04d.jpg','-c:v','libx264','-crf','16','-pix_fmt','yuv420p',P.R+'/out/motion_test.mp4']);print('MP4')
