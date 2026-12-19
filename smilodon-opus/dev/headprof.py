import sys, os; sys.path.insert(0, os.getcwd())
import numpy as np
from refgeo import RefGeo
from smil.body import BodyModel
rg = RefGeo(); bm = BodyModel(rg)
for y in np.arange(-0.775, -0.36, 0.025):
    print('P', round(y,3), round(float(np.interp(y, bm.ys, bm.zt)),3), round(float(np.interp(y, bm.ys, bm.zb)),3), round(float(np.interp(y, bm.ys, bm.W)),3))
sys.stdout.flush(); import os as _o; _o._exit(0)
