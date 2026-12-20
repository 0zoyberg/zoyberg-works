# Shared geometry of the Colosseum model (same numbers and helpers as build.py), importable
# both inside Blender and from plain Python (no bpy / mathutils here).
import math
import numpy as np

A, B = 94.5, 78.0
NB = 80
Z = [0.0, 10.5, 22.3, 33.9, 48.0]
T_OUT = 2.4
D_R2, D_R3 = 7.0, 14.0
BAND_H = 6.5
R2_TOP = [0.0, 10.5, 22.3, 22.3 + BAND_H]
SPEC = {1: (4.2, 5.0), 2: (4.0, 4.6), 3: (4.0, 4.6)}   # arch opening width, spring height

_ts = np.linspace(0.0, 2.0 * np.pi, 4001)
_x, _y = A * np.cos(_ts), B * np.sin(_ts)
_cum = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(_x), np.diff(_y)))])
PERIM = float(_cum[-1])
WREF = PERIM / NB


def ell(s):
    """Arc-length fraction s (0..1, CCW from east) -> point (x, y), outward normal (nx, ny)."""
    t = float(np.interp((s % 1.0) * PERIM, _cum, _ts))
    p = (A * math.cos(t), B * math.sin(t))
    nx, ny = B * math.cos(t), A * math.sin(t)
    ln = math.hypot(nx, ny)
    return p, (nx / ln, ny / ln)


def pt(s, d):
    p, n = ell(s)
    return (p[0] - n[0] * d, p[1] - n[1] * d)


def bay_xf(i, d):
    """Bay i (centred on s=i/NB) at inward offset d -> centre (x, y), rot z, chord."""
    a, b = pt((i - 0.5) / NB, d), pt((i + 0.5) / NB, d)
    tx, ty = b[0] - a[0], b[1] - a[1]
    return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), math.atan2(ty, tx), math.hypot(tx, ty)


def radial_xf(s):
    """Frame at s with local x = tangent, local y = inward."""
    p, n = ell(s)
    return p, math.atan2(n[0], -n[1])


def bay_azimuth(i):
    """Compass-like azimuth of the bay centre seen from the building centre, model frame:
    0 = +Y (model north), 90 = +X (model east), clockwise."""
    p, _ = ell(i / NB)
    return math.degrees(math.atan2(p[0], p[1])) % 360.0
