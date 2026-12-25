"""Step 2: plain blocks from parts.json, numeric checks on every 6th frame, small preview renders."""
import bpy, json, math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layout as L
P = json.load(open(os.path.join(L.HERE,'parts.json')))['parts']
EPS = .004
def world_at(f): return 'ord' if (f<=150 or f>=345) else 'mag'
def shifted(p,dy):
    if p['shape']=='box' and p['moves']:
        q=dict(p); q['min']=[p['min'][0],p['min'][1]+dy,p['min'][2]]; q['max']=[p['max'][0],p['max'][1]+dy,p['max'][2]]; return q
    return p
def box_box(a,b,e): return all(a['min'][i]<b['max'][i]-e and b['min'][i]<a['max'][i]-e for i in range(3))
def arch_box(a,b,e):
    if not (b['min'][1]<a['y1']-e and a['y0']<b['max'][1]-e): return False
    xs=np.linspace(b['min'][0]+e,b['max'][0]-e,60); zs=np.linspace(b['min'][2]+e,b['max'][2]-e,60)
    X,Z=np.meshgrid(xs,zs); r=np.hypot(X-a['cx'],Z-a['cz'])
    return bool(((r>a['r0']+e)&(r<a['r1']-e)&(Z>a['cz'])&(abs(X-a['cx'])<a['half_x']-e)).any())
def overlap(a,b,e=EPS):
    if a['shape']=='box' and b['shape']=='box': return box_box(a,b,e)
    if a['shape']=='arch' and b['shape']=='arch':
        return a['cx']==b['cx'] and a['r0']<b['r1']-e and b['r0']<a['r1']-e and a['y0']<b['y1']-e and b['y0']<a['y1']-e
    return arch_box(a,b,e) if a['shape']=='arch' else arch_box(b,a,e)
def grow(p,g):
    q=dict(p)
    if p['shape']=='box': q['min']=[v-g for v in p['min']]; q['max']=[v+g for v in p['max']]
    else: q.update(r0=p['r0']-g,r1=p['r1']+g,y0=p['y0']-g,y1=p['y1']+g,half_x=p['half_x']+g,cz=p['cz'])
    return q
def dist_cam(p,c):
    if p['shape']=='box': return math.dist(c,[min(max(c[i],p['min'][i]),p['max'][i]) for i in range(3)])
    return 99.
def check():
    bad=[]; ids={p['id']:p for p in P}
    static={w:[p for p in P if p['world'] in ('both',w) and not p['moves']] for w in ('ord','mag')}
    for w,S in static.items():
        for i,a in enumerate(S):
            for b in S[i+1:]:
                if overlap(a,b): bad.append(('overlap',w,a['id'],b['id']))
    for a in P:
        for t in a['touches']:
            if not overlap(grow(a,.012),grow(ids[t],.012),.001): bad.append(('gap',a['id'],t))
    mov=[p for p in P if p['moves']]
    for i,a in enumerate(mov):
        for b in mov[i+1:]:
            if overlap(a,b): bad.append(('overlap-train',a['id'],b['id']))
    near=(99,'')
    for f in list(range(1,361,6))+[118,151,230,300,336,344]:
        c=L.cam_at(f); w=world_at(f); cur=[shifted(p,c['train_shift_y']) for p in P if p['world'] in('both',w)]
        if w=='mag':
            for a in [p for p in cur if p['moves']]:
                for b in [p for p in cur if not p['moves']]:
                    if overlap(a,b): bad.append(('train hits',f,a['id'],b['id']))
    for f in range(1,361):          # camera path on every frame, not only every 6th
        c=L.cam_at(f); w=world_at(f)
        for p in P:
            if p['world'] not in('both',w): continue
            p=shifted(p,c['train_shift_y'] if w=='mag' else 0); d=dist_cam(p,c['location'])
            lim=1.2 if p['kind'] in('figure','post','lamp','sign','wire') else .5
            if p['id']=='wallC_pier_0': continue
            if p['kind'] in('figure','post','lamp','sign') and d<near[0]: near=(round(d,3),p['id'],f)
            if d<lim and not (p['id'].startswith('plat') ): bad.append(('camera',f,p['id'],round(d,2)))
    return bad,near
bad,near=check()
print('PROBLEMS',len(bad)); [print('  ',b) for b in bad[:40]]
print('closest figure/post/lamp/sign to the lens:',near)
json.dump(dict(problems=bad,closest=near,frames_checked=len(range(1,361,6))),open(os.path.join(L.HERE,'build/check_greybox.json'),'w'),indent=1)
if '--render' in sys.argv:
    bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene
    cols={}
    def mesh(name,v,f):
        m=bpy.data.meshes.new(name); m.from_pydata(v,[],f); return m
    pal=dict(wall=(.62,.5,.34),roof=(.32,.4,.46),engine=(.5,.05,.06),emu=(.8,.8,.82),platform=(.35,.36,.38),track=(.2,.17,.14),
             room=(.3,.18,.1),base=(.5,.36,.2),props=(.2,.3,.5),lamps=(1,.8,.4),sign=(.1,.1,.1),figures=(.15,.5,.3))
    objs=[]
    for p in P:
        if p['id'].startswith(('skin','screen')): kind='wire'
        if p['shape']=='box':
            a,b=p['min'],p['max']; v=[(x,y,z) for x in(a[0],b[0]) for y in(a[1],b[1]) for z in(a[2],b[2])]
            f=[(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)]
        else:
            n=40; v=[];f=[]; r0=max(p['r0'],.01)
            t0=math.acos(min(1,p['half_x']/p['r1'])); 
            for k in range(n+1):
                t=t0+(math.pi-2*t0)*k/n
                for r in(r0,p['r1']):
                    for y in(p['y0'],p['y1']): v.append((p['cx']+r*math.cos(t),y,p['cz']+r*math.sin(t)))
            for k in range(n):
                i=4*k; f+=[(i,i+1,i+5,i+4),(i+2,i+6,i+7,i+3),(i,i+4,i+6,i+2),(i+1,i+3,i+7,i+5)]
        o=bpy.data.objects.new(p['id'],mesh(p['id'],v,f)); sc.collection.objects.link(o); o['world']=p['world'];o['moves']=p['moves']
        c=pal[p['group']]; o.color=(*c,.12 if p['id'].startswith(('skin','screen')) else 1); objs.append(o)
    cd=bpy.data.cameras.new('c');co=bpy.data.objects.new('c',cd);sc.collection.objects.link(co);sc.camera=co
    cd.sensor_fit='HORIZONTAL';cd.angle=math.radians(66);cd.clip_start=.02;cd.clip_end=2000
    from mathutils import Vector
    sc.render.engine='BLENDER_WORKBENCH'; sh=sc.display.shading; sh.light='STUDIO';sh.color_type='OBJECT';sh.show_shadows=True;sh.show_cavity=True;sh.cavity_type='BOTH'
    sc.render.resolution_x,sc.render.resolution_y=480,540
    sc.view_settings.view_transform='Standard'
    for f in (1,60,118,151,230,300,336):
        c=L.cam_at(f);w=world_at(f)
        for o in objs:
            o.hide_render=o['world'] not in('both',w); o.location.y=c['train_shift_y'] if o['moves'] else 0
            if f==151 and o.name=='wallC_pier_0': o.hide_render=True
        co.location=c['location'];co.rotation_euler=(Vector(c['look_at'])-Vector(c['location'])).to_track_quat('-Z','Y').to_euler()
        sc.render.filepath=os.path.join(L.HERE,f'tests/grey_{f:03d}.png'); bpy.ops.render.render(write_still=True)
