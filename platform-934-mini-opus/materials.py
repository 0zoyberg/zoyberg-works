"""All materials. Every solid one goes through the shared group MINIATURE (paint, brush marks, wear, dust, relief)."""
import bpy
def _n(nt,t,loc=(0,0),**k):
    n=nt.nodes.new(t)
    for a,v in k.items():
        if a.startswith('i_'): n.inputs[a[2:].replace('_',' ')].default_value=v
        else: setattr(n,a,v)
    return n
def _math(nt,op,a,b=None,c=None,clamp=False):
    n=nt.nodes.new('ShaderNodeMath'); n.operation=op; n.use_clamp=clamp
    for i,x in enumerate((a,b,c)):
        if x is None: continue
        if isinstance(x,(int,float)): n.inputs[i].default_value=x
        else: nt.links.new(x,n.inputs[i])
    return n.outputs[0]
def _smooth(nt,x,a,b):
    n=nt.nodes.new('ShaderNodeMapRange'); n.interpolation_type='SMOOTHSTEP'
    nt.links.new(x,n.inputs[0])
    for i,v in ((1,a),(2,b)):
        if isinstance(v,(int,float)): n.inputs[i].default_value=v
        else: nt.links.new(v,n.inputs[i])
    return n.outputs[0]
def _mix(nt,f,a,b,mode='MIX'):
    n=nt.nodes.new('ShaderNodeMix'); n.data_type='RGBA'; n.blend_type=mode
    for s,x in ((n.inputs[0],f),(n.inputs[6],a),(n.inputs[7],b)):
        if isinstance(x,(int,float)): s.default_value=x
        elif isinstance(x,tuple): s.default_value=(*x,1) if len(x)==3 else x
        else: nt.links.new(x,s)
    return n.outputs[2]
def miniature():
    g=bpy.data.node_groups.get('MINIATURE')
    if g: return g
    g=bpy.data.node_groups.new('MINIATURE','ShaderNodeTree'); I=g.interface
    def sock(n,t,d,io='INPUT'):
        s=I.new_socket(n,in_out=io,socket_type=t)
        if d is not None: s.default_value=d
    F='NodeSocketFloat';C='NodeSocketColor'
    for n,t,d in (('Color',C,(.5,.5,.5,1)),('Rough',F,.6),('Metal',F,0),('Var',F,.25),('Bump',F,.5),('Brush',F,.5),('Scale',F,1),
                  ('Dust',F,.35),('Dust Color',C,(.42,.39,.35,1)),('Dust Edge',F,.45),('Wear',F,.3),('Wear Color',C,(.5,.46,.4,1)),('Coat',F,0),('Wet',F,0),('Height',F,0),('Emit',F,0)): sock(n,t,d)
    sock('BSDF','NodeSocketShader',None,'OUTPUT')
    i=_n(g,'NodeGroupInput'); o=_n(g,'NodeGroupOutput'); ln=g.links.new
    tc=_n(g,'ShaderNodeTexCoord'); oi=_n(g,'ShaderNodeObjectInfo'); ad=_n(g,'ShaderNodeVectorMath',operation='MULTIPLY_ADD')
    cx=_n(g,'ShaderNodeCombineXYZ'); r=_math(g,'MULTIPLY',oi.outputs['Random'],57.)
    for k in range(3): ln(r,cx.inputs[k])
    ln(tc.outputs['Object'],ad.inputs[0]); sc=_n(g,'ShaderNodeCombineXYZ')
    for k in range(3): ln(i.outputs['Scale'],sc.inputs[k])
    ln(sc.outputs[0],ad.inputs[1]); ln(cx.outputs[0],ad.inputs[2]); P=ad.outputs[0]
    def noise(s,d=4,rough=.55,vec=P,dist=0):
        n=_n(g,'ShaderNodeTexNoise'); n.inputs['Scale'].default_value=s;n.inputs['Detail'].default_value=d;n.inputs['Roughness'].default_value=rough;n.inputs['Distortion'].default_value=dist
        ln(vec,n.inputs['Vector']); return n.outputs[0]
    big=noise(.55,4); mid=noise(3.2,4,.6); fine=noise(22,4,.65)
    st=_n(g,'ShaderNodeVectorMath',operation='MULTIPLY'); ln(P,st.inputs[0]); st.inputs[1].default_value=(26,24,2.2)
    brush=noise(1.,3,.6,st.outputs[0],.6)
    geo=_n(g,'ShaderNodeNewGeometry'); sx=_n(g,'ShaderNodeSeparateXYZ'); ln(geo.outputs['Normal'],sx.inputs[0])
    # value variation
    v=_math(g,'ADD',_math(g,'MULTIPLY',_math(g,'SUBTRACT',big,.5),1.3),_math(g,'ADD',_math(g,'MULTIPLY',_math(g,'SUBTRACT',mid,.5),.9),
        _math(g,'MULTIPLY',_math(g,'MULTIPLY',_math(g,'SUBTRACT',brush,.5),1.1),i.outputs['Brush'])))
    val=_math(g,'ADD',1.,_math(g,'MULTIPLY',v,_math(g,'MULTIPLY',i.outputs['Var'],2.2)))
    hs=_n(g,'ShaderNodeHueSaturation'); ln(i.outputs['Color'],hs.inputs['Color']); ln(val,hs.inputs['Value'])
    ln(_math(g,'ADD',.5,_math(g,'MULTIPLY',_math(g,'SUBTRACT',mid,.5),.03)),hs.inputs['Hue'])
    # worn edges from pointiness, broken up by noise
    pt=_math(g,'ADD',geo.outputs['Pointiness'],_math(g,'MULTIPLY',_math(g,'SUBTRACT',mid,.5),.22))
    wear=_math(g,'MULTIPLY',_smooth(g,pt,.545,.64),i.outputs['Wear'],clamp=True)
    c=_mix(g,wear,hs.outputs[0],i.outputs['Wear Color'])
    # grime in hollows
    cav=_math(g,'MULTIPLY',_smooth(g,pt,.47,.38),.55,clamp=True); c=_mix(g,cav,c,(.035,.03,.026))
    # dust or snow on faces that look up
    dn=_math(g,'ADD',_math(g,'MULTIPLY',mid,.65),_math(g,'MULTIPLY',fine,.35))
    th=_math(g,'SUBTRACT',1.,i.outputs['Dust']); lo=_math(g,'SUBTRACT',th,_math(g,'MULTIPLY',i.outputs['Dust Edge'],.5)); hi=_math(g,'ADD',th,_math(g,'MULTIPLY',i.outputs['Dust Edge'],.5))
    dust=_math(g,'MULTIPLY',_smooth(g,dn,lo,hi),_smooth(g,sx.outputs[2],.35,.85),clamp=True)
    c=_mix(g,dust,c,i.outputs['Dust Color'])
    # water film
    pud=_math(g,'MULTIPLY',_smooth(g,_math(g,'ADD',big,_math(g,'MULTIPLY',mid,.18)),.5,.66),i.outputs['Wet'],clamp=True); pud=_math(g,'MULTIPLY',pud,_math(g,'SUBTRACT',1.,dust))
    c=_mix(g,_math(g,'MULTIPLY',pud,.6),c,(.012,.013,.016))
    ro=_math(g,'ADD',i.outputs['Rough'],_math(g,'MULTIPLY',_math(g,'SUBTRACT',fine,.5),.35)); ro=_math(g,'ADD',ro,_math(g,'MULTIPLY',_math(g,'SUBTRACT',mid,.5),.25))
    ro=_math(g,'ADD',ro,_math(g,'MULTIPLY',dust,.35)); ro=_math(g,'MULTIPLY',ro,_math(g,'SUBTRACT',1.,_math(g,'MULTIPLY',pud,.88))); ro=_math(g,'MAXIMUM',_math(g,'MINIMUM',ro,1.),.045)
    h=_math(g,'ADD',_math(g,'MULTIPLY',fine,.55),_math(g,'MULTIPLY',_math(g,'MULTIPLY',brush,i.outputs['Brush']),.8)); h=_math(g,'ADD',h,_math(g,'MULTIPLY',dust,1.1)); h=_math(g,'ADD',h,i.outputs['Height'])
    bp=_n(g,'ShaderNodeBump'); bp.inputs['Distance'].default_value=.012; ln(h,bp.inputs['Height']); ln(_math(g,'MULTIPLY',i.outputs['Bump'],_math(g,'SUBTRACT',1.,_math(g,'MULTIPLY',pud,.85))),bp.inputs['Strength'])
    b=_n(g,'ShaderNodeBsdfPrincipled'); ln(c,b.inputs['Base Color']); ln(ro,b.inputs['Roughness']); ln(bp.outputs[0],b.inputs['Normal'])
    ln(_math(g,'MULTIPLY',i.outputs['Metal'],_math(g,'SUBTRACT',1.,dust)),b.inputs['Metallic']); ln(_math(g,'MULTIPLY',i.outputs['Coat'],_math(g,'SUBTRACT',1.,dust)),b.inputs['Coat Weight']); b.inputs['Coat Roughness'].default_value=.16
    ln(i.outputs['Color'],b.inputs['Emission Color']); ln(i.outputs['Emit'],b.inputs['Emission Strength'])
    ln(b.outputs[0],o.inputs[0]); return g

SNOW=(.80,.84,.90); DUST=(.42,.39,.35); SOOT=(.03,.028,.027)
# name: colour or list of colours picked per part, then the group's inputs
S={
 'brick_ord':dict(c=[(.55,.41,.22),(.24,.165,.11),(.62,.48,.27),(.47,.34,.19),(.68,.55,.35),(.38,.27,.16),(.58,.43,.23),(.50,.38,.22),(.19,.135,.10)],Rough=.85,Var=.28,Bump=.9,Brush=.45,Dust=.17,Wear=.35,Wear_Color=(.62,.53,.38)),
 'brick_mag':dict(c=[(.060,.044,.034),(.085,.058,.042),(.045,.036,.031),(.11,.072,.048),(.036,.031,.029),(.075,.052,.036)],Rough=.75,Var=.35,Bump=.9,Brush=.45,Dust=.40,Dust_Color=SNOW,Dust_Edge=.12,Wear=.25,Wear_Color=(.19,.13,.09)),
 'mortar_ord':dict(c=(.27,.235,.185),Rough=.95,Var=.3,Bump=1.,Dust=.2),
 'mortar_mag':dict(c=(.05,.044,.04),Rough=.9,Var=.3,Bump=1.,Dust=.35,Dust_Color=SNOW,Dust_Edge=.15),
 'stone_ord':dict(c=(.52,.47,.37),Rough=.8,Var=.25,Bump=.6,Dust=.4,Wear=.4,Wear_Color=(.66,.61,.5)),
 'stone_mag':dict(c=(.12,.10,.085),Rough=.7,Var=.3,Bump=.6,Dust=.62,Dust_Color=SNOW,Dust_Edge=.12,Wear=.3,Wear_Color=(.25,.2,.15)),
 'iron_ord':dict(c=(.095,.155,.195),Rough=.5,Var=.2,Bump=.4,Brush=.8,Dust=.35,Wear=.35,Wear_Color=(.25,.31,.34)),
 'iron_mag':dict(c=(.022,.030,.040),Rough=.42,Var=.25,Bump=.4,Brush=.8,Dust=.55,Dust_Color=SNOW,Dust_Edge=.1,Wear=.35,Wear_Color=(.14,.10,.07)),
 'board_ord':dict(c=[(.47,.46,.42),(.51,.50,.46),(.43,.42,.39)],Rough=.7,Var=.2,Bump=.5,Brush=.9,Dust=.2,Wear=.2),
 'board_mag':dict(c=[(.075,.058,.045),(.095,.07,.052),(.06,.048,.04)],Rough=.65,Var=.3,Bump=.5,Brush=.9,Dust=.2,Wear=.2),
 'felt_ord':dict(c=[(.15,.17,.19),(.18,.20,.22),(.13,.15,.165)],Rough=.75,Var=.3,Bump=.6,Dust=.5,Wear=.3),
 'felt_mag':dict(c=(.05,.055,.065),Rough=.7,Var=.3,Bump=.6,Dust=.8,Dust_Color=SNOW,Dust_Edge=.15),
 'lead_ord':dict(c=(.22,.23,.24),Rough=.6,Var=.25,Bump=.5,Dust=.5),
 'lead_mag':dict(c=(.06,.065,.07),Rough=.6,Var=.25,Bump=.5,Dust=.85,Dust_Color=SNOW,Dust_Edge=.15),
 'paving_ord':dict(c=[(.055,.062,.070),(.105,.112,.121),(.078,.086,.095),(.140,.144,.147),(.066,.072,.079),(.118,.122,.125)],Rough=.5,Var=.32,Bump=.35,Brush=.4,Dust=.27,Dust_Color=(.20,.195,.185),Wear=.3,Wear_Color=(.28,.28,.28)),
 'paving_mag':dict(c=[(.045,.044,.045),(.055,.052,.052),(.037,.037,.040),(.062,.057,.054)],Rough=.42,Var=.3,Bump=.35,Brush=.3,Dust=.36,Dust_Color=SNOW,Dust_Edge=.10,Wear=.25,Wear_Color=(.12,.11,.1),Wet=1.),
 'coping_ord':dict(c=[(.40,.39,.36),(.44,.43,.40),(.37,.36,.34)],Rough=.8,Var=.25,Bump=.5,Dust=.35,Wear=.4,Wear_Color=(.55,.53,.49)),
 'coping_mag':dict(c=[(.12,.115,.11),(.14,.13,.125),(.10,.10,.10)],Rough=.55,Var=.25,Bump=.5,Dust=.55,Dust_Color=SNOW,Dust_Edge=.12,Wear=.4,Wear_Color=(.22,.2,.18),Wet=.6),
 'edge_ord':dict(c=(.62,.61,.57),Rough=.6,Var=.25,Bump=.5,Brush=1.,Dust=.3,Wear=.8,Wear_Color=(.35,.33,.3)),
 'edge_mag':dict(c=(.30,.29,.27),Rough=.5,Var=.3,Bump=.5,Brush=1.,Dust=.5,Dust_Color=SNOW,Dust_Edge=.12,Wear=.8,Wear_Color=(.12,.11,.1)),
 'line_ord':dict(c=(.62,.40,.045),Rough=.55,Var=.25,Bump=.5,Brush=1.,Dust=.28,Wear=.7,Wear_Color=(.22,.2,.17)),
 'line_mag':dict(c=(.20,.14,.05),Rough=.5,Var=.3,Bump=.5,Brush=1.,Dust=.4,Dust_Color=SNOW,Dust_Edge=.12,Wear=.7,Wear_Color=(.07,.065,.06)),
 'ballast_ord':dict(c=[(.105,.095,.085),(.165,.15,.13),(.060,.054,.049),(.13,.105,.085),(.21,.19,.165)],Rough=.9,Var=.35,Bump=.8,Dust=.14),
 'ballast_mag':dict(c=[(.085,.076,.068),(.12,.107,.094),(.06,.054,.049)],Rough=.85,Var=.35,Bump=.8,Dust=.16,Dust_Color=SNOW,Dust_Edge=.5),
 'sleeper_ord':dict(c=[(.055,.038,.027),(.072,.050,.034),(.043,.031,.023)],Rough=.8,Var=.35,Bump=.8,Brush=1.,Dust=.12),
 'sleeper_mag':dict(c=[(.075,.050,.034),(.095,.063,.042)],Rough=.75,Var=.35,Bump=.8,Brush=1.,Dust=.12,Dust_Color=SNOW,Dust_Edge=.5),
 'timber_ord':dict(c=(.36,.225,.115),Rough=.6,Var=.35,Bump=.6,Brush=1.6,Dust=.3,Wear=.5,Wear_Color=(.52,.38,.23)),
 'timber_mag':dict(c=(.30,.185,.095),Rough=.6,Var=.35,Bump=.6,Brush=1.6,Dust=.3,Wear=.5,Wear_Color=(.45,.32,.2)),
 'base_ord':dict(c=(.40,.255,.13),Rough=.55,Var=.35,Bump=.5,Brush=1.6,Dust=.3,Wear=.5,Wear_Color=(.55,.4,.25)),
 'base_mag':dict(c=(.36,.23,.12),Rough=.55,Var=.35,Bump=.5,Brush=1.6,Dust=.36,Dust_Color=SNOW,Dust_Edge=.1,Wear=.5,Wear_Color=(.5,.37,.23)),
 'door_ord':dict(c=[(.05,.085,.11),(.06,.10,.12)],Rough=.5,Var=.2,Bump=.4,Brush=1.,Dust=.3,Wear=.5),
 'door_mag':dict(c=[(.05,.025,.018),(.03,.035,.03)],Rough=.45,Var=.2,Bump=.4,Brush=1.,Dust=.4,Dust_Color=SNOW,Dust_Edge=.1,Wear=.5,Wear_Color=(.18,.11,.07)),
 'rail':dict(c=(.72,.70,.67),Rough=.42,Metal=.45,Var=.2,Bump=.3,Dust=.2,Wear=.2),
 'railside':dict(c=(.085,.045,.025),Rough=.8,Var=.3,Bump=.6,Dust=.3),
 'crimson':dict(c=(.235,.012,.014),Rough=.34,Var=.16,Bump=.16,Brush=.55,Dust=.17,Dust_Color=(.20,.13,.11),Wear=.35,Wear_Color=(.42,.10,.07),Coat=.55),
 'crimson_coach':dict(c=(.17,.012,.016),Rough=.38,Var=.18,Bump=.16,Brush=.55,Dust=.2,Dust_Color=(.20,.13,.11),Wear=.35,Wear_Color=(.36,.10,.07),Coat=.45),
 'engblack':dict(c=(.016,.016,.018),Rough=.42,Var=.35,Bump=.3,Brush=.6,Dust=.27,Dust_Color=(.13,.115,.10),Wear=.5,Wear_Color=(.12,.10,.085),Coat=.15),
 'engsmoke':dict(c=(.022,.022,.024),Rough=.5,Var=.35,Bump=.35,Brush=.6,Dust=.25,Dust_Color=(.12,.105,.095),Wear=.5,Wear_Color=(.14,.11,.09)),
 'beamred':dict(c=(.50,.022,.012),Rough=.38,Var=.2,Bump=.2,Brush=.8,Dust=.2,Dust_Color=(.25,.15,.12),Wear=.55,Wear_Color=(.2,.06,.05),Coat=.3),
 'brass':dict(c=(.62,.40,.13),Rough=.26,Metal=1.,Var=.18,Bump=.2,Brush=.4,Dust=.12,Wear=.4,Wear_Color=(.80,.60,.27)),
 'copper':dict(c=(.58,.24,.10),Rough=.3,Metal=1.,Var=.25,Bump=.2,Dust=.12,Wear=.4,Wear_Color=(.80,.42,.24)),
 'oilsteel':dict(c=(.32,.31,.30),Rough=.28,Metal=1.,Var=.35,Bump=.3,Brush=.6,Dust=.14,Dust_Color=(.05,.04,.03),Wear=.5,Wear_Color=(.62,.6,.57)),
 'bufferface':dict(c=(.085,.07,.06),Rough=.45,Metal=.85,Var=.4,Bump=.5,Dust=.15,Wear=.5,Wear_Color=(.26,.17,.10)),
 'coal':dict(c=[(.012,.012,.013),(.02,.02,.021),(.03,.03,.032)],Rough=.38,Var=.4,Bump=1.,Dust=.2,Wear=.5,Wear_Color=(.09,.09,.09)),
 'gold':dict(c=(.62,.42,.09),Rough=.45,Var=.15,Bump=.2,Brush=.8,Dust=.1,Wear=.5,Wear_Color=(.4,.2,.08)),
 'roofgrey':dict(c=(.055,.058,.062),Rough=.6,Var=.3,Bump=.5,Dust=.3,Dust_Color=(.25,.24,.23),Wear=.3),
 'canvas':dict(c=(.12,.105,.085),Rough=.9,Var=.3,Bump=.8,Dust=.3),
 'white':dict(c=(.75,.74,.70),Rough=.5,Var=.12,Bump=.3,Brush=.8,Dust=.2,Wear=.3,Wear_Color=(.5,.48,.45)),
 'emuwhite':dict(c=(.60,.61,.61),Rough=.32,Var=.10,Bump=.12,Brush=.4,Dust=.22,Dust_Color=(.36,.34,.31),Wear=.3,Wear_Color=(.42,.41,.4),Coat=.3),
 'emugrey':dict(c=(.12,.13,.145),Rough=.45,Var=.2,Bump=.25,Dust=.35,Wear=.4,Coat=.1),
 'emured':dict(c=(.42,.025,.03),Rough=.36,Var=.12,Bump=.15,Brush=.5,Dust=.2,Wear=.4,Wear_Color=(.55,.2,.17),Coat=.25),
 'emuyellow':dict(c=(.72,.42,.02),Rough=.4,Var=.12,Bump=.2,Brush=.6,Dust=.25,Wear=.4,Coat=.2),
 'darkglass':dict(c=(.018,.022,.027),Rough=.10,Var=.2,Bump=.05,Dust=.15,Wear=0.,Coat=.5),
 'blacksteel':dict(c=(.035,.037,.04),Rough=.5,Var=.25,Bump=.4,Brush=.6,Dust=.3,Wear=.5,Wear_Color=(.2,.19,.18)),
 'iron_sign':dict(c=(.028,.026,.026),Rough=.45,Metal=.4,Var=.3,Bump=.5,Brush=.6,Dust=.3,Dust_Color=SNOW,Dust_Edge=.1,Wear=.7,Wear_Color=(.24,.15,.09)),
 'signcream':dict(c=(.66,.55,.36),Rough=.5,Var=.2,Bump=.4,Brush=1.,Dust=.15,Wear=.6,Wear_Color=(.3,.2,.12)),
 'blueplate':dict(c=(.02,.035,.16),Rough=.4,Var=.12,Bump=.2,Brush=.5,Dust=.2,Wear=.4),
 'stripsleeper':dict(c=[(.055,.038,.027),(.072,.050,.034),(.043,.031,.023)],Rough=.8,Var=.35,Bump=.8,Brush=1.,Dust=.12),
 'plyA':dict(c=[(.40,.27,.155),(.36,.235,.13)],Rough=.75,Var=.22,Bump=.35,Brush=1.2,Dust=.15,Wear=.2),
 'plyB':dict(c=[(.23,.14,.078),(.27,.17,.095)],Rough=.8,Var=.22,Bump=.35,Brush=1.2,Dust=.15,Wear=.2),
 'wood_bench':dict(c=[(.20,.115,.06),(.24,.14,.075)],Rough=.55,Var=.3,Bump=.5,Brush=1.4,Dust=.3,Wear=.6,Wear_Color=(.38,.25,.15)),
 'leather':dict(c=[(.17,.075,.035),(.10,.045,.025),(.24,.125,.06),(.055,.05,.045),(.09,.03,.025),(.05,.07,.06)],Rough=.5,Var=.3,Bump=.6,Dust=.3,Dust_Color=SNOW,Dust_Edge=.1,Wear=.8,Wear_Color=(.36,.22,.12)),
 'leather_ord':dict(c=[(.05,.055,.07),(.16,.05,.045),(.04,.04,.04),(.09,.10,.12)],Rough=.5,Var=.25,Bump=.4,Dust=.3,Wear=.5,Wear_Color=(.25,.23,.21)),
 'greenpaint':dict(c=(.025,.075,.05),Rough=.45,Var=.2,Bump=.3,Brush=.8,Dust=.35,Dust_Color=SNOW,Dust_Edge=.1,Wear=.6,Wear_Color=(.2,.14,.09)),
 'redpaint':dict(c=(.45,.03,.02),Rough=.45,Var=.2,Bump=.3,Brush=.8,Dust=.3,Wear=.6,Wear_Color=(.25,.12,.08)),
 'curtain':dict(c=(.09,.035,.03),Rough=.95,Var=.3,Bump=.5,Dust=.1),
 'roomwall':dict(c=(.060,.052,.050),Rough=.9,Var=.25,Bump=.3,Dust=.1),
 'needles':dict(c=[(.018,.045,.022),(.03,.065,.03),(.014,.035,.02)],Rough=.6,Var=.4,Bump=.2,Dust=.1),
 'bark':dict(c=(.09,.055,.035),Rough=.9,Var=.4,Bump=1.),
 'wax':dict(c=(.75,.66,.50),Rough=.5,Var=.08,Bump=.2),
 'bauble_r':dict(c=(.40,.02,.02),Rough=.16,Metal=.8,Var=.1,Bump=.05,Dust=.1), 'bauble_g':dict(c=(.65,.42,.12),Rough=.2,Metal=1.,Var=.1,Bump=.05,Dust=.1),
 'paper':dict(c=(.66,.58,.43),Rough=.8,Var=.2,Bump=.5,Brush=.3,Dust=.1,Wear=.4,Wear_Color=(.35,.27,.17)),
 'scratch':dict(c=(.20,.105,.052),Rough=.85,Var=.4,Bump=.2),
 'tin':dict(c=(.72,.70,.66),Rough=.24,Metal=1.,Var=.12,Bump=.15,Dust=.05,Wear=.3,Wear_Color=(.85,.82,.78)),
 'slatepaint':dict(c=(.075,.13,.17),Rough=.3,Var=.1,Bump=.1,Coat=.4,Dust=.05),
 'smokeworn':dict(c=(.085,.085,.09),Rough=.42,Metal=.4,Var=.4,Bump=.3,Dust=.3,Wear=1.,Wear_Color=(.42,.41,.39)),
 'beamworn':dict(c=(.50,.055,.040),Rough=.42,Var=.3,Bump=.3,Dust=.25,Wear=1.,Wear_Color=(.62,.30,.24)),
 'glue':dict(c=(.55,.47,.33),Rough=.22,Var=.1,Bump=.2,Dust=.1),
}
for _w in('ord','mag'): S['brickhero_'+_w]=dict(S['brick_'+_w],Scale=2.2,Brush=1.1,Bump=1.,Var=.34)
EMIT={'globe_on':((1,.62,.27),6.),'globe_off':((.90,.95,1.),3.2),'lampbulb':((1,.86,.62),9.),'headlamp':((1,.72,.38),2.6),'fire':((1,.33,.06),16.),'window_warm':((1,.56,.20),1.6),'led':((1,.45,.04),2.),
      'bulb':((1,.52,.16),30.),'flame':((1,.55,.18),45.),'screenblue':((.05,.12,.7),.5),'strip':((.85,.93,1),1.6),'tail':((1,.03,.01),3.),'snowsky':((.16,.30,.62),1.1)}
def mat(name):
    m=bpy.data.materials.get(name)
    if m: return m
    m=bpy.data.materials.new(name); m.use_nodes=True; nt=m.node_tree; nt.nodes.clear(); out=_n(nt,'ShaderNodeOutputMaterial'); ln=nt.links.new
    if name in EMIT:
        c,s=EMIT[name]; e=_n(nt,'ShaderNodeEmission'); e.inputs[0].default_value=(*c,1); e.inputs[1].default_value=s
        if name=='snowsky':                                # dusk: deep blue above, pale towards the snow clouds on the horizon
            ge=_n(nt,'ShaderNodeNewGeometry'); sp=_n(nt,'ShaderNodeSeparateXYZ'); ln(ge.outputs['Position'],sp.inputs[0]); no=_n(nt,'ShaderNodeTexNoise'); no.inputs['Scale'].default_value=.022; no.inputs['Detail'].default_value=4; mp=_n(nt,'ShaderNodeMapping'); mp.inputs['Scale'].default_value=(.5,1,1.8); ln(ge.outputs['Position'],mp.inputs[0]); ln(mp.outputs[0],no.inputs['Vector'])
            h=_math(nt,'ADD',_smooth(nt,sp.outputs[2],125.,15.),_math(nt,'MULTIPLY',_math(nt,'SUBTRACT',no.outputs[0],.5),.7),clamp=True); ln(_mix(nt,h,(.105,.165,.30),(.40,.47,.60)),e.inputs[0]); e.inputs[1].default_value=.95
        if name.startswith('globe'):                       # opal glass: brightest in the middle, darker towards the rim
            lw=_n(nt,'ShaderNodeLayerWeight'); lw.inputs[0].default_value=.5; ln(_math(nt,'MULTIPLY',_math(nt,'SUBTRACT',1.,_math(nt,'MULTIPLY',_math(nt,'POWER',lw.outputs['Facing'],1.6),.86)),s*1.35),e.inputs[1])
        lp=_n(nt,'ShaderNodeLightPath'); tr=_n(nt,'ShaderNodeBsdfTransparent'); mx=_n(nt,'ShaderNodeMixShader'); ln(lp.outputs['Is Shadow Ray'],mx.inputs[0]); ln(e.outputs[0],mx.inputs[1]); ln(tr.outputs[0],mx.inputs[2]); ln(mx.outputs[0],out.inputs[0]); return m
    if name in('glass','glass_ord','glass_mag','cleanglass','roomglass'):
        t=_n(nt,'ShaderNodeBsdfTransparent'); t.inputs[0].default_value=(.86,.90,.91,1) if name!='glass_mag' else (.72,.80,.86,1)
        gl=_n(nt,'ShaderNodeBsdfGlossy'); gl.inputs['Roughness'].default_value=.06; fr=_n(nt,'ShaderNodeFresnel'); fr.inputs[0].default_value=1.45
        tc=_n(nt,'ShaderNodeTexCoord'); no=_n(nt,'ShaderNodeTexNoise'); no.inputs['Scale'].default_value=1.7; no.inputs['Detail'].default_value=6; ln(tc.outputs['Object'],no.inputs['Vector'])
        bp=_n(nt,'ShaderNodeBump'); bp.inputs['Strength'].default_value=.12; bp.inputs['Distance'].default_value=.05; ln(no.outputs[0],bp.inputs['Height']); ln(bp.outputs[0],gl.inputs['Normal']); ln(bp.outputs[0],fr.inputs['Normal'])
        a=_n(nt,'ShaderNodeMixShader'); ln(fr.outputs[0] if name!='roomglass' else _math(nt,'MULTIPLY',fr.outputs[0],.06),a.inputs[0]); ln(t.outputs[0],a.inputs[1]); ln(gl.outputs[0],a.inputs[2])
        d=_n(nt,'ShaderNodeBsdfDiffuse'); d.inputs[0].default_value=(.42,.42,.40,1) if name!='glass_mag' else (.62,.68,.76,1)
        f=_smooth(nt,no.outputs[0],.50,.78); f=_math(nt,'MULTIPLY',f,.16 if name not in('cleanglass','roomglass') else .03); b=_n(nt,'ShaderNodeMixShader'); ln(f,b.inputs[0]); ln(a.outputs[0],b.inputs[1]); ln(d.outputs[0],b.inputs[2])
        ln(b.outputs[0],out.inputs[0]); return m
    if name=='snow':
        b=_n(nt,'ShaderNodeBsdfPrincipled'); b.inputs['Base Color'].default_value=(.80,.84,.89,1); b.inputs['Roughness'].default_value=.62
        b.inputs['Subsurface Weight'].default_value=.0
        tc=_n(nt,'ShaderNodeTexCoord'); n=_n(nt,'ShaderNodeTexNoise'); n.inputs['Scale'].default_value=34; n.inputs['Detail'].default_value=4; ln(tc.outputs['Object'],n.inputs['Vector'])
        bp=_n(nt,'ShaderNodeBump'); bp.inputs['Strength'].default_value=.55; bp.inputs['Distance'].default_value=.02; ln(n.outputs[0],bp.inputs['Height']); ln(bp.outputs[0],b.inputs['Normal']); ln(b.outputs[0],out.inputs[0]); return m
    if name=='tablewood': return _table(m,nt,out)
    key=name if name in S else (name+'_ord' if name+'_ord' in S else None)
    if key is None: raise KeyError('material '+name)
    s=dict(S[key]); g=_n(nt,'ShaderNodeGroup'); g.node_tree=miniature(); c=s.pop('c')
    for k,v in s.items(): g.inputs[k.replace('_',' ')].default_value=(*v,1) if isinstance(v,tuple) else v
    if isinstance(c,list):
        at=_n(nt,'ShaderNodeAttribute'); at.attribute_name='rnd'; r=_n(nt,'ShaderNodeValToRGB'); cr=r.color_ramp; cr.interpolation='CONSTANT' if len(c)<4 else 'LINEAR'
        while len(cr.elements)<len(c): cr.elements.new(.5)
        for i,q in enumerate(c): cr.elements[i].position=i/len(c) if len(c)<4 else i/(len(c)-1); 
        for i,q in enumerate(c): cr.elements[i].color=(*q,1)
        ln(at.outputs['Fac'],r.inputs[0]); ln(r.outputs[0],g.inputs['Color'])
    else: g.inputs['Color'].default_value=(*c,1)
    if name.startswith('mortar') or name.startswith('brick'):
        # large stains: soot high up, damp near the ground
        geo=_n(nt,'ShaderNodeNewGeometry'); n=_n(nt,'ShaderNodeTexNoise'); n.inputs['Scale'].default_value=.35; n.inputs['Detail'].default_value=5; ln(geo.outputs['Position'],n.inputs['Vector'])
        sp=_n(nt,'ShaderNodeSeparateXYZ'); ln(geo.outputs['Position'],sp.inputs[0])
        low=_smooth(nt,sp.outputs[2],1.1,0.); f=_math(nt,'ADD',_math(nt,'MULTIPLY',_smooth(nt,n.outputs[0],.48,.72),.45),_math(nt,'MULTIPLY',low,.35),clamp=True)
        src=g.inputs['Color'].links[0].from_socket if g.inputs['Color'].links else None
        base=src if src else (*c,1); ln(_mix(nt,f,base,(.075,.062,.048) if 'mag' not in name else (.018,.016,.016)),g.inputs['Color'])
    if name in('emuwhite','emuyellow','emured','emugrey'):
        # road dirt: heavy along the sill, streaked down the sides, thin film on the roof
        tc=_n(nt,'ShaderNodeTexCoord'); sp=_n(nt,'ShaderNodeSeparateXYZ'); ln(tc.outputs['Object'],sp.inputs[0]); mp=_n(nt,'ShaderNodeMapping'); mp.inputs['Scale'].default_value=(3.,3.,.45); ln(tc.outputs['Object'],mp.inputs[0]); n=_n(nt,'ShaderNodeTexNoise'); n.inputs['Scale'].default_value=1.; n.inputs['Detail'].default_value=5; ln(mp.outputs[0],n.inputs['Vector'])
        n2=_n(nt,'ShaderNodeTexNoise'); n2.inputs['Scale'].default_value=1.3; n2.inputs['Detail'].default_value=5; ln(tc.outputs['Object'],n2.inputs['Vector'])
        f=_math(nt,'ADD',_math(nt,'MULTIPLY',_smooth(nt,sp.outputs[2],1.25,.45),.60),_math(nt,'ADD',_math(nt,'MULTIPLY',_smooth(nt,n.outputs[0],.50,.74),.30),_math(nt,'MULTIPLY',_smooth(nt,n2.outputs[0],.42,.68),.22)),clamp=True)
        src=g.inputs['Color'].links[0].from_socket if g.inputs['Color'].links else (*c,1); ln(_mix(nt,f,src,(.11,.095,.08)),g.inputs['Color'])
    if name=='paving_ord':
        # walked-in dirt, dried puddles and rubbed glue, larger than the lens blur
        geo=_n(nt,'ShaderNodeNewGeometry'); src=g.inputs['Color'].links[0].from_socket
        for sc_,lo,hi,am,col in((.42,.45,.60,.80,(.026,.027,.029)),(.95,.54,.63,.55,(.22,.215,.20))):
            n=_n(nt,'ShaderNodeTexNoise'); n.inputs['Scale'].default_value=sc_; n.inputs['Detail'].default_value=5; n.inputs['Distortion'].default_value=.6; ln(geo.outputs['Position'],n.inputs['Vector']); src=_mix(nt,_math(nt,'MULTIPLY',_smooth(nt,n.outputs[0],lo,hi),am),src,col)
        ln(src,g.inputs['Color'])
    ln(g.outputs[0],out.inputs[0]); return m
def _table(m,nt,out):
    """planks run along X: rings and pores stretched at least 12:1 along the plank, every plank its own cut and tone"""
    ln=nt.links.new; tc=_n(nt,'ShaderNodeTexCoord'); sp=_n(nt,'ShaderNodeSeparateXYZ'); ln(tc.outputs['Object'],sp.inputs[0]); at=_n(nt,'ShaderNodeAttribute'); at.attribute_name='rnd'; rn=at.outputs['Fac']
    def streak(fx,fy,d,dist,off):
        c=_n(nt,'ShaderNodeCombineXYZ'); ln(_math(nt,'MULTIPLY',sp.outputs[0],fx),c.inputs[0]); ln(_math(nt,'MULTIPLY',sp.outputs[1],fy),c.inputs[1]); ln(_math(nt,'MULTIPLY',rn,off),c.inputs[2]); n=_n(nt,'ShaderNodeTexNoise'); n.inputs['Scale'].default_value=1.; n.inputs['Detail'].default_value=d; n.inputs['Distortion'].default_value=dist; ln(c.outputs[0],n.inputs['Vector']); return n.outputs[0]
    line=_smooth(nt,streak(.012,3.6,2,.0,91.),.36,.64); fine=streak(.030,11.,3,.0,37.); broad=streak(.008,.22,2,.1,17.); pore=_smooth(nt,streak(.10,16.,1,0.,53.),.60,.70)
    v=_math(nt,'ADD',_math(nt,'ADD',_math(nt,'MULTIPLY',line,.46),_math(nt,'MULTIPLY',fine,.40)),_math(nt,'MULTIPLY',broad,.22)); r=_n(nt,'ShaderNodeValToRGB'); e=r.color_ramp.elements; e[0].position=.22; e[0].color=(.085,.035,.014,1); e[1].position=.88; e[1].color=(.36,.18,.080,1); ln(v,r.inputs[0])
    c=_mix(nt,_math(nt,'MULTIPLY',rn,.42),r.outputs[0],(.095,.040,.018)); c=_mix(nt,_math(nt,'MULTIPLY',pore,.45),c,(.028,.012,.006)); fib=line
    g=_n(nt,'ShaderNodeGroup'); g.node_tree=miniature(); ln(c,g.inputs['Color'])
    for k,v_ in dict(Rough=.36,Var=0.,Bump=.12,Brush=0.,Dust=0.,Wear=0.,Coat=.22,Scale=.5).items(): g.inputs[k].default_value=v_
    ln(_math(nt,'SUBTRACT',_math(nt,'MULTIPLY',fib,.7),_math(nt,'MULTIPLY',pore,1.2)),g.inputs['Height']); ln(g.outputs[0],out.inputs[0]); return m
