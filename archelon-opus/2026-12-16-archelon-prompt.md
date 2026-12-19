# Archelon: зі скелета до живої, ліплення з пластиліну. Промпт (однаковий для Fable 5.2 і Opus 5.5)

Як запускати (папки на Маку вже готові, рефи на місці):
1. `~/zoyberg-work/archelon-fable/`: Claude Code, модель **Fable 5.2**. Засічи старт, встав промпт нижче без змін.
2. `~/zoyberg-work/archelon-opus/`: Claude Code, модель **Opus 5.5**. Той самий промпт.
   Кожного агента запускати строго у своїй папці. Мак на зарядці.
3. Наприкінці в кожному: `/cost` + загальний час. `stats.md`, `film/film.mp4` і `events.json` модель зробить сама.
4. Інтерфейс (панелі, лічильники, рефи збоку) і звук я накладаю в монтажі з `events.json`.

Стиль: як bubosees (ліплення в Blender з кульок до деталей, лічильник штрихів, точність), але свій: кожен шар своїм пластиліном (кістки слонова кістка → м'язи теракота → шкіра сланцево-сірий з відбитками стеків), скульптура стоїть на металевому каркасі-стрижні, як справжня скульптура, а наприкінці оживає в морі.

---

## PROMPT (English, paste as is)

You are a digital sculptor. Rebuild **Archelon ischyros** — the largest sea turtle that ever lived (Late Cretaceous, ~75 million years ago, 4.6 m long, known from only a handful of fossil skeletons) — from its skeleton to the living animal, as if sculpted by hand in **plasticine (modelling clay)**, entirely with Python code for Blender 5.3 run headless (`blender -b -P build.py`). No downloaded assets, no image-to-3D, no external models, no textures from the internet: procedural geometry, procedural materials, sculpt operations and code only. Hardware: MacBook M1 Pro, 16 GB RAM — keep it renderable. Work ONLY inside the current folder.

The deliverable is a **30-second film** of the sculpting process, rendered by you, plus data for an on-screen interface.

### References (in this folder — study every one before writing code)
- `ref_front_v2.jpg`, `ref_left_v2.jpg`, `ref_back_v2.jpg`, `ref_right_v2.jpg` (also all four in `ref_turnaround_v2.jpg`): the TARGET living animal from four sides. Your final sculpt must match these silhouettes and proportions.
- `ref_skeleton.jpg`: the fossil skeleton, mounted in a swimming pose. Stage 1 rebuilds these bones, but posed like the living animal in the `_v2` views, so that every bone fits inside the final body (the X-ray shot shows them there).
- `ref_hero_sea_v2.jpg`: the living animal in its Cretaceous sea — the look of the final shot.

### Anatomy facts
Where facts and pictures disagree: the four `_v2` reference views decide pose, silhouette and proportions (this is what `accuracy` measures); the facts below decide real-world scale, surface and skeleton structure.
- Scale the whole animal to 4.6 m from beak tip to tail tip. Take all other proportions (carapace length, head size, flipper span) from the reference views.
- Head long and narrow, a strongly HOOKED, downward-curving raptor-like beak whose tip overhangs the lower jaw; eyes high and set back; heavy jaw muscles behind the eyes. The head does not retract.
- NO hard shell: the carapace was LEATHERY, stretched over broad flat ribs that do not fuse; in life the ribs show as long bumps, plus one row of about seven low bumps along the midline and fainter lengthwise ridges on each side, as in the references. The plastron (belly) is made of thick bony plates with spiky, star-shaped edges and open gaps between them, as in `ref_skeleton.jpg`; not one solid plate.
- Front flippers long, narrow, wing-like paddles with five very long finger bones; rear flippers short and rounded; short tail.
- Skin: dark slate-grey above with lighter blotches, pale cream underside, fine pebbly scales on head and flippers.

### Look and style (IMPORTANT)
- Everything is **plasticine**: soft matte clay with subsurface scattering, slight sheen, tiny fingerprints and tool (sculpting-stick) marks, soft rounded edges. Each layer has its own clay colour:
  - bones: **ivory / bone-white clay**
  - muscles and fat: **warm terracotta clay** (red-brown)
  - skin: **slate-grey clay** with visible stick marks and scale stamping
  - final paint: real colours from the references painted ON the clay (still slightly clay-like, not glossy CG)
- The sculpture stands on a **sculptor's armature**: a black metal rod rising from a round dark wooden base, holding the turtle in its swimming pose at ~1.6 m above the base.
- Studio: deep charcoal background, one warm key light from the front-left, a cool rim light from behind-right, soft shadow on the base. Clean, premium, like a museum of craft.

### Coordinate contract
- 1 unit = 1 m, Z up. The turtle swims toward **-Y** (head at -Y). Centre of the carapace at x=0, y=0, z=1.6 (on top of the armature rod). Base disc at z=0.
- Create empties: `FOCUS_head` (on the beak/eye), `FOCUS_flipper` (middle of the left front flipper).

### The six passes (each pass = one collection; the film shows them in this order)
1. `01_bones` — rebuild the skeleton bone by bone in **ivory clay**, matching ref_skeleton: skull with hooked beak, jaw, neck vertebrae, dorsal vertebrae, ~10 pairs of broad flat ribs, pelvis, shoulder girdle, plastron struts, flipper bones (humerus, radius/ulna, wrist, five long fingers each), tail vertebrae. Each bone is its own object (aim for 150-250 bones). Custom props `stage`=1 and `order` (head → spine → ribs → limbs → tail).
2. `02_blobs` — "muscle blobs": 40-80 **terracotta clay** balls (metaballs or spheres) placed around the bones where the big muscles and fat go (jaw, neck, shoulders, flipper muscles, body cavity). They appear one by one, slightly squashing when they land.
3. `03_forms` — the body: merge everything into ONE clay mesh (voxel remesh of the blobs + a body hull following the ribs), in **slate-grey clay**. From here on the body is a SINGLE mesh with constant topology, and every following pass is a **shape key** on it, so the film can morph smoothly from pass to pass.
4. `04_detail` — shape key: leathery carapace ridges, rib bumps under the skin, flipper shape, beak hook, eye sockets, neck folds.
5. `05_fine_detail` — shape key: wrinkles, pebbly scales on head and flippers (stamped dabs), skin folds at the shoulders, stick marks. Count every sculpt dab as a "stroke" (target 80,000-200,000 strokes in total across passes; real `bpy.ops.sculpt` brush strokes if you can drive them headless, otherwise programmatic dabs = displacement stamps along stroke paths — but every stroke must really change the mesh).
6. `06_paint` — paint layers on the clay, one after another (base slate-grey, dark blotches, pale underside, beak and claw tint, eye), as vertex colours or a painted image texture; keep the clay feel.
After stage 6: `07_alive` — the armature rod and base disappear, the studio darkens into a deep blue **Cretaceous sea** (volumetric god-rays from above, floating particles, a few ammonites and small fish, a faint mosasaur silhouette far below), and the turtle starts swimming (keyframed flipper stroke ~3 s per stroke, slight head motion).

### Accuracy (real, not fake)
After every pass, render the turtle's silhouette from the four reference directions (front: camera at -Y; left: camera at +X; back: camera at +Y; right: camera at -X; the turtle's head is at -Y, so its left side is +X), compare with silhouette masks you extract from the four reference images, and compute IoU. The turtle, background and floor shadow are all grey, so a plain threshold will not work: build each mask carefully, leave out the shadow and the text label (FRONT/LEFT/BACK/RIGHT), save it as `ref_mask_<view>.png` and look at it. Method (the same for every pass and view): orthographic camera, turtle only (no rod, base or sea), crop both masks to their bounding boxes, scale each uniformly to the same width, align the box centres, compute IoU; `accuracy` = the mean of the four views. Report it as `accuracy` (0-100 %) per pass. Fix proportions until the final accuracy is as high as you can get (aim > 85 %). Save the four comparison overlays as `accuracy_<pass>.png`.

### The film (render it yourself, `film/film.mp4`, 1080x1350 vertical, 30 fps, 30 s = 900 frames, EEVEE, H.264)
ONE continuous camera, never cut. The camera slowly orbits the sculpture the whole time (azimuth 0° = in front, at -Y; positive = counter-clockwise seen from above):
| time | what happens | camera |
|---|---|---|
| 0.0-1.0 s | empty armature on the base | wide 3/4 front-right (az -40°, elev 15°) |
| 1.0-7.0 s | 01_bones: bones pop in one by one in `order`, each with a tiny squash-and-settle | slow orbit az -40° → 0° |
| 7.0-10.5 s | 02_blobs: terracotta balls drop onto the bones | az 0° → +30° |
| 10.5-13.0 s | 03_forms: the slate-grey body grows over the blobs (bones/blobs hidden as the skin closes) | az +30° → +60°, elev 10° |
| 13.0-16.5 s | 04_detail → 05_fine_detail morph (shape keys); macro push-in to the head and hooked beak | close-up on `FOCUS_head` (lens 85 mm, shallow DOF), az +60° → ~ +25° |
| 16.5-19.0 s | 06_paint: paint layers spread across the clay | pull back, glide along `FOCUS_flipper` (the left front flipper, on the +X side) |
| 19.0-21.0 s | 07_alive: rod and base vanish, studio dissolves into the sea, flippers start to stroke | pull back to full body, arriving at az +40° |
| 21.0-28.0 s | **full 360° orbit** around the swimming turtle; at ~24.5 s for 1 s the skin turns semi-transparent (X-ray) and the ivory skeleton is visible inside, then back to skin; the skeleton follows the same swimming motion as the body | az +40° → +400° (= +40° again), elev 8° → 20°, constant speed |
| 28.0-30.0 s | hold: hero 3/4 front-left low angle (az +40°, head on the left of the frame) like ref_hero_sea_v2, the turtle swims toward camera | slow push-in |
Keep a consistent framing: the turtle fills ~70 % of the frame width in wide shots.

### Outputs
- `build.py`, `archelon.blend`, `film/film.mp4`
- `events.json`: per frame → `stage` name, `strokes` (cumulative), `bones` (count shown), `vertices` (current mesh), `accuracy` (%), `paint_layer` (n/total), plus stage start/end times. The interface in the edit is driven by this file, so it must be exact.
- Stills 1080x1350: `still_bones.png`, `still_blobs.png`, `still_clay.png` (grey clay, fine detail), `still_painted.png` (on the armature), `still_alive.png` (in the sea, like ref_hero_sea_v2), `closeup_head.png`, `accuracy_*.png`.
- `stats.md`: lines of code, bones, blobs, strokes, final vertices, accuracy per pass, time per pass, total wall-clock time of your work (excluding the final film render).

### Rules
- Look at your stills next to the references; fix anatomy (hooked beak, long head, leathery ridged carapace, long flippers) before rendering the film. At least 2 review passes.
- First render the film as a preview (50 % resolution, every 3rd frame) and LOOK at the rendered frames nearest to 30, 200, 330, 450, 540, 620, 720, 750 (X-ray), 870. Then render the full film in the background and wait until `film/film.mp4` exists.
- If Blender fails, fix and rerun; do not stop on the first error.
- Keep memory in check: instance repeated pieces, keep the sculpt mesh under ~1.5 M vertices.
