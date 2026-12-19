# Statue of Liberty — procedural build stats (Opus 5.5)

| Metric | Value |
|---|---|
| build.py lines of code | 2654 total (2292 non-blank, non-comment) |
| Objects in scene | 599 |
| Revealable pieces (with `stage`/`order`) | 592 |
| Polygons (unique mesh data) | 878,298 |
| Polygons (rendered, incl. linked instances) | 931,248 |
| Copper skin panels | 258 |
| Crown windows | 25 |
| Visitor figures | 58 |
| Geometry build time (all stages) | 3.3 s |
| Build + all 5 renders (EEVEE, 64 spp, 1080x1350) | ~32 s |
| Total wall-clock time so far (session start → this file) | 38 min |

## Build time per stage

| Stage | Pieces | Time |
|---|---|---|
| 01_harbour_island | 19 | 0.01 s |
| 02_fort_wood | 36 | 0.01 s |
| 03_pedestal_core | 32 | 0.00 s |
| 04_pedestal_details | 52 | 0.00 s |
| 05_iron_armature | 17 | 0.01 s |
| 06_copper_feet_chain | 17 | 0.26 s |
| 07_copper_robe | 156 | 0.35 s |
| 08_left_arm_tablet | 27 | 0.72 s |
| 09_right_arm | 28 | 0.63 s |
| 10_torch_flame | 4 | 0.18 s |
| 11_head_face | 36 | 0.96 s |
| 12_crown_rays | 34 | 0.00 s |
| 13_environment | 134 | 0.11 s |
| 14_materials_light | 0 | 0.00 s |

Pieces in stage 14 (materials & light) are the sun, torch light and empties only; FOCUS_* empties are not counted as revealable.

## Notes
- Everything is generated in `build.py` (numpy SDF sculpting + surface nets for head/arms/feet/flame, lofted fold-displaced superellipse sections for the robe, procedural shaders). No downloaded assets, fonts or textures.
- Repeated elements (crown windows, pedestal columns, disc friezes, quoins, trees, figures, ferries) are linked duplicates.
- Copper skin is split into band x angular-segment panels with custom normals from the unsplit mesh, so seams are invisible in shading.
- The camera-rig render (`cine/`) is not counted in the times above.
