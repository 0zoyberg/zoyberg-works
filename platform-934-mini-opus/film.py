"""Step 8: the film. Keys camera and train for motion blur, then puts one frame at a time in place."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import step4_scene as S
NOBLUR=(150,151,344,345)
def prepare(sc):
    """camera, train, wheels and rods get one linear key per frame; everything else is written per frame"""
    bpy.context.preferences.edit.keyframe_new_interpolation_type='LINEAR'; O=bpy.data.objects; cam=O['CAM']; mv=[O['TRAIN']]+[o for o in O if o.name[:2] in('WD','WB','WT','WC') and o.name[2:].isdigit()]+[o for o in O if o.name.startswith('ROD_')]; prev=None
    for f in range(1,361):
        c=L.cam_at(f); aim(cam,c['location'],c['look_at']); e=cam.rotation_euler.copy()
        if prev: e.make_compatible(prev); cam.rotation_euler=e
        prev=e.copy(); cam.keyframe_insert('location',frame=f); cam.keyframe_insert('rotation_euler',frame=f)
        if 199<=f<=344:
            S.step3_engine.pose(c['train_shift_y'])
            for o in mv:
                if o is mv[0] or o.name.startswith('ROD'): o.keyframe_insert('location',frame=f)
                if o is not mv[0]: o.keyframe_insert('rotation_euler',frame=f)
    r=sc.render; r.fps=24; r.motion_blur_shutter=.5; r.motion_blur_position='CENTER'; sc.frame_start,sc.frame_end=1,360; return len(mv)
def frame(sc,f,steam=True,blur=True): sc.frame_set(f); S.set_frame(f,steam); sc.render.use_motion_blur=blur and f not in NOBLUR
def look(sc):
    """render settings only the film uses"""
    c=sc.cycles; c.use_animated_seed=True; c.adaptive_min_samples=0
# ---------------------------------------------------------------- the plan: first, last, wanted samples, seconds per sample at full size (measured)
PLAN=[(1,60,32,1.32),(61,140,36,1.6),(141,150,28,5.5),(151,185,28,3.8),(186,250,44,2.3),(251,315,44,2.2),(316,341,28,4.5),(342,347,0,0),(348,359,28,3.),(360,360,32,1.32)]
BUDGET=33000.                                                # seconds for all frames; the brief allows 36000
WHITE=range(342,348)                                         # solid white from edge to edge (checked with Cycles on 345 and 347): written directly
def seg(f): return next(p for p in PLAN if p[0]<=f<=p[1])
def samples(f,done,log):
    """wanted samples, scaled so that the whole film stays inside the budget. log: finished frames {f: (seconds, samples)}"""
    pr=lambda f,n: 9+n*seg(f)[3]; spent=sum(v[0] for v in log.values()); left=[g for g in range(1,361) if g not in done and g not in WHITE]
    rec=sorted(k for k in log if log[k][1])[-25:]; ra=sum(log[k][0] for k in rec)/max(sum(pr(k,log[k][1]) for k in rec),1e-6) if len(rec)>3 else 1.; ra=min(max(ra,.6),2.)
    k=(BUDGET-spent-9*ra*len(left))/max(ra*sum(seg(g)[2]*seg(g)[3] for g in left),1.); return int(round(seg(f)[2]*min(max(k,.55),1.35)))
def method(sc,f):
    """thick steam is marched in steps: same picture (0.2 of 255), a third of the time"""
    c=sc.cycles; c.volume_biased=f>=316; c.volume_step_rate=8. if f>=316 else 1.
