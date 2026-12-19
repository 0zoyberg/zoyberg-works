# Ebbets Field: «тоді і зараз». Промпт для Claude Code (перше відео нового напряму)

Як запускати (папка на Маку готова, рефи на місці):
1. `~/zoyberg-work/ebbets-field/`: Claude Code, модель **Fable 5.2** (соло, не дуель). Засічи старт, встав промпт нижче без змін. Мак на зарядці.
2. Наприкінці: `/cost` + загальний час. `stats.md`, `film/film.mp4`, `events.json`, ключові кадри для відео-моделі й git-історію модель зробить сама.
3. Далі я: ключові кадри `keyframes/*.png` → Higgsfield (натовп, 1955) → монтаж + звук → показую тобі.

Рефи (Wikimedia Commons): `ref_facade_1920.jpg` (Bain News Service, LOC, public domain), `ref_grandstand_1918.jpg` (Western Newspaper Union, NARA, public domain), `ref_aerial_postcard.jpg` (листівка Tichnor Bros., Boston Public Library; ліцензію перевірити перед показом у пості), `ref_facade_night_1950.jpg` і `ref_interior_night_1950.jpg` (кадри з фільму 1950; ліцензію перевірити), `ref_now_apartments.jpg` (сучасне фото, лише як реф для моделі, у пості не показувати без перевірки ліцензії).

Чесність для поста: оригінальні креслення 1912 року в мережі не опубліковані. Ми будуємо за задокументованими розмірами (SABR, Ballpark Museum, Wikipedia), архівними фото і реальною сіткою вулиць з OpenStreetMap. Тому в хуку не писати «Claude got the blueprints», а писати «real measurements + archive photos».

---

## PROMPT (English, paste as is)

You are an architectural historian and a technical artist. Rebuild **Ebbets Field**, the home of the Brooklyn Dodgers (opened April 9, 1913; demolished from February 23, 1960), **exactly where it stood**, as it looked in the **summer of 1955**, the year the Dodgers won their only World Series. Everything is Python code for Blender 5.3 run headless (`blender -b -P build.py`). No downloaded 3D models, no image-to-3D, no textures from the internet: procedural geometry, procedural materials and code only. The ONLY external data you may download is OpenStreetMap (see below). Hardware: MacBook M1 Pro, 16 GB RAM: keep it renderable. Work ONLY inside the current folder. Never kill or touch processes you did not start yourself: stop only your own processes, by their PID.

The deliverable is a **40-second film**: today's block → the towers disappear → the ballpark rises on its real footprint → the camera walks in through the rotunda and the tunnel until the field opens up. Plus keyframes for a video model, data for an on-screen interface, and a git history that proves the process.

### 0. Proof of process (do this first)
- `git init` in this folder. After EVERY stage below, `git add -A && git commit -m "stage NN: <what was built>, <key numbers>"`. Commit code, stats, small stills; add `film/frames/`, `cache/` and `*.blend1` to `.gitignore`. Do not push anywhere.
- Keep `log.md`: one line per step with local time, what you did, what went wrong and how you fixed it.

### 1. Real site data (OpenStreetMap)
Download buildings, streets and sidewalks around the site with the Overpass API (`https://overpass-api.de/api/interpreter`), bbox south,west,north,east = `40.6600,-73.9650,40.6690,-73.9510`: `way["building"]`, `way["highway"]`, `relation["building"]`, with `out body; >; out skel qt;`. Save as `osm.json` and write `osm_credit.txt`: "© OpenStreetMap contributors, ODbL". Convert lat/lon to local metres (equirectangular around 40.6650,-73.9580 is fine), extrude buildings using `height` or `building:levels` × 3.1 m (default 4 levels for row houses). This is the "today" city.
- The ballpark block is bounded by **Bedford Avenue (east), Sullivan Place (south), McKeever Place (west; called Cedar Street before 1932) and Montgomery Street (north)**, about 5.7 acres. Today the block holds the **Ebbets Field Apartments** (completed 1962, 24 floors, about 82 m tall, home to 1,317 families). Find these towers in the OSM data (if their height tag is missing, use 82 m) and keep them as separate objects named `NOW_tower_*`.
- Real geography decides the layout: **home plate and the rotunda entrance were at the corner of Sullivan Place and McKeever Place (south-west)**; the right-field wall ran along **Bedford Avenue**; left field faced Montgomery Street. The ground sloped, so the right-field side sat higher above the street.

### 2. Historical facts (1955 state)
Where facts and photos disagree: facts decide dimensions, photos decide look and materials.
- Field (1948-1957): LF line 348 ft, left-centre 351 ft, deep left-centre 393 ft, deep right-centre bleacher corner 376 ft, centre-field notch 399 ft, right-centre 344 ft and 318 ft (the two edges of the scoreboard), RF line 297 ft, backstop 71 ft behind home plate. Standard 90 ft diamond.
- Grandstand: double-deck steel-and-concrete grandstand that, after the 1931 extension, wraps from right field around home plate and across left and centre field, leaving a notch in deep right-centre. Upper deck with a roof on thin steel columns (see `ref_grandstand_1918.jpg` for the truss roof and column rhythm), press box level added 1929. Capacity in 1955: 31,902. Light towers on the roof (night baseball from 1938).
- Right field: a concrete wall along Bedford Avenue with a tall screen on top (a 20 ft screen was added in 1930) and a large scoreboard jutting out about 5 ft at a 45° angle, with about 289 different angles in the wall and scoreboard. A **Schaefer beer sign on top of the scoreboard** (the "h" lit for a hit, the "e" for an error) and below the scoreboard the famous **Abe Stark sign, 3 ft high by 30 ft long: "HIT SIGN, WIN SUIT"**. Ad panels along the wall (see `ref_interior_night_1950.jpg`).
- Facade (see `ref_facade_1920.jpg`, `ref_facade_night_1950.jpg`): red-brown brick, tall round-arched windows with fanlights and small panes, cream stone capitals and trim at the pilasters, a curved corner at the main entrance with a big illuminated "EBBETS FIELD" sign over it, a metal canopy over the entrance gates.
- **Rotunda** (main entrance at the corner): an 80-foot circle enclosed in Italian marble, the floor tiled with the pattern of a **baseball's stitches**, a domed ceiling 27 ft high at its centre, and a **chandelier with 12 arms shaped like baseball bats holding 12 globes shaped like baseballs**. Ticket windows around the rotunda.
- `ref_aerial_postcard.jpg`: the overall massing seen from above (a hand-coloured postcard, so use it for shape and proportion, not for exact measurements).

### 3. Stages (each stage = one collection; the film shows them in this order)
- `00_now`: today's block from OSM with the 1962 towers and the surrounding Crown Heights streets and brownstones.
- `01_clear`: the `NOW_tower_*` objects disappear floor by floor (each floor is an object or a boolean slice; count floors removed), leaving the bare block with the street grid intact.
- `02_footprint`: glowing lines draw the 1955 footprint and the field geometry on the ground (foul lines, outfield wall polyline with the real distances, diamond).
- `03_frame`: steel columns, beams and roof trusses rise (count every steel member as a `part`).
- `04_stands`: concrete decks and seating rows, aisles and stairs (instance the seats; count them).
- `05_facade`: brick walls with arched windows, stone trim, canopy, the "EBBETS FIELD" sign, the rotunda volume.
- `06_field`: grass with mowing stripes, the dirt infield, bases, mound, dugouts, the right-field wall, screen, scoreboard, Schaefer and Abe Stark signs, flagpole, light towers.
- `07_1955`: the neighbourhood around also changes to 1955: remove or swap out the modern buildings OSM marks as built after 1960 if a `start_date` tag exists, add period cars parked on the streets (simple procedural cars), striped awnings, crowds as simple instanced figures streaming to the gates, summer afternoon light.
- `08_inside`: the rotunda interior (marble walls, stitch floor, dome, chandelier, ticket windows), the dark tunnel under the stands, and the view onto the field from the tunnel mouth.

### 4. Accuracy (real, not fake)
Compute and report `accuracy` per stage as the mean of:
- **Field geometry**: for each of the 10 published distances in section 2, measure the same distance in your model; score = mean over distances of max(0, 1 - |error| / published).
- **Footprint on the real block**: IoU between the top-down 1955 ballpark footprint and the OSM block polygon bounded by the four streets.
Save `accuracy_report.md` (every distance: published vs yours) and `accuracy_topdown.png` (your footprint over the OSM block). Aim > 95 % before rendering the film.

### 5. The film (render it yourself, `film/film.mp4`, 1080x1350 vertical, 30 fps, 40 s = 1200 frames, EEVEE, H.264)
ONE continuous camera, never cut:
| time | what happens | camera |
|---|---|---|
| 0.0-4.0 s | `00_now`: today's Crown Heights block, the 24-floor towers, late-afternoon light | drone shot from the south-west, ~250 m away, 120 m up, slow push |
| 4.0-8.0 s | `01_clear`: the towers vanish floor by floor | slow push and descent |
| 8.0-10.0 s | `02_footprint`: the glowing footprint and field lines draw themselves | rising to ~45° top-down |
| 10.0-24.0 s | `03_frame` → `06_field`: the ballpark rises piece by piece in a fixed `order` (each piece pops in with a tiny settle) | slow orbit around the block, ~120°, ending looking from behind home plate toward right field |
| 24.0-28.0 s | `07_1955`: the light turns to a warm 1955 summer afternoon, cars and crowds appear on Sullivan Place and Bedford Avenue | continue orbit, descend toward the corner of Sullivan Place and McKeever Place |
| 28.0-32.0 s | street level at the corner: the curved facade, the sign, the canopy, people entering | eye level 1.7 m, walk toward the gates |
| 32.0-35.5 s | `08_inside`: through the gates into the rotunda: the stitch floor, the bat chandelier overhead | slow walk, tilt up to the chandelier and back down |
| 35.5-38.0 s | the dark tunnel under the stands | walk forward, exposure drops |
| 38.0-40.0 s | the field opens up in front: green grass, the right-field wall and scoreboard in the sun | step out of the tunnel mouth, hold |
Keep the camera smooth (Bezier path, no sudden turns).

### 6. Keyframes for the video model (`keyframes/`, 1080x1350 PNG)
`k1_corner_1955.png` (street corner, facade and crowd), `k2_rotunda.png` (inside the rotunda, chandelier visible), `k3_tunnel.png` (inside the tunnel, the bright field at the end), `k4_field.png` (from the tunnel mouth), `k5_stands.png` (from the upper deck behind home plate toward right field), `k6_now.png` (the same viewpoint as k1 but today, with the towers). These must be clean (no UI, no labels), physically plausible light, sharp.

### 7. Outputs
- `build.py`, `ebbets.blend`, `film/film.mp4`, `keyframes/*.png`, `osm.json`, `osm_credit.txt`, `log.md`, `accuracy_report.md`
- `events.json` with `{"frames": [...]}`: per frame → `stage` name (`00_now` … `08_inside`), `year` (2026 during `00_now` and `01_clear`, counting down to 1955 by the end of `02_footprint`, then 1955), `floors_removed`, `parts` (cumulative), `seats` (cumulative), `accuracy` (%), plus stage start/end times. The interface in the edit is driven by this file, so it must be exact.
- Stills 1080x1350: `still_now.png`, `still_footprint.png`, `still_frame.png`, `still_complete_aerial.png` (match the angle of `ref_aerial_postcard.jpg`), `still_facade.png` (match `ref_facade_1920.jpg`), `still_rotunda.png`, `still_field.png`, `accuracy_topdown.png`.
- `stats.md`: lines of code, OSM buildings imported, floors removed, steel parts, seats, accuracy per stage, time per stage, total wall-clock time of your work (excluding the final film render).

### Rules
- Look at your stills next to the references; fix proportions, the facade rhythm and the right-field wall before rendering the film. At least 2 review passes.
- First render the film as a preview (50 % resolution, every 3rd frame) and LOOK at the frames nearest to 60, 180, 270, 450, 690, 780, 900, 1000, 1100, 1180. Then render the full film in the background and wait until `film/film.mp4` exists.
- If Blender fails, fix and rerun; do not stop on the first error.
- Keep memory in check: instance seats, windows, figures and cars; keep the scene under ~3 M vertices.
- Commit after the final render too (`stage 09: film rendered`).
