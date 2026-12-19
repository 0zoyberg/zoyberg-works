# «AI читає по губах»: Вілл Сміт і Кріс Рок, Оскар 2022. Промпт для Claude Code

Як запускати:
1. `~/zoyberg-work/lipread-oscars/`: Claude Code, модель **Fable 5.2**. Засічи старт, встав промпт нижче без змін. Кліп модель знайде й скачає сама (yt-dlp).
2. Наприкінці: `/cost` + загальний час. Готове відео: `out/lipread.mp4` (1920×1080, ~30 с, зі звуком на фіналі).
3. Далі я: текст поста (байтовий), реплай з промптом, GitHub.

Чесність: Claude знає цей момент із навчання, тож «сліпе» читання робить окремий субагент, який бачить лише кадри рота без контексту. У пості показуємо його справжній результат і % збігу з відомою фразою. Кадри Оскара під авторським правом (ризик зняття за скаргою, Михайло знає).

---

## PROMPT (English, paste as is)

You are building a short viral video: **"AI reads lips from a silent clip"**, on the 2022 Oscars moment (March 27, 2022, Dolby Theatre) when Will Smith walked on stage, slapped Chris Rock, returned to his seat and shouted at him. Everything is code you write and run on this Mac. Work ONLY inside the current folder (plus a temporary folder for step 3). Never kill or touch processes you did not start yourself. Your very first action: write the current date and time to `started.txt` (the total time in `stats.md` is counted from it).

### 0. Setup and proof of process
- Python: create a virtual env in this folder (`python3.12 -m venv .venv` or `python3.11`; MediaPipe often has no wheels for the newest Python, so if `pip install mediapipe` fails, use an older Python from Homebrew). Activate it and `pip install yt-dlp mediapipe opencv-python pillow numpy faster-whisper jiwer`. ffmpeg via Homebrew if missing.
- This folder is inside the git repo `~/zoyberg-work` (branch main, public on GitHub). Do NOT run `git init`. After every step commit ONLY this folder: `git -C .. add -- lipread-oscars && git -C .. commit -m "lipread-oscars: step N: <what>, <key numbers>"`. The repo's `.gitignore` lets through only text files (md, py, json, txt, log, csv, sh); check that `.venv/` is ignored before the first commit. Do not push.
- Keep `log.md`: local time, what you did, what broke, how you fixed it.

### 1. Get the clip
- Search: `yt-dlp "ytsearch10:Will Smith Chris Rock Oscars 2022 uncensored"`. The US broadcast muted the audio, so pick an UNCENSORED upload (international feed) where the shouted lines are audible, steady, as high resolution as possible, faces as large as possible. Download it as `src/clip.mp4`, write URL, title and resolution to `src/source.txt`.
- Cut one continuous segment from Rock's joke to the end of the shouted exchange (Smith walks up, slaps, returns to his seat; Rock reacts; Smith shouts from his seat twice; Rock answers). Target 25-35 s. Save `src/segment.mp4`, the same segment muted as `src/segment_silent.mp4`, and the original audio as `src/segment_audio.wav` (16 kHz mono).

### 2. Real face, lip and gaze tracking
- MediaPipe face landmarks on every frame with iris refinement (478 points per face: 468 face + 10 iris), up to 4 faces per frame. Use the Tasks API `FaceLandmarker` (download its `face_landmarker.task` model from Google's MediaPipe model storage) or the legacy `FaceMesh` with `refine_landmarks=True`, whichever works.
- Identify the two people per shot: Chris Rock is standing on stage at the microphone; Will Smith walks up, then sits in the front row. Assign stable IDs `ROCK` and `SMITH` across frames and across camera cuts (by position, size and shot), and look at a few frames to verify the assignment.
- Per frame and per person save to `data/track.json`: landmarks, face box, mouth-open ratio (inner lip distance / mouth width), lip contour points, eye-openness for both eyes, head yaw/pitch, and a gaze ray (iris centre offset inside the eye corners combined with head pose → a 2D ray in image space). If a face is smaller than ~80 px wide, still track it but mark `low_res: true`.
- `data/gaze.json`: per frame whether each person's gaze ray passes within the other person's face box (`looking_at`), plus cumulative seconds `SMITH→ROCK` and `ROCK→SMITH`.
- Export square 256 px mouth crops (mouth centred, a little chin and nose) per frame per person to `data/mouth/<ID>/`, and eye crops to `data/eyes/<ID>/`.

### 3. Blind lip reading (must be genuinely blind)
You already know this event, so you must NOT read the lips yourself, and nothing you pass on may reveal the event.
- Find speech segments: runs of frames where a person's mouth moves. For each segment make anonymised contact sheets: mouth crops only (no full face, no background, no text except a small timestamp under each frame), in time order, 6 frames per row, at most 36 frames per sheet.
- Copy the sheets to a neutral temporary folder, e.g. `/tmp/clips_<random>/seg01_sheet01.png`, so that neither the path nor the file names contain anything about the event or the people.
- Launch a **separate subagent** (Task/Agent tool) and give it ONLY the paths of those sheets and this instruction: "These are consecutive mouth crops of an English speaker filmed at about 30 fps, without audio. Track the mouth and jaw shapes frame by frame, map them to visemes, and output the most probable words for each segment with start/end timestamps and a confidence 0-100 for each word, as JSON. Do not guess who the speaker is." Tell it nothing else.
- Save its answer verbatim to `data/blind_read.json` (+ `data/blind_read.md`), then delete the temporary folder. This is what appears on screen as the AI's reading. Do not edit or improve it.

### 4. Score it against the real words
- Transcribe `segment_audio.wav` with faster-whisper (model `small` or `medium`, word timestamps) → `data/truth.json`. Sanity-check it (the known lines should appear); fix obvious transcription errors and note them in `log.md`.
- Word accuracy = 1 - WER (`jiwer`) between `blind_read` and `truth`, per segment and overall. Save `data/score.md`. Report honestly, whatever the number.
- On screen, mask profanity as `f***ing` / `s***`.

### 5. Render the video (`out/lipread.mp4`, 1920x1080, 30 fps, H.264 + AAC, 35-45 s)
UI references in this folder: `ref_ui_lipread_superior.jpg` (split layout, lip analysis panel), `ref_ui_facemesh_superior.jpg` (eyelid and lip zooms, live graphs), `ref_ui_gaze_mohsin.jpg` (gaze line between faces, eye-zoom insets). Match that feel, do not copy any logos or text from them.
Look: dark, clean "forensic lab" UI, white plus one accent colour (warm amber for gaze, red-orange for alerts), small monospace labels (Menlo: `/System/Library/Fonts/Menlo.ttc`), thin 1-2 px lines.
- **Left 62 %**: the SILENT clip; a small corner bracket tracking the current speaker's mouth; **gaze rays** from each tracked person's eyes as thin glowing amber lines, brighter with a small lock-on marker when the ray hits the other person's face; small eye-zoom insets lower-left; subtitles at the bottom from `blind_read.json`, each word fading in at its timestamp with its confidence as a small number under it.
- **Right 38 %** "LIP ANALYSIS" panel, all from real data:
  1. live mouth crop of the current speaker with the lip contour drawn over it;
  2. small live 3D face-mesh wireframe (dots and edges), rotating with the real head yaw;
  3. eyelid crop with an eye-openness graph;
  4. "MOUTH APERTURE" waveform scrolling in real time;
  5. current viseme label and "CONFIDENCE" %;
  6. "GAZE": who looks at whom now, and counters `SMITH → ROCK 0.0 s` / `ROCK → SMITH 0.0 s` from `gaze.json`;
  7. header `SIGNAL: VIDEO ONLY · AUDIO: NONE · MODEL: CLAUDE` and a frame counter.
- Timeline: 0-2 s title over the frozen first frame `NO AUDIO. ONLY LIPS.`; then the silent analysis of the whole segment with only a quiet low drone and soft UI ticks; then `AUDIO RESTORED` and the shouted exchange replays WITH the original audio while the AI's subtitle words turn green where they match `truth.json` and red where they do not; final card `WORD ACCURACY: NN %` (2 s).
- Also export `out/lipread_9x16.mp4` (1080x1920: clip on top, panel below) and 3 stills `out/still_*.png`.

### 6. Outputs and rules
- Scripts: `track.py`, `sheets.py`, `score.py`, `build_video.py`. Data: `data/*`. Video: `out/*`. Plus `log.md` and `stats.md` (source resolution, frames tracked, faces, speech segments, words read, word accuracy, time per step, total wall-clock time).
- Before the final render, render a 10 s preview and LOOK at 6 frames; fix overlaps, unreadable text, wrong IDs and tracking jumps. At least 2 review passes.
- If something fails, fix and rerun; do not stop on the first error.
