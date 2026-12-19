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
- 12:57 Attempt 2 finished (the session ran about 2 min). Checked its transcript before accepting it: the first message it received was my prompt (2046 chars) and contains none of "Oscar", "Smith", "Rock", "slap", "2022", "lipread"; its only file accesses were 12 reads of the 12 sheets; no searches, no other files. The vault files that a session in this app loads on its own (CLAUDE.md, memory index, handoff) were grepped beforehand: no mention of the event. Accepted. I did not send it a follow-up "what else was in your context" question, so the proof is the transcript check, not its own statement.
- 12:57 Saved the answer verbatim: `data/blind_read.md` (the whole answer) and `data/blind_read.json` (its JSON block, byte for byte). Nothing edited. Attempt 1 kept separately as `data/blind_read_attempt1_contaminated.md`, never used on screen or in the score.
- 12:58 Temp folder with the sheets deleted (plus my layout-test folder with attempt-1 numbers).
- Note: clock times of the 12:49-12:58 entries are approximate (written from memory); the file times are the reference.

## Step 4: truth and score
- 12:50 `score.py`: faster-whisper. PyAV decode failed (`av.open() got an unexpected keyword argument 'metadata_errors'`), fix: read the 16 kHz wav with `wave` and pass a numpy array. `small.en` missed the first shout completely, switched to `medium.en` (int8, CPU): 41 words, all 8 utterances.
- 12:52 Sanity check by ear against the known wording. Fixed in code, listed in `truth.json`: "Janger." -> "Jane joke."; tokens "G" + ".I." merged to "G.I."; timing of the first "Oh wow," (whisper put both words on one timestamp). No other word changed.
- 12:53 Each truth word gets `on_camera` = the speaker's face is tracked for at least half of the word. 19 of 41 words are on camera. Off camera: the first "Keep my wife's name..." (the camera stays on Rock on stage while Smith shouts from his seat), "Wow dude", "It was a G.I. Jane joke", "I'm going to, okay?".
- 12:58 Real score. On-camera: 1 hit ("my"), 18 substitutions, 8 insertions over 19 reference words: WER 1.37, so 1 - WER is negative and the word accuracy is **0 %** (floored). Strict, all 41 audible words: 3 hits, **7 %**. Reported as is.
- 12:58 `(smile/laugh)` in the reading is a remark, not a word: shown on screen in grey, left out of the WER. It would only have added one more insertion, the headline stays 0 % either way. `blind_read.json` itself untouched.
- Why so low, as far as the data shows: Rock's face is 65 px wide in his only on-camera sentence (crops are 4x upscales of about 40 px of mouth), and Smith's on-camera line is shouted with the jaw wide open for most of it, so the sheets show mostly one open-mouth shape. The reader's own confidences were 8-40.

## Step 5: video
- 12:45-12:55 `build_video.py` written while the blind read ran (layout tested with attempt-1 data only, those numbers were never reported). ffmpeg here has no `drawtext`, so all text is drawn with Pillow (Menlo) in one pass per frame; frames piped raw to libx264. Sound: synthesized drone + ticks for the silent part, original audio for the replay, mixed in numpy.
- Timeline: title 2.0 s, silent analysis 28.8 s (whole segment), AUDIO RESTORED 0.8 s, replay of 17.3-28.5 s with sound 11.2 s, card 2.0 s = 44.8 s.
- 12:59 Preview 1 (10 s, both formats), looked at 6 frames of each. Found: (1) small labels over the picture hard to read on bright stage background, (2) title text fights with the face behind it, (3) 9x16: all panel text too small for a phone, (4) card: long lines run off the 9x16 frame, "0 %" with a gap, (5) the reading's `(smile/laugh)` was coloured red like a wrong word. IDs correct in every shot, gaze ray and lock marker correct.
- 13:00 Tracking jump check in numbers: frame-to-frame face-centre move, median 1.6 % (SMITH) and 0.6 % (ROCK) of face width, worst 24 % during Smith's fast walk (real motion, not an ID swap). Holes inside a shot: SMITH frames 469-470 (2 frames), ROCK 296-326 (he turns away, face lost for 0.6 s). Fix for display only: hold the last data over holes of up to 3 frames so the overlay does not flicker; the 0.6 s hole stays an honest "no lock". `track.json` not changed.
- 13:01 Fixes: dark plates behind labels, dark band behind the title, font scale 1.3 for the 9x16 layout with a re-spaced panel, wrapped card lines, grey for non-verbal remarks, red number on the card when accuracy is under 20 %.
- 13:02 Preview 2, 6 frames of each format again. Found: in 9x16 the box titles ("MOUTH CROP / LIP CONTOUR" + "TARGET ROCK") overlapped. Fix: short titles when both do not fit. Everything else clean.
- 13:03 Final render. First pass had 1340 video frames instead of 1344 (ffmpeg `-shortest` cut the tail to the audio length). Removed the flag, rendered again: 1344 frames, 44.80 s both files.
- 13:06 Checked the finished files, not the previews: ffprobe (1920x1080 and 1080x1920, 30 fps, H.264 + AAC 44.1 kHz stereo, 44.80 s), frames pulled at 31.2 s and 36.0 s (16x9) and 31.2 s and 20.0 s (9x16) look right; volume: silent part mean -30 dB (drone and ticks only), replay mean -21.5 dB, peak -3.5 dB, so the original sound is there and not clipping. Still 2 is the frame where both are on stage and the in-frame gaze lock is on (segment frame 293).
- 13:06 Preview folder moved to the Trash.

## Step 6: outputs
- 13:08 `stats.md` written. Not pushed.

## What is not what the brief asked, and why
- The segment starts at the end of the joke reaction, not at the joke: with the joke the continuous segment is 43 s and the video would be about 60 s (limit 45 s).
- The walk-up and the slap (segment 0.46-5.74 s) have no face track: the faces are under ~34 px or turned away, MediaPipe finds only false positives even at 6x. Shown as "NO FACE LOCK", nothing invented.
- SMITH and ROCK share a frame for about 3 s only. Gaze "looking at" while the other is off screen is an estimate (ray toward the other person's last seen position / the stage-seat axis), marked `mode` in `gaze.json` and "OFF-SCREEN" on screen.
- The replay covers 17.3-28.5 s of the segment (Smith's on-camera lines), not the first shout, which happens off camera and cannot be lip-read.
- The blind reader was a separate fresh session, not an Agent-tool subagent (those are not blind in this app, see step 3).
