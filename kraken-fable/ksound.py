# ksound.py — soundtrack for the build replay, synthesised from scratch with numpy (no samples, no downloaded audio).
# Blender -b --factory-startup --python ksound.py      -> replay/replay_audio.wav  (24 s, stereo, 44.1 kHz)
# 100 BPM: one beat = 0.6 s, the kraken's heartbeat (1.2 s) = two beats. Reads replay/info.json for the blob and sucker timings.
import os, json, wave
import numpy as np
W = os.path.expanduser("~/zoyberg-work/kraken-fable"); OUT = os.path.join(W, "replay")
info = json.load(open(os.path.join(OUT, "info.json"))); FR = info["frames"]; ST = info["stages"]
SR = 44100; DUR = 24.0; NS = int(SR * DUR); rng = np.random.default_rng(7)
dry = np.zeros((NS, 2)); wet = np.zeros((NS, 2))
def put(bus, sig, t0, gain=1.0, pan=0.0):
    i = int(t0 * SR)
    if i >= NS: return
    sig = sig[:NS - i]; l = gain * math_cos(pan); rr = gain * math_sin(pan)
    bus[i:i + len(sig), 0] += sig * l; bus[i:i + len(sig), 1] += sig * rr
def math_cos(p): return float(np.cos((p + 1) * np.pi / 4))
def math_sin(p): return float(np.sin((p + 1) * np.pi / 4))
def tt(d): return np.arange(int(d * SR)) / SR
def note(n): return 440.0 * 2 ** ((n - 69) / 12.0)                      # midi -> Hz
def fft_filter(x, lo=0.0, hi=1e9):
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR)
    g = 1 / (1 + (f / max(hi, 1)) ** 6) * (1 - 1 / (1 + (f / max(lo, 1e-3)) ** 6)) if lo > 0 else 1 / (1 + (f / hi) ** 6)
    return np.fft.irfft(X * g, len(x))
def pluck(f, d=0.35, bright=0.3):
    t = tt(d); return (np.sin(2 * np.pi * f * t) + bright * np.sin(2 * np.pi * 4 * f * t) * np.exp(-t * 40)) * np.exp(-t * 11) * np.minimum(1, t * 800)
def kick(d=0.32, f0=125.0, f1=44.0):
    t = tt(d); fr = f1 + (f0 - f1) * np.exp(-t * 28); return np.sin(2 * np.pi * np.cumsum(fr) / SR) * np.exp(-t * 9) * np.minimum(1, t * 1500)
def hat(d=0.05): t = tt(d); return fft_filter(rng.standard_normal(len(t)), lo=7000) * np.exp(-t * 90)
def pad(notes, d, cut=1400.0, att=0.6, rel=0.8):
    t = tt(d); s = np.zeros(len(t))
    for n in notes:
        for det in (-0.07, 0.06):
            f = note(n + det)
            for h in range(1, 7): s += np.sin(2 * np.pi * f * h * t + rng.uniform(0, 6.28)) / h
    env = np.minimum(1, t / att) * np.minimum(1, (d - t) / rel)
    return fft_filter(s, hi=cut) * env / (len(notes) * 2)
def sweep_noise(d, f0, f1, q=0.35):
    n = int(d * SR); x = rng.standard_normal(n); y = np.zeros(n + 4096); B = 2048; win = np.hanning(B)
    for i in range(0, n - B, B // 2):
        fc = f0 * (f1 / f0) ** (i / n); X = np.fft.rfft(x[i:i + B] * win); f = np.fft.rfftfreq(B, 1 / SR)
        y[i:i + B] += np.fft.irfft(X * np.exp(-((np.log2(np.maximum(f, 1) / fc)) / q) ** 2), B) * win
    return y[:n]

T = {k: (v[0] / 24.0, v[1] / 24.0) for k, v in ST.items()}
PENTA = [62, 65, 67, 69, 72, 74, 77, 79, 81, 84]                        # D minor pentatonic, two octaves
# 1. blobs: one marimba note per blob, climbing the scale
prev = 0; k = 0
for f, c in enumerate(FR[:ST["blobs"][1]]):
    for j in range(min(3, c["blobs"] - prev)):
        put(wet, pluck(note(PENTA[(k // 4) % len(PENTA)]), 0.3), f / 24.0 + j * 0.012, 0.16, rng.uniform(-0.6, 0.6)); k += 1
    prev = c["blobs"]
# 2. shape: low morph swell and the first chord
t = tt(4.6); put(dry, np.sin(2 * np.pi * np.cumsum(55 + 40 * t / 4.6) / SR) * np.minimum(1, t / 2.5) * np.minimum(1, (4.6 - t) / 0.4), T["shape"][0], 0.13)
put(dry, sweep_noise(4.5, 180, 900) * np.linspace(0, 1, int(4.5 * SR)) ** 2, T["shape"][0], 0.05)
put(wet, pad([50, 57, 62, 65], 5.2), T["shape"][0], 0.20)             # Dm
# 3. detail: beat comes in, a tick for every sucker
BEAT = 0.6; GRID0 = 0.2
beats = [GRID0 + BEAT * i for i in range(40) if GRID0 + BEAT * i < DUR]
for b in beats:
    if T["detail"][0] <= b < T["glow"][0]: put(dry, kick(), b, 0.55)
    if T["detail"][0] + 3.0 <= b < T["glow"][0]:
        for o in (0.0, 0.3): put(dry, hat(), b + o, 0.10 if o else 0.06, 0.25)
    if T["detail"][0] <= b < T["paint"][0]:
        tb = tt(0.5); put(dry, fft_filter(np.sign(np.sin(2 * np.pi * note(38) * tb)) * np.exp(-tb * 5), hi=260), b, 0.20)
prev = 0
for f, c in enumerate(FR):
    d = c["suckers"] - prev; prev = c["suckers"]
    for j in range(min(4, max(0, d))):
        tk = tt(0.03); put(wet, np.sin(2 * np.pi * rng.uniform(2200, 4200) * tk) * np.exp(-tk * 160), f / 24.0 + j * 0.009, 0.045, rng.uniform(-0.9, 0.9))
put(wet, pad([50, 57, 62, 65, 69], 6.4, cut=1900), T["detail"][0] - 0.2, 0.20)
# 4. paint: whoosh top-down, chords Bb -> C, riser
put(dry, sweep_noise(3.0, 6000, 400) * np.hanning(int(3.0 * SR)), T["paint"][0], 0.16, -0.1)
put(wet, pad([46, 53, 58, 62, 65], 2.1, cut=2200, att=0.3, rel=0.4), T["paint"][0] - 0.1, 0.22)   # Bb
put(wet, pad([48, 55, 60, 64, 67], 1.5, cut=2600, att=0.3, rel=0.2), T["paint"][0] + 1.7, 0.22)   # C
for b in beats:
    if T["paint"][0] <= b < T["paint"][1]:
        tb = tt(0.5); nn = 34 if b < T["paint"][0] + 1.7 else 36
        put(dry, fft_filter(np.sign(np.sin(2 * np.pi * note(nn) * tb)) * np.exp(-tb * 5), hi=260), b, 0.20)
rs = tt(1.2); put(dry, sweep_noise(1.2, 800, 9000) * (rs / 1.2) ** 3, T["glow"][0] - 1.2, 0.20)
# 5. glow on: impact, shimmer rising while the light runs from the mantle to the tips
ti = tt(2.2); put(dry, np.sin(2 * np.pi * np.cumsum(38 + 30 * np.exp(-ti * 6)) / SR) * np.exp(-ti * 2.2), T["glow"][0], 0.85)
put(wet, pad([50, 57, 62, 65, 69, 76], 7.2, cut=4200, att=0.02, rel=1.2), T["glow"][0], 0.34)        # Dm add9, held to the end
for i, n in enumerate([74, 77, 81, 84, 86, 89, 93, 96]): put(wet, pluck(note(n), 0.5, 0.5), T["glow"][0] + 0.25 + i * 0.2, 0.10, (-1) ** i * 0.5)
# 6. turntable: heartbeat (lub-dub every 1.2 s, in step with the glow pulse) and an arpeggio
for b in beats[::2]:
    if b >= T["turn"][0] - 0.3:
        put(dry, kick(0.36, 105, 40), b, 0.80); put(dry, kick(0.30, 95, 42), b + 0.31, 0.55)
ARP = [74, 77, 81, 88, 81, 77]
i = 0; ta = T["turn"][0] + 0.2 - 0.15
while ta < DUR - 0.5:
    put(wet, pluck(note(ARP[i % len(ARP)]), 0.4, 0.35), ta, 0.11, 0.6 * np.sin(i * 1.3)); i += 1; ta += 0.15
for b in beats:
    if b >= T["turn"][0]:
        for o in (0.0, 0.3): put(dry, hat(), b + o, 0.07, 0.3)
# reverb for the wet bus: convolution with a decaying noise tail
ir_t = tt(2.0); mix = dry.copy()
for ch in range(2):
    ir = rng.standard_normal(len(ir_t)) * np.exp(-ir_t * 3.2); ir = fft_filter(ir, lo=250, hi=7000); ir /= np.sqrt((ir ** 2).sum())
    n = NS + len(ir) - 1; tail = np.fft.irfft(np.fft.rfft(wet[:, ch], n) * np.fft.rfft(ir, n), n)[:NS]
    mix[:, ch] += wet[:, ch] * 0.85 + tail * 0.45
fade = np.ones(NS); nf = int(0.7 * SR); fade[-nf:] = np.linspace(1, 0, nf) ** 1.5; fin = int(0.02 * SR); fade[:fin] = np.linspace(0, 1, fin)
mix *= fade[:, None]; mix = np.tanh(mix * 1.5 / np.abs(mix).max() * 1.6) ; mix *= 0.89 / np.abs(mix).max()
w = wave.open(os.path.join(OUT, "replay_audio.wav"), "wb"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
w.writeframes((mix * 32767).astype("<i2").tobytes()); w.close()
print("SOUND DONE rms", float(np.sqrt((mix ** 2).mean())))
