# stats: lipread-oscars

2026-12-19, one run on this Mac.

| | |
|---|---|
| Source | YouTube `Z8LtP1GsoeA` (SimonTime, uncensored international feed), 1920x1080, 50 fps, 153.67 s |
| Segment | 80.30-109.10 s of the source = 28.80 s, 1440 frames at 50 fps |
| Frames tracked | 1440 scanned; a named face in 1176 of them (ROCK 542, SMITH 789 face-frames; both in frame for about 3 s) |
| Faces | 2 named (ROCK, SMITH) + 857 boxes of other people in the audience shot; 478 landmarks per face |
| Low-res faces (< 80 px) | ROCK 517 of 542 frames, SMITH 7 of 789 |
| No face lock | 264 frames (5.3 s): walk-up and slap, faces too small or turned away |
| Mouth / eye crops | 1331 + 1331 |
| Gaze | SMITH -> ROCK 12.06 s (0.10 s in frame, 11.96 s off-screen estimate); ROCK -> SMITH 2.96 s (0.26 s in frame, 2.70 s off-screen estimate) |
| Speech segments | 5 (SMITH 4, ROCK 1), 12 contact sheets, 339 mouth crops at 25 fps |
| Words read by the AI | 27 (+ 1 non-verbal remark), confidences 8-40 |
| Words in the real audio | 41 (Whisper medium.en, 3 fixes), 19 of them on camera |
| **Word accuracy, on-camera speech** | **0 %** (1 of 19 words right; WER 1.37, floored at 0) |
| Word accuracy, all audible words | 7 % (3 of 41; WER 0.93) |
| Video | `out/lipread.mp4` 1920x1080 and `out/lipread_9x16.mp4` 1080x1920, 30 fps, H.264 + AAC, 44.80 s, 1344 frames each |
| Stills | `out/still_1_lipread.png`, `out/still_2_gaze_lock.png`, `out/still_3_audio_check.png` |

## Time per step (local time, from file and commit times)

| step | what | from - to | minutes |
|---|---|---|---|
| 0 | setup (Python 3.12, venv, packages) | 12:27 - 12:30 | 3 |
| 1 | search, download, segment | 12:28 - 12:32 | 4 |
| 2 | tracking, IDs, gaze, crops (final run 85 s) | 12:32 - 12:44 | 12 |
| 3 | sheets, blind read (2 attempts, the first rejected) | 12:44 - 12:58 | 14 |
| 4 | truth, score (overlaps with step 3) | 12:50 - 12:58 | 8 |
| 5 | renderer, 2 preview passes, final render (63 s per format) | 12:45 - 13:06 | 21 |
| 6 | stats, log, commits | 13:06 - 13:09 | 3 |
| | **Total wall clock** | 12:27 - 13:09 | **42** |

Steps 3-5 ran partly in parallel, so the rows add up to more than the total.
