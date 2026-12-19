# make_masks.py -- extract turtle silhouette masks from the four reference views.
# Run:  blender -b -P make_masks.py
# The turtle, background and floor shadow are all grey, so the mask is built from
# several cues: sharp-edge energy (the shadow is soft, the animal is sharp and
# textured), darkness relative to a fitted smooth background, and a closed-contour
# flood fill from the image border.  The text label rows are cut away.
import bpy, sys, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def load_rgb(path):
    img = bpy.data.images.load(path)
    w, h = img.size
    a = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    a = a.reshape(h, w, 4)[::-1, :, :3].copy()      # top row first
    bpy.data.images.remove(img)
    return a


def save_img(path, arr):
    """arr: HxW (grey) or HxWx3 floats 0..1, top row first."""
    if arr.ndim == 2:
        arr = np.repeat(arr[:, :, None], 3, axis=2)
    h, w = arr.shape[:2]
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = arr
    img = bpy.data.images.new("tmp_save", w, h, alpha=False)
    img.pixels.foreach_set(rgba[::-1].ravel())
    img.filepath_raw = path
    img.file_format = 'PNG'
    scene = bpy.context.scene
    scene.view_settings.view_transform = 'Standard'
    img.save()
    bpy.data.images.remove(img)


def blur(a, n=1):
    for _ in range(n):
        p = np.pad(a, 1, mode='edge')
        a = (p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:] + 4 * p[1:-1, 1:-1]
             + 0.5 * (p[:-2, :-2] + p[:-2, 2:] + p[2:, :-2] + p[2:, 2:])) / 10.0
    return a


def dilate(m, n=1):
    for _ in range(n):
        p = np.pad(m, 1, mode='constant')
        m = p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:] | p[1:-1, 1:-1]
    return m


def erode(m, n=1):
    return ~dilate(~m, n)


def flood_from_border(free):
    """free: bool HxW of pixels the flood may pass. Returns reached mask."""
    h, w = free.shape
    reached = np.zeros_like(free)
    reached[0, :] = free[0, :]; reached[-1, :] = free[-1, :]
    reached[:, 0] = free[:, 0]; reached[:, -1] = free[:, -1]
    while True:
        grown = dilate(reached) & free
        if grown.sum() == reached.sum():
            break
        reached = grown
    return reached


def largest_component(m):
    h, w = m.shape
    lab = np.zeros((h, w), dtype=np.int32)
    best, best_n, cur = 0, 0, 0
    ys, xs = np.nonzero(m)
    for y0, x0 in zip(ys, xs):
        if lab[y0, x0]:
            continue
        cur += 1
        stack = [(y0, x0)]
        lab[y0, x0] = cur
        n = 0
        while stack:
            y, x = stack.pop()
            n += 1
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                yy, xx = y + dy, x + dx
                if 0 <= yy < h and 0 <= xx < w and m[yy, xx] and not lab[yy, xx]:
                    lab[yy, xx] = cur
                    stack.append((yy, xx))
        if n > best_n:
            best, best_n = cur, n
    return lab == best


def fit_background(L, sure_bg, order=3):
    h, w = L.shape
    yy, xx = np.mgrid[0:h, 0:w]
    x = (xx / w - 0.5) * 2; y = (yy / h - 0.5) * 2
    terms = [x ** i * y ** j for i in range(order + 1) for j in range(order + 1 - i)]
    A = np.stack([t.ravel() for t in terms], axis=1)
    wgt = sure_bg.ravel().astype(np.float64)
    for _ in range(6):
        sw = np.sqrt(wgt)[:, None]
        coef, *_ = np.linalg.lstsq(A * sw, L.ravel() * sw[:, 0], rcond=None)
        res = L.ravel() - A @ coef
        wgt = sure_bg.ravel() * (np.abs(res) < 0.02)
    return (A @ coef).reshape(h, w)


def extract(view, params):
    rgb = load_rgb(os.path.join(HERE, f"ref_{view}_v2.jpg"))
    h, w = rgb.shape[:2]
    L = rgb @ np.array([0.299, 0.587, 0.114], dtype=np.float32)
    Ls = blur(L, 1)
    gy = np.zeros_like(Ls); gx = np.zeros_like(Ls)
    gy[1:-1] = Ls[2:] - Ls[:-2]; gx[:, 1:-1] = Ls[:, 2:] - Ls[:, :-2]
    G = np.hypot(gx, gy)
    # warm-chroma cue (tan belly / brown skin vs neutral grey paper)
    C = blur(rgb[:, :, 0] - rgb[:, :, 2], 1)

    rows = np.arange(h)[:, None] * np.ones((1, w))
    cols = np.arange(w)[None, :] * np.ones((h, 1))
    label_rows = rows >= params.get('cut_row', 322)
    sure_bg = np.ones((h, w), bool)
    x0, x1, y0, y1 = params['roi']
    sure_bg[y0:y1, x0:x1] = False
    B = fit_background(L.astype(np.float64), sure_bg, 3)
    D = B - Ls                       # positive where darker than the paper
    Cb = np.median(C[sure_bg])

    # texture / sharp-edge energy.  In the floor band (soft shadow, whose few
    # sharp-ish edges are horizontal) only horizontal-gradient energy counts.
    E = blur(G, 1)
    Ex = blur(np.abs(gx), 2)
    band = rows >= params.get('floor_row', 262)
    solid = np.where(band, Ex > params.get('gx_thr', 0.022), E > params.get('g_thr', 0.030))
    solid &= ~label_rows
    inside_roi = (rows >= y0) & (rows < y1) & (cols >= x0) & (cols < x1)
    solid &= inside_roi
    for (sx0, sx1, sy0, sy1) in params.get('veto', []):
        solid[sy0:sy1, sx0:sx1] = False
    for (sx0, sx1, sy0, sy1) in params.get('force', []):
        solid[sy0:sy1, sx0:sx1] = True
    k = params.get('close', 2)
    closed = dilate(solid, k)
    reached = flood_from_border(~closed)
    m = ~reached
    m = erode(m, k)
    m = largest_component(m)
    # close the ragged notches where a dark flipper sits on the dark shadow
    kc = params.get('band_close', 0)
    if kc:
        mc = erode(dilate(m, kc), kc)
        m = np.where(band, mc, m)
    # light smoothing of the outline
    m = blur(m.astype(np.float32), 1) > 0.5
    return rgb, m, dict(G=G, D=D, C=C - Cb)


PARAMS = {
    'front': dict(roi=(5, 380, 115, 300), band_close=3),
    'left':  dict(roi=(10, 375, 115, 318), band_close=5),
    'back':  dict(roi=(5, 380, 115, 300), band_close=2,
                  veto=[(150, 187, 254, 266), (198, 230, 254, 266)]),
    'right': dict(roi=(10, 375, 115, 318), band_close=5),
}

if __name__ == "__main__":
    dbg = os.path.join(HERE, "_dbg")
    os.makedirs(dbg, exist_ok=True)
    ms = {}
    for view, p in PARAMS.items():
        rgb, m, cues = extract(view, p)
        save_img(os.path.join(HERE, f"ref_mask_{view}.png"), m.astype(np.float32))
        # overlay: outline in red on the reference, 2x
        out = rgb.copy()
        edge = m & ~erode(m, 1)
        out[edge] = (1, 0.1, 0.1)
        tint = rgb.copy(); tint[m] = tint[m] * 0.5 + np.array([0, 0.5, 0]) * 0.5
        big = np.concatenate([out, tint], axis=1)
        big = np.repeat(np.repeat(big, 2, axis=0), 2, axis=1)
        save_img(os.path.join(dbg, f"mask_overlay_{view}.png"), big)
        cue = np.concatenate([np.clip(cues['G'] * 10, 0, 1), np.clip(cues['D'] * 4, 0, 1),
                              np.clip(cues['C'] * 8, 0, 1)], axis=1)
        save_img(os.path.join(dbg, f"mask_cues_{view}.png"), cue)
        ys, xs = np.nonzero(m)
        ms[view] = m
        print(f"MASK {view}: area={m.sum()} bbox x[{xs.min()},{xs.max()}] y[{ys.min()},{ys.max()}]")

    def norm_iou(a, b, W=300):
        def crop(m):
            ys, xs = np.nonzero(m); return m[ys.min():ys.max()+1, xs.min():xs.max()+1]
        def rs(m):
            h, w = m.shape; H = max(1, int(round(h * W / w)))
            yi = np.minimum((np.arange(H) + 0.5) * h / H, h - 1).astype(int)
            xi = np.minimum((np.arange(W) + 0.5) * w / W, w - 1).astype(int)
            return m[yi][:, xi]
        a, b = rs(crop(a)), rs(crop(b))
        H = max(a.shape[0], b.shape[0])
        def pad(m):
            o = np.zeros((H, W), bool); t = (H - m.shape[0]) // 2; o[t:t+m.shape[0]] = m; return o
        a, b = pad(a), pad(b)
        return (a & b).sum() / (a | b).sum()
    print("CONSIST front vs mirrored back:", norm_iou(ms['front'], ms['back'][:, ::-1]))
    print("CONSIST left vs mirrored right:", norm_iou(ms['left'], ms['right'][:, ::-1]))
