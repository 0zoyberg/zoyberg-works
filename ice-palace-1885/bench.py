# Speed and brightness of two frames at 432x540, 24 samples. Argument after --: name
import sys,os,numpy as np;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import palace as P,bpy
nm=sys.argv[-1]
for f in (225,80):
    q=P.R+'/out/b_'+nm+'_%03d.png'%f
    if os.path.exists(q): os.remove(q)
P.setup(432,540,24,.02);P.render([225,80],P.R+'/out/b_'+nm+'_%03d.png')
for f in (225,80):
    im=bpy.data.images.load(P.R+'/out/b_'+nm+'_%03d.png'%f);a=np.array(im.pixels[:]).reshape(540,432,4)[...,:3][::-1];print('MEAN',nm,f,'ice area',a[300:400,:].mean((0,1)).round(3) if f==225 else a[200:430,:140].mean((0,1)).round(3))
