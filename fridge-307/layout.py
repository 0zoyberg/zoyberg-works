"""Positions of everything that does not move, in metres. (x0, x1, y0, y1, z0, z1)"""
IN = (-0.27, 0.27, 0.0, 0.50, -0.30, 0.32)
WALL = 0.028
SHELF = (-0.268, 0.268, 0.002, 0.442, -0.005, 0.0)
TRIM = (-0.268, 0.268, 0.4425, 0.460, -0.014, 0.0)
PLATE_C, PLATE_R = (-0.055, 0.265), 0.075
PLATE_IN, PLATE_RIM = 0.0022, 0.0036          # a thin flat plate: both wrong pats land on its edge at the heights fixed in setup.py
HAM_C, HAM_R, HAM_T = (-0.055, 0.265), 0.045, 0.0080
JAR_C, JAR_R, JAR_H = (0.065, 0.345), 0.035, 0.12
EGGS = (-0.25, -0.17, 0.12, 0.26, 0.0002, 0.068)
MILK = (0.15, 0.24, 0.28, 0.37, 0.0002, 0.205)
LAMP = (0.15, 0.20, 0.300)                      # near the right wall: shadows fall sideways and can be seen
LAMP_BOX = (0.10, 0.20, 0.165, 0.245, 0.285, 0.3195)
DOOR = (-0.29, 0.29, 0.509, 0.554, -0.33, 0.35)        # closed
SEAL = 0.0085
BINS = [(-0.225, 0.225, 0.424, 0.508, 0.035, 0.105), (-0.225, 0.225, 0.424, 0.508, -0.27, -0.19)]
CLOCK_C, CLOCK_W, CLOCK_H = (-1.17, 2.90, 0.48), 0.30, 0.12
FLOOR, BACK = -0.5, 3.0
POT_C, POT_R, POT_Z = (-0.14, 0.32), 0.085, (-0.2998, -0.03)

def plate_z(x, y):
    """top of the plate, or None"""
    r = ((x - PLATE_C[0]) ** 2 + (y - PLATE_C[1]) ** 2) ** 0.5
    if r > PLATE_R + 0.0005: return None
    t = min(1, max(0, (r - 0.048) / (PLATE_R - 0.048))); t = t * t * (3 - 2 * t)
    return PLATE_IN + (PLATE_RIM - PLATE_IN) * t

def ground(x, y):
    """what a paw or a slice of ham rests on; None beyond the shelf edge"""
    if y > 0.4700: return None
    if y > 0.4585: return -0.012 * ((y - 0.4585) / 0.0115) ** 1.5      # skin rolls over the rounded front edge
    p = plate_z(x, y)
    if p is not None: return p
    r = ((x - PLATE_C[0]) ** 2 + (y - PLATE_C[1]) ** 2) ** 0.5 - PLATE_R      # flesh and ham bridge the step at the rim, they do not fill it
    return max(0.0, PLATE_RIM * (1 - r / 0.007))
