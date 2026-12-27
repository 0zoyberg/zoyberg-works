# The ice palace of 1885, built by a firework

A 10 s film: gold fireworks over a frozen table, 7,729 sparks fall, cool into blocks of ice and stack into a palace modelled on the one Montreal built for its 1885 winter carnival. Geometry, ice, fireworks, motion, light and sound are Python, written by Claude Opus 5.6 for Blender 5.3. No video model, no downloaded 3D models.

Two still pictures from an image model were used only as a guide for light and colour. They are not in the film.

## Read first
- `2026-12-26-ice-palace-firework-prompt.md`: the prompt of this film
- `2026-12-26-ice-palace-prompt.md`: the first, longer version of the idea
- `progress.md`: every round, with what was wrong and what changed
- `refs/CREDITS.md`: the old photos and drawings that were looked at

## Code
- `layout.py`, `layout_fix.py`: place of every block, trimmed so that no two blocks cut into each other
- `motion.py`: which spark becomes which block, and when it lands
- `ice.py`: the ice material and block shapes
- `palace.py`: the whole scene, `figures.py`: the people
- `s9_film.py`: render, `s10_finish.py`: grain and encoding, `grade.py`: colour of the finale, `sound.py`: the sound, no samples
- The other files are tests and checks.

## Run it
One film is 240 frames at 1080x1350, about 64 s a frame on a MacBook with M1 Pro, 4.2 hours in all. A stopped render resumes:

    blender -b --factory-startup -P s9_film.py -- 40 .03

148 million triangles in the last frame, most of them copies of 32 ice blocks. The video is in Releases.
