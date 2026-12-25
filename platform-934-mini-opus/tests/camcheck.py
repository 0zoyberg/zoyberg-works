import os,sys,json; sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import *; import step4_scene as S, film
reset(); sc=S.build(); film.prepare(sc); J=json.load(open(os.path.join(HERE,'camera.json'))); cam=sc.camera; worst=0
for f in list(range(1,361)):
    sc.frame_set(f); m=cam.matrix_world; q=J['frames'][f-1]; lo=Vector(q['location']); d=(Vector(q['look_at'])-lo).normalized(); e=(m.translation-lo).length; a=math.degrees(d.angle(-Vector(m.col[2][:3]))); worst=max(worst,e+a)
    if f in(1,118,151,230,360): print(f'CAMCHECK {f} position error {e:.6f} cm, aim error {a:.5f} deg, up {m.col[1][2]:.3f}, fov {math.degrees(cam.data.angle):.2f}, near {cam.data.clip_start:.3f}, train {bpy.data.objects["TRAIN"].location.y-L.ENG_Y:.3f} / {q["train_shift_y"]}')
print('CAMCHECK worst of 360',round(worst,6),'res',sc.render.resolution_x,sc.render.resolution_y,'fps',sc.render.fps)
