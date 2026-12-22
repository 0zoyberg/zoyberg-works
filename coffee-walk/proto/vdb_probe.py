import sys, glob, numpy as np
import openvdb as vdb
f = sorted(glob.glob("cache/test_a/data/*.vdb"))
md = vdb.readAllGridMetadata(f[70])
for g in md:
    print("meta:", g.name, type(g).__name__)
for g in md:
    try:
        gg = vdb.read(f[70], g.name)
        print("read ok", gg.name, type(gg).__name__, "active", gg.activeVoxelCount(), "bbox", gg.evalActiveVoxelBoundingBox(), "bg", gg.background, "voxel", gg.transform.voxelSize())
        if gg.name in ("phi", "phi_in", "velocity"):
            bb = gg.evalActiveVoxelBoundingBox(); dims = [bb[1][i] - bb[0][i] + 1 for i in range(3)]
            a = np.zeros(dims + ([3] if "Vec" in type(gg).__name__ else []), dtype=np.float32); gg.copyToArray(a, ijk=bb[0])
            print("   array", a.shape, "min", a.min(), "max", a.max())
    except Exception as e:
        print("read FAIL", g.name, repr(e)[:120])
