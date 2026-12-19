# Маяк Александрії: фінальний промпт для запуску (Fable 5.2, потім той самий для GPT-6.3 Astra)

Як запускати:
1. Папки `~/zoyberg-work/pharos-fable/` і `~/zoyberg-work/pharos-astra/`. В обох: `ref_section.jpg` (Шенуда 2013) і `ref_scene.jpg` (Cinematic, Gemini). Картинку Gemini в пості НЕ показувати.
2. Claude Code, модель Fable 5.2, у папці `pharos-fable`. Засічи старт. Встав промпт нижче без змін.
3. Наприкінці: `/cost` + загальний час + `stats.md` → скинь у тред.
4. Те саме для GPT-6.3 Astra в Codex у папці `pharos-astra`: той самий промпт, час і % квоти.

---

## PROMPT (English, paste as is)

You are building a 3D reconstruction of the Lighthouse of Alexandria (the Pharos) entirely with Python code for Blender 5.3, run headless (`blender -b -P build.py`). No downloaded assets, no image-to-3D, no external models. Everything is procedural geometry, procedural materials and code. Hardware: MacBook M1 Pro, 16 GB RAM, keep it renderable on that.

### References
Two images are in this folder. Study them before writing code.
- `ref_section.jpg`: the HERO. A clean 3D reconstruction seen from the sea: long low fortified enclosure on a dark rocky island, tall tapered square tier with deep vertical recessed channels and rows of small windows, tall slender tapered octagonal tier, round open lantern with a mirror, green-bronze conical roof and a statue on top. Match its silhouette, proportions and facade rhythm.
- `ref_scene.jpg`: the MOOD only. Golden hour, sun low on the left, god-rays, glowing beacon, ancient ships in the harbour, the city on the shore behind. Use it for light, atmosphere and setting, not for the tower's shape.

### The building (scale 1 unit = 1 m; historical estimates)
- Total height about 103 m above the platform, plus statue.
- Platform: a long rectangular fortified enclosure on the island (~120 m x 60 m, ~12 m high walls, much wider than the tower), with square corner towers, a crenellated top, a gate, and a ramp leading up to the tower entrance.
- Tier 1 (square): ~30 m per side at the base, ~56 m tall, slight inward taper (battered walls). Each face is divided by 5–6 deep vertical recessed channels running almost full height (like ref_section), with small rectangular windows stacked inside the channels; a framing border around each face. An entrance high on one face reached by the ramp. Cornice at the top with crenellations / parapet, and a Triton statue at each of the four corners.
- Tier 2 (octagonal): ~27.5 m tall, slender and noticeably tapered, set back from the edge of tier 1, vertical recessed panels with windows on each face, cornice and parapet at the top.
- Tier 3 (cylindrical): ~7.3 m tall drum with a ring of columns forming an open lantern, the fire/beacon and a round bronze mirror inside, and a green-bronze conical roof.
- Statue on top (Zeus Soter or Poseidon, simple stylised standing figure with raised arm), ~5 m.
- Interior hint: a central core with a spiral ramp visible through a cutaway is NOT required, but the walls must have thickness.

### Setting
- Rocky island tip with the lighthouse platform, waves breaking on rocks.
- The Heptastadion causeway leading back toward a simplified city edge (low white Hellenistic buildings, a few temples).
- Harbour water with 6–10 simple ancient ships (hull + single mast + square sail).
- 40–80 tiny white figures on the platform and ramp for scale.

### Materials and look
- Stone: pale limestone / white marble, light warm tone, per-block colour variation, visible block coursing (horizontal joints, staggered vertical joints, slightly irregular), dirtier and darker toward the base and near the waterline.
- Bronze statues with green patina.
- The beacon fire: emissive orange/yellow flame volume plus a polished bronze mirror behind it.
- Water: stylised, deep blue-green with foam near rocks.
- Light: golden hour, low sun from the left, long soft shadows, warm sky gradient. EEVEE. Then a second render at dusk with the beacon lit.

### Build order (IMPORTANT: the video replays this order)
Build in clean named stages, each its own collection, so the assembly can be replayed:
1. `01_seabed_island`: seabed, rocks, island
2. `02_platform`: podium, enclosure walls, corner towers, ramp
3. `03_tier1_core`: square tier walls, rising course by course
4. `04_tier1_details`: windows, cornice, parapet, corner Tritons
5. `05_tier2`: octagonal tier with windows and cornice
6. `06_tier3_lantern`: drum, columns, roof
7. `07_fire_mirror`: beacon fire and mirror
8. `08_statue`: top statue
9. `09_causeway_city`: Heptastadion and city edge
10. `10_harbour`: water, ships, figures
11. `11_materials_light`
Each object gets a custom property `stage` (int) and `order` (int) so a replay script can reveal pieces in the original order. Within stages 03–05 build walls in horizontal courses from bottom to top so the replay shows the tower rising.

### Outputs
- `build.py` (the full script), `pharos.blend`.
- Renders 1080x1350 (vertical), EEVEE: `hero_golden.png` (low 3/4 view from the sea, the tower dominant), `hero_dusk.png` (same angle, beacon lit), `aerial.png` (high view showing island, causeway and harbour), `stages_grid.png` (2x3 grid of 6 build stages).
- `turntable.mp4`: 10 s, 360° orbit, 1080x1350, 30 fps.
- `stats.md`: total lines of code, object count, polygon count, number of stone blocks, number of windows, build time per stage, total wall-clock time.

### Rules
- Verify by rendering and LOOKING at your own renders against both references; fix what does not match (silhouette, tier proportions, taper) before finishing. At least 2 review passes.
- If something fails in Blender, fix it and rerun; do not stop on the first error.
- Keep memory in check: instance repeated elements (blocks, windows, columns, figures, ships) instead of copying meshes.
