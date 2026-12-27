# Brightness of the lower palace in small renders. Arguments after --: frames. Used to find steps in the last hold.
import sys,os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import palace as P,numpy as np,bpy
P.setup(216,270,48,.02);R=P.S.render;R.image_settings.file_format='PNG';p=P.R+'/out/probe.png'
for f in [int(x) for x in sys.argv[sys.argv.index('--')+1:]]:
    P.S.frame_set(f);R.filepath=p;bpy.ops.render.render(write_still=True);im=bpy.data.images.load(p,check_existing=False);a=np.array(im.pixels[:]).reshape(270,216,4)[:,:,:3];print('PROBE',f,'palace',(a[30:100,16:200].mean()*255).round(2),'top',(a[130:190,90:130].mean()*255).round(2))
os.remove(p)
