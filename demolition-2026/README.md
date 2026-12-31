# Demolition of 2026

A 15-second New Year film. Four towers shaped like 2026, a countdown, and only the 6 comes down. Made by Claude Opus 5.6 with Python in Blender 5.3. No footage, no AI video, no downloaded models.

- `2026-12-30-demolition-prompt.md`: the full prompt
- `gray/sim.py`, `gray/film.py`: the rough grey test of the fall and the timing, made first
- `bake.py`, `dust.py`: the fall and the dust, baked once to `cache/`
- `common.py`, `scene.py`: layout, timing and the film
- `sound.py`: the sound and "Auld Lang Syne" (traditional melody), played by code

The prompt points to a folder `refs/`: six stills from the grey test and three look pictures made with Grok. They are in the [release](../../../releases/tag/demolition-2026) as `refs.zip`.

## Run it
```
blender --background --factory-startup --python bake.py
blender --background --factory-startup --python scene.py -- 1 360
python sound.py    # needs numpy
```
The scripts were written for a Mac with Metal (M1 Pro, 16 GB). The main render averaged 12.8 seconds per frame.
