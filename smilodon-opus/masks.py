# masks.py - extract silhouette masks from the four reference views.
# Run: blender -b -P masks.py      (uses Blender's bundled numpy, no scipy)
import bpy, os, sys
import numpy as np
from collections import deque

HERE = os.path.dirname(os.path.abspath(__file__))


def load_rgb(path):
    img = bpy.data.images.load(path)
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(h, w, 4)[::-1, :, :3]  # top row first
    bpy.data.images.remove(img)
    return px


def save_gray(path, arr):
    """arr: HxW float 0..1 (top row first)"""
    h, w = arr.shape[:2]
    img = bpy.data.images.new("tmp_save", w, h, alpha=False)
    if arr.ndim == 2:
        rgba = np.dstack([arr, arr, arr, np.ones_like(arr)])
    else:
        rgba = np.dstack([arr[..., :3], np.ones(arr.shape[:2])])
    img.pixels.foreach_set(rgba[::-1].astype(np.float32).ravel())
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    bpy.data.images.remove(img)


def shift(m, dy, dx):
    out = np.zeros_like(m)
    h, w = m.shape
    ys = slice(max(dy, 0), h + min(dy, 0)); yd = slice(max(-dy, 0), h + min(-dy, 0))
    xs = slice(max(dx, 0), w + min(dx, 0)); xd = slice(max(-dx, 0), w + min(-dx, 0))
    out[ys, xs] = m[yd, xd]
    return out


def dilate(m, r):
    out = m.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            if dx * dx + dy * dy <= r * r:
                out |= shift(m, dy, dx)
    return out


def erode(m, r):
    return ~dilate(~m, r)


def components(m):
    """label 4-connected components; returns list of index arrays (y,x) sorted by size"""
    h, w = m.shape
    lab = np.zeros((h, w), np.int32)
    comps = []
    ys, xs = np.nonzero(m)
    cur = 0
    for y0, x0 in zip(ys, xs):
        if lab[y0, x0]:
            continue
        cur += 1
        q = deque([(y0, x0)]); lab[y0, x0] = cur; pts = []
        while q:
            y, x = q.popleft(); pts.append((y, x))
            for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if 0 <= ny < h and 0 <= nx < w and m[ny, nx] and not lab[ny, nx]:
                    lab[ny, nx] = cur; q.append((ny, nx))
        comps.append(np.array(pts))
    comps.sort(key=len, reverse=True)
    return comps


def fill_holes(m):
    """everything not reachable from the border through ~m becomes True"""
    bg = ~m
    h, w = m.shape
    reach = np.zeros_like(m)
    reach[0, :] = bg[0, :]; reach[-1, :] = bg[-1, :]; reach[:, 0] = bg[:, 0]; reach[:, -1] = bg[:, -1]
    while True:
        nr = reach | (bg & (shift(reach, 1, 0) | shift(reach, -1, 0) | shift(reach, 0, 1) | shift(reach, 0, -1)))
        # speed: several steps per check
        for _ in range(15):
            nr = nr | (bg & (shift(nr, 1, 0) | shift(nr, -1, 0) | shift(nr, 0, 1) | shift(nr, 0, -1)))
        if (nr == reach).all():
            break
        reach = nr
    return ~reach


def extract(view):
    rgb = load_rgb(os.path.join(HERE, f"ref_{view}.jpg"))
    h, w, _ = rgb.shape
    # per-row background from the outer columns (the cat never touches the side edges)
    edge = np.concatenate([rgb[:, :int(w * .06)], rgb[:, -int(w * .06):]], axis=1)
    bg = np.median(edge, axis=1)[:, None, :]
    lum = rgb.mean(2); bgl = bg.mean(2)
    warm = rgb[..., 0] - rgb[..., 2]          # sand / cream fur is warm, the grey studio is neutral
    sat = rgb.max(2) - rgb.min(2)
    diff = np.abs(rgb - bg).sum(2)
    # text label: bright neutral glyphs in the bottom band
    cat = (warm > 0.045) & (sat > 0.04)
    cat |= (warm > 0.02) & (diff > 0.10)
    # dark ear backs / tail tip: much darker than the backdrop, slightly warm; floor shadow is neutral
    cat |= (lum < bgl[:, :] - 0.16) & (warm > 0.0) & (np.arange(h)[:, None] < h * 0.55)
    cat[int(h * 0.90):] = False                # label band
    cat = dilate(erode(cat, 1), 1)             # drop speckle / whiskers
    cat = erode(dilate(cat, 4), 4)             # close small gaps
    comps = components(cat)
    big = np.zeros_like(cat)
    main = comps[0]
    big[main[:, 0], main[:, 1]] = True
    # keep secondary chunks that are sizeable and close to the main body (ears, sabre tips)
    near = dilate(big, 6)
    for c in comps[1:40]:
        if len(c) > 150 and near[c[:, 0], c[:, 1]].any():
            big[c[:, 0], c[:, 1]] = True
    big = fill_holes(big)
    big = dilate(erode(big, 2), 2)             # smooth the outline (removes whisker stubs)
    return big, rgb


def bbox(m):
    ys, xs = np.nonzero(m)
    return ys.min(), ys.max(), xs.min(), xs.max()


if __name__ == "__main__":
    for v in ("front", "left", "back", "right"):
        m, rgb = extract(v)
        save_gray(os.path.join(HERE, f"ref_mask_{v}.png"), m.astype(np.float32))
        over = rgb.copy()
        over[m] = over[m] * 0.45 + np.array([0.0, 0.55, 0.15])
        save_gray(os.path.join(HERE, f"_dbg_mask_{v}.png"), np.clip(over, 0, 1))
        y0, y1, x0, x1 = bbox(m)
        print(f"MASK {v}: bbox y {y0}-{y1} x {x0}-{x1}  h={y1-y0} w={x1-x0} area={m.sum()}")
