"""Validation numbers: fit a damped sine to the surface tilt (front minus back wall height) after the sideways pulse."""
import json, sys, numpy as np
def fit(path, t_start=0.2):
    d = json.load(open(path)); tr = d["trace"]; t = np.array(tr["t"])
    tilt = (np.array(tr["zf"]) - np.array(tr["zb"])) * 1000.0      # mm
    m = t >= t_start; tt = t[m] - t_start; y = tilt[m] - tilt[m].mean()
    best = None
    for f in np.arange(2.0, 5.0, 0.002):
        for g in (0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.7, 1.0, 1.5):
            e = np.exp(-g * tt); A = np.stack([e * np.cos(2 * np.pi * f * tt), e * np.sin(2 * np.pi * f * tt)], 1)
            c, res, *_ = np.linalg.lstsq(A, y, rcond=None); r = float(((A @ c - y) ** 2).sum())
            if best is None or r < best[0]: best = (r, f, g, float(np.hypot(*c)))
    r, f, g, amp = best
    fa = d["slosh_freq_analytic_hz"]
    pre = tilt[t < 0.1]
    return dict(file=path, f_sim_hz=round(f, 3), f_analytic_hz=round(fa, 3), diff_percent=round(100 * (f - fa) / fa, 1), decay_per_s=g,
                Q=round(float(np.pi * f / g), 1) if g > 0 else None, tilt_amp_mm=round(amp, 2), tilt_before_pulse_mm=round(float(np.abs(pre).max()), 3),
                fit_rms_mm=round(float(np.sqrt(r / len(y))), 3), cell_mm=d["grid"]["cell_m"] * 1000, fps=d["fps"])
if __name__ == "__main__":
    for p in sys.argv[1:]: print(json.dumps(fit(p)))
