#!/usr/bin/env python3
"""Step 5: render the video. Everything on screen comes from data/*.json.

  build_video.py                 -> out/lipread.mp4 (1920x1080) + out/lipread_9x16.mp4 + 3 stills
  build_video.py --preview       -> out/preview/preview.mp4 (10 s made of 6 chunks) + 6 check frames
  build_video.py --only 16x9     -> only one format

Timeline (output seconds): 0-2 title on the frozen first frame, 2-30.8 silent analysis of the whole
segment, 30.8-31.6 AUDIO RESTORED, 31.6-42.8 replay of the exchange with the original audio,
42.8-44.8 final card.
"""
import json, math, os, subprocess, sys, time, wave
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA, OUT = os.path.join(ROOT, "data"), os.path.join(ROOT, "out")
VIDEO = os.path.join(ROOT, "src", "segment_silent.mp4")
AUDIO_SRC = os.path.join(ROOT, "src", "segment.mp4")
MENLO = "/System/Library/Fonts/Menlo.ttc"
FPS = 30
T_TITLE, T_BANNER, T_CARD = 2.0, 0.8, 2.0
REPLAY_A, REPLAY_B = 17.3, 28.5

# colours (BGR for cv2, RGB for PIL text)
def bgr(c): return (c[2], c[1], c[0])
BG, PANEL, LINE, GRID = (9, 10, 12), (13, 14, 17), (58, 62, 70), (30, 33, 38)
WHITE, DIM, FAINT = (236, 236, 236), (128, 133, 141), (78, 82, 90)
AMBER, ALERT, GREEN = (255, 178, 44), (255, 86, 44), (74, 222, 128)

_fonts = {}
FS = 1.0            # font scale of the current layout (9x16 uses larger type)
def font(size, bold=False):
    size = int(round(size * FS))
    k = (size, bold)
    if k not in _fonts:
        _fonts[k] = ImageFont.truetype(MENLO, size, index=1 if bold else 0)
    return _fonts[k]

def mix(c, bg, a):
    a = max(0.0, min(1.0, a))
    return tuple(int(round(bg[i] + (c[i] - bg[i]) * a)) for i in range(3))

def mask_word(w):
    lw = w.lower()
    for bad, rep in (("motherfucking", "motherf***ing"), ("fucking", "f***ing"), ("fuckin", "f***in"), ("fucked", "f***ed"),
                     ("fucker", "f***er"), ("fuck", "f***"), ("bullshit", "bulls***"), ("shit", "s***"), ("bitch", "b****"),
                     ("asshole", "a**hole"), ("damn", "d***")):
        i = lw.find(bad)
        if i >= 0:
            return w[:i] + (rep if not w[i].isupper() else rep.capitalize()) + w[i + len(bad):]
    return w

# ----------------------------------------------------------------------------- data
T = json.load(open(os.path.join(DATA, "track.json")))
G = json.load(open(os.path.join(DATA, "gaze.json")))
SEGS = json.load(open(os.path.join(DATA, "segments.json")))["segments"]
SC = json.load(open(sys.argv[sys.argv.index("--score") + 1] if "--score" in sys.argv else os.path.join(DATA, "score_words.json")))
FR, SRC_FPS, NF = T["frames"], T["meta"]["fps"], T["meta"]["n_frames"]
SW, SH = T["meta"]["width"], T["meta"]["height"]
SHOTS = T["meta"]["shots"]
DUR = NF / SRC_FPS
T_SILENT = DUR
T0_SILENT = T_TITLE
T0_BANNER = T0_SILENT + T_SILENT
T0_REPLAY = T0_BANNER + T_BANNER
T0_CARD = T0_REPLAY + (REPLAY_B - REPLAY_A)
T_TOTAL = T0_CARD + T_CARD
PIDS = ("SMITH", "ROCK")

from mediapipe.tasks.python import vision as _v
_C = _v.FaceLandmarksConnections
MESH_EDGES = np.array(sorted({tuple(sorted((c.start, c.end))) for c in _C.FACE_LANDMARKS_TESSELATION}), dtype=np.int32)
EYE_LIDS = [[33, 246, 161, 160, 159, 158, 157, 173, 133], [33, 7, 163, 144, 145, 153, 154, 155, 133],
            [263, 466, 388, 387, 386, 385, 384, 398, 362], [263, 249, 390, 373, 374, 380, 381, 382, 362]]
LIPS_OUTER, LIPS_INNER = T["meta"]["indices"]["lips_outer"], T["meta"]["indices"]["lips_inner"]

# display only: hold the last data over track holes of up to 3 frames inside a shot (no flicker)
for pid in PIDS:
    for f in range(1, NF):
        if pid not in FR[f]["people"] and pid in FR[f - 1]["people"] and FR[f]["shot"] == FR[f - 1]["shot"]:
            if any(pid in FR[g]["people"] for g in range(f + 1, min(NF, f + 3))) and not FR[f - 1]["people"][pid].get("held", 0) >= 3:
                FR[f]["people"][pid] = dict(FR[f - 1]["people"][pid], held=FR[f - 1]["people"][pid].get("held", 0) + 1)
                if G["frames"][f][pid] is None: G["frames"][f][pid] = G["frames"][f - 1][pid]
LM = {pid: {} for pid in PIDS}            # f -> (478,3) array
for f in range(NF):
    for pid, p in FR[f]["people"].items():
        LM[pid][f] = np.array(p["landmarks"], dtype=np.float32).reshape(-1, 3)
# smoothed face height per person/track (same EMA as the crops in track.py)
FACE_H = {pid: {} for pid in PIDS}
for pid in PIDS:
    prev, prev_tr = None, None
    for f in range(NF):
        if f in LM[pid]:
            lm = LM[pid][f]; fh = float(np.linalg.norm(lm[10, :2] - lm[152, :2])); tr = FR[f]["people"][pid]["track"]
            prev = fh if (prev is None or tr != prev_tr) else 0.85 * prev + 0.15 * fh
            prev_tr = tr; FACE_H[pid][f] = prev
SERIES = {pid: dict(mo=np.full(NF, np.nan), eo=np.full(NF, np.nan), mw=np.full(NF, np.nan)) for pid in PIDS}
for f in range(NF):
    for pid, p in FR[f]["people"].items():
        SERIES[pid]["mo"][f] = p["mouth_open"]
        SERIES[pid]["eo"][f] = (p["eye_open"]["left"] + p["eye_open"]["right"]) / 2
        SERIES[pid]["mw"][f] = p["mouth_w"] / max(p["face_w"], 1)
REST_MW = {pid: (float(np.nanmedian(SERIES[pid]["mw"][SERIES[pid]["mo"] < 0.06])) if np.any(SERIES[pid]["mo"] < 0.06) else float(np.nanmedian(SERIES[pid]["mw"]))) for pid in PIDS}

def seg_at(f):
    for s in SEGS:
        if s["start_frame"] <= f <= s["end_frame"]:
            yield s

FOCUS = [None] * NF
_last = None
for f in range(NF):
    vis = [p for p in PIDS if p in FR[f]["people"]]
    speaking = [s["person"] for s in seg_at(f) if s["person"] in vis]
    if speaking:
        # two overlapping segments: prefer the one on the larger face
        _last = max(speaking, key=lambda p: FR[f]["people"][p]["face_w"])
    elif _last not in vis:
        _last = max(vis, key=lambda p: FR[f]["people"][p]["face_w"]) if vis else None
    FOCUS[f] = _last

# words read by the blind reader (normalised by score.py; blind_read.json itself is never edited)
WORDS = []                      # dict(seg, person, w, start, end, conf, status)
for s in SC["segments"]:
    for w in s["words"]:
        WORDS.append(dict(seg=s["id"], person=s["person"], w=w["w"], start=w["start"], end=w["end"], conf=w["conf"], status=w["status"]))
TRUTH = SC["truth_words"]       # dict(w, start, end, speaker, on_camera, status)
SEG_LINES = []                  # one subtitle line per segment that has words
for s in SC["segments"]:
    ws = [w for w in WORDS if w["seg"] == s["id"]]
    if ws:
        SEG_LINES.append(dict(id=s["id"], person=s["person"], words=ws, t0=ws[0]["start"], t1=max(w["end"] for w in ws)))
for i, L in enumerate(SEG_LINES):
    nxt = [M["t0"] for M in SEG_LINES[i + 1:] if M["person"] == L["person"] or M["t0"] > L["t1"]]
    L["expire"] = min([L["t1"] + 2.2] + [n for n in nxt if n > L["t0"]])

def viseme(pid, f):
    mo = SERIES[pid]["mo"][f]; wr = SERIES[pid]["mw"][f] / max(REST_MW[pid], 1e-6)
    speaking = any(s["person"] == pid for s in seg_at(f))
    if np.isnan(mo): return "--", ""
    if mo < 0.05:
        return ("CLOSED", "M B P") if speaking else ("REST", "lips closed")
    if mo < 0.2:
        if wr > 1.08: return "SPREAD", "EE S"
        if wr < 0.9: return "ROUND", "OO W"
        return "NARROW", "T D N"
    if mo < 0.5:
        return ("ROUND-OPEN", "OH AW") if wr < 0.9 else ("MID-OPEN", "EH UH")
    return "WIDE-OPEN", "AH AA"

# ----------------------------------------------------------------------------- video frames
class Reader:
    def __init__(self):
        self.cap, self.pos, self.cur = cv2.VideoCapture(VIDEO), -1, None
    def get(self, f):
        if f < self.pos:
            self.cap.release(); self.cap, self.pos = cv2.VideoCapture(VIDEO), -1
        while self.pos < f:
            ok, fr = self.cap.read()
            if not ok: break
            self.pos += 1; self.cur = fr
        return self.cur

def crop_rot(frame, center, roll_deg, src_w, out_w, out_h):
    s = out_w / src_w
    a = math.radians(roll_deg)
    ca, sa = math.cos(a) * s, math.sin(a) * s
    M = np.array([[ca, sa, 0], [-sa, ca, 0]], dtype=np.float64)
    M[:, 2] = np.array([out_w / 2, out_h / 2]) - M[:, :2] @ np.array(center, dtype=np.float64)
    img = cv2.warpAffine(frame, M, (out_w, out_h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT, borderValue=(20, 20, 20))
    return img, M

def tf(M, pts):
    pts = np.asarray(pts, dtype=np.float64)
    return (pts @ M[:, :2].T + M[:, 2])

# ----------------------------------------------------------------------------- timeline
def timeline(n):
    t = n / FPS
    if t < T0_SILENT:
        return dict(phase="title", ts=0.0, f=0, t=t, u=t / T_TITLE)
    if t < T0_BANNER:
        ts = t - T0_SILENT
        return dict(phase="silent", ts=ts, f=min(NF - 1, int(round(ts * SRC_FPS))), t=t)
    if t < T0_REPLAY:
        return dict(phase="banner", ts=REPLAY_A, f=int(round(REPLAY_A * SRC_FPS)), t=t, u=(t - T0_BANNER) / T_BANNER)
    if t < T0_CARD:
        ts = REPLAY_A + (t - T0_REPLAY)
        return dict(phase="replay", ts=ts, f=min(NF - 1, int(round(ts * SRC_FPS))), t=t)
    return dict(phase="card", ts=REPLAY_B, f=min(NF - 1, int(round(REPLAY_B * SRC_FPS))), t=t, u=(t - T0_CARD) / T_CARD)

# ----------------------------------------------------------------------------- layouts
LAYOUTS = {
    "16x9": dict(size=(1920, 1080), clip=(16, 58, 1158, 651), top=(16, 0, 1158, 58), deck=(16, 722, 1158, 346),
                 panel=(1190, 0, 730, 1080), header=(1212, 14, 688, 84), mouth=(1212, 132, 336, 336), mesh=(1564, 132, 336, 336),
                 eye=(1212, 512, 336, 112), eyegraph=(1564, 512, 336, 112), aperture=(1212, 668, 688, 124),
                 viseme=(1212, 836, 688, 92), gaze=(1212, 972, 688, 96), sub_size=46, inset=(250, 84)),
    "9x16": dict(size=(1080, 1920), clip=(0, 64, 1080, 608), top=(20, 0, 1040, 64), deck=(20, 684, 1040, 300),
                 panel=(0, 996, 1080, 924), header=(24, 1008, 1032, 96), mouth=(24, 1146, 300, 300), mesh=(345, 1146, 300, 300),
                 eye=(666, 1146, 390, 130), eyegraph=(666, 1322, 390, 124), aperture=(24, 1492, 1032, 120),
                 viseme=(24, 1658, 1032, 110), gaze=(24, 1812, 1032, 100), sub_size=40, inset=(228, 76), fs=1.3),
}

class Canvas:
    def __init__(self, w, h):
        self.img = np.zeros((h, w, 3), np.uint8); self.img[:] = bgr(BG)
        self.texts = []
    def text(self, xy, s, size=15, color=WHITE, bold=False, anchor="la"):
        self.texts.append((xy, s, size, color, bold, anchor))
    def flush(self):
        im = Image.fromarray(cv2.cvtColor(self.img, cv2.COLOR_BGR2RGB))
        d = ImageDraw.Draw(im)
        for xy, s, size, color, bold, anchor in self.texts:
            d.text(xy, s, font=font(size, bold), fill=tuple(color), anchor=anchor)
        return cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2BGR)

_MEASURE = ImageDraw.Draw(Image.new("RGB", (8, 8)))

def wrap_center(c, cx, y, s, size, color, maxw, bold=False, gap=1.35):
    """Centered text, wrapped to maxw. Returns the y after the last line."""
    words, lines, cur = s.split(" "), [], ""
    for wd in words:
        t = (cur + " " + wd).strip()
        if cur and tw(t, size, bold) > maxw:
            lines.append(cur); cur = wd
        else:
            cur = t
    if cur: lines.append(cur)
    for ln in lines:
        c.text((cx, y), ln, size, color, bold, "mm"); y += size * FS * gap
    return y

def tw(s, size, bold=False):
    return font(size, bold).getlength(s)

SHORT = {"MOUTH CROP / LIP CONTOUR": "MOUTH", "FACE MESH 478 PTS": "MESH", "EYE OPENNESS  4 s": "OPENNESS 4 s"}

def frame_box(c, r, label=None, right=None, color=LINE):
    x, y, w, h = r
    cv2.rectangle(c.img, (x, y), (x + w, y + h), bgr(color), 1, cv2.LINE_AA)
    if label and right and tw(label, 13) + tw(right[0], 13) + 14 > w:
        label = SHORT.get(label, label)
    if label:
        c.text((x, y - 7), label, 13, DIM, anchor="ls")
    if right:
        c.text((x + w, y - 7), right[0], 13, right[1], anchor="rs")

def corners(img, x0, y0, x1, y1, L, col, th=2):
    for (x, y, dx, dy) in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
        cv2.line(img, (int(x), int(y)), (int(x + dx * L), int(y)), col, th, cv2.LINE_AA)
        cv2.line(img, (int(x), int(y)), (int(x), int(y + dy * L)), col, th, cv2.LINE_AA)

def graph(c, r, series, f, window_s, vmax, color, fill=True, shade=None, label_val=None):
    """Scrolling graph: `series` indexed by source frame, the right edge is `f`."""
    x, y, w, h = r
    for gy in (0.25, 0.5, 0.75):
        cv2.line(c.img, (x, int(y + h * gy)), (x + w, int(y + h * gy)), bgr(GRID), 1)
    n = int(window_s * SRC_FPS)
    if shade:
        for a, b in shade:
            xa = x + w - (f - a) / n * w; xb = x + w - (f - b) / n * w
            xa, xb = max(x, min(x + w, xa)), max(x, min(x + w, xb))
            if xb > xa:
                sub = c.img[y + 1:y + h, int(xa):int(xb)]
                sub[:] = (sub * 0.75 + np.array(bgr(AMBER)) * 0.10).astype(np.uint8)
    pts, run = [], []
    for g in range(max(0, f - n), f + 1):
        v = series[g]
        if np.isnan(v):
            if len(run) > 1: pts.append(run)
            run = []
            continue
        px = x + w - (f - g) / n * w
        py = y + h - 3 - min(1.0, v / vmax) * (h - 8)
        run.append((px, py))
    if len(run) > 1: pts.append(run)
    for run in pts:
        arr = np.array(run, dtype=np.int32)
        if fill:
            poly = np.vstack([arr, [arr[-1, 0], y + h - 1], [arr[0, 0], y + h - 1]])
            ov = c.img.copy(); cv2.fillPoly(ov, [poly], bgr(color)); cv2.addWeighted(ov, 0.16, c.img, 0.84, 0, c.img)
        cv2.polylines(c.img, [arr], False, bgr(color), 1, cv2.LINE_AA)
    cv2.line(c.img, (x + w - 1, y), (x + w - 1, y + h), bgr(color), 1)
    cv2.rectangle(c.img, (x, y), (x + w, y + h), bgr(LINE), 1)

# ----------------------------------------------------------------------------- clip with overlays
def ray_exit(o, d, w, h):
    ts = []
    for oo, dd, lim in ((o[0], d[0], w - 1), (o[1], d[1], h - 1)):
        if dd > 1e-6: ts.append((lim - oo) / dd)
        elif dd < -1e-6: ts.append((0 - oo) / dd)
    return min(ts) if ts else 0

def draw_clip(c, L, frame, st, scan_phase):
    x, y, w, h = L["clip"]
    f, phase = st["f"], st["phase"]
    s = w / SW
    img = cv2.resize(frame, (w, h), interpolation=cv2.INTER_AREA)
    if phase in ("title",):
        img = (img * 0.55).astype(np.uint8)
    glow = np.zeros_like(img)
    people = FR[f]["people"]
    show = phase in ("silent", "replay", "banner")
    labels = []
    if show:
        for pid in PIDS:
            if pid not in people: continue
            p = people[pid]; g = p["gaze"]; gz = G["frames"][f][pid]
            o = np.array(g["origin"]); d = np.array(g["dir"])
            looking = bool(gz and gz["looking_at"])
            low = p["low_res"]
            if looking:
                if gz["mode"] == "in_frame":
                    tgt = np.array(gz["target"]); end = o + d * float((tgt - o) @ d); locked = ("box", tgt)
                else:
                    end = o + d * max(0, ray_exit(o, d, SW, SH) - 6); locked = ("edge", end)
            else:
                end = o + d * min(90 + 420 * g["inplane"], max(0, ray_exit(o, d, SW, SH) - 6)); locked = None
            a, b = (o * s), (end * s)
            col = bgr(AMBER)
            inten = 1.0 if looking else 0.42
            if low: inten *= 0.8
            colv = tuple(int(v * inten) for v in col)
            if low and not looking:       # dashed for the low-res face
                nseg = max(2, int(np.linalg.norm(b - a) / 10))
                for k in range(0, nseg, 2):
                    p0 = a + (b - a) * k / nseg; p1 = a + (b - a) * (k + 1) / nseg
                    cv2.line(glow, tuple(p0.astype(int)), tuple(p1.astype(int)), colv, 1, cv2.LINE_AA)
            else:
                cv2.line(glow, tuple(a.astype(int)), tuple(b.astype(int)), colv, 2 if looking else 1, cv2.LINE_AA)
            for key in ("left", "right"):
                ic = np.array(p["iris"][key]) * s
                cv2.circle(glow, tuple(ic.astype(int)), max(2, int(p["face_w"] * s * 0.022)), colv, 1, cv2.LINE_AA)
            if locked:
                e = b
                if locked[0] == "box":
                    e = locked[1] * s
                    cv2.circle(glow, tuple(e.astype(int)), 13, col, 1, cv2.LINE_AA)
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        cv2.line(glow, (int(e[0] + dx * 9), int(e[1] + dy * 9)), (int(e[0] + dx * 19), int(e[1] + dy * 19)), col, 2, cv2.LINE_AA)
                    labels.append(((e[0] + 22, e[1] - 16), f"LOCK {gz['looking_at']}", AMBER, "la"))
                else:
                    n2 = np.array([-d[1], d[0]])
                    tip, base = e, e - d * 16
                    tri = np.array([tip, base + n2 * 8, base - n2 * 8], dtype=np.int32)
                    cv2.fillPoly(glow, [tri], col)
                    cv2.circle(glow, tuple((e - d * 30).astype(int)), 9, col, 1, cv2.LINE_AA)
                    lx = min(max(e[0] - d[0] * 46, 8), w - 8); ly = min(max(e[1] - d[1] * 46 + 22, 26), h - 12)
                    anchor = "ra" if lx > w * 0.72 else "la"
                    labels.append(((lx, ly), f"LOCK {gz['looking_at']} / OFF-SCREEN", AMBER, anchor))
            # face tag
            bx = np.array(p["box"]) * s
            corners(img, bx[0], bx[1], bx[2], bx[3], max(6, (bx[2] - bx[0]) * 0.14), bgr(DIM), 1)
            tag = f"ID {pid}  {p['face_w']:.0f}px" + ("  LOW-RES" if low else "")
            labels.append(((bx[0], bx[1] - 8), tag, ALERT if low else WHITE, "ls"))
        # bracket on the current speaker's mouth
        fo = FOCUS[f]
        if fo and fo in people:
            lp = np.array(people[fo]["lips"]["outer"]) * s
            x0, y0, x1, y1 = lp[:, 0].min(), lp[:, 1].min(), lp[:, 0].max(), lp[:, 1].max()
            pad = max(7, (x1 - x0) * 0.32)
            corners(img, x0 - pad, y0 - pad, x1 + pad, y1 + pad, max(5, pad * 0.9), bgr(WHITE), 2)
            if (x1 - x0) > 34:
                cv2.polylines(img, [lp.astype(np.int32)], True, bgr(AMBER), 1, cv2.LINE_AA)
            labels.append(((x1 + pad + 8, (y0 + y1) / 2), "LIPS", WHITE, "lm"))
        if not any(pid in people for pid in PIDS):
            # no face lock: show the real tile search pattern of track.py (640x540 tiles, stride 320x270)
            tiles = [(tx, ty) for ty in range(0, SH - 540 + 1, 270) for tx in range(0, SW - 640 + 1, 320)]
            tx, ty = tiles[scan_phase % len(tiles)]
            cv2.rectangle(glow, (int(tx * s), int(ty * s)), (int((tx + 640) * s), int((ty + 540) * s)), bgr(ALERT), 1, cv2.LINE_AA)
            for k in range(1, 4):
                yy = int((ty + 540 * k / 4) * s); cv2.line(glow, (int(tx * s), yy), (int((tx + 640) * s), yy), tuple(int(v * 0.35) for v in bgr(ALERT)), 1)
            labels.append(((int(tx * s) + 8, int(ty * s) + 8), f"SCAN TILE {scan_phase % len(tiles) + 1:02d}/{len(tiles)}  x2", ALERT, "la"))
            labels.append(((w - 14, 14), "NO FACE LOCK  /  FACES UNDER 34 PX OR TURNED AWAY", ALERT, "ra"))
        img = cv2.add(img, cv2.add(glow, (cv2.GaussianBlur(glow, (0, 0), 5) * 1.3).clip(0, 255).astype(np.uint8)))
        # eye-zoom insets, lower-left of the clip
        iw, ih = L["inset"]
        for k, pid in enumerate(PIDS):
            ix, iy = 12 + k * (iw + 10), h - ih - 12
            sub = img[iy:iy + ih, ix:ix + iw]
            if pid in people and f in LM[pid]:
                p = people[pid]; lm = LM[pid][f]
                ec = (np.array(p["eye_center"]["left"]) + np.array(p["eye_center"]["right"])) / 2
                cr, M = crop_rot(frame, ec, p["head"]["roll"], 0.78 * FACE_H[pid][f], iw, ih)
                for lid in EYE_LIDS:
                    cv2.polylines(cr, [tf(M, lm[lid, :2]).astype(np.int32)], False, bgr(WHITE), 1, cv2.LINE_AA)
                for ii in (468, 473):
                    pt = tf(M, lm[ii, :2][None])[0]
                    cv2.circle(cr, tuple(pt.astype(int)), max(3, int(ih * 0.11)), bgr(AMBER), 1, cv2.LINE_AA)
                    cv2.circle(cr, tuple(pt.astype(int)), 1, bgr(AMBER), -1, cv2.LINE_AA)
                sub[:] = cr
                looking = bool(G["frames"][f][pid] and G["frames"][f][pid]["looking_at"])
                cv2.rectangle(img, (ix, iy), (ix + iw, iy + ih), bgr(AMBER if looking else LINE), 1, cv2.LINE_AA)
                labels.append(((ix + 5, iy - 5), f"EYES {pid}", AMBER if looking else WHITE, "ls"))
            else:
                sub[:] = (sub * 0.25).astype(np.uint8)
                cv2.rectangle(img, (ix, iy), (ix + iw, iy + ih), bgr(FAINT), 1, cv2.LINE_AA)
                labels.append(((ix + iw / 2, iy + ih / 2), f"{pid}: NO SIGNAL", FAINT, "mm"))
                labels.append(((ix + 5, iy - 5), f"EYES {pid}", FAINT, "ls"))
    c.img[y:y + h, x:x + w] = img
    cv2.rectangle(c.img, (x, y), (x + w - 1, y + h - 1), bgr(LINE), 1)
    for (lx, ly), s_, col, anchor in labels:
        # dark plate behind small labels for legibility
        bb = _MEASURE.textbbox((x + lx, y + ly), s_, font=font(13, True), anchor=anchor)
        x0, y0, x1, y1 = max(x, int(bb[0]) - 4), max(y, int(bb[1]) - 3), min(x + w, int(bb[2]) + 4), min(y + h, int(bb[3]) + 3)
        if x1 > x0 and y1 > y0:
            c.img[y0:y1, x0:x1] = (c.img[y0:y1, x0:x1] * 0.35).astype(np.uint8)
        c.text((x + lx, y + ly), s_, 13, col, True, anchor)

# ----------------------------------------------------------------------------- panel
def draw_header(c, L, st):
    x, y, w, h = L["header"]
    f, phase = st["f"], st["phase"]
    replay = phase in ("replay", "card") or (phase == "banner")
    c.text((x, y + 2), "LIP ANALYSIS", 26, WHITE, True)
    fo = FOCUS[f]
    if phase == "title": chip, col = "STANDBY", DIM
    elif replay: chip, col = "REPLAY + AUDIO", GREEN
    elif fo is None: chip, col = "SEARCHING", ALERT
    else: chip, col = "LIVE", AMBER
    cx = x + tw("LIP ANALYSIS", 26, True) + 18
    cw = int(tw(chip, 14, True)) + 20
    cv2.rectangle(c.img, (int(cx), y + 5), (int(cx) + cw, y + 5 + int(26 * FS)), bgr(col), 1, cv2.LINE_AA)
    c.text((cx + 10, y + 5 + 13 * FS), chip, 14, col, True, "lm")
    c.text((x + w, y + 4), f"FRAME {f + 1:04d}/{NF}", 15, WHITE, False, "ra")
    c.text((x + w, y + 4 + 21 * FS), f"T+{st['ts']:05.2f}s  {SRC_FPS:.0f} FPS SRC", 13, DIM, False, "ra")
    if replay:
        parts = [("SIGNAL: ", DIM), ("VIDEO + AUDIO", GREEN), ("  ·  AUDIO: ", DIM), ("RESTORED", GREEN), ("  ·  MODEL: ", DIM), ("CLAUDE", WHITE)]
    else:
        parts = [("SIGNAL: ", DIM), ("VIDEO ONLY", WHITE), ("  ·  AUDIO: ", DIM), ("NONE", ALERT), ("  ·  MODEL: ", DIM), ("CLAUDE", WHITE)]
    px = x
    for s_, col in parts:
        c.text((px, y + 50 * (1 + (FS - 1) * 0.6)), s_, 15, col, col != DIM); px += tw(s_, 15, col != DIM)
    cv2.line(c.img, (x, y + h - 2), (x + w, y + h - 2), bgr(LINE), 1)

def draw_mouth(c, L, frame, st):
    r = L["mouth"]; x, y, w, h = r
    f = st["f"]; fo = FOCUS[f]
    frame_box(c, r, "MOUTH CROP / LIP CONTOUR", (f"TARGET {fo}" if fo else "NO TARGET", AMBER if fo else ALERT))
    if fo and f in LM[fo]:
        p = FR[f]["people"][fo]; lm = LM[fo][f]
        cr, M = crop_rot(frame, p["mouth_center"], p["head"]["roll"], 0.62 * FACE_H[fo][f], w - 2, h - 2)
        for idx, col in ((LIPS_OUTER, AMBER), (LIPS_INNER, WHITE)):
            pts = tf(M, lm[idx, :2])
            cv2.polylines(cr, [pts.astype(np.int32)], True, bgr(col), 1, cv2.LINE_AA)
            for q in pts:
                cv2.circle(cr, (int(q[0]), int(q[1])), 2, bgr(col), -1, cv2.LINE_AA)
        a, b = tf(M, lm[[13, 14], :2])
        cv2.line(cr, tuple(a.astype(int)), tuple(b.astype(int)), bgr(ALERT), 1, cv2.LINE_AA)
        c.img[y + 1:y + h - 1, x + 1:x + w - 1] = cr
        c.text((x + 8, y + h - 10), f"APERTURE {p['mouth_open']:.2f}", 13, WHITE, True, "ls")
        if p["low_res"]:
            c.text((x + w - 8, y + h - 10), f"LOW-RES {p['face_w']:.0f}px", 13, ALERT, True, "rs")
    else:
        c.img[y + 1:y + h - 1, x + 1:x + w - 1] = bgr(PANEL)
        c.text((x + w / 2, y + h / 2), "NO MOUTH IN VIEW", 14, FAINT, False, "mm")

def draw_mesh(c, L, st):
    r = L["mesh"]; x, y, w, h = r
    f = st["f"]; fo = FOCUS[f]
    c.img[y + 1:y + h - 1, x + 1:x + w - 1] = bgr(PANEL)
    if fo and f in LM[fo]:
        p = FR[f]["people"][fo]; lm = LM[fo][f].astype(np.float64)
        frame_box(c, r, "FACE MESH 478 PTS", (f"YAW {p['head']['yaw']:+.0f}  PITCH {p['head']['pitch']:+.0f}", WHITE))
        ctr = (lm[:468].min(0) + lm[:468].max(0)) / 2
        size = max(np.ptp(lm[:468, 0]), np.ptp(lm[:468, 1]))
        q = (lm - ctr) / size                      # real pose: the mesh is the landmarks as tracked (x, y, depth)
        sc = min(w, h) * 0.82
        px = x + w / 2 + q[:, 0] * sc; py = y + h / 2 + q[:, 1] * sc
        z = q[:, 2]; zn = (z - z[:468].min()) / (np.ptp(z[:468]) + 1e-6)     # 0 = nearest
        sub = c.img
        P = np.stack([px, py], 1).astype(np.int32)
        near = (1 - (zn[MESH_EDGES[:, 0]] + zn[MESH_EDGES[:, 1]]) / 2)
        for band, lo, hi in ((0.30, 0.0, 0.4), (0.55, 0.4, 0.7), (0.9, 0.7, 1.01)):
            sel = MESH_EDGES[(near >= lo) & (near < hi)]
            col = tuple(int(v * band) for v in bgr((150, 160, 172)))
            cv2.polylines(sub, [P[e].reshape(-1, 1, 2) for e in sel], False, col, 1, cv2.LINE_AA)
        for i in range(0, 468, 2):
            cv2.circle(sub, (int(px[i]), int(py[i])), 1, bgr(mix(WHITE, PANEL, 0.35 + 0.65 * (1 - zn[i]))), -1)
        for idx in (LIPS_OUTER, LIPS_INNER):
            cv2.polylines(sub, [P[idx].reshape(-1, 1, 2)], True, bgr(AMBER), 1, cv2.LINE_AA)
        for i in (468, 473):
            cv2.circle(sub, (int(px[i]), int(py[i])), 4, bgr(AMBER), 1, cv2.LINE_AA)
        # yaw dial
        dx, dy = x + w - 34, y + h - 30
        cv2.ellipse(sub, (dx, dy), (22, 8), 0, 0, 360, bgr(LINE), 1, cv2.LINE_AA)
        a = math.radians(p["head"]["yaw"])
        cv2.line(sub, (dx, dy), (int(dx + 22 * math.sin(a)), int(dy + 8 * math.cos(a))), bgr(AMBER), 2, cv2.LINE_AA)
    else:
        frame_box(c, r, "FACE MESH 478 PTS", ("NO MESH", ALERT))
        c.text((x + w / 2, y + h / 2), "NO FACE LOCK", 14, FAINT, False, "mm")
    cv2.rectangle(c.img, (x, y), (x + w, y + h), bgr(LINE), 1)

def draw_eye(c, L, frame, st):
    r = L["eye"]; x, y, w, h = r
    f = st["f"]; fo = FOCUS[f]
    c.img[y + 1:y + h - 1, x + 1:x + w - 1] = bgr(PANEL)
    if fo and f in LM[fo]:
        p = FR[f]["people"][fo]; lm = LM[fo][f]
        ec = (np.array(p["eye_center"]["left"]) + np.array(p["eye_center"]["right"])) / 2
        cr, M = crop_rot(frame, ec, p["head"]["roll"], 0.78 * FACE_H[fo][f], w - 2, h - 2)
        for lid in EYE_LIDS:
            cv2.polylines(cr, [tf(M, lm[lid, :2]).astype(np.int32)], False, bgr(WHITE), 1, cv2.LINE_AA)
        for ii in (468, 473):
            pt = tf(M, lm[ii, :2][None])[0]
            cv2.circle(cr, tuple(pt.astype(int)), int(h * 0.12), bgr(AMBER), 1, cv2.LINE_AA)
        c.img[y + 1:y + h - 1, x + 1:x + w - 1] = cr
        eo = SERIES[fo]["eo"][f]
        frame_box(c, r, "EYELIDS", (f"L {p['eye_open']['left']:.2f}  R {p['eye_open']['right']:.2f}", WHITE))
    else:
        frame_box(c, r, "EYELIDS", ("NO SIGNAL", ALERT))
    r2 = L["eyegraph"]
    val = SERIES[fo]["eo"][f] if fo else np.nan
    frame_box(c, r2, "EYE OPENNESS  4 s", (("--" if np.isnan(val) else f"{val:.2f}"), WHITE))
    c.img[r2[1] + 1:r2[1] + r2[3] - 1, r2[0] + 1:r2[0] + r2[2] - 1] = bgr(PANEL)
    if fo:
        graph(c, r2, SERIES[fo]["eo"], f, 4.0, 0.6, WHITE, fill=False)
    else:
        cv2.rectangle(c.img, (r2[0], r2[1]), (r2[0] + r2[2], r2[1] + r2[3]), bgr(LINE), 1)

def draw_aperture(c, L, st, env):
    r = L["aperture"]; x, y, w, h = r
    f = st["f"]; fo = FOCUS[f]
    replay = st["phase"] in ("replay", "card", "banner")
    val = SERIES[fo]["mo"][f] if fo else np.nan
    c.img[y + 1:y + h - 1, x + 1:x + w - 1] = bgr(PANEL)
    frame_box(c, r, "MOUTH APERTURE  6 s" + ("   +  AUDIO LEVEL" if replay else ""), (("--" if np.isnan(val) else f"{val:.2f}"), AMBER))
    if replay and env is not None:
        h1 = int(h * 0.6)
        if fo:
            shade = [(s["start_frame"], s["end_frame"]) for s in SEGS if s["person"] == fo]
            graph(c, (x, y, w, h1), SERIES[fo]["mo"], f, 6.0, 1.0, AMBER, shade=shade)
        e = env.copy()
        lo = int(REPLAY_A * SRC_FPS)
        e[:lo] = np.nan
        if st["phase"] == "banner": e[:] = np.nan
        graph(c, (x, y + h1, w, h - h1), e, f, 6.0, 1.0, GREEN)
    elif fo:
        shade = [(s["start_frame"], s["end_frame"]) for s in SEGS if s["person"] == fo]
        graph(c, r, SERIES[fo]["mo"], f, 6.0, 1.0, AMBER, shade=shade)
    else:
        cv2.rectangle(c.img, (x, y), (x + w, y + h), bgr(LINE), 1)
        c.text((x + w / 2, y + h / 2), "NO SIGNAL", 14, FAINT, False, "mm")

def current_word(ts):
    best = None
    for wd in WORDS:
        if wd["start"] <= ts <= wd["end"] + 0.35:
            best = wd
    return best

def draw_viseme(c, L, st):
    r = L["viseme"]; x, y, w, h = r
    f, ts = st["f"], st["ts"]; fo = FOCUS[f]
    c.img[y + 1:y + h - 1, x + 1:x + w - 1] = bgr(PANEL)
    frame_box(c, r, "VISEME (LIP GEOMETRY)", ("CONFIDENCE (WORD)", DIM))
    name, sub = viseme(fo, f) if fo else ("--", "")
    c.text((x + 16, y + h / 2 - 12), name, 34, AMBER if name not in ("REST", "--") else DIM, True, "lm")
    c.text((x + 16, y + h - 14), sub, 15, WHITE if sub else DIM, False, "ls")
    wd = current_word(ts) if st["phase"] in ("silent", "replay") else None
    if wd:
        c.text((x + w - 16, y + h / 2 - 12), f"{wd['conf']:.0f}%", 40, WHITE, True, "rm")
        c.text((x + w - 16, y + h - 14), f"WORD: {mask_word(wd['w'])}", 15, WHITE, False, "rs")
        bw = 150
        bx = x + w - 16 - int(tw("100%", 40, True)) - 20 - bw
        cv2.rectangle(c.img, (bx, y + h // 2 - 16), (bx + bw, y + h // 2 - 8), bgr(LINE), 1)
        cv2.rectangle(c.img, (bx, y + h // 2 - 16), (bx + int(bw * wd["conf"] / 100), y + h // 2 - 8), bgr(WHITE), -1)
    else:
        c.text((x + w - 16, y + h / 2 - 12), "--%", 40, FAINT, True, "rm")
        c.text((x + w - 16, y + h - 14), "WORD: --", 15, FAINT, False, "rs")

def draw_gaze(c, L, st):
    r = L["gaze"]; x, y, w, h = r
    f = st["f"]
    c.img[y + 1:y + h - 1, x + 1:x + w - 1] = bgr(PANEL)
    gf = G["frames"][f]
    now = [f"{pid} > {gf[pid]['looking_at']}" for pid in PIDS if gf[pid] and gf[pid]["looking_at"]]
    frame_box(c, r, "GAZE", (("NOW: " + "   ".join(now)) if now else "NOW: NO EYE CONTACT", AMBER if now else DIM))
    tot = max(1.0, max(G["totals"].values()))
    for k, (a, b) in enumerate((("SMITH", "ROCK"), ("ROCK", "SMITH"))):
        yy = y + 14 + k * (h - 20) // 2
        rh = (h - 28) // 2
        act = bool(gf[a] and gf[a]["looking_at"])
        val = gf["cum"][f"{a}_to_{b}"]
        col = AMBER if act else DIM
        cv2.circle(c.img, (x + 22, yy + rh // 2), 6, bgr(col), -1 if act else 1, cv2.LINE_AA)
        c.text((x + 40, yy + rh // 2), f"{a} > {b}", 17, WHITE if act else DIM, True, "lm")
        bx0, bx1 = x + int(214 * FS), x + w - int(190 * FS)
        cv2.rectangle(c.img, (bx0, yy + rh // 2 - 4), (bx1, yy + rh // 2 + 4), bgr(LINE), 1)
        cv2.rectangle(c.img, (bx0, yy + rh // 2 - 4), (bx0 + int((bx1 - bx0) * min(1, val / tot)), yy + rh // 2 + 4), bgr(col), -1)
        c.text((x + w - int(100 * FS), yy + rh // 2), f"{val:4.1f} s", 22, WHITE if act else DIM, True, "rm")
        mode = gf[a]["mode"] if gf[a] else None
        mtxt = {"in_frame": "IN FRAME", "last_seen": "LAST SEEN", "eyeline": "EYELINE", None: "--"}[mode]
        c.text((x + w - 12, yy + rh // 2), mtxt, 12, DIM if mode else FAINT, False, "rm")

# ----------------------------------------------------------------------------- subtitles
def layout_line(words, size, max_w):
    """Fixed positions for all words of a line (so words do not jump when the next one appears)."""
    sp = tw(" ", size, True) * 1.3
    rows, cur, cw = [], [], 0
    for wd in words:
        wl = tw(mask_word(wd["w"]), size, True)
        if cur and cw + sp + wl > max_w:
            rows.append((cur, cw)); cur, cw = [], 0
        cur.append((wd, cw + (sp if cur else 0), wl)); cw += wl + (sp if len(cur) > 1 else 0)
    if cur: rows.append((cur, cw))
    return rows

def draw_deck(c, L, st):
    x, y, w, h = L["deck"]
    ts, phase = st["ts"], st["phase"]
    size = L["sub_size"]
    replay = phase == "replay"
    c.text((x, y + 4), "LIP-READ OUTPUT  /  BLIND, FROM MOUTH CROPS ONLY", 13, DIM)
    c.text((x + w, y + 4), "small number = word confidence %", 13, FAINT, anchor="ra")
    cv2.line(c.img, (x, y + 24), (x + w, y + 24), bgr(GRID), 1)
    if phase in ("silent", "replay"):
        active = [Ln for Ln in SEG_LINES if Ln["t0"] <= ts < Ln["expire"] + 0.3]
        active = active[-2:]
        row_h = int((size + 34) * FS)
        blocks = []
        for Ln in active:
            rows = layout_line(Ln["words"], size, w - int(110 * FS))
            blocks.append((Ln, rows))
        total_rows = sum(len(b[1]) for b in blocks)
        top = y + int(40 * FS) + (0 if replay else max(0, (h - int(110 * FS) - total_rows * row_h) // 2))
        ry = top
        for Ln, rows in blocks:
            fade_out = 1 - max(0, (ts - Ln["expire"]) / 0.3)
            c.text((x, ry + size * FS * 0.5), Ln["person"], 14, mix(AMBER, BG, fade_out), True, "lm")
            for row, roww in rows:
                x0 = x + int(96 * FS)
                for wd, off, wl in row:
                    a = min(1.0, (ts - wd["start"]) / 0.22) * fade_out
                    if a <= 0: continue
                    col = DIM if wd["status"] == "note" else WHITE
                    if replay and wd["status"] != "note":
                        k = min(1.0, max(0.0, (ts - wd["end"]) / 0.25))
                        col = mix(GREEN if wd["status"] == "hit" else ALERT, WHITE, k)
                    c.text((x0 + off, ry), mask_word(wd["w"]), size, mix(col, BG, a), True, "la")
                    c.text((x0 + off + wl / 2, ry + size * FS + 8), f"{wd['conf']:.0f}", 14, mix(DIM, BG, a), False, "ma")
                ry += row_h
            ry += 6
        if replay:
            # what was actually said (Whisper on the restored audio)
            ay = y + h - int(116 * FS)
            cv2.line(c.img, (x, ay - 10), (x + w, ay - 10), bgr(GRID), 1)
            c.text((x, ay), "ACTUAL AUDIO  /  WHISPER", 13, GREEN)
            said = [t_ for t_ in TRUTH if REPLAY_A - 0.2 <= t_["start"] <= ts]
            # last ~2 utterances
            groups = []
            for t_ in said:
                if groups and groups[-1][0]["speaker"] == t_["speaker"] and t_["start"] - groups[-1][-1]["end"] < 1.0:
                    groups[-1].append(t_)
                else:
                    groups.append([t_])
            gy = ay + int(24 * FS)
            for grp in groups[-2:]:
                oc = grp[0]["on_camera"]
                c.text((x, gy + 13 * FS), grp[0]["speaker"], 14, AMBER if oc else DIM, True, "lm")
                px = x + int(96 * FS)
                for t_ in grp:
                    s_ = mask_word(t_["w"])
                    c.text((px, gy), s_, 24, WHITE if oc else DIM, oc, "la"); px += tw(s_ + " ", 24, oc)
                if not oc:
                    c.text((px + 6, gy + 6 * FS), "(off camera)", 14, FAINT, False, "la")
                gy += int(34 * FS)
    # speech-activity lanes with playhead
    ly = y + h - int(22 * FS) if phase != "replay" else None
    if ly:
        lx0, lx1 = x + int(96 * FS), x + w
        for k, pid in enumerate(PIDS):
            yy = ly - int(26 * FS) + k * int(16 * FS)
            c.text((x, yy + 5), pid, 12, DIM, False, "lm")
            cv2.line(c.img, (lx0, yy + 5), (lx1, yy + 5), bgr(GRID), 1)
            # tracked spans
            run = None
            for f in range(0, NF + 1):
                on = f < NF and pid in FR[f]["people"]
                if on and run is None: run = f
                if not on and run is not None:
                    cv2.line(c.img, (int(lx0 + (lx1 - lx0) * run / NF), yy + 5), (int(lx0 + (lx1 - lx0) * f / NF), yy + 5), bgr(FAINT), 3)
                    run = None
            for s in SEGS:
                if s["person"] == pid:
                    cv2.rectangle(c.img, (int(lx0 + (lx1 - lx0) * s["start_frame"] / NF), yy + 1), (int(lx0 + (lx1 - lx0) * s["end_frame"] / NF), yy + 9), bgr(AMBER), -1)
        px = int(lx0 + (lx1 - lx0) * st["f"] / NF)
        cv2.line(c.img, (px, ly - int(32 * FS)), (px, ly + 2), bgr(WHITE), 1)
        c.text((x, ly + 12 * FS), "SPEECH", 11, FAINT, False, "lm")
        c.text((lx0, ly + 12 * FS), "amber = mouth moving   grey = face tracked", 11, FAINT, False, "lm")

def draw_top(c, L, st):
    x, y, w, h = L["top"]
    c.text((x, y + h / 2), "SILENT CLIP  /  LIP + GAZE FORENSICS", 16, WHITE, True, "lm")
    t = st["ts"]
    c.text((x + w, y + h / 2), f"{int(t // 60):02d}:{t % 60:05.2f} / 00:{DUR:05.2f}", 16, DIM, False, "rm")

def draw_title(c, L, st):
    x, y, w, h = L["clip"]
    u = st["u"]
    a = min(1, u / 0.15) * (1 - max(0, (u - 0.9) / 0.1))
    cx, cy = x + w / 2, y + h / 2
    big = 70 if w > 1100 else 62
    bh = int(big * FS * 4.3)
    band = c.img[int(cy - bh / 2):int(cy + bh / 2), x:x + w]
    band[:] = (band * (1 - 0.55 * a)).astype(np.uint8)
    big = big * FS
    s1, s2 = "NO AUDIO.", "ONLY LIPS."
    c.text((cx, cy - big * 0.62), s1, big / FS, mix(WHITE, (40, 40, 40), a), True, "mm")
    c.text((cx, cy + big * 0.62), s2, big / FS, mix(AMBER, (40, 40, 40), a), True, "mm")
    lw = int(tw(s2, big / FS, True) / 2 * min(1, u / 0.3))
    cv2.line(c.img, (int(cx - lw), int(cy + big * 1.45)), (int(cx + lw), int(cy + big * 1.45)), bgr(WHITE), 1, cv2.LINE_AA)
    c.text((cx, cy + big * 1.45 + 26), "SILENT VIDEO IN  >  WORDS OUT", 16, mix(DIM, (40, 40, 40), a), False, "mm")

def draw_banner(c, L, st):
    x, y, w, h = L["clip"]
    u = st["u"]
    sub = c.img[y:y + h, x:x + w]
    sub[:] = (sub * 0.5).astype(np.uint8)
    cy = y + h // 2
    bh = int(120 * FS)
    band = c.img[cy - bh // 2:cy + bh // 2, x:x + w]
    band[:] = (band * 0.3).astype(np.uint8)
    cv2.line(c.img, (x, cy - bh // 2), (x + w, cy - bh // 2), bgr(GREEN), 1); cv2.line(c.img, (x, cy + bh // 2), (x + w, cy + bh // 2), bgr(GREEN), 1)
    blink = 1.0 if (u * 6) % 1 < 0.75 else 0.55
    c.text((x + w / 2, cy - 8 * FS), "AUDIO RESTORED", 62 if w > 1100 else 56, mix(GREEN, (20, 20, 20), blink), True, "mm")
    c.text((x + w / 2, cy + 40 * FS), "NOW CHECK THE READING AGAINST THE REAL SOUND", 16, WHITE, False, "mm")

def draw_card(c, L, st):
    W_, H_ = L["size"]
    u = st["u"]
    a = min(1, u / 0.12)
    c.img[:] = (c.img * (1 - 0.93 * a)).astype(np.uint8)
    cx = W_ / 2
    cy = H_ * 0.36
    acc = SC["accuracy_on_camera"]
    shown = int(round(acc * 100 * min(1, u / 0.35)))
    big = 190 if W_ > 1200 else 170
    c.text((cx, cy - big * FS * 0.78), "WORD ACCURACY", 44, WHITE, True, "mm")
    c.text((cx, cy), f"{shown}%", big, AMBER if acc >= 0.2 else ALERT, True, "mm")
    hits, n = SC["hits_on_camera"], SC["ref_words_on_camera"]
    yy = wrap_center(c, cx, cy + big * FS * 0.74, f"{hits} of {n} on-camera spoken words read correctly from lips alone", 22, WHITE, W_ - 120)
    # the reading, colour coded
    size = 30 if W_ > 1200 else 26
    yy += 46 * FS
    maxw = W_ - (160 if W_ > 1200 else 90)
    words = [(mask_word(wd["w"]), GREEN if wd["status"] == "hit" else (DIM if wd["status"] == "note" else ALERT)) for wd in WORDS]
    rows, cur, cw = [], [], 0
    for s_, col in words:
        wl = tw(s_ + " ", size, True)
        if cur and cw + wl > maxw: rows.append((cur, cw)); cur, cw = [], 0
        cur.append((s_, col, wl)); cw += wl
    if cur: rows.append((cur, cw))
    c.text((cx, yy - 34 * FS), "AI READING   green = matches the audio   red = wrong", 14, DIM, False, "mm")
    for row, roww in rows[:6]:
        px = cx - roww / 2
        for s_, col, wl in row:
            c.text((px, yy), s_, size, col, True, "la"); px += wl
        yy += (size + 12) * FS
    fy = H_ - 96 * FS
    fy = wrap_center(c, cx, fy, f"1 - WER vs Whisper transcript of the original audio (WER {SC['wer_on_camera']:.2f}, floored at 0). Incl. off-camera speech: {SC['accuracy_all_audio'] * 100:.0f}%", 15, DIM, W_ - 80)
    wrap_center(c, cx, fy, "face mesh, lips, gaze: MediaPipe, 478 landmarks per face. reading: Claude, blind, mouth crops only", 15, FAINT, W_ - 80)

# ----------------------------------------------------------------------------- audio
def load_env():
    """RMS envelope of the original audio per source frame (0..1)."""
    w = wave.open(os.path.join(ROOT, "src", "segment_audio.wav"))
    a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    sr = w.getframerate()
    env = np.zeros(NF, dtype=np.float32)
    for f in range(NF):
        seg = a[int(f / SRC_FPS * sr):int((f + 1.5) / SRC_FPS * sr)]
        env[f] = float(np.sqrt(np.mean(seg ** 2))) if len(seg) else 0
    env = env / (np.percentile(env, 99) + 1e-6)
    return np.clip(env, 0, 1).astype(np.float64)

def tick_events():
    ev = []
    for wd in WORDS:                               # a tick when each read word appears
        ev.append((T0_SILENT + wd["start"], 0.5, 2100))
    prev = {pid: False for pid in PIDS}
    for f in range(NF):                            # softer tick on gaze lock-on
        for pid in PIDS:
            g = G["frames"][f][pid]
            now = bool(g and g["looking_at"])
            if now and not prev[pid]: ev.append((T0_SILENT + f / SRC_FPS, 0.3, 1400))
            prev[pid] = now
    for a, b in ((s["start"], s["end"]) for s in SHOTS and []):
        pass
    for s in SHOTS[1:]:                            # shot change
        ev.append((T0_SILENT + s["start"] / SRC_FPS, 0.22, 900))
    return ev

def build_audio(path):
    sr = 44100
    n = int(T_TOTAL * sr)
    t = np.arange(n) / sr
    rng = np.random.default_rng(7)
    # low drone: two detuned low sines + filtered noise, slow swell
    drone = 0.5 * np.sin(2 * np.pi * 55 * t) + 0.32 * np.sin(2 * np.pi * 82.6 * t + 0.4) + 0.2 * np.sin(2 * np.pi * 110.3 * t)
    noise = rng.standard_normal(n)
    k = np.exp(-np.arange(400) / 90.0); k /= k.sum()
    noise = np.convolve(noise, k, mode="same") * 1.2
    drone = (drone + noise) * (0.75 + 0.25 * np.sin(2 * np.pi * 0.11 * t))
    genv = np.ones(n) * 0.085
    genv *= np.clip(t / 0.8, 0, 1)
    fade = np.clip((T0_REPLAY - t) / 0.7, 0, 1)                  # drone out when the audio comes back
    back = np.clip((t - (T0_CARD - 0.1)) / 0.5, 0, 1) * 0.6      # and back under the final card
    genv *= np.maximum(fade, back) * np.clip((T_TOTAL - t) / 0.4, 0, 1)
    out = drone * genv
    def blip(at, amp, freq, dur=0.05):
        i0 = int(at * sr); m = int(dur * sr)
        if i0 < 0 or i0 + m >= n: return
        tt = np.arange(m) / sr
        out[i0:i0 + m] += amp * 0.11 * np.sin(2 * np.pi * freq * tt) * np.exp(-tt / 0.012)
    for at, amp, fr_ in tick_events():
        if at < T0_BANNER: blip(at, amp, fr_)
    blip(0.15, 0.8, 1200, 0.08); blip(T0_SILENT, 0.6, 1600)
    # AUDIO RESTORED: rising sweep
    i0, m = int(T0_BANNER * sr), int(T_BANNER * sr)
    tt = np.arange(m) / sr
    sweep = np.sin(2 * np.pi * (180 * tt + 0.5 * 900 * tt ** 2)) * (tt / T_BANNER) ** 2 * 0.10
    out[i0:i0 + m] += sweep
    blip(T0_CARD, 0.9, 1800, 0.09); blip(T0_CARD + 0.7, 0.5, 2400, 0.06)
    stereo = np.stack([out, out], 1)
    # original audio for the replay
    tmp = os.path.join(OUT, "_orig.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{REPLAY_A}", "-t", f"{REPLAY_B - REPLAY_A}", "-i", AUDIO_SRC, "-vn", "-ac", "2", "-ar", str(sr), tmp], check=True)
    w = wave.open(tmp); o = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float64).reshape(-1, 2) / 32768
    w.close(); os.remove(tmp)
    ramp = np.clip(np.arange(len(o)) / (0.08 * sr), 0, 1) * np.clip((len(o) - np.arange(len(o))) / (0.25 * sr), 0, 1)
    o = o * ramp[:, None]
    peak = np.abs(o).max() + 1e-9
    o = o * min(1.0, 0.89 / peak) if peak > 0.89 else o
    j0 = int(T0_REPLAY * sr)
    stereo[j0:j0 + len(o)] += o[:max(0, min(len(o), n - j0))]
    stereo = np.clip(stereo, -1, 1)
    w = wave.open(path, "w"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr)
    w.writeframes((stereo * 32767).astype(np.int16).tobytes()); w.close()

# ----------------------------------------------------------------------------- render
def render_frame(L, reader, n, env):
    global FS
    FS = L.get("fs", 1.0)
    st = timeline(n)
    W_, H_ = L["size"]
    c = Canvas(W_, H_)
    px, py, pw, ph = L["panel"]
    c.img[py:py + ph, px:px + pw] = bgr(PANEL)
    if pw < W_:
        cv2.line(c.img, (px, 0), (px, H_), bgr(LINE), 1)
    else:
        cv2.line(c.img, (0, py), (W_, py), bgr(LINE), 1)
    frame = reader.get(st["f"])
    draw_top(c, L, st)
    draw_clip(c, L, frame, st, n // 2)
    draw_header(c, L, st)
    draw_mouth(c, L, frame, st)
    draw_mesh(c, L, st)
    draw_eye(c, L, frame, st)
    draw_aperture(c, L, st, env)
    draw_viseme(c, L, st)
    draw_gaze(c, L, st)
    draw_deck(c, L, st)
    if st["phase"] == "title": draw_title(c, L, st)
    if st["phase"] == "banner": draw_banner(c, L, st)
    if st["phase"] == "card":
        img = c.flush()                 # freeze the UI under the card, then draw the card on top
        c2 = Canvas(W_, H_); c2.img = img
        draw_card(c2, L, st)
        return c2.flush()
    return c.flush()

def encode(L, frames_iter, n_frames, out_path, audio=None):
    W_, H_ = L["size"]
    tmpv = out_path + ".video.mp4"
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W_}x{H_}", "-r", str(FPS), "-i", "-",
                          "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", "-r", str(FPS), tmpv], stdin=subprocess.PIPE)
    t0 = time.time()
    for i, img in enumerate(frames_iter):
        p.stdin.write(img.tobytes())
        if i % 150 == 0:
            print(f"  {os.path.basename(out_path)} frame {i}/{n_frames} {time.time() - t0:.0f}s", flush=True)
    p.stdin.close(); p.wait()
    if audio:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmpv, "-i", audio, "-map_metadata", "-1", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                        "-movflags", "+faststart", out_path], check=True)
        os.remove(tmpv)
    else:
        os.replace(tmpv, out_path)

def main():
    os.makedirs(OUT, exist_ok=True)
    env = load_env()
    n_total = int(round(T_TOTAL * FPS))
    args = sys.argv[1:]
    only = args[args.index("--only") + 1] if "--only" in args else None
    if "--preview" in args:
        pdir = os.path.join(OUT, "preview"); os.makedirs(pdir, exist_ok=True)
        chunks = [(0.6, 2.4), (5.4, 6.8), (9.6, 11.2), (24.2, 26.2), (37.4, 39.0), (43.2, 44.8)]     # 10.0 s in total
        for name in ([only] if only else ["16x9", "9x16"]):
            L = LAYOUTS[name]; reader = Reader()
            def it():
                for ci, (a, b) in enumerate(chunks):
                    n0, n1 = int(a * FPS), int(b * FPS)
                    for n in range(n0, n1):
                        img = render_frame(L, reader, n, env)
                        if n == (n0 + n1) // 2:
                            cv2.imwrite(os.path.join(pdir, f"check_{name}_{ci + 1}_t{n / FPS:05.2f}.png"), img)
                        yield img
            encode(L, it(), int(sum(b - a for a, b in chunks) * FPS), os.path.join(pdir, f"preview_{name}.mp4"))
        return
    wav = os.path.join(OUT, "_mix.wav"); build_audio(wav)
    stills = {int(25.3 * FPS): "still_1_lipread.png", 235: "still_2_gaze_lock.png", int(39.6 * FPS): "still_3_audio_check.png"}
    for name, fn in (("16x9", "lipread.mp4"), ("9x16", "lipread_9x16.mp4")):
        if only and only != name: continue
        L = LAYOUTS[name]; reader = Reader()
        def it():
            for n in range(n_total):
                img = render_frame(L, reader, n, env)
                if name == "16x9" and n in stills:
                    cv2.imwrite(os.path.join(OUT, stills[n]), img)
                yield img
        t0 = time.time()
        encode(L, it(), n_total, os.path.join(OUT, fn), wav)
        print(f"{fn}: {n_total} frames, {T_TOTAL:.1f} s, rendered in {time.time() - t0:.0f}s", flush=True)
    os.remove(wav)

if __name__ == "__main__":
    main()
