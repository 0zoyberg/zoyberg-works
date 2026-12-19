"""Silhouette masks from the four reference views -> ref_mask_<view>.png
Run: blender -b -P refmask.py
The background is a grey gradient with a vignette, the fur is sand coloured, there is a
floor shadow and a text label, so the mask is built from chroma + local luminance contrast,
the shadow zone only accepts chromatic pixels, whiskers are opened away and the label is
dropped by keeping the component that contains the cat."""
import bpy, numpy as np, os
HERE = os.path.dirname(os.path.abspath(__file__))
VIEWS = ['front', 'left', 'back', 'right']

def load_rgb(path):
    im = bpy.data.images.load(path); w, h = im.size
    a = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    return a.reshape(h, w, 4)[::-1, :, :3].copy()

def save_png(path, arr):
    """arr: HxW (0..1) or HxWx3, top row first"""
    if arr.ndim == 2: arr = np.repeat(arr[:, :, None], 3, 2)
    h, w, _ = arr.shape
    rgba = np.ones((h, w, 4), np.float32); rgba[:, :, :3] = arr
    im = bpy.data.images.new('tmp_save', w, h, alpha=False)
    im.pixels.foreach_set(rgba[::-1].ravel()); im.filepath_raw = path; im.file_format = 'PNG'; im.save()
    bpy.data.images.remove(im)

def shift_or(m, r):
    out = m.copy(); h, w = m.shape
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            if dx * dx + dy * dy > r * r + 1 or (dx == 0 and dy == 0): continue
            ys, yd = (slice(dy, h), slice(0, h - dy)) if dy >= 0 else (slice(0, h + dy), slice(-dy, h))
            xs, xd = (slice(dx, w), slice(0, w - dx)) if dx >= 0 else (slice(0, w + dx), slice(-dx, w))
            out[yd, xd] |= m[ys, xs]
    return out
dilate = shift_or
def erode(m, r): return ~shift_or(~m, r)

def reconstruct(seed, mask):
    """geodesic dilation of seed inside mask (connected component growth)"""
    cur = seed & mask
    while True:
        nxt = cur.copy()
        nxt[1:] |= cur[:-1]; nxt[:-1] |= cur[1:]; nxt[:, 1:] |= cur[:, :-1]; nxt[:, :-1] |= cur[:, 1:]
        nxt &= mask
        # fast sweeps along rows/cols
        if (nxt == cur).all(): return cur
        cur = nxt

def fill_holes(m, max_area=None):
    border = np.zeros_like(m); border[0] = border[-1] = True; border[:, 0] = border[:, -1] = True
    outside = reconstruct(border, ~m)
    holes = ~m & ~outside
    return m | holes

def build_mask(rgb):
    h, w, _ = rgb.shape
    lum = rgb.mean(2); chroma = rgb[:, :, 0] - rgb[:, :, 2]
    # background luminance model: per-row left/right border medians + centre vignette bump
    L = np.median(lum[:, :30], 1); R = np.median(lum[:, -30:], 1)
    k = np.ones(31) / 31
    L = np.convolve(np.pad(L, 15, mode='edge'), k, 'valid'); R = np.convolve(np.pad(R, 15, mode='edge'), k, 'valid')
    x = np.linspace(0, 1, w)[None, :]
    bump = np.median(lum[:40, w // 2 - 60:w // 2 + 60]) - 0.5 * (L[:40].mean() + R[:40].mean())
    bg = L[:, None] * (1 - x) + R[:, None] * x + bump * (1 - (2 * x - 1) ** 2)
    d = lum - bg
    chrom = chroma > 0.045
    # horizon (backdrop -> floor): biggest jump of the border luminance
    g = np.gradient(L + R); horizon = int(np.argmax(g[h // 2:]) + h // 2) - 25
    rows = np.arange(h)[:, None]
    bright = d > 0.075
    dark = (d < -0.08) & (rows < horizon)
    raw = chrom | bright | dark
    raw = erode(dilate(raw, 2), 2)                      # close pin holes
    seed = np.zeros_like(raw); ys, xs = np.nonzero(erode(chrom, 6)); seed[ys, xs] = True
    cat = reconstruct(seed, raw)
    cat = fill_holes(cat)
    cat = dilate(erode(cat, 3), 3)                      # open: whiskers, stray hairs
    seed2 = erode(cat, 8)
    cat = reconstruct(seed2, cat)
    return cat, horizon

if __name__ == '__main__':
    sheet = []
    for v in VIEWS:
        rgb = load_rgb(os.path.join(HERE, f'ref_{v}.jpg'))
        m, hz = build_mask(rgb)
        save_png(os.path.join(HERE, f'ref_mask_{v}.png'), m.astype(np.float32))
        ys, xs = np.nonzero(m)
        print(v, 'bbox x', xs.min(), xs.max(), 'y', ys.min(), ys.max(), 'area', m.sum(), 'horizon', hz)
        edge = m & ~erode(m, 1)
        ov = rgb * 0.55 + 0.45 * np.where(m[:, :, None], np.array([0.1, 1, 0.3]), np.array([0.9, 0.1, 0.5]))
        ov[dilate(edge, 1)] = (1, 1, 1)
        sheet.append(ov[::2, ::2])
    top = np.concatenate(sheet[:2], 1); bot = np.concatenate(sheet[2:], 1)
    save_png(os.path.join(HERE, 'cache', 'ref_mask_check.png'), np.concatenate([top, bot], 0))
