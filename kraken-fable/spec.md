# Kraken — written spec (study of the 6 references)

Units: Blender units. Creature height H = 2.00 (floor z = 0, mantle top z = 2.0). Front = -Y, right = +X, up = +Z.
Concept sheet scale: figure is 705 px tall -> 352 px per unit.

## 1. What the references show

### Image 1 — concept sheet (SHAPE)
- Front: tall egg-shaped mantle, slightly pointed crest, faint central seam. Mantle 230 px wide (0.65) and 235 px tall (0.67).
  Eyes sit at the widest low part of the head, 140 px apart (0.40), each ~45 px (0.13) wide, amber iris, dark horizontal slit,
  heavy brow ridge slanting down toward the centre (angry look). Below the eyes the face narrows to ~170 px (0.48), then arms fan out.
- Upper side pair: leaves the crown almost horizontally at z~1.0, tip curls UP into a 1.5-turn spiral, centre at x=+-0.61, z=1.13, diameter 0.25.
- Mid pair: goes out and down, J-hook curl at mid height (z 0.45-0.74), suckers turned to the viewer.
- Front pair: hangs down the front, sweeps forward on the floor, tips curl up at x=+-0.20 showing both sucker rows.
- Back pair: down and out to the floor, curls outward at x=+-0.65.
- Side view: mantle is longer than wide (0.74 deep), tilted back ~18 deg, overhangs the arms at the back. Eye at 73% height.
- Back view: mantle seam, purple-blue blotches, arms fan with floor curls.
- All curls bend toward the dorsal side, so suckers sit on the OUTSIDE of every spiral.
- Skin: mosaic of round glossy beads, ~31 across the mantle (spacing 0.021), smaller on arms (down to 0.011).
  Orange-gold dominant on top, blotches and dotted chains of electric blue / cobalt / turquoise / magenta, deep violet on underside and tips.
- Suckers: two staggered rows filling the whole underside width, cream-pink rim, orange centre, dark hole. Big at base, tiny at tip.

### Image 2 — shot 1 "darkness"
High 3/4 view, near-black teal water, god rays from top centre, specks everywhere. Body mostly dark, read by glow:
orange sucker cups, orange vein light between beads, cyan/blue sparkle on rims. Tentacles framed in a loose spiral around the mantle.

### Image 3 — shot 2 "eye macro" (MASTER for the mutation glow)
Eye fills ~55% of frame width, right of centre. Iris = fiery orange fibres radiating from a white-hot core, horizontal slit pupil, glassy cornea with catchlight.
3 concentric smooth lid folds, iridescent blue/magenta. Beads read as wet glass cabochons, each with its own highlight.
Glow = reticulated veins (magenta -> orange) UNDER the beads and in the gaps, strongest on the right. Shallow DOF, teal bokeh specks.

### Image 4 — shot 3 "tentacle close-up"
One arm diagonal bottom-left -> top-right, underside to camera. Suckers are short trumpets: translucent magenta wall, flared rim,
orange radial-fibre cup lit from inside, dark centre hole. Beads cobalt/purple/orange with hard wet highlights. Blurred arms and curl behind, teal rays.

### Image 5 — shot 4 "hero"
Low angle from the seabed. Mantle top at ~12% from frame top, arms spread to both frame edges, curls up left and right.
Shipwreck (3 masts, rigging) in teal fog upper right. God rays top centre. Dark rock foreground, warm glow pool on the sand under the creature.

### Image 6 — shot 5 "lunge"
Wide lens, very close. Mantle upper centre, both eyes glaring. Two arms thrust past the lens left and right, suckers huge and soft.
Sand cloud at the bottom, bubbles, brighter teal water, rays from top.

## 2. Numbers the model is built to

| Part | Value |
|---|---|
| Crown centre | (0, 0, 1.10) |
| Head ellipsoid | centre (0, -0.01, 1.36), radii (0.24, 0.215, 0.24) |
| Mantle | egg, centre (0, 0.11, 1.68), radii (0.325, 0.36, 0.40), tilted back 18 deg, top pinched 28% |
| Eyes | centres (+-0.20, -0.17, 1.45), look azimuth +-50 deg from front, +4 deg up; eyeball R 0.074, turret R 0.100 |
| Eye opening | lune, +30 / -34 deg vertical, +-62 deg horizontal, rolled 12 deg (inner corner low) |
| Tentacles | exactly 8, azimuths +-20 (A front), +-58 (B mid), +-96 (C upper curl), +-140 (D back) |
| Tentacle radius | 0.095 at base -> 0.013 at tip, exponent 1.2; cross-section 1.12 wide, 0.90 top, 0.62 flat underside |
| Tip spirals | log spiral, R0 0.105-0.120, 1.3-1.5 turns, radius shrinks to 22% |
| Web | membrane between every pair of neighbouring bases, reach 0.42 along the arm, scalloped edge |
| Suckers | 2 staggered rows, radius 0.47 x local half-width, ~85 per arm (target >= 600 total), tilt 20 deg outward +-6 deg jitter |
| Beads | spacing 0.021 on mantle, 0.26 x local radius on arms (clamped 0.011-0.021), dome height 0.26 x spacing |
| Skin mesh | voxel 0.006 -> subdivided once -> ~0.003 vertex spacing |

Palette (sRGB): gold #F28C1A, orange #ED6110, deep orange #CC400A, amber #FAAD2E,
electric blue #0D4DF2, cobalt #0F2499, turquoise #0DBFCC, magenta #CC148C, violet #591AA6, deep violet #290A52, purple #611A8C.
Sucker rim #F2C4B8, cup glow #FF8A1A -> #FFB040. Iris #FF8C14, fibres #FFD060. Water #02161A, rays #3FD0C8.

Glow: heartbeat period 1.2 s (28.8 frames), wave phase runs mantle top (0.0) -> crown (0.3) -> tentacle tips (1.0).
Glow colours orange / turquoise / violet / hot pink mixed by slow-moving noise; brighter where the body is thin and on silhouette rims.

## 3. Shots (24 fps, 1080x1350, 360 frames in the edit)

Scene frame ranges have gaps of 40 frames between shots so motion blur and animation never bleed across a cut.

| # | Edit frames | Scene frames | Ref | Engine | Camera |
|---|---|---|---|---|---|
| 1 | 1-60 (0-2.5 s) | 1-60 | image 2 | EEVEE raytracing + volumetrics, 16 samples | high 3/4, 48 mm, slow push-in, glow ignites from mantle to tips |
| 2 | 61-120 (2.5-5 s) | 101-160 | image 3 | Cycles Metal 12 spp + OIDN | eye macro, lids open, pupil narrows, rack focus |
| 3 | 121-192 (5-8 s) | 201-272 | image 4 | Cycles Metal 12 spp + OIDN | arm uncurls toward lens, underside up |
| 4 | 193-264 (8-11 s) | 301-372 | image 5 | EEVEE raytracing + volumetrics, 16 samples | low hero, 38 mm, kraken rises, wreck behind |
| 5 | 265-360 (11-15 s) | 401-496 | image 6 | EEVEE raytracing + volumetrics, 16 samples | 20 mm lunge, impact at scene frame 490 (edit frame 354), black after it |

Post on every frame (Blender compositor): bloom, vignette, chromatic aberration, film grain. Shot 2 uses lower bloom and a black-keep mask so the pupil stays pure black.

## 4. As built (final numbers)

| Item | Value |
|---|---|
| Tentacles | 8 |
| Suckers (real geometry) | 820 |
| Polygons, render model | 1,329,884 (skin 1,071,616 + suckers 223,108 + mucus 7,136 + eyes, corneas, lids 28,024) |
| Skin base cage | 267,904 quads, subdivided once with real displacement beads |
| Bones | 202 (8 arms x 24 + root, body, mantle, mantle tip, 2 eyes, 4 lids) |
| Materials | skin (SSS + coat + thin-film + emission veins), suckers, eyes, cornea, lids, mucus: all procedural nodes |
| Glow | heartbeat 1.2 s, driven by CTRL custom properties (glow, ignite, pupil, eyeglow) |

Changes after the approval stop (shape untouched): wide shots 1, 4, 5 have the environment light 1.5 stops down and glow lights x2.2;
pure black pupil in shot 2; underside and web glow reduced by 78%; shot 5 has six sand bursts with 2.3x larger grains; eyelids use the skin palette with no pink.
