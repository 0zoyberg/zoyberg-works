# Scoring shared by sim.py (inside Blender) and the plain-Python tools. No third-party imports.
import random

NB, NL = 80, 4


def truth_grid(truth):
    """truth_outer.json -> 80x4 grid, 1 = standing (storeys counted from the ground up)."""
    st = truth["surviving_storeys"]
    return [[1 if lv < st[i] else 0 for lv in range(NL)] for i in range(NB)]


def fallen_set(grid):
    return {(i, lv) for i in range(NB) for lv in range(NL) if not grid[i][lv]}


def iou(run_grid, truth):
    a, b = fallen_set(run_grid), fallen_set(truth)
    if not a and not b:
        return 1.0
    return len(a & b) / len(a | b)


def baselines(truth, draws=100, seed=1349):
    """IoU of: no collapse, total collapse, random collapse with the same number of fallen cells."""
    none = [[1] * NL for _ in range(NB)]
    allf = [[0] * NL for _ in range(NB)]
    nf = len(fallen_set(truth))
    cells = [(i, lv) for i in range(NB) for lv in range(NL)]
    rng = random.Random(seed)
    vals = []
    for _ in range(draws):
        g = [[1] * NL for _ in range(NB)]
        for i, lv in rng.sample(cells, nf):
            g[i][lv] = 0
        vals.append(iou(g, truth))
    return {"no_quake": iou(none, truth), "everything_falls": iou(allf, truth),
            "random_same_count_mean": sum(vals) / len(vals), "random_same_count_max": max(vals),
            "truth_fallen_cells": nf, "draws": draws, "seed": seed}
