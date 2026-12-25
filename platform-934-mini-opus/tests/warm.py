"""which light makes the warm spot in the roof at frame 118? one crop per variant"""
import os,sys,time; sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import *; import step4_scene as S, OpenImageIO as oiio
reset(); sc=S.build(); gpu(sc,24,noise=.05); r=sc.render; r.use_border=r.use_crop_to_border=True; x0,y0,x1,y1=440,120,640,300; r.border_min_x=x0/1440;r.border_max_x=x1/1440;r.border_min_y=1-y1/1620;r.border_max_y=1-y0/1620
S.set_frame(118); O=bpy.data.objects
C=[o for o in O if o.name.startswith('L_candle')]; F=[o for o in O if o.name.startswith('candle')]
def shot(k):
    p=os.path.join(HERE,f'tests/warm_{k}.png'); r.filepath=p; bpy.ops.render.render(write_still=True); I=oiio.ImageInput.open(p); a=I.read_image('float')[...,:3]; I.close(); q=a[40:130,60:130]; print('WARM',k,'max R-B',round(float((q[...,0]-q[...,2]).max()),3),'mean',np.round(q.mean((0,1)),3))
shot('all')
for o in C: o.visible_glossy=False
shot('lights not in reflections')
for o in F: o.visible_glossy=False
shot('flames neither')
for o in C: o.visible_diffuse=False
shot('no candle light on model')
