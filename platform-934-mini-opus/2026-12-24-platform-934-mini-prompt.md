# Platform 9¾ in miniature: one continuous shot, Blender

Build one 15-second film in Blender 5.3, by Python only, in this folder. Another model gets the same prompt, photos and camera, and the two films will play side by side. What is judged: how much yours looks like a real handmade model filmed with a macro lens.

## The film
A single unbroken take. On a table at Christmas stands a handmade scale model of King's Cross station, London. The camera comes down to it, flies in along an ordinary grey platform, and runs straight at a solid brick pier. It goes through. Behind the brick is Platform 9¾: night, snow, tiny lamps, a crimson steam engine. The engine starts, the camera backs out of the model ahead of it, and the engine follows out onto the table. Its steam fills the frame, and when it clears we are back at the first view. The film loops.

The surprise is the wall. From frame 1 to 140 nothing warm or magical is visible inside the model except one thread of steam leaking from the brick joints of that pier, readable by frame 100.

## Fixed for both models
- 1440×1620, 24 fps, 360 frames.
- **1 Blender unit = 1 cm of the real model.** The scale is 1:100, so 1 cm here is 1 m of the real station. Z is up, +Y runs into the model.
- `camera.json` gives location, look_at and up for every frame, a 66° horizontal field of view (sensor fit horizontal), and train_shift_y, the train's movement along Y. Key every frame and use it exactly. Near clip 0.02.
- Depth of field: Blender reads f-stop as if units were metres, so divide the real f-stop by 100. A real f/2.8 is entered as 0.028. Stay between 0.028 and 0.08, and keep focus on what the shot is about.
- `hidden_cut_between` 344 and 345: the camera jumps there, so the frame is completely white with steam from 342 to 347. Steam builds from about frame 318 and clears from 348 to 360, until the frame matches frame 1.
- Motion blur is on, but off on frames 150, 151, 344 and 345.

## Layout, in cm
- Table top at Z −1.6, far larger than the frame. Wooden baseboard X −34 to 34, Y −44 to 64, top at Z −1.
- Two parallel arched sheds along Y, centred on X −16 and X 16, each 32 wide, springing at Z 6, crown at Z 22, from Y −40 to 60. The −Y end is open: the camera flies in and out there. The +Y end is closed by a glazed fan-shaped screen.
- Between them at X = 0 a brick wall 1.2 thick, Y −40 to 60, with round-headed arches every 6. Piers are 3 wide, centred on Y 0, ±6, ±12 and so on. Openings are 3 wide, crown at Z 4.5. Above them the wall is solid and meets both roofs. The camera goes through the pier at Y = 0.
- Platform tops at Z 0, Y −40 to 60: ordinary X −9 to −0.6, magic X 0.6 to 9. Rail tops at Z −0.92.
- Modern train, in the ordinary world only: X −11.95 to −9.15, its nose at Y −8.
- Steam engine: centre line X 10.5, at most 2.7 wide, front buffers at Y 20 before the shift, facing −Y. A 4-6-0 about 19 long with its tender, driving wheels 1.83 across, one crimson carriage behind it, ending before Y 59.
- Its track runs on out of the model along X 10.5, on a strip of toy track over the table to Y −160. The empty strip is there in both worlds, so the opening shot shows it as a quiet hint.
- Figures are about 1.75 tall. Keep figures, posts, lamps and signs 1.2 or more away from the camera path. Nothing overlaps anything else.

## Two worlds, one wall
Two collections, each with its own lights inside the model. The wall, sheds, baseboard, table and room are in both, in the same place; only the materials inside the model differ. Swap to magic at frame 151, while the lens is inside the brick, and back to ordinary at frame 345, inside the white.

- **Room, always.** A dark living room at night: a Christmas tree with small warm bulbs, a window with blue snowlight, a candle or two, all far out of focus. One soft warm key from the side, cool light from the window.
- **Ordinary.** Flat grey-white light in the model, yellow stock brick, blue-grey ribs, a yellow platform line, commuters. Neat and a little dull on purpose. Follow `refs/`.
- **The wall, frames 140 to 160.** Real brick right up to the lens: mortar depth, chips, brush marks of paint. On contact the bricks loosen and part around the lens like a curtain, with dust and warm light between them from its own hidden lamp. No black frames, no hollow mesh, no plain fade.
- **Platform 9¾.** The same model at night. Soot-dark brick, dozens of tiny warm lamps, snow drifting in and lying on ledges, luggage and buffers, wet platform reflecting the lamps. The engine is the hero: rivets, pipes, brass, oily rods, a lit headlamp, a glowing cab. One hanging iron sign reads 9¾, lower edge above Z 4.2, away from the camera. Check that the ¾ really renders.
- **The train** moves by train_shift_y from frame 200. Each wheel turns by distance ÷ its own radius, and the rods follow the driving wheels.

## What makes it a real miniature
- It was made by hand from wood, card, plaster, brass and paint. Show it: slightly uneven bricks, brush strokes, glue lines, dust, tiny gaps in the snow.
- Figures are painted model-railway figures standing on the platform. They do not walk. Only the train, wheels, steam, snow and lamps move.
- Every hard edge has a bevel. Put wear, dust and roughness variation into one shared shader group used by all materials. Fine surface relief through bump or displacement.
- Many small light sources, not one bright fill. Cold blue outside against warm gold inside.

**Must not appear:** even flat lighting, repeating textures, razor-sharp edges, floating parts, missing contact shadows, steam that looks like balls or cotton wool, plain plastic surfaces, milky glass that hides what is behind it, heavy bloom, oversaturated colour.

## Order of work
Every step is its own .py file, run with `/Applications/Blender.app/Contents/MacOS/Blender -b`, so any step can be repeated.

1. **Numbers.** Write `parts.json`: every part with its size, position and what it touches.
2. **Grey boxes.** Build it all as plain blocks. Render frames 1, 60, 118, 151, 230, 300 and 336 small. With code, check on every 6th frame that nothing overlaps, that touching parts have no gap, and that the camera path is clear. Fix this before any detail.
3. **One part at a time.** Wall, roof, engine, platform, figures, room. Render each alone next to its photo, list the differences as numbers, fix, at most 5 rounds each. Spend the most time on the engine and the brick pier.
4. **Light and materials**, then steam and snow.
5. **Three stills** at full quality: frames 1, 118 and 230, saved as `out/still_table.png`, `out/still_ordinary.png` and `out/still_magic.png`.
6. **Fresh critic.** Do not grade your own work. Start one new subagent that sees only the stills, `refs/` and the two lists above. It returns at most 5 problems, each with a measurable fix. Fix them and repeat, 5 rounds at most.
7. **STOP.** Show me the three stills and the three weakest things left. Do not render the film until I write "go".
8. **Film, after "go".** Animate, time one frame, render all 360, check, encode.

## Render
Quality comes first: nothing else runs on this Mac. Cycles on Metal only, no EEVEE. Up to 512 samples with adaptive sampling, noise threshold 0.01, OpenImageDenoise with albedo and normal passes, persistent data on, AgX, a light film grain added last. The limit is 10 hours for the whole film on an Apple M1 Pro with 16 GB, about 100 seconds a frame. Start the full render as one background script and do not check on it more than once every 30 minutes. Time frames 1, 151, 230 and 336 first, since steam and close brick are the slowest. If the average is over the limit, lower samples first, then volume quality, and never geometry or resolution. Watch memory: stay under 12 GB so it does not swap. Render 16-bit PNG frames so a stopped render can resume. One Blender process at a time. Keep the folder under 15 GB.

## Rules
- No downloads, no asset packs, no other 3D generators. Photos are for looking only: do not use them as textures.
- No film logos, crests, characters, costumes or music. Do not copy the nameplate or headboard from the photos. The number plate reads 934.
- Work only in this folder. No git commands. Do not look into other project folders.

## Before you say the film is done
1. Compare the camera at frames 1, 118, 151, 230 and 360 with `camera.json`.
2. Look at a contact sheet of every 12th frame, then at 138 to 164 and 330 to 360 one by one. Check for flicker between neighbouring frames.
3. Frame 360 must lead into frame 1 without a jump.
4. Encode `out/film.mp4` (H.264, yuv420p, CRF 14, no sound): 360 frames, 15.0 s.
5. Render the same 360 frames as plain grey clay with Workbench, no steam or snow, and encode `out/clay.mp4`. It is proof that this is real geometry.
6. Write `out/measurements.json`: engine, samples, seconds per frame, total render time, objects, triangles, lines of code, critic rounds.
7. Tell me honestly what still looks wrong.
