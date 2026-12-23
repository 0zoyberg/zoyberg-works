"""Flicker between neighbouring frames in the denoised marble.  flicker.py first last
Second difference |a - 2b + c|/2 cancels steady motion and leaves flicker. Units: 0..255."""
import sys, numpy as np
from PIL import Image
a, b = int(sys.argv[1]), int(sys.argv[2])
L = lambda f: np.asarray(Image.open(f'frames/{f:04d}.png').convert('RGB')).astype(np.float32).mean(2)
BOX = dict(tower=(480, 330, 730, 930), cathedral=(0, 700, 390, 930), sky=(760, 20, 1060, 300), grass=(0, 970, 1080, 1080))
p, q = L(a), L(a + 1); R = []
for f in range(a + 2, b + 1):
    r = L(f); d = abs(p - 2 * q + r) / 2
    m = {k: d[y0:y1, x0:x1] for k, (x0, y0, x1, y1) in BOX.items()}
    R.append([f - 1] + [v for k in BOX for v in (m[k].mean(), np.percentile(m[k], 99))] + [abs(p.mean() - 2 * q.mean() + r.mean()) / 2]); p, q = q, r
R = np.array(R)
for i, k in enumerate(BOX):
    c = R[:, 1 + 2 * i]; print(f'FLICKER {k:9s} mean {c.mean():.3f}  worst frame {int(R[c.argmax(), 0])}: {c.max():.3f}  p99 of pixels {R[:, 2 + 2 * i].mean():.2f}')
print(f'FLICKER whole-frame brightness jump, largest {R[:, -1].max():.4f}')
