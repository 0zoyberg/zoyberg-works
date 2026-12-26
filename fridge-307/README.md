# The ham thief, 3:07 am

A 10.75 s film: a camera inside a fridge, a tabby cat, one slice of ham. Every object, the fur, the light and the motion are Python for Blender 5.3, written by Claude Opus 5.6. No video model, no downloaded 3D models.

## Read first
- `2026-12-26-fridge-prompt.md`: the first prompt (fridge, ham, paw, timing)
- `2026-12-25-fridge-step4-prompt.md`: detail and light
- `2026-12-26-fridge-cat-prompt.md`: why the first cat looked like a ghost
- `2026-12-26-fridge-low-cat-prompt.md`: the cat you see in the film
- `rounds.md`: every review round, including what was wrong

## Code of the final film
`setup.py` camera and timing, `layout.py` sizes, `fridge.py` everything that is not the cat, `ham.py` cloth simulation of the ham, `motion.py` pose of the cat, `headshape.py`, `leg.py`, `lowcat.py`, `coat.py` body and fur, `film_low.py` scene and render. The other files are tests and earlier versions.

## Run it
Blender 5.3. One test frame:

    ONLY=170 OUT=out/tests blender -b --factory-startup -P film_low.py

A range of frames, about 70 s per frame on a MacBook with M1 Pro:

    SAMPLES=36 RANGE=50,227 FOLDER=out/frames_low blender -b --factory-startup -P film_low.py

The first run also builds the fur and the ham simulation. Frames without the cat came from `film.py`.
