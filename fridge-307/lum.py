"""mean linear brightness of patches in a picture.  lum.py picture x,y,r x,y,r ...   (Blender's python)"""
import sys, bpy, numpy as np
a = sys.argv[sys.argv.index("--") + 1:]; im = bpy.data.images.load(a[0]); w, h = im.size; p = np.array(im.pixels[:], np.float32).reshape(h, w, 4)[::-1, :, :3]; lin = np.where(p <= .04045, p / 12.92, ((p + .055) / 1.055) ** 2.4); L = lin @ np.array([.2126, .7152, .0722], np.float32)
for q in a[1:]: x, y, r = (int(v) for v in q.split(",")); c = L[y - r:y + r, x - r:x + r]; print("LUM", q, f"{c.mean():.4f}")
