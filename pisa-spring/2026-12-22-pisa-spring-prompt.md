# Pisa spring: вежа, яку не можна вирівняти (22.12)

Запуск: Claude Code у `~/zoyberg-work/pisa-spring/`, Opus 5.6, effort xhigh, соло (паралельно нічого не рендерити, Mac на зарядці).

## PROMPT (English, paste as is)

```
FOLDER: ~/zoyberg-work/pisa-spring/ (you are in it). First write `started.txt` with the time and the exact model name you run as. Work only in this folder (the one exception is the README row in step 3). Never touch processes you did not start. Never delete files: list throwaway files in `log.md` and leave them.
GIT: after each step `git -C .. add -- pisa-spring && git -C .. commit -m "pisa-spring: step N: <what>"`. The repo `.gitignore` is a whitelist for text files, so images, video and .blend stay out; check `git -C .. status` before each commit. Do not push.
TOOLS: Blender 5.3 at `/Applications/Blender.app/Contents/MacOS/Blender`, always headless (`-b`). Python outside Blender: `/opt/homebrew/bin/python3.12 -m venv .venv`, then `.venv/bin/pip install pillow numpy`. ffmpeg here has NO drawtext: draw text with Pillow, font `/System/Library/Fonts/Helvetica.ttc`. Wrap long runs in `caffeinate -i`. MacBook M1 Pro, 16 GB: one Cycles render at a time, Metal GPU. If `pgrep -fl Blender` shows another Blender, stop and tell me.
BLENDER 5.3 TRAPS: `action.fcurves` no longer exists, so key every frame with `keyframe_insert` and do not edit curves. Sky texture types are SINGLE_SCATTERING, MULTIPLE_SCATTERING, PREETHAM, HOSEK_WILKIE (no NISHITA). The EEVEE engine id is BLENDER_EEVEE.
HONESTY: everything is modelled by your code: no downloaded models, textures or HDRIs, no AI images or video. The wobble is an animated damped spring, not a physics simulation: never call it one. If you skip or simplify a step, say which one and why. All counts and times in `stats.md` come from your logs.

GOAL: one photoreal continuous shot, 13.5 s, 1080x1080, 24 fps, 324 frames, with sound. A crane carefully pulls the Leaning Tower of Pisa upright. It works. A calm second. The crane gives one extra tug, the sling slips, and the tower goes BOING like a door-stop spring, bells clanging, then settles back at exactly 3.97 degrees. The joke must be clear with no sound and no caption. Play it completely straight: real marble, real light, heavy crane, only the motion is absurd.

REFERENCES (look at all four first): `ref_hero.jpg` = proportions, light, side of the lean. `ref_front.jpg` = arcades and belfry. `ref_base.jpg` = marble, grey bands, sunken walkway and railing. `ref_square.jpg` = cathedral and lawn. Do not copy the crowd or the scaffolding.

### STEP 1: tower, set, stills, then STOP 1
1. Tower, in metres, built straight along +Z, axis at x=y=0, ground at z=0. Height H = 56. Ground storey about 11 m, diameter 15.5 m, 15 engaged columns with blind arches and diamond insets. Six open galleries of about 6.1 m, each with 30 free-standing columns, capitals, round arches, a cornice, and a real gap in front of the inner wall so the shadows are deep. Belfry about 8.4 m, narrower, with 12 columns, open arches and 7 visible bronze bells, railing and a small flag on top. Extend the wall 2 m below ground so the tilting base never shows a gap. Column totals must be 15 + 180 + 12 = 207: count them in code and log it.
2. Materials: weathered white marble, block joints, thin grey bands, rain streaks under cornices, warmer worn columns, slightly different tone and roughness per block. Bevel every edge that catches light.
3. Set: mown lawn with real blades near the camera, the sunken stone walkway (about 1 m deep, so the wall below ground still hides the gap) with its iron railing around the base, the cathedral behind on the left as a simpler mass with arcades, slightly soft, low roofs, cypresses and hills far away, blue sky with a few clouds. 6 to 10 tiny simple tourists far from the camera for scale.
4. Crane: yellow mobile crane standing on the lawn at the left (-X), outriggers down. Boom tip near (-30, 0, 72). A steel cable runs from the tip to a wide padded sling around the tower at z = 47. The lean goes to the right (+X), so the crane pulls left.
5. Camera: at -Y looking to +Y, about 120 m away, 50 mm on a 36 mm sensor, eye height 1.7 m, use vertical lens shift instead of tilting up, so the verticals stay honest. The boom tip and the whole tower must stay in frame at every angle from -5 to +10.84 degrees. The camera is locked off, with only a tiny shake for 0.4 s after the sling slips. One warm sun from the left front, soft sky fill.
Render 4 stills at 1080x1080: rest pose 3.97, upright 0, extreme +10.84, close-up of galleries 5 and 6 with the belfry.
SELF-CHECK for every stage: render 3 angles at 25 % size and compare with the references. List every mismatch, fix the worst one first. Then have a fresh subagent compare the old and the new frame without telling it which is which. Keep the new one only if it wins. Max 3 rounds per stage. In the last round ask the subagent to be a picky VFX supervisor and name the 3 things that most look like CG, and fix those.
STOP 1: show me the 4 stills, the column count, seconds per final-quality frame, and the time for 324 frames. Wait for my "так".

### STEP 2: motion, preview, then STOP 2
Use this function for the lean angle in degrees, + is to the right, t = (frame - 1) / 24:

    import math
    REST = 3.97; TUG = -5.0; T0 = 5.6
    def smooth(u):
        u = min(max(u, 0.0), 1.0); return u*u*(3 - 2*u)
    def lean(t):
        if t < 4.6:
            return REST * (1 - smooth((t - 0.5) / 2.8))
        if t < T0:
            return TUG * smooth((t - 4.6) / 1.0)
        d = t - T0; w = 2*math.pi*1.1; k = 0.085*w
        swing = (TUG - REST) * math.exp(-k*d) * (math.cos(w*d) + k/w*math.sin(w*d))
        return REST + swing * (1 - smooth((t - 11.6) / 0.6))
    def bend(t):
        return smooth((t - 4.6) / 0.6)
    def slope(u, t):
        g = 1 - bend(t) + bend(t) * (0.25 + 1.5*u)
        return REST + (lean(t) - REST) * g

Rig: an armature of 16 equal bones in a chain along Z, 3.5 m each. World slope of bone i about +Y is slope((i + 0.5)/16, t); its local rotation is that minus the slope of the bone below. Vertex weights by height only, blended linearly between the two nearest bone centres, so columns, bells and flag all follow. Result: rigid tilt while the crane pulls, a rubbery bend during the tug and the wobble, the base barely moves.
TEST before any render: on the evaluated mesh, measure the angle from the base centre to the top centre of the tower axis at frames 1, 92, 135, 146 and 324, compare with lean(t), log both. Allowed error 0.05 degrees. Frame 1 and frame 324 must both read 3.97.
Cable: attach it to the sling and recompute both ends every frame. It is taut until T0, then the sling opens, falls away from the tower, and swings from the boom tip as a damped pendulum. It never passes through the tower. The boom tip dips slightly under load and springs up at release.
Bells: they lag behind the tower and hit at the turning points of the wobble. About 10 simple birds leave the belfry at T0. A little marble dust falls from the cornices, no pieces break off. Tourists do not react until T0, then two of them step back.
Motion blur on, shutter 0.5.
Readout: small, bottom left, white Helvetica with a soft shadow: `LEAN 3.97°`, live from lean(t), always two decimals, drawn with Pillow after rendering. No other text, no logos, no end card.
Sound, synthesised with numpy (48 kHz, stereo, about -16 LUFS, no clipping): quiet square ambience; crane motor and slowly creaking stone during the pull; near silence at 3.3 to 4.6 s; a cable twang at T0; one deep comic spring BOING whose wobble follows the same 1.1 Hz and decay; clanging bells at the turning points, getting quieter; one last soft bell at 12.6 s.
Preview: all 324 frames in EEVEE at 540x540 with the readout and sound, `out/preview.mp4`. Look at a contact sheet of 24 frames and at every frame from 134 to 150. Check: the tower never leaves the frame, no gap at the base, no columns stretching apart, no cable through stone.
STOP 2: show me the preview, the contact sheet and the angle test. Wait for my "так".

### STEP 3: final
Render the 324 frames in Cycles on Metal at 1080x1080 to PNG in `frames/`, with denoising and a fixed seed, under `caffeinate -i`, resumable: skip frames that already exist. After the first 10 frames log the real time left; if it is over 6 hours, stop and propose what to lower. Check for flicker between neighbouring frames in the denoised marble.
Then assemble `out/pisa_spring_1x1.mp4` (H.264, yuv420p, crf 16, faststart, AAC 192k, no metadata), `out/still_1..3.png`, `stats.md` (model, lines of code, objects, vertices, columns, render time, session time) and `log.md`. Watch 12 frames of the final mp4 yourself before you say it is done. Add the row `| pisa-spring | Leaning Tower of Pisa on a spring |` with the folder name in backticks to the table in `../README.md`, then commit with `git -C .. add -- pisa-spring README.md`.
```
