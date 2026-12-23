"""Lean angle, bend and hook swing, exactly as given in the brief."""
import math
import numpy as np

FPS, FRAMES = 24, 360
REST = 3.97; TUG = -5.0; T0 = 5.6
NB, BL = 16, 3.5


def smooth(u):
    u = min(max(u, 0.0), 1.0); return u*u*(3 - 2*u)


def lean(t):
    if t < 4.6:
        return REST * (1 - smooth((t - 0.5) / 2.8))
    if t < T0:
        return TUG * smooth((t - 4.6) / 1.0)
    d = t - T0; w = 2*math.pi*1.1; k = 0.085*w
    swing = (TUG - REST) * math.exp(-k*d) * (math.cos(w*d) + k/w*math.sin(w*d))
    return REST + swing * (1 - smooth((t - 11.6) / 0.6))


PERIOD = 9.0


def swing_mix(t):
    d = min(max(t - T0, 0.0), PERIOD)
    return smooth(d / PERIOD), math.cos(2*math.pi*d/PERIOD)


def bend(t):
    return smooth((t - 4.6) / 0.6)


def slope(u, t):
    g = 1 - bend(t) + bend(t) * (0.25 + 1.5*u)
    return REST + (lean(t) - REST) * g


def tof(frame):
    return (frame - 1) / FPS


def bone_slopes(t):
    return np.radians([slope((i + .5) / NB, t) for i in range(NB)])


def deform(p, sl):
    """The armature's linear blend skinning redone in numpy, for things that ride on the tower."""
    p = np.asarray(p, float)
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    hx = np.concatenate([[0], np.cumsum(BL * np.sin(sl))])
    hz = np.concatenate([[0], np.cumsum(BL * np.cos(sl))])
    f = np.clip(z / BL - .5, 0, NB - 1)
    i = np.minimum(np.floor(f).astype(int), NB - 2)
    w = f - i

    def by(j):
        dz = z - j * BL
        c, s = np.cos(sl[j]), np.sin(sl[j])
        return hx[j] + c * x + s * dz, hz[j] - s * x + c * dz
    ax, az = by(i)
    bx, bz = by(i + 1)
    return np.stack([ax * (1 - w) + bx * w, y, az * (1 - w) + bz * w], -1)


def slope_at(z, sl):
    f = min(max(z / BL - .5, 0), NB - 1)
    i = min(int(f), NB - 2)
    return sl[i] * (1 - (f - i)) + sl[i + 1] * (f - i)


if __name__ == "__main__":
    for f in (1, 92, 135, 146, 360, 361):
        t = tof(f)
        sl = bone_slopes(t)
        b, a = deform([0, 0, 0], sl), deform([0, 0, 56], sl)
        print(f, round(lean(t), 3), round(math.degrees(math.atan2(a[0] - b[0], a[2] - b[2])), 3))
    m = max(range(1, 361), key=lambda f: lean(tof(f)))
    print("max lean", m, lean(tof(m)))
