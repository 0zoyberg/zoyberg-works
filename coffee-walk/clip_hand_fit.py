"""Fit the tracked hand motion (work/hand_track.json): trend + harmonics of the step frequency.
Gives displacement and acceleration amplitudes of the carried cup in real units.
Assumptions (stated in data/clip.json): slow-motion factor 4 (120 fps), step period 75 file frames,
scale from the mug width (9.8 cm outer) 12.2 -> 13.3 px/cm between frames 228 and 420."""
import json, sys, numpy as np
FPS_REAL = 120.0; PERIOD = 75.0
tr = {int(k): v for k, v in json.load(open("work/hand_track.json")).items()}
fr = np.array(sorted(tr)); x = np.array([tr[f][0] for f in fr]); y = np.array([tr[f][1] for f in fr])
scale = 12.2 + (13.3 - 12.2) * (fr - 228) / 192.0          # px per cm
t = (fr - fr[0]) / FPS_REAL                                  # real seconds
w = 2 * np.pi / (PERIOD / FPS_REAL)                          # rad/s real, step frequency
# convert to cm: integrate px displacement with the local scale
xc = np.concatenate([[0], np.cumsum(np.diff(x) / scale[1:])]); yc = np.concatenate([[0], np.cumsum(np.diff(y) / scale[1:])])
def fit(sig, deg, nh=2):
    cols = [t ** d for d in range(deg + 1)]
    for k in range(1, nh + 1): cols += [np.cos(k * w * t), np.sin(k * w * t)]
    A = np.stack(cols, 1); c, *_ = np.linalg.lstsq(A, sig, rcond=None)
    res = sig - A @ c
    out = {"resid_rms_cm": float(res.std())}
    for k in range(1, nh + 1):
        a, b = c[deg + 1 + 2 * (k - 1)], c[deg + 2 + 2 * (k - 1)]
        amp = float(np.hypot(a, b))
        out[f"h{k}"] = dict(disp_mm=10 * amp, acc_ms2=amp / 100 * (k * w) ** 2, phase_deg=float(np.degrees(np.arctan2(-b, a))))
    out["speed_cm_s"] = float(c[1]) if deg >= 1 else 0.0
    return out
res = {}
for name, sig in (("forward_x", xc), ("vertical_y", yc)):
    for deg in (2, 3):
        r = fit(sig, deg); res[f"{name}_poly{deg}"] = r
        print(name, "poly", deg, "| mean speed %.1f cm/s" % r["speed_cm_s"], "| h1: %.1f mm, %.2f m/s2" % (r["h1"]["disp_mm"], r["h1"]["acc_ms2"]),
              "| h2: %.1f mm, %.2f m/s2" % (r["h2"]["disp_mm"], r["h2"]["acc_ms2"]), "| resid %.2f mm" % (10 * r["resid_rms_cm"]))
# direct acceleration: local quadratic fits (window 41 frames = 0.34 s real)
def local_acc(sig, half=20):
    out = np.full(len(sig), np.nan)
    for i in range(half, len(sig) - half):
        tt = t[i - half:i + half + 1] - t[i]; c = np.polyfit(tt, sig[i - half:i + half + 1], 2); out[i] = 2 * c[0] / 100.0
    return out
ax = local_acc(xc); ay = local_acc(yc)
print("direct forward acc m/s2: min %.2f max %.2f rms %.2f" % (np.nanmin(ax), np.nanmax(ax), np.sqrt(np.nanmean(ax ** 2))))
print("direct vertical acc m/s2 (image down positive): min %.2f max %.2f rms %.2f" % (np.nanmin(ay), np.nanmax(ay), np.sqrt(np.nanmean(ay ** 2))))
print("mean forward speed over window: %.2f m/s" % ((xc[-1] - xc[0]) / 100 / (t[-1] - t[0])))
for f in range(240, 411, 10):
    i = f - fr[0]; print(f"  f{f}: ax={ax[i]:+.2f} ay={ay[i]:+.2f} m/s2  vx={(xc[i+5]-xc[i-5])/100/(t[i+5]-t[i-5]):.2f} m/s")
res["direct"] = dict(frames=fr.tolist(), ax=[None if np.isnan(v) else round(float(v), 3) for v in ax], ay=[None if np.isnan(v) else round(float(v), 3) for v in ay])
res["mean_speed_mps"] = float((xc[-1] - xc[0]) / 100 / (t[-1] - t[0]))
json.dump(res, open("work/hand_fit.json", "w"))
