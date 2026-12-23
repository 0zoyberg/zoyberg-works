# pisa-spring stats

All numbers come from the logs in `logs/`.

| | |
|---|---|
| Model | Claude Opus 5.6 (claude-opus-5-6) |
| Lines of code | 3,036 (Python and shell in `src/`, check scripts included, `test/` not) |
| Objects in the final scene | 1,041 |
| Vertices | 1,634,874 unique; 31,361,761 with the instanced grass (set only, no birds or dust) |
| Columns | 207 (15 + 180 + 12) |
| Bells, tourists, birds, dust puffs | 7, 8, 10, 224 |
| Final render | 360 frames, 1080x1080, Cycles on Metal, up to 128 samples, denoised, fixed seed |
| Final render time | 1.98 h from start to end; 19.8 s per frame on average (16.0 to 35.8) |
| Preview render time | 8.6 min for 444 EEVEE frames (84 of them rendered twice) |
| Session time | 3.71 h by the clock, 18:49 to 22:31, waiting for approvals included |
| Sound | -16.0 LUFS, true peak -1.9 dBFS |
