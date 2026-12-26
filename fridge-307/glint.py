"""where does the lamp mirror in each eye?  u across the opening (+ = away from the nose), v up, mm; the open part is about -10..10 and -6..6"""
import sys, os; sys.path.insert(0, os.getcwd()); import numpy as np, motion as m, headshape as hs, setup, layout as L; from mathutils import Vector
for nm, lamp in (("P", (.10, .08, .20)), ("Q", (.12, .06, .17)), ("R", (.08, .05, .16)), ("S", (.14, .10, .17)), ("T", (.05, .06, .17))):
    print("G", nm, lamp)
    for f in (74, 100, 126, 150, 170, 200):
        M = m.head_matrix(f); o = []
        for s in (-1, 1):
            c = M @ Vector((s * float(hs.EYE_C[0]), float(hs.EYE_C[1]), float(hs.EYE_C[2]))); h = ((Vector(lamp) - c).normalized() + (setup.CAM - c).normalized()).normalized(); q = M.to_3x3().inverted() @ h; q = np.array((q.x * s, q.y, q.z)) * hs.EYE_R * 1000; o.append(f"{'left ' if s < 0 else 'right'} u {q @ hs.EX:5.1f} v {q @ hs.EU:5.1f}")
        print("G  ", f, " | ".join(o))
