# v2 of compose.py: same frames and labels plus
#   - caption on the intact shaking part (footage there = the real normal-strength run t001_mid, out/frames_normal)
#   - caption on the collapse, big "94% MATCH" from the start of the comparison, final frame held 3 s (was 1 s)
#   - 0.3 s crossfade at the grid -> best-run cut and 0.2 s crossfade from the normal run into the best run
#   .venv/bin/python compose_v2.py [first last]   -> out/frames_final_v2/f_0000.jpg ...
# White panels, black text, one red accent (#E8452C), Helvetica.
import json, os, sys
from PIL import Image, ImageDraw, ImageFont

FONT = "/System/Library/Fonts/Helvetica.ttc"
RED, INK, GREY, WHITE, BG = (232, 69, 44), (17, 17, 17), (150, 150, 150), (255, 255, 255), (28, 28, 30)
_fc = {}


def F(size, bold=False):
    key = (size, bold)
    if key not in _fc:
        _fc[key] = ImageFont.truetype(FONT, size, index=1 if bold else 0)
    return _fc[key]


TL = json.load(open("out/timeline.json"))
N_GRID, N_MAIN, N_ORBIT, N_HOLD = 180, 390, 120, 90
TOTAL = N_GRID + N_MAIN + N_ORBIT + N_HOLD
os.makedirs("out/frames_final_v2", exist_ok=True)
NORMAL_FROM, NORMAL_TO, XF = 32, 104, 6      # main frames that show the normal-strength run; crossfade length


def panel(dr, xy, pad=(14, 8), radius=6):
    x0, y0, x1, y1 = xy
    dr.rounded_rectangle([x0 - pad[0], y0 - pad[1], x1 + pad[0], y1 + pad[1]], radius=radius, fill=WHITE)


def label(dr, x, y, parts, size, anchor="l", pad=(14, 8)):
    """parts: [(text, colour, bold)]; draws one white panel with the parts in a row. Returns the panel's right edge."""
    widths = [dr.textlength(t, font=F(size, b)) for t, c, b in parts]
    w = sum(widths)
    if anchor == "r":
        x = x - w
    elif anchor == "m":
        x = x - w / 2
    asc = size
    panel(dr, (x, y, x + w, y + asc), pad)
    cx = x
    for (t, c, b), tw in zip(parts, widths):
        dr.text((cx, y + asc / 2), t, font=F(size, b), fill=c, anchor="lm")
        cx += tw
    return x + w + pad[0]


def title(dr):
    label(dr, 40, 26, [("COLOSSEUM · 1349", INK, True)], 26)


STAGES = ["INTACT", "SHAKING", "COLLAPSE", "TODAY"]


def stage_bar(dr, active):
    x0, x1, y0, y1 = 40, 1040, 1012, 1052
    dr.rounded_rectangle([x0 - 14, y0 - 8, x1 + 14, y1 + 8], radius=6, fill=WHITE)
    w = (x1 - x0) / 4
    ai = STAGES.index(active)
    for k, s in enumerate(STAGES):
        cx = x0 + w * (k + 0.5)
        on = k == ai
        col = INK if k <= ai else GREY
        tw = dr.textlength(s, font=F(24, on))
        if on:
            dr.rectangle([cx - tw / 2 - 22, (y0 + y1) / 2 - 7, cx - tw / 2 - 8, (y0 + y1) / 2 + 7], fill=RED)
        dr.text((cx, (y0 + y1) / 2), s, font=F(24, on), fill=col, anchor="mm")
        if k:
            dr.line([x0 + w * k, y0 + 4, x0 + w * k, y1 - 4], fill=(215, 215, 215), width=2)


def grid_frame(j):
    img = Image.new("RGB", (1080, 1080), BG)
    c = 332
    for k in range(9):
        cell = Image.open(f"out/frames_cell{k}/f_{j:04d}.jpg").convert("RGB")
        x, y = 30 + (k % 3) * (c + 12), 62 + (k // 3) * (c + 12)
        img.paste(cell, (x, y))
    dr = ImageDraw.Draw(img)
    for k in range(9):
        x, y = 30 + (k % 3) * (c + 12), 62 + (k // 3) * (c + 12)
        info = TL["cells"][k]
        label(dr, x + 16, y + c - 36, [(f"RUN {TL['grid_order'][k]:03d}   ", INK, False), (f"{100 * info['iou']:.0f} %", INK, True)], 19, pad=(8, 6))
    cn = TL["counter"][j]
    dr.rectangle([0, 0, 1080, 56], fill=BG)
    label(dr, 40, 16, [("COLOSSEUM · 1349", INK, True)], 24, pad=(12, 7))
    label(dr, 1040, 16, [(f"RUN {cn['run']} / {TL['runs']}", INK, True), ("     BEST MATCH ", INK, False), (f"{100 * cn['best']:.0f} %", RED, True)], 24, anchor="r", pad=(12, 7))
    return img


def caption(img, parts, alpha=1.0, y=92):
    """Large caption in the sky band above the building (below the title row), biggest size that fits 980 px."""
    probe = ImageDraw.Draw(img)
    size = 46
    while sum(probe.textlength(t, font=F(size, True)) for t, c in parts) > 980 - 36 and size > 24:
        size -= 1
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    label(d, 540, y, [(t, c, True) for t, c in parts], size, anchor="m", pad=(18, 11))
    if alpha < 1.0:
        ov.putalpha(ov.getchannel("A").point(lambda v: int(v * alpha)))
    return Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")


def fade(j, a, b, n=6):
    """0..1 ramp in over n frames after a and out over n frames before b."""
    return max(0.0, min(1.0, (j - a + 1) / n, (b - j) / n))


def main_frame(j):
    best = Image.open(f"out/frames_main/f_{j:04d}.jpg").convert("RGB")
    if NORMAL_FROM <= j < NORMAL_TO + XF:
        img = Image.open(f"out/frames_normal/f_{j - NORMAL_FROM:04d}.jpg").convert("RGB")
        if j < NORMAL_FROM + XF:                     # ease in from the held intact frame
            img = Image.blend(best, img, (j - NORMAL_FROM + 1) / (XF + 1))
        elif j >= NORMAL_TO:                         # ease out into the best run
            img = Image.blend(img, best, (j - NORMAL_TO + 1) / (XF + 1))
    else:
        img = best
    m = TL["main"]
    if NORMAL_FROM <= j < NORMAL_TO:
        img = caption(img, [("NORMAL QUAKE STRENGTH: ", INK), ("NOT ONE ARCH FALLS", RED)], fade(j, NORMAL_FROM, NORMAL_TO))
    elif j >= NORMAL_TO + XF:
        img = caption(img, [("SOFT GROUND UNDER THE SOUTH SIDE", INK)], fade(j, NORMAL_TO + XF, N_MAIN + 6))
    dr = ImageDraw.Draw(img)
    title(dr)
    if m["slow"][j]:
        label(dr, 1040, 26, [("SLOW MOTION 0.5×", INK, True)], 22, anchor="r")
    stage_bar(dr, "SHAKING" if NORMAL_FROM <= j < NORMAL_TO + XF else m["stage"][j])
    return img


def orbit_frame(j):
    jj = min(j, N_ORBIT - 1)
    img = Image.open(f"out/frames_orbit/f_{jj:04d}.jpg").convert("RGBA")
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
    dr = ImageDraw.Draw(ov)
    title(dr)
    stage_bar(dr, "TODAY")
    if j >= 20:      # legend for the bay line
        x = 1040 - 14
        y = 26
        txt = [("same as the real ruin", INK), ("differs", RED)]
        w = sum(dr.textlength(t, font=F(20)) for t, c in txt) + 2 * 34 + 26
        panel(dr, (x - w + 14, y, x + 14, y + 22))
        cx = x - w + 14
        for t, c in txt:
            dr.rectangle([cx, y + 8, cx + 26, y + 15], fill=INK if c == INK else RED)
            dr.text((cx + 34, y + 11), t, font=F(20), fill=INK, anchor="lm")
            cx += 34 + dr.textlength(t, font=F(20)) + 26
    out = Image.alpha_composite(img, ov)
    if j >= 0:
        a = min(1.0, (j + 1) / 9.0)
        ov2 = Image.new("RGBA", img.size, (0, 0, 0, 0))
        d2 = ImageDraw.Draw(ov2)
        big = [(f"{round(100 * TL['best_iou'])}% ", RED, True), ("MATCH", INK, True)]
        w = sum(d2.textlength(t, font=F(118, b)) for t, c, b in big)
        small = f"1349 earthquake · rigid-body simulation · {TL['runs']} runs"
        ws = d2.textlength(small, font=F(27))
        pw = max(w, ws)
        x0, y0 = 540 - pw / 2, 786
        d2.rounded_rectangle([x0 - 34, y0 - 22, x0 + pw + 34, y0 + 118 + 62], radius=10, fill=WHITE)
        cx = 540 - w / 2
        for t, c, b in big:
            d2.text((cx, y0 + 59), t, font=F(118, b), fill=c, anchor="lm")
            cx += d2.textlength(t, font=F(118, b))
        d2.text((540, y0 + 118 + 24), small, font=F(27), fill=INK, anchor="mm")
        ov2.putalpha(ov2.getchannel("A").point(lambda v: int(v * a)))
        out = Image.alpha_composite(out, ov2)
    return out.convert("RGB")


first = int(sys.argv[1]) if len(sys.argv) > 2 else 0
last = int(sys.argv[2]) if len(sys.argv) > 2 else TOTAL - 1
for g in range(first, last + 1):
    if g < N_GRID:
        im = grid_frame(g)
    elif g < N_GRID + N_MAIN:
        im = main_frame(g - N_GRID)
        if g - N_GRID < 9:                           # 0.3 s crossfade from the last grid frame
            im = Image.blend(grid_frame(N_GRID - 1), im, (g - N_GRID + 1) / 10)
    else:
        im = orbit_frame(g - N_GRID - N_MAIN)
    im.save(f"out/frames_final_v2/f_{g:04d}.jpg", quality=95)
print("composed", first, "..", last)
