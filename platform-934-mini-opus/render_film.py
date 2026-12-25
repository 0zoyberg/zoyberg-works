"""Step 8c: render the film. One run = one segment of film.PLAN (a new Blender for each, because the set of clouds changes there).
Skips frames that already exist, so it can stop and resume."""
import os, sys, time, json, resource; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import step4_scene as S, film, OpenImageIO as oiio
OUT=os.path.join(HERE,'build/film'); raw=lambda f:os.path.join(OUT,f'raw_{f:03d}.png'); LOG=os.path.join(HERE,'build/film_times.jsonl')
def log(): return {q['f']:(q['s'],q['samples']) for q in map(json.loads,open(LOG))} if os.path.exists(LOG) else {}
if __name__=='__main__':
    os.makedirs(OUT,exist_ok=True); done={f for f in range(1,361) if os.path.exists(raw(f))}; seg=next((p for p in film.PLAN if any(f not in done for f in range(p[0],p[1]+1))),None)
    if seg:
        todo=[f for f in range(seg[0],seg[1]+1) if f not in done]; print('SEGMENT',seg,len(todo),flush=True)
        if seg[2]:
            reset(); sc=S.build(); film.prepare(sc); gpu(sc,32); film.look(sc); film.method(sc,todo[0]); sc.cycles.denoising_use_gpu=True
        for f in todo:
            t=time.time(); p=os.path.join(OUT,'part.png'); n=0
            if f in film.WHITE: o=oiio.ImageOutput.create(p); o.open(p,oiio.ImageSpec(1440,1620,3,'uint16')); o.write_image(np.ones((1620,1440,3),np.float32)); o.close()
            else: film.frame(sc,f); n=film.samples(f,done,log()); sc.cycles.samples=n; sc.render.filepath=p; bpy.ops.render.render(write_still=True)
            os.replace(p,raw(f)); done.add(f); q=dict(f=f,s=round(time.time()-t,1),samples=n,peak=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/2**30,2)); open(LOG,'a').write(json.dumps(q)+'\n'); print('FILM',q,flush=True)
