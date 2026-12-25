"""Step 8f: counts the scene, compares the camera with camera.json, writes out/measurements.json"""
import os, sys, json, glob; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import step4_scene as S, film
reset(); sc=S.build(); film.prepare(sc); J=json.load(open(os.path.join(HERE,'camera.json'))); cam=sc.camera; C={}; worst=0.
for f in range(1,361):
    sc.frame_set(f); m=cam.matrix_world; q=J['frames'][f-1]; lo=Vector(q['location']); d=(Vector(q['look_at'])-lo).normalized(); e=(m.translation-lo).length; a=math.degrees(d.angle(-Vector(m.col[2][:3]))); worst=max(worst,e+a)
    if f in(1,118,151,230,360): C[f]=dict(position_error_cm=round(e,6),aim_error_deg=round(a,5),fov=round(math.degrees(cam.data.angle),3))
def count(f):
    film.frame(sc,f); bpy.context.view_layer.update(); dg=bpy.context.evaluated_depsgraph_get(); n=t=0; K={}
    for i in dg.object_instances:
        o=i.object
        if o.type!='MESH': continue
        k=o.original.data.name
        if k not in K: me=o.data; K[k]=len(me.loops)-2*len(me.polygons)
        n+=1; t+=K[k]
    return n,t
N={f:count(f) for f in(1,147,230)}; R=[json.loads(l) for l in open(os.path.join(HERE,'build/film_times.jsonl'))]; R={r['f']:r for r in R}; q=[r for r in R.values() if r['samples']]
py=[p for p in glob.glob(os.path.join(HERE,'*.py'))+glob.glob(os.path.join(HERE,'*.sh'))]; code=sum(1 for p in py for l in open(p) if l.strip())
out=dict(engine='Blender '+bpy.app.version_string+', Cycles, Metal GPU',resolution=[1440,1620],fps=24,frames=360,samples=dict(min=min(r['samples'] for r in q),max=max(r['samples'] for r in q),mean=round(sum(r['samples'] for r in q)/len(q),1),stills=512),noise_threshold=.01,frames_written_as_plain_white=[342,347],seconds_per_frame=dict(mean=round(sum(r['s'] for r in q)/len(q),1),max=max(r['s'] for r in q)),total_render_hours=round(sum(r['s'] for r in R.values())/3600,2),peak_memory_gb=max(r['peak'] for r in q),objects={f'frame_{f}':v[0] for f,v in N.items()},triangles={f'frame_{f}':v[1] for f,v in N.items()},lines_of_code=code,critic_rounds=5,camera_check=C,camera_worst_error_all_360=round(worst,6),post='dots of the denoiser removed on 144-166, brightness of 150 and 151 lifted, soft flicker averaged along the motion on 1-140 and 166-316, light grain')
json.dump(out,open(os.path.join(HERE,'out/measurements.json'),'w'),indent=1); print('MEASURE',json.dumps(out))
