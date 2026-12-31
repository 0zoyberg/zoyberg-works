# Shared numbers for bake.py and scene.py: layout, timing, charges, fireworks. Units: metres, seconds.
import os, math, random
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, 'cache')
FPS = 24
C = 3.0                                   # cell = one floor high, one bay wide
COLS, ROWS, DEP, S = 12, 30, 4, 3         # 36 x 90 x 12 m, strokes 9 m
X = [-69.0, -23.0, 23.0, 69.0]
T0 = 121                                  # frame of the first charge
SWAP = 215                                # the 6 becomes the 7
SEG = {'2': 'abged', '0': 'abcdef', '6': 'afgedc', '7': 'abc'}

def on(ch, c, r):
    """is cell (column, row) part of the digit? straight seven-segment shapes"""
    if not (0 <= c < COLS and 0 <= r < ROWS): return False
    q = SEG[ch]; hi = r >= ROWS//2
    if 'a' in q and r >= ROWS-S: return True
    if 'd' in q and r < S: return True
    if 'g' in q and ROWS//2-1 <= r < ROWS//2+2: return True
    if c < S and (('f' in q and hi) or ('e' in q and not hi)): return True
    if c >= COLS-S and (('b' in q and hi) or ('c' in q and not hi)): return True
    return False

def tsec(f): return (f-1)/FPS
def sm(x):
    x = min(1.0, max(0.0, x)); return x*x*(3-2*x)

# charges: (time, x, y, z, size). Base left to right in 0.3 s, then the waist, then near the top
def charges():
    rnd = random.Random(5); L = []
    for i in range(10):
        L.append((5.0+.30*i/9, X[3]-16.2+3.6*i, -6.2, rnd.uniform(2.2, 5.2), rnd.uniform(.85, 1.25)))
    for i in range(6):
        L.append((5.36+.12*i/5+rnd.uniform(0, .02), X[3]-15+6*i, -6.2, 45+rnd.uniform(-2, 2), rnd.uniform(.6, .85)))
    for i in range(5):
        L.append((5.58+.12*i/4+rnd.uniform(0, .02), X[3]-15+6.6*i, -6.2, 82+rnd.uniform(-1.5, 2), rnd.uniform(.5, .7)))
    return L
def flash(dt):
    """brightness of one charge, dt seconds after it fires"""
    if dt < -.001: return 0.0
    return math.exp(-max(dt, 0)/.055) + .16*math.exp(-max(dt, 0)/.28)

# fireworks: time, x, y, z, radius, colour (linear), kind
GOLD, WHITE, WARM = (1.0, .60, .20), (1.0, .90, .74), (1.0, .72, .36)
def shells():
    return [
        (11.20, -44, 95, 176, 40, GOLD,  'willow'),
        (11.62,  38, 85, 186, 37, WHITE, 'peony'),
        (12.05,  88, 105, 168, 34, GOLD, 'peony'),
        (12.35, -92, 100, 160, 32, WHITE, 'peony'),
        (12.72,  -4, 90, 196, 42, GOLD,  'willow'),
        (13.10,  70, 95, 182, 38, WARM,  'peony'),
        (13.42, -62, 90, 190, 40, WHITE, 'willow'),
        (13.62,  24, 105, 160, 30, GOLD, 'peony'),
        (13.86, 100, 95, 196, 34, GOLD,  'willow'),
        (14.06, -22, 90, 178, 40, WARM,  'peony'),
        (14.40,  58, 85, 190, 42, GOLD,  'willow'),
        (14.62, -84, 100, 176, 36, GOLD, 'peony'),
    ]
def shell_light(dt):
    """light of one shell, dt seconds after it bursts"""
    if dt < 0: return 0.0
    return min(1.0, dt/.05)*(.75*math.exp(-dt/.22)+.45*math.exp(-dt/.75))

# ---- pieces shared by the rubble physics and the picture
def rot_z(a): c, s = math.cos(a), math.sin(a); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])
def plate(rnd, w, d, t):
    """broken concrete plate: an irregular polygon with a thickness. returns verts, faces"""
    n = rnd.randint(6, 9); P = []
    for i in range(n):
        a = 2*math.pi*(i+rnd.uniform(-.28, .28))/n; k = 1/max(abs(math.cos(a)), abs(math.sin(a)))
        k = min(k, 1.25)*rnd.uniform(.72, 1.0); P.append((.5*w*k*math.cos(a), .5*d*k*math.sin(a)))
    V = [(x, y, -t/2) for x, y in P]+[(x*rnd.uniform(.86, 1), y*rnd.uniform(.86, 1), t/2) for x, y in P]
    F = [tuple(range(n))[::-1], tuple(range(n, 2*n))]+[(i, (i+1) % n, n+(i+1) % n, n+i) for i in range(n)]
    return V, F
def mound(x, y):
    """height of the low rubble heap at the end, metres"""
    x, y = np.asarray(x, float), np.asarray(y, float)
    def g(cx, cy, sx, sy, h): return h*np.exp(-((x-cx)/sx)**2-((y-cy)/sy)**2)
    h = g(65, -10, 11, 5.5, 2.5)+g(76, -13, 9, 5, 2.0)+g(57, -6, 7, 6, 1.6)+g(66, 1, 13, 6, 1.7)+g(86, -11, 6, 4, 1.0)
    n = .22*np.sin(1.9*x+1.3*np.sin(1.1*y))*np.cos(2.3*y+.7*np.sin(1.7*x))+.12*np.sin(4.7*x+2)*np.sin(5.3*y+1)
    return h*(1+n)-.12
