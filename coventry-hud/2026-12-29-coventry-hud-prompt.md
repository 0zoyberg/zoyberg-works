# Rebuild a ruin inside a real video

Real footage of the Coventry Cathedral ruins, bombed on 14 November 1940. Claude Opus 5.6 tracked the camera with code and added stained glass, oak doors and a roof in Blender. No video model.

This is a concept. The doors and the tall slate roof are invented: the real roof was low and sat behind the battlements.

The work was done as a chat, step by step. Below is the same task as one clean prompt you can reuse.

## Prompt

```
You have one video of a ruined building: src/clip.mp4. Rebuild what is missing inside the real footage. Use only Python, ffmpeg and Blender. No video generation models.

1. Take every 4th frame. Solve the camera with pycolmap (structure from motion). Report how many frames registered and the mean reprojection error in pixels. If it is above 1 px, fix it before you go on.
2. Align the solved scene to the wall: X along the wall, Y into the building, Z up. Interpolate the camera for every frame.
3. Draw a guide overlay (arch, roof line, railings) on 5 frames far apart. Look at them. Do not model anything until the lines sit on the real edges.
4. In Blender, with the same camera and a transparent background, build:
   - oak doors for the empty arch: planks, iron hinges, rings
   - a roof: rafters, purlins, then every slate as its own object, landing one by one
5. Composite over the footage. Real things in front must stay in front: railings, battlements, pillars, steps. Use colour and brightness masks for sky and window openings, and redraw railings from their 3D position.
6. Put stained glass only where the sky shows through the window tracery.
7. Add short labels fixed to 3D points: what is missing, what was put back, what survived. Label only facts you can back with a source. Write "concept" in the corner.
8. Make the sound in Python, with every hit on the exact frame of the action.
9. Before you show me the film, check a contact sheet of the whole clip and zoom into the edges: arch, railings, roof against the tower. List every defect, fix it, then render again.
```

## Run

1. Put the clip in `src/` (Pexels video 30083088, scaled to 2560x1440).
2. Save every 4th frame: `mkdir -p sfm/img out/bl && ffmpeg -i src/coventry-1440.mp4 -vf "select='not(mod(n,4))',scale=1600:900" -fps_mode vfr -start_number 0 -q:v 2 sfm/img/%04d.jpg`. Then `python sfm.py` and `python align.py`: camera. Needs `pycolmap`, `opencv-python`, `scipy`, `pillow`.
3. `blender -b -P build_bl.py -- 76 585 1 out/bl`: doors and roof.
4. `python film.py seg 0 820 out/film.mp4`: glass, masks, labels. `END=PASSED` sets the last word.
5. `python sound.py`, then join sound and picture with ffmpeg.

`scene.py` and parts of `film.py` hold points measured by hand for this clip. For another video, ask Claude to measure them again.

## Real numbers

- 206 of 206 sampled frames registered, 0.72 px mean error
- 820 frames, 27.3 s, 1350x1080
- 2,343 slates, 12 door planks
- 509 Blender frames, about 1.9 s each per process (Blender 5.3 EEVEE)

## Sources

- Footage: Pexels, video 30083088
- 14 November 1940, new cathedral consecrated in 1962: https://en.wikipedia.org/wiki/Coventry_Cathedral
- Ruins kept as a memorial: https://www.coventrycathedral.org.uk/visit/see-and-do/the-ruins
