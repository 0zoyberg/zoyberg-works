# probe_comp.py — list compositor node sockets in this Blender build
import bpy
ng = bpy.data.node_groups.new("probe", "CompositorNodeTree")
for t in ("CompositorNodeRLayers", "CompositorNodeGlare", "CompositorNodeLensdist", "CompositorNodeEllipseMask", "CompositorNodeBlur", "CompositorNodeImage", "CompositorNodeTranslate",
          "ShaderNodeMix", "CompositorNodeMixRGB", "ShaderNodeMath", "NodeGroupOutput", "CompositorNodeComposite", "CompositorNodeTexNoise", "ShaderNodeTexNoise", "ShaderNodeTexWhiteNoise", "CompositorNodeImageCoordinates", "CompositorNodeScale", "CompositorNodeRGBToBW", "ShaderNodeValue", "CompositorNodeValue", "CompositorNodeSceneTime", "CompositorNodeTime"):
    try:
        n = ng.nodes.new(t)
        print("NODE", t, "| in:", [(s.name, s.type, getattr(s, "default_value", None) if s.type in ("VALUE", "MENU", "INT", "BOOLEAN") else "") for s in n.inputs], "| out:", [s.name for s in n.outputs],
              "| props:", [p.identifier for p in n.bl_rna.properties if p.identifier not in bpy.types.Node.bl_rna.properties.keys()])
    except Exception as e: print("NO  ", t, str(e)[:60])
print("IFACE", [m for m in dir(ng.interface) if not m.startswith("_")])
