# The ice palace that melted: one continuous shot, Blender

Build one 15-second film in Blender 5.3, by Python only, in this folder. Judge it by one question: would a stranger believe somebody froze this palace out of real ice and filmed it outdoors on New Year's Eve with a macro lens?

## Already done, use it as it is
- `layout.py`: every ice block (about 8,100) with size, position and part name, `pose(f)` for the position of every block on every frame, and the camera (`CAM`, `AIM`, `HFOV`, also in `camera.json`). The camera path is measured: it never comes closer than 0.6 to a block.
- `grey.py` and `out/preview-grey.mp4`: the whole film in plain grey. Watch it first, frame by frame. It is the timing and the composition I approved.
- `refs/engraving-1885.jpg`: the real palace, drawn for the Montreal carnival programme of 1885. For looking only, never as a texture.
You may add detail, break up regularity and fix faults in the blocks. Do not change the story, the timing of the beats or the camera. If something in `layout.py` is wrong, say so and fix it with a number.

## The film
The palace stood in Montreal in 1885 and melted. Here it is a hand-made model of real ice, 1 cm to 1 m, about 50 cm wide and 31 cm tall, on an old wooden table on a balcony. Night, snow in the air, an out-of-focus city below, midnight fireworks behind.

- **1 to 12.** The finished palace at its most beautiful: lit from inside, fireworks behind it. This is the thumbnail.
- **13 to 62.** It fails from the top down. Blocks slide, tumble and turn to water. The lamps die one after another. A sheet of water runs over the table towards the lens.
- **62 to 73.** Silence. Black water, snow falling into it, one ice block left. The camera is close to it.
- **74 to 165.** The water gives the blocks back. They rise dripping, freeze clear and lock into courses. The camera glides between the two gate towers while the arch closes over it.
- **166 to 200.** Inside the great tower, dark blue. The first lamp catches behind the ice at frame 178.
- **200 to 245.** The camera rises through the tower. Lamps light course by course just ahead of it, and the last courses land around the square of sky above. At frame 222 a firework opens exactly in that square and its colour runs down the wet walls. This is the best shot of the film.
- **246 to 283.** Out of the top: open sky, fireworks, the soft lights of the city.
- **284 to 360.** Back and down to the first view, with the whole palace glowing. Frame 360 runs into frame 1 without a jump, in light, snow, water and fireworks as well as camera.

## Ice: spend most of your effort here
Get one block right before anything else. Then a wall of 40. Then the palace.
- River ice, cut by hand. Clear and slightly blue-green in thick parts, a milky core in some, white frost on edges and saw marks on cut faces. Bubble trails and a few fine cracks inside.
- No two blocks alike: at least 24 different meshes with uneven faces, chipped corners and rounded melting edges, plus variation of clarity, tint and frost per block. Turn them so repeats cannot be seen.
- Joints are frozen slush: thin, white, uneven, sometimes overflowing in a small drip. Icicles under the corbels and the arch, never evenly spaced.
- Light must travel through the walls. Lamps are hidden inside, a warm amber, and the cold blue of the night comes from outside. You see the glow of a lamp and dark joints through a wall, never the lamp itself.
- Snow lies on ledges, battlements and the table, thicker in corners. Wet surfaces shine, frosted ones do not.

## Making it affordable
Real refraction through thousands of blocks is too slow and turns black at low bounces. So:
- Full refraction with bubbles only for blocks near the lens. Far blocks use a cheaper translucent shader that looks the same from there. Compare both on the same block and match brightness to within 5 percent before using them. Switch per block while it is out of focus or moving, never in plain sight.
- Block meshes are instanced. Bubbles and cracks are shading, not geometry.
- Set transmission bounces by test: raise them until a wall stops getting brighter, then stop.
- Water is one thin surface with ripples you control, plus instanced drops. No fluid simulation.

## The rest of the picture
- **Water.** Real thickness at its edge, a meniscus around each block, rings where drops and blocks touch it. On the way down blocks lose their size as they turn to water. On the way up they come out wet and shed drops.
- **Table.** Old dark planks with grain, gaps, frost and patches of snow. It ends in a real edge, with a dark iron railing behind it, far out of focus.
- **City and sky.** Round bokeh of windows and street lamps, a little haze. No landmark. Fireworks are real points of light with gravity, fading and smoke, in warm gold with some red, and they light the ice, the water and the snow.
- **People.** Twelve to twenty painted figures 1.7 cm tall in 1885 winter coats, each holding a tiny torch, at the foot of the palace from frame 300, where the camera sees them first. They stand still. They belong to the last view and to frame 1, so they must also be there from frame 1 until the water covers them.
- **Lens.** Depth of field of a macro lens on a 1:100 model. Blender reads the f-stop as if units were metres, so a real f/4 is entered as 0.04. Stay between 0.03 and 0.09 and keep focus on what the shot is about. Motion blur on.

**Must not appear:** plastic or glass-block look, blue neon, black ice, an even grid of identical bricks, floating blocks, blocks passing through each other when seated, milky fog over everything, heavy bloom, noise that boils between frames, oversaturated colour, any text or numbers.

## Order of work
Every step is its own .py file, run with `/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python-exit-code 1`, so any step can be repeated.
1. Read `layout.py`, watch the preview, write what you will do in ten lines.
2. One block, then a wall of 40 with a lamp behind it. Render at 512 samples and compare with what you know of real river ice. At most 6 rounds.
3. **STOP A.** Show me the block and the wall. Go on only when I write "ice ok".
4. Palace, joints, frost, icicles, snow. Then lamps. Then water, table, city, fireworks, figures.
5. Motion test: the whole film at 540×676 with few samples. Look at every 4th frame, and at 13 to 74 and 200 to 246 one by one. Check that seated blocks do not move, nothing passes through the camera and frame 360 matches frame 1.
6. Four stills at full quality: frames 1, 70, 222 and 330, saved in `out/`.
7. One fresh subagent sees only the stills, the engraving and this file. It returns at most 5 problems, each with a measurable fix. Fix, repeat, 4 rounds at most.
8. **STOP B.** Show me the four stills, the motion test, the three weakest things left and the measured time per frame. Do not render the film until I write "go".
9. Film, after "go".

## Render
1440×1800, 24 fps, 360 frames. Cycles on Metal, adaptive sampling with noise threshold 0.01, OpenImageDenoise with albedo and normal, persistent data, AgX, a light grain added last. The limit is 11 hours for the film on an M1 Pro with 16 GB, about 110 seconds a frame on average. Time frames 1, 30, 70, 130, 222 and 330 first. If it is over, simplify far blocks first, then lower samples, never resolution. Stay under 12 GB of memory. 16-bit PNG frames, so a stopped render resumes. One Blender at a time: before you start, check that no other Blender is running and wait if one is.

## Rules
- No downloads, no asset packs, no other generators. Work only in this folder. No git commands. Do not look into other project folders.
- Do not grade your own work. Say plainly what still looks wrong.

## Before you say the film is done
1. A contact sheet of every 12th frame, then frames 340 to 360 and 1 to 20 one by one.
2. Check for flicker between neighbours in the hold at 335 to 360.
3. `out/film.mp4`: H.264, yuv420p, CRF 14, no sound, 360 frames, 15.0 s.
4. `out/clay.mp4`: the same frames in plain grey, as proof that this is real geometry.
5. `out/measurements.json`: blocks, objects, triangles, lines of code, samples, seconds per frame, total render hours, critic rounds.
