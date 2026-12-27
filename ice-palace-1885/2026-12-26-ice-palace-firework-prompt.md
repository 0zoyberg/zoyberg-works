# The ice palace that melted, frozen again by a firework: one continuous shot, Blender

Build one 10-second film in Blender 5.3, by Python only, in this folder. Judge it by one question: would a stranger believe this is real ice, filmed outdoors on New Year's Eve with a macro lens? It is posted tomorrow at 11:00, so the finished film must exist by 07:00. Work without pauses except at the two stops.

## Already done, use it as it is
- `layout.py`: the 8,105 ice blocks of the palace with size, position and part name. Use only the blocks. Its own timing and camera belong to an older idea.
- `motion.py`: the approved motion, 240 frames. `pose(f)` gives position, yaw, tilt, size, heat and visibility of every block, `plan(f)` the frost drawing, `CAM`, `AIM` and `HFOV` the camera, `BURST` the frame and centre of every firework. Measured: no spark flies through a wall, nothing comes closer to the lens than 13.
- `grey_firework.py` and `out/preview-firework.mp4`: the film in plain grey. Watch it first.
- `speed_test.py`: a rough ice material on all blocks. It took 26 to 30 seconds a frame at 1080×1350 on this Mac, so real refraction on every block is affordable. It is a speed test, not a look to copy: its ice is grey and its lamps show as bare white balls.
- `refs/`: engraving of the real palace, photos of the 1884 and 1909 palaces, photos of real ice blocks. For looking only, never as textures.
- `refs/key_final.jpg` (frame 225) and `refs/key_sparks.jpg` (frame 140): generated pictures of the mood I want, made over our own grey frames. Before STOP A, before step 6 and before STOP B put your picture next to them and match the light, the colour, the contrast and the feeling of size. They are not a guide for block pattern, motion or camera: there `layout.py` and `motion.py` win. Never use them as textures or backgrounds.
  Take from both: snow on the stepped roofs, the battlements and the old planks, short icicles, long thin firework trails, low round city lights, a dark sky so that the palace is the brightest thing in the frame.
  Take from `key_final.jpg`: warm light that fills the walls from low inside and fades towards the top, small groups of figures in dark coats and top hats.
  Take from `key_sparks.jpg`: before the lamps the palace is cold and pale; only the newest courses glow orange and cool down towards the bottom; the falling blocks are already real little blocks of ice, lit gold from above.
  Do not take their ice: it is too white, matt and even. Ours is clearer and wetter, with a milky core only in some blocks, visible bubbles, and light bending through the edges, as in `refs/ice-block-1.jpg`, `ice-block-3.jpg` and `ice-block-4.jpg`. Still, the walls must read as bright ice and never as grey glass.
Do not change the story, the beats or the camera. If a number in these files is wrong, say so and fix it with a number.

## The film
The palace stood in Montreal in 1885 and melted. Here it is a model of real ice, 1 cm to 1 m, about 50 cm wide and 31 cm tall, on an old dark table outdoors at midnight. Light snow in the air, an out-of-focus city far behind.

- **1 to 20.** A gold firework is already fully open above the empty table and mirrored in its frozen surface. Frame 1 is the thumbnail and must be beautiful alone: add plain sparks that never become blocks, so that the sky is full from the first frame. A breath of warm air drifts in from the right.
- **8 to 44.** Where the breath passes, frost grows over the wood in feathers and draws the ground plan of the palace, thin and white.
- **40 to 185.** The sparks fall. Each one glows orange, swells in its last 6 frames, touches its place and freezes: the ember dies inside the block, white frost flashes over it, then it clears to ice. Course by course the gate towers rise, then the walls, then the great tower. New fireworks keep opening behind and feed it, and their light runs through the wet new ice. The camera glides low past the gate and then draws back.
- **186 to 203.** The last block is seated. One quiet beat: only snow. Then lamps catch inside, from the gate to the top of the tower.
- **204 to 240.** The biggest firework opens right behind the great tower. The whole palace glows amber from inside and gold from behind. Fifteen painted figures 1.7 cm tall in 1885 winter coats stand at its foot; bring them in while the camera cannot see their place.

## Ice: spend most of your effort here
Get one block right, then a wall of 40, then the palace.
- River ice cut by hand: clear and slightly blue-green where it is thick, a milky core in some, white frost on edges, saw marks on cut faces, bubble trails and a few fine cracks as shading.
- At least 16 different block meshes with uneven faces, chipped corners and soft edges, plus variation of clarity, tint and frost per block. No visible repeats, no perfect brick grid. Hide any unevenness in the joints, so seated blocks never cut into each other.
- Joints are frozen slush: thin, white, uneven. Icicles of different lengths under the ledges and the arch.
- You see the glow of a lamp and dark joints through a wall, never the lamp itself. Lamps are warm amber, the night is cold blue.
- Snow on ledges and battlements, thicker in corners.

## The rest of the picture
- **Sparks.** Points of light with short trails, gravity, fading and a little smoke. They light the ice, the frost and the table. Warm gold, some red in the finale.
- **Table.** Old dark planks with grain, gaps and a thin skin of ice that mirrors the sky. It ends in a real edge.
- **City.** Round bokeh of windows and lamps, low and dim. No landmark.
- **Lens.** Macro depth of field on a 1:100 model. Blender reads the f-stop as if units were metres, so a real f/8 is entered as 0.08. Stay between 0.08 and 0.14, focus on the front towers while they grow and on the great tower at the end. In the last hold the whole palace is readable. Motion blur on, 180 degrees.

**Must not appear:** plastic or glass-brick look, grey glass, blue neon, floating or intersecting seated blocks, bare lamp balls, milky fog, heavy bloom, noise that boils, any text or numbers.

## Order of work
Every step is its own .py file, run with `/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python-exit-code 1`.
1. Read `motion.py`, watch the preview, write your plan in eight lines.
2. One block, then a wall of 40 with a lamp behind it and a gold light from the back. At most 5 rounds, compared with the photos of real ice.
3. **STOP A.** Show me the wall, beside `refs/key_sparks.jpg`. Go on only when I write "ice ok".
4. Palace, frost, snow, lamps. Then table, sparks, city, figures.
5. Motion test of all 240 frames at 540×676 with few samples. Look at 1 to 45 and 180 to 240 one by one, at the rest every 4th frame. Check that seated blocks do not move and that nothing pops.
6. Four stills at full quality: frames 1, 80, 140 and 225, saved in `out/`, with the time each took.
7. One fresh subagent sees only the stills, the photos in `refs/` and this file, and returns at most 5 problems with measurable fixes. Fix them. Two rounds at most.
8. **STOP B, by 21:00 today.** Show me the four stills, with 140 and 225 beside the key pictures, the motion test, the three weakest things and the calculated render time. Do not start the film until I write "go".
9. Film, after "go".

## Render
1080×1350, 24 fps, 240 frames. Cycles on Metal, adaptive sampling, OpenImageDenoise with albedo and normal, persistent data, AgX, light grain last. The limit is 6 hours for the film, 90 seconds a frame on average, on an M1 Pro with 16 GB. If it is over, first use a cheaper shader for blocks far from the lens, matched in brightness on the same block, then lower the samples. Never lower the resolution. Stay under 12 GB of memory. 16-bit PNG frames, so a stopped render resumes. One Blender at a time: check first that no other is running and wait if one is. Keep the Mac awake with `caffeinate -i`.

## Rules
- No downloads, no asset packs, no other generators. Work only in this folder. No git commands. Do not look into other project folders.
- Do not grade your own work. Say plainly what still looks wrong.

## Before you say the film is done
1. A contact sheet of every 8th frame, then frames 200 to 240 one by one for flicker between neighbours.
2. `out/film.mp4`: H.264, yuv420p, CRF 14, no sound, 240 frames, 10.0 s.
3. `out/clay.mp4`: the same frames in plain grey, as proof that this is real geometry.
4. `out/measurements.json`: blocks, triangles, lines of code, samples, seconds per frame, render hours, critic rounds.
