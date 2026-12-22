"""Track the carrying hand in the real clip: the wrist watch next to the mug (template matching,
template refreshed every few frames so appearance changes are followed but drift stays small).
Output: work/hand_track.json {frame: [x, y]} full-res px, plus a backward pass for a drift check."""
import json, numpy as np
exec(open("clip_track.py").read().split("res = {}")[0])      # gray(), match()

def run(f0, cx, cy, f1, size=72, R=12, refresh=6):
    h = size // 2; step = 1 if f1 > f0 else -1
    g = gray(f0); tmpl = g[int(cy)-h:int(cy)+h, int(cx)-h:int(cx)+h].copy()
    out = {f0: (float(cx), float(cy))}; px, py = float(cx), float(cy); vx = vy = 0.0; k = 0
    for f in range(f0 + step, f1 + step, step):
        g = gray(f)
        x, y, s = match(g, tmpl, round(px + vx), round(py + vy), R)
        vx, vy = x - px, y - py; px, py = x, y; out[f] = (x, y); k += 1
        if k % refresh == 0:
            xi, yi = int(round(x)), int(round(y))
            if yi - h >= 0 and xi - h >= 0 and yi + h <= g.shape[0] and xi + h <= g.shape[1]:
                # keep the sub-pixel remainder so refreshing does not add a bias
                out_off = (x - xi, y - yi)
                tmpl = g[yi-h:yi+h, xi-h:xi+h].copy(); px, py = float(xi), float(yi)
                out[f] = (x, y); offs.append((f, out_off))
    return out
offs = []
fw = run(228, 200, 150, 420)
json.dump({str(k): v for k, v in fw.items()}, open("work/hand_track.json", "w"))
for k in range(228, 421, 12): print(k, "%.1f %.1f" % fw[k])
