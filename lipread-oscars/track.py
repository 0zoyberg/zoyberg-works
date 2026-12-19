#!/usr/bin/env python3
"""Step 2: face, lip and gaze tracking for src/segment_silent.mp4.

MediaPipe FaceLandmarker (478 points: 468 face + 10 iris), up to 4 faces per frame.
The faces are small relative to the 1080p frame, so the detector is run on
upscaled tiles to FIND faces and then on a square ROI around each face to
FOLLOW it frame by frame. IDs (ROCK / SMITH) are assigned per shot from
position, size and motion.

Outputs: data/track.json, data/gaze.json, data/mouth/<ID>/, data/eyes/<ID>/,
data/debug/ (ID check frames).
"""
import json, math, os, sys, time
import cv2
import numpy as np
import mediapipe as mp
from mediapipe.tasks import python as mpt
from mediapipe.tasks.python import vision

ROOT = os.path.dirname(os.path.abspath(__file__))
VIDEO = os.path.join(ROOT, "src", "segment_silent.mp4")
MODEL = os.path.join(ROOT, "models", "face_landmarker.task")
DATA = os.path.join(ROOT, "data")
MAX_FACES = 4
LOW_RES_W = 80          # px, face narrower than this -> low_res
ROI_SIZE = 384
ROI_SCALE = 2.6         # ROI side = this * face size

# landmark index sets
LIPS_OUTER = [61, 146, 91, 181, 84, 17, 314, 405, 321, 375, 291, 409, 270, 269, 267, 0, 37, 39, 40, 185]
LIPS_INNER = [78, 95, 88, 178, 87, 14, 317, 402, 318, 324, 308, 415, 310, 311, 312, 13, 82, 81, 80, 191]
FACE_OVAL = [10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152,
             148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109]
R_EYE = dict(outer=33, inner=133, up=159, lo=145, iris=468)     # subject's right eye (image left)
L_EYE = dict(outer=263, inner=362, up=386, lo=374, iris=473)    # subject's left eye
EYE_K = 2.3             # sin(eye angle) = EYE_K * iris offset / eye width (12 mm eyeball, 28 mm fissure)
EYE_V0 = -0.04          # resting vertical iris offset above the corner line


def make_landmarker(n):
    opts = vision.FaceLandmarkerOptions(
        base_options=mpt.BaseOptions(model_asset_path=MODEL),
        running_mode=vision.RunningMode.IMAGE, num_faces=n,
        min_face_detection_confidence=0.3, min_face_presence_confidence=0.3,
        output_facial_transformation_matrixes=True)
    return vision.FaceLandmarker.create_from_options(opts)


def detect(det, bgr):
    rgb = np.ascontiguousarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
    r = det.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb))
    out = []
    for i, lm in enumerate(r.face_landmarks):
        a = np.array([[p.x, p.y, p.z] for p in lm], dtype=np.float32)
        m = np.array(r.facial_transformation_matrixes[i], dtype=np.float32) if r.facial_transformation_matrixes else np.eye(4, dtype=np.float32)
        out.append((a, m))
    return out


def box_of(lm):
    x0, y0 = lm[:468, 0].min(), lm[:468, 1].min()
    x1, y1 = lm[:468, 0].max(), lm[:468, 1].max()
    return np.array([x0, y0, x1, y1], dtype=np.float32)


def iou(a, b):
    ix0, iy0, ix1, iy1 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    inter = max(0, ix1 - ix0) * max(0, iy1 - iy0)
    ua = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / ua if ua > 0 else 0


def scan(det, frame, wide):
    """Find faces anywhere in the frame: full frame + upscaled overlapping tiles."""
    H, W = frame.shape[:2]
    cands = []  # (box, centrality)
    for lm, _ in detect(det, frame):
        lm = lm.copy(); lm[:, 0] *= W; lm[:, 1] *= H
        cands.append((box_of(lm), 1.0))
    passes = [(2, 640, 540, 320, 270)]
    if wide:
        passes.append((3, 480, 360, 240, 180))
    for sc, tw, th, sx, sy in passes:
        for ty in range(0, H - th + 1, sy):
            for tx in range(0, W - tw + 1, sx):
                tile = cv2.resize(frame[ty:ty + th, tx:tx + tw], None, fx=sc, fy=sc, interpolation=cv2.INTER_CUBIC)
                for lm, _ in detect(det, tile):
                    b = box_of(lm) * np.array([tw, th, tw, th]) + np.array([tx, ty, tx, ty])
                    cx, cy = (b[0] + b[2]) / 2 - tx, (b[1] + b[3]) / 2 - ty
                    cen = 1 - max(abs(cx / tw - 0.5), abs(cy / th - 0.5)) * 2   # 1 = tile centre
                    cands.append((b.astype(np.float32), cen))
    cands.sort(key=lambda c: -c[1])
    keep = []
    for b, c in cands:
        if all(iou(b, k) < 0.3 for k in keep):
            keep.append(b)
    return keep


def roi_detect(det, frame, box):
    """Run the landmarker on a square ROI around `box`; return landmarks in frame px + matrix."""
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    size = max(box[2] - box[0], box[3] - box[1])
    side = ROI_SCALE * size
    s = ROI_SIZE / side
    M = np.array([[s, 0, ROI_SIZE / 2 - s * cx], [0, s, ROI_SIZE / 2 - s * cy]], dtype=np.float32)
    roi = cv2.warpAffine(frame, M, (ROI_SIZE, ROI_SIZE), flags=cv2.INTER_CUBIC if s > 1 else cv2.INTER_AREA,
                         borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0))
    best = None
    for lm, mat in detect(det, roi):
        b = box_of(lm) * ROI_SIZE
        w = (b[2] - b[0]) / s
        d = math.hypot((b[0] + b[2]) / 2 - ROI_SIZE / 2, (b[1] + b[3]) / 2 - ROI_SIZE / 2) / s
        if not (0.55 < w / max(size, 1) < 1.8) or d > 0.6 * size:
            continue
        if best is None or d < best[0]:
            out = lm.copy()
            out[:, 0] = (lm[:, 0] * ROI_SIZE - M[0, 2]) / s
            out[:, 1] = (lm[:, 1] * ROI_SIZE - M[1, 2]) / s
            out[:, 2] = lm[:, 2] * ROI_SIZE / s
            best = (d, out, mat)
    return (best[1], best[2]) if best else None


def head_pose(mat):
    R = mat[:3, :3].astype(np.float64)
    R = R / np.linalg.norm(R[:, 0])
    f = R @ np.array([0, 0, 1.0])          # face forward, camera coords: x right, y up, z to camera
    yaw = math.degrees(math.atan2(f[0], f[2]))      # + = turned to image right
    pitch = math.degrees(math.asin(max(-1, min(1, f[1]))))  # + = up
    roll = math.degrees(math.atan2(R[1, 0], R[0, 0]))
    return yaw, pitch, roll, R


def eye_metrics(lm, e):
    o, i = lm[e["outer"], :2], lm[e["inner"], :2]
    w = float(np.linalg.norm(i - o)) + 1e-6
    c = (o + i) / 2
    off = (lm[e["iris"], :2] - c) / w
    openness = float(np.linalg.norm(lm[e["up"], :2] - lm[e["lo"], :2])) / w
    return c, w, off, openness


def gaze_from(lm, R, low_res):
    cr, wr, offr, _ = eye_metrics(lm, R_EYE)
    cl, wl, offl, _ = eye_metrics(lm, L_EYE)
    wsum = wr + wl
    off = (offr * wr + offl * wl) / wsum                    # nearer (wider) eye counts more
    xh = np.array([R[0, 0], -R[1, 0]]); xh /= (np.linalg.norm(xh) + 1e-6)   # head x axis in the image
    yh = np.array([R[0, 1], -R[1, 1]]); yh /= (np.linalg.norm(yh) + 1e-6)   # head y (up) axis in the image
    u = float(off @ xh); v = float(off @ yh) - (-EYE_V0)
    k = EYE_K * (0.5 if low_res else 1.0)                   # trust the iris less on tiny faces
    sy = max(-0.9, min(0.9, k * u)); sp = max(-0.9, min(0.9, k * v))
    ty, tp = math.asin(sy), math.asin(sp)
    g_head = np.array([math.sin(ty) * math.cos(tp), math.sin(tp), math.cos(ty) * math.cos(tp)])
    g = R @ g_head
    d = np.array([g[0], -g[1]])
    inplane = float(np.linalg.norm(d))
    origin = (lm[R_EYE["iris"], :2] + lm[L_EYE["iris"], :2]) / 2
    gyaw = math.degrees(math.atan2(g[0], g[2])); gpitch = math.degrees(math.asin(max(-1, min(1, g[1]))))
    return origin, (d / (inplane + 1e-9)), inplane, gyaw, gpitch


def crop_rot(frame, center, roll_deg, src_w, out_w, out_h):
    """Rotated crop: `src_w` source px wide, centred on `center`, levelled by roll."""
    s = out_w / src_w
    a = math.radians(roll_deg)
    ca, sa = math.cos(a) * s, math.sin(a) * s
    M = np.array([[ca, sa, 0], [-sa, ca, 0]], dtype=np.float64)
    M[:, 2] = np.array([out_w / 2, out_h / 2]) - M[:, :2] @ np.array(center, dtype=np.float64)
    img = cv2.warpAffine(frame, M, (out_w, out_h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT, borderValue=(28, 28, 28))
    return img, M


def main():
    t0 = time.time()
    os.makedirs(DATA, exist_ok=True)
    cap = cv2.VideoCapture(VIDEO)
    fps = cap.get(cv2.CAP_PROP_FPS)
    N = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    W, H = int(cap.get(3)), int(cap.get(4))
    det_scan, det_roi = make_landmarker(MAX_FACES), make_landmarker(2)

    # ---------- pass 1: shots + tracks ----------
    tracks = []     # dict(id, shot, frames{f: (lm, mat)}, box, miss)
    active = []
    shots = [[0, None]]
    prev_thumb = None
    shot_maxw = 0
    for f in range(N):
        ok, frame = cap.read()
        if not ok:
            N = f; break
        thumb = cv2.resize(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), (64, 36)).astype(np.float32)
        if prev_thumb is not None and float(np.abs(thumb - prev_thumb).mean()) > 22:
            shots[-1][1] = f - 1; shots.append([f, None]); active = []; shot_maxw = 0
        prev_thumb = thumb
        shot_i, since = len(shots) - 1, f - shots[-1][0]
        for tr in list(active):
            res = roi_detect(det_roi, frame, tr["box"])
            if res is None:
                tr["miss"] += 1
                if tr["miss"] > 8:
                    active.remove(tr)
                continue
            lm, mat = res
            tr["miss"] = 0; tr["box"] = box_of(lm); tr["frames"][f] = (lm, mat)
            shot_maxw = max(shot_maxw, tr["box"][2] - tr["box"][0])
        # two tracks collapsing onto the same face -> keep the older one
        for a in list(active):
            for b in list(active):
                if a is not b and a in active and b in active and a["id"] < b["id"] and iou(a["box"], b["box"]) > 0.5:
                    active.remove(b)
        do_scan = since < 3 or since % 5 == 0 or (not active and since % 2 == 0)
        if do_scan and len(active) < MAX_FACES:
            wide = shot_maxw < 130 and (since < 3 or since % 10 == 0)
            for b in scan(det_scan, frame, wide):
                if b[2] - b[0] < 34 or any(iou(b, tr["box"]) > 0.15 for tr in active):
                    continue
                res = roi_detect(det_roi, frame, b)
                if res is None:
                    continue
                lm, mat = res
                if any(iou(box_of(lm), tr["box"]) > 0.15 for tr in active) or len(active) >= MAX_FACES:
                    continue
                tr = dict(id=len(tracks), shot=shot_i, frames={f: (lm, mat)}, box=box_of(lm), miss=0)
                tracks.append(tr); active.append(tr)
                shot_maxw = max(shot_maxw, tr["box"][2] - tr["box"][0])
        if f % 200 == 0:
            print(f"pass1 frame {f}/{N} shot {shot_i} active {len(active)} t={time.time()-t0:.0f}s", flush=True)
    shots[-1][1] = N - 1
    t_pass1 = time.time() - t0

    # ---------- track stats, smoothing, IDs ----------
    for tr in tracks:
        fs = sorted(tr["frames"])
        tr["fs"] = fs
        boxes = np.array([box_of(tr["frames"][f][0]) for f in fs])
        tr["w_med"] = float(np.median(boxes[:, 2] - boxes[:, 0]))
        cx = (boxes[:, 0] + boxes[:, 2]) / 2; cy = (boxes[:, 1] + boxes[:, 3]) / 2
        tr["cx_med"], tr["cy_med"] = float(np.median(cx)), float(np.median(cy))
        tr["x_range"] = float(cx.max() - cx.min())
        # temporal smoothing [1,2,1]/4 of landmarks over consecutive frames
        sm = {}
        for f in fs:
            lm = tr["frames"][f][0]
            p = tr["frames"].get(f - 1, (lm,))[0]; n = tr["frames"].get(f + 1, (lm,))[0]
            sm[f] = 0.25 * p + 0.5 * lm + 0.25 * n
        tr["sm"] = sm
    tracks = [t for t in tracks if len(t["fs"]) >= 5 and t["w_med"] >= 36]

    shot_info = []
    for si, (a, b) in enumerate(shots):
        trs = [t for t in tracks if t["shot"] == si]
        big = [t for t in trs if t["w_med"] >= 150]
        kind = "none"
        for t in trs:
            t["pid"] = "OTHER"
        if len(big) >= 2:
            # audience close shot: front row, SMITH is the largest face nearest the frame centre
            kind = "seat_close"
            best = max(big, key=lambda t: t["w_med"] - 0.25 * abs(t["cx_med"] - W / 2))
            best["pid"] = "SMITH"
            # fragments of the same face later in the shot
            for t in trs:
                if t is not best and abs(t["cx_med"] - best["cx_med"]) < 0.5 * best["w_med"] and abs(t["w_med"] / best["w_med"] - 1) < 0.3 \
                        and not (set(t["fs"]) & set(best["fs"])):
                    t["pid"] = "SMITH"
        elif len(big) == 1 or (trs and max(t["w_med"] for t in trs) >= 130):
            # stage medium shot: the one large face, standing at the microphone
            kind = "stage_medium"
            best = max(trs, key=lambda t: t["w_med"])
            for t in trs:
                if abs(t["cx_med"] - best["cx_med"]) < best["w_med"] and abs(t["w_med"] / best["w_med"] - 1) < 0.35:
                    t["pid"] = "ROCK"
        elif trs:
            # wide stage shot: ROCK stands still at the microphone, SMITH walks across
            kind = "stage_wide"
            still = [t for t in trs if t["x_range"] < 300 and t["cy_med"] < H * 0.45 and t["w_med"] >= 50]
            anchor = max(still, key=lambda t: len(t["fs"])) if still else None
            for t in trs:
                if t["x_range"] >= 400 and t["w_med"] >= 50:
                    t["pid"] = "SMITH"
                elif anchor is not None and t in still and abs(t["cx_med"] - anchor["cx_med"]) < 200 and abs(t["cy_med"] - anchor["cy_med"]) < 120:
                    t["pid"] = "ROCK"
        shot_info.append(dict(index=si, start=a, end=b, kind=kind,
                              tracks=[dict(id=t["id"], pid=t["pid"], frames=len(t["fs"]), first=t["fs"][0], last=t["fs"][-1],
                                           w_med=round(t["w_med"], 1), cx=round(t["cx_med"]), cy=round(t["cy_med"]), x_range=round(t["x_range"])) for t in trs]))
        print("shot", si, a, b, kind, [(t["id"], t["pid"], len(t["fs"]), t["fs"][0], t["fs"][-1], round(t["w_med"]), round(t["cx_med"]), round(t["cy_med"]), round(t["x_range"])) for t in trs], flush=True)

    # ---------- per frame, per person records ----------
    per = [dict() for _ in range(N)]      # f -> {pid: record}
    others = [[] for _ in range(N)]
    raw = [dict() for _ in range(N)]      # f -> {pid: (lm, R, roll)}
    for t in tracks:
        for f in t["fs"]:
            lm = t["sm"][f]
            mat = t["frames"][f][1]
            b = box_of(lm)
            if t["pid"] == "OTHER":
                others[f].append([round(float(v), 1) for v in b]); continue
            if t["pid"] in per[f]:
                continue
            fw = float(b[2] - b[0])
            low = fw < LOW_RES_W
            yaw, pitch, roll_m, R = head_pose(mat)
            mouth_w = float(np.linalg.norm(lm[78, :2] - lm[308, :2])) + 1e-6
            mouth_open = float(np.linalg.norm(lm[13, :2] - lm[14, :2])) / mouth_w
            cr, wr, offr, eo_r = eye_metrics(lm, R_EYE)
            cl, wl, offl, eo_l = eye_metrics(lm, L_EYE)
            origin, d, inplane, gyaw, gpitch = gaze_from(lm, R, low)
            roll_img = math.degrees(math.atan2(cl[1] - cr[1], cl[0] - cr[0]))   # eye line angle in the image
            per[f][t["pid"]] = dict(
                box=[round(float(v), 1) for v in b], face_w=round(fw, 1), low_res=bool(low), track=t["id"],
                mouth_open=round(mouth_open, 4), mouth_w=round(mouth_w, 2),
                mouth_center=[round(float(v), 1) for v in lm[[13, 14, 61, 291], :2].mean(0)],
                lips=dict(outer=[[round(float(x), 1), round(float(y), 1)] for x, y in lm[LIPS_OUTER, :2]],
                          inner=[[round(float(x), 1), round(float(y), 1)] for x, y in lm[LIPS_INNER, :2]]),
                eye_open=dict(left=round(eo_l, 4), right=round(eo_r, 4)),
                iris=dict(left=[round(float(v), 1) for v in lm[473, :2]], right=[round(float(v), 1) for v in lm[468, :2]]),
                eye_center=dict(left=[round(float(v), 1) for v in cl], right=[round(float(v), 1) for v in cr]),
                head=dict(yaw=round(yaw, 2), pitch=round(pitch, 2), roll=round(roll_img, 2)),
                gaze=dict(origin=[round(float(v), 1) for v in origin], dir=[round(float(v), 4) for v in d],
                          inplane=round(inplane, 4), yaw=round(gyaw, 2), pitch=round(gpitch, 2)),
                landmarks=[round(float(v), 1) for v in lm.reshape(-1)])
            raw[f][t["pid"]] = (lm, roll_img)

    # smooth gaze + head over ~0.14 s (7 frames) to tame per-frame jitter
    for pid in ("ROCK", "SMITH"):
        fs = [f for f in range(N) if pid in per[f]]
        for f in fs:
            acc_d, acc_n = np.zeros(2), 0
            vals = dict(yaw=[], pitch=[], inplane=[])
            for g in range(f - 3, f + 4):
                if 0 <= g < N and pid in per[g] and per[g][pid]["track"] == per[f][pid]["track"]:
                    r = per[g][pid]["gaze"]
                    acc_d += np.array(r["dir"]) * r["inplane"]; acc_n += 1
                    for k in vals: vals[k].append(r[k])
            dn = np.linalg.norm(acc_d)
            per[f][pid]["gaze_s"] = dict(dir=[round(float(v), 4) for v in (acc_d / (dn + 1e-9))],
                                         inplane=round(float(dn / max(acc_n, 1)), 4),
                                         yaw=round(float(np.mean(vals["yaw"])), 2), pitch=round(float(np.mean(vals["pitch"])), 2))
        for f in fs:
            per[f][pid]["gaze"].update(per[f][pid].pop("gaze_s"))

    # ---------- gaze: who looks at whom ----------
    gaze = compute_gaze(per, shots, shot_info, N, fps, W, H)

    # ---------- pass 2: crops ----------
    for pid in ("ROCK", "SMITH"):
        os.makedirs(os.path.join(DATA, "mouth", pid), exist_ok=True)
        os.makedirs(os.path.join(DATA, "eyes", pid), exist_ok=True)
        for d in ("mouth", "eyes"):
            for fn in os.listdir(os.path.join(DATA, d, pid)):
                os.remove(os.path.join(DATA, d, pid, fn))
    os.makedirs(os.path.join(DATA, "debug"), exist_ok=True)
    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
    n_crops = 0
    dbg_frames = set()
    for s in shot_info:
        a, b = s["start"], s["end"]
        for q in (0.1, 0.5, 0.9):
            dbg_frames.add(int(a + (b - a) * q))
    scale_s = {}
    for f in range(N):
        ok, frame = cap.read()
        if not ok:
            break
        for pid, (lm, roll) in raw[f].items():
            face_h = float(np.linalg.norm(lm[10, :2] - lm[152, :2]))
            key = (pid, per[f][pid]["track"])
            scale_s[key] = face_h if key not in scale_s else 0.85 * scale_s[key] + 0.15 * face_h
            fh = scale_s[key]
            # mouth: square, mouth centred, a little nose and chin; everything outside the face oval greyed out
            mc = lm[[13, 14, 61, 291], :2].mean(0)
            img, M = crop_rot(frame, mc, roll, 0.62 * fh, 256, 256)
            oval = (np.c_[lm[FACE_OVAL, :2], np.ones(len(FACE_OVAL))] @ M.T).astype(np.int32)
            mask = np.zeros((256, 256), np.uint8); cv2.fillPoly(mask, [oval], 255)
            mask = cv2.GaussianBlur(cv2.dilate(mask, np.ones((7, 7), np.uint8)), (9, 9), 0).astype(np.float32)[..., None] / 255
            img = (img * mask + 40 * (1 - mask)).astype(np.uint8)
            cv2.imwrite(os.path.join(DATA, "mouth", pid, f"f{f:04d}.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 95])
            # eyes: 384x128 strip across both eyes
            ec = (np.array(per[f][pid]["eye_center"]["left"]) + np.array(per[f][pid]["eye_center"]["right"])) / 2
            img2, _ = crop_rot(frame, ec, roll, 0.78 * fh, 384, 128)
            cv2.imwrite(os.path.join(DATA, "eyes", pid, f"f{f:04d}.jpg"), img2, [cv2.IMWRITE_JPEG_QUALITY, 93])
            n_crops += 1
        if f in dbg_frames:
            dbg = frame.copy()
            for pid, r in per[f].items():
                x0, y0, x1, y1 = [int(v) for v in r["box"]]
                col = (0, 180, 255) if pid == "SMITH" else (255, 220, 0)
                cv2.rectangle(dbg, (x0, y0), (x1, y1), col, 2)
                cv2.putText(dbg, f"{pid} w{r['face_w']:.0f} yaw{r['head']['yaw']:.0f} p{r['head']['pitch']:.0f}", (x0, y0 - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.7, col, 2)
                o = np.array(r["gaze"]["origin"]); d = np.array(r["gaze"]["dir"])
                cv2.line(dbg, tuple(o.astype(int)), tuple((o + d * 400 * r["gaze"]["inplane"] + d * 60).astype(int)), (0, 255, 255), 2)
                lmk = np.array(r["landmarks"]).reshape(-1, 3)
                for x, y, _ in lmk[::3]:
                    cv2.circle(dbg, (int(x), int(y)), 1, (255, 255, 255), -1)
            for ob in others[f]:
                cv2.rectangle(dbg, (int(ob[0]), int(ob[1])), (int(ob[2]), int(ob[3])), (120, 120, 120), 1)
            cv2.imwrite(os.path.join(DATA, "debug", f"id_f{f:04d}.jpg"), cv2.resize(dbg, (960, 540)), [cv2.IMWRITE_JPEG_QUALITY, 85])

    # ---------- write ----------
    frames_out = [dict(f=f, t=round(f / fps, 3), shot=next(i for i, (a, b) in enumerate(shots) if a <= f <= b),
                       people=per[f], others=others[f]) for f in range(N)]
    counts = {pid: sum(1 for f in range(N) if pid in per[f]) for pid in ("ROCK", "SMITH")}
    low_counts = {pid: sum(1 for f in range(N) if pid in per[f] and per[f][pid]["low_res"]) for pid in ("ROCK", "SMITH")}
    meta = dict(video="src/segment_silent.mp4", fps=fps, width=W, height=H, n_frames=N,
                model="MediaPipe FaceLandmarker (face_landmarker.task float16), 478 landmarks, IMAGE mode on per-face ROI",
                landmarks="flat [x,y,z]*478 in frame pixels (z = relative depth in px), [1,2,1]/4 temporal smoothing",
                mouth_open="|lm13-lm14| / |lm78-lm308| (inner lip gap / inner mouth width)",
                eye_open="|upper lid - lower lid| / eye width, per eye",
                head="yaw + = turned to image right, pitch + = up, roll = eye-line angle in the image (deg)",
                gaze="2D ray in image space: origin = mid-point of the irises, dir = unit vector, inplane = sin(angle to camera axis)",
                low_res_below_px=LOW_RES_W, indices=dict(lips_outer=LIPS_OUTER, lips_inner=LIPS_INNER, face_oval=FACE_OVAL),
                shots=shot_info, frames_with_face=counts, frames_low_res=low_counts,
                faces_tracked_total=sum(counts.values()), other_faces=sum(len(o) for o in others),
                seconds=dict(pass1=round(t_pass1, 1), total=round(time.time() - t0, 1)))
    with open(os.path.join(DATA, "track.json"), "w") as fh:
        json.dump(dict(meta=meta, frames=frames_out), fh, separators=(",", ":"))
    with open(os.path.join(DATA, "gaze.json"), "w") as fh:
        json.dump(gaze, fh, separators=(",", ":"))
    print("frames", N, "faces", counts, "low_res", low_counts, "others", meta["other_faces"], "crops", n_crops)
    print("gaze totals", gaze["totals"])
    print(f"done in {time.time()-t0:.0f}s")


def ray_hits_box(o, d, box, grow):
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    hw, hh = max((box[2] - box[0]) / 2 * grow, 40), max((box[3] - box[1]) / 2 * grow, 40)
    x0, y0, x1, y1 = cx - hw, cy - hh, cx + hw, cy + hh
    tmin, tmax = 0.0, 1e9
    for oo, dd, lo, hi in ((o[0], d[0], x0, x1), (o[1], d[1], y0, y1)):
        if abs(dd) < 1e-9:
            if oo < lo or oo > hi:
                return None
            continue
        t1, t2 = (lo - oo) / dd, (hi - oo) / dd
        if t1 > t2: t1, t2 = t2, t1
        tmin, tmax = max(tmin, t1), min(tmax, t2)
        if tmin > tmax:
            return None
    return tmin


def compute_gaze(per, shots, shot_info, N, fps, W, H):
    """looking_at per frame.

    mode "in_frame":  both people are in the frame -> the gaze ray must pass through the other's face box (x1.4).
    mode "last_seen": the other person was in this shot and walked out of frame -> target = the point where they
                      were last seen; the ray must point within TOL degrees of it.
    mode "eyeline":   the other person is never in this shot -> target direction = the SMITH-ROCK axis measured in
                      the wide shot where both are visible, refined to this person's own fixation direction in the
                      shot (median gaze) when that lies within 45 deg of the axis; within TOL degrees.
    The two off-screen modes are estimates (the target is not visible) and are flagged as such.
    """
    TOL = 30.0
    MIN_INPLANE = 0.10          # in-frame: ray must leave the camera axis by > ~6 deg
    MIN_INPLANE_OFF = 0.05
    other = dict(ROCK="SMITH", SMITH="ROCK")
    shot_of = np.zeros(N, int)
    for i, (a, b) in enumerate(shots):
        shot_of[a:b + 1] = i
    ang_between = lambda u, v: math.degrees(math.acos(max(-1, min(1, float(np.dot(u, v))))))
    # axis SMITH -> ROCK from the frames where both are visible (last 0.5 s before SMITH walks out)
    v_sr = None
    both = [f for f in range(N) if "ROCK" in per[f] and "SMITH" in per[f]]
    if both:
        vs = []
        for f in both[-25:]:
            v = np.array(per[f]["ROCK"]["gaze"]["origin"]) - np.array(per[f]["SMITH"]["gaze"]["origin"])
            vs.append(v / (np.linalg.norm(v) + 1e-9))
        v = np.median(np.array(vs), axis=0); v_sr = v / np.linalg.norm(v)
    # eyeline targets per (shot, person)
    eyeline, calib = {}, []
    for si, (a, b) in enumerate(shots):
        for pid, oth in other.items():
            fs = [f for f in range(a, b + 1) if pid in per[f]]
            if not fs or any(oth in per[f] for f in range(a, b + 1)) or v_sr is None:
                continue
            axis = v_sr if pid == "SMITH" else -v_sr
            med = np.median(np.array([per[f][pid]["gaze"]["dir"] for f in fs]), axis=0); med = med / (np.linalg.norm(med) + 1e-9)
            dev = ang_between(med, axis)
            tgt = med if dev < 45 else axis
            eyeline[(si, pid)] = tgt
            calib.append(dict(shot=si, person=pid, axis=[round(float(x), 4) for x in axis], fixation=[round(float(x), 4) for x in med],
                              fixation_vs_axis_deg=round(dev, 1), target=[round(float(x), 4) for x in tgt],
                              source="fixation" if dev < 45 else "axis"))
    last_seen = {}
    rawflags = {pid: [None] * N for pid in other}
    info = {pid: [None] * N for pid in other}
    for f in range(N):
        sh = int(shot_of[f])
        for pid in other:
            if pid in per[f]:
                last_seen[(sh, pid)] = (f, np.array(per[f][pid]["gaze"]["origin"]), per[f][pid]["box"])
        for pid, oth in other.items():
            if pid not in per[f]:
                continue
            g = per[f][pid]["gaze"]
            o, d, inpl = np.array(g["origin"]), np.array(g["dir"]), g["inplane"]
            mode, hit, target, ang = None, False, None, None
            if oth in per[f]:
                mode = "in_frame"
                box = per[f][oth]["box"]
                target = [(box[0] + box[2]) / 2, (box[1] + box[3]) / 2]
                hit = inpl >= MIN_INPLANE and ray_hits_box(o, d, box, 1.4) is not None
            elif (sh, oth) in last_seen:
                mode = "last_seen"
                _, pt, box = last_seen[(sh, oth)]
                target = [float(pt[0]), float(pt[1])]
                v = pt - o; v = v / (np.linalg.norm(v) + 1e-9)
                ang = ang_between(v, d)
                hit = inpl >= MIN_INPLANE_OFF and ang <= TOL
            elif (sh, pid) in eyeline:
                mode = "eyeline"
                v = eyeline[(sh, pid)]
                target = [float(o[0] + v[0] * 3000), float(o[1] + v[1] * 3000)]
                ang = ang_between(v, d)
                hit = inpl >= MIN_INPLANE_OFF and ang <= TOL
            rawflags[pid][f] = hit
            info[pid][f] = dict(mode=mode, target=target, angle=None if ang is None else round(ang, 1))
    # debounce: majority over 7 frames
    for pid, oth in other.items():
        for f in range(N):
            if rawflags[pid][f] is None:
                continue
            win = [rawflags[pid][g] for g in range(max(0, f - 3), min(N, f + 4)) if rawflags[pid][g] is not None]
            info[pid][f]["looking_at"] = sum(win) * 2 > len(win)
    cum = dict(SMITH_to_ROCK=0.0, ROCK_to_SMITH=0.0)
    split = {k: dict(in_frame=0.0, last_seen=0.0, eyeline=0.0, low_res=0.0) for k in cum}
    frames = []
    for f in range(N):
        rec = dict(f=f, t=round(f / fps, 3))
        for pid, oth in other.items():
            key = f"{pid}_to_{oth}"
            if info[pid][f] is None:
                rec[pid] = None
            else:
                i = info[pid][f]
                if i["looking_at"]:
                    cum[key] += 1 / fps
                    split[key][i["mode"]] += 1 / fps
                    if per[f][pid]["low_res"]:
                        split[key]["low_res"] += 1 / fps
                rec[pid] = dict(looking_at=oth if i["looking_at"] else None, mode=i["mode"], angle_to_target=i["angle"],
                                target=None if i["target"] is None else [round(i["target"][0], 1), round(i["target"][1], 1)],
                                low_res=per[f][pid]["low_res"])
        rec["cum"] = {k: round(v, 2) for k, v in cum.items()}
        frames.append(rec)
    return dict(meta=dict(fps=fps, tolerance_deg=TOL, min_inplane=MIN_INPLANE, min_inplane_offscreen=MIN_INPLANE_OFF, box_grow=1.4,
                          axis_smith_to_rock=None if v_sr is None else [round(float(v_sr[0]), 4), round(float(v_sr[1]), 4)],
                          eyeline_calibration=calib,
                          modes=dict(in_frame="both faces in frame, ray passes through the other's face box",
                                     last_seen="other person left the frame in this shot, ray points at where they were last seen (estimate)",
                                     eyeline="other person is not in this shot, ray points along the SMITH-ROCK axis from the wide shot, refined to the person's fixation direction (estimate)"),
                          note="split.low_res = seconds counted on faces narrower than 80 px (iris barely resolved, mostly head pose)"),
                totals={k: round(v, 2) for k, v in cum.items()},
                split={k: {m: round(v, 2) for m, v in d.items()} for k, d in split.items()},
                frames=frames)


if __name__ == "__main__":
    main()
