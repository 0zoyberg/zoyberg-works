Write one Python script, scene.py, that builds and renders an 11-second photorealistic film in Blender 5.3. Everything is made in code. No downloaded models, textures, images or add-ons, no AI image or video tools.

Three reference pictures come with this prompt (attached, or in the folder refs/): 1-first-frame, 2-wave, 3-impact. Look at all three before you start. Match their light, colours, tower, rock and water. They are wider than the film, and where a number in this prompt differs from a picture, the number wins. Use them only to judge shape, light, colour and scale. Never load them in scene.py and never use them as textures.

# THE FILM
One unbroken shot, no cuts. A lighthouse on a rock in a storm at nightfall. A giant wave rises behind it, hits it and swallows the camera. Someone scrolling past should believe for a moment that this is real storm footage.

# SPACE
1 unit = 1 metre, Z up, calm sea level Z = 0. The lighthouse stands at X = 0, Y = 0. The camera is on the -Y side and looks towards +Y. The wave comes from +Y.

# CAMERA
- Sensor fit vertical, vertical field of view 58 degrees.
- Position from (0, -60, 3) at 0 s to (0, -48, 3) at 11 s, slow and steady, aimed at (0, 0, 18). This keeps the whole tower in frame, with the rock low and open sky above.
- Handheld feel from a small boat: slow roll up to 1.5 degrees and vertical drift up to 0.4 m, smooth, never jittery. From 6.8 s a short, strong shake that fades within 1 s.
- A few small water drops and a wet smear on the lens are welcome if they look real. They must never hide the tower.

# TIMELINE (frame = seconds x 24 + 1)
| Seconds | Frames | What happens |
|---|---|---|
| 0 to 3 | 1 to 73 | Rough sea, swell 2 to 4 m high. Waves break on the rock and throw spray up to 8 m. Slanting rain. The beam turns and cuts through rain and mist. Frame 1 already looks dramatic and the beam is clearly visible in it. |
| 3 to 6 | 73 to 145 | The horizon behind the tower lifts. The wave's crest goes from Y = 130, 6 m high, to Y = 25, 60 m high. It is twice as tall as the tower and wider than the frame. The beam crosses its face from right to left between 4 and 6 s and shows its size. |
| 6 to 6.8 | 145 to 164 | The face goes past vertical, the lip curls over the lantern room, wind tears spray off the crest. The sea in front of the rock is sucked back by about 2 m. |
| 6.8 to 8.5 | 164 to 205 | Impact. White water explodes up both sides of the tower and wraps around it. The lamp glows through the water, flickers and goes out at 8.0 s. |
| 8.5 to 10 | 205 to 241 | A wall of foam and mist, at least 15 m high, runs at the camera and grows until it covers the whole picture. |
| 10 to 11 | 241 to 264 | Foam and dark water flow over the lens. The picture darkens smoothly. The last 5 frames are almost black. |

# THE LIGHTHOUSE
- Round stone tower, 30 m to the top of the roof, 8 m wide at the base, 5 m below the gallery, with a slightly curved taper. Whitewashed stone blocks with one dark red band, about 5 m high, just above the middle.
- Gallery with a thin iron railing, a glass lantern room with metal bars, a small pale metal dome with a thin rod on top, a door on the right side at the base and a few small dark windows. The tower stands on a low, dark stone base with steps.
- Weathered: rust streaks under the gallery and windows, worn paint that shows stone, a dark wet zone with algae near the base. Wet surfaces shine where light hits them.
- The rock is black, wet and rounded by the sea, with cracks, about 20 m wide and up to 4 m above the sea, wet, with water running off after each wave. The tower stands firmly on it, with no gap.

# THE WATER
This decides whether the film works. Spend most of your effort here.
- The sea has detail at three sizes: swell, chop and fine ripples. No visible repetition and no visible edge of the mesh.
- The giant wave is one continuous surface joined to the sea, not an object standing on it. Build it from a real breaking-wave profile: long rising back, concave face, thickening lip, then an overhanging curl. Vary height and timing along X so that the crest is not a straight line, and let it break first on one side.
- The surface moves upwards on the face as the wave advances. The details must travel with the water, not slide over it.
- Material: dark blue-green to black water, as in picture 2, refraction or a convincing dark body, IOR 1.333, low roughness with fine variation, and slightly lighter, greener water where the lip is thin and light comes through.
- Foam in layers: long torn streaks down the face, broken lace patterns on the sea, thick white foam along the crest. It is irregular at every size, with holes and strings. Never one flat white area and never round blobs.
- Spray: many thousands of tiny drops of different sizes, from 5 mm to 10 cm, plus fine mist as a soft volume. Drops follow gravity and the wind. No visible spheres, cubes or snowballs, and nothing that looks like smoke, cloud, cotton or snow.
- The impact must be driven by the wave's direction and speed: water goes up, around and forward, then falls. Water never passes through the tower.

# LIGHT AND AIR
- Late storm twilight, almost night, as bright as picture 1. Soft, cold blue-grey light through the clouds, with one paler gap behind the tower. The sea, the rock and the wave stay readable. No visible sun or moon.
- One warm lamp, about 3000 K, with one beam, visible in the rain and mist. In frame 1 it points to the right (+X), as in picture 1. It turns towards +Y at a steady 18 degrees per second, so at 5 s it points straight at the wave. Where it hits the water it leaves a rippled golden patch, as in picture 2.
- One lightning flash inside the clouds behind the wave at about 5.8 s, soft, 3 to 4 frames long, showing the full outline of the crest.
- Mist separates near, middle and far. Heavy, layered clouds with shape.
- Rain: thin slanted streaks at several distances, driven by the same wind as the spray, brighter inside the beam.
- AgX view transform. Deep shadows with some detail in them, no crushed black before 10 s, no neon colours.

# TECHNICAL
- Vertical picture, 540 x 1350 pixels, 24 fps, 264 frames.
- Cycles on the GPU (Metal), denoised with OpenImageDenoise, motion blur on with a shutter of 0.5. The machine is a MacBook with an M1 Pro and 16 GB of memory. The average must stay under 45 seconds per frame and memory under 10 GB.
- Runs with: blender --background --factory-startup --python scene.py -- START END
- Renders frames START to END to frames/0001.png and so on, next to the script, and skips files that already exist. Any single frame must be correct when it is rendered alone, in any order.
- Fix every random seed. Stop with a clear error message if something fails. Do not hide errors.
- No text, logo, border or watermark. No sound.

# CHECK
Check frames 1, 60, 110, 140, 158, 175, 200, 225 and 264 against the timeline and the three pictures. In each one ask:
1. Is it water, or does it look like a hill, plastic, smoke or snow?
2. Is the size believable next to the 30 m tower?
3. Is the lighthouse easy to read until the wave hits it?
4. Does the foam have fine, irregular detail?
5. Does anything float, repeat, pass through something else or end at a visible edge?
Fix the worst problem first and look again. Do as much of this as your tools allow, before you say it is finished. If time is short, a simple picture that looks real beats a rich one that looks like a game.

Do not ask me questions. Your final answer is the complete scene.py.
