#!/usr/bin/env python3
"""Smilodon duel montage (from Archelon v1): two films side by side + lab UI from events.json + synth sound.
usage: montage.py A.mp4 A_events.json B.mp4 B_events.json refs_dir out.mp4 [max_frames]
"""
import sys, json, subprocess, math, wave, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

A, AE, B, BE, REFS, OUT = sys.argv[1:7]
MAXF = int(sys.argv[7]) if len(sys.argv) > 7 else 900
W, H, FPS = 1080, 1350, 30
PW = 522; PH = round(PW * 1350 / 1080)  # 652
PX = (12, 546); PY = 128
LABELS = ("FABLE 5.2", "OPUS 5.5")
ACC_COL = ((255, 170, 60), (110, 190, 255))  # per-model accent

# fonts: Inter on Linux, Helvetica Neue / Menlo on Mac
def _font(cands, s):
    for p, idx in cands:
        if os.path.exists(p):
            try: return ImageFont.truetype(p, s, index=idx)
            except Exception: pass
    return ImageFont.load_default()
FI = "/usr/share/fonts/opentype/inter/"; HN = "/System/Library/Fonts/HelveticaNeue.ttc"
fB = lambda s: _font([(FI + "Inter-Bold.otf", 0), (HN, 1)], s)
fS = lambda s: _font([(FI + "Inter-SemiBold.otf", 0), (HN, 10), (HN, 1)], s)
fM = lambda s: _font([(FI + "Inter-Medium.otf", 0), (HN, 10), (HN, 0)], s)
fMono = lambda s: _font([("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 0), ("/System/Library/Fonts/Menlo.ttc", 1)], s)

STAGE_NAME = {"00_armature": "ARMATURE", "00_skull": "SKULL", "01_bones": "BONES", "02_blobs": "MUSCLE BLOBS",
              "03_forms": "CLAY FORMS", "04_detail": "DETAIL", "05_fine_detail": "FINE DETAIL", "05_fur": "FUR",
              "06_paint": "PAINT", "07_alive": "ALIVE"}
PIPE = [("SKULL", 0, 1.5), ("BONES", 1.5, 7), ("MUSCLE", 7, 10.5), ("SKIN", 10.5, 13), ("FUR", 13, 16.5),
        ("PAINT", 16.5, 19), ("ALIVE", 19, 21), ("360°", 21, 30)]

def load_ev(p):
    d = json.load(open(p)); fr = d["frames"]
    return fr
EV = (load_ev(AE), load_ev(BE))

# ---------- static background ----------
BG = Image.new("RGB", (W, H), (11, 13, 16))
d = ImageDraw.Draw(BG)
d.text((24, 22), "SMILODON · 10,000+ YEARS AGO · PULLED FROM THE LA BREA TAR PITS", font=fS(19), fill=(130, 138, 150))
d.text((24, 50), "FROM SKULL TO LIVING ANIMAL", font=fB(46), fill=(245, 245, 245))
for i in range(2):
    x = PX[i]
    d.rounded_rectangle((x - 2, PY - 2, x + PW + 1, PY + PH + 1), 14, outline=(40, 45, 52), width=2)
    # stats card
    d.rounded_rectangle((x, 792, x + PW, 1050), 14, fill=(19, 22, 27), outline=(36, 40, 47), width=2)
# refs strip
d.text((24, 1146), "REFERENCES  ·  SAME PROMPT  ·  SAME 8 IMAGES", font=fS(17), fill=(120, 128, 140))
refs = [("SKULL", "ref_skull.jpg"), ("FRONT", "ref_front.jpg"), ("LEFT", "ref_left.jpg"),
        ("BACK", "ref_back.jpg"), ("RIGHT", "ref_right.jpg")]
tw, th = 196, 150; gap = (W - 24 * 2 - tw * 5) / 4
for k, (lab, fn) in enumerate(refs):
    im = Image.open(os.path.join(REFS, fn)).convert("RGB")
    s = max(tw / im.width, th / im.height); im = im.resize((round(im.width * s) + 1, round(im.height * s) + 1))
    im = im.crop(((im.width - tw) // 2, (im.height - th) // 2, (im.width - tw) // 2 + tw, (im.height - th) // 2 + th))
    m = Image.new("L", (tw, th), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, tw - 1, th - 1), 10, fill=255)
    x = round(24 + k * (tw + gap)); y = 1174
    BG.paste(im, (x, y), m)
    d.rounded_rectangle((x, y, x + tw - 1, y + th - 1), 10, outline=(55, 60, 68), width=2)
    d.rounded_rectangle((x + 8, y + th - 32, x + 8 + d.textlength(lab, font=fS(15)) + 16, y + th - 8), 6, fill=(0, 0, 0))
    d.text((x + 16, y + th - 29), lab, font=fS(15), fill=(235, 235, 235))
BGA = np.asarray(BG).copy()

SKEL = Image.open(os.path.join(REFS, "ref_skull.jpg")).convert("RGB")

def reader(p):
    return subprocess.Popen(["ffmpeg", "-v", "error", "-i", p, "-vf", f"scale={PW}:{PH}:flags=lanczos",
                             "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
RA, RB = reader(A), reader(B)
PMASK = Image.new("L", (PW, PH), 0); ImageDraw.Draw(PMASK).rounded_rectangle((0, 0, PW - 1, PH - 1), 12, fill=255)
PM = (np.asarray(PMASK)[..., None] / 255.0).astype(np.float32)

def fmt_int(v): return f"{int(v):,}"
def fmt_v(v):
    return f"{v/1e6:.2f}M" if v >= 1e6 else (f"{v/1e3:.0f}K" if v >= 1e3 else str(int(v)))

def ease(x): x = max(0, min(1, x)); return x * x * (3 - 2 * x)

enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                        "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "17",
                        "-pix_fmt", "yuv420p", "/tmp/smil_video.mp4"], stdin=subprocess.PIPE)

prev_stage = [None, None]; stage_flash = [-99, -99]
events_log = []  # for sound
last = [None, None]
for f in range(MAXF):
    t = f / FPS
    fa = RA.stdout.read(PW * PH * 3); fb = RB.stdout.read(PW * PH * 3)
    if len(fa) < PW * PH * 3 or len(fb) < PW * PH * 3: break
    frame = BGA.copy()
    for i, buf in enumerate((fa, fb)):
        img = np.frombuffer(buf, np.uint8).reshape(PH, PW, 3)
        reg = frame[PY:PY + PH, PX[i]:PX[i] + PW]
        frame[PY:PY + PH, PX[i]:PX[i] + PW] = (img * PM + reg * (1 - PM)).astype(np.uint8)
    im = Image.fromarray(frame)
    dr = ImageDraw.Draw(im, "RGBA")
    # timer
    ts = f"{int(t//60):02d}:{t%60:04.1f}"
    dr.text((W - 24, 70), ts, font=fMono(34), fill=(245, 245, 245), anchor="rm")
    for i in range(2):
        e = EV[i][min(f, len(EV[i]) - 1)]
        x = PX[i]; ac = ACC_COL[i]
        st = e["stage"]
        if st != prev_stage[i]:
            if prev_stage[i] is not None: stage_flash[i] = f; events_log.append(("stage", t, st, i))
            prev_stage[i] = st
        # model label
        lab = LABELS[i]; lw = dr.textlength(lab, font=fB(24))
        dr.rounded_rectangle((x + 12, PY + 12, x + 12 + lw + 26, PY + 52), 10, fill=(0, 0, 0, 190))
        dr.ellipse((x + 22, PY + 27, x + 32, PY + 37), fill=ac)
        dr.text((x + 38, PY + 32), lab, font=fB(24), fill=(255, 255, 255), anchor="lm")
        if e.get("xray"):
            dr.rounded_rectangle((x + PW - 110, PY + 12, x + PW - 12, PY + 52), 10, fill=(40, 120, 255, 210))
            dr.text((x + PW - 61, PY + 32), "X-RAY", font=fB(20), fill=(255, 255, 255), anchor="mm")
        # stage name in card
        cy = 806
        dr.text((x + 20, cy), "STAGE", font=fS(15), fill=(120, 128, 140))
        k = ease((f - stage_flash[i]) / 6)
        col = tuple(int(255 * (1 - k) + c * k) for c in (255, 255, 255))
        dr.text((x + 20, cy + 20), STAGE_NAME.get(st, st).upper(), font=fB(34), fill=ac if f - stage_flash[i] < 12 else (250, 250, 250))
        rows = [("BONES", fmt_int(e["bones"])), ("STROKES", fmt_int(e["strokes"])),
                ("VERTICES", fmt_v(e["vertices"])), ("PAINT", e["paint_layer"])]
        for r, (k_, v) in enumerate(rows):
            yy = cy + 72 + r * 34
            dr.text((x + 20, yy), k_, font=fS(17), fill=(120, 128, 140))
            dr.text((x + PW - 20, yy - 2), v, font=fMono(22), fill=(240, 240, 240), anchor="ra")
        # accuracy bar
        yy = cy + 72 + 4 * 34 + 6
        acc = float(e["accuracy"])
        dr.text((x + 20, yy), "ACCURACY", font=fS(17), fill=(120, 128, 140))
        dr.text((x + PW - 20, yy - 4), f"{acc:.1f}%", font=fMono(26), fill=ac, anchor="ra")
        by = yy + 30
        dr.rounded_rectangle((x + 20, by, x + PW - 20, by + 10), 5, fill=(38, 42, 50))
        if acc > 0:
            dr.rounded_rectangle((x + 20, by, x + 20 + (PW - 40) * acc / 100, by + 10), 5, fill=ac)
        # sound hooks
        cur = (e["bones"], e["blobs"], e["strokes"] // 2500, e["paint_layer"])
        if last[i] is not None and cur != last[i]:
            events_log.append(("tick", t, None, i))
        last[i] = cur
    # pipeline bar
    py = 1062; x0 = 24; tot = W - 48; segw = (tot - 7 * 6) / 8
    for k_, (nm, s0, s1) in enumerate(PIPE):
        sx = x0 + k_ * (segw + 6)
        done = t >= s1; act = s0 <= t < s1
        fill = (36, 40, 47) if not (done or act) else ((60, 66, 76) if done else (245, 245, 245))
        dr.rounded_rectangle((sx, py, sx + segw, py + 40), 8, fill=fill)
        if act:
            p = (t - s0) / (s1 - s0)
        dr.text((sx + segw / 2, py + 20), nm, font=fB(16), fill=(15, 15, 15) if act else (200, 205, 212), anchor="mm")
    dr.text((24, py + 52), "PIPELINE", font=fS(14), fill=(90, 96, 106))
    # hook card 0–1.4 s
    if t < 1.5:
        a = 1 - ease((t - 1.1) / 0.4)
        ov = Image.new("RGBA", (W, PH), (8, 9, 11, int(235 * a)))
        sk = SKEL.copy(); s = 760 / sk.width; sk = sk.resize((760, round(sk.height * s)))
        sk = sk.crop((0, max(0, (sk.height - 380) // 2), 760, max(0, (sk.height - 380) // 2) + 380))
        skm = Image.new("L", sk.size, int(255 * a))
        ov.paste(sk, ((W - 760) // 2, 70), skm)
        od = ImageDraw.Draw(ov)
        od.text((W / 2, 500), "Found: one skull.", font=fB(48), fill=(255, 255, 255, int(255 * a)), anchor="mm")
        od.text((W / 2, 562), "Claude gave it its face back.", font=fB(48), fill=(255, 190, 90, int(255 * a)), anchor="mm")
        im.paste(ov, (0, PY), ov)
    # end banner 28.2+
    if t >= 28.2:
        a = ease((t - 28.2) / 0.4)
        dr.rounded_rectangle((60, PY + PH - 150, W - 60, PY + PH - 30), 18, fill=(0, 0, 0, int(215 * a)))
        ea, eb = EV[0][min(f, len(EV[0]) - 1)], EV[1][min(f, len(EV[1]) - 1)]
        dr.text((W / 2, PY + PH - 122), "MATCH TO REFERENCE", font=fS(18), fill=(160, 166, 176, int(255 * a)), anchor="mm")
        dr.text((W / 2 - 30, PY + PH - 72), f"FABLE {float(ea['accuracy']):.1f}%", font=fB(40), fill=ACC_COL[0] + (int(255 * a),), anchor="rm")
        dr.text((W / 2, PY + PH - 72), "vs", font=fM(26), fill=(200, 200, 200, int(255 * a)), anchor="mm")
        dr.text((W / 2 + 30, PY + PH - 72), f"OPUS {float(eb['accuracy']):.1f}%", font=fB(40), fill=ACC_COL[1] + (int(255 * a),), anchor="lm")
    enc.stdin.write(np.asarray(im.convert("RGB")).tobytes())
enc.stdin.close(); enc.wait()
NF = f

# ---------- sound ----------
SR = 44100; dur = NF / FPS + 0.5
buf = np.zeros(int(SR * dur), np.float32)
rng = np.random.default_rng(7)
def add(t0, sig, g=1.0):
    i = int(t0 * SR); j = min(len(buf), i + len(sig))
    if i < len(buf): buf[i:j] += g * sig[:j - i]
def click(p=2600, d=0.05):
    n = int(SR * d); tt = np.arange(n) / SR
    return (np.sin(2 * np.pi * p * tt) * np.exp(-tt * 90) + rng.normal(0, .3, n) * np.exp(-tt * 300)).astype(np.float32)
def whoosh(d=0.9):
    n = int(SR * d); x = rng.normal(0, 1, n).astype(np.float32)
    # moving lowpass via cumulative smoothing
    env = np.sin(np.linspace(0, np.pi, n)) ** 2
    y = np.zeros(n, np.float32); a = 0.0; out = 0.0
    k = np.linspace(0.02, 0.25, n)
    for i_ in range(n):
        out += k[i_] * (x[i_] - out); y[i_] = out
    return y * env * 1.6
def impact():
    n = int(SR * 1.4); tt = np.arange(n) / SR
    return (np.sin(2 * np.pi * (55 + 40 * np.exp(-tt * 8)) * tt) * np.exp(-tt * 3) + rng.normal(0, .4, n) * np.exp(-tt * 25)).astype(np.float32)
lastclick = [-1, -1]
for kind, t0, st, i in events_log:
    if kind == "tick" and t0 - lastclick[i] >= 0.11:
        add(t0, click(2300 + 500 * i + rng.integers(-150, 150)), 0.22); lastclick[i] = t0
    elif kind == "stage" and i == 0:
        add(max(0, t0 - 0.35), whoosh(), 0.5)
        if st == "07_alive": add(t0, impact(), 0.8)
# timer ticks at second boundaries, soft drone
for s in range(int(dur)):
    add(s, click(1200, 0.03), 0.08)
tt = np.arange(len(buf)) / SR
drone = (np.sin(2 * np.pi * 55 * tt) + 0.5 * np.sin(2 * np.pi * 82.5 * tt)) * 0.05 * np.minimum(1, tt / 2)
buf += drone.astype(np.float32)
buf /= max(1e-6, np.abs(buf).max()) / 0.85
with wave.open("/tmp/smil_audio.wav", "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((buf * 32767).astype(np.int16).tobytes())
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "/tmp/smil_video.mp4", "-i", "/tmp/smil_audio.wav",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", OUT], check=True)
print("done", NF, "frames ->", OUT)
