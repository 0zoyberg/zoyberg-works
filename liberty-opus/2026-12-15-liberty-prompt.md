# Статуя Свободи: дуель Fable 5.2 vs Opus 5.5. Промпт (однаковий для обох)

Як запускати (папки вже готові на Маку, референси й скрипт камери на місці):
1. `~/zoyberg-work/liberty-fable/`: Claude Code, модель **Fable 5.2**. Засічи старт, встав промпт нижче без змін.
2. `~/zoyberg-work/liberty-opus/`: Claude Code, модель **Opus 5.5**. Той самий промпт.
   Кожного агента запускати строго у своїй папці (на Маяку вони писали в одну й втратили час).
3. Наприкінці в кожному: `/cost` + загальний час. `stats.md` і `cine/cine.mp4` модель зробить сама.
4. Далі монтаж роблю я: сітка Fable | Opus, моушен, звук.

---

## PROMPT (English, paste as is)

You are building a 3D reconstruction of the Statue of Liberty on Liberty Island, New York, entirely with Python code for Blender 5.3, run headless (`blender -b -P build.py`). No downloaded assets, no image-to-3D, no external models, no textures from the internet. Everything is procedural geometry, procedural materials and code. Hardware: MacBook M1 Pro, 16 GB RAM, keep it renderable on that. Work ONLY inside the current folder.

### References (in this folder, study them before writing code)
- `ref_hero.jpg`: the HERO. Front view of the statue on its pedestal. Match the silhouette, proportions, pose and drapery.
- `ref_detail.jpg`: close-up of the face, crown and torch. The camera will push in to macro on these, so they must hold up close.
- `ref_island.jpg`: aerial of Liberty Island: the 11-point star-shaped Fort Wood, the pedestal, lawns, trees, promenade, the harbour.

### Coordinate contract (IMPORTANT, a shared camera script depends on it)
- 1 unit = 1 m. Z up. The statue's vertical axis is at x=0, y=0. The statue FACES -Y (her face looks toward -Y).
- Water level z=0.
- Create these empties (type PLAIN_AXES), placed exactly: `FOCUS_face` (between the eyes, on the face surface), `FOCUS_torch` (centre of the flame), `FOCUS_tablet` (centre of the tablet face), `FOCUS_crown` (centre of the crown band), `FOCUS_feet` (between the feet, on the broken chain).
- The flame material's Emission node must be labelled `TORCH_GLOW`. Name the sun light `SUN`.

### The monument (real dimensions, scale 1:1)
- Liberty Island at harbour level, roughly 300 m x 180 m, with a stone seawall and promenade around the edge.
- Fort Wood: 11-point star-shaped granite fortification, about 20 m tall including the foundation the pedestal stands on (foundation top ~20 m above ground). Thick battered walls, a lawn inside the star points, paths.
- Pedestal (Richard Morris Hunt): granite, ~27 m tall, square, tapered classical form: heavy base, a middle section with a recessed loggia/balcony on each face (columns, openings), a frieze with a row of round disc/shield ornaments, an observation balcony near the top, cornice. Visible rough-cut granite blocks with joints.
- Statue: copper, ~46 m from her base to the top of the torch (ground to torch tip ~93 m).
  - Striding pose: left foot forward, right heel raised; broken shackle and chain at her feet, partly hidden by the robe.
  - Robe (stola) and cloak (palla) with deep, heavy classical folds: vertical folds down the legs, diagonal cloak folds across the body from the left shoulder, cloak hanging at the back. She must read correctly from EVERY side: the camera does a full 360.
  - Right arm raised straight up (~12.8 m), hand holding the torch; the arm leaves the sleeve with folds bunched at the shoulder.
  - Left arm bent, holding the tablet (~7.2 m x 4.1 m) against her side, inscribed `JULY IV MDCCLXXVI` in Roman capitals (engraved or embossed text geometry).
  - Head ~5.3 m chin to cranium, calm classical face, straight nose, strong brow, hair gathered back; the face must be a real sculpted face (not a sphere), it will be shown in macro.
  - Crown: a band with 25 small windows and 7 tapered rays fanning out (up to ~2.7 m long).
  - Torch: bronze cup with decorative ring and handle, flame clad in gold leaf (solid gold flame sculpture, emissive glow at dusk).
- Inside: Eiffel's iron armature (central pylon and secondary frame) carries ~300 thin copper sheets. The build replay starts from this frame.

### How to sculpt the figure (the hard part)
Build the figure from code like a sculptor: a body/drapery base mesh (skin modifier, metaballs or lofted cross-sections from profile curves), then folds as displacement and boolean-free added cloth ridges, smoothed with subdivision. Check silhouettes front, side and back against the references. Avoid blobs: arms, torch, tablet, head and crown must have crisp, readable shapes.

### Build order (IMPORTANT: the video replays this order)
Each stage is its own collection. Every object gets custom properties `stage` (int) and `order` (int). The replay reveals objects one by one in `(stage, order)`, so split into MANY separate objects (aim for 250-600 revealable pieces): the island, the fort walls in segments, the pedestal course by course, and the statue's copper skin as panels (cut the finished skin into horizontal bands x angular segments, bottom to top, each panel its own object).
1. `01_harbour_island`: water, seabed, island, seawall
2. `02_fort_wood`: star fort, wall segments
3. `03_pedestal_core`: pedestal rising course by course
4. `04_pedestal_details`: loggias, columns, discs, balcony, cornice
5. `05_iron_armature`: Eiffel's pylon and frame (thin iron lattice)
6. `06_copper_feet_chain`: feet, shackle, chain, robe hem
7. `07_copper_robe`: robe and cloak panels, bottom to top
8. `08_left_arm_tablet`
9. `09_right_arm`
10. `10_torch_flame`
11. `11_head_face`
12. `12_crown_rays`
13. `13_environment`: trees, lawns, paths, flagpole, ferry boats, 40-80 tiny figures for scale, distant low-poly Manhattan / Jersey skyline silhouette
14. `14_materials_light`

### Materials and look
- Copper: verdigris green patina (pale blue-green), darker teal in the folds, subtle vertical streaks and panel seams, slight variation per panel.
- Granite: warm grey-beige, block variation. Fort: grey stone.
- Torch flame: gold leaf, polished; emissive TORCH_GLOW.
- Water: harbour grey-blue-green, small waves. Sky: clear with soft clouds.
- Light: golden hour, low sun from the front-left (so her face is lit), long soft shadows. EEVEE.

### Outputs
- `build.py`, `liberty.blend`
- Renders 1080x1350 (vertical), EEVEE: `hero_golden.png` (low 3/4 from the front-left, statue dominant), `hero_dusk.png` (same, torch lit), `closeup_face.png` (face + crown macro), `aerial.png` (island and star fort), `stages_grid.png` (2x3 of 6 build stages).
- `stats.md`: lines of code, object count, revealable pieces, polygons, copper panels, crown windows, build time per stage, total wall-clock time of your work so far.

### Final step: cinematic camera (do this LAST, after stats.md)
Run the shared camera rig (do not edit it):
`blender -b liberty.blend -P ../montazh-kit/zk_camrig.py -- --out cine --res 540x1350 --subject-stages 2-12`
First run it with `--preview --stills 150,390,470,700,980` and LOOK at the stills: the build replay, the face macro, the torch macro, the orbit, the aerial. If the face/torch shots miss, fix your FOCUS_* empties (not the rig) and rerun. Then run the full render (no --preview, no --stills) in the background and wait until `cine/cine.mp4` exists. Do not count this render in the time in stats.md.

### Rules
- Verify by rendering and LOOKING at your renders against all three references; fix silhouette, proportions, face and drapery before finishing. At least 2 review passes.
- If something fails in Blender, fix it and rerun; do not stop on the first error.
- Keep memory in check: instance repeated elements (blocks, windows, trees, figures) instead of copying meshes.
