"""Silhouette accuracy: IoU of the cat's orthographic silhouettes against the reference masks.
Method (same for every pass and view): crop both masks to their bounding boxes, scale each
uniformly to the same width, align the box centres, IoU. accuracy = mean of the four views."""
import numpy as np, os
VIEWS = ['front', 'left', 'back', 'right']
W = 512


def crop(m):
    ys, xs = np.nonzero(m)
    return m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def to_width(m, w=W):
    h0, w0 = m.shape; s = w / w0; h = max(1, int(round(h0 * s)))
    yi = np.minimum((np.arange(h) + 0.5) / s, h0 - 1).astype(int); xi = np.minimum((np.arange(w) + 0.5) / s, w0 - 1).astype(int)
    return m[yi][:, xi]


def align(a, b):
    """both cropped+scaled to the same width; put on a common canvas with box centres aligned"""
    H = max(a.shape[0], b.shape[0]) + 2
    def place(m):
        c = np.zeros((H, m.shape[1]), bool); o = (H - m.shape[0]) // 2; c[o:o + m.shape[0]] = m
        return c
    return place(a), place(b)


def iou(model, ref):
    if model.sum() == 0: return 0.0, None, None
    a, b = align(to_width(crop(model)), to_width(crop(ref)))
    return float((a & b).sum() / max((a | b).sum(), 1)), a, b


def overlay(a, b):
    """green = match, red = model only, blue = reference only"""
    img = np.zeros(a.shape + (3,), np.float32) + 0.07
    img[a & b] = (0.55, 0.85, 0.55); img[a & ~b] = (0.95, 0.3, 0.25); img[~a & b] = (0.25, 0.45, 0.95)
    return img


def sheet(pairs):
    H = max(p.shape[0] for p in pairs) + 16
    tiles = []
    for p in pairs:
        t = np.zeros((H, W + 16, 3), np.float32) + 0.07; o = (H - p.shape[0]) // 2
        t[o:o + p.shape[0], 8:8 + W] = p; tiles.append(t)
    return np.concatenate(tiles, 1)


def score(masks, refs, out_png=None, save=None):
    """masks/refs: dict view -> bool array (top row first). returns (mean %, per view %)"""
    res, tiles = {}, []
    for v in VIEWS:
        r, a, b = iou(masks[v], refs[v]); res[v] = 100 * r
        if a is not None: tiles.append(overlay(a, b))
    if out_png and tiles and save: save(out_png, sheet(tiles))
    return float(np.mean([res[v] for v in VIEWS])), res


def grid_masks(F):
    """quick silhouettes straight from an SDF grid (used while tuning proportions)"""
    ins = F.f < 0
    side = ins.any(0).T[::-1]          # rows = z (top first), cols = y
    front = ins.any(1).T[::-1]         # rows = z, cols = x
    return {'left': side, 'right': side[:, ::-1], 'front': front, 'back': front[:, ::-1]}
