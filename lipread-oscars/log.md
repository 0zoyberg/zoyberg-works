# log: lipread-oscars

Local time: America/Toronto, 2026-12-19.

## Step 0: setup
- 12:27 Folder had only the prompt and 3 UI refs. Repo `~/zoyberg-work`, branch main, `.gitignore` is a whitelist and has `.venv/` (checked with `git check-ignore`).
- 12:28 Homebrew had only Python 3.15 (no MediaPipe wheels). Fix: `brew install python@3.12`, venv on 3.12.
- 12:30 `pip install yt-dlp mediapipe opencv-python pillow numpy faster-whisper jiwer` OK: mediapipe 1.5.0, opencv 5.1.0, numpy 2.5.5.
- Broke: Homebrew ffmpeg 9.0.1 has no `drawtext` filter. Fix: all text is drawn with Pillow.
- Broke: `faster-whisper` + new PyAV: `av.open() got an unexpected keyword argument 'metadata_errors'`. Fix: read the wav with the `wave` module and pass a float32 numpy array to `transcribe()`.

## Step 1: clip
- 12:28 `yt-dlp "ytsearch10:Will Smith Chris Rock Oscars 2022 uncensored"`: 10 results. Two 1080p uncensored candidates, both the same Australian Channel 7 feed:
  - Guardian News `myjEoDypUD8`: 1080p, 25 fps, "Clip courtesy" caption burnt in. Rejected.
  - SimonTime `Z8LtP1GsoeA`: 1080p, true 50 fps (mpdecimate: 300 unique frames in 6 s), no caption. Picked.
- 12:30 Quick whisper pass + ffmpeg scene detection on 60-130 s of the source to find the cut points. Camera cuts (source time): 80.76, 86.04, 96.86, 108.92, 111.16. Slap at about 84 s.
- 12:31 Segment = 80.30 -> 109.10 s (28.80 s, 1440 frames at 50 fps): last half second of Rock's medium shot after the joke, Smith walks up, slap, walks back, Rock reacts on the wide shot, Smith shouts twice from his seat (Rock answers off camera), first frames of Rock's wide shot.
- Decision: the joke itself is at ~66 s, so "joke to end of exchange" is 43 s and the final video would be ~60 s. The brief's hard limits are a 25-35 s segment and a 35-45 s video, so the segment starts at the end of the joke reaction. Budget: 2 s title + 28.8 s silent + 12 s replay + 2 s card = 44.8 s.
- Metadata stripped from all files (`-map_metadata -1`). Rejected candidate moved to Trash.
