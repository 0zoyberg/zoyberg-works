"""quick look: ./run.sh tests/fx.py 142,146,... pct samples [steam] [noblur]"""
import os,sys,time; sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import *; import step4_scene as S, film
a=sys.argv[sys.argv.index('--')+1:]; fr=[int(x) for x in a[0].split(',')]; reset(); t=time.time(); sc=S.build(); n=film.prepare(sc); print(f'BUILD {time.time()-t:.0f}s loose',S.FX.L.N,'keyed',n); gpu(sc,int(a[2]),noise=float(os.environ.get('NOISE','.05'))); r=sc.render; r.resolution_percentage=int(a[1])
for f in fr: t=time.time(); film.frame(sc,f,'steam' in a,'noblur' not in a); r.filepath=os.path.join(HERE,f'tests/fx_{f:03d}.png'); bpy.ops.render.render(write_still=True); print(f'FX {f} {time.time()-t:.1f}s',flush=True)
