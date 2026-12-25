"""Step 8d-1: how every pixel moves to the frame before and after (camera and train), quarter size, no lens blur, no steam. Runs after the film.
usage: vectors.py first last"""
import os, sys, time; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import step4_scene as S, film
OUT=os.path.join(HERE,'build/vec'); path=lambda f:os.path.join(OUT,f'vec_{f:03d}.exr')
if __name__=='__main__':
    a=[int(x) for x in sys.argv[sys.argv.index('--')+1:]]; os.makedirs(OUT,exist_ok=True); reset(); sc=S.build(); film.prepare(sc); gpu(sc,1); c=sc.cycles; c.use_denoising=False; c.max_bounces=0; r=sc.render; r.resolution_percentage=25; bpy.context.view_layer.use_pass_vector=True; bpy.context.view_layer.use_pass_z=True
    im=r.image_settings
    if hasattr(im,'media_type'): im.media_type='MULTI_LAYER_IMAGE'
    im.file_format='OPEN_EXR_MULTILAYER'; im.color_depth='16'; im.exr_codec='ZIP'; t=time.time(); n=0
    for f in range(a[0],a[1]+1):
        if os.path.exists(path(f)): continue
        film.frame(sc,f,False,False); sc.camera.data.dof.use_dof=False; r.filepath=path(f); bpy.ops.render.render(write_still=True); n+=1
    print(f'VEC {a[0]}-{a[1]} {n} frames {time.time()-t:.0f}s',flush=True)
