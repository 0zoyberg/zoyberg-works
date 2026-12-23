"""All main dimensions of the tower, metres."""
import math
Z_G = 11.0                                   # top of the ground storey
GH = 6.1                                     # gallery height
NG = 6
Z_F = [Z_G + GH * k for k in range(NG + 1)]  # gallery floors, last = belfry floor (47.6)
H = 56.0
R_WALL0 = 7.75                               # ground storey wall, diameter 15.5
R_COL = [7.45 - .045 * k for k in range(NG)] # ring of gallery columns
R_IN = [r - 1.22 for r in R_COL]             # inner wall of the galleries
SPR, ARC_A = 4.16, .61                       # gallery arch springing and radius
Z_ENT = 5.42                                 # bottom of the gallery cornice
# ground storey
G_SPR, G_A, G_ENT = 8.55, 1.30, 10.25
# belfry
RB = 4.75                                    # belfry wall outer radius
RB_IN = 4.0
RB_COL = 5.0
B0 = Z_F[-1]
B_SPR, B_A = 53.0, .98                       # big arches from column to column
B_ENT = 54.35
STRAP_Z = 47.0
