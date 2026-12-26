# Step 4 to STOP 2: fridge, light, motion

The paw passed STOP 1. This file adds to `2026-12-26-fridge-prompt.md`. Where they differ, this file wins.

Goal: a stranger scrolling on a phone believes a camera was left in a fridge, and laughs. The paw and the ham get most of the effort.

## Changed by me
`setup.py` has a new camera: closer, lower, 32 mm. The paw is about a third larger in the frame. Timing and paw path are the same. Render frames 100, 126 and 170 again first and check that the paw still holds up at this size.

## 1. Finish the paw
- Claws at 170: half the visible length, thin, translucent grey-ivory, no pink. They come out from between the toe hairs. The tips are inside the ham.
- 126: soften the hard step across the knuckles, so it is not a boxing glove.
- Second wrong pat, 140 to 145: a clear gap between every toe and the ham. Move or reshape the ham, not the paw path. Add paw against ham to the overlap check, every frame up to 163.
- Look at the pink-grey pads in a frame where the paw is lifted. Fix them if they look like plastic.

## 2. The ham
- One real slice, 1.5 to 2 mm thick, loosely folded over itself to the height the paw needs. Uneven edge, a thin pale fat rim, muscle grain, small holes, a moist sheen, light passing through the thin parts.
- At 164 to 170 the claws pull it into small tents. Then the hooked edge leads, the fold opens, the rest follows late, drags over the plate rim and sags over the shelf edge. It never moves as one stiff piece.
- It leaves a wet smear and two crumbs on the plate. The plate turns by about 2 degrees with the tug, if the overlap check allows it.

## 3. The fridge
- Used, not dirty: fine scratches and one dried milk ring on the glass shelf, a greenish glass edge, crumbs near the plate, condensation drops of mixed size on the jar with two that have run down, a little frost in the back corner, faint fingerprints near the seal, slightly yellowed plastic.
- Jar: thick glass, cloudy brine, whole pickles, a few dill stems and seeds, a metal lid with a small dent. Egg box: pressed pulp with fibres. Milk carton: soft folded card edges, blank. Door bottles: different shapes and fill levels, liquid inside, no labels.
- Real sizes, wall thickness, bevels of 0.5 to 2 mm, a contact shadow under everything. Nothing perfectly straight, parallel or evenly spaced.

## 4. Light and camera
- The fridge lamp is the only strong light. The white walls bounce it. Bright near the lamp, falling to darkness in the kitchen. The ham and the paw are the brightest things you look at, never blown out.
- When the lamp clicks on, the camera is overexposed for about 6 frames, then settles, like a real small sensor. This happens once.
- Focus on the ham. The kitchen is soft, 3:07 still readable. Light grain, slight vignette, slight barrel distortion. No bloom, no text on screen.
- Kitchen: a counter edge, a chair back and a window shape, barely visible in blue. No empty black void.

## 5. The cat and the motion
- Eyes at about frame 56: two green-gold reflections with a dark slit, not lamps. They look at the ham, then at the paw during each miss. One blink between the misses. A hint of ears and whiskers at the edge of the light, no readable face.
- Paw: weight on landing, a quick lift, a short pause after each miss as if it is thinking. Toes and fur move a little late. No constant speed anywhere.
- Door: bottles tremble for about 8 frames when it stops at 46 and when it shuts at 252.
- Frames 1 and 276 match: dark, no jump in the loop.

## 6. Check before you show me
- Rerun the overlap check for every frame.
- One new subagent as a critic, at most 3 rounds. It sees only frames 40, 100, 126, 170, 190 at full size and the same five at 400 px wide, because people watch on a phone. It answers: what gives it away as 3D, in order. Fix the top five each round. Log in `rounds.md`.
- Preview as in the main prompt, every 3rd frame from 1 to 276. Look at each frame yourself for jumps, sliding, stiff ham and fur through the shelf.
- Measure the time of three full frames, 40, 126 and 170. Limit: 60 s on average. If it is slower, cut cost where nobody looks, never on the paw or the ham.

Then **STOP 2**: full-size stills of 40, 126, 170 and 190, the preview, the seconds per frame, and the three weakest things in plain words. Do not render the film until I write "render".

After "render": the limit is 60 s per frame, the rest is as in the main prompt.
