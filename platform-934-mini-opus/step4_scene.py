"""Step 4: the whole scene: both worlds, light, steam, falling snow. set_frame(f) puts everything in place for one frame."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import step3_wall, step3_roof, step3_platform, step3_engine, step3_figures, step3_room, steam, wallfx, steam_film
LAMP={'L_lamp':3.,'P_lamp':46.,'L_globe':5.,'G_globe':1.6,'W_globe':16.,'L_hang':.7,'L_sign':7.,'L_coach':5.,'L_cab':6.,'L_fire':6.,'L_head':1.5}
def flakes(frame,n=4200):
    r=np.random.default_rng(77); P0=np.stack([r.uniform(.8,31,n),r.uniform(-43,59,n),r.uniform(0,17,n)],1); v=r.uniform(.045,.085,n); ph=r.uniform(0,TAU,(n,2)); H=17.; s=r.uniform(.013,.032,n); J=r.uniform(.55,1.25,(n,12,3))
    P=P0.copy(); P[:,2]=(P0[:,2]-v*frame)%H; P[:,0]+=.25*np.sin(frame*.05+ph[:,0]); P[:,1]+=.25*np.sin(frame*.041+ph[:,1]); vel=np.stack([.25*.05*np.cos(frame*.05+ph[:,0]),.25*.041*np.cos(frame*.041+ph[:,1]),-v],1)*24
    d=np.linalg.norm(P-np.array(L.cam_at(frame)['location']),axis=1); s=s*np.clip((d-1.2)/.9,0,1)*np.clip(P[:,2]/.25,0,1)          # flakes shrink away near the lens and on the ground, none pops
    k=(s>.002)&(np.hypot(P[:,0]-16,np.maximum(P[:,2]-6,0))<15.2)
    m=MB(1); t=(1+5**.5)/2; I=np.array([(-1,t,0),(1,t,0),(-1,-t,0),(1,-t,0),(0,-1,t),(0,1,t),(0,-1,-t),(0,1,-t),(t,0,-1),(t,0,1),(-t,0,-1),(-t,0,1)])/1.9
    F=[(0,11,5),(0,5,1),(0,1,7),(0,7,10),(0,10,11),(1,5,9),(5,11,4),(11,10,2),(10,7,6),(7,1,8),(3,9,4),(3,4,2),(3,2,6),(3,6,8),(3,8,9),(4,9,5),(2,4,11),(6,2,10),(8,6,7),(9,8,1)]
    for p,q,j in zip(P[k],s[k],J[k]): m.add(p+I*q*j,F,'snow',.5)
    return m,np.repeat(vel[k],12,0)
DAYE=19000
def sky(l):
    """broken winter sky: soft cloud patches, a slow fade at the open end, and the gutter that runs above every roof rib"""
    l.use_nodes=True; nt=l.node_tree; ln=nt.links.new; em=[n for n in nt.nodes if n.type=='EMISSION'][0]; N=nt.nodes.new; M=lambda op,a,b: _m(nt,op,a,b)
    g=N('ShaderNodeNewGeometry'); s=N('ShaderNodeSeparateXYZ'); ln(g.outputs['Position'],s.inputs[0]); n=N('ShaderNodeTexNoise'); n.inputs['Scale'].default_value=.17; n.inputs['Detail'].default_value=3; ln(g.outputs['Position'],n.inputs['Vector'])
    def smooth(v,a,b): r=N('ShaderNodeMapRange'); r.interpolation_type='SMOOTHSTEP'; r.inputs[1].default_value=a; r.inputs[2].default_value=b; ln(v,r.inputs[0]); return r.outputs[0]
    cl=M('ADD',M('MULTIPLY',smooth(n.outputs[0],.36,.62),.80),.20); fade=M('ADD',M('MULTIPLY',smooth(s.outputs[1],-38.,-6.),.94),.06)
    d=M('ABSOLUTE',M('SUBTRACT',M('FRACT',M('DIVIDE',M('ADD',s.outputs[1],600+.95+3),6.),0),.5),0); bar=M('ADD',M('MULTIPLY',smooth(d,.045,.10),.70),.30)          # ribs every 6 cm, .95 = drift between panel and roof
    ln(M('MULTIPLY',M('MULTIPLY',cl,fade),bar),em.inputs['Strength'])
def _m(nt,op,a,b):
    n=nt.nodes.new('ShaderNodeMath'); n.operation=op
    for i,v in enumerate((a,b)):
        if isinstance(v,(int,float)): n.inputs[i].default_value=v
        else: nt.links.new(v,n.inputs[i])
    return n.outputs[0]
def build(quiet=False):
    sc=bpy.context.scene; R,O,M=coll('ROOM'),coll('ORD'),coll('MAG')
    step3_wall.build(O,M); step3_roof.build(O,M); step3_platform.build(None,O,M); step3_engine.build(M); step3_figures.build(O,M); step3_room.build(R); bg(sc,(.012,.018,.035),.25)
    for n,col,p in(('wall',O,'steam_wall'),('engine',M,'steam_eng')): pass
    # ordinary: grey-white daylight from the ridge, a little stronger on one side so there are shadows
    for s in(-1,1):
        o=along(area(O,f'DAY{s}',(16*s-2.5,8.5,24.5),(16*s+5.2,14.5,0),21,DAYE,(.90,.95,1.),95),(16*s-2.5,8.5,24.5),(16*s+5.2,14.5,0)); o.data.spread=math.radians(.8); sky(o.data)
        along(area(O,f'DAYF{s}',(16*s+6,6,18.2),(16*s-2,6,0),4,2000,(.80,.90,1.),90),(16*s+6,6,18.2),(16*s-2,6,0))
    area(O,'DAYEND',(-16,-38,14),(-14,0,2),14,2600,(.88,.94,1.),6)
    # magic: faint blue night through the glass; the lamps do the rest
    for s in(-1,1): along(area(M,f'NIGHT{s}',(16*s,8,21),(16*s,8,0),14,3600,(.22,.40,1.),96),(16*s,8,21),(16*s,8,0))
    area(M,'NIGHTEND',(16,-43,17),(14,0,3),24,1100,(.25,.44,1.),8)
    for o in [*M.objects,*O.objects]:
        if o.type=='LIGHT':
            for k,v in LAMP.items():
                if o.name.startswith(k): o.data.energy*=v
    c=camera(sc,(0,0,10),(0,0,0),66,.028,10); c.name='CAM'; global FX; FX=wallfx.WallFX(); return sc
# ---------------------------------------------------------------- focus: always on what the shot is about
FSTOP=([1,60,100,118,152,175,230,344,344.5,360],[.032,.036,.060,.080,.080,.055,.062,.062,.032,.032])
fstop=lambda f:float(np.interp(f,*FSTOP))
def along_view(f,p): c=L.cam_at(f); o=np.array(c['location']); w=np.array(c['look_at'])-o; return float((np.array(p)-o)@(w/np.linalg.norm(w)))
def ease(a,b,x): t=min(max((x-a)/(b-a),0),1); return t*t*(3-2*t)
def focus(f):
    """table edge -> the pier -> the bricks in front of the lens -> focus pull to the engine"""
    front_,pier,hit=np.array((-8,-36,9.)),np.array((-.8,-1.5,1.8)),np.array((-.6,-.38,1.52))
    if f>=345: return along_view(f,front_)
    if f<=146: k=ease(30,95,f); t=front_+(pier-front_)*k; t=t+(hit-t)*ease(120,140,f); return along_view(f,t)
    near=max(along_view(min(f,150),hit),.80) if f<150 else .80+.45*ease(150,154,f)
    eng=along_view(f,(L.ENG_X-.6,L.ENG_Y+L.cam_at(f)['train_shift_y']+1.2,1.4)); return math.exp(math.log(near)+(math.log(eng)-math.log(near))*ease(154,175,f))
def lc(name): return bpy.context.view_layer.layer_collection.children[name]
def set_frame(f,steam_on=True):
    sc=bpy.context.scene; c=L.cam_at(f); w='ORD' if (f<=150 or f>=345) else 'MAG'; 
    for q in('ORD','MAG'):
        if lc(q).exclude!=(w!=q): lc(q).exclude=w!=q          # touching it again would rebuild the whole scene
    FX.set(f); cam=bpy.data.objects['CAM']; aim(cam,c['location'],c['look_at'])
    d=cam.data.dof; d.use_dof=True; d.aperture_fstop=fstop(f); d.focus_distance=focus(f)
    if w=='MAG': step3_engine.pose(c['train_shift_y'])
    if steam_on: steam_film.place(f,FX.col)
    if w=='MAG':
        o=bpy.data.objects.get('FLAKES')
        if o: bpy.data.meshes.remove(o.data)
        fm,fv=flakes(f); wallfx.add_velocity(fm.obj('FLAKES',bpy.data.collections['MAG']).data,fv)
DENS=dict(wall=8.5,engine=95.)
if __name__=='__main__':
    a=sys.argv[sys.argv.index('--')+1:]; fr=[int(x) for x in a[0].split(',')]; pc=int(a[1]) if len(a)>1 else 25; sm=int(a[2]) if len(a)>2 else 48; tag=a[3] if len(a)>3 else 'look'
    import time; t=time.time(); reset(); sc=build(); print(f'BUILD {time.time()-t:.1f}s'); gpu(sc,sm,noise=.03 if sm<200 else .01); sc.render.resolution_percentage=pc
    if len(a)>4:                                            # crop test: x0,y0,x1,y1 in final pixels from the top left
        x0,y0,x1,y1=[int(v) for v in a[4].split(',')]; r=sc.render; r.use_border=True; r.use_crop_to_border=True; r.border_min_x=x0/1440; r.border_max_x=x1/1440; r.border_min_y=1-y1/1620; r.border_max_y=1-y0/1620
    for f in fr: t=time.time(); set_frame(f); sc.render.filepath=os.path.join(HERE,f'tests/{tag}_{f:03d}_{sm}.png'); bpy.ops.render.render(write_still=True); print(f'FRAME {f} {time.time()-t:.1f}s')
