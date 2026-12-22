"""Step 3 sound. usage: sound.py preview|final -> work/sound_<mode>.wav (48 kHz stereo, about -16 LUFS)

* real part: the clip's own sound (input/walk6.mov), only level-normalised;
* sim parts: everything is SYNTHESISED here (no downloaded samples, see log.md) and triggered by the simulation logs
  through the same timeline as the picture (video.sim_time):
    footsteps  = on the step times of the run on screen,
    slosh      = noise whose loudness follows the speed of the liquid's centre of mass (trace comx),
    splash     = when liquid appears beyond the cup wall (trace v_out), louder for more liquid.
"""
import sys, os, subprocess, wave
import numpy as np
import video as V

SR = 48000; CR = 400                       # audio rate, control rate
rng = np.random.default_rng(7)
N = int(SR * V.DUR)
L = np.zeros(N + SR, np.float32); R = np.zeros(N + SR, np.float32)

def add(t0, sig, g=1.0, pan=0.0):
    i = int(t0 * SR)
    if i < 0 or i >= N: return
    j = min(len(L), i + len(sig)); s = sig[:j - i] * g
    L[i:j] += s * np.sqrt(0.5 * (1 - pan)); R[i:j] += s * np.sqrt(0.5 * (1 + pan))

def lowpass(x, fc):
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR); X *= 1 / (1 + (f / fc) ** 4); return np.fft.irfft(X, len(x))
def bandpass(x, f0, f1):
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR); X *= (1 / (1 + (f / f1) ** 4)) * (1 - 1 / (1 + (f / f0) ** 4)); return np.fft.irfft(X, len(x))

def footstep(k):
    """soft sock-on-wood step: low thump plus a short dull noise"""
    n = int(SR * 0.22); t = np.arange(n) / SR; f0 = 95 * (1 + 0.06 * rng.standard_normal())
    ph = 2 * np.pi * np.cumsum(f0 * (0.55 + 0.45 * np.exp(-t * 30))) / SR
    thump = np.sin(ph) * np.exp(-t * 26) * np.minimum(1, t / 0.004)
    nz = lowpass(rng.standard_normal(n), 900) * np.exp(-t * 55) * 2.2
    return (thump + nz).astype(np.float32)

def splash(amount):
    """amount = mL seen outside the wall; more liquid = longer and lower"""
    d = float(np.clip(0.18 + 0.05 * amount, 0.18, 0.6)); n = int(SR * d); t = np.arange(n) / SR
    body = bandpass(rng.standard_normal(n), 700, 5200) * np.exp(-t * (9 / d)) * np.minimum(1, t / 0.006) * 3.0
    drops = np.zeros(n)
    for _ in range(int(3 + 2 * min(amount, 6))):
        t0 = rng.uniform(0.02, d * 0.8); f = rng.uniform(1300, 3600); m = int(SR * 0.05); i = int(t0 * SR)
        if i + m >= n: continue
        tt = np.arange(m) / SR; drops[i:i + m] += np.sin(2 * np.pi * f * (1 + 0.6 * tt / 0.05) * tt) * np.exp(-tt * 90) * rng.uniform(0.2, 0.5)
    return (body + drops).astype(np.float32)

# ---------------- real clip sound
def real_audio():
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", "input/walk6.mov", "-vn", "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2)
RA = real_audio()
t_file0 = (V.CLIP_START - 1) / V.FPS                 # file time of the first clip frame shown
def real_seg(t_file, dur): i = int(t_file * SR); return RA[i:i + int(dur * SR)].copy()
def env_io(n, a, b):
    e = np.ones(n, np.float32); na, nb = int(a * SR), int(b * SR)
    if na: e[:na] = np.linspace(0, 1, na)
    if nb: e[-nb:] = np.linspace(1, 0, nb)
    return e
# opening: the clip's sound runs to the freeze and fades over the next 0.5 s
seg = real_seg(t_file0, V.T_FREEZE + 0.5); ref_rms = float(np.sqrt((seg ** 2).mean())) + 1e-9
g_real = 0.09 / ref_rms                                # level only; the same gain for both real parts
seg *= env_io(len(seg), 0.0, 0.5)[:, None] * g_real
L[:len(seg)] += seg[:, 0]; R[:len(seg)] += seg[:, 1]
# ending: the second before the first clip frame, so the loop runs into the opening
seg = real_seg(t_file0 - (V.DUR - V.SEC["I"][0]), V.DUR - V.SEC["I"][0]); seg *= env_io(len(seg), 0.3, 0.0)[:, None] * g_real
i0 = int(V.SEC["I"][0] * SR); L[i0:i0 + len(seg)] += seg[:, 0]; R[i0:i0 + len(seg)] += seg[:, 1]

# ---------------- sim-driven sound
_TR = {}
def tr(key, name):
    if (key, name) not in _TR:
        r = V.run(key); T = np.array(r["trace"]["t"]); x = np.array(r["trace"][name])
        _TR[(key, name)] = (T, np.gradient(x, T) if name == "comx" else x)
    return _TR[(key, name)]
def primary(t):
    """the run whose footsteps are heard at video time t"""
    if V.SEC["C"][0] <= t < V.SEC["C"][1] or V.SEC["E"][0] <= t < V.SEC["E"][1]: return "yw"
    if V.SEC["D"][0] <= t < V.SEC["D"][1] or V.SEC["G"][0] <= t < V.SEC["G"][1]: return "hero_worst"
    if V.SEC["F"][0] <= t < V.SEC["F"][1]: return "g_" + [i for i in V.GRID if V.SWEEP[i]["step_freq"] == V.SWEEP[V.REF]["step_freq"]][0]
    return None
PAN = {"hero_worst": -0.45, "hero_best": 0.45, "yw": 0.0}
for j, i in enumerate(V.GRID): PAN["g_" + i] = (j % 3 - 1) * 0.5

tc = np.arange(0, V.DUR, 1 / CR); slosh_env = np.zeros(len(tc)); prev = {}; last_splash = {}; log = []
for n, t in enumerate(tc):
    st = V.sim_time(float(t)); pk = primary(float(t))
    if V.SEC["Hh"][0] <= t: st = {}
    w = 1.0 / max(1, len(st)) ** 0.5
    for k, ts in st.items():
        r = V.run(k); T, vel = tr(k, "comx"); _, vout = tr(k, "v_out")
        slosh_env[n] += w * abs(float(np.interp(ts, T, vel)))
        vo = float(np.interp(ts, T, vout)); p = prev.get(k)
        if p is not None and abs(ts - p[0]) < 0.1:
            if k == pk:                                   # a step boundary was crossed -> footstep
                s0 = np.searchsorted(r["step_times"], p[0], side="right"); s1 = np.searchsorted(r["step_times"], ts, side="right")
                if s1 > s0 and s1 <= r["params"]["n_steps"]:
                    add(t, footstep(s1), 0.42, pan=(-0.15 if s1 % 2 else 0.15)); log.append((round(float(t), 3), "step", k, int(s1)))
            if p[1] < 0.3 <= vo and t - last_splash.get(k, -9) > 0.2:        # liquid appears beyond the wall -> splash
                amount = float(vout[(T >= ts) & (T <= ts + 0.3)].max())
                add(t, splash(amount), 0.20 * w * min(1.0, 0.45 + 0.2 * amount ** 0.5), pan=PAN.get(k, 0.0)); last_splash[k] = t
                log.append((round(float(t), 3), "splash", k, round(amount, 2)))
        prev[k] = (ts, vo)
# slosh: band noise, loudness = speed of the liquid's centre of mass (m/s), smoothed
e = np.interp(np.arange(N) / SR, tc, slosh_env); e = lowpass(np.concatenate([e, np.zeros(SR)]), 14)[:N]
nz = bandpass(rng.standard_normal(N), 260, 1900); nz2 = bandpass(rng.standard_normal(N), 260, 1900)
gs = 2.6 * np.clip(e, 0, None)
L[:N] += (nz * gs * 0.05).astype(np.float32); R[:N] += (nz2 * gs * 0.05).astype(np.float32)

# ---------------- cut for the preview, fades, loudness
mode = sys.argv[1] if len(sys.argv) > 1 else "preview"
st = np.stack([L[:N], R[:N]], 1)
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
st = y
out = f"work/sound_{mode}.wav"
with wave.open(out, "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(st, -1, 1) * 32767).astype(np.int16).tobytes())
import json
json.dump(dict(mode=mode, seconds=len(st) / SR, integrated_lufs=I1, true_peak_dbfs=pk1, events=log, real_clip_gain=g_real,
               note="sim sounds synthesised in sound.py; events come from the simulation traces"), open(f"data/step3/sound_{mode}.json", "w"), indent=1)
print(out, f"{len(st) / SR:.2f} s  I = {I1:.1f} LUFS  peak = {pk1:.1f} dBFS  events: {sum(1 for x in log if x[1] == 'step')} steps, {sum(1 for x in log if x[1] == 'splash')} splashes")
