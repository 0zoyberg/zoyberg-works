# Light film grain, the last step: 16-bit PNG in, picture out. Same strength everywhere, new pattern every frame.
import subprocess,sys
def still(a,b,f=1): subprocess.run(['ffmpeg','-v','error','-y','-i',a,'-vf','noise=c0s=5:c0f=u:c1s=2:c1f=u:c2s=2:c2f=u:all_seed=%d'%(100+f),'-frames:v','1','-q:v','2',b])
if __name__=='__main__': still(sys.argv[1],sys.argv[2],int(sys.argv[3]) if len(sys.argv)>3 else 1)
