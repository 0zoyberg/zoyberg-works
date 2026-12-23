"""Contact sheet: sheet.py out.png cols width img..."""
import sys
import numpy as np
from PIL import Image
o, c, w = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
I = [(Image.fromarray(np.load(f)) if f.endswith('npy') else Image.open(f).convert('RGB')) for f in sys.argv[4:]]
I = [i.resize((w, round(i.height * w / i.width)), Image.LANCZOS) for i in I]
h = max(i.height for i in I); r = -(-len(I) // c)
S = Image.new('RGB', (c * w + 6 * (c - 1), r * h + 6 * (r - 1)), (90, 0, 90))
for k, i in enumerate(I): S.paste(i, ((k % c) * (w + 6), (k // c) * (h + 6)))
S.save(o)
