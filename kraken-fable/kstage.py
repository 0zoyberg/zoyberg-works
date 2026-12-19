# kstage.py — rigged creature + set + animation -> kraken_shots_<variant>.blend
# Blender -b kraken_rigged_<variant>.blend --python kstage.py -- <variant>
import bpy, sys, os
import numpy as np
from mathutils import Vector
sys.path.insert(0, os.path.expanduser("~/zoyberg-work/kraken-fable"))
import kspec, kscene, kmat, kanim
variant = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "std"
kmat.build_materials(); kscene.build_env(kanim.keepout_points())
D = np.load(os.path.join(kspec.W, "kraken_data_%s.npz" % variant))
kanim.build_animation(Vector(D["eye_c"][0]), Vector(D["eye_d"][0]), D)
kscene.setup_render('EEVEE')
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(kspec.W, "kraken_shots_%s.blend" % variant), compress=False)
print("STAGED")
