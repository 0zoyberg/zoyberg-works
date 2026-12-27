# Step 2b: a wall of 40 blocks, amber lamp behind it, gold firework light from the back, cold night from the front.
# Arguments after --: output name, width, height, samples, lamp (0/1), near (1) or film distance (0)
import bpy,sys,os,time,math;R=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,R)
import ice as I,numpy as np
a=sys.argv[sys.argv.index('--')+1:];name,W,H,SP,LAMP,NEAR=a[0],int(a[1]),int(a[2]),int(a[3]),float(a[4]),int(a[5])
S=I.reset();g=np.random.default_rng(4)
A=np.array([[(i-3.5)+(.25 if k%2 else -.25),0,.25+.5*k,0,.985,.5,.5] for k in range(5) for i in range(8)])
I.build(A,S,seed=11);I.snow(A[A[:,2]>2.],8,I.snowmat(),S,.8,.12);sm=bpy.data.materials['snow'];I.snow(np.array([[0,2.45,-.24,0,10,3.9,.5]]),21,sm,S,.95,.05,.03);I.snow(np.array([[0,-.62,-.24,0,9.4,.75,.5]]),22,sm,S,.62,.07,.02);I.puddle(A[A[:,2]<.3],5,I.water(),S);print('blocks',len(A))
m,t,o=I.newmat('wood');p=t('ShaderNodeNewGeometry');n=t.noise(t('ShaderNodeVectorMath',p,(.6,9.,1.),operation='MULTIPLY'),1.5,5.,.6);t.put(o,t('ShaderNodeBsdfPrincipled',_Base_Color=t.col(n,(.018,.011,.007,1),(.10,.06,.035,1)),_Roughness=.35))
me=bpy.data.meshes.new('table');me.from_pydata([(-40,-20,0),(40,-20,0),(40,16,0),(-40,16,0)],[],[(0,1,2,3)]);me.materials.append(m);S.collection.objects.link(bpy.data.objects.new('table',me))
w=bpy.data.worlds.new('w');S.world=w;w.use_nodes=True;w.node_tree.nodes.clear();t=I.NT(w.node_tree);lp=t.n.new('ShaderNodeLightPath');t.put(t.n.new('ShaderNodeOutputWorld').inputs[0],t('ShaderNodeBackground',t.col(lp.outputs['Is Camera Ray'],t.col(lp.outputs['Is Transmission Ray'],(.05,.062,.085,1),(.20,.235,.28,1)),(.004,.008,.022,1)),1.))
m,t,o=I.newmat('city');t.put(o,t('ShaderNodeEmission',(1,.5,.18,1),14.))
for _ in range(26):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=8,ring_count=6,radius=.10,location=(g.uniform(-45,45),70,g.uniform(-4,5)));bpy.context.object.data.materials.append(m)
I.light(S,'AREA',(-7,-9,8),1350,(.86,.93,1),7,(0,0,1),True)                       # cold sky and snow
I.light(S,'AREA',(7,-8,3),170,(.80,.90,1),6,(0,0,1),True)
I.light(S,'POINT',(3,12,9),9000,(1,.62,.25),1.2)                                  # the firework
if LAMP: I.light(S,'POINT',(-.3,1.0,.55),400*LAMP,(1,.54,.21),.4);I.light(S,'POINT',(-2.7,1.6,.5),36*LAMP,(1,.52,.18),.9);I.light(S,'POINT',(2.3,1.6,.5),36*LAMP,(1,.52,.18),.9)
I.light(S,'POINT',(-5,-7,5),420,(.95,.97,1),.28,None,True);I.light(S,'POINT',(6,-6,6),240,(.95,.97,1),.25,None,True)      # two street lamps: small hard glints on wet ice
if NEAR: I.camera(S,(-2.2,-8.2,1.9),(.05,0,1.28),52,8.4,.12)
else: I.camera(S,(-3.4,-15,2.6),(0,0,2.),52,15.3,.10)
I.cycles(S,W,H,SP,.03 if SP<100 else .015)
S.render.filepath=R+'/out/'+name+'.png';x=time.time();bpy.ops.render.render(write_still=True);import subprocess
subprocess.run(['ffmpeg','-v','error','-y','-i',R+'/out/'+name+'.png','-i',R+'/refs/key_final.jpg','-i',R+'/refs/ice-block-1.jpg','-filter_complex','[0]scale=1000:-1[a];[1]crop=760:420:240:500,scale=560:-1[b];[2]crop=430:303:720:170,scale=-1:309[c];[b][c]hstack[d];[d]scale=1000:-2[e];[a][e]vstack','-frames:v','1','-q:v','2',R+'/out/cmp_'+name+'.jpg']);print('TIME',name,round(time.time()-x,1))
