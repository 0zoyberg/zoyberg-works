"""All shaders. Images come only from src/textures.py and src/clouds.py."""
import bpy, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HAZE = (.46, .60, .80)
HAZE_D = 5600.0
HAZE_E = 1.0                                       # set in build.py to match the horizon


class N:
    """Tiny helper around a node tree."""
    def __init__(self, name):
        self.m = bpy.data.materials.new(name)
        self.m.use_nodes = True
        self.t = self.m.node_tree
        self.t.nodes.clear()
        self.out = self.t.nodes.new('ShaderNodeOutputMaterial')

    def n(self, kind, inp=None, **kw):
        nd = self.t.nodes.new('ShaderNode' + kind)
        for k, v in kw.items():
            setattr(nd, k, v)
        for k, v in (inp or {}).items():
            s = nd.inputs[k]
            if hasattr(v, 'is_output') or hasattr(v, 'links'):
                self.t.links.new(v, s)
            else:
                s.default_value = v
        return nd

    def attr(self, name, out='Fac'):
        return self.n('Attribute', attribute_name=name).outputs[out]

    def math(self, op, a, b=0.0, clamp=False):
        return self.n('Math', {0: a, 1: b}, operation=op, use_clamp=clamp).outputs[0]

    def mix(self, f, a, b, mode='MIX'):
        nd = self.t.nodes.new('ShaderNodeMix')
        nd.data_type, nd.blend_type = 'RGBA', mode
        for i, v in ((0, f), (6, a), (7, b)):
            if hasattr(v, 'links'):
                self.t.links.new(v, nd.inputs[i])
            else:
                nd.inputs[i].default_value = (*v, 1) if isinstance(v, tuple) and len(v) == 3 else v
        return nd.outputs[2]

    def ramp(self, f, stops):
        nd = self.n('ValToRGB', {0: f})
        e = nd.color_ramp.elements
        while len(e) < len(stops):
            e.new(.5)
        for q, (p, c) in zip(e, stops):
            q.position = p
            q.color = (*c, 1) if isinstance(c, tuple) else (c, c, c, 1)
        return nd.outputs[0]

    def noise(self, vec, scale, detail=4, rough=.55, out='Fac'):
        return self.n('TexNoise', {'Vector': vec, 'Scale': scale, 'Detail': detail, 'Roughness': rough}).outputs[out]

    def scaled(self, vec, s):
        return self.n('Mapping', {'Vector': vec, 'Scale': s}).outputs[0]

    def img(self, name, vec, data=False):
        im = bpy.data.images.load(f'{ROOT}/tex/{name}.png', check_existing=True)
        if data:
            im.colorspace_settings.name = 'Non-Color'
        return self.n('TexImage', {'Vector': vec}, image=im, extension='REPEAT').outputs['Color']

    def done(self, col, rough=.5, metal=0.0, bump=None, bstr=.4, bdist=.02, haze=False, spec=.4, extra=None, sat=1.0):
        inp = {'Base Color': col if hasattr(col, 'links') else (*col, 1), 'Roughness': rough, 'Metallic': metal,
               'Specular IOR Level': spec}
        if bump is not None:
            inp['Normal'] = self.n('Bump', {'Height': bump, 'Strength': bstr, 'Distance': bdist}).outputs[0]
        sh = self.n('BsdfPrincipled', inp).outputs[0]
        if extra is not None:
            sh = extra(sh)
        if haze:
            d = self.n('CameraData').outputs['View Distance']
            f = self.math('SUBTRACT', 1.0, self.math('EXPONENT', self.math('DIVIDE', d, -HAZE_D)))
            em = self.n('Emission', {'Color': (*HAZE, 1), 'Strength': HAZE_E}).outputs[0]
            cam = self.n('LightPath').outputs['Is Camera Ray']
            sh = self.n('MixShader', {0: self.math('MULTIPLY', f, cam), 1: sh, 2: em}).outputs[0]
        self.t.links.new(sh, self.out.inputs[0])
        return self.m


def tower_wall(name, tex, haze=False):
    m = N(name)
    uv = m.attr('uvp', 'Vector')
    c = m.img(tex + '_albedo', uv)
    h = m.img(tex + '_height', uv, True)
    r = m.ramp(m.math('MULTIPLY_ADD' if False else 'MULTIPLY', h, 1.0), [(.0, .85), (.5, .62), (.75, .44)])
    if haze:                                       # cathedral: darker, clearly striped grey and white courses
        z = m.n('SeparateXYZ', {0: m.attr('rest', 'Vector')}).outputs[2]
        k = m.math('LESS_THAN', m.math('FRACT', m.math('DIVIDE', z, 1.15)), .27)
        nn = m.noise(m.scaled(m.attr('rest', 'Vector'), (.25, .25, 1.2)), 1.1, 6, .65)
        c = m.mix(1., c, m.ramp(nn, [(.32, (.62, .59, .53)), (.68, (.98, .95, .90))]), 'MULTIPLY')
        c = m.mix(m.math('MULTIPLY', k, .8), c, (.25, .255, .26))
    if tex == 'wall':
        rr = m.img('wall_rand', uv, True)
        r = m.math('ADD', m.math('MULTIPLY', r, .75), m.math('MULTIPLY', rr, .2))
    return m.done(c, r, bump=h, bstr=.55, bdist=.03, haze=haze)


def white_marble(name='marble', haze=False, tint=(1, 1, 1)):
    m = N(name)
    p = m.attr('rest', 'Vector')
    tone = m.attr('tone')
    n1 = m.noise(p, 1.1, 5, .6)
    n2 = m.noise(m.scaled(p, (7, 7, 1.0)), 1.3, 4, .6)
    c = m.ramp(tone, [(0, (.66, .645, .63)), (.35, (.78, .74, .69)), (.65, (.78, .72, .63)), (1, (.72, .62, .49))])
    c = m.mix(m.ramp(n1, [(.42, 0.), (.75, .55)]), c, (.42, .39, .33))
    c = m.mix(m.ramp(n2, [(.50, 0.), (.78, .55)]), c, (.24, .225, .19))
    c = m.mix(1.0, c, tint, 'MULTIPLY')
    return m.done(c, .55, bump=m.noise(p, 22, 4, .7), bstr=.25, bdist=.012, haze=haze)


def column_marble():
    """tone 0 = white, .3 = grey veined, .6 = warm, 1 = worn beige granite."""
    m = N('column')
    p, tone = m.attr('rest', 'Vector'), m.attr('tone')
    c = m.ramp(tone, [(0, (.80, .78, .74)), (.2, (.68, .68, .67)), (.35, (.76, .72, .64)), (.6, (.72, .64, .52)),
                      (.8, (.60, .50, .385)), (1, (.47, .38, .29))])
    v = m.noise(m.scaled(p, (3.2, 3.2, .8)), 1.6, 6, .62)
    c = m.mix(m.ramp(v, [(.40, .0), (.50, .5), (.55, .05), (.75, .5)]), c, (.45, .435, .41))
    grain = m.noise(p, 38, 2, .6)
    c = m.mix(.22, c, m.ramp(grain, [(.35, (.35, .32, .28)), (.65, (.95, .92, .86))]), 'OVERLAY')
    run = m.noise(m.scaled(p, (9, 9, .35)), 1.5, 4, .6)
    c = m.mix(m.ramp(run, [(.52, 0.), (.80, .60)]), c, (.23, .215, .185))
    return m.done(c, m.ramp(v, [(.3, .42), (.7, .64)]), bump=m.noise(p, 26, 4, .7), bstr=.22, bdist=.012)


def plain(name, col, rough=.5, metal=0., var=.15, scale=2., bump=0., haze=False, spec=.4, dirt=None):
    m = N(name)
    p = m.attr('rest', 'Vector')
    n = m.noise(p, scale, 5, .6)
    dk = tuple(c * (1 - var * 1.6) for c in col)
    lt = tuple(min(1, c * (1 + var)) for c in col)
    c = m.ramp(n, [(.3, dk), (.7, lt)])
    if dirt:
        k = m.noise(m.scaled(p, (1.5, 1.5, .5)), scale * 2.3, 6, .65)
        c = m.mix(m.ramp(k, [(.52, 0.), (.72, dirt[0])]), c, dirt[1])
    return m.done(c, rough, metal, bump=n if bump else None, bstr=bump, bdist=.02, haze=haze, spec=spec)


def lead():
    m = N('c_lead')
    p = m.attr('rest', 'Vector')
    n = m.noise(p, .5, 6, .6)
    st = m.noise(m.scaled(p, (2.2, .12, .25)), 1.3, 6, .65)         # streaks down the slope
    c = m.ramp(n, [(.3, (.115, .115, .118)), (.7, (.19, .185, .18))])
    c = m.mix(m.ramp(st, [(.50, 0.), (.70, .7)]), c, (.12, .080, .052))
    c = m.mix(m.ramp(st, [(.30, .6), (.42, 0.)]), c, (.30, .30, .295))
    return m.done(c, .58, haze=True)


def crane_paint():
    m = N('crane_yellow')
    p = m.attr('rest', 'Vector')
    z = m.n('SeparateXYZ', {0: p}).outputs[2]
    n = m.noise(p, 1.1, 6, .65)
    fine = m.noise(m.scaled(p, (4, 4, .7)), 2.2, 6, .7)
    c = m.ramp(n, [(.3, (.70, .335, .002)), (.7, (.84, .425, .004))])
    c = m.mix(m.ramp(fine, [(.55, 0.), (.78, .55)]), c, (.20, .105, .035))             # grime runs
    low = m.n('MapRange', {'Value': z, 1: .7, 2: 2.6, 3: .75, 4: 0.}).outputs[0]
    c = m.mix(m.math('MULTIPLY', low, m.ramp(n, [(.3, .4), (.6, 1.)])), c, (.21, .15, .09))  # road dust below
    return m.done(c, m.ramp(fine, [(.4, .30), (.75, .62)]), spec=.5, bump=fine, bstr=.06)


def lawn_colour(m):
    """Shared by the soil far away and the real blades near the camera, so they match."""
    p = m.n('NewGeometry').outputs['Position']
    big = m.noise(p, .045, 4, .6)
    mid = m.noise(p, .55, 5, .65)
    c = m.ramp(big, [(.3, (.060, .112, .036)), (.7, (.088, .150, .050))])
    c = m.mix(m.ramp(mid, [(.45, 0.), (.75, .5)]), c, (.135, .165, .072))
    dry = m.noise(p, .16, 6, .7)
    c = m.mix(m.ramp(dry, [(.52, 0.), (.70, .55)]), c, (.150, .150, .062))                 # drier, worn patches
    # mowing stripes, about 2 m wide, slanting across the picture
    r = m.n('VectorRotate', {'Vector': p, 'Angle': 1.12}, rotation_type='Z_AXIS').outputs[0]
    x = m.n('SeparateXYZ', {0: r}).outputs[0]
    s = m.math('SINE', m.math('MULTIPLY', x, 3.14159 / 3.2))
    s = m.math('ADD', m.math('MULTIPLY', s, 3.0), .5, True)
    return m.mix(s, m.mix(1., c, (.86, .88, .86), 'MULTIPLY'), m.mix(1., c, (1.13, 1.11, 1.10), 'MULTIPLY')), p


def lawn():
    m = N('lawn')
    c, p = lawn_colour(m)
    d = m.n('CameraData').outputs['View Distance']
    f1 = m.noise(p, 9, 6, .75)
    c = m.mix(.85, c, m.ramp(f1, [(.3, (.45, .45, .45)), (.7, (1.35, 1.35, 1.3))]), 'MULTIPLY')
    return m.done(c, .85, bump=m.noise(p, 30, 4, .8), bstr=.9, bdist=.05, haze=True, spec=.15)


def blades():
    m = N('blades')
    c, p = lawn_colour(m)
    t = m.attr('tone')
    c = m.mix(1., c, m.ramp(t, [(0, (.75, .8, .7)), (.8, (1.35, 1.3, 1.1)), (.95, (1.6, 1.35, .9)), (1, (2.6, 2.0, 1.2))]), 'MULTIPLY')

    def extra(sh):
        tr = m.n('BsdfTranslucent', {'Color': m.mix(1., c, (1.5, 1.7, .7), 'MULTIPLY')}).outputs[0]
        return m.n('MixShader', {0: .35, 1: sh, 2: tr}).outputs[0]
    return m.done(c, .5, spec=.3, extra=extra)


def foliage(name, a, b):
    m = N(name)
    t = m.attr('tone')
    c = m.ramp(t, [(0, a), (1, b)])

    def extra(sh):
        tr = m.n('BsdfTranslucent', {'Color': m.mix(1., c, (1.3, 1.5, .6), 'MULTIPLY')}).outputs[0]
        return m.n('MixShader', {0: .25, 1: sh, 2: tr}).outputs[0]
    return m.done(c, .6, spec=.25, extra=extra, haze=True)


def flag_mat():
    m = N('flag')
    uv = m.attr('uvp', 'Vector')
    x, y, _ = [m.n('SeparateXYZ', {0: uv}).outputs[i] for i in range(3)]
    ax = m.math('ABSOLUTE', m.math('SUBTRACT', x, .5)); ay = m.math('ABSOLUTE', m.math('SUBTRACT', y, .5))
    w = lambda q: m.math('ADD', .012, m.math('MULTIPLY', q, .30))
    a = m.math('MULTIPLY', m.math('LESS_THAN', ay, w(ax)), m.math('LESS_THAN', ax, .27))
    b = m.math('MULTIPLY', m.math('LESS_THAN', ax, w(ay)), m.math('LESS_THAN', ay, .36))
    c = m.mix(m.math('MAXIMUM', a, b), (.50, .018, .022), (.80, .78, .74))

    def extra(sh):
        tr = m.n('BsdfTranslucent', {'Color': c}).outputs[0]
        return m.n('MixShader', {0: .35, 1: sh, 2: tr}).outputs[0]
    return m.done(c, .7, extra=extra)


def bronze():
    m = N('bronze')
    p = m.attr('rest', 'Vector')
    n = m.noise(m.scaled(p, (3, 3, 1)), 1.6, 6, .65)
    c = m.ramp(n, [(.35, (.10, .078, .045)), (.55, (.11, .13, .095)), (.75, (.16, .24, .19))])
    return m.done(c, m.ramp(n, [(.3, .38), (.7, .7)]), .75, bump=n, bstr=.15)


def hill(name, col):
    m = N(name)
    p = m.attr('rest', 'Vector')
    n = m.noise(p, .012, 8, .7)
    return m.done(m.ramp(n, [(.35, tuple(c * .6 for c in col)), (.65, tuple(c * 1.35 for c in col))]), .95, haze=True, spec=0.)


def make_all():
    M = {}
    M['wall'] = tower_wall('wall', 'wall')
    M['arcade'] = tower_wall('arcade', 'arcade')
    M['column'] = column_marble()
    M['marble'] = white_marble()
    M['vault'] = white_marble('vault', False, (.52, .47, .40))
    M['grey'] = plain('grey', (.36, .37, .385), .5, var=.18, scale=3, bump=.1, dirt=(.5, (.2, .19, .17)))
    M['iron'] = plain('iron', (.045, .05, .05), .5, .6, .3, 8, .1)
    M['dark'] = plain('dark', (.012, .011, .010), .9)
    M['steel'] = plain('steel', (.27, .265, .26), .50, .75, .3, 3, .08, dirt=(.75, (.10, .065, .045)))
    M['rubber'] = plain('rubber', (.018, .018, .018), .75, var=.3, scale=6)
    M['wood'] = plain('wood', (.12, .075, .045), .7, var=.35, scale=6, bump=.2)
    M['bronze'] = bronze()
    M['flag'] = flag_mat()
    # set
    M['c_wall'] = tower_wall('c_wall', 'wall', True)
    M['c_marble'] = white_marble('c_marble', True, (.80, .78, .74))
    M['c_grey'] = plain('c_grey', (.27, .28, .29), .7, haze=True)
    M['c_dark'] = plain('c_dark', (.02, .022, .025), .5, haze=True)
    M['c_lead'] = plain('c_lead', (.21, .20, .185), .62, .0, .28, .8, .1, True, dirt=(.6, (.19, .15, .12)))
    M['pave'] = plain('pave', (.40, .375, .335), .8, var=.22, scale=1.7, bump=.2, dirt=(.4, (.22, .20, .17)))
    M['coping'] = plain('coping', (.48, .39, .30), .75, var=.2, scale=2.5, bump=.2)
    M['t_floor'] = plain('t_floor', (.62, .60, .56), .6, var=.15, scale=2)
    M['t_wall'] = tower_wall('t_wall', 'wall')
    M['lawn'], M['blades'] = lawn(), blades()
    M['cypress'] = foliage('cypress', (.010, .022, .008), (.035, .062, .018))
    M['tree'] = foliage('tree', (.018, .036, .010), (.070, .105, .028))
    M['hedge'] = foliage('hedge', (.012, .030, .008), (.045, .085, .020))
    M['bark'] = plain('bark', (.10, .075, .055), .9, var=.4, scale=5, haze=True)
    for k, c in {'plaster_y': (.58, .43, .22), 'plaster_o': (.48, .20, .09), 'plaster_w': (.62, .56, .46), 'brick': (.30, .165, .11)}.items():
        M[k] = plain(k, c, .9, var=.16, scale=.9, haze=True, dirt=(.35, tuple(x * .55 for x in c)))
    M['tiles'] = plain('tiles', (.36, .155, .085), .85, var=.38, scale=2.2, haze=True)
    M['win'] = plain('win', (.02, .024, .028), .2, haze=True)
    M['shutter'] = plain('shutter', (.055, .075, .05), .7, haze=True)
    M['trim'] = plain('trim', (.50, .46, .40), .8, haze=True)
    for i, c in enumerate([(.045, .075, .030), (.050, .080, .036), (.055, .080, .045)]):
        M[f'hill{i}'] = hill(f'hill{i}', c)
    # crane
    M['crane_yellow'] = crane_paint()
    M['tyre'] = plain('tyre', (.022, .021, .020), .85, var=.35, scale=5)
    M['glass'] = plain('glass', (.02, .03, .035), .06, spec=.8)
    M['dark_metal'] = plain('dark_metal', (.035, .036, .040), .45, .5, .3, 4, .05)
    M['red'] = plain('red', (.55, .03, .02), .45)
    M['white_paint'] = plain('white_paint', (.75, .75, .73), .45)
    M['cable'] = plain('cable', (.10, .10, .105), .45, .7, .2, 20)
    M['skin'] = plain('skin', (.50, .30, .21), .6, var=.05)
    M['shoes'] = plain('shoes', (.05, .045, .04), .7)
    return M
