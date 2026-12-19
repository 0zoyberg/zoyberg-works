# fit_proportions.py -- development tool: refine the proportion table of build.py
# against the four reference silhouettes (coordinate descent on the mean IoU).
# Run:  blender -b -P fit_proportions.py -- [sweeps]
# Writes fit_result.json (picked up by build.py) and _dbg/fit_<view>.png overlays.
import bpy, sys, os, json, time, copy
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build as B
from make_masks import load_rgb, save_img

PX = 0.0133
XR = (-3.0, 3.0); YR = (-3.2, 2.6); ZR = (-2.2, 1.2)
VIEWS = ('front', 'left', 'back', 'right')
REF = {v: load_rgb(os.path.join(HERE, f"ref_mask_{v}.png"))[:, :, 0] > 0.5 for v in VIEWS}


def close1(m):
    p = np.pad(m, 1)
    d = p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:] | p[1:-1, 1:-1]
    p = np.pad(~d, 1)
    return ~(p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:] | p[1:-1, 1:-1])


def silhouettes(p, ds=0.011):
    parts = B.all_parts(p, ds)
    pts = np.concatenate([parts[k][0].reshape(-1, 3) for k in ('body', 'head', 'ffL', 'rfL', 'tail')])
    W1 = int((XR[1] - XR[0]) / PX); W2 = int((YR[1] - YR[0]) / PX); H = int((ZR[1] - ZR[0]) / PX)
    row = np.clip(((ZR[1] - pts[:, 2]) / PX).astype(int), 0, H - 1)
    f = np.zeros((H, W1), bool)
    cx = np.clip(((pts[:, 0] - XR[0]) / PX).astype(int), 0, W1 - 1)
    f[row, cx] = True
    cx2 = np.clip(((-pts[:, 0] - XR[0]) / PX).astype(int), 0, W1 - 1)
    f[row, cx2] = True
    s = np.zeros((H, W2), bool)
    cy = np.clip(((pts[:, 1] - YR[0]) / PX).astype(int), 0, W2 - 1)
    s[row, cy] = True
    return close1(f), close1(s)


def score(p, detail=False):
    f, s = silhouettes(p)
    r = dict(front=B.iou(f, REF['front'], 384), back=B.iou(f[:, ::-1], REF['back'], 384),
             left=B.iou(s, REF['left'], 384), right=B.iou(s[:, ::-1], REF['right'], 384))
    m = sum(r.values()) / 4.0
    return (m, r) if detail else m


# (key, indices or None, step, lo, hi)
SPEC = [
    ('body_top', range(10), 0.03, -0.3, 1.0), ('body_bot', range(10), 0.03, -0.80, 0.1),
    ('body_w', range(10), 0.03, 0.05, 1.5), ('body_rim', range(10), 0.03, -0.5, 0.4),
    ('prof_h', range(1, 12), 0.03, 0.02, 1.0),
    ('body_kl', None, 0.03, 0.8, 0.94), ('body_nl', None, 0.3, 1.8, 4.0),
    ('head_top', range(9), 0.02, -0.3, 0.6), ('head_bot', range(9), 0.02, -0.8, 0.0),
    ('head_y0', None, 0.03, -3.2, -2.3), ('head_L', None, 0.03, 1.2, 2.0),
    ('ff_root', range(3), 0.04, -1.6, 1.0), ('ff_tip', range(3), 0.04, -2.2, 2.8),
    ('ff_bend_c', None, 0.04, -0.5, 0.6), ('ff_bend_n', None, 0.04, -0.4, 0.4),
    ('ff_tw0', None, 6.0, -80, 80), ('ff_tw1', None, 6.0, -80, 80),
    ('ff_chord', range(7), 0.03, 0.12, 0.95), ('ff_thick', range(7), 0.02, 0.035, 0.5),
    ('ff_off', None, 0.03, -0.2, 0.3),
    ('rf_root', range(3), 0.04, -1.0, 1.6), ('rf_tip', range(3), 0.04, -1.6, 2.4),
    ('rf_bend_c', None, 0.03, -0.3, 0.3), ('rf_tw0', None, 6.0, -90, 90), ('rf_tw1', None, 6.0, -90, 90),
    ('rf_chord', range(5), 0.03, 0.12, 0.8), ('rf_thick', range(5), 0.02, 0.03, 0.3),
    ('tail_root', range(2), 0.03, -0.6, 1.7), ('tail_pitch', None, 5.0, -80, 20),
    ('tail_L', None, 0.03, 0.3, 0.8), ('tail_r', None, 0.01, 0.05, 0.14),
]


def penalty(p):
    """Keep the result anatomical: soft constraints the silhouettes cannot see."""
    q = 0.0
    th = np.array(p['ff_thick']); q += np.sum(np.maximum(0, np.diff(th))) * 0.5      # tapering thickness
    q += max(0.0, th[3] - 0.16) + max(0.0, th[5] - 0.09)                                # thin blade
    rt = np.array(p['rf_thick']); q += np.sum(np.maximum(0, np.diff(rt))) * 0.5
    q += max(0.0, rt[2] - 0.11)
    ph = np.array(p['prof_h']); q += np.sum(np.maximum(0, np.diff(ph))) * 1.0           # monotone profile
    w = np.array(p['body_w']); w0 = np.array(B.P0['body_w'])
    q += 0.05 * np.sum(np.abs(w / w.max() - w0 / w0.max()))                             # keep plan outline
    r = np.array(p['body_rim']); r0 = np.array(B.P0['body_rim'])
    q += 0.05 * np.sum(np.abs((r - r.mean()) - (r0 - r0.mean())))
    bb = np.array(p['body_bot']); q += 0.6 * np.sum(np.maximum(0, np.abs(np.diff(bb, 2)) - 0.12))   # smooth belly
    bt = np.array(p['body_top']); q += 0.6 * np.sum(np.maximum(0, np.abs(np.diff(bt, 2)) - 0.16))
    q += 0.3 * max(0.0, abs(p['ff_root'][0]) - 0.95)                                    # shoulder inside the shell
    q += 0.3 * max(0.0, p['rf_root'][0] - 0.75) + 0.3 * max(0.0, 0.3 - p['rf_root'][0])
    return q


def get(p, k, i):
    return p[k] if i is None else p[k][i]


def setv(p, k, i, v):
    if i is None:
        p[k] = v
    else:
        p[k][i] = v


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    sweeps = int(args[0]) if args else 12
    p = copy.deepcopy(B.P0 if "fresh" in args else B.P)
    if "hang" in args:
        p['rf_tip'] = [0.95, 1.55, -1.25]; p['rf_root'] = [0.6, 0.95, -0.45]
    OUT = args[1] if len(args) > 1 else "fit_result.json"
    for k, v in p.items():
        if isinstance(v, (list, tuple)):
            p[k] = [float(x) for x in v]
    t0 = time.time()
    m, r = score(p, True)
    print("FIT start %.4f" % m, r, "eval %.3fs" % (time.time() - t0), flush=True)
    best = m - penalty(p)
    scale = 1.0
    for sw in range(sweeps):
        improved = 0
        for key, idxs, step, lo, hi in SPEC:
            for i in (idxs if idxs is not None else [None]):
                v0 = get(p, key, i)
                for sgn in (1, -1):
                    v = min(hi, max(lo, v0 + sgn * step * scale))
                    if v == v0:
                        continue
                    setv(p, key, i, v)
                    sc = score(p) - penalty(p)
                    if sc > best + 1e-5:
                        best = sc; v0 = v; improved += 1
                    else:
                        setv(p, key, i, v0)
        m, r = score(p, True)
        print("FIT sweep %d scale %.2f improved %d  obj %.4f  iou %.4f  %s  t=%.0fs" % (
            sw, scale, improved, best, m, {k: round(v, 3) for k, v in r.items()}, time.time() - t0), flush=True)
        json.dump({k: p[k] for k, *_ in SPEC}, open(os.path.join(HERE, OUT), "w"), indent=1)
        if improved < 6:
            scale *= 0.5
            if scale < 0.1:
                break
    # overlays
    f, s = silhouettes(p)
    os.makedirs(os.path.join(HERE, "_dbg"), exist_ok=True)
    for v, mod in (('front', f), ('back', f[:, ::-1]), ('left', s), ('right', s[:, ::-1])):
        a, b = B.aligned_pair(mod, REF[v], 512)
        img = np.zeros(a.shape + (3,), np.float32)
        img[a & b] = (0.85, 0.85, 0.85); img[a & ~b] = (0.95, 0.25, 0.2); img[~a & b] = (0.2, 0.45, 0.95)
        save_img(os.path.join(HERE, "_dbg", OUT.replace(".json","") + f"_{v}.png"), img)
    print("FIT done", score(p, True))
