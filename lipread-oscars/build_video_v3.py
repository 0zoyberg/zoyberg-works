#!/usr/bin/env python3
"""build_video_v3.py: v2 re-cut with a hook (copy of build_video_v2.py, which stays as it is).

v3 changes: opens on SMITH's "Yes." (source 19.22 s) and cuts back to the walk-up (0.46 s), ends
on SMITH's close-up at 28.56 s; the panel follows the voice again; "GAZE -> ROCK" label and a
small picture of the target where the gaze lines leave the frame; SMITH's long line pops in
ACTIVE WORD. Everything below is the v2 description.

build_video_v2.py: clean, light re-edit of the lip-reading video.

Reuses (does not recompute): src/segment.mp4, data/track.json, data/gaze.json,
data/truth.json. build_video.py and out/lipread.mp4 are not touched.

Left: the clip (cropped to the panel-free area, slow pan that follows the people)
with corner brackets, pupil-anchored gaze lines, a faint face mesh, one eye inset
and word-synced subtitles. Right (or below in 9:16): a white analysis panel.

Usage
  .venv/bin/python build_video_v2.py --stats            # numbers only, no render
  .venv/bin/python build_video_v2.py --pupil-check      # 5 frames with pupil dots
  .venv/bin/python build_video_v2.py --preview 20 10    # 10 s preview from 20 s
  .venv/bin/python build_video_v2.py --final            # both files + 4 stills
"""
import argparse
import json
import math
import os
import re
import subprocess
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC_VIDEO = os.path.join(ROOT, "src", "segment.mp4")
MUSIC = os.path.join(ROOT, "src", "music_vaporware_cc0_32s.flac")
CACHE = os.path.join(ROOT, "cache", "v3")
OUT = os.path.join(ROOT, "out")
HELV = "/System/Library/Fonts/Helvetica.ttc"

SRC_FPS = 50.0
OUT_FPS = 30
DUR = 28.8
N_SRC = 1440
# output timeline: (source start s, number of output frames). Hook = SMITH's "Yes." (19.46-19.82),
# cut in the pauses around it; main part from the camera cut to the walk-up (0.46 s) to the last
# frames of SMITH's close-up (28.56 s; the 0.18 s stage shot after it is dropped)
SEGMENTS = [(19.22, 22), (0.46, 844)]
N_OUT = sum(n for _, n in SEGMENTS)
OUT_DUR = N_OUT / OUT_FPS
SEG_CUTS = {int(round(a * SRC_FPS)) for a, _ in SEGMENTS}
POP = 0.28                   # SMITH's long line: ACTIVE WORD starts 28 % larger, settles in 0.30 s
POP_T = 0.30
SRC_W, SRC_H = 1920, 1080
NAMES = ("ROCK", "SMITH")

# colours, BGR
BG = (238, 242, 244)        # #F4F2EE
INK = (20, 18, 17)          # near black
ACCENT = (44, 69, 232)      # #E8452C
GREY = (132, 138, 142)      # labels
GREY_L = (190, 196, 200)    # idle values
DIVIDER = (210, 216, 220)
AMBER = (32, 176, 255)      # #FFB020
SUB_HI = (54, 90, 255)      # #FF5A36 orange-red on the black subtitle box
WHITE = (255, 255, 255)

LIPS_OUTER = [61, 146, 91, 181, 84, 17, 314, 405, 321, 375, 291, 409, 270, 269, 267, 0, 37, 39, 40, 185]
LIPS_INNER = [78, 95, 88, 178, 87, 14, 317, 402, 318, 324, 308, 415, 310, 311, 312, 13, 82, 81, 80, 191]

MASKED = {"fucking": "f***ing", "shit": "s***"}
# Whisper gave the off-camera "Keep" (word 12) zero length (14.00-14.00). The shout's
# onset in the audio envelope is at 13.82 s, used for display and for the voice cut.
ZERO_LEN_ONSET = {12: 13.82}
# Whisper starts the first "Oh" (prob 0.13) at 4.00 s, on the slap itself (audio peak 4.02 s).
# The voice comes in at 4.10 s in the envelope: display start moved there, nothing else changed.
DISPLAY_START = {0: ("Oh", 4.10)}

CONF_J0 = 0.012     # jitter (fraction of face width) at which confidence = 100/e
GAZE_IN = (0.15, 0.25)   # in-plane gaze magnitude: lines fade in between these
MANUAL_CENTRE = {1: 975.0}   # shot 1 (walk-up + slap) has no face track: fixed crop centre
# the panel and the overlays stay on these people while the other one speaks off camera
# (Mykhailo, 19.12: "keep the panel on Smith")
KEEP_PANEL_ON = set()        # v3: the panel follows the voice again
TYPE_IN = 0.12               # s: a word types in letter by letter over its first 0.12 s
MESH_MIN_FW = 60.0           # px (source): face mesh on every tracked face wider than this
MESH_REF_FW = 291.0          # px: Smith's close-up (median); dot radius scales with face width / this


# ----------------------------------------------------------------------------- data

def smooth_runs(arr, valid, win):
    """Centred moving average inside each valid run (window shrinks at run edges)."""
    out = np.array(arr, dtype=np.float64, copy=True)
    n = len(valid)
    h = win // 2
    f = 0
    while f < n:
        if not valid[f]:
            f += 1
            continue
        a = f
        while f < n and valid[f]:
            f += 1
        b = f  # run [a, b)
        seg = np.asarray(arr[a:b], dtype=np.float64)
        cs = np.concatenate([np.zeros((1,) + seg.shape[1:]), np.cumsum(seg, axis=0)])
        for i in range(b - a):
            k = min(h, i, b - a - 1 - i)
            out[a + i] = (cs[i + k + 1] - cs[i - k]) / (2 * k + 1)
    return out


def smoothstep(x, a, b):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


class Data:
    def __init__(self):
        T = json.load(open(os.path.join(ROOT, "data", "track.json")))
        G = json.load(open(os.path.join(ROOT, "data", "gaze.json")))
        W = json.load(open(os.path.join(ROOT, "data", "truth.json")))
        frames = T["frames"]
        assert len(frames) == N_SRC
        self.shot = np.array([f["shot"] for f in frames])
        self.shots = [(s["index"], s["start"], s["end"]) for s in T["meta"]["shots"]]
        self.P = {}
        for name in NAMES:
            valid = np.zeros(N_SRC, bool)
            box = np.full((N_SRC, 4), np.nan)
            lm = np.full((N_SRC, 478, 2), np.nan, dtype=np.float32)
            gz = np.full((N_SRC, 2), np.nan)
            mo = np.full(N_SRC, np.nan)
            for i, f in enumerate(frames):
                p = f["people"].get(name)
                if not p:
                    continue
                valid[i] = True
                box[i] = p["box"]
                lm[i] = np.asarray(p["landmarks"], dtype=np.float32).reshape(478, 3)[:, :2]
                d = p["gaze"]
                gz[i] = np.asarray(d["dir"]) * d["inplane"]
                mo[i] = p["mouth_open"]
            tracked = valid.copy()
            # display only: bridge holes of up to 3 frames inside a shot (track.json unchanged)
            i = 1
            while i < N_SRC - 1:
                if not valid[i] and valid[i - 1]:
                    j = i
                    while j < N_SRC and not valid[j]:
                        j += 1
                    if j < N_SRC and j - i <= 3 and self.shot[i - 1] == self.shot[j]:
                        for k in range(i, j):
                            w = (k - (i - 1)) / (j - (i - 1))
                            for arr in (box, lm, gz, mo):
                                arr[k] = arr[i - 1] * (1 - w) + arr[j] * w
                            valid[k] = True
                    i = j
                else:
                    i += 1
            # display only: a lock shorter than 0.3 s is dropped (ROCK frames 287-295, right after the
            # cut to the wide shot: SMITH walks in front of him and the 9-frame box sits on SMITH)
            i = 0
            while i < N_SRC:
                if valid[i]:
                    j = i
                    while j < N_SRC and valid[j]:
                        j += 1
                    if j - i < 15:
                        valid[i:j] = False
                        tracked[i:j] = False
                    i = j
                else:
                    i += 1
            d = {"valid": valid, "tracked": tracked, "lm": lm, "mouth": np.nan_to_num(mo)}
            d["box"] = smooth_runs(box, valid, 9)            # ~5 output frames
            d["fw"] = d["box"][:, 2] - d["box"][:, 0]
            d["cx"] = (d["box"][:, 0] + d["box"][:, 2]) / 2
            d["cy"] = (d["box"][:, 1] + d["box"][:, 3]) / 2
            # pupils: centres of iris landmarks 468-472 and 473-477, frame pixels, not smoothed further
            d["pupA"] = lm[:, 468:473].mean(axis=1).astype(np.float64)
            d["pupB"] = lm[:, 473:478].mean(axis=1).astype(np.float64)
            d["eye"] = (d["pupA"] + d["pupB"]) / 2
            d["eye_s"] = smooth_runs(d["eye"], valid, 9)
            gs = smooth_runs(gz, valid, 15)                  # 0.3 s
            mag = np.linalg.norm(gs, axis=1)
            d["gdir"] = gs / np.maximum(mag, 1e-6)[:, None]
            d["galpha"] = np.where(valid, smoothstep(np.nan_to_num(mag), *GAZE_IN), 0.0)
            d["conf"] = self._confidence(lm, valid, d["fw"])
            self.P[name] = d
        self.gaze_frames = G["frames"]

        # ---- words, utterances, subtitle lines, speaker timeline
        words = []
        for i, w in enumerate(W["words"]):
            w = dict(w)
            if i in ZERO_LEN_ONSET:
                assert w["end"] - w["start"] < 0.02 and w["w"] == "Keep"
                w["start"] = ZERO_LEN_ONSET[i]
            if i in DISPLAY_START:
                assert w["w"] == DISPLAY_START[i][0]
                w["start"] = DISPLAY_START[i][1]
            core = re.sub(r"[^A-Za-z']", "", w["w"]).lower()
            txt = w["w"]
            if core in MASKED:
                txt = re.sub(core, MASKED[core], txt, flags=re.I)
            w["txt"] = txt
            big = re.sub(r"[,?!]", "", txt)
            if big.count(".") == 1:          # sentence dot goes, "G.I." keeps its dots
                big = big.rstrip(".")
            w["big"] = big.upper()
            words.append(w)
        self.words = words
        utts = []
        for i, w in enumerate(words):
            if utts and utts[-1]["speaker"] == w["speaker"] and w["start"] - words[i - 1]["end"] <= 0.9:
                utts[-1]["idx"].append(i)
            else:
                utts.append({"speaker": w["speaker"], "idx": [i]})
        for u in utts:
            u["start"] = words[u["idx"][0]]["start"]
            u["end"] = words[u["idx"][-1]]["end"]
        self.utts = utts
        # speaker(t): switches shortly before an utterance starts and holds until the next one
        self.switch = []
        for k, u in enumerate(utts):
            lead = 0.25 if k == 0 else min(0.25, max(0.0, (u["start"] - utts[k - 1]["end"]) / 2))
            # a line spoken off camera over the other person's shot: if that person is listed in
            # KEEP_PANEL_ON, the panel, tag and overlays stay on the person we can see, and the
            # words are not shown as ACTIVE WORD (they are not read from the lips on screen)
            fa, fb = int(u["start"] * SRC_FPS), min(N_SRC - 1, int(u["end"] * SRC_FPS))
            other = [n for n in NAMES if n != u["speaker"]][0]
            u["panel"] = u["speaker"]
            if (other in KEEP_PANEL_ON and not self.P[u["speaker"]]["valid"][fa:fb + 1].any()
                    and self.P[other]["valid"][fa:fb + 1].mean() >= 0.9):
                u["panel"] = other
            for i in u["idx"]:
                words[i]["off_panel"] = u["panel"] != u["speaker"]
            self.switch.append((u["start"] - lead, u["panel"]))
        self.spk = []
        for f in range(N_SRC):
            t = f / SRC_FPS
            s = self.switch[0][1]
            for ts, name in self.switch:
                if ts <= t:
                    s = name
            self.spk.append(s)
        # subtitle lines: an utterance, split into balanced chunks of <= 26 characters
        self.lines = []
        for u in utts:
            for chunk in self._split(u["idx"], 26):
                self.lines.append({"idx": chunk, "start": words[chunk[0]]["start"] - 0.08,
                                   "end": words[chunk[-1]]["end"] + 0.35})
        for a, b in zip(self.lines, self.lines[1:]):
            a["end"] = min(a["end"], b["start"])
        # voice regions for the sound mix: utterance +- 0.15 s
        self.regions = []
        for u in utts:
            a, b = u["start"] - 0.15, u["end"] + 0.15
            if self.regions and a <= self.regions[-1][1]:
                self.regions[-1][1] = b
            else:
                self.regions.append([max(0.0, a), min(DUR, b)])

        # ---- overlay / panel state per source frame
        step = 1.0 / 10          # 0.2 s ramp at 50 fps
        # a lock shorter than 0.3 s (ROCK, 9 frames right after the cut to the wide shot) would only
        # flash the overlays: not shown
        steady = {}
        for n in NAMES:
            v = self.P[n]["valid"].copy()
            f = 0
            while f < N_SRC:
                if v[f]:
                    g = f
                    while g < N_SRC and v[g]:
                        g += 1
                    if g - f < 15:
                        v[f:g] = False
                    f = g
                else:
                    f += 1
            steady[n] = v
        self.alpha = np.zeros(N_SRC)
        self.subj = [None] * N_SRC
        pa, ps = 0.0, None
        for f in range(N_SRC):
            s = self.spk[f]
            want = s if steady[s][f] else None
            cut = f == 0 or self.shot[f] != self.shot[f - 1] or f in SEG_CUTS
            if cut:
                a, cur = (1.0, want) if want else (0.0, None)
            elif want:
                a, cur = (min(1.0, pa + step) if ps == want else step), want
            elif ps and self.P[ps]["valid"][f] and pa > 0:
                a, cur = max(0.0, pa - step), ps
                if a == 0:
                    cur = None
            else:
                a, cur = 0.0, None
            self.alpha[f], self.subj[f] = a, cur
            pa, ps = a, cur
        # face mesh: every tracked face wider than MESH_MIN_FW, 0.2 s ramps, hard at cuts
        self.mesh_a = {}
        for n in NAMES:
            ok = steady[n] & (self.P[n]["fw"] > MESH_MIN_FW)
            ma = np.zeros(N_SRC)
            f = 0
            while f < N_SRC:
                if not ok[f]:
                    f += 1
                    continue
                g = f
                while g < N_SRC and ok[g]:
                    g += 1
                if g - f >= 15:
                    hard_in = f == 0 or self.shot[f] != self.shot[f - 1]
                    hard_out = g == N_SRC or self.shot[g] != self.shot[g - 1]
                    for h in range(f, g):
                        v = 1.0
                        if not hard_in:
                            v = min(v, (h - f + 1) * step)
                        if not hard_out:
                            v = min(v, (g - h) * step)
                        ma[h] = v
                f = g
            self.mesh_a[n] = ma
        # gaze target out of frame: gaze.json says this person looks at the other one, who is not
        # tracked in this frame. Holes up to 10 frames filled, runs under 15 frames dropped.
        self.look_off = {}
        for n in NAMES:
            o = [m for m in NAMES if m != n][0]
            lk = np.array([bool(self.P[n]["valid"][f] and not self.P[o]["valid"][f]
                                and (self.gaze_frames[f].get(n) or {}).get("looking_at") == o)
                           for f in range(N_SRC)])
            f = 0
            while f < N_SRC:                       # fill short holes inside a valid run
                if not lk[f] and f > 0 and lk[f - 1]:
                    g = f
                    while g < N_SRC and not lk[g] and self.P[n]["valid"][g] and not self.P[o]["valid"][g]:
                        g += 1
                    if g < N_SRC and lk[g] and g - f <= 10:
                        lk[f:g] = True
                    f = max(g, f + 1)
                else:
                    f += 1
            f = 0
            while f < N_SRC:
                if lk[f]:
                    g = f
                    while g < N_SRC and lk[g]:
                        g += 1
                    if g - f < 15:
                        lk[f:g] = False
                    f = g
                else:
                    f += 1
            self.look_off[n] = lk
        for u in utts:
            for i in u["idx"]:
                words[i]["pop"] = u["speaker"] == "SMITH" and len(u["idx"]) >= 4
        # mouth-open signal of whoever is the speaker, 0 where that face is not tracked
        self.mouth_sig = np.array([self.P[self.spk[f]]["mouth"][f] if self.P[self.spk[f]]["valid"][f] else 0.0
                                   for f in range(N_SRC)])
        live = self.mouth_sig[self.mouth_sig > 0]
        self.mouth_max = float(np.percentile(live, 98)) * 1.1

    @staticmethod
    def _confidence(lm, valid, fw):
        """Mouth-tracking quality from landmark stability.
        jitter = mean over the 40 lip landmarks of |p(t) - (p(t-1)+p(t+1))/2| after removing the
        common (rigid) shift, divided by the face width. confidence = 100 * exp(-jitter / J0),
        then a 0.3 s moving average. Nothing is invented: unstable landmarks -> lower number."""
        idx = LIPS_OUTER + LIPS_INNER
        pts = lm[:, idx].astype(np.float64)
        conf = np.zeros(len(valid))
        ok = np.zeros(len(valid), bool)
        for f in range(1, len(valid) - 1):
            if valid[f - 1] and valid[f] and valid[f + 1]:
                res = pts[f] - 0.5 * (pts[f - 1] + pts[f + 1])
                res -= res.mean(axis=0, keepdims=True)
                j = np.linalg.norm(res, axis=1).mean() / max(fw[f], 1.0)
                conf[f] = 100.0 * math.exp(-j / CONF_J0)
                ok[f] = True
        for f in range(len(valid)):          # run edges: copy the nearest inner value
            if valid[f] and not ok[f]:
                for d in (1, -1, 2, -2):
                    g = f + d
                    if 0 <= g < len(valid) and ok[g]:
                        conf[f] = conf[g]
                        break
        return smooth_runs(conf, valid, 15)

    def _split(self, idx, maxc):
        txt = [self.words[i]["txt"] for i in idx]
        total = len(" ".join(txt))
        if total <= maxc or len(idx) == 1:
            return [idx]
        n = math.ceil(total / maxc)
        chunks, start = [], 0
        for k in range(1, n):
            target = total * k / n
            best, pos = None, 0
            for j in range(start + 1, len(idx)):
                pos = len(" ".join(txt[:j]))
                if best is None or abs(pos - target) < best[0]:
                    best = (abs(pos - target), j)
            chunks.append(idx[start:best[1]])
            start = best[1]
        chunks.append(idx[start:])
        return [c for c in chunks if c]

    # -- time helpers
    def line_at(self, t):
        for k, ln in enumerate(self.lines):
            if ln["start"] <= t < ln["end"]:
                act = None
                for j, i in enumerate(ln["idx"]):
                    w = self.words[i]
                    nxt = self.words[ln["idx"][j + 1]]["start"] if j + 1 < len(ln["idx"]) else w["end"] + 0.12
                    if w["start"] - 0.03 <= t < max(nxt, w["start"] + 0.05):
                        act = j
                return k, act
        return None, None

    def typed(self, i, t):
        """How many characters of word i are on screen at time t (types in over TYPE_IN)."""
        w = self.words[i]
        if t < w["start"]:
            return 0
        n = len(w["txt"])
        return min(n, int((t - w["start"]) / TYPE_IN * n) + 1)

    def word_at(self, t):
        for i, w in enumerate(self.words):
            nxt = self.words[i + 1]["start"] if i + 1 < len(self.words) else 1e9
            if w["start"] - 0.03 <= t < min(max(w["end"], w["start"] + 0.05) + 0.30, max(nxt - 0.03, w["start"] + 0.05)):
                return i
        return None

    def pan(self, cw_src):
        """Left edge of the visible crop (source px) for every source frame."""
        want = np.zeros(N_SRC)
        marg = 170.0
        for _, a, b in self.shots:
            hold = {n: (None, -999) for n in NAMES}
            for f in range(a, b + 1):
                pos = {}
                for n in NAMES:
                    if self.P[n]["valid"][f]:
                        hold[n] = (self.P[n]["cx"][f], f)
                    if hold[n][0] is not None and f - hold[n][1] <= 40:
                        pos[n] = hold[n][0]
                s = self.spk[f]
                o = "SMITH" if s == "ROCK" else "ROCK"

                def lookroom(n):
                    d = self.P[n]
                    if d["valid"][f] and d["fw"][f] > 200 and d["galpha"][f] > 0.5:
                        return 0.11 * cw_src * np.sign(d["gdir"][f][0])
                    return 0.0
                if len(pos) == 2 and abs(pos["ROCK"] - pos["SMITH"]) + 2 * marg <= cw_src:
                    c = (pos["ROCK"] + pos["SMITH"]) / 2
                elif s in pos:
                    c = pos[s] + lookroom(s)
                elif o in pos:
                    c = pos[o] + lookroom(o)
                else:
                    c = MANUAL_CENTRE.get(int(self.shot[f]), np.nan)
                want[f] = c
            seg = want[a:b + 1]
            if np.all(np.isnan(seg)):
                seg[:] = SRC_W / 2
            else:   # frames with nobody known inside a tracked shot: nearest known value
                good = np.where(~np.isnan(seg))[0]
                seg[:] = np.interp(np.arange(len(seg)), good, seg[good])
            if np.ptp(seg) < 150:
                seg[:] = np.median(seg)
            else:
                ones = np.ones(len(seg), bool)
                seg[:] = smooth_runs(smooth_runs(seg, ones, 61), ones, 61)
            want[a:b + 1] = seg
        return np.round(np.clip(want - cw_src / 2, 0, SRC_W - cw_src)).astype(int)

    def gaze_targets(self, x0, cw_src):
        """Per person: common end point of the two gaze lines, source px (smoothed)."""
        out = {}
        for n in NAMES:
            d = self.P[n]
            o = "SMITH" if n == "ROCK" else "ROCK"
            tg = np.full((N_SRC, 2), np.nan)
            for f in range(N_SRC):
                if not d["valid"][f]:
                    continue
                g = self.gaze_frames[f].get(n) or {}
                if self.P[o]["valid"][f] and g.get("mode") == "in_frame" and g.get("looking_at") == o:
                    tg[f] = self.P[o]["eye"][f]        # really looking at the other face
                    continue
                org, dr = d["eye"][f], d["gdir"][f]
                lo = np.array([x0[f] + 7.0, 7.0])
                hi = np.array([x0[f] + cw_src - 7.0, SRC_H - 7.0])
                org = np.clip(org, lo, hi)
                ts = []
                for k in range(2):
                    if dr[k] > 1e-6:
                        ts.append((hi[k] - org[k]) / dr[k])
                    elif dr[k] < -1e-6:
                        ts.append((lo[k] - org[k]) / dr[k])
                tg[f] = org + dr * (min(ts) if ts else 0.0)
            out[n] = smooth_runs(tg, d["valid"], 9)
        return out


# ----------------------------------------------------------------------------- drawing helpers

_fonts, _masks = {}, {}


def font(size, bold=True):
    key = (int(round(size)), bold)
    if key not in _fonts:
        _fonts[key] = ImageFont.truetype(HELV, key[0], index=1 if bold else 0)
    return _fonts[key]


def text_mask(text, size, bold=True, spacing=0.0):
    key = (text, int(round(size)), bold, spacing)
    if key not in _masks:
        f = font(size, bold)
        asc, desc = f.getmetrics()
        if spacing:
            w = sum(f.getlength(c) for c in text) + spacing * (len(text) - 1)
        else:
            w = f.getlength(text)
        img = Image.new("L", (int(math.ceil(w)) + 2, asc + desc + 2), 0)
        dr = ImageDraw.Draw(img)
        if spacing:
            x = 0.0
            for c in text:
                dr.text((x, 0), c, font=f, fill=255)
                x += f.getlength(c) + spacing
        else:
            dr.text((0, 0), text, font=f, fill=255)
        _masks[key] = np.asarray(img)
        if len(_masks) > 4000:
            _masks.clear()
    return _masks[key]


def blend(canvas, x, y, mask, color, alpha=1.0):
    """Alpha-blend a single-channel mask in a colour onto canvas at (x, y)."""
    if alpha <= 0:
        return
    x, y = int(round(x)), int(round(y))
    h, w = mask.shape[:2]
    H, Wd = canvas.shape[:2]
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, Wd), min(y + h, H)
    if x1 <= x0 or y1 <= y0:
        return
    m = mask[y0 - y:y1 - y, x0 - x:x1 - x].astype(np.float32) * (alpha / 255.0)
    roi = canvas[y0:y1, x0:x1].astype(np.float32)
    col = np.asarray(color, np.float32)
    roi += (col - roi) * m[..., None]
    canvas[y0:y1, x0:x1] = np.clip(roi + 0.5, 0, 255).astype(np.uint8)


def blend_full(canvas, mask, color, alpha=1.0):
    """Blend a canvas-sized mask, touching only its bounding box."""
    if alpha <= 0:
        return
    x, y, w, h = cv2.boundingRect(mask)
    if w == 0 or h == 0:
        return
    blend(canvas, x, y, mask[y:y + h, x:x + w], color, alpha)


def put_text(canvas, x, y, text, size, color, bold=True, spacing=0.0, anchor="l", alpha=1.0):
    m = text_mask(text, size, bold, spacing)
    if anchor == "r":
        x -= m.shape[1]
    elif anchor == "c":
        x -= m.shape[1] / 2
    blend(canvas, x, y, m, color, alpha)
    return m.shape[1]


_gl = {}


def gaze_label(name, size, spacing):
    """'GAZE -> NAME' as one mask; the arrow is drawn (Helvetica has no arrow glyph)."""
    key = (name, size, spacing)
    if key not in _gl:
        a, b = text_mask("GAZE", size, True, spacing), text_mask(name, size, True, spacing)
        aw = int(round(1.25 * size))
        gap = int(round(0.42 * size))
        h = a.shape[0]
        m = np.zeros((h, a.shape[1] + b.shape[1] + aw + 2 * gap), np.uint8)
        m[:, :a.shape[1]] = a
        m[:, -b.shape[1]:] = b
        x0, x1 = a.shape[1] + gap, a.shape[1] + gap + aw
        yc = 0.21 * size + 0.36 * size + 1        # middle of the capital letters
        th = max(2, int(round(size / 7)))
        hd = 0.30 * size
        cv2.line(m, (fx(x0), fx(yc)), (fx(x1 - 1), fx(yc)), 255, th, cv2.LINE_AA, 4)
        pts = np.array([[fx(x1 - hd), fx(yc - hd)], [fx(x1), fx(yc)], [fx(x1 - hd), fx(yc + hd)]], np.int32)
        cv2.polylines(m, [pts], False, 255, th, cv2.LINE_AA, 4)
        _gl[key] = m
    return _gl[key]


_rr = {}


def rrect_mask(w, h, r):
    key = (int(w), int(h), int(r))
    if key not in _rr:
        s = 4
        img = Image.new("L", (key[0] * s, key[1] * s), 0)
        ImageDraw.Draw(img).rounded_rectangle([0, 0, key[0] * s - 1, key[1] * s - 1], radius=key[2] * s, fill=255)
        _rr[key] = np.asarray(img.resize((key[0], key[1]), Image.LANCZOS))
    return _rr[key]


def fx(v):          # fixed point for cv2 sub-pixel drawing (shift=4)
    return int(round(v * 16))


def crop_resize(frame, cx, cy, w, h, dw, dh):
    """Crop a w x h source window centred at (cx, cy), kept inside the frame, to dw x dh."""
    w = min(w, SRC_W)
    h = min(h, SRC_H)
    x0 = min(max(cx - w / 2, 0), SRC_W - w)
    y0 = min(max(cy - h / 2, 0), SRC_H - h)
    sx, sy = dw / w, dh / h
    M = np.array([[sx, 0, -x0 * sx], [0, sy, -y0 * sy]], dtype=np.float64)
    interp = cv2.INTER_AREA if sx < 0.8 else cv2.INTER_CUBIC
    if interp == cv2.INTER_AREA:
        xi, yi = int(round(x0)), int(round(y0))
        img = cv2.resize(frame[yi:yi + int(round(h)), xi:xi + int(round(w))], (dw, dh), interpolation=cv2.INTER_AREA)
    else:
        img = cv2.warpAffine(frame, M, (dw, dh), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    return img, (x0, y0, sx, sy)


# ----------------------------------------------------------------------------- layouts

class Layout:
    def __init__(self, kind):
        self.kind = kind
        if kind == "16x9":
            self.W, self.H = 1920, 1080
            self.clip = (0, 0, 1190, 1080)
            self.panel = (1190, 0, 730, 1080)
            x, xr = 1230, 1880
            self.u = 1.0
            self.title = (x, 38, 22)
            self.tag = dict(h=26, size=13, gap=14, pad=10)
            self.conf = dict(xr=xr, y=38, vsize=22, lsize=11)
            self.div = [(x, xr, 90), (x, xr, 736), (x, xr, 918)]
            self.face = (x, 112, 650, 424)
            self.lsize = 11
            self.lab_mouth = (x, 562)
            self.g_mouth = (x, 590, 650, 120)
            self.lab_word = (x, 760)
            self.word = dict(x=x, y=786, size=88, maxw=650)
            self.bar = (x, 888, 56, 5)
            self.lab_audio = (x, 942)
            self.g_audio = (x, 968, 650, 72)
            self.sub = dict(size=38, bottom=44, padx=20, pady=13, r=10)
            self.inset = dict(w=240, h=104, x=32, bottom=44)
            self.line = 2
            self.mesh_r = 1.3
            self.trans = None
            self.gz = dict(tile=96, size=14, pad=8, h=26, gap=8)
        else:
            self.W, self.H = 1080, 1920
            self.clip = (0, 0, 1080, 960)
            self.panel = (0, 960, 1080, 960)
            x, xr = 48, 1032
            self.u = 1.45
            self.title = (x, 998, 36)
            self.tag = dict(h=42, size=22, gap=18, pad=15)
            self.conf = dict(xr=xr, y=998, vsize=36, lsize=20)
            self.div = [(x, xr, 1068), (538, xr, 1312), (x, xr, 1532), (x, xr, 1720)]
            self.face = (x, 1096, 450, 400)
            self.lsize = 21
            self.lab_mouth = (538, 1096)
            self.g_mouth = (538, 1140, 494, 142)
            self.lab_word = (538, 1338)
            self.word = dict(x=538, y=1372, size=104, maxw=494)
            self.bar = (538, 1492, 80, 7)
            self.lab_audio = (x, 1558)
            self.g_audio = (x, 1600, 984, 96)
            self.sub = dict(size=48, bottom=36, padx=26, pady=16, r=13)
            self.inset = dict(w=300, h=130, x=32, bottom=None)   # sits above the subtitle row
            self.line = 3
            self.mesh_r = 1.5
            self.trans = dict(label=(x, 1742), x=x, y=1780, lh=37, size=27, n=3, maxw=984)
            self.gz = dict(tile=124, size=21, pad=12, h=38, gap=10)
        self.scale = self.clip[3] / SRC_H
        self.cw_src = int(round(self.clip[2] / self.scale))
        self.base = self._base()

    def _base(self):
        c = np.zeros((self.H, self.W, 3), np.uint8)
        px, py, pw, ph = self.panel
        c[py:py + ph, px:px + pw] = BG
        put_text(c, self.title[0], self.title[1], "LIP ANALYSIS", self.title[2], INK, spacing=1.2 * self.u)
        for x0, x1, y in self.div:
            c[y:y + max(1, int(round(self.u))), x0:x1] = DIVIDER
        sp = 1.4 * self.u
        put_text(c, *self.lab_mouth, "MOUTH CONTOUR", self.lsize, GREY, spacing=sp)
        put_text(c, *self.lab_word, "ACTIVE WORD", self.lsize, GREY, spacing=sp)
        put_text(c, *self.lab_audio, "AUDIO", self.lsize, GREY, spacing=sp)
        if self.trans:
            put_text(c, *self.trans["label"], "TRANSCRIPT", self.lsize, GREY, spacing=sp)
        vw = text_mask("00.0 %", self.conf["vsize"]).shape[1]
        self.conf_label_xr = self.conf["xr"] - vw - int(10 * self.u)
        put_text(c, self.conf_label_xr, self.conf["y"] + (self.conf["vsize"] - self.conf["lsize"]) * 0.62,
                 "CONFIDENCE", self.conf["lsize"], GREY, spacing=sp, anchor="r")
        self.title_w = text_mask("LIP ANALYSIS", self.title[2], True, 1.2 * self.u).shape[1]
        return c


# ----------------------------------------------------------------------------- renderer

class Renderer:
    def __init__(self, D, L, env):
        self.D, self.L = D, L
        self.x0 = D.pan(L.cw_src)
        self.tg = D.gaze_targets(self.x0, L.cw_src)
        # calmer end point for the lines that end on the picture of an out-of-frame target
        # (the measured gaze, 1 s moving average, so the picture does not shake with the head)
        self.tgs = {n: smooth_runs(self.tg[n], D.P[n]["valid"], 51) for n in NAMES}
        self.t_min = 0.0                  # hook: nothing spoken before this source time is shown
        self.env = env                    # audio peak envelope, 1 kHz
        self.env_max = float(np.percentile(env, 99.9))
        self.last_face = {}               # person -> last valid close-up (panel face size)
        self._sub_cache = {}

    # source px -> clip px
    def c2(self, p, f):
        s = self.L.scale
        return ((p[0] - self.x0[f]) * s + self.L.clip[0], p[1] * s + self.L.clip[1])

    def face_patch(self, frame, name, f):
        d = self.D.P[name]
        _, _, fw_, fh_ = self.L.face
        w = max(2.2 * d["fw"][f], 200.0)
        h = w * fh_ / fw_
        img, tr = crop_resize(frame, d["cx"][f], d["cy"][f] - 0.02 * d["fw"][f], w, h, fw_, fh_)
        return img, tr

    def update_last(self, frame, f):
        for n in NAMES:
            d = self.D.P[n]
            if d["tracked"][f]:
                half = max(2.2 * d["fw"][f], 200.0) / 2
                if d["cx"][f] - half >= 0 and d["cx"][f] + half <= SRC_W:   # whole close-up inside the frame
                    self.last_face[n] = self.face_patch(frame, n, f)[0]

    def subtitle(self, k, act, vis):
        key = (k, act, vis)
        if key not in self._sub_cache:
            S = self.L.sub
            words = [self.D.words[i]["txt"] for i in self.D.lines[k]["idx"]]
            f = font(S["size"])
            asc, desc = f.getmetrics()
            space = f.getlength(" ")
            widths = [f.getlength(w) for w in words]
            tw = sum(widths) + space * (len(words) - 1)
            bw, bh = int(math.ceil(tw)) + 2 * S["padx"], asc + desc + 2 * S["pady"] - int(0.12 * S["size"])
            rgb = np.zeros((bh, bw, 3), np.uint8)
            a = (rrect_mask(bw, bh, S["r"]).astype(np.float32) * 0.94).astype(np.uint8)
            x = float(S["padx"])
            for j, w in enumerate(words):
                if vis[j]:
                    put_text(rgb, x, S["pady"] - int(0.06 * S["size"]), w[:vis[j]], S["size"], SUB_HI if j == act else WHITE)
                x += widths[j] + space
            if len(self._sub_cache) > 600:
                self._sub_cache.clear()
            self._sub_cache[key] = (rgb, a)
        return self._sub_cache[key]

    def render(self, frame, f, t):
        D, L = self.D, self.L
        canvas = L.base.copy()
        cx_, cy_, cw_, ch_ = L.clip
        x0 = int(self.x0[f])
        crop = frame[:, x0:x0 + L.cw_src]
        clip = crop.copy() if L.scale == 1 else cv2.resize(crop, (cw_, ch_), interpolation=cv2.INTER_AREA)
        s = L.scale
        a = float(D.alpha[f])
        subj = D.subj[f]
        spk = D.spk[f]

        def to(p):
            return ((p[0] - x0) * s, p[1] * s)

        # ---- 3. face mesh (dots, white 25 %) on every tracked face wider than MESH_MIN_FW
        for n in NAMES:
            ma = float(D.mesh_a[n][f])
            if ma <= 0:
                continue
            r = max(0.4, L.mesh_r * D.P[n]["fw"][f] / MESH_REF_FW)
            m = np.zeros((ch_, cw_), np.uint8)
            for p in D.P[n]["lm"][f][:468]:
                q = to(p)
                cv2.circle(m, (fx(q[0]), fx(q[1])), fx(r), 255, -1, cv2.LINE_AA, 4)
            blend_full(clip, m, WHITE, 0.25 * ma)

        # ---- 2. gaze lines from both pupils to one target
        for n in NAMES:
            d = D.P[n]
            ga = float(d["galpha"][f])
            if not d["valid"][f] or ga <= 0.01 or np.isnan(self.tg[n][f][0]):
                continue
            pa, pb, tgt = to(d["pupA"][f]), to(d["pupB"][f]), to(self.tg[n][f])
            other = [m for m in NAMES if m != n][0]
            tile = D.look_off[n][f] and self.last_face.get(other) is not None
            if tile:
                Z = L.gz
                hf, mg = Z["tile"] / 2, 10 * L.u
                tgt = to(self.tgs[n][f])
                tgt = (min(max(tgt[0], hf + mg), cw_ - hf - mg), min(max(tgt[1], hf + mg), ch_ - hf - mg))
            core = np.zeros((ch_, cw_), np.uint8)
            for p in (pa, pb):
                cv2.line(core, (fx(p[0]), fx(p[1])), (fx(tgt[0]), fx(tgt[1])), 255, L.line, cv2.LINE_AA, 4)
            glow = cv2.dilate(core, np.ones((3, 3), np.uint8))
            for p in (pa, pb):
                cv2.circle(core, (fx(p[0]), fx(p[1])), fx(1.6 * L.line), 255, -1, cv2.LINE_AA, 4)
            cv2.circle(core, (fx(tgt[0]), fx(tgt[1])), fx(2.0 * L.line), 255, -1, cv2.LINE_AA, 4)
            x, y, w, h = cv2.boundingRect(core)
            pad = 24
            xa, ya, xb, yb = max(x - pad, 0), max(y - pad, 0), min(x + w + pad, cw_), min(y + h + pad, ch_)
            g = cv2.GaussianBlur(glow[ya:yb, xa:xb], (0, 0), 3.0 * L.line)
            g = np.clip(g.astype(np.float32) * 2.2, 0, 255).astype(np.uint8)
            blend(clip, xa, ya, g, AMBER, 0.55 * ga)
            blend_full(clip, core, AMBER, ga)
            if tile:
                # picture of the person looked at (their last tracked close-up) where the lines end,
                # and a small label under it
                ts_ = Z["tile"]
                src_ = self.last_face[other]
                hh, ww = src_.shape[:2]
                sd = min(hh, ww)
                sq = cv2.resize(src_[(hh - sd) // 2:(hh - sd) // 2 + sd, (ww - sd) // 2:(ww - sd) // 2 + sd], (ts_, ts_), interpolation=cv2.INTER_AREA)
                tx_, ty_ = int(round(tgt[0] - ts_ / 2)), int(round(tgt[1] - ts_ / 2))
                roi = clip[ty_:ty_ + ts_, tx_:tx_ + ts_].astype(np.float32)
                clip[ty_:ty_ + ts_, tx_:tx_ + ts_] = np.clip(roi + (sq.astype(np.float32) - roi) * ga + 0.5, 0, 255).astype(np.uint8)
                m = np.zeros((ch_, cw_), np.uint8)
                cv2.rectangle(m, (tx_, ty_), (tx_ + ts_ - 1, ty_ + ts_ - 1), 255, L.line)
                blend_full(clip, m, AMBER, ga)
                lab = gaze_label(other, Z["size"], 0.6 * L.u)
                bw_l, bh_l = lab.shape[1] + 2 * Z["pad"], Z["h"]
                lx_ = int(round(min(max(tgt[0] - bw_l / 2, mg), cw_ - bw_l - mg)))
                ly_ = ty_ + ts_ + Z["gap"] if ty_ + ts_ + Z["gap"] + bh_l < ch_ - mg else ty_ - Z["gap"] - bh_l
                blend(clip, lx_, ly_, rrect_mask(bw_l, bh_l, int(5 * L.u)), (0, 0, 0), 0.94 * ga)
                blend(clip, lx_ + Z["pad"], ly_ + (bh_l - lab.shape[0]) / 2 + 0.06 * Z["size"], lab, AMBER, ga)

        # ---- 1. corner brackets around the speaker's face
        if subj and a > 0:
            b = D.P[subj]["box"][f]
            gw, gh = (b[2] - b[0]) * 0.10, (b[3] - b[1]) * 0.08
            p0, p1 = to((b[0] - gw, b[1] - gh)), to((b[2] + gw, b[3] + gh))
            arm = 0.20 * min(p1[0] - p0[0], p1[1] - p0[1])
            m = np.zeros((ch_, cw_), np.uint8)
            for (qx, qy, sx_, sy_) in ((p0[0], p0[1], 1, 1), (p1[0], p0[1], -1, 1), (p0[0], p1[1], 1, -1), (p1[0], p1[1], -1, -1)):
                pts = np.array([[fx(qx + sx_ * arm), fx(qy)], [fx(qx), fx(qy)], [fx(qx), fx(qy + sy_ * arm)]], np.int32)
                cv2.polylines(m, [pts], False, 255, L.line, cv2.LINE_AA, 4)
            sh = cv2.GaussianBlur(m, (0, 0), 2.0)
            blend_full(clip, sh, (0, 0, 0), 0.35 * a)
            blend_full(clip, m, WHITE, a)

        # ---- 5. subtitles, bottom centre
        k, act = D.line_at(t)
        S = L.sub
        sub_h = font(S["size"]).getmetrics()[0] + font(S["size"]).getmetrics()[1] + 2 * S["pady"] - int(0.12 * S["size"])
        vis = tuple(D.typed(i, t) for i in D.lines[k]["idx"]) if k is not None else ()
        if any(vis):
            rgb, am = self.subtitle(k, act, vis)
            bh, bw = am.shape
            bx, by = (cw_ - bw) // 2, ch_ - S["bottom"] - bh
            roi = clip[by:by + bh, bx:bx + bw].astype(np.float32)
            al = am.astype(np.float32)[..., None] / 255.0
            # text pixels are opaque, the box itself 94 %
            txt = (rgb.max(axis=2, keepdims=True) > 0).astype(np.float32) * rgb.max(axis=2, keepdims=True) / 255.0
            box = roi * (1 - al)
            clip[by:by + bh, bx:bx + bw] = np.clip(box * (1 - txt) + rgb.astype(np.float32) * 1.0 * np.minimum(1, txt + 0) + 0.5, 0, 255).astype(np.uint8)

        # ---- 4. eye inset, lower-left
        if subj and a > 0:
            d = D.P[subj]
            I = L.inset
            wsrc = max(1.25 * d["fw"][f], 90.0)
            img, _ = crop_resize(frame, d["eye_s"][f][0], d["eye_s"][f][1], wsrc, wsrc * I["h"] / I["w"], I["w"], I["h"])
            ix = I["x"]
            iy = ch_ - I["bottom"] - I["h"] if I["bottom"] is not None else ch_ - S["bottom"] - sub_h - 18 - I["h"]
            roi = clip[iy:iy + I["h"], ix:ix + I["w"]].astype(np.float32)
            clip[iy:iy + I["h"], ix:ix + I["w"]] = np.clip(roi + (img.astype(np.float32) - roi) * a + 0.5, 0, 255).astype(np.uint8)
            m = np.zeros((ch_, cw_), np.uint8)
            cv2.rectangle(m, (ix, iy), (ix + I["w"] - 1, iy + I["h"] - 1), 255, max(1, L.line - 1))
            blend_full(clip, m, WHITE, a)

        canvas[cy_:cy_ + ch_, cx_:cx_ + cw_] = clip

        # ================= panel =================
        u = L.u
        # tag with the speaker's name
        T = L.tag
        tm = text_mask(spk, T["size"], True, 1.0 * u)
        tw = tm.shape[1] + 2 * T["pad"]
        tx = L.title[0] + L.title_w + T["gap"]
        ty = L.title[1] + int((L.title[2] * 1.12 - T["h"]) / 2)
        blend(canvas, tx, ty, rrect_mask(tw, T["h"], int(4 * u)), ACCENT)
        blend(canvas, tx + T["pad"], ty + (T["h"] - tm.shape[0]) / 2 + 0.06 * T["size"], tm, WHITE)

        # confidence (updates 10 times a second)
        C = L.conf
        fq = min(N_SRC - 1, int(round(math.floor(t * 10) / 10 * SRC_FPS)))
        sq = D.subj[fq]
        if subj and a > 0 and sq == subj:
            put_text(canvas, C["xr"], C["y"], "%04.1f %%" % min(99.9, D.P[subj]["conf"][fq]), C["vsize"], INK, anchor="r")
        elif subj and a > 0:
            put_text(canvas, C["xr"], C["y"], "%04.1f %%" % min(99.9, D.P[subj]["conf"][f]), C["vsize"], INK, anchor="r")
        else:
            put_text(canvas, C["xr"], C["y"], "00.0 %", C["vsize"], GREY_L, anchor="r")

        # face close-up: live for the tracked speaker, else that speaker's last valid one at 40 %
        fx_, fy_, fw_, fh_ = L.face
        bgf = np.empty((fh_, fw_, 3), np.float32)
        bgf[:] = BG
        last = self.last_face.get(spk)
        dim = bgf if last is None else last.astype(np.float32) * 0.4 + bgf * 0.6
        if subj and a > 0:
            img, (sx0, sy0, sxs, sys_) = self.face_patch(frame, subj, f)
            lip = (D.P[subj]["lm"][f][LIPS_OUTER].astype(np.float64) - (sx0, sy0)) * (sxs, sys_)
            m = np.zeros((fh_, fw_), np.uint8)
            cv2.polylines(m, [np.round(lip * 16).astype(np.int32)], True, 255, max(2, int(round(2 * u))), cv2.LINE_AA, 4)
            blend_full(img, m, ACCENT, 1.0)
            out = dim + (img.astype(np.float32) - dim) * a
        else:
            out = dim
        canvas[fy_:fy_ + fh_, fx_:fx_ + fw_] = np.clip(out + 0.5, 0, 255).astype(np.uint8)

        # mouth contour graph (flat while the panel is idle) and audio waveform, same playhead
        gx, gy, gw, gh = L.g_mouth
        tau = t + (np.arange(gw) / gw - 0.2) * 6.0
        mv = np.interp(tau * SRC_FPS, np.arange(N_SRC), D.mouth_sig, left=0.0, right=0.0)
        mv = np.clip(mv / D.mouth_max, 0, 1) * a
        ys = gy + gh - 6 * u - (gh - 14 * u) * mv
        pts = np.stack([(gx + np.arange(gw)) * 16, ys * 16], axis=1).round().astype(np.int32)
        m = np.zeros((gh + 8, gw + 8), np.uint8)
        pts_l = pts - np.array([(gx - 4) * 16, (gy - 4) * 16])
        cv2.polylines(m, [pts_l], False, 255, max(2, int(round(1.6 * u))), cv2.LINE_AA, 4)
        blend(canvas, gx - 4, gy - 4, m, INK)
        phx = gx + int(0.2 * gw)
        pw_ = max(2, int(round(1.5 * u)))
        canvas[gy:gy + gh, phx:phx + pw_] = ACCENT
        # current mouth-open ratio, small, right of the label
        lx, ly = L.lab_mouth
        val = "%.2f" % (D.P[subj]["mouth"][f]) if (subj and a > 0) else "0.00"
        put_text(canvas, gx + gw, ly, val, L.lsize, ACCENT if (subj and a > 0) else GREY_L, anchor="r")

        ax, ay, aw, ah = L.g_audio
        tau = t + (np.arange(aw + 1) / aw - 0.2) * 6.0
        idx = np.clip((tau * 1000).astype(int), 0, len(self.env))
        cs = self.env_cs
        half = np.zeros(aw)
        for i in range(aw):
            lo, hi = idx[i], max(idx[i + 1], idx[i] + 1)
            if tau[i] >= 0 and lo < len(self.env):
                half[i] = self.env[lo:min(hi, len(self.env))].max() if hi > lo else 0.0
        half = np.clip(half / self.env_max, 0, 1) ** 0.8 * (ah / 2 - 2) + 0.7 * u
        yy = np.abs(np.arange(ah)[:, None] - (ah - 1) / 2)
        wm = np.clip(half[None, :] - yy + 0.5, 0, 1)
        blend(canvas, ax, ay, (wm * 255).astype(np.uint8), INK)
        phx = ax + int(0.2 * aw)
        canvas[ay:ay + ah, phx:phx + pw_] = ACCENT

        # active word
        Wd = L.word
        wi = D.word_at(t)
        bx, by, bw_, bh_ = L.bar
        if wi is not None and not D.words[wi]["off_panel"]:
            txt = D.words[wi]["big"]
            size = Wd["size"]
            wpx = text_mask(txt, size).shape[1]
            if wpx > Wd["maxw"]:
                size = int(size * Wd["maxw"] / wpx)
            nt = min(len(txt), int(max(0.0, t - D.words[wi]["start"]) / TYPE_IN * len(txt)) + 1)
            if D.words[wi]["pop"]:
                k_ = min(1.0, max(0.0, (t - D.words[wi]["start"]) / POP_T))
                big = size * (1 + POP * (1 - k_ * k_ * (3 - 2 * k_)))
                size = int(round(min(big, size * Wd["maxw"] / max(wpx, 1))))
            put_text(canvas, Wd["x"] - int(0.04 * size), Wd["y"] + (Wd["size"] - size) * (0.5 if D.words[wi]["pop"] else 0.8), txt[:nt], size, ACCENT)
            canvas[by:by + bh_, bx:bx + bw_] = ACCENT
        else:
            canvas[by:by + bh_, bx:bx + bw_] = DIVIDER

        # transcript (9x16): lines already spoken in black, the current one in red
        if L.trans:
            Tr = L.trans
            started = [u for u in D.utts if t >= u["start"] >= self.t_min]
            for row, u in enumerate(started[-Tr["n"]:]):
                full = " ".join(D.words[i]["txt"] for i in u["idx"])
                size = Tr["size"]
                wpx = text_mask(full, size).shape[1]
                if wpx > Tr["maxw"]:
                    size = int(size * Tr["maxw"] / wpx)
                cur = u is started[-1] and t < u["end"] + 0.35
                if cur:
                    txt = " ".join(D.words[i]["txt"][:D.typed(i, t)] for i in u["idx"] if D.typed(i, t))
                else:
                    txt = full
                if txt:
                    put_text(canvas, Tr["x"], Tr["y"] + row * Tr["lh"], txt, size, ACCENT if cur else INK)
        return canvas


# ----------------------------------------------------------------------------- audio

def run(cmd, **kw):
    return subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **kw)


def read_audio(path, sr=48000, t=None):
    cmd = ["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "2", "-ar", str(sr), "-f", "f32le", "-"]
    raw = run(cmd).stdout
    x = np.frombuffer(raw, np.float32).reshape(-1, 2).astype(np.float64)
    if t is not None:
        n = int(round(t * sr))
        x = x[:n] if len(x) >= n else np.vstack([x, np.zeros((n - len(x), 2))])
    return x


def write_wav(path, x, sr=48000):
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(sr), "-ac", "2", "-i", "-",
                          "-c:a", "pcm_s24le", path], stdin=subprocess.PIPE)
    p.stdin.write(x.astype(np.float32).tobytes())
    p.stdin.close()
    p.wait()


def loudness(path):
    """Integrated loudness, loudness range and true peak with ffmpeg ebur128."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", "ebur128=peak=true", "-f", "null", "-"],
                       stderr=subprocess.PIPE, text=True).stderr
    tail = r[r.rfind("Summary:"):]
    I = float(re.search(r"I:\s+(-?[\d.]+) LUFS", tail).group(1))
    lra = float(re.search(r"LRA:\s+(-?[\d.]+) LU", tail).group(1))
    tp = float(re.search(r"Peak:\s+(-?[\d.]+|-inf) dBFS", tail).group(1).replace("-inf", "-99"))
    return {"I_LUFS": I, "LRA_LU": lra, "true_peak_dBFS": tp}


def limit(x, ceiling_db=-1.5, sr=48000):
    """Simple look-ahead peak limiter (5 ms look-ahead, 80 ms release)."""
    c = 10 ** (ceiling_db / 20)
    peak = np.abs(x).max(axis=1)
    need = np.minimum(1.0, c / np.maximum(peak, 1e-9))
    la = int(0.005 * sr)
    from numpy.lib.stride_tricks import sliding_window_view
    pad = np.concatenate([need, np.ones(la)])
    g = sliding_window_view(pad, la + 1).min(axis=1)       # look ahead
    rel = math.exp(-1.0 / (0.080 * sr))
    out = np.empty_like(g)
    cur = 1.0
    for i in range(len(g)):                                 # instant attack, smooth release
        cur = g[i] if g[i] < cur else 1.0 - (1.0 - cur) * rel
        cur = min(cur, g[i])
        out[i] = cur
    k = int(0.002 * sr)
    out = np.minimum(out, np.convolve(out, np.ones(k) / k, "same"))
    return x * out[:, None]


def trapezoid(n, regions, sr, ramp, outside):
    """1 inside the regions, 0 elsewhere; ramps of `ramp` s placed outside or inside the edges."""
    e = np.zeros(n)
    t = np.arange(n) / sr
    for a, b in regions:
        if outside:
            v = np.clip(np.minimum((t - (a - ramp)) / ramp, ((b + ramp) - t) / ramp), 0, 1)
        else:
            v = np.clip(np.minimum((t - a) / ramp, (b - t) / ramp), 0, 1)
        e = np.maximum(e, v)
    return e


def out_regions(regions):
    """Source-time regions -> output-time regions through SEGMENTS."""
    out, o = [], 0.0
    for a, nfr in SEGMENTS:
        b = a + nfr / OUT_FPS
        for ra, rb in regions:
            if rb > a and ra < b:
                out.append([max(ra, a) - a + o, min(rb, b) - a + o])
        o += nfr / OUT_FPS
    return out


def build_audio(D, with_music=True):
    """v2 mix on the v3 timeline. Voices at full level in their real places, room 14 dB lower
    between them, speech ~ -16 LUFS; music ~ -24 LUFS, 6 dB lower under speech, 1 s fade-in,
    1.5 s fade-out. The voice track is cut exactly like the picture (10 ms fades at the joins)."""
    os.makedirs(CACHE, exist_ok=True)
    sr = 48000
    n_src = int(round(DUR * sr))
    src = read_audio(SRC_VIDEO, sr, DUR)   # the clip's own audio track (segment_audio.wav is its 16 kHz mono copy)
    sp = trapezoid(n_src, D.regions, sr, 0.05, outside=False)
    sp = 0.5 - 0.5 * np.cos(np.pi * sp)                    # 0.05 s raised-cosine fades
    floor = 10 ** (-14 / 20)
    voice_src = src * (floor + (1 - floor) * sp)[:, None]
    parts = []
    for a, nfr in SEGMENTS:
        i0, ln = int(round(a * sr)), int(round(nfr / OUT_FPS * sr))
        seg = voice_src[i0:i0 + ln].copy()
        k = int(0.010 * sr)
        ramp = np.linspace(0.0, 1.0, k)[:, None]
        seg[:k] *= ramp
        seg[-k:] *= ramp[::-1]
        parts.append(seg)
    voice = np.concatenate(parts)
    k = int(0.05 * sr)
    voice[-k:] *= np.linspace(1.0, 0.0, k)[:, None]         # 0.05 s fade at the very end
    n = len(voice)
    regions = out_regions(D.regions)
    info = {"timeline": [[a, nfr] for a, nfr in SEGMENTS], "duration_s": round(n / sr, 3),
            "speech_regions_s": [[round(a, 2), round(b, 2)] for a, b in regions]}
    p = os.path.join(CACHE, "voice_raw.wav")
    write_wav(p, voice)
    info["voice_before"] = loudness(p)
    gain = -16.0 - info["voice_before"]["I_LUFS"]
    for _ in range(3):                                      # the limiter eats a little: trim the gain
        v = limit(voice * 10 ** (gain / 20), -1.5)
        p = os.path.join(CACHE, "voice.wav")
        write_wav(p, v)
        m = loudness(p)
        if abs(m["I_LUFS"] + 16.0) < 0.15:
            break
        gain += -16.0 - m["I_LUFS"]
    info["voice_gain_dB"] = round(gain, 2)
    info["voice"] = m
    mix = v
    if with_music and os.path.exists(MUSIC):
        mu = read_audio(MUSIC, sr, n / sr)[:n]
        p = os.path.join(CACHE, "music_raw.wav")
        write_wav(p, mu)
        m0 = loudness(p)
        mu = mu * 10 ** ((-24.0 - m0["I_LUFS"]) / 20)
        p = os.path.join(CACHE, "music_24.wav")
        write_wav(p, mu)
        info["music_level_before_ducking"] = loudness(p)
        duck = trapezoid(n, regions, sr, 0.25, outside=True)
        duck = 0.5 - 0.5 * np.cos(np.pi * duck)
        g = 10 ** (-6 / 20 * duck)
        t = np.arange(n) / sr
        fade = np.clip(t / 1.0, 0, 1) * np.clip((n / sr - t) / 1.5, 0, 1)
        fade = np.sin(0.5 * np.pi * fade) ** 2
        mu = mu * (g * fade)[:, None]
        p = os.path.join(CACHE, "music.wav")
        write_wav(p, mu)
        info["music_in_mix"] = loudness(p)
        info["music"] = "src/music_vaporware_cc0_32s.flac"
        mix = limit(v + mu, -1.0)
    else:
        info["music"] = None
    p = os.path.join(CACHE, "mix.wav")
    write_wav(p, mix)
    info["mix"] = loudness(p)
    return mix, info


def audio_envelope():
    x = read_audio(SRC_VIDEO, 16000, DUR).mean(axis=1)
    return np.abs(x).reshape(-1, 16).max(axis=1)          # peak per 1 ms


# ----------------------------------------------------------------------------- main loops

def plan():
    """Output frame -> (segment number, source frame, source time)."""
    out = []
    for k, (a, nfr) in enumerate(SEGMENTS):
        for j in range(nfr):
            ts = a + j / OUT_FPS
            out.append((k, min(N_SRC - 1, int(round(ts * SRC_FPS))), ts))
    return out


def out_index(ts, seg=1):
    """Output frame that shows source time ts inside segment `seg`."""
    return sum(n for _, n in SEGMENTS[:seg]) + int(round((ts - SEGMENTS[seg][0]) * OUT_FPS))


def encode(L, path, audio_wav, n_frames):
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "%dx%d" % (L.W, L.H),
           "-r", str(OUT_FPS), "-i", "-", "-i", audio_wav,
           "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
           "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p",
           "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
           "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-t", "%.6f" % (n_frames / OUT_FPS),
           "-map_metadata", "-1", "-movflags", "+faststart", path]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE)


def render_video(D, kinds, t0, dur, out_paths, mix, stills=None, frames_png=None):
    """One pass over the source; every requested layout is rendered from the same decoded frame."""
    env = audio_envelope()
    Ls = [Layout(k) for k in kinds]
    Rs = [Renderer(D, L, env) for L in Ls]
    for R in Rs:
        R.env_cs = None
    i0, i1 = int(round(t0 * OUT_FPS)), min(N_OUT, int(round((t0 + dur) * OUT_FPS)))
    sr = 48000
    seg = mix[int(round(i0 / OUT_FPS * sr)):int(round(i1 / OUT_FPS * sr))]
    wav = os.path.join(CACHE, "seg_audio.wav")
    write_wav(wav, seg)
    procs = [encode(L, p, wav, i1 - i0) for L, p in zip(Ls, out_paths)]
    P = plan()
    for k in range(len(SEGMENTS)):
        idx = [i for i in range(len(P)) if P[i][0] == k]
        if not idx or idx[0] >= i1 or idx[-1] < i0:
            continue
        # each segment is its own sequential pass from source frame 0, so that "last valid
        # close-up" holds exactly what was seen before this source time, nothing from the hook
        for R in Rs:
            R.last_face = {}
            R.t_min = SEGMENTS[k][0] if k == 0 else 0.0
        want = {P[i][1]: i for i in idx if i < i1}
        last = max(want)
        cap = cv2.VideoCapture(SRC_VIDEO)
        for f in range(last + 1):
            ok, frame = cap.read()
            if not ok:
                raise RuntimeError("cannot read source frame %d" % f)
            i = want.get(f)
            for R, proc in zip(Rs, procs):
                R.update_last(frame, f)
                if i is None or i < i0:
                    continue
                img = R.render(frame, f, P[i][2])
                proc.stdin.write(img.tobytes())
                if stills and R.L.kind == "16x9" and i in stills:
                    cv2.imwrite(stills[i], img)
                if frames_png and i in frames_png:
                    cv2.imwrite(frames_png[i] % R.L.kind, img)
            if i is not None and i % 150 == 0:
                print("  frame %d / %d" % (i, i1), flush=True)
        cap.release()
    for proc in procs:
        proc.stdin.close()
        proc.wait()


def pupil_check(D):
    os.makedirs(CACHE, exist_ok=True)
    cap = cv2.VideoCapture(SRC_VIDEO)
    tiles = []
    for f, who in ((10, "ROCK"), (300, "SMITH"), (600, "ROCK"), (900, "SMITH"), (1250, "SMITH")):
        cap.set(cv2.CAP_PROP_POS_FRAMES, f)
        _, img = cap.read()
        d = D.P[who]
        w = max(d["fw"][f] * 1.2, 80)
        crop, (x0, y0, sx, sy) = crop_resize(img, d["eye"][f][0], d["eye"][f][1], w, w * 0.6, 600, 360)
        for p in (d["pupA"][f], d["pupB"][f]):
            q = (int((p[0] - x0) * sx), int((p[1] - y0) * sy))
            cv2.circle(crop, q, 3, AMBER, -1, cv2.LINE_AA)
            cv2.circle(crop, q, 14, WHITE, 1, cv2.LINE_AA)
        tiles.append(crop)
    path = os.path.join(CACHE, "pupil_check.jpg")
    cv2.imwrite(path, np.vstack(tiles))
    print(path)


def stats(D):
    for n in NAMES:
        d = D.P[n]
        v = d["valid"]
        c = d["conf"][v]
        print(n, "frames", int(v.sum()), "bridged", int(v.sum() - d["tracked"].sum()),
              "conf pct 5/25/50/75/95:", np.percentile(c, [5, 25, 50, 75, 95]).round(1),
              "gaze visible frames:", int((d["galpha"] > 0.5).sum()))
    print("speaker switches:", [(round(t, 2), s) for t, s in D.switch])
    print("lines:")
    for ln in D.lines:
        print("  %.2f-%.2f  %s" % (ln["start"], ln["end"], " ".join(D.words[i]["txt"] for i in ln["idx"])))
    print("voice regions:", [[round(a, 2), round(b, 2)] for a, b in D.regions])
    on = D.alpha > 0
    edges = np.flatnonzero(np.diff(on.astype(int))) + 1
    print("overlay on/off at s:", [round(e / SRC_FPS, 2) for e in edges], "starts", bool(on[0]))
    for k in ("16x9", "9x16"):
        L = Layout(k)
        x0 = D.pan(L.cw_src)
        print(k, "crop width", L.cw_src, "x0 per shot:",
              [(i, int(x0[a:b + 1].min()), int(x0[a:b + 1].max())) for i, a, b in D.shots])


STILLS = {  # name -> output frame
    "hook": 12, "slap": out_index(4.00), "smith_close": out_index(23.40), "rock_stage": out_index(10.20),
    "panel_word": out_index(25.70), "last_frame": N_OUT - 1,
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stats", action="store_true")
    ap.add_argument("--pupil-check", action="store_true")
    ap.add_argument("--preview", nargs=2, type=float, metavar=("START", "DUR"))
    ap.add_argument("--frames", type=str, default="", help="preview: times (s) to save as PNG, comma separated")
    ap.add_argument("--final", action="store_true")
    ap.add_argument("--no-music", action="store_true")
    a = ap.parse_args()
    os.makedirs(CACHE, exist_ok=True)
    D = Data()
    if a.stats:
        stats(D)
    if a.pupil_check:
        pupil_check(D)
    if a.preview or a.final:
        mix, info = build_audio(D, with_music=not a.no_music)
        json.dump(info, open(os.path.join(ROOT, "data", "v3_loudness.json"), "w"), indent=1)
        print(json.dumps(info, indent=1))
    if a.preview:
        t0, dur = a.preview
        pdir = os.path.join(CACHE, "preview")
        os.makedirs(pdir, exist_ok=True)
        fr = {int(round(float(x) * OUT_FPS)): os.path.join(pdir, "f_%s_%%s.png" % x) for x in a.frames.split(",") if x}
        render_video(D, ["16x9", "9x16"], t0, dur,
                     [os.path.join(pdir, "preview_16x9.mp4"), os.path.join(pdir, "preview_9x16.mp4")], mix, frames_png=fr)
    if a.final:
        st = {i: os.path.join(OUT, "v3_still_%d_%s.png" % (k + 1, name))
              for k, (name, i) in enumerate(STILLS.items())}
        render_video(D, ["16x9", "9x16"], 0.0, OUT_DUR,
                     [os.path.join(OUT, "lipread_v3.mp4"), os.path.join(OUT, "lipread_v3_9x16.mp4")], mix, stills=st)
        print("done")


if __name__ == "__main__":
    main()
