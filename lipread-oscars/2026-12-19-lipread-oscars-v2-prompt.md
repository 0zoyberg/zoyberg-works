# Lipread Oscars v2: новий монтаж (лише рендер, дані ті самі)

Запуск: Claude Code у `~/zoyberg-work/lipread-oscars/`, Fable 5.2. Трекінг і кліп не переробляються, тільки нове оформлення і звук.

## PROMPT (English, paste as is)

Re-edit the finished lip-reading video in this folder. Do NOT redo tracking, the clip or the blind reading: reuse `src/segment.mp4`, `src/segment_audio.wav`, `data/track.json`, `data/gaze.json`, `data/truth.json`. Write a new script `build_video_v2.py`; keep the old `build_video.py` and `out/lipread.mp4` untouched. Work only in this folder, never touch processes you did not start. Commit after each step: `git -C .. add -- lipread-oscars && git -C .. commit -m "lipread-oscars: v2 step N: <what>"`. Do not push. Add a "v2" section to `log.md`.

### Look: copy the style of the references, not the old video
Study `ref_ui_lipread_superior.jpg` and `ref_ui_bubo_duel.jpg` (layout and panel), `ref_ui_facemesh_superior.jpg` (face mesh on the face), `ref_ui_gaze_mohsin.jpg` (gaze line). The old video was too busy and too dark. The new one is clean and minimal:
- **Left 62 %: the clip, full height, nothing on it except:**
  1. thin white corner brackets (4 corners, 2 px) around the current speaker's face, moving smoothly (smooth the box over ~5 frames), shown only while that face is tracked;
  2. **gaze lines that start exactly at the pupils**: one thin amber line (2 px, slight glow) from EACH pupil centre (iris landmarks: centre of 468-472 and of 473-477, in frame pixels) along that person's gaze direction, both lines ending at the same target point: the other person's eye midpoint when both faces are in frame, otherwise where the gaze ray leaves the frame. A tiny amber dot at each pupil and at the target, no arrowheads, no text labels. Before rendering, draw the pupil points on 5 frames and LOOK: the lines must visibly come out of the eyes;
  3. a subtle face mesh (dots only, white, 25 % opacity) on the speaker's face during close-ups (face wider than 200 px), like `ref_ui_facemesh_superior.jpg`;
  4. one small eye zoom inset in the lower-left corner (thin white border, no label) of the current speaker's eyes, only while tracked;
  5. subtitles bottom centre, exactly like the references: a small black rounded box, white text (bold sans, e.g. `/System/Library/Fonts/Helvetica.ttc`), the word being spoken right now in orange-red. The words are the REAL words from `data/truth.json` (profanity masked: `f***ing`, `s***`), each word appearing in sync with the voice.
- **Right 38 %: a WHITE panel** (off-white `#F4F2EE` background, black text, one accent `#E8452C`), like the references:
  1. top row: `LIP ANALYSIS` (small bold caps), a small red tag with the speaker's name (`SMITH` / `ROCK`), and on the right a small `CONFIDENCE 00.0 %` value that moves with the real mouth-tracking quality (landmark stability, not invented);
  2. a face close-up of the current speaker (crop around the face, not only the mouth) with a thin red lip contour, updating live;
  3. `MOUTH CONTOUR`: black line graph of the real mouth-open ratio, scrolling, with a thin red playhead line;
  4. `ACTIVE WORD`: the current word, large, red (from `truth.json`);
  5. `AUDIO`: small black waveform of the real audio, scrolling with the same playhead.
  Small grey labels above each block, lots of white space, thin grey divider lines.
- **Remove completely**: the title card, the end card with the accuracy number, the scanning tile box, all "NO FACE LOCK / NO SIGNAL / OFF-SCREEN / LOCK" texts, frame counters, the bottom timeline bars, the per-word confidence numbers, the green/red word colouring, the dark theme. When no face is tracked (the walk-up and the slap), the clip just plays clean and the panel shows the last valid face close-up dimmed to 40 %, with its graphs flat.

### Sound
- Voice: the ORIGINAL voices cut from `src/segment_audio.wav`, placed exactly where they happen (Smith's "Keep my wife's name…" lines, Rock's lines), using the word times in `truth.json` with 0.15 s padding and 0.05 s fades. Between the lines the original audio is lowered by 14 dB (keep the room, not silence). Normalise speech to about -16 LUFS.
- Music: a light, calm, royalty-free instrumental (soft piano or ambient pad, no drums, no vocals). Use a track whose licence allows free use on social media without attribution requirements that we cannot meet (e.g. CC0 / Pixabay Content License); write its title, author, URL and licence to `music_credit.txt`. Music at about -24 LUFS under the voice, ducked another 6 dB while someone speaks, 1 s fade-in, 1.5 s fade-out.
- No synthetic drones, ticks or bleeps.

### Output
- `out/lipread_v2.mp4` (1920x1080, 30 fps, H.264 yuv420p + AAC 48 kHz, length = the segment, about 29 s) and `out/lipread_v2_9x16.mp4` (1080x1920: clip on top with the same overlays, the white panel below, all text scaled for a phone).
- 4 stills `out/v2_still_*.png`: the slap, Smith's close-up while shouting (gaze lines visible), Rock on stage, the panel during an active word.
- Review: render a 10 s preview first and LOOK at 6 frames: gaze lines start at the pupils, nothing overlaps, subtitles are in sync with the voice, the panel matches the references. Fix and check again before the final render. Listen check: measure loudness of voice and music with ffmpeg `ebur128` and note the numbers in `log.md`.
