# 3:07 am, inside the fridge: one 11.5-second shot in Blender

Build one film in Blender 5.3, by Python only, in this folder. No downloads, no AI images. What is judged: could someone take this for a real hidden camera, and is the paw a real cat's paw.

## The story
A tiny camera stands at the back of a fridge shelf. The door cracks open, the lamp clicks on. Nobody there: a dark kitchen, a clock at 3:07. Then two eyes shine in the dark and a grey tabby paw comes over the shelf edge. It waits. It pats beside the jar, twice, wrong. It finds the ham, hooks it with its claws and drags it out. The door falls shut. The last frame matches the first, so the film loops.

## Fixed
- `setup.py` holds camera, frames, render settings and all timing: `door(f)`, `lamp(f)`, `paw(f)`, `ham(f)`. Read it first, call `setup.apply()` last in every scene script, render with `setup.render()`, never edit it. Any other camera is for tests only.
- Run steps with `/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python-exit-code 1 -P step.py`. One Blender at a time: this Mac has 16 GB.
- Metres. Shelf top is Z 0, +Y points out into the kitchen.

## Layout
- Fridge inside: X −0.27 to 0.27, Y 0 to 0.50, Z −0.30 to 0.32. Glass shelf with a plastic front edge, Y 0 to 0.46. White ribbed liner, a lamp under the ceiling at Y 0.2.
- Door 0.58 wide, 0.045 thick, hinged at `setup.HINGE` on the right, with a rubber seal and door shelves holding a few bottles.
- Plate X −0.13 to 0.02, Y 0.19 to 0.34. On it one folded slice of ham about 9 cm across, centre (−0.055, 0.265).
- Jar of pickles X 0.03 to 0.10, Y 0.31 to 0.38, 12 cm tall. Egg box X −0.25 to −0.17, Y 0.12 to 0.26. Milk carton X 0.15 to 0.24, Y 0.28 to 0.37. No brands, no readable labels.
- Kitchen: floor at Z −0.5, back wall at Y 3. A green oven clock reading 3:07 centred at (−1.17, 2.9, 0.48), 0.30 × 0.12, digits readable but slightly out of focus. Weak blue window light from the left, nothing else.

## The paw is the film
- Grey tabby foreleg, about 3.5 cm wide at the wrist, paw 4 to 4.5 cm wide. Four toes and a pink-grey pad, short fur of 5 to 10 mm as real hair curves, denser and shorter on the toes, faint stripes on the leg.
- Pad centre follows `setup.paw(f)`. The leg comes from an elbow near (−0.27, 0.68, 0.10) and stays above the shelf edge. Skeleton with shoulder, elbow, wrist and one joint per toe. The wrist leads and the toes follow 2 to 3 frames later. Toes spread on landing.
- While waiting (frames 92 to 108) it is never frozen: a small shift of weight, one toe twitch.
- Claws are hidden until frame 164, slide out, and hook the ham by 170. The ham bends and stretches from the hooked edge, slides over the plate rim, sags over the shelf edge. It follows `setup.ham(f)`, it is not a stiff card.
- Behind it in the dark: only the outline of a head and ears, and two eyes reflecting the lamp from about frame 56, looking at the ham. One blink. Keep the face too dark to read.

## What makes it real
- The lamp and the window are the only lights. The lamp is slightly warm, close and hard, and falls off quickly into the kitchen.
- Cold details: condensation on the jar, frost in the corner, a dried milk ring, crumbs, scratches on the glass, fingerprints on the seal. Bevel every hard edge.
- Camera: small sensor, wide lens, focus on the ham, light grain, slight vignette. No bloom, no CCTV text on screen.

**Must not appear:** plastic fur, a paw like a glove or a sausage, sliding without weight, fur going through the shelf, floating objects, even flat light, garbled digits, a human hand.

## Order of work
1. **Grey boxes.** All parts as blocks, frames 20, 100, 126, 170, 190 at 50 %. Check by code that nothing overlaps and that the paw never enters the shelf or the jar. Fix first.
2. **Paw alone.** Build it on a plain background, render it from the film camera at frames 100, 126 and 170, plus one close-up. Critic round (step 5) on these images first, at most 3 rounds.
3. **STOP 1.** Show me the four paw images and the two weakest things. Continue only when I write "paw ok".
4. **Fridge, light, materials, kitchen,** then the full motion.
5. **Fresh critic.** Do not grade your own work. Start one new subagent that sees only the images and the lists above. It returns at most 5 problems, each with a measurable fix. At most 3 rounds. Log every round in `rounds.md`.
6. **Motion check.** Render every 3rd frame from 60 to 216 at 25 %, join them into `out/preview.mp4` at 8 fps and look at the frames yourself: weight, no jumps, no fur through the shelf.
7. **STOP 2.** Show me full-quality stills of frames 40, 126 and 170, the preview, and the measured seconds per frame. Do not render the film until I write "render".

## After "render"
- Frames 1 to 276 into `out/frames`. If a frame takes over 50 s, reduce cost without a visible change and tell me what you changed.
- Proof pass with the same camera, frames 120 to 170: plain grey, no fur, into `out/clay`.
- Join as `out/film.mp4`: 24 fps, H.264, yuv420p, crf 14, no audio. Check frame count, 1080×1350, and look at every 24th frame before you say it is done.
