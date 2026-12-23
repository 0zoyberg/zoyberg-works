"""All sound synthesised with numpy: 15 s, 48 kHz, stereo. Everything wraps around, so the loop has no seam."""
import sys, math, wave, subprocess, re
import numpy as np
sys.path.insert(0, 'src')
from motion import T0, REST, TUG, lean, smooth
SR, D = 48000, 15
N = SR * D
t = np.arange(N) / SR
rg = np.random.default_rng(4)
mix = np.zeros((N, 2)); stems = {}


def put(name, sig, at=0.0, pan=0.0, gain=1.0):
    """Adds a mono signal, wrapped around the end of the loop. pan -1 left .. 1 right."""
    b = stems.setdefault(name, np.zeros((N, 2)))
    i = (int(round(at * SR)) + np.arange(len(sig))) % N
    a = (pan + 1) * math.pi / 4
    np.add.at(b[:, 0], i, sig * gain * math.cos(a)); np.add.at(b[:, 1], i, sig * gain * math.sin(a))


def band(lo, hi, tilt=1.0, seed=0, n=N):
    """Circular noise between lo and hi Hz with a 1/f^tilt amplitude slope, peak-normalised by std."""
    r = np.random.default_rng(seed); f = np.fft.rfftfreq(n, 1 / SR); F = np.maximum(f, 1)
    A = F ** (-tilt) / (1 + (lo / F) ** 4) / (1 + (F / hi) ** 4)
    x = np.fft.irfft(A * np.exp(2j * np.pi * r.random(len(f))), n); return x / x.std()


def ss(a, b, x):
    x = np.clip((x - a) / (b - a), 0, 1); return x * x * (3 - 2 * x)


def slow(seed, k=9):
    """Loopable slow modulation 0..1."""
    r = np.random.default_rng(seed); x = sum(np.sin(2 * np.pi * j * t / D + r.uniform(0, 6.3)) / j ** .7 for j in range(1, k))
    return (x - x.min()) / np.ptp(x)


# ---------------------------------------------------------------- quiet square
for ch, sd in ((-1, 1), (1, 2)):
    put('ambience', band(60, 1500, .9, sd) * (.6 + .4 * slow(sd)), pan=ch * .8, gain=.010)                 # air
    put('ambience', band(1800, 6000, .3, 10 + sd) * (.3 + .7 * slow(20 + sd)), pan=ch * .8, gain=.0016)     # leaves
    syl = np.clip(band(2, 6, 0, 30 + sd), 0, 3)
    put('ambience', band(220, 1100, .7, 40 + sd) * syl * slow(50 + sd), pan=ch * .5, gain=.0032)            # far voices
for at, f, p in ((1.1, 3900, .6), (1.45, 4200, .6), (3.75, 3500, -.5), (4.05, 3700, -.5), (10.7, 4100, .3), (13.1, 3800, -.7), (13.4, 4000, -.7)):
    u = np.arange(int(.09 * SR)) / SR                                                                      # sparrows
    put('ambience', np.sin(2 * np.pi * (f * u + 6000 * np.sin(2 * np.pi * 22 * u) / (2 * np.pi * 22) * .12)) * np.sin(np.pi * u / .09) ** 2, at, p, .006)

# ---------------------------------------------------------------- crane motor and creaking stone
pull = ss(.35, .9, t) * (1 - ss(2.75, 3.25, t)); tug = ss(4.55, 4.75, t) * (1 - ss(5.5, 5.6, t))
rpm = 26 + 7 * ss(.4, 1.4, t) * (1 - ss(2.6, 3.2, t)) + 15 * ss(4.55, 5.5, t)
ph = 2 * np.pi * np.cumsum(rpm + .5 * band(1, 6, 0, 60)) / SR
eng = sum(np.sin(ph * h + h * h) * a for h, a in ((1, .5), (2, 1), (3, .55), (4, .8), (6, .5), (8, .34), (12, .2), (16, .12)))
eng = np.tanh(eng * .8) + .25 * band(300, 2600, .6, 61) * (.5 + .5 * np.sin(ph * 2)) ** 2
whine = np.sin(ph * 23.7) * .06 + np.sin(ph * 47.4) * .025
put('motor', (eng + whine) * (pull * .8 + tug * 1.1), pan=-.62, gain=.060)


def creak(t0, t1, rate, gain, seed, f0=1.0, pan=.15):
    """Stick-slip: irregular small cracks ringing through stone-like resonances."""
    r = np.random.default_rng(seed); u = np.arange(int(.12 * SR)) / SR; at = t0
    while at < t1:
        q = (at - t0) / (t1 - t0)
        g = math.sin(math.pi * min(max(q, .03), .97)) ** .6 * r.uniform(.4, 1)
        s = sum(np.sin(2 * np.pi * f * f0 * r.uniform(.96, 1.04) * u + r.uniform(0, 6)) * np.exp(-u * dd) * a
                for f, dd, a in ((95, 32, 1.), (210, 45, .9), (390, 60, .7), (730, 85, .5), (1250, 130, .25)))
        put('creak', s * np.minimum(u / .0015, 1), at, pan + r.uniform(-.1, .1), gain * g)
        at += r.exponential(1 / (rate * (.45 + 1.1 * abs(math.sin(7 * q + seed))))) + .012


creak(.7, 3.1, 15, .050, 1); creak(1.2, 2.9, 6, .070, 2, .7); creak(4.65, 5.58, 26, .080, 3, 1.15); creak(4.8, 5.58, 11, .10, 4, .75)

# ---------------------------------------------------------------- T0: cable twang + the BOING, both start on the same sample
n = int(4.2 * SR); u = np.arange(n) / SR
tw = sum(np.sin(2 * np.pi * (f * u + f * .10 * (1 - np.exp(-u * 9)) / 9)) * np.exp(-u * (2.6 + .5 * i)) / (1 + .35 * i)
         for i, f in enumerate((164, 331, 502, 681, 868, 1066, 1276, 1500, 1740)))
snap = band(900, 9000, .3, 70, n) * np.exp(-u * 70)
put('twang', tw * .5 + snap * .8, T0, -.45, .22)

w = 2 * math.pi * 1.1; k = .085 * w
n = int((12.2 - T0) * SR); d = np.arange(n) / SR
osc = np.exp(-k * d) * (np.cos(w * d) + k / w * np.sin(w * d))                # lean(t) - REST, normalised: +1 at T0
vel = np.abs(np.gradient(osc, 1 / SR)) / w                                    # speed of the tower, 0 at the turning points
f = 96 * 2 ** (.62 * osc)                                                     # pitch bends with the lean itself
p = 2 * np.pi * np.cumsum(f) / SR
flut = 1 + .42 * np.sin(2 * np.pi * 11 * 1.1 * d) * np.exp(-d * .7)           # fast door-stop flutter
body = np.zeros(n)
for h, a, dd in ((1, 1., 0), (2, .95, .25), (3.02, .75, .6), (4.07, .6, .9), (5.15, .46, 1.3), (6.3, .36, 1.8), (7.6, .26, 2.4), (9.1, .2, 3.1), (11.2, .14, 4.)):
    body += a * np.sin(p * h + .8 * np.sin(p * .5) * np.exp(-d)) * np.exp(-d * dd)
env = np.exp(-k * 1.25 * d) * (.30 + .85 * np.minimum(vel + .55 * np.exp(-d * 4), 1.1)) * np.minimum(d / .002, 1) * (1 - ss(5.6, 6.6, d))
boing = np.tanh(1.5 * body * flut * env * .62)
put('boing', boing, T0, .12, .52)
put('boing', np.roll(boing, 420) * np.minimum(d / .01, 1), T0, -.5, .13); put('boing', np.roll(boing, 610) * np.minimum(d / .013, 1), T0, .7, .13)
put('whoosh', band(120, 900, .8, 80, n) * (vel * np.exp(-k * .3 * d)) ** 2 * (1 - ss(5.6, 6.6, d)), T0, .2, .055)
for i in range(16):                                                           # wings leaving the belfry
    u = np.arange(int(1.1 * SR)) / SR
    put('wings', band(700, 5000, .5, 90 + i, len(u)) * np.clip(np.sin(2 * np.pi * rg.uniform(8, 10) * u + i), 0, 1) ** 3 * np.sin(np.pi * u / 1.1) ** 2,
        T0 + .1 + .07 * i, rg.uniform(-.2, .7), .008)

# ---------------------------------------------------------------- bells
PART = ((.5, .55, .5), (1., .9, .9), (1.19, .8, 1.1), (1.5, .4, 1.5), (2., 1., 1.7), (2.51, .5, 2.6), (3.01, .45, 3.4), (4.1, .3, 5.), (5.4, .2, 8.), (6.8, .12, 12.))
NOTE = (311, 370, 415, 494, 554, 622, 740)


def bell(f0, at, gain, pan, bright=1.0, dur=5.0):
    u = np.arange(int(dur * SR)) / SR
    s = sum(a * (bright ** i) * np.exp(-u * dd) * (np.sin(2 * np.pi * f0 * r * u) + .5 * np.sin(2 * np.pi * f0 * r * 1.0022 * u + 1)) for i, (r, a, dd) in enumerate(PART))
    s += bright * band(2500, 9000, 0, int(f0), len(u)) * np.exp(-u * 160) * .5
    put('bells', s * np.minimum(u / .0008, 1) * (1 - ss(dur - .5, dur, u)), at, pan, gain)


turns = []
for m in range(1, 13):
    at = T0 + m / 2.2
    if at > 11.7:
        break
    g = math.exp(-k * (at - T0)); turns.append(round(at, 2))
    for j in range(4 if m < 5 else 3 if m < 8 else 2):
        i = (m * 3 + j * 2) % 7
        bell(NOTE[i], at + [0, .035, .085, .15][j] + rg.uniform(0, .015), .095 * g ** .8 * (1 - .12 * j), .15 + .12 * (i - 3) / 3 + (.1 if m % 2 else -.1), .97, 4)
bell(NOTE[0], 12.6, .022, .12, .72, 5.0)                                      # the last soft one
# ---------------------------------------------------------------- hook finds the ring again
u = np.arange(int(.9 * SR)) / SR
for at, g in ((14.6, 1.), (14.675, .35)):
    s = sum(np.sin(2 * np.pi * f * u) * np.exp(-u * dd) * a for f, dd, a in ((1130, 9, .6), (1870, 11, 1.), (2960, 15, .8), (4310, 24, .5), (6200, 40, .3)))
    put('clink', s * np.minimum(u / .0005, 1), at, -.12, .042 * g)

# ---------------------------------------------------------------- open-air echo off the square, circular
n = N; ir = np.zeros((N, 2)); u = np.arange(int(1.5 * SR)) / SR
for c in (0, 1):
    e = np.random.default_rng(200 + c).standard_normal(len(u)) * np.exp(-u * 5.2) * (u > .018)
    F = np.fft.rfft(e); fr = np.fft.rfftfreq(len(u), 1 / SR); e = np.fft.irfft(F / (1 + (fr / 3800) ** 2) * (fr > 90), len(u))
    ir[:len(u), c] = e / np.sqrt((e ** 2).sum())
wet = {'boing': .16, 'bells': .30, 'twang': .25, 'creak': .14, 'clink': .22, 'motor': .07, 'wings': .2}
for nme, b in stems.items():
    mix += b
    if nme in wet:
        mix += wet[nme] * np.fft.irfft(np.fft.rfft(b, axis=0) * np.fft.rfft(ir, axis=0), N, axis=0)


def write(x, path):
    with wave.open(path, 'wb') as f:
        f.setnchannels(2); f.setsampwidth(2); f.setframerate(SR)
        r = np.random.default_rng(0).uniform(-.5, .5, x.shape) + np.random.default_rng(1).uniform(-.5, .5, x.shape)
        f.writeframes((np.clip(x * 32767 + r, -32768, 32767)).astype('<i2').tobytes())


def limit(x, c=.80):                                                         # smooth circular peak limiter
    pk = np.abs(x).max(1); q = int(.004 * SR)
    from numpy.lib.stride_tricks import sliding_window_view as sw
    e = sw(np.concatenate([pk[-q:], pk, pk[:q]]), 2 * q + 1).max(1)
    g = np.minimum(1, c / np.maximum(e, 1e-9)); K = np.hanning(2 * q + 1); K /= K.sum()
    g = np.convolve(np.concatenate([g[-q:], g, g[:q]]), K, 'valid')
    return x * g[:, None]


def lufs(path):
    o = subprocess.run(['ffmpeg', '-hide_banner', '-i', path, '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True).stderr
    o = o[o.rindex('Summary'):]
    return float(re.search(r'I:\s+(-?[\d.]+) LUFS', o)[1]), float(re.search(r'Peak:\s+(-?[\d.]+) dBFS', o)[1])


g = .5
for _ in range(6):
    y = limit(mix * g); write(y, 'out/sound.wav'); I, P = lufs('out/sound.wav')
    if abs(I + 16) < .15: break
    g *= 10 ** ((-16 - I) / 20)
rms = lambda a, b: 20 * np.log10(np.sqrt((y[int(a * SR):int(b * SR)] ** 2).mean()) + 1e-9)
print(f'loudness {I} LUFS, true peak {P} dBFS, gain {g:.2f}')
print('RMS dB  pull 1-3s %.1f | silence 3.4-4.5s %.1f | tug %.1f | boing first 0.5 s %.1f | 6-8 s %.1f | 12.6 bell %.1f | clink %.1f' %
      tuple(rms(*w) for w in ((1, 3), (3.4, 4.5), (4.7, 5.55), (5.6, 6.1), (6, 8), (12.6, 13), (14.6, 14.75))))
pk = max(range(0, N - 4800, 1200), key=lambda i: (y[i:i + 4800] ** 2).mean()); print('loudest 0.1 s starts at %.2f s' % (pk / SR))
s6 = lambda b: 20 * np.log10(np.sqrt((b[int(5.6 * SR):int(6.6 * SR)] ** 2).mean()) + 1e-9)
print('stem levels in the first second after T0:', {q: round(float(s6(stems[q])), 1) for q in ('boing', 'twang', 'bells', 'whoosh', 'wings')})
on = np.abs(mix - 0).max(1); a = int(T0 * SR); print('level jump at T0: 5 ms before %.4f, 5 ms after %.4f' % (np.abs(stems['boing'] + stems['twang'])[a - 240:a].max(), np.abs(stems['boing'] + stems['twang'])[a:a + 240].max()))
print('loop seam step %.5f, typical sample step %.5f' % (np.abs(y[0] - y[-1]).max(), np.abs(np.diff(y, axis=0)).mean() * 3), '| bell turns', turns)
