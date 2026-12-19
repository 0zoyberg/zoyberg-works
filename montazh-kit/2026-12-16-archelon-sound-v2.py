#!/usr/bin/env python3
"""Soft music bed + quiet SFX for the Archelon duel.
usage: sound_v2.py A_events.json B_events.json out.wav [dur]
"""
import sys, json, wave
import numpy as np

AE, BE, OUT = sys.argv[1:4]
DUR = float(sys.argv[4]) if len(sys.argv) > 4 else 30.0
SR = 44100; FPS = 30
N = int(SR * (DUR + 1.5))
L = np.zeros(N, np.float32); R = np.zeros(N, np.float32)
rng = np.random.default_rng(11)

def add(t0, sig, g=1.0, pan=0.0):
    i = int(t0 * SR); j = min(N, i + len(sig))
    if i >= N or j <= i: return
    s = sig[:j - i] * g
    L[i:j] += s * (1 - pan) * 0.5 * 2 ** 0.5 / 2 ** 0.5
    R[i:j] += s * (1 + pan) * 0.5

def hz(m): return 440.0 * 2 ** ((m - 69) / 12)

def pad(m, d):
    n = int(SR * d); t = np.arange(n) / SR; f = hz(m)
    s = sum(np.sin(2 * np.pi * f * (1 + det) * t + ph) / (k + 1) ** 1.6
            for k, (det, ph) in enumerate([(0, 0), (0.003, 1), (-0.003, 2), (1.0, .5), (2.0, 1.3)]))
    a = np.minimum(1, t / 0.9); r = np.minimum(1, (d - t) / 1.0).clip(0)
    return (s * a * r).astype(np.float32)

def pluck(m, d=1.6):
    n = int(SR * d); t = np.arange(n) / SR; f = hz(m)
    s = np.sin(2 * np.pi * f * t) + 0.25 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t * 6)
    return (s * np.exp(-t * 3.2) * np.minimum(1, t / 0.004)).astype(np.float32)

def bell(m, d=3.0):
    n = int(SR * d); t = np.arange(n) / SR; f = hz(m)
    s = np.sin(2 * np.pi * f * t) + 0.4 * np.sin(2 * np.pi * f * 2.76 * t) * np.exp(-t * 2)
    return (s * np.exp(-t * 1.3) * np.minimum(1, t / 0.003)).astype(np.float32)

# --- music: A minor, 84 bpm, Am - F - C - G (one bar each = 2.857 s) ---
BPM = 84; beat = 60 / BPM; bar = 4 * beat
chords = [(57, [57, 60, 64]), (53, [53, 57, 60]), (48, [55, 60, 64]), (55, [55, 59, 62])]
t = 0.0; k = 0
while t < DUR + 1:
    root, ch = chords[k % 4]
    for m in ch: add(t, pad(m, bar + 0.8), 0.045, pan=rng.uniform(-.3, .3))
    add(t, pad(root - 12, bar + 0.8), 0.05)
    if t >= 1.4:  # soft arpeggio in 8ths
        arp = [ch[0] + 12, ch[1] + 12, ch[2] + 12, ch[1] + 12]
        for s in range(8):
            add(t + s * beat / 2, pluck(arp[s % 4]), 0.05 if t < 19 else 0.065, pan=(-.35 if s % 2 else .35))
    t += bar; k += 1
# gentle lift when the animal comes alive (19 s) and on the 360 (21 s)
for i, m in enumerate([81, 84, 88]): add(19.0 + i * 0.12, bell(m), 0.05, pan=(i - 1) * .4)
add(21.0, bell(76, 4), 0.04)

# --- quiet SFX from events ---
def soft_tick(p):
    n = int(SR * 0.06); tt = np.arange(n) / SR
    return (np.sin(2 * np.pi * p * tt) * np.exp(-tt * 70)).astype(np.float32)
def air(d=1.2):
    # soft tonal swell instead of noise
    n = int(SR * d); tt = np.arange(n) / SR
    f = 330 + 160 * (tt / d)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return ((np.sin(ph) + 0.3 * np.sin(2 * ph)) * np.sin(np.linspace(0, np.pi, n)) ** 3).astype(np.float32)
ev = [json.load(open(p))["frames"] for p in (AE, BE)]
for side, fr in enumerate(ev):
    prev = None; prev_st = None; last = -1
    for f, e in enumerate(fr):
        tt = f / FPS
        cur = (e["bones"], e["blobs"], e["strokes"] // 4000, e["paint_layer"])
        if prev is not None and cur != prev and tt - last >= 0.32:
            add(tt, soft_tick(rng.choice([880, 988, 1175])), 0.035, pan=(-.6 if side == 0 else .6)); last = tt
        prev = cur
        if side == 0 and e["stage"] != prev_st:
            if prev_st is not None: add(max(0, tt - 0.5), air(), 0.025)
            prev_st = e["stage"]

# --- simple reverb (FFT convolution with decaying noise) ---
ir_n = int(SR * 1.8); ir = rng.normal(0, 1, ir_n).astype(np.float32) * np.exp(-np.arange(ir_n) / SR * 3.2)
ir /= np.abs(ir).sum() ** 0.5 * 6
def conv(x):
    m = len(x) + ir_n; nfft = 1 << (m - 1).bit_length()
    return np.fft.irfft(np.fft.rfft(x, nfft) * np.fft.rfft(ir, nfft), nfft)[:len(x)].astype(np.float32)
L = L + 0.35 * conv(L); R = R + 0.35 * conv(R)
nS = int(SR * DUR); L, R = L[:nS], R[:nS]
fade = np.ones(nS, np.float32); fl = int(SR * 1.5); fade[-fl:] = np.linspace(1, 0, fl); fade[:int(SR * .3)] = np.linspace(0, 1, int(SR * .3))
L *= fade; R *= fade
pk = max(np.abs(L).max(), np.abs(R).max()); L /= pk / 0.8; R /= pk / 0.8
st = np.stack([L, R], 1)
with wave.open(OUT, "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((st * 32767).astype(np.int16).tobytes())
print("ok", OUT)
