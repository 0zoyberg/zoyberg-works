# Smilodon fatalis: build stats

- lines of code: **3095** (accuracy.py 66, anatomy.py 80, bl.py 48, body.py 173, build.py 360, clay.py 361, film.py 33, proportions.py 104, refmask.py 95, rig.py 255, sdf.py 308, skeleton.py 423, stage.py 591, timeline.py 198)
- bones: **200** separate objects (588,065 vertices)
- blobs: **57**
- strokes: **149,116** (04_detail 13,116 + 05_fur 30,000 + 26,000 + 30,000 + 24,000 + 26,000)
- final vertices of the clay body: **909,858** (constant topology from 03_forms on)

## Accuracy per pass (IoU of four orthographic silhouettes vs reference masks, mean of front/left/back/right)

| pass | accuracy | front | left | back | right |
|---|---|---|---|---|---|
| 00_skull | **15.47 %** | 28.6 | 3.8 | 25.9 | 3.6 |
| 01_bones | **33.19 %** | 44.2 | 22.3 | 44.3 | 22.0 |
| 02_blobs | **76.12 %** | 75.5 | 73.3 | 81.4 | 74.3 |
| 03_forms | **90.31 %** | 89.6 | 89.6 | 91.1 | 90.9 |
| 04_detail | **91.03 %** | 90.0 | 90.4 | 92.2 | 91.4 |
| 05_fur | **90.94 %** | 91.9 | 89.6 | 91.4 | 90.9 |
| 06_paint | **90.94 %** | 91.9 | 89.6 | 91.4 | 90.9 |

Method: both masks cropped to their bounding boxes, scaled uniformly to the same width (512 px), box centres aligned, IoU.
Reference masks: `ref_mask_<view>.png` (shadow and text label excluded, sabres kept). Overlays: `accuracy_<pass>.png` (green match, red model only, blue reference only).

## Time per pass (compute, seconds)

| pass | seconds |
|---|---|
| 01_bones | 1.1 |
| 02_blobs | 0.0 |
| 03_forms | 28.3 |
| 04_detail | 3.0 |
| 05_fur | 23.7 |
| 06_paint | 1.3 |
| 07_alive | 10.1 |
| accuracy | 57.3 |

- this build.py run: 221 s
- total wall-clock of the work, excluding the final film render: **2.37 h** (142 min; started 17:15, includes encoding and the final check)
- final film render: **96 min** for 900 frames at 1080x1350, 20 samples, two interleaved Blender processes (another session's Blender was rendering on the same Mac, and the Mac slept for about 10 min)
