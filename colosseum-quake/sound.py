# Synthesised sound for the video (numpy only, no samples downloaded):
#   .venv/bin/python sound.py out/audio.wav
# - low rumble = filtered noise whose loudness follows the ground-motion envelope of the run on screen
# - stone impacts = short thuds triggered by the impact events logged from the simulation (block speed drops sharply)
# Same idea as ../montazh-kit/2026-12-16-archelon-sound-v2.py (everything from filtered noise and sines).
import json, sys, wave
import numpy as np

SR, FPS = 48000, 30
TL = json.load(open("out/timeline.json"))
N_GRID, N_MAIN, N_ORBIT, N_HOLD = 180, 390, 120, 30
TOTAL = N_GRID + N_MAIN + N_ORBIT + N_HOLD
DUR = TOTAL / FPS
N = int(SR * DUR)
rng = np.random.default_rng(1349)


def band_noise(n, lo, hi):
    spec = np.fft.rfft(rng.standard_normal(n))
    f = np.fft.rfftfreq(n, 1 / SR)
    spec *= np.exp(-0.5 * (np.log(np.maximum(f, 1.0) / np.sqrt(lo * hi)) / np.log(np.sqrt(hi / lo))) ** 2)
    x = np.fft.irfft(spec, n)
    return x / np.abs(x).max()


def per_frame_to_audio(vals):
    t = np.arange(N) / SR * FPS
    return np.interp(t, np.arange(len(vals)), vals)


# envelope and impacts per video frame
env = np.zeros(TOTAL)
imp = np.zeros(TOTAL)
cells = TL["cells"]
env[:N_GRID] = 0.55 * np.mean([c["env"] for c in cells], axis=0)
imp[:N_GRID] = 0.25 * np.sum([c["impact"] for c in cells], axis=0)
m = TL["main"]
env[N_GRID:N_GRID + N_MAIN] = m["env"]
imp[N_GRID:N_GRID + N_MAIN] = m["impact"]
k = 5
env_s = np.convolve(env, np.ones(k) / k, mode="same")
e = per_frame_to_audio(env_s)

rumble = band_noise(N, 28, 110) * e ** 0.8 * 0.9                      # felt on speakers with bass
body = band_noise(N, 110, 420) * e ** 1.1 * 0.45                      # audible on a phone
rattle = band_noise(N, 700, 3500) * e ** 2.0 * 0.06
air = band_noise(N, 150, 900) * 0.006                                 # faint room tone so the end is not dead silence
L = rumble + body + rattle + air
R = L.copy()


def thud(g, bright):
    n = int(SR * 0.7)
    t = np.arange(n) / SR
    f = 62 - 18 * t / 0.7
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9)
    nz = rng.standard_normal(n)
    a = np.exp(-2 * np.pi * (500 + 1500 * bright) / SR)
    lp = np.empty(n)
    acc = 0.0
    for i in range(n):                      # one-pole low-pass
        acc = a * acc + (1 - a) * nz[i]
        lp[i] = acc
    lp = lp / max(1e-9, np.abs(lp).max()) * np.exp(-t * (14 + 10 * bright))
    return (0.8 * s + 0.9 * lp) * g * np.minimum(1, t / 0.003)


imax = max(1e-9, np.percentile(imp[imp > 0], 98)) if (imp > 0).any() else 1.0
n_hits = 0
for j in range(TOTAL):
    if imp[j] <= 0:
        continue
    g = min(1.0, (imp[j] / imax)) ** 0.6
    if g < 0.08:
        continue
    t0 = j / FPS + rng.uniform(0, 1 / FPS)
    s = thud(0.5 * g, rng.uniform(0, 1))
    i = int(t0 * SR)
    jn = min(N, i + len(s))
    pan = rng.uniform(-0.5, 0.5)
    L[i:jn] += s[:jn - i] * (1 - 0.5 * pan)
    R[i:jn] += s[:jn - i] * (1 + 0.5 * pan)
    n_hits += 1

fade = np.ones(N)
fi, fo = int(0.5 * SR), int(1.0 * SR)
fade[:fi] = np.linspace(0, 1, fi)
fade[-fo:] = np.linspace(1, 0, fo)
st = np.stack([L, R], axis=1) * fade[:, None]
st = st / np.abs(st).max() * 0.89
st = np.tanh(st * 1.4) / np.tanh(1.4) * 0.89                          # gentle limiter
with wave.open(sys.argv[1], "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((st * 32767).astype("<i2").tobytes())
print(f"audio {DUR:.2f} s, impact thuds {n_hits}, frames with impacts {(imp > 0).sum()}")
