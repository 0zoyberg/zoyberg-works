# Not "motion ok": the movement is steady now, the cat is not a cat

`out/cat_motion.mp4` fixed the floating. Shoulder, holding paw and lean are good. But in grey it reads as a doll in a shirt: a tall torso, sleeves that stick out of it, a fox face with human eyelids, and mittens with a ball for a wrist. Fur will not hide that. Two changes: show less of the cat, and make what is shown correct.

Fridge, light, jar, door, ham, ham simulation and `setup.paw(f)` stay exactly as they are.

## 1. New staging: a small cat that can only just reach
The cat stands on its hind legs on the floor and its chin barely clears the shelf edge. We see ears, eyes, nose, two front legs over the edge, and darkness. No chest, no belly, no upper legs. This is how a real cat looks from a fridge shelf, it is funnier, and it removes every part that looks wrong.
- Reaching shoulder near X -0.14, Y 0.55, Z -0.04 (now about 0.17). I tested this with your bone lengths against the unchanged paw path from frame 84 to 206: the reach is at most 28.8 cm of 31.5, the bare leg keeps about 1.0 cm to the trim, and at 170 the elbow sits near Y 0.45, Z 0.06, just above the edge. The fur may touch and flatten on the trim. Check it again on the real skin and move it by up to 2 cm if needed.
- Head centre about 15 cm lower than now, near X -0.08, Y 0.53, Z 0.055, so the chin is at or just below the edge and the face is seen between the two legs. The reaching leg may cover part of one cheek, never both eyes.
- Holding paw: beside the head, on the trim, toes over the edge. Move it right, up to X 0.01, if it would hide the face. It must clear the jar.
- Lean from 106 to 124: the head comes 4 to 5 cm closer and 1 cm up, chin over the edge, and stays. It strains: at 150 to 170 the head tilts 8 to 10 degrees to the side away from the reaching leg, as cats do when they feel for something they cannot see well.
- **The clock stays visible in every frame.** 3:07 is the point of the film. Seen from the camera, the clock crosses the plane of the head (Y 0.49 to 0.53) at X -0.12 to -0.18, Z above 0.15. With the head this low and near X -0.07 or -0.08 the ears pass below and beside it. Check on every frame that no ear, whisker or hair covers a digit, and move the head right or down by up to 1.5 cm if one does.
- The reaching paw passes 2.8 mm above the ham at 124 on bare skin. With fur the hair may brush the ham, the pads may not.
- Entrance: first two ear tips behind the edge, a pause of 5 frames, then the eyes, then the paws. Exit: the ham goes over the edge, the eyes follow it down, the ear tips go last.
- Below the edge nothing has to be modelled except what the camera can see. Remove the rest.

## 2. The face
Measured against a real adult shorthair. All sizes without fur.
- **Eyes, the worst part.** No white eyeball: the iris fills the whole opening. Amber-green iris with darker rim and radial fibres, wet cornea in front of it. It is a dark kitchen, so pupils are upright ovals about half as wide as the iris; they narrow to a third when the head comes into the lamp light. Openings 2.2 cm wide, almond shaped, inner corner lower and pointing at the nose, thin dark rim, one eye width apart. No crease and no lashes above the eye. The lid follows the ball, and the blink also raises the lower lid a little.
- **Head** about 9.5 cm wide and 9 cm high: broad cheeks, short muzzle with two round whisker pads and a small chin, a straight nose bridge with a slight stop. Now it is long and pointed like a fox. Nose leather is a small rounded triangle, 1.2 cm wide, dull brick pink, moist.
- **Ears** 5 cm high, 4 cm wide at the base, set wide and turned a little outwards, rounded tips, thin edge, pink-grey inside with long pale hairs. They move: one ear turns 15 degrees at 100, both go forward at 150.
- Whiskers thick at the root, thin at the tip, curved down, about 12 on each side, on both sides.

## 3. The front legs
- The paw is a compact oval 3.3 cm wide. The toes are short and round and sit together, with only their front third apart. Now they are fingers. They spread only at the hook, and claws show only there.
- No ball at the wrist. The leg leaves the paw at almost the same width, narrows by at most 15 percent at the wrist and grows evenly to the elbow, about 4 cm with fur. No ring where paw and leg meet.

## 4. Fur and light
- Grey tabby. Guard hairs over a dense undercoat: 4 to 6 mm on the face, 2 to 3 mm on nose bridge and paws, 15 mm on cheeks and neck. Direction follows the face: away from the nose, up over the forehead, back on the cheeks. Clumping, a few stray hairs, no even carpet. Dark M on the forehead, dark lines from the eye corners, pale chin and eye surrounds.
- Only the fridge lamp lights the cat, from the front and above, and it falls off with distance. The paw over the plate is bright, the face about 40 percent of it, everything behind the ears lost in the dark kitchen. No painted fade. A faint reflection from the lamp in both eyes, no glow.
- It should feel like a small camera in a fridge: face slightly soft while the paw is sharp, fine grain, natural motion blur on the pats.

## Order of work, no stop tonight
I am asleep, so do not wait for me. Everything is kept, nothing is overwritten: first copy the current clip and code to `out/v2`.
1. Grey head and paw alone, large, three views each. Compare with the sizes above and fix by numbers.
2. Grey motion again, frames 50 to 230, as `out/cat_motion_low.mp4`. Run `cat_numbers.py` and `cat_check.py` with the new positions.
3. A fresh subagent sees 24 grey frames without any explanation and says what animal it is and what looks wrong. Go on only if it says cat without hesitating. At most 3 rounds.
4. Fur, eyes, light. Full-size stills of 74, 100, 126, 150, 170 and 200. A fresh subagent compares them with how a real cat looks and names at most 5 faults with measurable fixes. At most 3 rounds.
5. If the cat is better than in the first film, render only the frames where it is visible, at up to 80 s per frame on average, reuse the others, check for flicker and seams between old and new frames, and join `out/film_low.mp4`. If it is not, do not render: leave the stills.
6. Keep the Mac awake with `caffeinate -i` around the long render. One Blender at a time.
7. End with a short report: the six stills, what still looks unreal, seconds per frame, finishing time. Judge honestly, do not call it done if it is not.
