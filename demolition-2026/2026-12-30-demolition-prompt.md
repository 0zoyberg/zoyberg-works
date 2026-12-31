Build and render a 15-second photorealistic film in Blender 5.3, only with Python code. No downloaded models, textures, images or add-ons, no AI image or video tools.

The folder refs/ holds two kinds of pictures. Look at all of them before you start.
- gray-0024 to gray-0345: six stills from a rough test, the number is the frame. They fix the layout, camera and timing. Ignore their look.
- look-1-before, look-2-collapse, look-3-after: the target look. Match their concrete, windows, night light, wet snowy ground, reflections, dust, flashes and fireworks. Their framing and digit shapes differ from the film: the digits have straight corners as in the grey stills, with no slanted strokes, and in the last seconds all four towers are lit, not only the 7.
Where a number in this prompt differs from a picture, the number wins. Never load any of these pictures in the scripts and never use them as textures.

gray/sim.py is a working test of the collapse. You may read it and improve it.

# THE FILM
One unbroken shot. New Year's Eve, a city at night. Four empty towers shaped like 2, 0, 2, 6. A countdown runs from 5. At zero, demolition charges fire and only the 6 comes down. Dust swallows it. When the dust sinks, a 7 is standing there. Its windows light up and fireworks start: 2027.

# SPACE
1 unit = 1 metre, Z up, ground Z = 0. Camera on the -Y side, looking towards +Y.
- Each tower is 36 m wide, 90 m high, 12 m deep. Strokes are 9 m thick with straight, block-like corners, like a digital clock. Gaps of 10 m. Tower centres at X = -69, -23, 23, 69.
- 30 floors of 3 m. The 7 is a top bar and a right-hand column only.
- The empty square in front reaches the camera. Low city blocks, 14 to 48 m high, stand 130 to 300 m behind.

# CAMERA
- 864 x 1080 pixels, 24 fps, 360 frames. Sensor fit vertical, sensor height 24 mm, lens 27 mm.
- Position from (0, -318, 7) to (0, -302, 7), slow and smooth, aimed at (0, 0, 76). All four towers stay fully in frame.
- When the charges fire: a shake of up to 0.9 m that fades within 2 s.

# TIMELINE (frame = seconds x 24 + 1)
| Seconds | Frames | What happens |
|---|---|---|
| 0 to 5 | 1 to 120 | 2026 stands, about half of the windows lit. Above it a hovering group of small warm drone lights forms 5, 4, 3, 2, 1, one digit per second, centred at Z = 130 and about 25 m high. Light snow. |
| 5.0 | 121 | Zero. The drones go dark. White-orange flashes run along the base of the 6 from left to right within 0.3 s, then at its waist, then near its top. Its windows go out. |
| 5.3 to 8.9 | 128 to 214 | The 6 drops almost straight down, breaks into floors and slabs, and tilts a little as it goes. Dust bursts out at the base, rolls along the ground and climbs. The top of the 6 stays visible above the dust until about 7.1 s. |
| 8.9 | 215 | The dust fully hides the place of the 6. Swap the 6 for the dark 7 here. The swap must be impossible to see. |
| 9.5 to 12 | 229 to 289 | The dust thins and sinks from the top down. The top bar of the 7 appears first, dark, at about 10.3 s, then the column. Lit windows glow through the last dust. |
| 10.9 to 11.8 | 263 to 284 | The windows of the 7 light up floor by floor from the bottom to the top. |
| 11.2 to 15 | 270 to 360 | Large gold and white fireworks behind and above the towers. They light the dust, the snow and the wet ground. 2027 is clean and easy to read by 12.5 s and stays so to the end. |

The other three towers never move. No debris passes through them.

# THE COLLAPSE
This decides whether the film works.
- Rigid bodies: chunks of about 3 m or smaller, joined by breakable fixed constraints, released in the order of the charges. In the test, 816 chunks of mass 50, a breaking threshold of 25, 12 substeps, gravity 11 and a collision floor lowered to Z = -88 gave a clean fall into the dust. Chunks below the ground are hidden.
- Add what the test lacks: thin floor slabs, broken edges with bent steel bars, window glass and small debris that falls faster than the dust and stays near the 6.
- Bake it once to a file. Rendering reads the file, so any frame can be rendered alone.
- Dust is a real soft volume with rolling, cauliflower-like detail at several sizes, thick and pale grey-brown near the base and thin at its edges. It is lit by the flashes, the windows and the fireworks. Never visible balls, never flat fog, never smoke from a fire.
- A low pile of rubble lies in front of the 7 at the end. It must not hide the 7.

# THE LOOK
- It should pass for a real video filmed from across the square. Towers of weathered concrete with panel joints, stains, window frames and a few balconies. Lit windows differ in warmth and brightness, with curtains and lamps suggested. Nobody is inside and no people are shown.
- Wet dark ground with thin snow and puddles that reflect the towers, the flashes and the fireworks.
- Deep blue night sky with faint low cloud, never pure black. The outlines of all four digits read at once, even on a phone.
- Fireworks are thin glowing trails with gravity and fading sparks, not dots. Their light really falls on the scene.
- AgX view transform, a little camera grain, motion blur with a shutter of 0.5. No neon colours.
- No text, logo or watermark. The drone digits are the only numbers besides the towers. No sound.

# TECHNICAL
- Cycles on the GPU (Metal) with OpenImageDenoise. The machine is a MacBook with an M1 Pro and 16 GB of memory. The average must stay under 30 seconds per frame and memory under 10 GB. If the dust is too slow, make its grid coarser or its steps longer before you lower anything else.
- Write bake.py for the physics and the dust, and scene.py for the film.
- scene.py runs with: blender --background --factory-startup --python scene.py -- START END. It writes frames/0001.png and so on, and skips files that exist.
- Blender is at /Applications/Blender.app/Contents/MacOS/Blender. Another Blender job may be running on this Mac. Never stop a process that you did not start. Before you measure the seconds per frame, check for other Blender processes and say in your report whether one was running.
- Work only in this folder. Do not use git. Fix every random seed. Stop with a clear message if something fails.

# ORDER OF WORK
1. Build the scene and bake the collapse. Render frames 1, 110, 123, 145, 175, 214, 240, 268, 290 and 345.
2. Look at each picture and ask: does it look like a real video or like a game? Does the dust look like dust? Is the size believable? Do 2026 and 2027 read at a glance? Does anything float, pop or pass through something?
3. Fix the worst problem first and look again, up to four rounds.
4. Stop. Show the ten frames and the measured seconds per frame, and wait for my "go". Do not start the full render before it.
5. After "go", render frames 1 to 360 in batches of at most 60. Check three frames of each batch before the next one.
