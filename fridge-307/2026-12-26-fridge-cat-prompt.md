# The cat is a ghost: rebuild its body and motion

The film is finished except for the cat. Fridge, light on the fridge, jar, ham and door are good and stay as they are. The cat reads as a floating head and a floating arm. Stop the eye repair (`eyes.sh`), the head is changing anyway. Keep the first film: copy `out/film_eyes1.mp4` and `out/frames` to `out/v1`.

## Why it looks like a ghost (measured in motion.py)
- `pose()` builds the leg from the paw backwards, so the shoulder follows the paw. From frame 102 to 144 it swims about 19 cm, up to 1.4 cm per frame, and starts and stops with every pat. The head moves separately. Nothing is anchored.
- The upper leg fades to black, so the leg ends in nothing. Between head and leg there is a black hole.
- The other front leg is never seen, so the cat stands on air.
- It slides in from the left instead of standing up.

## What a real cat does here
It stands on its hind legs, holds the shelf edge with one front paw and reaches in with the other. The body leans in once and stays there. The shoulder is steady, the elbow does the work.

## Build
1. **Turn the chain around.** Torso first, then shoulder, elbow, wrist, paw. Solve the elbow as a two-bone chain with the same bone lengths. `setup.paw(f)`, `setup.ham(f)` and the ham simulation do not change.
2. **One torso.** Head, neck, chest and both shoulders ride on it. Both shoulder joints keep their place in the chest, with at most 2.5 cm of shoulder-blade slide in the reach direction, eased. The head may turn and nod up to 15 degrees.
3. **One lean.** The torso leans in from about 106 to 124, holds until 172, and leans back with the ham until 204. Between 124 and 172 it moves less than 1.5 cm in total. No bobbing with each pat. If the reach is too short, bring the held position closer, do not move the torso more.
4. **Second front paw.** It holds the front trim near X -0.03, Y 0.455, toes over the edge. It lands first, at about frame 66, takes weight with a small press, and does not slide until it lets go at about 212. Its leg runs to the other shoulder. It must clear the reaching leg and the ham in every frame.
5. **Entrance and exit.** The paw grabs the edge, then the head and chest rise behind it from below, about 58 to 76. At the end they sink below the edge after the ham. No sideways sliding.
6. **One body.** One continuous surface from cheeks to neck, chest, shoulders and both legs, skinned to the rig, same banded grey fur everywhere. No separate ellipsoids that slide through each other.
7. **No fade to black.** Remove every painted fade on the leg and body. The lamp must do it: chest and shoulders clearly readable at about 15 to 25 percent of the paw's brightness, belly and hind part darker. If the lamp cannot reach the chest, add one weak, soft bounce from the open door and the shelf, on the cat only.
8. **Weight and life.** Shoulder blade rises when the leg reaches. Small breath in the chest. Whiskers and a small wet nose. The head leads each pat by 2 to 3 frames. Eyes as repaired, slit pupils, one blink, less glow: they must not be brighter than the clock.

## Check by numbers
For every frame print shoulder, chest and head positions. Shoulder speed under 0.8 cm per frame while leaning, under 0.25 cm between 124 and 172. The holding paw moves under 0.5 mm from 70 to 210. Elbow never bends backwards or snaps. No overlaps, including the second paw against ham, plate, reaching leg and trim.

## STOP A: motion first, no fur
Render frames 50 to 230, every frame, in plain grey with a simple fast engine, 540 px wide, from the film camera. The whole body must be clearly lit. Join as `out/cat_motion.mp4` at 24 fps. Look at it yourself in groups of consecutive frames. Fix what floats. Then show it to me and wait until I write "motion ok".

## After "motion ok", without another stop
1. Fur, light and eyes. Full-size stills of 74, 100, 126, 150, 170 and 200.
2. One new subagent as a critic sees the stills and 24 consecutive frames of the motion clip. Question: is this one real cat standing at the fridge, or parts? At most 2 rounds, log in `rounds.md`.
3. If the critic says it is one cat and the average is under 60 s per frame, render only the frames where the cat is visible, reuse the others, and join `out/film.mp4` as before. If not, stop and show me.
