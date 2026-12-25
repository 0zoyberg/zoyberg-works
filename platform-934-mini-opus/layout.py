"""Shared numbers for the whole model. 1 unit = 1 cm of model = 1 m of station."""
import json, math, os
HERE = os.path.dirname(os.path.abspath(__file__))
CAM = json.load(open(os.path.join(HERE, 'camera.json')))
FR = CAM['frames']
TABLE_Z, BASE_Z, RAIL_Z, PLAT_Z = -1.6, -1.0, -0.92, 0.0
Y0, Y1 = -40.0, 60.0
WALL_T = 1.2
SPRING, R_IN = 6.0, 16.0          # shed arch centre height and inner radius of the skin
RIB_R0, SKIN_T = 15.55, 0.3
X_WALL = 15.4                     # half width between brick faces
WALL_TOP = SPRING + math.sqrt(R_IN**2 - X_WALL**2)
PIERS = [6*k for k in range(-6, 11)]          # -36 .. 60
RIBS = PIERS[:-1]                              # -36 .. 54
OPENINGS = [6*k+3 for k in range(-6, 10)]     # -33 .. 57 ; -39 is a blind arch
TRACKS = [10.5, 14.2, 25.9, 29.5]
ENG_X, ENG_Y = 10.5, 20.0
def side(s): return 'L' if s < 0 else 'R'

def build_parts():
    P = []
    def box(id, group, x0, x1, y0, y1, z0, z1, touches=(), world='both', moves=False, kind='solid'):
        P.append(dict(id=id, group=group, shape='box', min=[round(v,4) for v in (x0,y0,z0)],
                      max=[round(v,4) for v in (x1,y1,z1)], size=[round(v,4) for v in (x1-x0,y1-y0,z1-z0)],
                      touches=list(touches), world=world, moves=moves, kind=kind))
    def arch(id, group, cx, r0, r1, y0, y1, touches=()):
        P.append(dict(id=id, group=group, shape='arch', cx=cx, cz=SPRING, r0=r0, r1=r1, y0=y0, y1=y1,
                      half_x=X_WALL, touches=list(touches), world='both', moves=False, kind='solid'))
    box('table','room',-150,150,-190,170,-4.6,TABLE_Z)
    box('paint_pot','room',-22.4,-19.6,-53.4,-50.6,TABLE_Z,1.5,['table']); box('paint_pot2','room',-18.6,-16.2,-51.2,-48.8,TABLE_Z,1.0,['table'])
    box('brush','room',-13,-1,-52.5,-49.5,TABLE_Z,-1.0,['table'])
    box('candles','room',-66,-48,88,106,TABLE_Z,16,['table']); box('candle_r','room',60,68,106,114,TABLE_Z,13,['table'])
    box('baseboard','base',-34,34,-44,64,TABLE_Z,BASE_Z,['table'])
    box('strip','base',8.7,12.3,-160,-44,TABLE_Z,BASE_Z,['table','baseboard'])
    # walls: piers, spandrels
    for name,cx in (('wallC',0),('wallL',-32),('wallR',32)):
        x0,x1 = cx-.6,cx+.6
        if name=='wallC':
            for y in PIERS:
                a,b = max(y-1.5,Y0), min(y+1.5,Y1)
                box(f'{name}_pier_{y}','wall',x0,x1,a,b,BASE_Z,4.5,['baseboard',f'{name}_top'])
            box(f'{name}_blind_-39','wall',x0,x1,-40,-37.5,BASE_Z,4.5,['baseboard',f'{name}_top',f'{name}_pier_-36'])
            box(f'{name}_top','wall',x0,x1,Y0,Y1,4.5,WALL_TOP)
        else:
            box(name,'wall',x0,x1,Y0,Y1,BASE_Z,WALL_TOP,['baseboard'])
    box('endwall','wall',-32.6,32.6,Y1,Y1+.8,BASE_Z,SPRING,['baseboard','wallC_top','wallL','wallR'])
    for s in (-1,1):
        S = side(s); cx = 16*s
        w_in, w_out = 'wallC_top', 'wallL' if s<0 else 'wallR'
        arch(f'skin{S}','roof',cx,R_IN,R_IN+SKIN_T,Y0,Y1,[w_in,w_out])
        arch(f'screen{S}','roof',cx,0,R_IN,Y1,Y1+.4,['endwall',f'skin{S}'])
        for y in RIBS:
            arch(f'rib{S}_{y}','roof',cx,RIB_R0,R_IN,y-.14,y+.14,[f'skin{S}',w_in,w_out])
            for e,xw in (('in',.6*s),('out',31.4*s)):
                d = s if e=='in' else -s
                xa,xb = sorted((xw,xw+d*.4)); wn = w_in if e=='in' else w_out
                box(f'leg{S}_{e}_{y}','roof',xa,xb,y-.14,y+.14,SPRING,8.1,[wn,f'corbel{S}_{e}_{y}'])
                xa,xb = sorted((xw,xw+d*.55))
                box(f'corbel{S}_{e}_{y}','wall',xa,xb,y-.32,y+.32,5.3,SPRING,[wn])
        # platforms and tracks
        xa,xb = sorted((.6*s,9*s)); box(f'platA{S}','platform',xa,xb,Y0,Y1,BASE_Z,PLAT_Z,['baseboard','wallC_pier_0'])
        xa,xb = sorted((16*s,24*s)); box(f'platB{S}','platform',xa,xb,Y0,Y1,BASE_Z,PLAT_Z,['baseboard'])
        for i,t in enumerate(TRACKS):
            c = t*s if s>0 else -(10.55 if i==0 else t)
            box(f'track{S}{i}','track',c-1.28,c+1.28,-44,59,BASE_Z,RAIL_Z,['baseboard'])
            box(f'buffer{S}{i}','platform',c-1.2,c+1.2,59.05,59.95,RAIL_Z,.55,[])
    box('track_strip','track',ENG_X-1.28,ENG_X+1.28,-160,-44,BASE_Z,RAIL_Z,['strip','trackR0'])
    # ordinary train
    for i,(a,b) in enumerate(((-8,14),(14.25,36.2),(36.45,58.4))):
        box(f'emu_{i}','emu',-11.95,-9.15,a,b,RAIL_Z,2.95,['trackL0'],'ord')
    # steam engine (moves by train_shift_y); wheels touch the rail
    X,Y,Z = ENG_X,ENG_Y,RAIL_Z
    m = dict(world='mag',moves=True)
    box('eng_wheels','engine',X-.86,X+.86,Y+1.25,Y+18.75,Z,Z+.45,['trackR0'],**m)
    box('eng_frame','engine',X-1.33,X+1.33,Y,Y+12.4,Z+.45,Z+1.62,['eng_wheels'],**m)
    box('eng_boiler','engine',X-.95,X+.95,Y+1.5,Y+10.4,Z+1.62,Z+3.55,['eng_frame'],**m)
    box('eng_chimney','engine',X-.35,X+.35,Y+2.4,Y+3.1,Z+3.55,Z+3.95,['eng_boiler'],**m)
    box('eng_cab','engine',X-1.33,X+1.33,Y+10.4,Y+12.4,Z+1.62,Z+3.75,['eng_frame','eng_boiler'],**m)
    box('eng_tender','engine',X-1.33,X+1.33,Y+12.4,Y+19,Z+.45,Z+3.25,['eng_wheels','eng_cab'],**m)
    box('coach','engine',X-1.35,X+1.35,Y+19.2,Y+38.5,Z,Z+3.75,['trackR0'],**m)
    # ordinary furniture
    def prop(id,x,y,w,d,h,world,kind='post',z=0,touch=None):
        box(id,'props',x-w/2,x+w/2,y-d/2,y+d/2,z,z+h,[touch or ('platAL' if x<0 else 'platAR')],world,False,kind)
    prop('totem_a',-7.3,11,.9,.22,3.1,'ord'); prop('totem_b',-7.3,37,.9,.22,3.1,'ord')
    prop('totem_c',-1.9,-26,.9,.22,3.1,'ord')
    for i,y in enumerate((-24,-12,12,24,36)): prop(f'bench_{i}',-1.05,y,.7,2.0,.85,'ord','furniture')
    for i,y in enumerate((-19.6,7.6,19,43)): prop(f'bin_{i}',-1.0,y,.4,.4,.95,'ord','furniture')
    for i,y in enumerate((-32,-20,22,34,46)): prop(f'post_ord_{i}',-4.9 if y>0 else -8.2,y,.14,.14,4.2,'ord')
    # magic furniture
    for i,y in enumerate((-39,-27,-15,-3,9,21,33,45,57)): prop(f'lamp_post_{i}',8.0,y,.5,.5,4.0,'mag','lamp')
    for i,(x,y,w,d,h) in enumerate(((1.9,13.4,1.4,2.2,1.7),(1.8,25.4,1.4,2.2,1.5),(6.9,29.5,1.4,2.2,1.6),
                                    (1.7,-9.2,1.3,2.0,1.4),(6.9,-21.5,1.4,2.2,1.6),(1.8,40,1.4,2.2,1.6))):
        prop(f'trolley_{i}',x,y,w,d,h,'mag','furniture')
    for i,(x,y,w,d,h) in enumerate(((7.0,13.2,.9,.7,.9),(6.2,19.4,1.1,.8,1.1),(1.3,19.6,.9,1.2,1.0),(7.4,-6.6,.9,1.0,.8),(1.3,-20.5,1.0,1.2,1.0))):
        prop(f'trunks_{i}',x,y,w,d,h,'mag','furniture')
    # far platforms: lamps, posts, benches
    for i,y in enumerate((-33,-21,-9,3,15,27,39,51)):
        prop(f'lampB_{i}',20.0,y,.5,.5,4.0,'mag','lamp',touch='platBR'); prop(f'postB_{i}',-20.0,y,.14,.14,4.2,'ord',touch='platBL')
    for i,y in enumerate((-27,-3,21,45)):
        prop(f'benchBo_{i}',-20.0,y,.7,2.0,.85,'ord','furniture',touch='platBL'); prop(f'trunksB_{i}',19.6,y,1.0,1.2,1.0,'mag','furniture',touch='platBR')
    # hanging lamps under every second rib of the magic shed
    for i,y in enumerate(range(-30,55,12)):
        for j,x in enumerate((8,16,24)): box(f'hang_{j}_{y}','lamps',x-.45,x+.45,y-.45,y+.45,9.3,9.9,[],'mag',False,'lamp')
    # wall lamps on both faces of the middle wall, magic glows / ordinary is dead white glass
    for y in PIERS[:-1]:
        if y==0: continue
        for s,w in ((-1,'ord'),(1,'mag')):
            xa,xb = sorted((.6*s,1.35*s))
            box(f'globe{side(s)}_{y}','lamps',xa,xb,y-.25,y+.25,3.15,3.95,[f'wallC_pier_{y}'],w,False,'lamp')
    # the sign, hung from the rib at Y 18
    box('sign_934','sign',4.2,7.4,17.94,18.06,4.5,6.5,['sign_rods'],'mag',False,'sign')
    box('sign_rods','sign',4.6,7.0,17.97,18.03,6.5,16.4,['sign_934'],'mag',False,'wire')
    for i,(x,y) in enumerate(FIG_ORD): box(f'fig_ord_{i}','figures',x-.33,x+.33,y-.33,y+.33,0,1.78,['platAL' if x>-10 else 'platBL'],'ord',False,'figure')
    for i,(x,y) in enumerate(FIG_MAG): box(f'fig_mag_{i}','figures',x-.33,x+.33,y-.33,y+.33,0,1.78,['platAR' if x<10 else 'platBR'],'mag',False,'figure')
    return P

FIG_ORD = [(-8.2,-7.4),(-7.5,-5.9),(-7.9,-1.6),(-7.4,.2),(-1.7,8.9),(-2.6,9.7),(-6.5,5.2),(-4.3,12.6),(-7.7,15.4),(-2.3,16.4),
           (-6.0,18.3),(-3.4,21.7),(-7.4,24.0),(-1.9,28.2),(-5.4,29.5),(-7.6,32.8),(-3.6,38.2),(-6.2,42.0),(-2.2,48.3),(-7.0,50.5),
           (-2.0,-16.4),(-1.5,-29.4),(-3.0,-33.0),(-2.2,-33.8),(-21.6,-20),(-18.0,8),(-21.2,30),(-17.8,31.2)]
FIG_MAG = [(8.3,7.6),(5.0,14.6),(1.4,9.2),(2.3,16.9),(3.2,21.6),(1.4,16.0),(5.0,24.2),(7.9,25.4),(4.0,30.2),(2.4,33.6),(7.7,35.5),
           (5.6,38.2),(3.3,45.0),(7.5,48.0),(8.1,2.4),(7.4,1.4),(7.8,-11.5),(1.3,-14.2),(7.3,-17.0),(1.5,-26.4),(6.7,-31.0),(7.6,-31.8),(18.0,-14),(21.7,9),(18.2,33),(22.0,-27)]
def cam_at(f): return FR[f-1]
