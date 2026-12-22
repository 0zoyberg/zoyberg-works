"""Walking forcing model for the cup (pure numpy, shared by sim.py, charts and the video).
All amplitudes and their sources are documented in physics.md. Nothing here is tuned to a result.

Cup acceleration in the lab frame (x = walking direction, z = up), in m/s^2:
  a_x(t) = startup(t) + A1*cos(phi) + A2*cos(2*phi) + noise_x(t)
  a_z(t) = B1*cos(phi + pi/2)               + noise_z(t)
phi(t) = step phase (2*pi per step); uneven steps = random step periods.
The body force on the liquid in the cup frame is  g_eff = (-a_x, 0, -9.81 - a_z).
"""
import numpy as np

G = 9.81
# Reference amplitudes = measured on the carrying hand in our own clip (clip_hand_fit.py, data/clip.json):
# at 1.60 steps/s the cup's forward acceleration at the step frequency is 0.81-1.00 m/s^2 (8-10 mm),
# vertical 0.90-0.93 m/s^2 (9 mm), 2nd harmonic of the forward motion 0.24-0.47 m/s^2.
F_REF = 1.6            # steps/s at which the reference amplitudes were measured
A1_REF = 0.90          # m/s^2 forward, at the step frequency
A2_OVER_A1 = 0.4       # 2nd harmonic of the forward acceleration relative to the fundamental (measured 0.27-0.52)
B1_REF = 0.90          # m/s^2 vertical bob, at the step frequency
WALK_RATIO = 0.0063    # step length [m] per cadence [steps/min]  (Kavanagh 2009, table 1)
STARTUP_K = 0.9        # peak start-up acceleration [m/s^2] = 0.9 * walking speed [m/s] (Mayer & Krechetnikov)
NOISE = {              # level: (noise RMS / periodic amplitude, step-period CV)
    "off": (0.0, 0.0),
    "low": (0.1, 0.02),
    "high": (0.3, 0.05),
}
NOISE_BAND = (0.5, 8.0)   # Hz


def speed_from_step_freq(f):
    """walking speed [m/s] from step frequency [steps/s]: v = step length * f, step length = WALK_RATIO * 60 f"""
    return WALK_RATIO * 60.0 * f * f


def amplitudes(f):
    s = (f / F_REF) ** 2          # fixed displacement amplitude -> acceleration ~ f^2
    a1 = A1_REF * s
    return dict(A1=a1, A2=A2_OVER_A1 * a1, B1=B1_REF * s)


def _band_noise(rng, n, fps, rms):
    if rms <= 0:
        return np.zeros(n)
    w = rng.standard_normal(n)
    W = np.fft.rfft(w)
    fr = np.fft.rfftfreq(n, 1.0 / fps)
    W[(fr < NOISE_BAND[0]) | (fr > NOISE_BAND[1])] = 0
    x = np.fft.irfft(W, n)
    return x * (rms / (x.std() + 1e-12))


def walk_forcing(step_freq, n_steps, fps, noise="off", seed=0, startup=True, speed=None, settle=1.5, ramp_steps=2):
    """returns dict with t, ax, az (cup acceleration), step_times (start time of every step), duration"""
    rng = np.random.default_rng(seed)
    ratio, cv = NOISE[noise]
    periods = (1.0 / step_freq) * (1.0 + cv * rng.standard_normal(n_steps))
    periods = np.clip(periods, 0.5 / step_freq, 1.5 / step_freq)
    step_times = np.concatenate([[0.0], np.cumsum(periods)])     # n_steps + 1 entries
    walk_end = step_times[-1]
    n = int(np.ceil((walk_end + settle) * fps)) + 1
    t = np.arange(n) / fps
    # step phase: piecewise linear, 2*pi per step
    k = np.clip(np.searchsorted(step_times, t, side="right") - 1, 0, n_steps - 1)
    phi = 2 * np.pi * (k + (t - step_times[k]) / periods[k])
    walking = t < walk_end
    amp = amplitudes(step_freq)
    ax = np.where(walking, amp["A1"] * np.cos(phi) + amp["A2"] * np.cos(2 * phi), 0.0)
    az = np.where(walking, amp["B1"] * np.cos(phi + np.pi / 2), 0.0)
    v = speed_from_step_freq(step_freq) if speed is None else speed
    su = np.zeros(n)
    if startup:
        amax = STARTUP_K * v
        T = np.pi * v / (2 * amax)           # half-sine pulse whose integral is v
        m = t < T
        su[m] = amax * np.sin(np.pi * t[m] / T)
    nx = _band_noise(rng, n, fps, ratio * (amp["A1"] + amp["A2"])) * walking
    nz = _band_noise(rng, n, fps, ratio * amp["B1"]) * walking
    # the walk starts from rest: the periodic sway and the noise grow smoothly over the first `ramp_steps` steps
    # (without this the forcing would jump from 0 to A1 + A2 in one frame, which no hand does)
    if ramp_steps:
        env = 0.5 * (1 - np.cos(np.pi * np.clip(t / step_times[ramp_steps], 0, 1)))
        ax, az, nx, nz = ax * env, az * env, nx * env, nz * env
    return dict(t=t, ax=ax + su + nx, az=az + nz, step_times=step_times, duration=float(walk_end),
                speed=float(v), amp=amp, noise_rms_x=float(ratio * (amp["A1"] + amp["A2"])),
                noise_rms_z=float(ratio * amp["B1"]), step_cv=cv)


def impulse_forcing(duration, fps, a0=1.5, t0=0.1, tau=0.05):
    """validation: one short sideways force pulse (cup accelerates at a0 for tau seconds), then nothing"""
    n = int(round(duration * fps)) + 1
    t = np.arange(n) / fps
    ax = np.where((t >= t0) & (t < t0 + tau), a0, 0.0)
    return dict(t=t, ax=ax, az=np.zeros(n), step_times=np.array([0.0]), duration=float(duration), speed=0.0)


def tilt_forcing(a_max, fps, t_ramp=2.0, t_hold=1.0, settle=1.5):
    """spill-measure check: slow sideways acceleration ramp (quasi-static tilt of the surface), hold, ramp down"""
    n = int(round((2 * t_ramp + t_hold + settle) * fps)) + 1
    t = np.arange(n) / fps
    up = 0.5 * (1 - np.cos(np.pi * np.clip(t / t_ramp, 0, 1)))
    down = 0.5 * (1 - np.cos(np.pi * np.clip((t - t_ramp - t_hold) / t_ramp, 0, 1)))
    return dict(t=t, ax=a_max * (up - down), az=np.zeros(n), step_times=np.array([0.0]), duration=float(t[-1]), speed=0.0)


def slosh_freq(R, h, mode=1.8412):
    """first antisymmetric sloshing mode of an upright cylinder, radius R, liquid depth h [m] -> Hz"""
    k = mode / R
    return float(np.sqrt(G * k * np.tanh(k * h)) / (2 * np.pi))
