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

## Step 2: tracking
- 12:33 Probe: FaceLandmarker on the full 1080p frame finds nothing in the stage shots (faces 65-180 px wide are too small for the short-range detector). On 2x upscaled tiles it finds them. Fix: `track.py` scans the frame in overlapping tiles (2x, plus 3x in wide shots) to find faces, then follows each face in its own 384 px ROI (IMAGE mode, per frame), landmarks mapped back to frame pixels.
- Shot detection by thumbnail difference: cuts at frames 23, 287, 828, 1431 (matches ffmpeg scene detection).
- Shot 1 (frames 23-286, Smith walks up, slap): Smith has his back to the camera and Rock's face is about 25 px wide. 4x-6x upscaling only gave false positives, so there is no face track in this shot. Not faked.
- 12:36 First run: in the wide shot Rock was labelled SMITH (he shifts about 176 px, my "stationary" limit was 160) and the 9-frame Rock track at the end was dropped by the 12-frame minimum. Fix: walker = x-range >= 400 px -> SMITH, the longest still face in the upper half -> ROCK, minimum track length 5 frames.
- 12:39 Looked at 6 debug frames (`data/debug/`): ROCK and SMITH boxes are on the right people in every shot, the woman next to Smith and the audience are OTHER.
- Result: 1440 frames, ROCK 542 frames (517 low_res, face 62-72 px), SMITH 789 frames (7 low_res), 857 other-face boxes, 1331 mouth + 1331 eye crops. 86 s.
- Gaze: the two are in the same frame only for ~3 s (Smith walking away). For the rest the other person is off screen, so a literal "ray through the other's face box" test is impossible. `gaze.json` has three modes, each frame is labelled: `in_frame` (literal ray-box test), `last_seen` (ray points at where the other left the frame), `eyeline` (ray points along the Smith-Rock axis measured in the wide shot, refined to the person's own fixation direction). The last two are estimates. First attempt used the wide-shot axis directly with 25 deg tolerance and gave SMITH->ROCK 0.6 s: the seat camera sees his stare 31 deg steeper than the wide-shot axis. Fixed by the fixation refinement, tolerance 30 deg.
- Totals: SMITH->ROCK 12.06 s (11.96 eyeline + 0.10 in frame), ROCK->SMITH 2.96 s (0.26 in frame, 2.26 last seen, 0.44 eyeline; 2.48 s of it on a low-res face).

## Step 3: blind lip reading
- 12:47 `sheets.py`: speech segment = mouth-open range over a 0.4 s window > 0.15, gaps < 0.5 s merged, minimum 0.35 s. 5 segments (seg01 SMITH 6.44-7.14, seg02 ROCK 6.70-11.62 low-res, seg03 SMITH 16.56-17.16, seg04 SMITH 19.00-20.20, seg05 SMITH 21.08-27.20), 12 sheets, 339 crops at 25 fps (every 2nd frame of 50). Crops: mouth only, outside the face oval greyed out, only a timestamp under each frame. Copied to a neutral folder `.../scratchpad/clips_<random>/segNN_sheetMM.png` (session scratch folder instead of /tmp, same idea: nothing in the path names the event).
- 12:49 Attempt 1: Agent tool, general-purpose subagent, prompt = the instruction + 12 paths, nothing else. **Rejected.** The subagent itself reported that its spawn context contained the project brief (the app copies the coordinator's brief into every subagent as background), so it knew the event. Its answer is kept verbatim in `data/blind_read_attempt1_contaminated.md` and is not used anywhere.
- 12:55 Checked with a neutral probe subagent ("what is in your starting context?"): confirmed, every Agent-tool subagent in this app gets the brief. So the Agent tool cannot give a blind reader here.
- 12:56 Tried headless `claude -p` from the neutral folder: not authenticated on this Mac ("login reached its time limit"). Not usable without the user.
- 12:58 Attempt 2: a separate fresh session (start_session, context "fresh": it only gets my prompt and a neutral background line). Prompt = the same instruction + 12 paths. Background = "use only these twelve images, open nothing else, skip session-start routines, answer with JSON, write no files". Before starting it I grepped the vault's handoff, STATUS, CLAUDE.md, daily notes and the memory folder for the event: no mentions.
