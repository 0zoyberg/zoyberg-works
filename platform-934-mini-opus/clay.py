"""Step 8e: the same 360 frames as plain grey clay, no steam, dust or snow. Workbench. usage: clay.py [first last] [pct]"""
import os, sys, time; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import step4_scene as S, film
if __name__=='__main__':
    a=[int(x) for x in sys.argv[sys.argv.index('--')+1:]]; lo,hi=(a[0],a[1]) if len(a)>1 else (1,360); st=a[3] if len(a)>3 else 1; reset(); sc=S.build(); film.prepare(sc); r=sc.render; r.engine='BLENDER_WORKBENCH'; r.resolution_x,r.resolution_y=1440,1620; r.resolution_percentage=a[2] if len(a)>2 else 100
    sh=sc.display.shading; sh.light='STUDIO'; sh.color_type='SINGLE'; sh.single_color=(.60,.60,.60); sh.studio_light='paint.sl'; sh.show_shadows=False; sh.cavity_valley_factor=1.6; sh.curvature_ridge_factor=.6; sh.curvature_valley_factor=.8; sh.show_cavity=True; sh.cavity_type='BOTH'; sh.show_object_outline=False; sc.display.render_aa='8'; sc.view_settings.view_transform='Standard'; r.image_settings.file_format='PNG'; r.image_settings.color_depth='8'; O=os.path.join(HERE,'build/clay'); os.makedirs(O,exist_ok=True)
    for o in bpy.data.objects:
        if o.type=='MESH' and (o.name.startswith(('sn_','snow','V_')) or all(m and m.name.split('_')[0] in('snow','glass','cleanglass','roomglass') for m in o.data.materials)) and o.name!='snowsky': o.hide_render=True
    t=time.time()
    for f in range(lo,hi+1,st):
        film.frame(sc,f,False,False); q=bpy.data.objects.get('FLAKES'); 
        if q: q.hide_render=True
        r.filepath=os.path.join(O,f'clay_{f:03d}.png'); bpy.ops.render.render(write_still=True)
    print(f'CLAY {lo}-{hi} {time.time()-t:.0f}s',flush=True)
