"""Compare colours of the render with the reference photo: percentiles of the marble, sky and lawn."""
import sys, numpy as np
from PIL import Image
def st(f, box):
    im = Image.open(f).convert('RGB'); w, h = im.size
    a = np.asarray(im.crop([int(b * s) for b, s in zip(box, (w, h, w, h))])).reshape(-1, 3).astype(float)
    l = a.mean(1); o = np.argsort(l)
    return ' '.join(str(tuple(a[o[max(0, int(q * len(o)) - len(o) // 50):int(q * len(o)) + len(o) // 50 + 1]].mean(0).round().astype(int).tolist())) for q in (.05, .25, .5, .75, .95))
r = sys.argv[1]
print('marble ref  ', st('ref_hero.jpg', (.39, .36, .69, .70))); print('marble mine ', st(r, (.495, .40, .65, .72)))
print('base ref    ', st('ref_hero.jpg', (.34, .85, .68, .93))); print('base mine   ', st(r, (.465, .78, .64, .87)))
print('sky ref     ', st('ref_hero.jpg', (.02, .02, .4, .15))); print('sky mine    ', st(r, (.4, .02, .9, .12)))
print('lawn ref    ', st('ref_hero.jpg', (.0, .97, 1, 1))); print('lawn mine   ', st(r, (0, .9, 1, 1)))
