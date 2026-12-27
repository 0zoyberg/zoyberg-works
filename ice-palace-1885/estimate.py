# Calculated render time of the film: the four timed stills, spread over all frames with the per-frame times of the motion test.
import re,json,sys,numpy as np,os
t=open(sys.argv[1]).read();T={int(a):float(b) for a,b in re.findall(r'TIME\s+(\d+)\s+([\d.]+)',t)};D=json.load(open('out/still_times.json'));tag=sys.argv[2];f=[1,80,140,225];x=np.array([T[k] for k in f]);y=np.array([D['%s_%d'%(tag,k)] for k in f])
o=np.argsort(x);k=np.array(sorted(T));v=np.array([T[i] for i in k]);A=np.polyfit(x,y,1);e=np.maximum(A[0]*v+A[1],6);e2=np.interp(k,f,y)
print('frames in test',len(T),'test mean',v.mean().round(2),'| pairs',list(zip(f,x,y)));print('from test times: mean %.1f s, %.2f h'%(e.mean()*1.,e.mean()*240/3600));print('straight lines between stills: mean %.1f s, %.2f h'%(e2.mean(),e2.mean()*240/3600))
