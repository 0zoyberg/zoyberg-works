"""Blotchy denoiser flicker on the moving tower: second difference after a blur that removes moving fine detail."""
import sys, numpy as np
sys.path.insert(0, 'src')
from PIL import Image, ImageFilter
a, b = int(sys.argv[1]), int(sys.argv[2])
for rad in (0, 3, 8):
    F = [np.asarray(Image.open(f'frames/{f:04d}.png').convert('L').filter(ImageFilter.GaussianBlur(rad)).crop((540, 360, 680, 920))).astype(np.float32) for f in range(a, b + 1)]
    d = np.array([abs(F[i - 1] - 2 * F[i] + F[i + 1]) / 2 for i in range(1, len(F) - 1)])
    print(f'FLICKER_LOW frames {a}-{b} blur {rad}: mean {d.mean():.3f}, p99 {np.percentile(d, 99):.2f}, worst frame mean {d.mean((1, 2)).max():.3f}')
