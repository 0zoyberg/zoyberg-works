# Statue of Liberty - build stats

- Lines of code (`build.py`): **2232**
- Objects in scene: **513**
- Revealable pieces (objects with `stage`/`order`, no cameras/lights): **507**
- Polygons: **456,813** summed over objects (449,745 in unique meshes, 527,781 rendered incl. instances)
- Copper sheets (skin panels + plinth, tablet, rays, crown band): **215**
- Crown windows: **25**, crown rays: **7**
- Trees: 121 (1 prototype, GN-instanced clusters), scale figures: 67 (GN-instanced)
- Statue: base z = 49.0 m, torch tip z = 95.0 m (ground at z = 2.0 m)

## Build time per stage

| stage | pieces | seconds |
|---|---|---|
| `01_harbour_island` | 15 | 0.00 |
| `02_fort_wood` | 52 | 0.01 |
| `03_pedestal_core` | 30 | 0.03 |
| `04_pedestal_details` | 75 | 0.00 |
| `05_iron_armature` | 27 | 0.05 |
| `06_copper_feet_chain` | 17 | 0.10 |
| `07_copper_robe` | 129 | 0.13 |
| `08_left_arm_tablet` | 19 | 0.09 |
| `09_right_arm` | 28 | 0.05 |
| `10_torch_flame` | 7 | 0.02 |
| `11_head_face` | 30 | 0.28 |
| `12_crown_rays` | 35 | 0.03 |
| `13_environment` | 38 | 0.07 |
| `14_materials_light` | 5 | 0.02 |

- Geometry + materials build: **0.9 s**
- Renders (EEVEE, 1080x1350): hero_golden 3s, closeup_face 3s, aerial 4s, hero_dusk 3s, stages_grid 11s
- `build.py` total run time: **25 s**
- Total wall-clock time of the work so far (start to this stats file, cinematic render excluded): **40 min**

## FOCUS empties

- `FOCUS_feet`: (0.15, -4.95, 49.97)
- `FOCUS_tablet`: (6.79, -1.63, 70.75)
- `FOCUS_torch`: (-7.73, -0.43, 92.98)
- `FOCUS_face`: (0.00, -2.35, 81.01)
- `FOCUS_crown`: (0.00, -0.19, 84.05)
