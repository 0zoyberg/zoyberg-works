import bpy, time, sys
sc=bpy.context.scene; sc.render.resolution_percentage=50; sc.camera=bpy.data.objects['CAM']
f=int(sys.argv[sys.argv.index('--')+1])
t0=time.time(); sc.frame_set(f); print('PROF frame_set', round(time.time()-t0,1), flush=True)
t0=time.time(); dg=bpy.context.evaluated_depsgraph_get(); dg.update(); print('PROF dg', round(time.time()-t0,1), flush=True)
sc.render.filepath='/tmp/x'
for label in ('all','nograss'):
    if label=='nograss':
        bpy.data.objects['grass_patch'].hide_render=True
    t0=time.time(); bpy.ops.render.render(write_still=False); print('PROF render',label, round(time.time()-t0,1), flush=True)
    t0=time.time(); sc.frame_set(f+1); print('PROF next frame_set', round(time.time()-t0,1), flush=True)
import os; os._exit(0)
