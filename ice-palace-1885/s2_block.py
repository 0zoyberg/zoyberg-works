# Step 2a: three single blocks (clear, plume, milky) close up, to compare with the photos of real ice.
import bpy,sys,os,time;R=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,R)
import ice as I,numpy as np
S=I.reset();A=np.array([[-1.15,0,.238,.35,.985,.5,.5],[.05,.1,.238,-.2,.985,.5,.5],[1.25,0,.238,.25,.985,.5,.5]])
a,b=I.build(A,S,seed=3);S.collection.objects.unlink(b)
v=a.data.attributes['var'];v.data.foreach_set('value',np.array([3,4,5],'i'))
wm=I.water()
I.puddle(A,40,wm,S)
m,t,o=I.newmat('wood');p=t('ShaderNodeNewGeometry');n=t.noise(t('ShaderNodeVectorMath',p,(.6,9.,1.),operation='MULTIPLY'),1.5,5.,.6);t.put(o,t('ShaderNodeBsdfPrincipled',_Base_Color=t.col(n,(.018,.011,.007,1),(.10,.06,.035,1)),_Roughness=.35))
bpy.ops.mesh.primitive_plane_add(size=60,location=(0,0,0));bpy.context.object.data.materials.append(m)
w=bpy.data.worlds.new('w');S.world=w;w.use_nodes=True;w.node_tree.nodes['Background'].inputs[0].default_value=(.11,.12,.135,1)
I.light(S,'AREA',(-4,-3,6),900,(.92,.96,1),4,(0,0,0),True);I.light(S,'AREA',(2,5,3),240,(1,.72,.38),2,(0,0,.2),True)
I.camera(S,(0,-4.6,1.5),(.05,0,.2),40,4.7,.14);ar=sys.argv[sys.argv.index('--')+1:];I.cycles(S,int(ar[1]),int(ar[2]),int(ar[3]))
S.render.filepath=R+'/out/'+ar[0]+'.png';x=time.time();bpy.ops.render.render(write_still=True);print('TIME',round(time.time()-x,1))
