# Smilodon: знайшли череп, Claude повернув обличчя. Промпт (однаковий для Fable 5.2 і Opus 5.5)

Як запускати (папки на Маку готові, рефи на місці):
1. `~/zoyberg-work/smilodon-fable/`: Claude Code, модель **Fable 5.2**. Засічи старт, встав промпт нижче без змін.
2. `~/zoyberg-work/smilodon-opus/`: Claude Code, модель **Opus 5.5**. Той самий промпт.
   Кожен агент строго у своїй папці. Мак на зарядці. **Тільки по черзі, не одночасно**: з Archelon Opus своїм pkill обірвав рендер Fable; зі Smilodon (17.12) два Blender одночасно загнали 16 ГБ у своп, кадр рендерився до 10 хв, а процеси рендеру двічі вбивала система (exit 137). Час виходить не чистий.
3. Наприкінці в кожному: `/cost` + загальний час. `stats.md`, `film/film.mp4` і `events.json` модель зробить сама.
4. Монтаж (з `~/zoyberg-work`): `montazh-kit/.venv/bin/python montazh-kit/2026-12-17-smilodon-montage.py smilodon-fable/film/film.mp4 smilodon-fable/events.json smilodon-opus/film/film.mp4 smilodon-opus/events.json smilodon-fable smilodon-montazh/2026-12-17-smilodon-duel-v1.mp4`, звук: `2026-12-16-archelon-sound-v2.py` (той самий, читає ті ж events.json).

Стиль: та сама серія, що Archelon (пластилін, кожен шар свого кольору, каркас, лічильники), але тепер хутро ліпиться стеком пасмо за пасмом, а наприкінці кішка оживає біля смоляного озера в льодовиковій Каліфорнії.

Рефи: `ref_front/left/back/right.jpg` і `ref_turnaround.jpg`, `ref_hero_alive.jpg` згенеровані (Higgsfield, nano_banana_3). Справжні фото: `ref_skull.jpg` (James St. John, CC BY 2.0), `ref_skeleton.jpg` (Momotarou2012, CC BY-SA 3.0), `ref_skeleton_side.jpg` (TheUltimateGrass, CC0), усі з Wikimedia Commons. Якщо показуємо фото в пості, кредит у реплаї.

Виправлено 17.12 після першого прогону (v2): повний шлях до Blender (команди `blender` на цьому Маку немає в PATH); фраза про вуса в масках; «кожен прохід = колекція» суперечило «одна сітка + shape keys»; камера «весь час обертається» суперечила таблиці; межа 04_detail/05_fur не була задана; 70 % ширини кадру неможливі у видах спереду і ззаду; висота камери у фінальному кадрі; точна схема `events.json` (те, що читає монтаж); `started.txt` для чесного часу; рендер, який можна продовжити.

---

## PROMPT (English, paste as is)

You are a digital sculptor. Rebuild **Smilodon fatalis**, the sabre-toothed cat (Late Pleistocene, extinct about 10,000 years ago; more than 2,000 individuals were pulled out of the La Brea Tar Pits in Los Angeles), **starting from its skull** and ending with the living animal, as if sculpted by hand in **plasticine (modelling clay)**, entirely with Python code for Blender 5.3 run headless (`/Applications/Blender.app/Contents/MacOS/Blender -b -P build.py`; there is no `blender` command on the PATH). No downloaded assets, no image-to-3D, no external models, no textures from the internet: procedural geometry, procedural materials, sculpt operations and code only. Hardware: MacBook M1 Pro, 16 GB RAM: keep it renderable. Work ONLY inside the current folder. Never kill or touch processes you did not start yourself (another Blender may be running on this Mac): stop only your own processes, by their PID. Your very first action: write the current date and time to `started.txt` (the total time in `stats.md` is counted from it).

The deliverable is a **30-second film** of the sculpting process, rendered by you, plus data for an on-screen interface.

### References (in this folder: study every one before writing code)
- `ref_skull.jpg`: a real Smilodon fatalis skull with jaw and neck vertebrae, side view (photo). The film STARTS from this skull, so make it the most accurate part of the skeleton.
- `ref_skeleton.jpg` (3/4 front view) and `ref_skeleton_side.jpg` (side view, La Brea museum mount): real mounted skeletons. Pass 1 rebuilds these bones, but posed like the living animal in the four views below, so that every bone fits inside the final body (the X-ray shot shows them there).
- `ref_front.jpg`, `ref_left.jpg`, `ref_back.jpg`, `ref_right.jpg` (also all four in `ref_turnaround.jpg`): the TARGET living animal from four sides, standing. Your final sculpt must match these silhouettes and proportions.
- `ref_hero_alive.jpg`: the living animal in Ice Age California: the look of the final shot.

### Anatomy facts
Where facts and pictures disagree: the four view references decide pose, silhouette and proportions (this is what `accuracy` measures); the facts below decide real-world scale, skull and skeleton structure.
- Scale: about 1.0 m at the shoulder, about 1.75 m from nose tip to the base of the tail. Take the other proportions from the reference views.
- Skull: short face, high domed cranium, huge flattened upper canines (sabres) about 18 cm long, curved, with fine serrations, reaching below the chin when the mouth is closed; a bony flange on the front of the lower jaw that guards the sabres; small incisors in an arc in front; very few cheek teeth. The jaw could open about 110°. Large mastoid area for the powerful head-depressing neck muscles.
- Body: very robust, bear-like build; massive forelimbs and shoulders, huge front paws with retractable claws, thick neck, deep chest, lower back sloping down to the hips, relatively short hind limbs, a very short bobtail (much shorter than a lion's).
- Skeleton: skull, mandible, 7 neck vertebrae with big processes, ~13 thoracic + 7 lumbar vertebrae, 13 pairs of ribs, sternum, scapulae, pelvis, sacrum, humerus, radius/ulna, carpals, metacarpals and phalanges with claw cores on each paw, femur, tibia/fibula, tarsals, metatarsals, phalanges, patellae, a short tail of ~13 small vertebrae.
- Coat: short fur, tawny sand-brown with faint darker spots on the flanks and legs, pale cream belly, throat and muzzle, dark tail tip and ear backs, as in the references.

### Look and style (IMPORTANT)
- Everything is **plasticine**: soft matte clay with subsurface scattering, slight sheen, tiny fingerprints and tool (sculpting-stick) marks, soft rounded edges. Each layer has its own clay colour:
  - bones: **ivory / bone-white clay** (sabres a slightly warmer ivory)
  - muscles: **warm terracotta clay** (red-brown)
  - skin: **slate-grey clay** with visible stick marks
  - fur: the grey clay combed into fur with a sculpting stick: thousands of short directional grooves and clay strands following the real hair flow (forward on the muzzle, down the legs, backward along the body, whorls at the shoulders)
  - final paint: real colours from the references painted ON the clay (still clay-like, not glossy CG)
- The sculpture stands on a **round dark wooden base** (top of the base at z=0); all four paws rest on it, and a black metal **armature rod** rises from the base into the belly, like a real sculpture armature.
- Studio: deep charcoal background, one warm key light from the front-left, a cool rim light from behind-right, soft shadow on the base. Clean, premium, like a museum of craft.

### Coordinate contract
- 1 unit = 1 m, Z up. The cat faces **-Y** (head at -Y). Body centre at x=0, y=0; paws on the base top at z=0.
- Create empties: `FOCUS_head` (between the eye and the sabre), `FOCUS_paw` (on the left front paw, +X side).

### The six passes (the film shows them in this order)
Collections: `01_bones`, `02_blobs`, `03_forms` and `07_alive` hold their own objects. Passes 4-6 add no new objects: they are shape keys and paint layers on the single `03_forms` body mesh (link that same object into collections `04_detail`, `05_fur`, `06_paint` so that all six exist).
1. `01_bones`: rebuild the skeleton bone by bone in **ivory clay**, matching the skeleton references. **The skull comes first and stands alone for a moment** (it is the hook of the film), then the mandible, then neck → spine → ribs → girdles → limbs → paws → tail. Each bone is its own object (aim for 180-260 bones). Custom props `stage`=1 and `order`.
2. `02_blobs`: "muscle blobs": 50-90 **terracotta clay** balls (metaballs or spheres) placed around the bones where the big muscles go (temporalis and masseter, neck depressors, huge shoulders and forearms, back, thighs, chest). They appear one by one, slightly squashing when they land.
3. `03_forms`: the body: merge everything into ONE clay mesh (voxel remesh of the blobs + a body hull over the ribcage and limbs) in **slate-grey clay**, with the sabres as separate ivory objects that stay. From here on the body is a SINGLE mesh with constant topology, and every following pass is a **shape key** on it, so the film can morph smoothly from pass to pass.
4. `04_detail`: shape key: eye sockets and eyelids, nose, lips that drape over the sabres, ear shapes, the muscle masses under the skin, paw pads and toes, skin folds at the elbows and neck.
5. `05_fur`: shape key: comb the fur into the clay, pass by pass along the hair-flow map: short directional grooves and raised strands, finer on the face, longer on the throat ruff and the belly. Count every stick pass as a "stroke" (target 100,000-250,000 strokes in total across passes 4-5; real `bpy.ops.sculpt` brush strokes if you can drive them headless, otherwise programmatic dabs = displacement stamps along stroke paths, but every stroke must really change the mesh).
6. `06_paint`: paint layers on the clay, one after another (base tawny, cream underside and muzzle, faint spots, dark ear backs and tail tip, nose and lips, eyes, ivory tint on sabres and claws), as vertex colours or a painted image texture; keep the clay feel.
After pass 6: `07_alive`: the armature rod and base disappear, the studio dissolves into **Ice Age California at golden hour** (dry grassland, a black glossy tar pit with reflections, a few oak trees, a hazy herd of mammoths and bison far away as simple silhouettes, dust particles in warm backlight), and the cat starts walking slowly (keyframed four-leg walk cycle ~1.2 s per cycle, head slightly swaying, tail flick, one slow blink).

### Accuracy (real, not fake)
After every pass, render the cat's silhouette from the four reference directions (front: camera at -Y; left: camera at +X; back: camera at +Y; right: camera at -X; the head is at -Y, so its left side is +X), compare with silhouette masks you extract from the four reference images, and compute IoU. The background is a grey gradient, the fur is sand-coloured and there is a floor shadow, so a plain threshold will not work: build each mask carefully, leave out the shadow and the text label (FRONT/LEFT/BACK/RIGHT), keep the sabres in the outline but leave the whiskers out, save it as `ref_mask_<view>.png` and look at it. Method (the same for every pass and view): orthographic camera, cat only (no rod, base or landscape), crop both masks to their bounding boxes, scale each uniformly to the same width, align the box centres, compute IoU; `accuracy` = the mean of the four views. Report it as `accuracy` (0-100 %) per pass. Fix proportions until the final accuracy is as high as you can get (aim > 85 %). Save the four comparison overlays as `accuracy_<pass>.png`.

### The film (render it yourself, `film/film.mp4`, 1080x1350 vertical, 30 fps, 30 s = 900 frames, EEVEE, H.264)
ONE continuous camera, never cut: it glides smoothly through the positions in the table and never jumps (azimuth 0° = in front, at -Y; positive = counter-clockwise seen from above, so +90° is the cat's left side, +X):
| time | what happens | camera |
|---|---|---|
| 0.0-1.5 s | ONLY the ivory skull (with sabres) on the empty armature, slowly turning light across it | close 3/4 side on `FOCUS_head` (az -60°, elev 8°, lens 70 mm) |
| 1.5-7.0 s | 01_bones: the jaw clicks on, then the rest of the bones pop in one by one in `order`, each with a tiny squash-and-settle | pull back to full body while orbiting az -60° → 0° |
| 7.0-10.5 s | 02_blobs: terracotta balls drop onto the bones | az 0° → +30° |
| 10.5-13.0 s | 03_forms: the slate-grey body grows over the blobs (bones/blobs hidden as the skin closes) | az +30° → +60°, elev 10° |
| 13.0-16.5 s | 04_detail (13.0 to ~14.2 s) → 05_fur (~14.2 to 16.5 s) morph (shape keys): the fur is combed in; macro push-in to the face and sabres | close-up on `FOCUS_head` (lens 85 mm, shallow DOF), az +60° → ~ +25° |
| 16.5-19.0 s | 06_paint: paint layers spread across the clay | pull back, glide along the left front leg to `FOCUS_paw` |
| 19.0-21.0 s | 07_alive: rod and base vanish, studio dissolves into the Ice Age landscape, the cat starts walking (walking in place, the ground slides under it) | pull back to full body, arriving at az +40° |
| 21.0-28.0 s | **full 360° orbit** around the walking cat; at ~24.5 s for 1 s the skin turns semi-transparent (X-ray) and the ivory skeleton is visible inside, then back to fur; the skeleton follows the same walking motion as the body | az +40° → +400° (= +40° again), elev 6° → 18°, constant speed |
| 28.0-30.0 s | hold: hero 3/4 front-left low angle (az +40°, head on the left of the frame) like `ref_hero_alive.jpg`, the cat walks toward camera and opens its mouth slightly to show the sabres | az stays +40°, elev eases 18° → ~5°, slow push-in |
Keep a consistent framing: in wide side and 3/4 views the cat fills ~70 % of the frame width. The frame is vertical, so in front and back views fit the cat by height instead (about 60 % of the frame height); never crop the body in a wide shot.

### Outputs
- `build.py`, `smilodon.blend`, `film/film.mp4`
- `events.json` with `{"frames": [...], "stages": [...]}`. `frames` has exactly 900 entries in film order (entry 0 = the first frame); each entry has exactly these keys: `stage` (one of `00_skull`, `01_bones`, `02_blobs`, `03_forms`, `04_detail`, `05_fur`, `06_paint`, `07_alive`), `strokes` (integer, cumulative), `bones` (integer, bones on screen so far), `blobs` (integer, blobs landed so far), `vertices` (integer, vertices of the sculpture objects visible in that frame), `accuracy` (number 0-100: the silhouette accuracy of what is on screen in that frame; measure it at least every 10th frame while the sculpture is being built and interpolate; after pass 6 keep the final value), `paint_layer` (string "n/total", "0/7" before painting starts), `xray` (true/false). `stages` is a list of `{name, start, end}` in seconds. The interface in the edit is driven by this file, so it must be exact: compute every number from the same timeline code that sets the keyframes.
- Stills 1080x1350: `still_skull.png` (the lone skull with its sabres, no mandible yet), `still_bones.png`, `still_blobs.png`, `still_clay.png` (grey clay, fur combed), `still_painted.png` (on the base), `still_alive.png` (in the landscape, like ref_hero_alive), `closeup_head.png`, `accuracy_*.png`.
- `stats.md`: lines of code, bones, blobs, strokes, final vertices, accuracy per pass, time per pass, total wall-clock time of your work counted from `started.txt` (excluding the final film render), and the film render time separately.

### Rules
- Look at your stills next to the references; fix anatomy (sabre length and curve, short face, massive forelimbs, sloping back, bobtail) before rendering the film. At least 2 review passes.
- First render the film as a preview (50 % resolution, every 3rd frame) and LOOK at the rendered frames nearest to 20, 120, 250, 360, 450, 540, 620, 750 (X-ray), 870. Then render the full film in the background and wait until `film/film.mp4` exists. Render it from the saved `smilodon.blend` in a fresh Blender process (not the one that built the scene: it holds gigabytes of build data), to PNG frames that are skipped if they already exist, so a render that dies can simply be restarted; encode the frames to H.264 at the end.
- If Blender fails, fix and rerun; do not stop on the first error.
- Keep memory in check: instance repeated pieces, keep the sculpt mesh under ~1.5 M vertices, keep the peak memory of any of your processes under ~6 GB.
