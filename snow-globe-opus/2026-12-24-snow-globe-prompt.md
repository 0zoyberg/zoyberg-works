Build an interactive Christmas snow globe in the browser. You get one shot: do not ask questions, no follow-up will come. Decide, build, check, finish.

OUTPUT
- One file: index.html. All CSS and JavaScript inside it. It must run by double-clicking it in desktop Chrome, with internet on.
- Three.js 0.180.0 through an inline import map in the page head, exactly this JSON, addons only from the same version:
  {"imports":{"three":"https://cdn.jsdelivr.net/npm/three@0.180.0/build/three.module.js","three/addons/":"https://cdn.jsdelivr.net/npm/three@0.180.0/examples/jsm/"}}
- Game code in one inline module script. No downloaded models, images, fonts or sounds.
- Work only in the current folder. Do not read other folders.

SCENE
- A real-looking glass globe on a carved wooden base with a small brass plate engraved "Merry Christmas", standing on a wooden table at night by a fireplace glow. Clear glass with reflections and a bright rim: the town inside must stay easy to see.
- Inside, a tiny Christmas town on a snowy hill, arranged so it reads clearly from every side:
  - centre: a square with a tall Christmas tree, coloured lights and a glowing star. It is the brightest thing in the globe.
  - around it: at least 12 crooked little houses in at least 4 shapes, with thick snow on the roofs, warm windows, wreaths on the doors and smoking chimneys, plus a church with a bell tower.
  - a frozen pond with 3 skaters, a snowman, street lamps, string lights between houses, pine trees.
  - a small red steam train with lit carriages that circles the town, crosses a little bridge and puffs smoke.
- The town is fixed to the base and tilts with the globe. Nothing intersects, floats or sticks out of the glass.
- Use one fixed random seed, so the town and the snow are the same on every load.

SHAKE
- Grab the globe with the mouse or a finger and shake it. The globe follows the hand with weight, tilts and swings back upright like a spring when released. It never leaves the screen or goes through the table.
- At least 6,000 snowflakes with simple physics: they are thrown by the real speed of the shake, swirl in the water, stay inside the glass, then sink slowly and settle on the ground and roofs without passing through buildings. No flake may ever be outside the glass, even in the hardest shake. All of them settle within about 12 seconds after the shake stops.
- A harder shake gives a bigger storm. In a big storm the town lights flicker and go out, only the star on the tree keeps glowing, and Santa's tiny sleigh with reindeer flies one lap inside the globe through the snow. Then the windows come back one by one.
- Releasing the mouse outside the window also lets go of the globe. After the tab was hidden, continue calmly without a physics jump.
- Dragging the globe never moves the camera. Drag outside the globe to orbit the camera, wheel to zoom. The camera never goes through the glass.

SOUND
- Web Audio only: a music-box "Jingle Bells" that slows down as the snow settles and winds up again with a shake, plus a soft water swirl. Start after the first click or key press, in demo mode too. M mutes.

DEMO MODE
- When the address ends with ?demo=1, play this 20-second loop without a mouse: 0-3 s calm close view of the town through the glass, 3-6 s the camera pulls back to show the whole globe during a hard shake, 6-14 s a full storm with the lights out, Santa's lap and a slow camera orbit, 14-20 s the snow settles, the windows return one by one and the camera glides back to the exact start view.
- The loop has no visible jump: the train, skaters and camera are in their start positions at 20 s, and the settled snow blends into its start layout during the last second. Hide all text and the mouse cursor.
- The demo uses the same snow physics as the real shake, with a fixed 1/60 s step and the fixed seed, so it looks the same at any frame rate.
- For video recording: when the address ends with ?demo=1&capture=1, do not start the animation loop. Instead expose window.stepFrame(), which advances exactly 1/60 s, renders one frame and returns the time in seconds. Set preserveDrawingBuffer to true in this mode.

QUALITY
- Fill any window size, including square. Pixel ratio at most 2. Aim for 60 frames per second at 1080 x 1080 on an Apple Silicon laptop: instancing or points for snow, at most 6 real lights.
- Beauty comes first: it should look like an expensive handmade toy filmed up close with a macro lens, not a tech demo or a video game.
- Light: warm windows and firelight against cool blue night snow, soft shadows, filmic tone mapping, a gentle glow only on real lights. Snow must never burn out to flat white.
- Glass: thin, with a bright rim, soft reflections of the fireplace and a slight lens effect. It must never look milky, grey or opaque.
- Materials: wood with visible grain, brushed brass, soft sparkling snow, painted wood on the houses. Round or bevel the edges you see up close.
- Flakes: soft, different sizes, near ones larger and slightly blurred. Never square dots.
- The first frame must already be beautiful enough to be a poster.
- Only one small hint on screen: "Shake me".

BEFORE YOU FINISH
- If you can run a browser, open both modes at 1080 x 1080, take screenshots at 0, 5, 10 and 20 s of the demo, check the console, and do at least 3 rounds of fixing the weakest thing you see. If you cannot, re-read the whole file and trace load, shake, settle and demo.
- Then reply with how to use it, lines of code and anything that does not work. Be honest.
