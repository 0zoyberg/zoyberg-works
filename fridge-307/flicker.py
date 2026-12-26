"""Seams and flicker in out/frames_low_all, with Blender's python, no scene.  Jumps of the mean brightness from frame to frame in quiet patches, new against old frames, and the eyes and clock."""
import sys, os, bpy, numpy as np; D = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "out/frames_low_all"; OLD = "out/frames"
def load(f): im = bpy.data.images.load(os.path.abspath(f)); w, h = im.size; a = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im); return a.reshape(h, w, 4)[::-1, :, :3]
P = {"left wall": (20, 120, 300, 700), "hood": (200, 480, 100, 200), "clock": (335, 435, 380, 430), "jar": (780, 960, 660, 860), "glass low": (500, 1000, 1150, 1330), "plate rim": (80, 180, 960, 1040), "bottles": (820, 1060, 300, 520)}
fr = [int(x[:4]) for x in sorted(os.listdir(D)) if x.endswith(".png")]; M = {k: [] for k in P}; diff = {}
for f in fr:
    a = load(f"{D}/{f:04d}.png"); [M[k].append(a[y0:y1, x0:x1].mean()) for k, (x0, x1, y0, y1) in P.items()]
    if f in (45, 48, 49, 50, 51, 52, 54, 226, 227, 228, 229): b = load(f"{OLD}/{f:04d}.png"); diff[f] = {k: abs(a[y0:y1, x0:x1] - b[y0:y1, x0:x1]).mean() * 255 for k, (x0, x1, y0, y1) in P.items()}
print("F biggest step between neighbour frames, of 255, frames 30 to 247:")
for k, v in M.items(): v = np.array(v) * 255; i = [j for j in range(1, len(fr)) if 30 < fr[j] < 248]; j = max(i, key=lambda j: abs(v[j] - v[j - 1])); print(f"F   {k}: {abs(v[j] - v[j - 1]):.2f} at {fr[j]}; at the seams " + " ".join(f"{fr[j]}: {abs(v[j] - v[j - 1]):.2f}" for j in i if fr[j] in (50, 228)))
for f, d in diff.items(): print(f"F new against first film, frame {f}: " + ", ".join(f"{k} {x:.2f}" for k, x in d.items()))
