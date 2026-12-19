# kassemble.py — model + rig + materials -> kraken_rigged_<variant>.blend
# Blender -b kraken_model_<variant>.blend --python kassemble.py -- <variant>
import bpy, sys, os
sys.path.insert(0, os.path.expanduser("~/zoyberg-work/kraken-fable"))
import importlib, kspec, krig, kmat
variant = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "std"
krig.build_rig(variant)
kmat.build_materials()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(kspec.W, "kraken_rigged_%s.blend" % variant), compress=True)
print("ASSEMBLED")
