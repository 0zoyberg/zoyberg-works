"""Synthesised sound for fridge-307. Timing comes from setup.py frames (24 fps, 276 frames). Usage: python sound.py out.wav"""
import numpy as np, wave, sys
SR, FPS, N = 48000, 24, 276
L = int(N / FPS * SR); rng = np.random.default_rng(7); out = np.zeros((L, 2)); T = np.arange(L) / SR
def band(x, lo, hi):
    F = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(F / (1 + (lo / np.maximum(f, 1)) ** 4) / (1 + (f / hi) ** 4), len(x))
def noise(d, lo, hi):
    x = band(rng.standard_normal(int(d * SR)), lo, hi); return x / np.abs(x).max()
def put(x, frame, g, pan=0.0):
    i = int((frame - 1) / FPS * SR); x = x[:max(0, L - i)]
    out[i:i + len(x), 0] += x * g * (1 - pan) ** .5; out[i:i + len(x), 1] += x * g * (1 + pan) ** .5
def dec(d, tau, att=.002):
    t = np.arange(int(d * SR)) / SR; return np.minimum(t / att, 1) * np.exp(-t / tau)
def swell(d, p=1.0):
    return np.sin(np.pi * np.linspace(0, 1, int(d * SR))) ** p
def tone(d, f, tau):
    return np.sin(2 * np.pi * f * np.arange(int(d * SR)) / SR) * dec(d, tau)
# hum: whole number of cycles over the clip, so the loop has no seam
hum = sum(a * np.sin(2 * np.pi * round(f * L / SR) / (L / SR) * T + p) for f, a, p in ((60, 1, 0), (120, .7, 1), (180, .25, 2), (240, .12, .5)))
air = band(rng.standard_normal(L), 150, 1800); air /= np.abs(air).max()
op = np.interp(T * FPS + 1, [1, 6, 14, 38, 236, 252, 276], [1, 1, .75, .6, .6, 1, 1])     # muffled and louder inside when shut
out += ((hum * .035 + air * .02) * op)[:, None]
# door seal peels, opens
put(noise(.22, 300, 2500) * dec(.22, .07, .02), 2, .35, .2); put(tone(.2, 85, .05), 2, .35, .2)
put(noise(1.0, 200, 900) * swell(1.0, 1.5), 18, .07, .2)
for k, f in enumerate((24, 28, 31)): put(tone(.15, 2900 + 330 * k, .035), f, .025, .5)          # bottles in the door
put(noise(.03, 1500, 9000) * dec(.03, .004), 8, .35); put(tone(.08, 1400, .012), 8, .12)         # lamp switch
# paw: soft pad on glass
def pad(f, g):
    put(tone(.16, 120, .03), f, g); put(noise(.09, 300, 1600) * dec(.09, .02, .004), f, g * .45); put(tone(.2, 870, .03), f, g * .1)
pad(92, .30); pad(126, .42); pad(142, .46); pad(160, .36)
put(tone(.35, 2300, .09), 143, .035, .3)                                                     # the jar answers
for k in range(4): put(noise(.02, 2500, 9000) * dec(.02, .004), 165 + 1.1 * k, .10)           # claws on china
# ham: wet pull, slide, sag over the edge
w = noise(1.3, 350, 2600) * swell(1.3, .8) * (.55 + .45 * np.abs(band(rng.standard_normal(int(1.3 * SR)), 1, 14) * 6).clip(0, 1)); put(w, 171, .22, -.1)
put(tone(.25, 640, .04), 182, .05); put(noise(.12, 200, 1200) * dec(.12, .03), 203, .28, -.2)
# door closes
put(noise(1.0, 150, 800) * swell(1.0, 1.5), 230, .08, .2)
for k, f in enumerate((246, 251.4)): put(tone(.18, 2800 + 400 * k, .04), f, .03, .5)
put(tone(.45, 62, .11), 251, .85); put(noise(.25, 100, 900) * dec(.25, .05), 251, .45); put(noise(.02, 1500, 8000) * dec(.02, .004), 250, .2)
out *= .84 / np.abs(out).max()
with wave.open(sys.argv[1], "wb") as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((out * 32767).astype("<i2").tobytes())
e = out.mean(1); print("sec", L / SR, "seam", round(abs(e[0] - e[-1]), 4))
for f in (4, 8, 60, 92, 126, 142, 165, 185, 203, 251, 270):
    i = int((f - 1) / FPS * SR); print(f, round(20 * np.log10(np.sqrt((e[i:i + 4800] ** 2).mean())), 1), "dB")
