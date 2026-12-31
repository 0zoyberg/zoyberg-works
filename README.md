# Zoyberg works

Claude Code builds objects, buildings and creatures in Blender 3D. One folder per work.

Each folder keeps the proof of process:
- the prompt Claude got (`*-prompt.md`)
- the Python/Blender scripts it wrote
- `events.json`, `stats.md` and logs (real counts, accuracy, timings)
- sources and credits for reference photos

Heavy files (final `.mp4` and `.blend`) are attached to the [Releases](../../releases) of this repo, one release per work.

## Works
| Folder | What |
|---|---|
| `smilodon-fable`, `smilodon-opus`, `smilodon-montazh` | Smilodon: skull to living cat, model duel |
| `archelon-fable`, `archelon-opus`, `archelon-montazh` | Archelon: skeleton to living turtle, model duel |
| `liberty-fable`, `liberty-opus`, `liberty-montazh` | Statue of Liberty, model duel |
| `colosseum-v2-fable` | Colosseum replay |
| `colosseum-quake` | Colosseum 1349 earthquake, 171 simulations |
| `pharos-*` | Lighthouse of Alexandria |
| `kraken-fable` | Kraken |
| `world-turtle*` | World Turtle |
| `ebbets-field` | Ebbets Field, "then and now" series |
| `coffee-walk` | Why coffee spills, 127 Mantaflow simulations |
| `pisa-spring` | Leaning Tower of Pisa on a spring |
| `snow-globe-opus`, `snow-globe-fable` | Interactive Christmas snow globe, one index.html each (Three.js). Same prompt; Fable also got the Opus video as a reference midway. Open index.html in Chrome and shake it |
| `platform-934-mini-opus` | King's Cross and Platform 9¾ as a miniature on a Christmas table: one 15 s shot, Blender Python only, Claude Opus 5.6. The full prompt is `2026-12-24-platform-934-mini-prompt.md`. Reference photos are credited in `refs/CREDITS.md`, not uploaded |
| `ice-palace-1885` | A firework freezes into 7,729 ice blocks and builds the Montreal ice palace of 1885: 10 s film, Blender Python only, Claude Opus 5.6. Prompt, code and every round are in the folder |
| `fridge-307` | A cat steals ham from a fridge at 3:07 am: 10.75 s film, Blender Python only, Claude Opus 5.6. All prompts and the critic's rounds are in the folder |
| `bridge-guard` | Four AIs on an emergency call watch the real 1940 Tacoma Narrows Bridge film. Scripted reactions, 48 s, Python + ffmpeg, no 3D. Prompt and code are in the folder |
| `montazh-kit` | Editing and sound scripts shared by all works |
| `coventry-hud` | Coventry Cathedral ruins, bombed in 1940: stained glass, oak doors and a 2,343-slate roof added inside a real 27 s video. Python and Blender only, no video model, Claude Opus 5.6. The doors and roof are a concept. The reusable prompt is `2026-12-29-coventry-hud-prompt.md` |
| `demolition-2026` | Four towers shaped like 2026, only the 6 is demolished and a 7 is left: 15 s New Year film, Blender Python only, Claude Opus 5.6. Prompt, grey test, code and sound are in the folder |
| `lighthouse-wave` | A lighthouse and a 60 m wave, 11 s split screen: the same prompt in Claude chat and in Claude Code, both Claude Opus 5.6. Blender Python only, one run each. Prompt and both scripts are in the folder |
