"""Step 3 sound, second version (the owner asked for light music and light effects instead of the first, harsh mix).
usage: sound.py preview|final -> work/sound_<mode>.wav (48 kHz stereo, about -16 LUFS)

Everything is SYNTHESISED here from sine tones (no downloaded samples, no noise sources, see log.md):

* music: a quiet bed at 120 beats per minute, so 3, 5, 8, 10, 16, 21 and 23 s fall on beats: soft pad chords,
  a kalimba-like arpeggio, a soft bass. All notes from C major;
* light effects, still triggered by the simulation logs through the same timeline as the picture (video.sim_time):
    step tap   = a soft low "tok" on the step times of the run on screen,
    spill drop = a short water-drop tone when liquid appears beyond the cup wall (trace v_out), lower for more liquid;
* four soft rising notes when the labels of the frozen frame appear, two notes when the rule appears.

The real clip's own sound is no longer used (it was part of the first mix). The first mix had band noise for the
slosh, the splashes and the steps; none of that is left.
"""
import sys, os, subprocess, wave, json
import numpy as np
import video as V

SR = 48000; CR = 400                       # audio rate, control rate
rng = np.random.default_rng(7)
N = int(SR * V.DUR); TAIL = 3 * SR
DRY = np.zeros((2, N + TAIL), np.float32)  # effects and bass: almost dry
WET = np.zeros((2, N + TAIL), np.float32)  # music: goes through the room

def add(bus, t0, sig, g=1.0, pan=0.0):
    i = int(t0 * SR)
    if i < 0 or i >= N: return
    j = min(bus.shape[1], i + len(sig)); s = sig[:j - i] * g
    bus[0, i:j] += s * np.sqrt(0.5 * (1 - pan)); bus[1, i:j] += s * np.sqrt(0.5 * (1 + pan))

def lowpass(x, fc):
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR); X *= 1 / (1 + (f / fc) ** 4); return np.fft.irfft(X, len(x))
def highpass(x, fc):
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR); X *= 1 - 1 / (1 + (f / fc) ** 4); return np.fft.irfft(X, len(x))
def hz(m): return 440.0 * 2 ** ((m - 69) / 12)
def ramp(t, a): return np.minimum(1.0, t / a)

# ---------------- instruments (sine tones only)
def pluck(m, vel=1.0):
    """kalimba-like note: a sine that dies away, a short octave partial and a very short bright tick"""
    f = hz(m); tau = 0.42 * (440 / f) ** 0.35; n = int(SR * min(2.4, tau * 6)); t = np.arange(n) / SR
    x = np.sin(2 * np.pi * f * t) * np.exp(-t / tau) + 0.30 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t / (tau * 0.28)) \
        + 0.10 * np.sin(2 * np.pi * 5.4 * f * t) * np.exp(-t / 0.025)
    return (x * ramp(t, 0.004) * vel).astype(np.float32)

def pad(m, dur, detune):
    """soft sustained tone: slow in, slow out"""
    f = hz(m) * (1 + detune); n = int(SR * (dur + 1.0)); t = np.arange(n) / SR
    env = np.sin(0.5 * np.pi * ramp(t, 0.6)) ** 2 * np.where(t < dur, 1.0, np.cos(0.5 * np.pi * np.clip((t - dur) / 1.0, 0, 1)) ** 2)
    return ((np.sin(2 * np.pi * f * t) + 0.22 * np.sin(2 * np.pi * 2 * f * t) + 0.06 * np.sin(2 * np.pi * 3 * f * t)) * env).astype(np.float32)

def bass(m, vel=1.0):
    f = hz(m); n = int(SR * 1.6); t = np.arange(n) / SR
    return ((np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2 * f * t)) * np.exp(-t / 0.55) * ramp(t, 0.015) * vel).astype(np.float32)

def tap():
    """soft step: a low 'tok', no noise"""
    n = int(SR * 0.16); t = np.arange(n) / SR; f0 = 190 * (1 + 0.04 * rng.standard_normal())
    ph = 2 * np.pi * np.cumsum(f0 * (0.8 + 0.4 * np.exp(-t * 40))) / SR
    return ((np.sin(ph) * np.exp(-t * 38) + 0.30 * np.sin(2 * np.pi * 392 * t) * np.exp(-t * 75)) * ramp(t, 0.004)).astype(np.float32)

DROP_NOTES = [88, 86, 84, 81, 79, 76]          # E6 D6 C6 A5 G5 E5: more liquid = lower
def drop(amount):
    """water-drop tone: a short sine that bends upwards"""
    m = DROP_NOTES[int(np.clip(amount, 0, len(DROP_NOTES) - 1))]; f = hz(m) * 0.72
    n = int(SR * 0.22); t = np.arange(n) / SR
    ph = 2 * np.pi * np.cumsum(f * (1 + 0.39 * np.minimum(1.0, t / 0.05))) / SR        # ends on the note itself
    return (np.sin(ph) * np.exp(-t * 30) * ramp(t, 0.004)).astype(np.float32)

# ---------------- music: 12 bars of 2 s
BEAT = 0.5; BAR = 4 * BEAT
CH = dict(C=dict(pad=[48, 55, 59, 64], arp=[60, 64, 67, 71, 72, 76], bass=48),          # Cmaj7
          Am=dict(pad=[45, 52, 55, 60], arp=[57, 60, 64, 67, 69, 72], bass=45),         # Am7
          F=dict(pad=[53, 57, 60, 64], arp=[57, 60, 65, 69, 72, 76], bass=41),          # Fmaj7
          G=dict(pad=[55, 59, 62, 64], arp=[59, 62, 64, 67, 71, 74], bass=43),          # G6
          Ce=dict(pad=[48, 55, 62, 64], arp=[60, 62, 64, 67, 72, 74], bass=48))         # Cadd9, the last bar
PROG = ["C", "Am", "F", "G", "C", "Am", "F", "G", "C", "Am", "F", "Ce"]
PAT = [[(0, 0, .9), (1, 3, .55), (2, 2, .65), (3, 4, .8), (5, 3, .55), (6, 5, .85), (7, 2, .5)],
       [(0, 0, .9), (1, 2, .6), (2, 4, .75), (4, 3, .6), (5, 5, .8), (6, 4, .6)]]
SPARSE = [(0, 0, .8), (3, 3, .6), (6, 4, .7)]
music_log = []
for b, name in enumerate(PROG):
    c = CH[name]; t0 = b * BAR
    for i, m in enumerate(c["pad"]):
        for side, det in ((-0.7, -0.0016), (0.7, 0.0016)): add(WET, t0, pad(m, BAR, det), 0.030, pan=side * (0.4 + 0.15 * i))
    add(DRY, t0, bass(c["bass"]), 0.15); add(DRY, t0 + 2 * BEAT, bass(c["bass"], 0.6), 0.15)
    quiet = t0 < V.SEC["C"][0] - BAR / 2 or b == len(PROG) - 1          # the real clip at the start and the last bar: fewer notes
    for slot, idx, vel in (SPARSE if quiet else PAT[b % 2]):
        t = t0 + slot * BEAT / 2 + (0 if slot == 0 else rng.uniform(-0.006, 0.006))
        v = vel * rng.uniform(0.9, 1.05); pn = rng.uniform(-0.35, 0.35)
        add(WET, t, pluck(c["arp"][idx], v), 0.28, pan=pn); add(WET, t, pluck(c["arp"][idx] + 12, v), 0.10, pan=-pn)      # a quiet octave on top: lighter, music-box colour
    music_log.append((t0, name))
add(WET, len(PROG) * BAR - BEAT, pluck(84, 0.6), 0.22)                 # a last high C under the fade-out

# labels of the frozen frame, one soft rising note each; two notes for the rule
for dt, m in ((0.03, 76), (0.2, 79), (0.5, 81), (0.8, 84)): add(WET, V.T_FREEZE + dt, pluck(m, 0.7), 0.22, pan=0.15)
add(WET, V.SEC["Hh"][0] + 0.02, pluck(84, 0.8), 0.24, pan=-0.1); add(WET, V.SEC["Hh"][0] + 0.14, pluck(88, 0.7), 0.24, pan=0.1)

# ---------------- light effects driven by the simulations
_TR = {}
def tr(key, name):
    if (key, name) not in _TR: r = V.run(key); _TR[(key, name)] = (np.array(r["trace"]["t"]), np.array(r["trace"][name]))
    return _TR[(key, name)]
def primary(t):
    """the run whose steps are heard at video time t"""
    if V.SEC["C"][0] <= t < V.SEC["C"][1] or V.SEC["E"][0] <= t < V.SEC["E"][1]: return "yw"
    if V.SEC["D"][0] <= t < V.SEC["D"][1] or V.SEC["G"][0] <= t < V.SEC["G"][1]: return "hero_worst"
    if V.SEC["F"][0] <= t < V.SEC["F"][1]: return "g_" + [i for i in V.GRID if V.SWEEP[i]["step_freq"] == V.SWEEP[V.REF]["step_freq"]][0]
    return None
PAN = {"hero_worst": -0.45, "hero_best": 0.45, "yw": 0.0}
for j, i in enumerate(V.GRID): PAN["g_" + i] = (j % 3 - 1) * 0.5

tc = np.arange(0, V.DUR, 1 / CR); prev = {}; last_drop = {}; last_any = -9.0; log = []; skipped = 0
for n, t in enumerate(tc):
    st = V.sim_time(float(t)); pk = primary(float(t))
    if V.SEC["Hh"][0] <= t: st = {}
    for k, ts in st.items():
        r = V.run(k); T, vout = tr(k, "v_out"); vo = float(np.interp(ts, T, vout)); p = prev.get(k)
        if p is not None and abs(ts - p[0]) < 0.1:
            if k == pk:                                   # a step boundary was crossed -> soft tap
                s0 = np.searchsorted(r["step_times"], p[0], side="right"); s1 = np.searchsorted(r["step_times"], ts, side="right")
                if s1 > s0 and s1 <= r["params"]["n_steps"]:
                    add(DRY, t, tap(), 0.17, pan=(-0.15 if s1 % 2 else 0.15)); log.append((round(float(t), 3), "step", k, int(s1)))
            if p[1] < 0.3 <= vo and t - last_drop.get(k, -9) > 0.2:          # liquid appears beyond the wall -> drop
                amount = float(vout[(T >= ts) & (T <= ts + 0.3)].max()); last_drop[k] = t
                if t - last_any > 0.12:                    # never two drops on top of each other (the grid has nine cups)
                    add(WET, t, drop(amount), 0.13, pan=PAN.get(k, 0.0)); last_any = t
                    log.append((round(float(t), 3), "splash", k, round(amount, 2)))
                else: skipped += 1
        prev[k] = (ts, vo)

# ---------------- room, cut for the preview, fades, loudness
def room(x):
    """a small soft room for the music: decaying noise used only as an impulse response (it is never heard as noise)"""
    n = int(SR * 1.5); t = np.arange(n) / SR; out = np.zeros_like(x)
    for c in range(2):
        ir = highpass(lowpass(np.random.default_rng(11 + c).standard_normal(n) * np.exp(-t / 0.20), 4200), 220); ir[:int(0.012 * SR)] = 0
        ir /= np.sqrt((ir ** 2).sum()); m = x.shape[1] + n
        out[c] = np.fft.irfft(np.fft.rfft(x[c], m) * np.fft.rfft(ir, m), m)[:x.shape[1]]
    return out
mix = DRY + WET + 0.30 * room(WET) + 0.05 * room(DRY)
mix = np.stack([highpass(lowpass(mix[c], 9500), 45) for c in range(2)])
mode = sys.argv[1] if len(sys.argv) > 1 else "preview"
def env_io(n, a, b):
    e = np.ones(n, np.float32); na, nb = int(a * SR), int(b * SR)
    if na: e[:na] = np.linspace(0, 1, na)
    if nb: e[-nb:] = np.linspace(1, 0, nb)
    return e
st = mix[:, :N].T.astype(np.float32)
if mode == "preview":
    parts = []
    for a, b in V.PREVIEW:
        p = st[int(a * SR):int(b * SR)].copy(); p *= env_io(len(p), 0.015, 0.015)[:, None]; parts.append(p)
    st = np.concatenate(parts)
st *= env_io(len(st), 0.5, 1.0)[:, None]
def lufs(x):
    p = "work/_lufs.wav"
    with wave.open(p, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())
    o = subprocess.run(["ffmpeg", "-nostats", "-i", p, "-filter_complex", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    tail = o[o.rfind("Summary:"):]
    I = float(tail.split("I:")[1].split("LUFS")[0]); pk = float(tail.split("Peak:")[1].split("dBFS")[0]); return I, pk
st = st / max(1e-9, np.abs(st).max()) * 0.5
def limit(x, knee=0.6, top=0.79):
    """soft limiter: untouched below the knee, samples never above -2 dBFS, so that the true (between-sample) peak stays near -1 dBFS"""
    a = np.abs(x); y = np.where(a <= knee, a, knee + (top - knee) * np.tanh((a - knee) / (top - knee))); return np.sign(x) * y
g = 1.0
for _ in range(6):                       # gain -> limiter -> measure, until the result is -16 LUFS
    y = limit(st * g); I1, pk1 = lufs(y)
    if abs(I1 + 16.0) < 0.15: break
    g *= 10 ** ((-16.0 - I1) / 20)
limited = float((np.abs(st * g) > 0.6).mean())
st = y
out = f"work/sound_{mode}.wav"
with wave.open(out, "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(st, -1, 1) * 32767).astype(np.int16).tobytes())
json.dump(dict(mode=mode, version=2, seconds=len(st) / SR, integrated_lufs=I1, true_peak_dbfs=pk1, events=log, drops_skipped_as_too_close=skipped,
               share_of_samples_in_limiter=limited, music=dict(bpm=120, bars=[[t, c] for t, c in music_log]),
               note="music and effects synthesised from sine tones in sound.py; step taps and spill drops come from the simulation traces; "
                    "the real clip's own sound is not used"), open(f"data/step3/sound_{mode}.json", "w"), indent=1)
print(out, f"{len(st) / SR:.2f} s  I = {I1:.1f} LUFS  peak = {pk1:.1f} dBFS  events: {sum(1 for x in log if x[1] == 'step')} steps, "
      f"{sum(1 for x in log if x[1] == 'splash')} drops ({skipped} skipped as too close), {limited * 100:.2f} % of samples in the limiter")
