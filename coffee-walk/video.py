"""Step 3: the video. One timeline (24 s, 30 fps, 1080x1080) used by every sub-command, so the picture, the
render lists and the sound can never disagree.

  video.py jobs preview|final     -> params/step3/render_<run>.json (which sim frames Blender must render)
  video.py compose preview|final  -> frames/comp_<mode>/c_%05d.png + work/video_<mode>.mp4 (no sound)
  video.py sound preview|final    -> work/sound_<mode>.wav
  video.py mux preview|final      -> out/preview.mp4 | out/coffee_walk_1x1.mp4
  video.py stills                 -> out/still_1..3.png

Every number drawn on screen is read from the logs: data/clip.json, data/step1, data/step3, data/noise.json,
data/sweep.csv. Text is drawn with Pillow (this ffmpeg has no drawtext).
"""
import sys, os, json, csv, math, subprocess, functools
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageChops, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(HERE)
W = H = 1080; FPS = 30; DUR = 24.0
BG = (0xF4, 0xF2, 0xEE); INK = (17, 17, 17); RED = (0xE8, 0x45, 0x2C); GREY = (104, 100, 94); LINE = (205, 201, 194); WHITE = (255, 255, 255)
FONT = "/System/Library/Fonts/Helvetica.ttc"

# ------------------------------------------------------------------ data
def J(p): return json.load(open(p))
CLIP = J("data/clip.json")
NOISE = J("data/noise.json"); NOISE_ML = NOISE["noise"]["noise_ml"]; N_RUNS = NOISE["totals"]["runs"]
SWEEP = {r["id"]: r for r in csv.DictReader(open("data/sweep.csv"))}
PLAN = J("params/step3/plan.json")          # which runs play which part (written by plan.py from the logs)
REF = PLAN["reference"]; GRID = PLAN["grid"]           # 9 sweep ids, row by row
RUNS = {}                                    # run key -> result json of the bake that is rendered
def run(key):
    """result of the bake that is rendered; before that bake exists, the logged run with the same parameters
    (PLAN["timing"]) gives the frame count and the spill time needed to write the render lists"""
    if key not in RUNS:
        p = PLAN["results"][key]
        try: d = J(p)
        except (FileNotFoundError, ValueError): d = None
        RUNS[key] = d if d and "geom" in d else J(PLAN["timing"][key])      # "geom" = written by the clean bake
    return RUNS[key]
VIEWS = {}
def view(key):
    """camera framing of the rendered pictures of a run (written by render_mesh.py)"""
    if key not in VIEWS: VIEWS[key] = J(f"data/step3/{key}_view.json")
    return VIEWS[key]

SLOW = CLIP["slow_motion"]["factor_used"]
STEP_RATE = CLIP["step_frequency"]["real_steps_per_s"]
STEP_TAG = CLIP["first_spill"]["step_label"]                  # "STEP 2 IN FRAME"
FILL_PCT = CLIP["mug"]["fill_percent"]
SLOSH_HZ = CLIP["mug"]["slosh_frequency_analytic_hz"]
FREEZE_FRAME = PLAN["freeze_frame"]                           # frame of the clip that is frozen
T_FREEZE = 1.6
CLIP_START = FREEZE_FRAME - int(round(T_FREEZE * FPS))        # first clip frame shown

# ------------------------------------------------------------------ timeline
SEC = dict(A=(0.0, T_FREEZE), B=(T_FREEZE, 3.0), C=(3.0, 5.0), D=(5.0, 8.0), E=(8.0, 10.0), F=(10.0, 16.0), G=(16.0, 21.0), Hh=(21.0, 23.0), I=(23.0, 24.0))
PREVIEW = [(1.0, 2.4), (3.2, 4.4), (5.6, 6.8), (8.4, 9.6), (11.0, 12.4), (16.4, 18.6), (21.4, 22.8)]
def times(mode):
    if mode == "final": return [k / FPS for k in range(int(DUR * FPS))]
    out = []
    for a, b in PREVIEW: out += [k / FPS for k in range(int(round(a * FPS)), int(round(b * FPS)))]
    return out

def sf(key, t_sim):
    """sim time [s] -> frame number of that run (1-based, clamped)"""
    r = run(key); return int(min(max(1, round(t_sim * r["fps"]) + 1), r["frames"]))

def g_warp(tv):
    """section G: video time since its start -> (sim time, speed). 1x, then 0.5x around the first spill of the
    worst cup, then 1x again"""
    tfs = run("hero_worst")["first_spill_t"]
    a, b = max(0.0, tfs - 0.15), tfs + 1.05          # wide enough to hold the first big spill that follows the first drop
    if tv <= a: return tv, 1.0
    if tv <= a + (b - a) / 0.5: return a + (tv - a) * 0.5, 0.5
    return b + (tv - a - (b - a) / 0.5), 1.0
G_END_SIM = None
def g_end():
    return g_warp(SEC["G"][1] - SEC["G"][0])[0]

def hero_ready(): return all(os.path.exists(PLAN["results"][k]) or os.path.exists(PLAN["timing"][k]) for k in ("hero_worst", "hero_best"))
def sim_time(t):
    """video time -> {run key: sim time} for every simulation visible at t"""
    out = {}
    if not hero_ready() and (SEC["D"][0] <= t < SEC["D"][1] or t >= SEC["G"][0]): return out
    yw = run("yw")
    if SEC["C"][0] <= t < SEC["C"][1]: out["yw"] = yw["first_spill_t"] + (t - SEC["C"][0])
    if SEC["E"][0] <= t < SEC["E"][1]: out["yw"] = yw["first_spill_t"] + (SEC["C"][1] - SEC["C"][0]) + (t - SEC["E"][0])
    if SEC["D"][0] <= t < SEC["D"][1]:
        for k in ("hero_worst", "hero_best"):
            end = run(k)["frames"] / run(k)["fps"]; out[k] = min(end, end - 2.2 + (t - SEC["D"][0]))
    if SEC["F"][0] <= t < SEC["F"][1]:
        for i in GRID: out["g_" + i] = t - SEC["F"][0]
    if SEC["G"][0] <= t < SEC["G"][1]:
        ts, _ = g_warp(t - SEC["G"][0])
        for k in ("hero_worst", "hero_best"): out[k] = ts
    if SEC["Hh"][0] <= t < SEC["I"][1]:
        for k in ("hero_worst", "hero_best"): out[k] = run(k)["frames"] / run(k)["fps"]
    return out

def jobs(mode):
    need = {}
    for t in times(mode):
        for k, ts in sim_time(t).items(): need.setdefault(k, set()).add(sf(k, ts))
    for k, fr in sorted(need.items()):
        p = dict(key=k, result=PLAN["results"][k], mesh_dir=f"cache/b_{k}/mesh", frames=sorted(fr), res=PLAN["res"][k], samples=PLAN["samples"][k], out_dir=f"frames/m_{k}")
        json.dump(p, open(f"params/step3/rm_{k}.json", "w"), indent=1)
        print(k, len(fr), "frames, res", PLAN["res"][k])

# ------------------------------------------------------------------ drawing helpers
@functools.lru_cache(None)
def font(size, bold=True): return ImageFont.truetype(FONT, size, index=1 if bold else 0)
def tw(d, s, f): b = d.textbbox((0, 0), s, font=f); return b[2] - b[0]
def text(d, xy, s, size, fill=INK, bold=True, anchor="la"): d.text(xy, s, font=font(size, bold), fill=fill, anchor=anchor)
def pill(d, x, y, s, size, fg=INK, bg=WHITE, pad=(16, 9), bold=True, anchor="l", dot=None):
    f = font(size, bold); w = tw(d, s, f) + (size * 0.9 if dot else 0); h = size
    if anchor == "r": x = x - w - 2 * pad[0]
    if anchor == "c": x = x - (w + 2 * pad[0]) / 2
    d.rounded_rectangle([x, y, x + w + 2 * pad[0], y + h + 2 * pad[1]], radius=(h + 2 * pad[1]) / 2, fill=bg)
    tx = x + pad[0]
    if dot:
        r = size * 0.28; d.ellipse([tx, y + pad[1] + h / 2 - r, tx + 2 * r, y + pad[1] + h / 2 + r], fill=dot); tx += size * 0.9
    d.text((tx, y + pad[1] + h / 2), s, font=f, fill=fg, anchor="lm")
    return x + w + 2 * pad[0]
def ease(x): x = min(1.0, max(0.0, x)); return x * x * (3 - 2 * x)
def lerp(a, b, k): return a + (b - a) * k
def fade(t, t0, d=0.25): return ease((t - t0) / d)
def blend(a, b, k):
    if k <= 0: return a
    if k >= 1: return b
    return Image.blend(a, b, k)
def overlay(base, draw_fn, alpha):
    """draw_fn draws on a transparent layer; composited with opacity alpha"""
    if alpha <= 0: return base
    lay = Image.new("RGBA", base.size, (0, 0, 0, 0)); draw_fn(ImageDraw.Draw(lay), lay)
    if alpha < 1: lay.putalpha(lay.getchannel("A").point(lambda v: int(v * alpha)))
    out = base.convert("RGBA"); out.alpha_composite(lay); return out.convert("RGB")

@functools.lru_cache(maxsize=64)
def real_frame(n): return Image.open(f"frames/real/r_{n:04d}.png").convert("RGB")
@functools.lru_cache(maxsize=96)
def sim_png(key, f):
    p = f"frames/m_{key}/{key}_{f:04d}.png"
    if not os.path.exists(p): raise FileNotFoundError(p)
    return Image.open(p).convert("RGB")

def sim_patch(key, ts, pxmm, head_mm=20.0, max_half_mm=None):
    """the simulation window of a run at sim time ts: the whole domain width, from the domain floor to head_mm above
    the rim, scaled to pxmm pixels per mm. Returns (image, x of the cup axis in it, y of the cup's outer bottom in it)"""
    m = view(key); N = m["res"]; S = m["ortho_scale_m"]
    hw = m["domain_half_m"] if max_half_mm is None else min(m["domain_half_m"], max_half_mm / 1000)
    x0, x1 = -hw, hw; z0, z1 = m["zmin_m"], min(m["zmax_m"], m["cup_height_m"] + head_mm / 1000)
    u = lambda x: N / 2 + (x - m["cam_x_m"]) / S * N; v = lambda z: N / 2 - (z - m["cam_z_m"]) / S * N
    size = (max(2, int(round((x1 - x0) * 1000 * pxmm))), max(2, int(round((z1 - z0) * 1000 * pxmm))))
    im = sim_png(key, sf(key, ts)).resize(size, Image.LANCZOS, box=(u(x0), v(z1), u(x1), v(z0)))
    return im, size[0] / 2, (z1 + m["bottom_m"]) * 1000 * pxmm

def put_sim(canvas, key, ts, pxmm, cx, base_y, head_mm=20.0, border=1.0, dxy=(0, 0), max_half_mm=None):
    """paste a sim window so that the cup axis is at cx and the cup's outer bottom at base_y (canvas px)"""
    im, ax, by = sim_patch(key, ts, pxmm, head_mm, max_half_mm)
    x = int(round(cx - ax + dxy[0])); y = int(round(base_y - by + dxy[1]))
    canvas.paste(im, (x, y))
    if border > 0:
        c = tuple(int(lerp(BG[i], LINE[i], border)) for i in range(3))
        ImageDraw.Draw(canvas).rounded_rectangle([x - 1, y - 1, x + im.size[0], y + im.size[1]], radius=6, outline=c, width=2)
    return (x, y, x + im.size[0], y + im.size[1])

def chrome(d, real=False):
    """title and label, the same on every frame"""
    pill(d, 36, 34, "WHY COFFEE SPILLS", 30, bg=WHITE if real else BG)
    pill(d, W - 36, 38, "REAL BLENDER FLUID SIM", 22, fg=GREY, bg=WHITE if real else BG, anchor="r", pad=(14, 8))

def ml_label(key_or_row):
    """spilled-mL text of a sweep row, with the three classes of score.md"""
    r = key_or_row
    if r["spill_class"] == "none": return "0 mL"
    if r["spill_class"] == "small": return f"<{NOISE_ML:.0f} mL"
    return f"{float(r['spilled_ml']):.0f} mL"
def hero_ml(key):
    r = run(key)
    if not r["crossed_wall"]: return "0 mL", "none"
    if r["spilled_ml"] < NOISE_ML: return f"<{NOISE_ML:.0f} mL", "small"
    return f"{r['spilled_ml']:.0f} mL", "clear"
def cup_line(key):
    p = run(key)["params"]; return f"{p['cup']['name'].upper()} CUP · {p['fill'] * 100:.0f} % FULL"

# ------------------------------------------------------------------ real clip parts
MUG = PLAN["mug_px"]            # in the frozen frame (source pixels): axis x, rim y, outer width, anchor point, surface polyline
Z1 = 1.0; Q1 = tuple(MUG["anchor"])   # no zoom on the frozen frame (was 3.4x: too soft); the graphics sit on the full frame
def real_view(n, k):
    """clip frame n; k = 0 the plain 1:1 crop (left 1080 px of the frame), k = 1 zoomed on the mug"""
    s = lerp(1.0, Z1, k); P = MUG["anchor"]; Q = (lerp(P[0], Q1[0], k), lerp(P[1], Q1[1], k))
    im = real_frame(n)
    if k <= 0: return im.crop((0, 0, W, H)), (lambda x, y: (x, y))
    out = im.transform((W, H), Image.AFFINE, (1 / s, 0, P[0] - Q[0] / s, 0, 1 / s, P[1] - Q[1] / s), resample=Image.BICUBIC)
    return out, (lambda x, y: (Q[0] + s * (x - P[0]), Q[1] + s * (y - P[1])))

def real_tags(d, a_small=True):
    pill(d, 36, H - 36 - 44, f"REAL · {SLOW}x SLOW-MO", 26, dot=RED)

# where the graphics sit on the frozen frame (source pixels of frame 250, read by eye at 2x and 5x zoom)
FOOT1 = (232, 878)              # heel of the rear foot: heel strike 1 (frame 177)
FOOT2 = (655, 1046)             # toe of the front foot: heel strike 2 (frame 236), the step of the first spill
RULER_TOP = (589, 178)          # front rim of the mug, where the ruler starts
MUG_TILT = 6.0                  # degrees the mug leans in the frozen frame

def ptext(lay, xy, s, size, fill=WHITE, anchor="la", bold=True, shadow=190):
    """text straight on the photo: a soft dark shadow under it instead of a panel"""
    f = font(size, bold)
    if shadow:
        sh = Image.new("RGBA", lay.size, (0, 0, 0, 0)); ImageDraw.Draw(sh).text(xy, s, font=f, fill=(0, 0, 0, shadow), anchor=anchor)
        lay.alpha_composite(sh.filter(ImageFilter.GaussianBlur(6))); lay.alpha_composite(sh.filter(ImageFilter.GaussianBlur(2)))
    ImageDraw.Draw(lay).text(xy, s, font=f, fill=fill, anchor=anchor)

def pline(lay, pts, fill, width):
    sh = Image.new("RGBA", lay.size, (0, 0, 0, 0)); ImageDraw.Draw(sh).line(pts, fill=(0, 0, 0, 150), width=width + 2)
    lay.alpha_composite(sh.filter(ImageFilter.GaussianBlur(3))); ImageDraw.Draw(lay).line(pts, fill=fill, width=width)

def step_marks(base, tc, a1, a2):
    """the two steps seen in the frame, written on the floor next to the feet"""
    def d1(d, lay):
        x1, y1 = tc(*FOOT1); bx = x1 - 20
        pline(lay, [(bx, y1 - 34), (bx, y1 + 16)], WHITE + (255,), 4); ptext(lay, (bx - 16, y1 - 9), "STEP 1", 40, anchor="rm")
    def d2(d, lay):
        x2, y2 = tc(*FOOT2); bx = x2 + 34; top = y2 - 128
        pline(lay, [(x2 + 6, y2 - 8), (bx, y2 - 40)], RED + (255,), 3); pline(lay, [(bx, top), (bx, top + 140)], RED + (255,), 5)
        ptext(lay, (bx + 18, top - 4), STEP_TAG.replace(" IN FRAME", ""), 58)
        ptext(lay, (bx + 18, top + 62), f"{STEP_RATE:.1f} STEPS/S", 40)
        ptext(lay, (bx + 18, top + 114), "COUNTED IN FRAME", 24, fill=(235, 232, 226))
    return overlay(overlay(base, d1, a1), d2, a2)

def mug_marks(base, tc, s, a_spill, a_fill):
    """at the mug: red line along the liquid surface, FIRST SPILL, and the ruler with the fill"""
    def spill(d, lay):
        pts = [tc(*p) for p in MUG["surface"]]
        pline(lay, pts, RED + (255,), 4); x, y = pts[-1]
        d.line([(x + 5, y - 5), (x + 46, y - 44)], fill=RED + (255,), width=2)
        pill(d, x + 40, y - 44 - 40, "FIRST SPILL", 26, fg=WHITE, bg=RED, pad=(14, 8))
    def fill(d, lay):
        m = view("yw"); pxmm = MUG["outer_width"] * s / ((m["cup_R_m"] + m["wall_m"]) * 2000)       # the ruler is to the mug's scale
        depth = CLIP["mug"]["inside_depth_cm"] * 10 * pxmm; coffee = CLIP["mug"]["coffee_depth_cm"] * 10 * pxmm
        px, py = tc(*RULER_TOP); t = Image.new("RGBA", lay.size, (0, 0, 0, 0)); td = ImageDraw.Draw(t)
        td.line([(px, py), (px, py + depth)], fill=INK + (255,), width=2)
        for i in range(int(round(CLIP["mug"]["inside_depth_cm"])) + 1):
            yy = py + depth - i * 10 * pxmm; td.line([(px, yy), (px + 9, yy)], fill=INK + (255,), width=2)
        td.line([(px, py), (px + 9, py)], fill=INK + (255,), width=2)
        td.line([(px - 5, py + depth), (px - 5, py + depth - coffee)], fill=RED + (255,), width=5)
        lay.alpha_composite(t.rotate(-MUG_TILT, resample=Image.BICUBIC, center=(px, py)))
        lx, ly = FILL_AT
        ptext(lay, (lx, ly), f"FILL ~{FILL_PCT:.0f} %", 40); ptext(lay, (lx, ly + 44), "MEASURED BY RULER", 24, fill=(235, 232, 226))
    return overlay(overlay(base, spill, a_spill), fill, a_fill)

FILL_AT = (432, 80)             # top left of the fill label, above the mug (canvas px)
def freeze_view(t):
    """the frozen frame at video time t with its graphics, one after another (t beyond 2.6 s = everything shown)"""
    im, tc = real_view(FREEZE_FRAME, 0)
    im = step_marks(im, tc, fade(t, T_FREEZE + 0.03, 0.2), fade(t, T_FREEZE + 0.2, 0.2))
    return mug_marks(im, tc, 1.0, fade(t, T_FREEZE + 0.5, 0.2), fade(t, T_FREEZE + 0.8, 0.2))

# ------------------------------------------------------------------ sections
def yw_place(k):
    """your-walk sim window: k = 0 aligned with the real mug in the zoomed frozen frame, k = 1 large and centred"""
    m = view("yw"); outer_mm = (m["cup_R_m"] + m["wall_m"]) * 2000
    s0 = MUG["outer_width"] * Z1 / outer_mm
    ax0 = Q1[0] + Z1 * (MUG["axis_x"] - MUG["anchor"][0]); rim0 = Q1[1] + Z1 * (MUG["rim_y"] - MUG["anchor"][1])
    base0 = rim0 + (m["cup_height_m"] + m["bottom_m"]) * 1000 * s0
    return lerp(s0, 6.0, k), lerp(ax0, 540.0, k), lerp(base0, 950.0, k)

def frame_A(t):
    n = CLIP_START + int(round(t * FPS)); im, _ = real_view(min(n, FREEZE_FRAME), 0)
    d = ImageDraw.Draw(im); chrome(d, True); real_tags(d); return im

def frame_B(t):
    im = freeze_view(t)
    d = ImageDraw.Draw(im); chrome(d, True); real_tags(d); return im

def sim_C(t):
    yw = run("yw"); ts = sim_time(t)["yw"]; k = ease((t - 3.15) / 0.9)
    s, cx, by = yw_place(k)
    im = Image.new("RGB", (W, H), BG); put_sim(im, "yw", ts, s, cx, by, head_mm=30.0, border=k)
    d = ImageDraw.Draw(im); chrome(d)
    a = fade(t, 3.8, 0.3)
    def draw(d, lay):
        pill(d, 60, 130, "SIM", 44, fg=WHITE, bg=INK, pad=(22, 12))
        txt = f"SIM SPILLS: STEP {yw['first_spill_step']}" if yw["crossed_wall"] else "SIM: NO SPILL"
        d.text((60, 232), txt, font=font(66), fill=RED if yw["crossed_wall"] else INK)
        d.text((62, 318), f"SAME MUG, SAME FILL, {STEP_RATE:.1f} STEPS/S  ·  REAL CLIP: {STEP_TAG}", font=font(25, False), fill=GREY)
    return overlay(im, draw, a)

def frame_C(t):
    b = sim_C(t)
    if t < 3.7:
        a = freeze_view(t)
        d = ImageDraw.Draw(a); chrome(d, True); real_tags(d)
        return blend(a, b, ease((t - 3.0) / 0.7))
    return b

HERO_PX = 3.6; HERO_X = {"hero_worst": 270.0, "hero_best": 810.0}; HERO_BASE = 800.0
def heroes(im, tsim, dxy=None, border=1.0):
    boxes = {}
    for k in ("hero_worst", "hero_best"):
        boxes[k] = put_sim(im, k, tsim[k], HERO_PX, HERO_X[k], HERO_BASE, head_mm=22.0, border=border, dxy=(dxy or {}).get(k, (0, 0)))
    return boxes

def frame_D(t):
    im = Image.new("RGB", (W, H), BG); heroes(im, sim_time(t)); d = ImageDraw.Draw(im); chrome(d)
    a = fade(t, 5.25, 0.35)
    def draw(d, lay):
        for k in ("hero_worst", "hero_best"):
            s, cls = hero_ml(k); x = HERO_X[k]
            d.text((x, 168), s + " SIM", font=font(78), fill=RED if cls == "clear" else INK, anchor="mm")
            d.text((x, 232), cup_line(k), font=font(27), fill=INK, anchor="mm")
        p = run("hero_worst")["params"]
        d.text((W / 2, 968), f"SAME WALK FOR BOTH: {p['n_steps']} STEPS AT {p['step_freq']:.1f} STEPS/S, SHAKY HAND", font=font(27), fill=INK, anchor="mm")
        d.text((W / 2, 1012), "SPILLED = HOW MUCH THE COFFEE LEVEL DROPPED", font=font(24, False), fill=GREY, anchor="mm")
    return overlay(im, draw, a)

def frame_E(t):
    im = Image.new("RGB", (W, H), BG); s, cx, by = yw_place(1.0)
    put_sim(im, "yw", sim_time(t)["yw"], s, cx, by, head_mm=30.0)
    d = ImageDraw.Draw(im); chrome(d)
    half = 2 * STEP_RATE; near = abs(half - SLOSH_HZ) / SLOSH_HZ < 0.10
    def draw(d, lay):
        d.text((60, 118), "COFFEE SLOSHES", font=font(40), fill=INK); d.text((60, 164), f"~{SLOSH_HZ:.1f} /S", font=font(84), fill=RED)
        d.text((62, 258), "THIS MUG, FROM THE FORMULA", font=font(23), fill=GREY)
        d.text((W - 60, 118), "YOU STEP", font=font(40), fill=INK, anchor="ra"); d.text((W - 60, 164), f"{STEP_RATE:.1f} /S", font=font(84), fill=INK, anchor="ra")
        d.text((W - 62, 258), "COUNTED FROM THE CLIP", font=font(23), fill=GREY, anchor="ra")
        if near: d.text((W / 2, 326), "your step rhythm is close to half the slosh rhythm", font=font(36), fill=INK, anchor="mm")
        d.text((W / 2, 372), "TYPICAL MUG: ~3.65 /S (MAYER & KRECHETNIKOV 2012)", font=font(23), fill=GREY, anchor="mm")
    return overlay(im, draw, fade(t, 8.0, 0.3))

TILE_PX = 1.7; TILE_HALF_MM = 52.0        # every tile shows the same 104 mm wide window at the same scale
def tile_text(i):
    r = SWEEP[i]; ref = SWEEP[REF]
    if r["cup"] != ref["cup"]: return r["cup"].upper(), "CUP"
    if r["fill_pct"] != ref["fill_pct"]: return f"{float(r['fill_pct']):.0f} %", "FULL"
    return f"{float(r['step_freq']):.1f}", "STEPS/S"
def frame_F(t):
    im = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(im); chrome(d)
    tl = t - SEC["F"][0]
    n = int(round(N_RUNS * ease(tl / 1.0)))
    d.text((60, 118), f"{n} RUNS", font=font(64), fill=INK)
    ref = SWEEP[REF]
    d.text((W - 60, 124), "EACH TILE: ONE THING CHANGED FROM", font=font(22), fill=GREY, anchor="ra")
    d.text((W - 60, 154), f"{ref['cup'].upper()} CUP · {float(ref['fill_pct']):.0f} % FULL · {float(ref['step_freq']):.1f} STEPS/S", font=font(24), fill=INK, anchor="ra")
    ts = sim_time(t)
    for j, i in enumerate(GRID):
        col, row = j % 3, j // 3; x0 = 40 + col * 336; yb = 216 + row * 272 + 250
        put_sim(im, "g_" + i, ts["g_" + i], TILE_PX, x0 + 89, yb - 15 * TILE_PX, head_mm=14.0, max_half_mm=TILE_HALF_MM)
        big, small = tile_text(i); r = SWEEP[i]; tx = x0 + 192
        d.text((tx, yb - 232), big, font=font(32 if len(big) > 5 else 40), fill=INK); d.text((tx, yb - 188), small, font=font(22), fill=GREY)
        ml, cls = hero_ml("g_" + i); a = fade(t, SEC["F"][0] + 0.5 + 0.07 * j, 0.3)      # number of the bake that is on screen
        c = RED if cls == "clear" else INK
        c = tuple(int(lerp(BG[q], c[q], a)) for q in range(3)); g = tuple(int(lerp(BG[q], GREY[q], a)) for q in range(3))
        d.text((tx, yb - 110), ml, font=font(36), fill=c); d.text((tx, yb - 68), "SIM", font=font(24), fill=g)
    d.text((W / 2, H - 26), f"<{NOISE_ML:.0f} mL = SPILLED, BUT TOO LITTLE FOR THIS SIM TO MEASURE", font=font(23, False), fill=GREY, anchor="mm")
    return im

def hero_tables():
    """per-run tables for section G: cup sway [mm] and 'spilled so far' per step (see log.md, step 3)"""
    T = {}
    for k in ("hero_worst", "hero_best"):
        r = run(k); tr = r["trace"]; fps = r["fps"]; n = len(tr["t"])
        fr = np.fft.rfftfreq(n, 1 / fps); keep = fr >= 1.0
        disp = []
        for a in (np.array(tr["ax"]), np.array(tr["az"])):
            A = np.fft.rfft(a - a.mean()); X = np.zeros_like(A); X[keep] = -A[keep] / (2 * np.pi * fr[keep]) ** 2
            disp.append(np.fft.irfft(X, n) * 1000.0)
        st = np.array(r["step_times"]); vc = np.array(r["per_step"]["v_col_end_ml"]); col0 = r["col_volume_start_ml"]
        if r["crossed_wall"]:
            d = np.maximum(0.0, col0 - vc); d[:max(0, r["first_spill_step"] - 1)] = 0.0
            d = np.append(d, r["spilled_ml"]); env = np.minimum.accumulate(d[::-1])[::-1][:-1]     # never more than any later reading
        else: env = np.zeros(len(vc))
        T[k] = dict(disp=disp, st=st, so_far=env, fps=fps)
    return T
_HT = None
def HT():
    global _HT
    if _HT is None: _HT = hero_tables()
    return _HT

def step_dots(d, st, ts, y=1030):
    n = len(st) - 1; k = int(np.searchsorted(st, ts, side="right")) - 1; gap = 30; x0 = W / 2 - gap * (n - 1) / 2
    for i in range(n):
        on = i <= k and ts <= st[-1]; r = 7
        if i == k and ts - st[i] < 0.14: r = 7 + 6 * (1 - (ts - st[i]) / 0.14)
        d.ellipse([x0 + i * gap - r, y - r, x0 + i * gap + r, y + r], fill=INK if on else LINE)
    return min(k + 1, n)

def frame_G(t):
    tv = t - SEC["G"][0]; ts, speed = g_warp(tv); T = HT()
    im = Image.new("RGB", (W, H), BG); dxy = {}
    for k in ("hero_worst", "hero_best"):
        i = min(len(T[k]["disp"][0]) - 1, int(round(ts * T[k]["fps"])))
        dxy[k] = (T[k]["disp"][0][i] * HERO_PX, -T[k]["disp"][1][i] * HERO_PX)
    heroes(im, {k: ts for k in dxy}, dxy)
    d = ImageDraw.Draw(im); chrome(d)
    stn = step_dots(d, T["hero_worst"]["st"], ts, y=1044)
    d.text((40, 1044), f"STEP {stn}", font=font(24), fill=INK, anchor="lm")
    d.text((W - 40, 1044), "0.5x SLOW-MO" if speed < 1 else "REAL SPEED", font=font(24), fill=RED if speed < 1 else GREY, anchor="rm")
    for k in ("hero_worst", "hero_best"):
        r = run(k); x = HERO_X[k]
        d.text((x, 128), cup_line(k), font=font(27), fill=INK, anchor="mm")
        if r["crossed_wall"] and ts >= r["first_spill_t"]:
            d.text((x, 182), f"FIRST SPILL: STEP {r['first_spill_step']}", font=font(38), fill=RED, anchor="mm")
        elif not r["crossed_wall"]:
            d.text((x, 182), "NO SPILL", font=font(38), fill=INK, anchor="mm")
        done = int(np.searchsorted(T[k]["st"], ts, side="right")) - 1          # completed steps
        v = T[k]["so_far"][done - 1] if done >= 1 else 0.0
        spilled = r["crossed_wall"] and ts >= r["first_spill_t"]
        # same three classes as everywhere: nothing over the rim yet / over the rim but below the noise / measured
        s = "0 mL" if not spilled else (f"<{NOISE_ML:.0f} mL" if v < NOISE_ML else f"~{v:.0f} mL")
        d.text((x, 944), s + " SIM", font=font(60), fill=RED if spilled else INK, anchor="mm")
        d.text((x, 993), "SPILLED SO FAR", font=font(24), fill=GREY, anchor="mm")
    return im

RULE = PLAN["rule"]
def frame_H(t):
    im = Image.new("RGB", (W, H), BG); heroes(im, sim_time(t)); d = ImageDraw.Draw(im); chrome(d)
    a = fade(t, 21.15, 0.35)
    def draw(d, lay):
        d.text((W / 2, 150), RULE["line1"], font=font(76), fill=INK, anchor="mm")
        d.text((W / 2, 232), RULE["line2"], font=font(76), fill=RED, anchor="mm")
        for k in ("hero_worst", "hero_best"):
            s, cls = hero_ml(k); x = HERO_X[k]
            d.text((x, 916), s + " SIM", font=font(54), fill=RED if cls == "clear" else INK, anchor="mm")
            p = run(k)["params"]
            d.text((x, 964), f"{p['cup']['name'].upper()} · {p['fill'] * 100:.0f} % FULL · {p['n_steps']} STEPS", font=font(24), fill=GREY, anchor="mm")
        d.text((W / 2, 1026), RULE["evidence"], font=font(23), fill=INK, anchor="mm")
    return overlay(im, draw, a)

def frame_I(t):
    a = frame_H(t); b = freeze_view(SEC["C"][0])
    d = ImageDraw.Draw(b); chrome(d, True); real_tags(d)
    return blend(a, b, ease((t - 23.0) / 0.45))

def frame(t):
    if t < SEC["A"][1]: return frame_A(t)
    if t < SEC["B"][1]: return frame_B(t)
    if t < SEC["C"][1]: return frame_C(t)
    if t < SEC["D"][1]:
        im = frame_D(t); return blend(sim_C(SEC["C"][1] - 1 / FPS), im, ease((t - 5.0) / 0.3)) if t < 5.3 else im
    if t < SEC["E"][1]:
        im = frame_E(t); return blend(frame_D(SEC["D"][1] - 1 / FPS), im, ease((t - 8.0) / 0.3)) if t < 8.3 else im
    if t < SEC["F"][1]:
        im = frame_F(t); return blend(frame_E(SEC["E"][1] - 1 / FPS), im, ease((t - 10.0) / 0.3)) if t < 10.3 else im
    if t < SEC["G"][1]:
        im = frame_G(t); return blend(frame_F(SEC["F"][1] - 1 / FPS), im, ease((t - 16.0) / 0.3)) if t < 16.3 else im
    if t < SEC["Hh"][1]:
        im = frame_H(t); return blend(frame_G(SEC["G"][1] - 1 / FPS), im, ease((t - 21.0) / 0.3)) if t < 21.3 else im
    return frame_I(t)

def compose(mode, only=None):
    out = f"frames/comp_{mode}"; os.makedirs(out, exist_ok=True)
    ts = times(mode)
    for n, t in enumerate(ts):
        if only is not None and n not in only: continue
        frame(t).save(f"{out}/c_{n:05d}.png", compress_level=1)
        if n % 60 == 0: print("frame", n, "of", len(ts), flush=True)
    if only is None:
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", str(FPS), "-i", f"{out}/c_%05d.png", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16",
                        "-preset", "slow", "-movflags", "+faststart", f"work/video_{mode}.mp4"], check=True)
        print("written", f"work/video_{mode}.mp4", len(ts), "frames")

def mux(mode):
    out = "out/preview.mp4" if mode == "preview" else "out/coffee_walk_1x1.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", f"work/video_{mode}.mp4", "-i", f"work/sound_{mode}.wav", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-ar", "48000", "-shortest", "-map_metadata", "-1", "-movflags", "+faststart", out], check=True)
    print("written", out)

if __name__ == "__main__":
    cmd = sys.argv[1]; mode = sys.argv[2] if len(sys.argv) > 2 else "preview"
    if cmd == "jobs": jobs(mode)
    elif cmd == "compose": compose(mode)
    elif cmd == "mux": mux(mode)
    elif cmd == "stills":
        os.makedirs("out", exist_ok=True)
        for n, t in enumerate([float(x) for x in sys.argv[2:5]] or [2.3, 6.6, 12.2]): frame(t).save(f"out/still_{n + 1}.png"); print("still", n + 1, "t =", t)
    elif cmd == "frame":
        t = float(sys.argv[2]); frame(t).save(sys.argv[3]); print("ok", t)
