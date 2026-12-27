# Step 4: early look at chosen frames. Arguments after --: name width height samples frame frame ...
import sys,os,time;t=time.time();sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import palace as P
a=sys.argv[sys.argv.index('--')+1:];P.setup(int(a[1]),int(a[2]),int(a[3]),.03);print('BUILD',round(time.time()-t,1),'blocks',P.n,'caps',len(P.C),'icicles',len(P.Q),'crumbs',len(P.cx),flush=True)
P.render([int(x) for x in a[4:]],P.R+'/out/'+a[0]+'_%03d.png')
