# timeline.py - the single source of truth for timing (used by the scene animation AND events.json)
FPS = 30
FRAMES = 900

STAGES = [  # name, start s, end s
    ('00_skull', 0.0, 1.5),
    ('01_bones', 1.5, 7.0),
    ('02_blobs', 7.0, 10.5),
    ('03_forms', 10.5, 13.0),
    ('04_detail', 13.0, 14.0),
    ('05_fur', 14.0, 16.5),
    ('06_paint', 16.5, 19.0),
    ('07_alive', 19.0, 30.0),
]

MANDIBLE_T = 1.55          # jaw clicks on
BONES_T0, BONES_T1 = 1.95, 6.85
POP_DUR = 0.26
BLOBS_T0, BLOBS_T1 = 7.05, 10.15
DROP_DUR = 0.30
GROW_T0, GROW_T1 = 10.5, 12.8
HIDE_INNER_T = 12.85       # bones + blobs hidden once the skin is closed
DETAIL_T0, DETAIL_T1 = 13.0, 14.0
FUR_PASSES = [('05_fur_a_back', 14.0, 14.6), ('05_fur_b_legs', 14.6, 15.2),
              ('05_fur_c_head', 15.2, 15.8), ('05_fur_d_ruff_belly_tail', 15.8, 16.45)]
PAINT_LAYERS = ['base tawny', 'cream underside & muzzle', 'faint spots', 'dark ear backs & tail tip',
                'nose & lips', 'eyes', 'ivory tint sabres & claws']
PAINT_T0, PAINT_STEP, PAINT_DUR = 16.5, 0.34, 0.45
ALIVE_T0 = 19.0
STUDIO_FADE = (19.0, 20.6)
ROD_FADE = (19.0, 19.6)
WALK_RAMP = (19.4, 20.9)
WALK_PERIOD = 1.2
XRAY = (24.5, 25.5)
BLINK = (27.0, 27.45)
MOUTH = (28.3, 29.4)


def f2t(f):
    return (f - 1) / FPS


def t2f(t):
    return t * FPS + 1


def stage_at(t):
    for n, a, b in STAGES:
        if a <= t < b:
            return n
    return STAGES[-1][0]


def smooth(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def ramp(t, a, b):
    return smooth((t - a) / (b - a)) if b > a else float(t >= a)


def paint_start(i):
    return PAINT_T0 + i * PAINT_STEP
