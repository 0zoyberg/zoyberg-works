# Strip images: truth (and optionally a run) as an 80-bay strip, storeys per bay.
#   .venv/bin/python truth_strip.py                       -> truth_strip.png
#   .venv/bin/python truth_strip.py runs/<id>.json out.png -> truth above, run below, matches black, misses red
import json, sys
from PIL import Image, ImageDraw, ImageFont
import scoring

FONT = "/System/Library/Fonts/Helvetica.ttc"
F = lambda s: ImageFont.truetype(FONT, s)
RED, INK, GREY, PAPER = (232, 69, 44), (17, 17, 17), (205, 205, 205), (255, 255, 255)
truth_j = json.load(open("data/truth_outer.json"))
truth = scoring.truth_grid(truth_j)
# strip order: unrolled wall starting at the south axis (bay 60), going east, north, west, back to south,
# so that the surviving north arc sits in the middle
ORDER = [(60 + k) % 80 for k in range(80)]
CW, CH, X0 = 22, 26, 70


def strip(dr, y0, grid, label, ref=None):
    dr.text((X0, y0 - 34), label, font=F(22), fill=INK)
    for col, bay in enumerate(ORDER):
        for lv in range(4):
            x, y = X0 + col * CW, y0 + (3 - lv) * CH
            standing = grid[bay][lv]
            if ref is None:
                fill = INK if standing else None
            else:
                same = standing == ref[bay][lv]
                fill = (INK if standing else None) if same else RED
            dr.rectangle([x + 1, y + 1, x + CW - 2, y + CH - 2], fill=fill, outline=GREY)
    for name, bay in (("S", 60), ("E", 0), ("N", 20), ("W", 40)):
        col = ORDER.index(bay)
        dr.text((X0 + col * CW + CW / 2, y0 + 4 * CH + 6), name, font=F(20), fill=INK, anchor="ma")
    dr.text((X0 + 80 * CW + CW / 2, y0 + 4 * CH + 6), "S", font=F(20), fill=INK, anchor="ma")
    for lv in range(4):
        dr.text((X0 - 10, y0 + (3 - lv) * CH + CH / 2), ("1", "2", "3", "attic")[lv], font=F(16), fill=INK, anchor="rm")


if len(sys.argv) > 2:
    run = json.load(open(sys.argv[1]))
    img = Image.new("RGB", (X0 + 80 * CW + 60, 470), PAPER)
    dr = ImageDraw.Draw(img)
    strip(dr, 70, truth, "REAL RUIN TODAY (black = standing)")
    p = run["params"]
    strip(dr, 280, run["standing"], f"RUN {run['id']}   match {100 * scoring.iou(run['standing'], truth):.1f} %   (red = differs from the real ruin)", ref=truth)
    dr.text((X0, 430), f"az {p['az']}  PGA {p['pga_g']} g  {p['f0']} Hz  {p['dur']} s  south x{p['soil_A']}  joints {p['sigma_mpa']} MPa  seed {p['seed']}", font=F(16), fill=INK)
    img.save(sys.argv[2])
else:
    img = Image.new("RGB", (X0 + 80 * CW + 60, 1080 - 520), PAPER)
    dr = ImageDraw.Draw(img)
    c = truth_j["counts"]
    strip(dr, 70, truth, f"COLOSSEUM OUTER WALL TODAY: {c['bays_standing']} of 80 bays stand (black), {c['cells_fallen']} of 320 bay-storeys lost")
    dr.text((X0, 215), "Unrolled wall, seen from outside. Surviving: entrances XXIII to LIIII + the unnumbered north arch (model bays 4 to 36).", font=F(16), fill=INK)
    # plan view, north at top
    import geom as G
    cx, cy, sc = img.width // 2, 395, 1.45
    for bay in range(80):
        (ax, ay), (bx, by) = G.pt((bay - 0.5) / 80, 0), G.pt((bay + 0.5) / 80, 0)
        standing = truth[bay][0]
        dr.line([cx + ax * sc, cy - ay * sc, cx + bx * sc, cy - by * sc], fill=INK if standing else RED, width=7 if standing else 2)
    dr.text((cx, cy - 78 * sc - 26), "N", font=F(20), fill=INK, anchor="ma")
    dr.text((cx + 94.5 * sc + 14, cy), "E", font=F(20), fill=INK, anchor="lm")
    dr.text((cx - 94.5 * sc - 14, cy), "W", font=F(20), fill=INK, anchor="rm")
    dr.text((cx, cy + 78 * sc + 6), "S", font=F(20), fill=INK, anchor="ma")
    dr.text((X0, 250), "Plan, model north at top\n(model north = 19.5 deg true).\nBlack = stands, red = lost.", font=F(16), fill=INK)
    img.save("truth_strip.png")
print("ok")
