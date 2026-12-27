# Step 6: four stills at full film quality. Arguments after --: tag samples threshold frame frame ...  Times go to out/still_times.json
import sys,os,json,time;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import palace as P
a=sys.argv[sys.argv.index('--')+1:];P.setup(1080,1350,int(a[1]),float(a[2]));J=P.R+'/out/still_times.json';D=json.load(open(J)) if os.path.exists(J) else {}
for f in [int(x) for x in a[3:]]:
    p=P.R+'/out/still_'+a[0]+'_%03d.png'
    T=P.render([f],p,'PNG','16')
    if T: D['%s_%d'%(a[0],f)]=round(T[0],1);json.dump(D,open(J,'w'),indent=1)
