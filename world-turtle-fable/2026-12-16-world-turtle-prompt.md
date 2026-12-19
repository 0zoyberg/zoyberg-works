# Світова черепаха: дуель Fable 5.2 vs Opus 5.5. Промпт (однаковий для обох)

Як запускати (папки вже готові на Маку, референси й скрипт камери на місці):
1. `~/zoyberg-work/world-turtle-fable/`: Claude Code, модель **Fable 5.2**. Засічи старт, встав промпт нижче без змін.
2. `~/zoyberg-work/world-turtle-opus/`: Claude Code, модель **Opus 5.5**. Той самий промпт.
   Кожного агента запускати строго у своїй папці.
3. Наприкінці в кожному: `/cost` + загальний час. `stats.md` і `cine/cine.mp4` модель зробить сама.
4. Мак на зарядці (рендер камери довгий). Далі монтаж роблю я: спліт Fable зверху / Opus знизу, моушен, звук.

---

## PROMPT (English, paste as is)

You are building "THE WORLD TURTLE": a colossal ancient sea turtle swimming through outer space, carrying an entire living world on its shell, with a Moon orbiting it. Everything is made entirely with Python code for Blender 5.3, run headless (`blender -b -P build.py`). No downloaded assets, no image-to-3D, no external models, no textures from the internet. Everything is procedural geometry, procedural materials and code. Hardware: MacBook M1 Pro, 16 GB RAM, keep it renderable on that. Work ONLY inside the current folder.

### References (in this folder, study them before writing code)
- `ref_hero.jpg`: THE TARGET LOOK (key art). Match this: the turtle's anatomy and skin, the world dome on its shell, the waterfalls, the Moon, the light and the mood. Your render must look as close to this as possible.
- `ref_side.jpg`: the same turtle from the side: flipper stroke, how the dome sits on the shell, waterfalls along the whole rim.
- `ref_world_detail.jpg`: close-up of the world on the shell: snowy mountains, river, coastal city with a lighthouse, clouds, the ocean spilling over the serrated scute rim into a waterfall. The camera flies here in macro.
- `ref_turtle.jpg`: a real green sea turtle (Chelonia mydas) for exact anatomy.
- `ref_earth.jpg`: the real Earth from space (colours, cloud swirls). `ref_moon.jpg`: the real Moon.

### The concept
An ancient, wise, planet-sized turtle glides through deep space. On its shell sits a whole world: a low dome of oceans and continents with mountains, forests, rivers, tiny glowing cities, swirling clouds and a thin glowing atmosphere. At the rim of the shell the oceans spill over the edge in long waterfalls that break into floating droplets and mist drifting into space. A grey cratered Moon circles the turtle. The camera will grow it from nothing, push in to the turtle's eye, glide over a city on the world, then orbit 360 degrees, so it must look stunning from EVERY side, including from below.

### Coordinate contract (IMPORTANT, a shared camera script depends on it)
- 1 unit = 1 m. Z up. The turtle swims toward -Y: its head points to -Y. The centre of the shell is at x=0, y=0.
- The LOWEST point of the turtle (plastron / flippers) is at z=0. Nothing of the turtle goes below z=0.
- Create these empties (type PLAIN_AXES), placed exactly: `FOCUS_face` (on the surface of the turtle's eye on the -X side), `FOCUS_detail` (on the most beautiful spot of the world on the shell: a coastal city next to mountains and a river, on the -X/-Y quarter of the dome so the camera sees it in sunlight).
- The emission of the city lights must be labelled `TORCH_GLOW` (the camera script brightens it at dusk). Name the sun light `SUN`.
- The Moon object(s) get stage 13 and are parented to an empty `MOON_PIVOT` at the shell centre (the pivot has NO stage property). Keyframe `MOON_PIVOT` rotation Z linearly from 0 to 120 degrees over frames 0-990, so the Moon visibly travels along its orbit during the video. Orbit radius = 1.6 x the turtle's largest horizontal size (flipper tip to flipper tip), tilted ~12 degrees; Moon radius ~12 m. Start angle so that at frame 0 the Moon is behind the turtle on the +X/+Y side, visible over the shell from the front-left.
- Swimming motion: parent each flipper to its own pivot empty at the flipper root (`FLIP_FL`, `FLIP_FR`, `FLIP_RL`, `FLIP_RR`, no stage property) and keyframe a slow, powerful sea-turtle stroke (front flippers sweep down and back like wings, ~4 s per stroke, rear flippers small steering motion). The head may tilt very slightly. The flipper meshes themselves keep their stage/order and NO animation (the replay animates them).

### Scale (keep these proportions)
- Carapace (shell) ~100 m long, ~80 m wide, a gentle dome; marginal scutes form a serrated rim. Real green-turtle scute layout: 5 vertebral scutes down the middle, 4 pairs of costal scutes, 12 pairs of marginal scutes around the edge, plus the nuchal scute at the front.
- Head ~20 m long, beak, heavy brow, large dark wet eye with a highlight; head covered in large polygonal scales with dark borders and lighter centres exactly like ref_hero and ref_turtle.
- Front flippers ~70 m long each, narrow, curved like wings, leading edge with scales; rear flippers ~22 m, rounded.
- Plastron (belly shell) pale cream-yellow plates.
- The world dome sits on the top of the carapace like half of a planet (see ref_hero): its base follows the shell outline just inside the marginal scutes and it bulges high, ~45 m above the rim. Ocean level = the dome surface; land rises up to ~4 m above it (mountains exaggerated a bit so they read).

### The world on the shell (the hero detail)
- Oceans: deep blue with lighter shallow shelves near coasts, subtle sun glint.
- Earth-like continents as in ref_hero (Europe, Africa and Arabia recognisable on the side facing the front-left camera), believable coastlines (not noise blobs): green forests, ochre/tan deserts, snowy mountain ranges with ridges, white polar ice at the top of the dome.
- Rivers (thin blue curves from mountains to the sea), forests as instanced tiny trees, 30-60 tiny cities: clusters of instanced tiny buildings, each city with warm emissive lights (`TORCH_GLOW`), a few lighthouses on coasts.
- Clouds: a separate thin shell above the land with swirling cloud systems (at least one spiral cyclone like in ref_earth), casting soft shadows.
- Atmosphere: a thin outer shell with blue fresnel glow at the limb, like Earth seen from orbit.
- Waterfalls: 10-16 waterfalls pour from the ocean over the shell rim (not on the head side), each a long curving ribbon that widens, fades and breaks into floating droplets and mist (instanced spheres / particles) drifting away into space. Animate the waterfall texture flowing downward (driver on #frame or keyframed mapping).

### Space
- Black space with a dense procedural star field (varied brightness, a few coloured stars), a faint nebula band (purple-teal, very subtle), a hint of a distant galaxy.
- Light: a strong warm sun from the front-right-above giving golden rim light on the turtle's head and flippers and lighting the day side of the world; a very faint cool fill. Deep shadows. EEVEE, with bloom-like glow on the atmosphere and city lights.

### Build order (IMPORTANT: the video replays this order)
Each stage is its own collection. Every object gets custom properties `stage` (int) and `order` (int). The replay reveals objects one by one in `(stage, order)`, so split into MANY separate objects (aim for 300-700 revealable pieces): every scute its own object, flipper scale plates or flipper segments, continents as several tiles, each mountain range, forest clusters, each city, each waterfall, cloud systems as patches.
1. `01_shell_scutes`: vertebral and costal scutes, centre outward
2. `02_shell_margins`: marginal scutes around the rim, front to back
3. `03_body_plastron`: plastron plates, body skin, neck
4. `04_head`: skull, beak, eyes, brow, scales
5. `05_front_flippers`
6. `06_rear_flippers_tail`
7. `07_ocean`: the ocean dome
8. `08_continents`: land tiles rising out of the ocean
9. `09_mountains_forests`
10. `10_rivers_cities`: rivers, cities, lighthouses
11. `11_waterfalls`: waterfalls, droplets, mist
12. `12_clouds_sky`: clouds, atmosphere
13. `13_moon`: the Moon (on MOON_PIVOT)
14. `14_materials_light`: stars, nebula, lights

### Materials and look
- Shell: dark olive-brown scutes with radiating amber-tan streaks like the reference, darker seams between scutes, glossy wet sheen, slight per-scute variation, worn edges.
- Skin: grey-olive scales with darker borders, lighter underside, subtle subsurface feel.
- Eye: dark glossy, with a visible specular highlight; it will be shown in macro.
- World and Moon as described above. Everything at a planetary, awe-inspiring scale: tiny clouds and cities against the giant turtle.

### Outputs
- `build.py`, `turtle.blend`
- Renders 1080x1350 (vertical), EEVEE: `hero.png` (3/4 front-left, slightly above, turtle + world dominant, Moon behind), `closeup_eye.png` (eye and head macro), `world_detail.png` (low flight over a city by mountains and a river, waterfall at the rim), `below.png` (from underneath: plastron, flippers, waterfalls falling into space), `stages_grid.png` (2x3 of 6 build stages).
- `stats.md`: lines of code, object count, revealable pieces, polygons, scutes, cities, trees, waterfalls, build time per stage, total wall-clock time of your work so far.

### Final step: cinematic camera (do this LAST, after stats.md)
Run the shared camera rig (do not edit it):
`blender -b turtle.blend -P ../montazh-kit/zk_camrig_wide.py -- --out cine --res 1080x675 --subject-stages 1-12`
First run it with `--preview --stills 150,390,480,700,980` and LOOK at the stills: the build replay, the eye macro, the city detail, the orbit, the wide crane with the Moon. If the eye/city shots miss, fix your FOCUS_* empties (not the rig) and rerun. Then run the full render (no --preview, no --stills) in the background and wait until `cine/cine.mp4` exists. Do not count this render in the time in stats.md.

### Rules
- Verify by rendering and LOOKING at your renders against the references; fix anatomy, proportions, the world and the waterfalls before finishing. At least 2 review passes.
- If something fails in Blender, fix it and rerun; do not stop on the first error.
- Keep memory in check: instance repeated elements (scales, trees, buildings, droplets, stars) instead of copying meshes.
