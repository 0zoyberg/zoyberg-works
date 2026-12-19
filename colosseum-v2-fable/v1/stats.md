# Colosseum build stats

- Lines of code (build.py): 1127
- Objects in the final model: 2269 (+ 814 removed by the ruin pass, kept hidden for the replay)
- Unique meshes: 376 (everything else is instanced)
- Polygons (final model): 37970
- Arches: 720 built, 511 standing after the ruin pass (80 bays per ring)
- Half-columns and pilasters: 84
- Seating: 25 tiers in 3 zones; 240 bay segments built, 55 surviving; 20 vomitoria, 20 radial staircases per zone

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
| 11_details | 0.01 |
| 12_stage | 0.01 |
| 13_materials_light | 0.02 |
| total build | 0.21 |

## Render time

| output | seconds |
|---|---|
| hero_34.png | 1.7 |
| diorama_top.png | 1.5 |
| stages_grid.png | 5.7 |
| turntable.mp4 | 206.5 |

stages_grid.png, left to right, top to bottom: 2 (plinth + hypogeum); 4 (foundations + inner rings); 5 (cavea); 9 (outer wall, 4 storeys); 11 (ruin pass + details); 13 (stage + materials)

Total wall-clock time: 215.7 s
