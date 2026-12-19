# Colosseum build stats

- Lines of code (build.py): 1207
- Scale: built at 1 unit = 1 m (189 x 156 m plan, 48 m wall); maquette vertical exaggeration x1.3 (wall shown 62.4 m; run with COL_VEXAG=1 for true heights)
- Objects in the final model: 2308 (+ 813 removed by the ruin pass, kept hidden for the replay)
- Unique meshes: 380 (everything else is instanced)
- Polygons (final model): 38436
- Arches: 720 built, 513 standing after the ruin pass (80 bays per ring)
- Half-columns and pilasters: 84
- Seating: 25 tiers in 3 zones; 240 bay segments built, 56 surviving; 20 vomitoria, 20 radial staircases per zone

## Build time per stage

| stage | seconds |
|---|---|
| 01_plinth | 0.00 |
| 02_hypogeum | 0.01 |
| 03_foundation_rings | 0.01 |
| 04_inner_rings | 0.02 |
| 05_cavea | 0.05 |
| 06_outer_storey_1 | 0.00 |
| 07_outer_storey_2 | 0.00 |
| 08_outer_storey_3 | 0.00 |
| 09_attic | 0.00 |
| 10_ruin_pass | 0.06 |
| 11_details | 0.02 |
| 12_stage | 0.01 |
| 13_materials_light | 0.02 |
| total build | 0.21 |

## Render time

| output | seconds |
|---|---|
| hero_34.png | 1.9 |
| diorama_top.png | 1.5 |
| stages_grid.png | 3.8 |
| turntable.mp4 | 250.8 |

stages_grid.png, left to right, top to bottom: 2 (plinth + hypogeum); 4 (foundations + inner rings); 5 (cavea); 9 (outer wall, 4 storeys); 11 (ruin pass + details); 13 (stage + materials)

Total wall-clock time: 258.4 s
