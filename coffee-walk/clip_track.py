"""Template tracking on the real clip (full-res frames in work/full): camera shift and the feet,
to pick the foot-strike frames objectively (foot comes to rest on the floor). numpy + Pillow only."""
import json, numpy as np
from PIL import Image

def gray(f):
    return np.asarray(Image.open(f"work/full/f_{f:04d}.jpg").convert("L"), dtype=np.float32)

def match(img, tmpl, cx, cy, R):
    """best top-left-centred match of tmpl around (cx,cy) within +-R px; returns sub-pixel (x,y), score"""
    h, w = tmpl.shape
    best = None; ssd = np.full((2*R+1, 2*R+1), np.inf, np.float32)
    for dy in range(-R, R+1):
        for dx in range(-R, R+1):
            x0 = int(cx + dx - w//2); y0 = int(cy + dy - h//2)
            if x0 < 0 or y0 < 0 or x0+w > img.shape[1] or y0+h > img.shape[0]: continue
            p = img[y0:y0+h, x0:x0+w]
            ssd[dy+R, dx+R] = np.mean((p - p.mean() - (tmpl - tmpl.mean()))**2)
    iy, ix = np.unravel_index(np.argmin(ssd), ssd.shape)
    def sub(a, b, c):
        d = a - 2*b + c
        return 0.0 if not np.isfinite(d) or d <= 0 else 0.5*(a - c)/d
    sx = sub(ssd[iy, ix-1], ssd[iy, ix], ssd[iy, ix+1]) if 0 < ix < 2*R else 0.0
    sy = sub(ssd[iy-1, ix], ssd[iy, ix], ssd[iy+1, ix]) if 0 < iy < 2*R else 0.0
    return cx + ix - R + sx, cy + iy - R + sy, float(ssd[iy, ix])

def track(ref_frame, cx, cy, size, frames, R=16):
    """track a patch (fixed template from ref_frame) backwards/forwards through `frames` (ordered away from ref)"""
    g = gray(ref_frame); h = size//2
    tmpl = g[int(cy)-h:int(cy)+h, int(cx)-h:int(cx)+h].copy()
    out = {ref_frame: (float(cx), float(cy), 0.0)}
    px, py = cx, cy
    for f in frames:
        x, y, s = match(gray(f), tmpl, round(px), round(py), R)
        out[f] = (x, y, s); px, py = x, y
    return out

res = {}
# camera shift: faucet/backsplash patch, reference frame 1
cam = track(1, 1660, 110, 160, range(2, 420), R=10)
res["camera"] = {str(k): v for k, v in cam.items()}
# feet: template taken when the foot is at rest, tracked backwards into the landing
feet = {
    "strike1": dict(ref=185, cx=372, cy=882, back=range(184, 139, -1), fwd=range(186, 201)),
    "strike2": dict(ref=246, cx=590, cy=1030, back=range(245, 215, -1), fwd=range(247, 262)),
    "strike3": dict(ref=332, cx=1030, cy=1026, back=range(331, 297, -1), fwd=range(333, 341)),
}
for name, d in feet.items():
    t = track(d["ref"], d["cx"], d["cy"], 64, d["back"], R=18)
    t2 = track(d["ref"], d["cx"], d["cy"], 64, d["fwd"], R=18)
    t.update(t2)
    res[name] = {str(k): t[k] for k in sorted(t)}
json.dump(res, open("work/clip_tracks.json", "w"))
for name in feet:
    t = res[name]; ks = sorted(int(k) for k in t)
    ref = feet[name]["ref"]; rx, ry = t[str(ref)][0], t[str(ref)][1]
    print(name, "ref", ref)
    for k in ks:
        x, y, s = t[str(k)]
        cx, cy = (cam[k][0]-cam[ref][0], cam[k][1]-cam[ref][1]) if k in cam and ref in cam else (0, 0)
        print(f"  f{k}: dx={x-rx-cx:7.2f} dy={y-ry-cy:7.2f} dist={np.hypot(x-rx-cx, y-ry-cy):6.2f} ssd={s:7.1f} cam=({cx:.1f},{cy:.1f})")
print("camera shift vs frame 1 every 20 frames:")
for k in range(1, 420, 20):
    print(f"  f{k}: ({cam[k][0]-1660:.1f},{cam[k][1]-110:.1f}) ssd={cam[k][2]:.0f}")
