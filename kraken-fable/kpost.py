# kpost.py — post in the compositor: bloom, light vignette, subtle chromatic aberration, film grain
import bpy

def build_post(scn, bloom=0.55, vignette=0.42, dispersion=0.012, grain=0.016, keep_black=False):
    ng = bpy.data.node_groups.get("kr_post") or bpy.data.node_groups.new("kr_post", "CompositorNodeTree")
    ng.nodes.clear(); ng.interface.clear()
    ng.interface.new_socket(name="Image", in_out='OUTPUT', socket_type='NodeSocketColor')
    N = ng.nodes.new; L = ng.links.new
    def math(op, a, b=None):
        n = N("ShaderNodeMath"); n.operation = op
        for i, x in enumerate((a, b)):
            if x is None: continue
            if hasattr(x, "links"): L(x, n.inputs[i])
            else: n.inputs[i].default_value = x
        return n.outputs[0]
    rl = N("CompositorNodeRLayers"); rl.scene = scn
    gl = N("CompositorNodeGlare"); gl.inputs["Type"].default_value = 'Bloom'; gl.inputs["Quality"].default_value = 'High'
    gl.inputs["Threshold"].default_value = 0.85; gl.inputs["Smoothness"].default_value = 0.4; gl.inputs["Strength"].default_value = bloom; gl.inputs["Size"].default_value = 0.55
    gl.inputs["Saturation"].default_value = 1.15
    L(rl.outputs["Image"], gl.inputs["Image"])
    ld = N("CompositorNodeLensdist"); ld.inputs["Dispersion"].default_value = dispersion; ld.inputs["Distortion"].default_value = 0.0
    src = gl.outputs["Image"]
    if keep_black:                                       # eye macro: bloom must not wash over the pupil -> pixels that are black in the render stay black
        sc = N("ShaderNodeSeparateXYZ"); L(rl.outputs["Image"], sc.inputs[0])
        lum = math('MAXIMUM', math('MAXIMUM', sc.outputs[0], sc.outputs[1]), sc.outputs[2])
        mk = N("ShaderNodeMath"); mk.operation = 'MULTIPLY'; mk.use_clamp = True; L(math('SUBTRACT', lum, 0.006), mk.inputs[0]); mk.inputs[1].default_value = 1.0 / 0.10
        kb = N("ShaderNodeMix"); kb.data_type = 'RGBA'; kb.blend_type = 'MIX'; L(mk.outputs[0], kb.inputs[0])
        L(rl.outputs["Image"], kb.inputs[6]); L(gl.outputs["Image"], kb.inputs[7]); src = kb.outputs[2]
    L(src, ld.inputs["Image"])
    ic = N("CompositorNodeImageCoordinates"); L(ld.outputs["Image"], ic.inputs["Image"])
    sx = N("ShaderNodeSeparateXYZ"); L(ic.outputs["Normalized"], sx.inputs[0])
    r2 = math('ADD', math('POWER', math('SUBTRACT', sx.outputs[0], 0.5), 2.0), math('POWER', math('SUBTRACT', sx.outputs[1], 0.5), 2.0))
    vg = N("ShaderNodeMath"); vg.operation = 'SUBTRACT'; vg.use_clamp = True; vg.inputs[0].default_value = 1.0
    cl = N("ShaderNodeMath"); cl.operation = 'MULTIPLY'; cl.use_clamp = True; L(math('SUBTRACT', r2, 0.09), cl.inputs[0]); cl.inputs[1].default_value = 1.0 / 0.36
    L(math('MULTIPLY', cl.outputs[0], vignette), vg.inputs[1])
    mv = N("ShaderNodeMix"); mv.data_type = 'RGBA'; mv.blend_type = 'MULTIPLY'; mv.inputs[0].default_value = 1.0
    L(ld.outputs["Image"], mv.inputs[6]); L(vg.outputs[0], mv.inputs[7])
    # grain: per-pixel white noise that changes every frame, stronger in the mid-tones
    st = N("CompositorNodeSceneTime"); wn = N("ShaderNodeTexWhiteNoise"); wn.noise_dimensions = '4D'
    L(ic.outputs["Pixel"], wn.inputs["Vector"]); L(math('MULTIPLY', st.outputs["Frame"], 0.6180339), wn.inputs["W"])
    gr = math('MULTIPLY', math('SUBTRACT', wn.outputs["Value"], 0.5), 2.0 * grain)
    mg = N("ShaderNodeMix"); mg.data_type = 'RGBA'; mg.blend_type = 'ADD'; mg.inputs[0].default_value = 1.0; mg.clamp_result = False
    L(mv.outputs[2], mg.inputs[6]); L(gr, mg.inputs[7])
    out = N("NodeGroupOutput"); L(mg.outputs[2], out.inputs[0])
    scn.compositing_node_group = ng; scn.render.use_compositing = True
    return ng
