#!/usr/bin/env python3
"""Step 3: speech segments + anonymised contact sheets for the blind lip reader.

Speech segment = run of frames where a person's mouth moves (rolling range of the
mouth-open ratio). Each sheet holds mouth crops only, in time order, 6 per row,
at most 36 per sheet, with nothing but a small timestamp under each frame.
Crops are sampled every 2nd frame (source is 50 fps -> 25 fps, "about 30 fps").

Usage: sheets.py [neutral_output_dir]
Writes data/segments.json and data/sheets/segNN_sheetMM.png; if a directory is
given, the sheets are also copied there under the same neutral file names.
"""
import json, os, shutil, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data")
FONT = "/System/Library/Fonts/Menlo.ttc"
WIN = 10            # +-10 frames (0.4 s window at 50 fps)
RANGE_THR = 0.15    # mouth-open range inside the window that counts as movement
MERGE_GAP = 0.5     # s
MIN_DUR = 0.35      # s
PAD = 0.12          # s
STEP = 2            # every 2nd frame -> 25 fps
COLS, MAX_PER_SHEET, CELL, LABEL_H = 6, 36, 256, 26


def find_segments(frames, fps):
    N = len(frames)
    segs = []
    for pid in ("ROCK", "SMITH"):
        m = np.full(N, np.nan); tr = np.full(N, -1)
        for f in range(N):
            p = frames[f]["people"].get(pid)
            if p:
                m[f], tr[f] = p["mouth_open"], p["track"]
        moving = np.zeros(N, bool)
        for f in range(N):
            if tr[f] < 0:
                continue
            w = [m[g] for g in range(max(0, f - WIN), min(N, f + WIN + 1)) if tr[g] == tr[f]]
            moving[f] = (max(w) - min(w)) > RANGE_THR
        runs, f = [], 0
        while f < N:
            if moving[f]:
                a = f
                while f + 1 < N and moving[f + 1] and tr[f + 1] == tr[a]:
                    f += 1
                runs.append([a, f])
            f += 1
        merged = []
        for a, b in runs:
            if merged and tr[a] == tr[merged[-1][1]] and (a - merged[-1][1]) / fps < MERGE_GAP:
                merged[-1][1] = b
            else:
                merged.append([a, b])
        for a, b in merged:
            if (b - a + 1) / fps < MIN_DUR:
                continue
            pad = int(round(PAD * fps))
            a2, b2 = a, b
            while a2 > 0 and a - a2 < pad and tr[a2 - 1] == tr[a]:
                a2 -= 1
            while b2 < N - 1 and b2 - b < pad and tr[b2 + 1] == tr[b]:
                b2 += 1
            low = bool(np.mean([frames[g]["people"][pid]["low_res"] for g in range(a2, b2 + 1)]) > 0.5)
            segs.append(dict(person=pid, start_frame=a2, end_frame=b2, start=round(a2 / fps, 3), end=round((b2 + 1) / fps, 3),
                             low_res=low, face_w=round(float(np.median([frames[g]["people"][pid]["face_w"] for g in range(a2, b2 + 1)])), 1)))
    segs.sort(key=lambda s: s["start_frame"])
    for i, s in enumerate(segs, 1):
        s["id"] = f"seg{i:02d}"
    return segs


def main():
    out_dir = sys.argv[1] if len(sys.argv) > 1 else None
    T = json.load(open(os.path.join(DATA, "track.json")))
    frames, fps = T["frames"], T["meta"]["fps"]
    segs = find_segments(frames, fps)
    sheet_dir = os.path.join(DATA, "sheets")
    shutil.rmtree(sheet_dir, ignore_errors=True); os.makedirs(sheet_dir)
    font = ImageFont.truetype(FONT, 17)
    n_sheets = 0
    for s in segs:
        fs = list(range(s["start_frame"], s["end_frame"] + 1, STEP))
        s["sheet_frames"] = len(fs); s["sheets"] = []
        for k in range(0, len(fs), MAX_PER_SHEET):
            chunk = fs[k:k + MAX_PER_SHEET]
            rows = (len(chunk) + COLS - 1) // COLS
            img = Image.new("RGB", (COLS * CELL, rows * (CELL + LABEL_H)), (16, 16, 16))
            d = ImageDraw.Draw(img)
            for i, f in enumerate(chunk):
                x, y = (i % COLS) * CELL, (i // COLS) * (CELL + LABEL_H)
                crop = Image.open(os.path.join(DATA, "mouth", s["person"], f"f{f:04d}.jpg")).convert("RGB")
                img.paste(crop, (x, y))
                d.text((x + CELL / 2, y + CELL + LABEL_H / 2), f"{f / fps:.2f}s", font=font, fill=(210, 210, 210), anchor="mm")
            name = f"{s['id']}_sheet{len(s['sheets']) + 1:02d}.png"
            img.save(os.path.join(sheet_dir, name))
            s["sheets"].append(dict(file=name, first_frame=chunk[0], last_frame=chunk[-1], frames=len(chunk),
                                    t_first=round(chunk[0] / fps, 2), t_last=round(chunk[-1] / fps, 2)))
            n_sheets += 1
    json.dump(dict(meta=dict(fps=fps, sample_step=STEP, sheet_fps=fps / STEP, window_frames=2 * WIN + 1, range_threshold=RANGE_THR,
                             merge_gap_s=MERGE_GAP, min_duration_s=MIN_DUR, pad_s=PAD,
                             note="person / low_res are for our own bookkeeping; the blind reader only gets the sheet images"),
                   segments=segs), open(os.path.join(DATA, "segments.json"), "w"), indent=1)
    for s in segs:
        print(s["id"], s["person"], f"{s['start']:.2f}-{s['end']:.2f}s", "low_res" if s["low_res"] else "", f"{s['sheet_frames']} frames,", len(s["sheets"]), "sheets")
    print("segments", len(segs), "sheets", n_sheets)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
        for fn in sorted(os.listdir(sheet_dir)):
            # re-save without any metadata so nothing travels with the file
            Image.open(os.path.join(sheet_dir, fn)).save(os.path.join(out_dir, fn))
            print(os.path.join(out_dir, fn))


if __name__ == "__main__":
    main()
