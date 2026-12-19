# kmat.py — materials: bead skin with inner mutation glow, suckers, eyes, cornea, lids. Called from kassemble.py
import bpy, math
from kspec import *

class G:
    """tiny node-graph helper"""
    def __init__(self, tree): self.t = tree; tree.nodes.clear()
    def node(self, typ, **kw):
        n = self.t.nodes.new(typ)
        for k, v in kw.items(): setattr(n, k, v)
        return n
    def put(self, sock, x):
        if hasattr(x, "is_linked") or hasattr(x, "links"): self.t.links.new(x, sock)
        else: sock.default_value = x
    def math(self, op, a, b=None, c=None, clamp=False):
        n = self.node("ShaderNodeMath", operation=op, use_clamp=clamp)
        for i, x in enumerate((a, b, c)):
            if x is not None: self.put(n.inputs[i], x)
        return n.outputs[0]
    def ss(self, x, e0, e1, lo=0.0, hi=1.0, mode='SMOOTHSTEP'):
        n = self.node("ShaderNodeMapRange", interpolation_type=mode)
        for i, v in enumerate((x, e0, e1, lo, hi)): self.put(n.inputs[i], v)
        return n.outputs[0]
    def mix(self, f, a, b, blend='MIX'):
        n = self.node("ShaderNodeMix", data_type='RGBA', blend_type=blend)
        self.put(n.inputs[0], f); self.put(n.inputs[6], a); self.put(n.inputs[7], b); return n.outputs[2]
    def attr(self, name):
        return self.node("ShaderNodeAttribute", attribute_name=name)
    def ramp(self, f, stops, interp='LINEAR'):
        n = self.node("ShaderNodeValToRGB"); cr = n.color_ramp; cr.interpolation = interp
        while len(cr.elements) < len(stops): cr.elements.new(0.5)
        for e, (p, c) in zip(cr.elements, stops): e.position = p; e.color = (*c, 1) if len(c) == 3 else c
        self.put(n.inputs[0], f); return n.outputs[0]
    def noise(self, vec, scale, detail=2.0, w=None, rough=0.5):
        n = self.node("ShaderNodeTexNoise", noise_dimensions='4D' if w is not None else '3D')
        self.put(n.inputs["Vector"], vec); n.inputs["Scale"].default_value = scale; n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        if w is not None: self.put(n.inputs["W"], w)
        return n.outputs[0], n.outputs[1]
    def vmath(self, op, a, b=None, scale=None):
        n = self.node("ShaderNodeVectorMath", operation=op); self.put(n.inputs[0], a)
        if b is not None: self.put(n.inputs[1], b)
        if scale is not None: self.put(n.inputs["Scale"], scale)
        return n.outputs[0]
    def ctrl(self, prop, expr="v"):
        """Value node driven by a custom property of the CTRL empty (or by the frame)."""
        n = self.node("ShaderNodeValue"); n.name = "drv_" + prop; n.label = prop
        fc = self.t.driver_add('nodes["%s"].outputs[0].default_value' % n.name); d = fc.driver; d.type = 'SCRIPTED'
        if prop != "time":
            v = d.variables.new(); v.name = "v"; v.type = 'SINGLE_PROP'; v.targets[0].id = bpy.data.objects["CTRL"]; v.targets[0].data_path = '["%s"]' % prop
        d.expression = expr
        return n.outputs[0]

def new_mat(name):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name); m.use_nodes = True
    g = G(m.node_tree); out = g.node("ShaderNodeOutputMaterial"); return m, g, out

def pulse(g, wave, rnd=None):
    """heartbeat (1.2 s) travelling mantle -> tips, times the ignition front"""
    t = g.ctrl("time", "frame/24")
    ph = g.math('FRACT', g.math('SUBTRACT', g.math('DIVIDE', t, 1.2), g.math('MULTIPLY', wave, 1.35)))
    b1 = g.math('EXPONENT', g.math('MULTIPLY', g.math('POWER', g.math('DIVIDE', g.math('SUBTRACT', ph, 0.13), 0.075), 2.0), -1.0))
    b2 = g.math('EXPONENT', g.math('MULTIPLY', g.math('POWER', g.math('DIVIDE', g.math('SUBTRACT', ph, 0.40), 0.10), 2.0), -1.0))
    p = g.math('ADD', g.math('ADD', g.math('MULTIPLY', b2, 0.55), b1), 0.38)
    e0 = g.math('MULTIPLY', wave, 0.85)
    if rnd is not None: e0 = g.math('ADD', e0, g.math('MULTIPLY', rnd, 0.22))
    ign = g.ss(g.ctrl("ignite"), e0, g.math('ADD', e0, 0.10))
    return g.math('MULTIPLY', g.math('MULTIPLY', p, ign), g.ctrl("glow")), t

GLOW_STOPS = [(0.00, (0.30, 0.03, 1.00)), (0.30, (1.00, 0.03, 0.40)), (0.44, (1.00, 0.30, 0.02)), (0.64, (1.00, 0.42, 0.03)),
              (0.80, (0.00, 0.85, 0.80)), (1.00, (0.00, 0.55, 1.00))]

def skin_material():
    m, g, out = new_mat("kr_skin")
    col = g.attr("bead_col").outputs["Color"]; bh = g.attr("bead_h").outputs["Fac"]; rnd = g.attr("bead_rnd").outputs["Fac"]
    wave = g.attr("k_wave").outputs["Fac"]; thin = g.attr("k_thin").outputs["Fac"]; fade = g.attr("k_fade").outputs["Fac"]
    rest = g.attr("rest").outputs["Vector"]
    pl, t = pulse(g, wave, rnd)
    # base colour: bead tint, dark saturated gaps, smooth iridescent lid folds near the eyes
    lidn, _ = g.noise(rest, 9.0, 3.0)
    lidc = g.ramp(lidn, [(0.30, (0.05, 0.02, 0.22)), (0.50, (0.30, 0.03, 0.30)), (0.70, (0.03, 0.10, 0.45))])
    top = g.ss(bh, 0.0, 0.45)
    base = g.mix(top, g.mix(0.80, col, (0.02, 0.0, 0.03, 1)), col)
    base = g.mix(fade, lidc, g.mix(0.25, base, (0, 0, 0, 1)))
    # inner emissive layer: reticulated veins + bead gaps + drifting patches
    wn, wc = g.noise(rest, 3.5, 2.0)
    _, wc2 = g.noise(rest, 15.0, 2.0)
    warped = g.vmath('ADD', g.vmath('ADD', rest, g.vmath('SCALE', wc, scale=0.24)), g.vmath('SCALE', wc2, scale=0.035))
    v1n = g.node("ShaderNodeTexVoronoi", feature='DISTANCE_TO_EDGE'); g.put(v1n.inputs["Vector"], warped); v1n.inputs["Scale"].default_value = 10.0
    v2n = g.node("ShaderNodeTexVoronoi", feature='DISTANCE_TO_EDGE'); g.put(v2n.inputs["Vector"], warped); v2n.inputs["Scale"].default_value = 31.0
    bn, _ = g.noise(rest, 5.5, 2.0); brk = g.ss(bn, 0.40, 0.62)                                      # veins fade in and out -> branching, not a net
    v1 = g.math('MULTIPLY', g.math('POWER', g.ss(v1n.outputs["Distance"], 0.0, 0.085, 1.0, 0.0), 1.6), brk)
    v2 = g.math('MULTIPLY', g.ss(v2n.outputs["Distance"], 0.0, 0.05, 1.0, 0.0), g.ss(bn, 0.50, 0.70))
    crev = g.math('MULTIPLY', g.ss(bh, 0.03, 0.42, 1.0, 0.0), g.ss(fade, 0.0, 0.3))
    pn, _ = g.noise(rest, 2.1, 2.0, w=g.math('MULTIPLY', t, 0.10)); patch = g.ss(pn, 0.42, 0.68)
    through = g.math('ADD', 0.30, g.math('MULTIPLY', g.math('SUBTRACT', 1.0, top), 0.70))            # beads dim the light below them
    veins = g.math('MULTIPLY', g.math('ADD', g.math('MULTIPLY', v1, 0.85), g.math('MULTIPLY', v2, 0.30)), through)
    veins = g.math('MULTIPLY', veins, g.math('ADD', 0.30, g.math('MULTIPLY', fade, 0.70)))
    mask = g.math('ADD', g.math('MULTIPLY', crev, 0.75), veins)
    mask = g.math('MULTIPLY', mask, g.math('ADD', 0.10, g.math('MULTIPLY', patch, 1.0)))
    lw = g.node("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.30
    rim = g.math('POWER', lw.outputs["Facing"], 1.6)
    boost = g.math('ADD', g.math('ADD', 0.55, g.math('MULTIPLY', thin, 1.6)), g.math('MULTIPLY', rim, 1.4))
    boost = g.math('MULTIPLY', boost, g.math('SUBTRACT', 1.0, g.math('MULTIPLY', g.attr("k_vent").outputs["Fac"], 0.78)))   # underside and web glow much less
    cn, _ = g.noise(rest, 1.6, 1.5, w=g.math('MULTIPLY', t, 0.06))
    gcol = g.ramp(g.ss(cn, 0.25, 0.75, mode='LINEAR'), GLOW_STOPS)
    estr = g.math('MULTIPLY', g.math('MULTIPLY', g.math('MULTIPLY', mask, boost), pl), 5.6)
    # thin translucent parts leak a soft body glow as well
    leak = g.math('MULTIPLY', g.math('MULTIPLY', g.math('ADD', g.math('MULTIPLY', thin, 0.5), g.math('MULTIPLY', rim, 0.25)), pl), 0.18)
    estr = g.math('ADD', estr, leak)
    # wet micro surface
    _, mc = g.noise(rest, 260.0, 2.0)
    bump = g.node("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.06; bump.inputs["Distance"].default_value = 0.002
    g.put(bump.inputs["Height"], g.noise(rest, 420.0, 2.0)[0])
    p = g.node("ShaderNodeBsdfPrincipled")
    g.put(p.inputs["Base Color"], base)
    g.put(p.inputs["Roughness"], g.ss(top, 0.0, 1.0, 0.36, 0.13))
    p.inputs["Subsurface Weight"].default_value = 0.25; p.inputs["Subsurface Radius"].default_value = (1.0, 0.36, 0.18)
    p.inputs["Subsurface Scale"].default_value = 0.045
    p.inputs["Coat Weight"].default_value = 0.7; p.inputs["Coat Roughness"].default_value = 0.06; p.inputs["Coat IOR"].default_value = 1.45
    g.put(p.inputs["Thin Film Thickness"], g.math('ADD', 330.0, g.math('MULTIPLY', rnd, 330.0))); p.inputs["Thin Film IOR"].default_value = 1.33
    p.inputs["Specular IOR Level"].default_value = 0.7
    g.put(p.inputs["Normal"], bump.outputs[0])
    g.put(p.inputs["Emission Color"], gcol); g.put(p.inputs["Emission Strength"], estr)
    g.put(out.inputs["Surface"], p.outputs[0])
    return m

def lid_material():
    """eyelids: small wet beads like the skin around them, dark glowing crevices"""
    m, g, out = new_mat("kr_lid")
    tc = g.node("ShaderNodeTexCoord"); co = tc.outputs["Object"]
    v = g.node("ShaderNodeTexVoronoi", feature='F1'); g.put(v.inputs["Vector"], co); v.inputs["Scale"].default_value = 125.0
    ve = g.node("ShaderNodeTexVoronoi", feature='DISTANCE_TO_EDGE'); g.put(ve.inputs["Vector"], co); ve.inputs["Scale"].default_value = 125.0
    sx = g.node("ShaderNodeSeparateXYZ"); g.put(sx.inputs[0], v.outputs["Color"])
    c = g.ramp(sx.outputs[0], [(0.0, (0.46, 0.13, 0.015)), (0.36, (0.74, 0.27, 0.03)), (0.70, (0.50, 0.16, 0.02)), (0.84, (0.05, 0.05, 0.32)), (0.94, (0.02, 0.20, 0.40))], 'CONSTANT')   # same palette as the skin around the eye
    dome = g.ss(ve.outputs["Distance"], 0.02, 0.30)                                # 0 in the crevices between beads, 1 on the bead
    c = g.mix(dome, (0.015, 0.004, 0.02, 1), g.mix(0.60, c, (0, 0, 0, 1)))
    bump = g.node("ShaderNodeBump"); bump.inputs["Strength"].default_value = 1.0; bump.inputs["Distance"].default_value = 0.006; g.put(bump.inputs["Height"], dome)
    p = g.node("ShaderNodeBsdfPrincipled"); g.put(p.inputs["Base Color"], c); p.inputs["Roughness"].default_value = 0.20
    p.inputs["Subsurface Weight"].default_value = 0.0
    p.inputs["Coat Weight"].default_value = 0.7; p.inputs["Coat Roughness"].default_value = 0.08
    g.put(p.inputs["Thin Film Thickness"], g.math('ADD', 330.0, g.math('MULTIPLY', sx.outputs[1], 330.0))); p.inputs["Thin Film IOR"].default_value = 1.33
    n, _ = g.noise(co, 14.0, 2.0)
    p.inputs["Emission Color"].default_value = (1.0, 0.30, 0.10, 1)
    g.put(p.inputs["Emission Strength"], g.math('MULTIPLY', g.math('MULTIPLY', g.math('POWER', g.math('SUBTRACT', 1.0, dome), 2.0), g.ss(n, 0.35, 0.7)), g.math('MULTIPLY', g.ctrl("glow"), g.math('MULTIPLY', g.ss(g.ctrl("ignite"), 0.30, 0.55), 0.0))))
    g.put(p.inputs["Normal"], bump.outputs[0]); g.put(out.inputs["Surface"], p.outputs[0]); return m

def sucker_material():
    m, g, out = new_mat("kr_sucker")
    rho = g.attr("sk_rho").outputs["Fac"]; ins = g.attr("sk_in").outputs["Fac"]; rnd = g.attr("sk_rnd").outputs["Fac"]
    wave = g.attr("k_wave").outputs["Fac"]; ang = g.attr("sk_ang").outputs["Fac"]
    pl, t = pulse(g, wave, rnd)
    cx = g.node("ShaderNodeCombineXYZ")
    g.put(cx.inputs[0], g.math('COSINE', ang)); g.put(cx.inputs[1], g.math('SINE', ang)); g.put(cx.inputs[2], g.math('MULTIPLY', rnd, 37.0))
    fib, _ = g.noise(cx.outputs[0], 7.0, 3.0, rough=0.7)
    cup = g.ramp(rho, [(0.00, (0.0, 0.0, 0.0)), (0.15, (0.01, 0.0, 0.0)), (0.24, (0.60, 0.03, 0.0)), (0.48, (1.0, 0.17, 0.0)),
                       (0.72, (1.0, 0.30, 0.02)), (0.84, (1.0, 0.45, 0.20))])
    wall = g.ramp(rho, [(0.72, (0.30, 0.03, 0.28)), (0.80, (0.55, 0.08, 0.35)), (0.93, (0.92, 0.50, 0.42)), (1.00, (0.97, 0.72, 0.62))])
    base = g.mix(ins, g.mix(0.35, wall, (0, 0, 0, 1)), g.mix(0.6, cup, (0.20, 0.03, 0.01, 1)))
    ecup = g.math('MULTIPLY', g.math('MULTIPLY', ins, g.math('ADD', 0.30, g.math('MULTIPLY', fib, 1.0))), 3.2)
    ewall = g.math('MULTIPLY', g.math('SUBTRACT', 1.0, ins), g.ss(rho, 0.72, 1.0, 0.05, 0.45))                                       # rim lit from inside
    estr = g.math('MULTIPLY', g.math('ADD', ecup, ewall), pl)
    ecol = g.mix(ins, (1.0, 0.25, 0.10, 1), cup)
    p = g.node("ShaderNodeBsdfPrincipled"); g.put(p.inputs["Base Color"], base); p.inputs["Roughness"].default_value = 0.14
    p.inputs["Subsurface Weight"].default_value = 0.9; p.inputs["Subsurface Radius"].default_value = (1.0, 0.35, 0.25); p.inputs["Subsurface Scale"].default_value = 0.03
    p.inputs["Coat Weight"].default_value = 1.0; p.inputs["Coat Roughness"].default_value = 0.03
    p.inputs["Thin Film Thickness"].default_value = 420.0; p.inputs["Thin Film IOR"].default_value = 1.33
    g.put(p.inputs["Emission Color"], ecol); g.put(p.inputs["Emission Strength"], estr)
    g.put(out.inputs["Surface"], p.outputs[0]); return m

def eye_material():
    m, g, out = new_mat("kr_eye")
    co = g.attr("eyeco").outputs["Vector"]; sx = g.node("ShaderNodeSeparateXYZ"); g.put(sx.inputs[0], co)
    x, y = sx.outputs[0], sx.outputs[1]
    rho = g.math('SQRT', g.math('ADD', g.math('POWER', x, 2.0), g.math('POWER', y, 2.0)))
    pup = g.ctrl("pupil")
    hy = g.math('ADD', 0.035, g.math('MULTIPLY', pup, 0.26))
    slit = g.math('ADD', g.math('POWER', g.math('DIVIDE', x, 0.62), 2.0), g.math('POWER', g.math('DIVIDE', y, hy), 2.0))
    pm = g.ss(slit, 0.80, 1.12)                                                                        # 0 in the pupil
    cx = g.node("ShaderNodeCombineXYZ")
    g.put(cx.inputs[0], g.math('DIVIDE', x, g.math('MAXIMUM', rho, 0.01))); g.put(cx.inputs[1], g.math('DIVIDE', y, g.math('MAXIMUM', rho, 0.01)))
    g.put(cx.inputs[2], g.math('MULTIPLY', rho, 0.35))
    f1, _ = g.noise(cx.outputs[0], 9.0, 4.0, rough=0.75); f2, _ = g.noise(cx.outputs[0], 26.0, 3.0, rough=0.7)
    fib = g.math('ADD', g.math('MULTIPLY', g.ss(f1, 0.35, 0.70), 0.75), g.math('MULTIPLY', g.ss(f2, 0.40, 0.72), 0.45))
    heat = g.math('SUBTRACT', 1.0, g.ss(slit, 0.9, 3.2))                                                # hot core hugging the slit
    irc = g.ramp(g.math('ADD', g.math('MULTIPLY', fib, 0.55), g.math('MULTIPLY', heat, 0.6), clamp=True),
                 [(0.00, (0.25, 0.01, 0.0)), (0.30, (0.85, 0.10, 0.0)), (0.60, (1.0, 0.36, 0.02)), (0.85, (1.0, 0.70, 0.18)), (1.00, (1.0, 0.95, 0.65))])
    limb = g.ss(rho, 0.84, 0.95, 1.0, 0.0)                                                             # dark limbal ring
    iris = g.math('MULTIPLY', pm, limb)
    base = g.mix(iris, (0.0, 0.0, 0.0, 1), irc)
    estr = g.math('MULTIPLY', g.math('MULTIPLY', iris, g.math('ADD', g.math('ADD', 0.5, g.math('MULTIPLY', fib, 2.6)), g.math('MULTIPLY', heat, 1.8))), g.ctrl("eyeglow"))
    p = g.node("ShaderNodeBsdfPrincipled"); g.put(p.inputs["Base Color"], base); p.inputs["Roughness"].default_value = 0.35
    g.put(p.inputs["Specular IOR Level"], g.math('MULTIPLY', iris, 0.5))                                 # the pupil is a hole: no reflection at all
    g.put(p.inputs["Emission Color"], irc); g.put(p.inputs["Emission Strength"], estr)
    g.put(out.inputs["Surface"], p.outputs[0]); return m

def cornea_material():
    m, g, out = new_mat("kr_cornea")
    tr = g.node("ShaderNodeBsdfTransparent"); gl = g.node("ShaderNodeBsdfGlossy"); gl.inputs["Roughness"].default_value = 0.02
    fr = g.node("ShaderNodeFresnel"); fr.inputs["IOR"].default_value = 1.45
    tc = g.node("ShaderNodeTexCoord"); sx = g.node("ShaderNodeSeparateXYZ"); g.put(sx.inputs[0], tc.outputs["Object"])
    x = g.math('DIVIDE', sx.outputs[0], EYE_R); y = g.math('DIVIDE', sx.outputs[1], EYE_R)
    hy = g.math('MULTIPLY', g.math('ADD', 0.035, g.math('MULTIPLY', g.ctrl("pupil"), 0.26)), 1.25)
    slit = g.math('ADD', g.math('POWER', g.math('DIVIDE', x, 0.62 * 1.12), 2.0), g.math('POWER', g.math('DIVIDE', y, hy), 2.0))
    nopup = g.ss(slit, 0.95, 1.5)                                                                      # 0 over the pupil: a pure black hole
    mx = g.node("ShaderNodeMixShader"); g.put(mx.inputs[0], g.math('MULTIPLY', g.math('ADD', g.math('MULTIPLY', fr.outputs[0], 1.0), 0.012, clamp=True), nopup))
    g.put(mx.inputs[1], tr.outputs[0]); g.put(mx.inputs[2], gl.outputs[0]); g.put(out.inputs["Surface"], mx.outputs[0])
    m.surface_render_method = 'BLENDED'; m.use_transparent_shadow = True
    return m

def mucus_material():
    """slime: clear, very glossy, faintly lit by the glow"""
    m, g, out = new_mat("kr_mucus")
    tr = g.node("ShaderNodeBsdfTransparent"); gl = g.node("ShaderNodeBsdfGlossy"); gl.inputs["Roughness"].default_value = 0.03; gl.inputs["Color"].default_value = (1.0, 0.93, 0.85, 1)
    fr = g.node("ShaderNodeFresnel"); fr.inputs["IOR"].default_value = 1.40
    mx = g.node("ShaderNodeMixShader"); g.put(mx.inputs[0], g.math('ADD', fr.outputs[0], 0.16, clamp=True)); g.put(mx.inputs[1], tr.outputs[0]); g.put(mx.inputs[2], gl.outputs[0])
    em = g.node("ShaderNodeEmission"); em.inputs["Color"].default_value = (1.0, 0.45, 0.12, 1); g.put(em.inputs["Strength"], g.math('MULTIPLY', g.ctrl("glow"), 0.22))
    ad = g.node("ShaderNodeAddShader"); g.put(ad.inputs[0], mx.outputs[0]); g.put(ad.inputs[1], em.outputs[0]); g.put(out.inputs["Surface"], ad.outputs[0])
    m.surface_render_method = 'BLENDED'; m.use_transparent_shadow = True
    return m

def bones_material():
    m, g, out = new_mat("kr_bones"); e = g.node("ShaderNodeEmission")
    e.inputs[0].default_value = (0.1, 0.9, 1.0, 1); e.inputs[1].default_value = 2.5; g.put(out.inputs["Surface"], e.outputs[0]); return m

def build_materials():
    if "CTRL" not in bpy.data.objects:
        c = bpy.data.objects.new("CTRL", None); bpy.context.scene.collection.objects.link(c)
        for k, v in (("glow", 1.0), ("ignite", 2.0), ("pupil", 0.5), ("eyeglow", 1.0)): c[k] = v
    mats = dict(skin=skin_material(), lid=lid_material(), suck=sucker_material(), eye=eye_material(), cornea=cornea_material(), bones=bones_material())
    def setm(o, m): o.data.materials.clear(); o.data.materials.append(m)
    setm(bpy.data.objects["skin"], mats["skin"]); setm(bpy.data.objects["suckers"], mats["suck"])
    if "bones_viz" in bpy.data.objects: setm(bpy.data.objects["bones_viz"], mats["bones"])
    if "mucus" in bpy.data.objects: setm(bpy.data.objects["mucus"], mucus_material())
    for tag in ("R", "L"):
        setm(bpy.data.objects["eye_" + tag], mats["eye"]); setm(bpy.data.objects["cornea_" + tag], mats["cornea"])
        setm(bpy.data.objects["lid_up_" + tag], mats["lid"]); setm(bpy.data.objects["lid_lo_" + tag], mats["lid"])
    return mats
