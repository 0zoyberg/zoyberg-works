"""Slosh frequency and damping from an impulse run: centre-of-mass x(t) after the pulse.
usage: analyze_slosh.py run.json [t_start]"""
import sys, json, numpy as np
def analyze(path, t_start=0.2):
    d = json.load(open(path)); tr = d["trace"]
    t = np.array(tr["t"]); x = np.array(tr["comx"])
    m = t >= t_start
    t, x = t[m], x[m] - np.mean(x[m])
    # frequency: FFT peak with zero padding + parabolic interpolation
    n = 16 * len(x); X = np.abs(np.fft.rfft(x * np.hanning(len(x)), n)); fr = np.fft.rfftfreq(n, t[1] - t[0])
    k = np.argmax(X[5:]) + 5
    f_fft = fr[k]
    # extrema of both signs after removing a one-period moving average (drift)
    per = max(3, int(round(1.0 / (f_fft * (t[1] - t[0])))))
    xs = x - np.convolve(x, np.ones(per) / per, mode="same")
    ext = [i for i in range(per // 2, len(xs) - per // 2 - 1) if (xs[i] - xs[i-1]) * (xs[i+1] - xs[i]) <= 0 and abs(xs[i]) > 0]
    ext = [i for j, i in enumerate(ext) if j == 0 or i - ext[j-1] > per // 4]
    amps = np.abs(xs[ext])
    amps = amps[:8]                     # first 4 cycles: before the motion drops under one cell
    f_zc = 0.5 * (len(ext[:8]) - 1) / (t[ext[:8][-1]] - t[ext[0]]) if len(ext) > 2 else float("nan")
    dec = float(2 * np.mean(np.log(amps[:-1] / amps[1:]))) if len(amps) > 2 else float("nan")
    return dict(f_fft=float(f_fft), f_zc=float(f_zc), f_analytic=d["slosh_freq_analytic_hz"], log_decrement=dec,
                zeta=dec / (2 * np.pi), Q=np.pi / dec if dec > 0 else float("inf"), peaks_mm=[round(float(a) * 1000, 3) for a in amps],
                com_before_pulse_mm=float(np.max(np.abs(np.array(tr["comx"])[np.array(tr["t"]) < 0.1])) * 1000),
                cell_mm=d["grid"]["cell_m"] * 1000, wall_s=d["wall_seconds"], frames=d["frames"], vol=(d["volume_measured_frame2_ml"], d["volume_end_total_ml"]))
if __name__ == "__main__":
    r = analyze(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 0.2)
    print(json.dumps(r, indent=1))
