# Last step: numbers for out/measurements.json. Triangles are counted on frame 240, every copy of a block counted. Run in Blender after the film.
import sys,os,json,glob;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import palace as P,bpy
P.setup(1080,1350,40,.03);S=P.S;S.frame_set(240)
dg=bpy.context.evaluated_depsgraph_get();C={};tri=uni=n=0
for i in dg.object_instances:
    o=i.object
    if o.type!='MESH' or not i.show_self or o.hide_render: continue
    k=o.data.as_pointer()
    if k not in C: o.data.calc_loop_triangles();C[k]=len(o.data.loop_triangles);uni+=C[k]
    tri+=C[k];n+=1
D=json.load(open(P.R+'/out/film_times.json'));v=[D[k] for k in D]
mine='palace.py ice.py figures.py layout_fix.py'.split();code=lambda L:sum(sum(1 for l in open(os.path.join(P.R,f)) if l.strip()) for f in L)
allpy=[os.path.basename(f) for f in glob.glob(P.R+'/*.py')]
M=dict(film='out/film.mp4',frames=len(v),fps=24,seconds=len(v)/24,width=1080,height=1350,blocks=int(P.n),triangles_frame_240=tri,triangles_unique=uni,mesh_copies_frame_240=n,
 lines_of_code_scene=code(mine+['layout.py','motion.py']),lines_of_code_all_py=code(allpy),samples=40,noise_threshold=.03,seconds_per_frame_mean=round(sum(v)/len(v),1),seconds_per_frame_max=max(v),seconds_per_frame_min=min(v),render_hours=round(sum(v)/3600,2),critic_rounds=2)
json.dump(M,open(P.R+'/out/measurements.json','w'),indent=1);print('MEASURE',json.dumps(M))
