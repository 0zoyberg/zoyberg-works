# Archelon ischyros: build stats

| what | value |
|---|---|
| lines of code (`build.py`) | 1865 total, 1521 without blanks and comments |
| bones | 214 |
| blobs | 64 |
| strokes, total | 181,316 |
| ... bones / blobs | 9,412 / 2,944 |
| ... forms / detail / fine detail | 15,000 / 59,506 / 94,454 |
| final vertices (body mesh) | 1,240,187 |
| length, beak tip to tail tip | 4.61 m |

## Accuracy per pass (silhouette IoU against the four reference views, %)

| pass | front | left | back | right | mean |
|---|---|---|---|---|---|
| 01_bones | 58.4 | 45.3 | 45.7 | 44.9 | **48.6** |
| 02_blobs | 87.1 | 85.7 | 64.9 | 85.2 | **80.7** |
| 03_forms | 91.9 | 93.7 | 67.6 | 92.4 | **86.4** |
| 04_detail | 90.6 | 92.9 | 66.4 | 91.8 | **85.4** |
| 05_fine_detail | 91.0 | 93.3 | 66.5 | 92.2 | **85.8** |
| 06_paint | 91.0 | 93.3 | 66.5 | 92.2 | **85.8** |

The reference back view is drawn in strong perspective (hind flippers and tail hang below the shell), while the model is measured in orthographic projection, so that view stays far below the other three.

## Time per pass (last full build)

| pass | time |
|---|---|
| 01_bones | 28.5 s |
| 02_blobs | 9.5 s |
| 03_forms | 39.0 s |
| 04_detail | 81.7 s |
| 05_fine_detail | 14.2 s |
| 06_paint_fields_and_rig | 9.7 s |
| 03-06_mesh_keys_materials | 7.0 s |
| studio_sea_camera | 0.5 s |
| step `model` | 3 min 10 s |
| step `accuracy` | 3 min 19 s |
| step `events` | 0 min 00 s |
| step `stills` | 0 min 56 s |
| step `preview` | 18 min 39 s |

## Wall-clock

* start 2026-12-15 20:46:39, last modelling and measuring work done 2026-12-15 23:16:17
* **total excluding the final film render: 2 h 29 min** (writing code, all test renders, reviews and the preview included)
* final film render and encode (not counted above): 1 h 01 min
