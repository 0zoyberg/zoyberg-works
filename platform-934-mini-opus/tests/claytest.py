import os,sys,time; sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import *; import step4_scene as S, film
reset(); sc=S.build(); film.prepare(sc); r=sc.render; r.engine='BLENDER_WORKBENCH'; r.resolution_x,r.resolution_y=1440,1620; r.resolution_percentage=100; sh=sc.display.shading; sh.light='STUDIO'; sh.color_type='SINGLE'; sh.single_color=(.8,.79,.77); sh.show_object_outline=False; sc.view_settings.view_transform='Standard'; r.image_settings.file_format='PNG'; r.image_settings.color_depth='8'
for o in bpy.data.objects:
    if o.type=='MESH' and (o.name.startswith(('sn_','snow','V_')) or all(m and m.name.split('_')[0] in('snow','glass','cleanglass','roomglass') for m in o.data.materials)) and o.name!='snowsky': o.hide_render=True
print('CT lights',[l.name for l in bpy.context.preferences.studio_lights if l.type=='STUDIO'],flush=True)
def go(f,n):
    r.filepath=os.path.join(HERE,f'tests/ct_{n}_{f}.png'); t=time.time(); bpy.ops.render.render(write_still=True); print('CT',f,n,round(time.time()-t,1),flush=True)
for f in(10,230):
    t=time.time(); film.frame(sc,f,False,False); q=bpy.data.objects.get('FLAKES')
    if q: q.hide_render=True
    print('CT set',f,round(time.time()-t,1),flush=True)
    for n,(s,c,aa,l) in dict(a=(False,True,'8','DEFAULT'),b=(False,True,'8','paint.sl'),c=(False,True,'8','studio.sl'),d=(False,True,'16','rim.sl')).items():
        sh.show_shadows=s; sh.show_cavity=c; sh.cavity_type='BOTH'; sh.cavity_ridge_factor=1.; sh.cavity_valley_factor=1.6; sh.curvature_ridge_factor=.6; sh.curvature_valley_factor=.8; sc.display.render_aa=aa
        try: sh.studio_light=l
        except Exception as e: print('CT no',l); continue
        go(f,n)
