# Step 9: the film, ONLY after the user writes "go". 240 frames as 16-bit PNG in out/film/. A stopped render resumes: finished frames are skipped.
# Arguments after --: samples threshold [seconds after which it stops by itself]
import sys,os,time,json;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import palace as P
a=sys.argv[sys.argv.index('--')+1:];os.makedirs(P.R+'/out/film',exist_ok=True);P.setup(1080,1350,int(a[0]),float(a[1]));lim=float(a[2]) if len(a)>2 else 1e9;t=time.time();J=P.R+'/out/film_times.json';D=json.load(open(J)) if os.path.exists(J) else {}
for f in range(1,241):
    if time.time()-t>lim: print('TIME LIMIT, run again to resume');break
    T=P.render([f],P.R+'/out/film/f%04d.png','PNG','16')
    if T: D[str(f)]=round(T[0],1);json.dump(D,open(J,'w'))
print('FRAMES',len([x for x in os.listdir(P.R+'/out/film') if x.endswith('.png')]))
