# Critic rounds

Every round: one new subagent that sees only the images and the lists from the prompt. At most 5 problems, each with a measurable fix.

## Step 1, grey boxes (checked by code, not by a critic)
- First check: the wrong pats at 126 and 142 land on the plate rim, toes went 6 mm through the shelf, the door closed on the ham and on the paw, the pot hit a door bottle.
- Fixed: plate is 3.6 mm high, toes yield to what they touch, ham hangs from the claws after the shelf edge, head moved left so it does not cover the clock.
- Result: 0 overlaps at every half frame from 1 to 276. Smallest gap from paw to jar: 18.1 mm. The pads are pressed flat by up to 6.6 mm (frame 126, on the plate rim).

## Paw, round 1. Verdict: nearly
1. Claws are straight salmon needles that lie on the ham. Fix: curve 80 to 90° on a 6.5 mm radius, 3 mm deep and 1.3 mm wide at the root, ivory, tip 2 to 3 mm in the ham.
2. Frame 126 hovers: gaps under the outer toes. Fix: every toe within 0.5 mm of what is under it, pads flattened about 1 mm. (The critic also asked to move the paw off the plate rim. Not possible: setup.py fixes the paw, the prompt fixes the plate.)
3. Toes do not spread, mitten look. Fix: outer toes 15 to 20° out, about 4 mm between tips, grooves 10 to 12 mm long.
4. Foot and leg look like two materials, bars too regular. Fix: colour change over 25 mm or more, two faint bars at the wrist, spacing ±30 %, one bar in three broken.
5. The leg ends like a stump with a faint ring. Fix: brightness falls over 60 mm or more, no ring.

Done after round 1:
- Claws: 6.5 mm radius, 108° of curve, 3.2 mm deep and 1.4 mm wide at the root, ivory with a pink root. Tips 5 to 6 mm under the untouched ham surface at 170. The ham stand-in is now 8 mm thick, because the paw height fixed in setup.py left it 2.7 mm too low.
- Contact: each toe looks for its own ground while the paw stands. Measured on the final mesh at 100 and 126: skin 0.4 mm from the surface under every toe, pads pressed 1.8 mm.
- Toes fan out 15 and 16° at the outside, 7° in the middle. The grooves are deeper, hair between the toes is half as long.
- Bars: eleven hand-placed ones, spacing 16 to 26 mm, five of them broken, two faint ones at the wrist. The coat gets paler over 85 mm.
- The upper arm fades to black over 135 mm, ring gone.

## Paw, round 2. Verdict: nearly
1. Claws still look like toothpicks from the film camera. Fix: 90° on 5 to 6 mm, taper 2.5 mm to under 0.3 mm, exit 5 to 6 mm above the pad, tip 2 mm in the ham.
2. Toes end in flat stumps (my pressed pads from round 1). Fix: front of the toe slopes 45 to 50°, tip radius 5 to 6 mm, contact no wider than 6 mm, fur ends 1 to 2 mm above the glass.
3. Frame 126 looks like a fist. Fix: toes 12 to 15° apart, 4 to 5 mm gaps, outer toes 8 mm behind the middle pair, half the knuckle step.
4. Bars look like rings. Fix: width 4 to 9 mm, spacing 8 to 18 mm, tilt ±10°, 40 % broken or forked, no pale edge.
5. Moth-eaten patches on the leg. Fix: hair at 20 to 25° to the skin, within ±10° of the flow, 50 % more hair there.
Asked to check: height of the two right toes at 126. Measured on the mesh: 0.4 mm, they stand.

Done after round 2:
- Claws: 5.8 mm radius, 117° of curve, 3.4 mm deep at the root, tapering to a point, tilted 11 to 21° so the hook shows from the front. Tips 3 to 4 mm in the ham.
- Toes: front slopes down and narrows to a 5.2 to 5.7 mm tip, pads pressed 1 mm instead of 1.8. A first try with 4.6 to 4.9 mm tips looked like fingers, so I went back half way and made the toes 2 mm shorter.
- The knuckle bends over 15 mm of skin instead of 9.
- Bars: fourteen, 4 to 10 mm wide, tilted, nine of them broken, soft edges.
- Leg hair lies at 25 to 29° instead of 34 to 40°, up to 40 % more strands, calmer flow, skin the same grey as the hair roots.

## Paw, round 3 (last one allowed). Verdict: nearly
1. Claws are peach round thorns that leave the toe too low. Fix: 7 mm radius, 4 mm high and 2 mm wide at the root, exit 3 mm higher, ivory #E3D9C6, pink only in the first 40 %.
2. Bars look like creases in a stocking. Fix: one colour per hair, ragged edge of 3 to 5 mm, width 5 to 8 mm, one in three broken at the front.
3. Leg coat looks like felt, then fluffy at the wrist. Fix: 8 to 10 mm on the leg, 4 to 5 mm on the toes, blend over 30 mm, uneven 2 to 3 mm fringe.
4. One outer toe is hidden, only the middle gap opens. Fix: at least 6 mm of the outer toe visible at 100, outer toes 20 to 25° out at 126.
5. Dark round smudges on the toe tips look like nails. Fix: within 10 % of the fur around them.

Done after round 3 (these last changes were not seen by a critic, three rounds is the limit):
- Claws: ivory, pink only in the first third, 4 mm high and 2 mm wide at the root, 5.9 mm radius (7 mm looked long and straight), exit 1.6 mm higher, tips 1.6 to 2.5 mm in the ham.
- Bars: every hair is either bar or ground colour, edges ragged by 6 mm, about one in three broken at the front.
- Leg: one long hair in four stands 9 to 10° higher, for a looser outline. Colour change over 13 cm.
- Outer toes 1 mm further out and fanned 19 to 20°, the paw turned towards the camera at 100 and 126: all four toes show.
- Toe tips: smaller claw slit, short hairs keep the colour of the coat.

## STOP 1: "paw ok", with five fixes to make on the way
Claws half as long, thinner, no pink, half covered by fur, ham stretches round the tips. No toe touches the ham at 140 to 145, paw against ham joins the overlap check. Softer knuckles at 126. Check the pad while the paw is lifted. Under 50 s per frame.

## Before step 4
`setup.py` changed at 16:28 (not by me): camera (0.040, 0.050, 0.105), aim (-0.048, 0.40, 0.050), 32 mm. Timing and paw path are the same. The paw images from STOP 1 were made with the old camera, everything from here on uses the new one.

## Step 4: fridge, light, kitchen, full motion
- Claws: 10 mm long on a 5 mm curve instead of 12.4 on 5.9, a third thinner, grey ivory, half in the toe fur.
- Ham: a cloth simulation (`ham.py`) of one folded slice, 1.7 mm thick. The claws pull it into folds, it bunches up, slides over the rim, sags over the shelf edge.
- Second wrong pat: the straight fold of the slice now faces the paw. Gap between skin and ham 4.4 to 5.9 mm at frames 140 to 145. Smallest gap before the hook 1.8 mm, frame 124, in the air.
- Knuckles at 126: the bend is spread over 22 mm of skin.
- Pads: seen from below at 122, 134 and 150. Three-lobed main pad and four toe pads, pink-grey, dull. In the film camera they are seen for a moment only.
- Speed: motion blur of 547 000 moving hairs made tracing 10 times slower. The fur now rides on one moving object, same hairs. 42 samples instead of 128, GPU denoiser: no visible change next to 64 samples.
- The overlap check (`check.py`) uses the real deformed meshes. It first found toe skin cutting the corner of the plate rim in 5 frames; an invisible slope at the rim fixed that.

## Full scene, critic round 1 (frames 40, 100, 126, 170, 190)
Verdict: hidden camera NO, real paw NEARLY. Claw length, thinness and colour pass, clock passes, jar and crumbs pass.
1. The cat behind looks like a smooth statue: visible neck and chest, shoulder level with the face, eyes like LEDs.
2. Frame 170: the ham's outline does not move, only its surface ripples; claws fan out like stitches, no dents.
3. Flat light, almost no contact shadow under the toes, the empty plate is an even white disc without rim or wet mark.
4. Toes split 2 + 2, pale toes, cuff line at the wrist, leg of constant width.
5. Glass: cloudy blotches, milk ring drawn as double strokes.
Fixed after round 1: lamp smaller (7 mm) and moved to X 0.15, still at Y 0.2 (shadows fall sideways); liner darker, so less fill. Middle toes tight together, pale toes and cuff removed, leg tapers. Top layer of the ham is dragged 10 mm to the claws, dents at the tips. Neck and chest black, head outline broken by fur, head higher than the shoulder, softer rounder eyes. Plate has a glaze line and a wet mark. Milk ring one broken line. The "cloudy glass" was the kitchen floor seen through the shelf: now tiles.

## Full scene, critic round 2
Verdict: hidden camera NO at full size ("might pass as a thumbnail"), real paw NEARLY, best at 170, worst at 126.
1. 126: toes are long pegs with gaps back to the knuckles, paw 1.75 times as wide as the wrist, toes paler than the back.
2. The leg ends in a rounded dome in the dark: a grey leg and a black cat. Wants a fall-off over 120 px and a chest at 10 to 15 % brightness.
3. Glass: blotches, blurry strokes, hard green and blue slabs below.
4. Claws too straight, too equal, too pale. Ham does not react at the two outer claws.
5. Jar and bottles look like props: smooth pickles, gap between brine and glass, saturated clean bottles, red speckle.
Fixed after round 2: skin between the toes, so only their front third stands free; wrist 2 mm wider, less spread at 126, no pale toes, some hairs stand off the outline. Upper leg fades over 18 cm into a dim grey chest instead of black. Dirt map had a 10 % milk film that made the blotches: removed. Lower boxes neutral and darker. Claws horn-coloured, different lengths and angles, deeper in the ham, the ham rises to a tent at each of the four. Pickles uneven, brine up to the glass, dill. Bottles with liquid levels and worn labels. Red speckle was the film grain on a saturated colour: grain now follows brightness.

## Full scene, critic round 3 (last)
Verdict: hidden camera NEARLY, real paw NEARLY. 40 and 170 best, 126 weakest.
1. Grooves between the toes still too long, outer toes should sit further back, light step at the knuckles in 126.
2. Leg ends in the dark without a shoulder; the head stays put while the paw comes twice as close: the cat must lean in.
3. Lamp should be harder and brighter, shadows darker.
4. Ham at 170 puckers but its front outline hardly moves, folds too even; at 190 a frilly scrunchie; no drag streak on the plate.
5. Frost looks like blue-green beads, not a crust.
Fixed after round 3 (not seen by any critic): more skin between the toes, outer toes 2.5 mm further back. The cat leans in: the head comes 15 cm closer from 112 to 170 and goes back with the ham; dim grey shoulder and chest. Lamp 27 % stronger, darker liner, higher contrast. Ham: front edge dragged 14 mm, tension folds of different length, stiffer cloth with larger folds, streaks on the plate. Frost is one crust with grains at the edge. No light through the seal when the door is shut.

## My own look at the final stills and the preview
Found: the drag streaks on the plate were already there at frame 40, before the ham moved. Now a streak exists only where the middle of the ham has already been. Shape and motion unchanged, so the overlap check (276 frames, no overlaps) still counts.

## After STOP 2: three extras, three fixes (user's list)
1. Lamp click: exposure starts 7.5 times too bright at 8, falls to normal by 15, a touch dark at 17, settled at 22. Done in the camera, the lamp itself is unchanged.
2. Bottles rock on the edge of their feet, up to 2 degrees (11 px), 46 to 54 and 252 to 260. The lamp is off from 250 (setup.py), so the second one happens in the dark.
3. Eyes: upright slits, they leave the ham at 110, follow the paw through both misses, return by 157. The blink moved from 95-104 to 130-139, so there is still only one.
4. Head, neck and chest have the leg's banded grey hair with tabby lines. The lamp cover used to shade the head: the lamp now reaches the cat past the cover (same lamp, same strength). New chest between neck and shoulder. Paw, its motion and the ham untouched.
5. Frost: soft film on the liner, about a third of the old area.
6. Small rings gone, large milk ring kept. 52 crumbs instead of 104, in uneven groups.
Tested on 10, 40, 126, 134, 170, 250 at full size: all six points hold, no overlaps in 276 frames. 24 to 65 s per frame, about 48 s on average. Before the last test: fewer and slightly thicker hairs on head and chest (83 s down to 65 s at 170), and the neck no longer shows as a collar on the chest. Film started.

## The film
276 frames in 3.5 h, 46 s on average, slowest 72 s (177). Clay pass 120 to 170 done. First and last frame are the same picture.
Found while checking: in about 14 single frames a white sparkle popped up in one eye and was gone a frame later. The eye was so glossy that the lamp's reflection was smaller than a pixel. Now roughness .26 instead of .06: a small soft reflection in both eyes in every frame. Only the patch around the eyes was rendered again (55 to 222, eyes.sh) and laid in; outside it nothing changes. First version: out/film_eyes1.mp4, out/frames_eyes1.

## The cat, rebuilt (2026-12-26-fridge-cat-prompt.md), up to STOP A
Eye repair stopped, first film kept in out/v1. The chain runs torso, shoulder, elbow, wrist, paw. Head, neck, chest, shoulders, both front legs, belly and hind part are one skin on one skeleton (body.py). Paw path, ham path and ham simulation unchanged (simulation file identical byte for byte).
Found and fixed while looking at the grey frames:
1. Folded elbow dented the chest; wrists looked like knobs; face like a fox. New proportions, legs outside the chest.
2. A seam at the armpit: the grey skin is lifted by the depth of the coat, and the two walls of the fold crossed. The lift is now smoothed along the skin.
3. Upper legs melted into the chest like a cape, narrow waist below. Sharper armpits, wider belly.
4. Overlap check: below the shelf the hind part stood 2 to 9 cm inside the open door. The cat now comes up 8 cm closer to the fridge, hips to the left of the door's corner, tail to the free side.
Below the shelf, out of the camera's sight, the hind feet still go through the floor while the cat rises and sinks (the hind legs do not fold). Not visible in the film.
Numbers, every frame (cat_numbers.py): shoulder 0.50 cm per frame at most while leaning (limit 0.8) and 0.12 from 125 to 172 (limit 0.25), chest path 124 to 172 0.71 cm (limit 1.5), holding paw 0.00 mm from 70 to 210 (limit 0.5), elbow 26 to 153 degrees, never backwards, 12 degrees per frame at most, head turn 15 degrees at most.
Overlaps on the real skin, every frame the cat is there, 58 to 222 (cat_check.py): none. Smallest gaps: leg to leg 32.6 mm, holding paw to ham 64 mm, reaching paw to ham before the hook 2.8 mm, cat to jar 24 mm, ham to trunk 11.5 mm. Bare skin, without fur; the kitchen floor is not part of this check.
Clip: out/cat_motion.mp4, 181 frames, 50 to 230, 540 px wide, 24 fps. Waiting for "motion ok".

## The low cat (prompt of 26 December, night)
- Kept first: `out/v2` holds the earlier clip, its frames, all code and the skin. The ham uses the simulation of the first film (`out/cache/hamfilm.pc2`), byte for byte the same.
- New files: `headshape.py` (head, ears, lids, nose), `leg.py` (from `paw.py`, new paw and leg), `lowcat.py` (puts the cat together), `coat.py` (fur of head and chest), `film_low.py`, `shot.py` and `shape.sh` (head and paw alone, with sizes). `motion.py` has the new staging.
- Sizes without fur: head 9.5 wide by 8.9 high, eye openings 2.2, one eye width between them, ears 5.1 by 4.6, nose 1.1, paw 3.1, leg at the wrist 2.4 to 2.6.
- Shoulder at 170: X -.137, Y .551, Z -.025 (asked: -.14, .55, -.04; raised 1.5 cm so that the elbow stays lower and the leg looks less folded). Bare leg to trim: 0.8 cm at rest, 1.2 to 1.9 cm while it reaches in.
- The claws end in the same places as the claws of the first film while they hold the ham, so the folds of the ham still fit.
- Fresh eyes on 24 grey frames, round 1: "a cat, about 97 % sure", hesitation only where nothing but ear tips shows. Named: reaching leg like two pipes with a sharp hinge, bulging eyes, thick whiskers. Changed: elbow with a point and thicker upper leg, elbow higher and closer to the body, eyes 1.2 mm deeper, thinner whiskers.
- Critic on six furred stills, round 1: leg like a stuffed tube, doll eyes, coat like felt with weak stripes, smooth muzzle, ears like cups. Changed: thinner wrist, bony elbow, duller iris and softer reflection, stripes darker and wider, less shine on the hair, whisker pads and a dark mouth line, pale hairs in the ears, thinner ear rim.
- Critic, round 2 (six new stills, plus two frames of the first film to compare): not taken for a real cat at first glance, but "more real" than the cat of the first film. Named: elbow like a round stump, eyes turned inwards, stripes too weak and chin too dark, a hard shadow of the jar lid across the resting paw, pink pads and straight claws. Changed: pointed elbow, 5 mm lower, leg about 4 cm with fur; both eyes look the same way and turn in 2 degrees at most, upper lid covers the top of the iris; stripes nearly black in the hair, pale chin; the lamp that lights the resting paw is wide, so the shadow has no edge; that paw is tilted 16 degrees and lies lower on the edge; dark pads set back under the toes. Claws left thin and without pink, as ordered on 26 December.
- Every frame of 52 to 225 checked on the skin before this round: clock covered in 0 frames (nearest 41.6 px, frame 134), jar 26.7 mm, paw over the ham 5.6 mm before the hook. One hidden touch, holding leg and a door bottle at 222: keys changed.
- Old cat of the first film: not in frames 1 to 51 and not after 227, so frames 50 to 227 are the ones to render.
- Critic, round 3 (last one allowed): still "not real at first glance", again "more real than the first film". Named: reaching elbow high and out like a human arm, resting paws like stumps, no lamp reflection in one eye, stripes smeared, mouth turned down, whiskers short. Changed: resting paws tilted 25 and 11 degrees, 1 to 2 cm lower, more light on the right one; a lamp reflection worked out in both eyes; mouth line rises at the corners, matter nose, whiskers 15 % longer; darker bars down to the wrist. Not changed: the elbow. With the unchanged path of the paw and the shelf edge under the leg it cannot hang down, it would go through the shelf.
- Final numbers: head 9.4 by 8.9 cm, eye opening 2.2, 2.3 apart, ear 5.1, nose 1.1, paw 3.3, wrist 2.65 (with fur about 14 % slimmer than the paw), elbow 3.5 (about 4 with fur). All 18 motion numbers ok. Every frame 52 to 225 with fur: clock covered in 0 frames (nearest hair 47.8 px), no overlap (at 126 only an invisible helper at the rim of the plate).
- Seams: the first start of the film was stopped after 9 frames. New frame 50 was up to 12 of 255 darker than the old one at the walls: with 5 lamps in place of 3 the limit on bright bounced light cut more. Limit set to 4 * 5 / 3. Now new against old: frame 50 mean 0.03, largest 1; frame 227 mean 0.06, largest 1.
- Film render: 178 frames (50 to 227), 02:33 to 06:02, 70.5 s per frame on average, slowest 93 s.
- Seen in the finished frames and repaired: (1) frames 72 to 92, the leg under the lifted paw was almost black and the paw seemed to float: the paw's own shadow no longer falls on that leg there, and the leg gets 1.7 of the lamp instead of 1. (2) The blink came while the leg hid the other eye, so no eye was seen: it starts 4 frames earlier (126 to 135). 35 frames, about 75 s each. (3) 13 of these had to be done twice: a lamp at exactly zero is dropped by Blender, the limit on bounced light changed and the walls were 1 of 255 brighter. No critic has seen these repairs.
- Last check of out/film_low.mp4 (07:10): 276 frames, 1080 x 1350, 24 fps, H.264, yuv420p, no sound, decodes without errors. Step at the seams with the first film: 50 at most 0.2 of 255, 228 only the door that starts to close, as in the first film. At the repaired frames under 0.3. The clock is complete in every frame from 48 to 229.
- Against the order: the leg hides one eye completely at about 131 to 137 and 147 to 150 (asked: at most part of a cheek; both eyes are never hidden by it).
