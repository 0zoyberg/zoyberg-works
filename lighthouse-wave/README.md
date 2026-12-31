# Lighthouse and the wave: Claude chat vs Claude Code

An 11-second split-screen film. One prompt, one model (Claude Opus 5.6, effort High), two places: the normal Claude chat (left) and Claude Code in the terminal (right). Python in Blender 5.3 only. No footage, no AI video, no downloaded models.

- `2026-12-30-lighthouse-prompt.md`: the full prompt, the same for both
- `chat/scene.py`: the code from the chat
- `terminal/scene.py`: the code from Claude Code
- `build.py`: joins the halves, adds labels and makes the storm sound in code

## How fair is it
- One run each. This is an example, not a benchmark. Another run could look different.
- Both could render and check their own frames, so the chat did not work blind.
- Both got the same three reference pictures. They are not uploaded here.
- Both films were rendered on the same Mac (M1 Pro, 16 GB) with the code as written.

## Run it
```
cd chat      # or terminal
blender --background --factory-startup --python scene.py -- 1 264
cd ..
python build.py    # needs numpy, scipy, Pillow and ffmpeg
```
The video is in the [release](../../../releases/tag/lighthouse-wave).
