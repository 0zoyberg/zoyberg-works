# kspec.py — numbers from spec.md shared by every stage
import math, os
W = os.path.expanduser("~/zoyberg-work/kraken-fable")

CROWN = (0.0, 0.0, 1.20)
R_BASE, R_TIP, TAPER = 0.125, 0.010, 1.28
SEC_A, SEC_BT, SEC_BB = 1.12, 0.90, 0.62          # cross-section: half-width, top, flat underside
VOXEL = 0.006
N_BONES_MAIN, N_BONES_SPIRAL = 8, 16               # 24 bones per tentacle

# right-side tentacles: name, azimuth deg from front, [(rho, z, azimuth drift deg)], spiral R0, turns, twist deg (underside toward front)
TENT_R = [
    ("A", 17,  [(0.15, 1.26, 0), (0.29, 1.06, 2), (0.34, 0.76, 6), (0.33, 0.44, 10), (0.37, 0.19, 14), (0.50, 0.09, 18)], 0.130, 1.60, 25),
    ("B", 52,  [(0.15, 1.28, 0), (0.35, 1.13, 0), (0.48, 0.95, -4), (0.53, 0.76, -8), (0.54, 0.62, -10)],                0.135, 1.70, 70),
    ("C", 92,  [(0.15, 1.30, 0), (0.31, 1.22, 0), (0.43, 1.11, 2), (0.50, 1.04, 3), (0.55, 1.03, 4)],                    0.140, 1.80, 35),
    ("D", 128, [(0.15, 1.26, 0), (0.30, 1.03, -2), (0.38, 0.72, -6), (0.42, 0.40, -10), (0.50, 0.17, -13), (0.62, 0.09, -15)], 0.125, 1.60, -30),
]
# order around the body (index = tentacle id): A_R B_R C_R D_R D_L C_L B_L A_L

EYE_R = 0.092
TURRET_R = 0.112
EYE_AZ, EYE_EL = 40.0, 4.0
EYE_POS = (0.195, -0.20, 1.45)
LID_UP, LID_LO, LID_H, LID_ROLL = 33.0, 34.0, 58.0, 12.0

BEAD_BODY = 0.021
BEAD_MIN = 0.011

def srgb(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c)

PAL_WARM = [srgb(h) for h in ("F28C1A", "ED6110", "CC400A", "FAAD2E", "F59A20")]
PAL_COOL = [srgb(h) for h in ("0D4DF2", "0F2499", "0DBFCC", "CC148C", "591AA6")]
PAL_VENT = [srgb(h) for h in ("290A52", "611A8C", "8C1A80", "1A1466", "45107A")]

FPS = 24
SHOTS = [(1, 60), (61, 120), (121, 192), (193, 264), (265, 360)]
