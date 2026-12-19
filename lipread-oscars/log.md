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

# v2: clean re-edit (19.12, about 14:42-15:00; step times are approximate, file times are the reference)

Brief: `2026-12-19-lipread-oscars-v2-prompt.md`. New script `build_video_v2.py`; `build_video.py`, `out/lipread.mp4`, tracking, clip and blind reading untouched. Reused as they are: `src/segment.mp4`, `data/track.json`, `data/gaze.json`, `data/truth.json`. Not pushed.

## v2 step 1: script, music, previews
- 14:42 Read the 4 references. Layout taken from `ref_ui_lipread_superior.jpg` / `ref_ui_bubo_duel.jpg`: clip left, off-white panel right (title + red tag + confidence, face close-up with red lip contour, black mouth graph with red playhead, big red word, black waveform), subtitle = small black rounded box, white bold text, current word orange-red. Mesh = faint white dots (`ref_ui_facemesh_superior.jpg`), gaze = thin amber line from the eye (`ref_ui_gaze_mohsin.jpg`).
- 14:44 Pupil check before any render: pupil = mean of iris landmarks 468-472 and 473-477 from `track.json`. Drew both points on 5 frames (f10 ROCK, f300 SMITH, f600 ROCK, f900 SMITH, f1250 SMITH) and looked: every point sits on the iris, also on the 65 px face. Repeatable with `--pupil-check`.
- 14:47 Music. Pixabay answers 403 to a plain download (needs a browser session), so not used. OpenGameArt, CC0 filter, direct file links, no account: took "Vaporware" by The Cynic Project (CC0 1.0, uploaded 2019). Checked the first 40 s instead of trusting the tags: spectrogram is harmonic only, energy above 5 kHz is 0.3 % of the total, the only sharp onsets are the chord changes every 3.3 s. So pads + piano, no drums, no vocals. Used 1.0-29.8 s of the track, metadata removed, `src/music_vaporware_cc0_32s.flac`. Details in `music_credit.txt`. The second candidate ("First Light Particles", CC0, 2025) was dropped: newer upload, author less traceable.
- 14:52 `build_video_v2.py`. One pass over the source renders both formats from the same decoded frame; text with Pillow (Helvetica Bold), lines with OpenCV sub-pixel AA, frames piped to libx264. 864 output frames = every source frame at t = i/30 (50 fps source).
- How each item is done:
  - Clip: the left 62 % is 1190x1080, so the 16:9 source is cropped to that window, not squeezed. The window follows the people (midpoint of SMITH and ROCK when both fit, else the speaker), fixed per shot when they hardly move, slow pan (1.2 s smoothing, twice) in the wide shot where SMITH walks off. Walk-up and slap have no face track: fixed window, centre x = 975, checked on 8 frames that both men stay inside.
  - Brackets: 2 px white, around the speaker's face box (box averaged over 9 source frames = about 5 output frames), 0.2 s fade when the lock comes or goes inside a shot, no fade over a cut.
  - Gaze: one amber line from each pupil to one common point, small dot on each pupil and on the end point, soft glow, no arrow, no label. End point = the other person's eye midpoint only when `gaze.json` says this person really looks at the other face in the frame; otherwise the point where the gaze ray leaves the visible picture. Direction = `track.json` gaze, averaged over 0.3 s.
  - Mesh: 468 white dots at 25 %, speaker only, face wider than 200 px (so only SMITH's close-up).
  - Eye inset: lower-left, thin white border, no label, speaker's eyes, same fade as the brackets. In 9x16 it sits just above the subtitle row because both do not fit side by side.
  - Subtitles: words and times from `truth.json`, `f***ing` and `s***` masked, lines of at most 26 characters (12 lines), current word highlighted from its start time.
  - Panel: tag = who is speaking now (from `truth.json`); face close-up 2.2 x face width with the outer-lip contour; MOUTH CONTOUR = `mouth_open` from `track.json` of the speaker, 6 s window, playhead at 20 %; ACTIVE WORD from `truth.json`; AUDIO = peak envelope of the real audio, same window and playhead.
  - CONFIDENCE is measured, not invented: jitter = mean over the 40 lip landmarks of |p(t) - (p(t-1)+p(t+1))/2| after removing the common shift, divided by face width; confidence = 100 * exp(-jitter / 0.012), averaged over 0.3 s, shown 10 times a second. The constant 0.012 only sets the scale. Result: ROCK 81-93 % (5th-95th percentile), SMITH 74-97 %, lowest while SMITH shouts with the jaw moving fast. No lock = `00.0 %` in grey.
  - No lock on the speaker: clip plays clean (brackets, mesh, inset off), panel shows that speaker's last valid close-up at 40 %, mouth graph flat.
- 14:55 Preview pass 1 (17-27 s, both formats), looked at 6 frames of each. Gaze lines start on the pupils. Found: big word showed `G.I` without the last dot; 9x16 labels too small for a phone (16 px). Fixed: `G.I.` keeps its dots; 9x16 title 36 px, labels 21 px, tag 22 px.
- 14:56 Preview pass 2 (0-17 s), 9 frames. Found three things. (1) At 5.74-5.92 s the panel showed SMITH's face under the ROCK tag: the ROCK track has 9 frames (287-295) right after the cut where SMITH walks in front of him. Fix for display only: a lock shorter than 0.3 s is ignored (`track.json` not changed). (2) SMITH's "last valid" close-up was a fragment at the frame edge (he is leaving the frame); now a close-up is kept only if the whole crop is inside the frame. (3) "Oh wow," came up 0.1 s before the slap lands: Whisper starts "Oh" (prob 0.13) at 4.00 s, on the slap sound itself (audio peak at 4.02 s); the voice starts at 4.10 s in the envelope. Display start of that one word moved to 4.10 s.
- 14:57 Preview pass 3 (3.5-15.5 s), 4 frames of 16x9 and 3 of 9x16: all three fixed, nothing overlaps, slap frame is clean.
- Also display-only: the off-camera "Keep" has zero length in `truth.json` (14.00-14.00); the shout starts at 13.82 s in the envelope, used for the highlight and for the voice cut.
- 14:58 Commit `6cceb0e`.

## v2 step 2: final render, sound, checks
- 14:59 `--final`: 45 s for both files and 4 stills.
- Sound, built in numpy, no synthetic sounds at all:
  - Voice = the clip's own audio track from `src/segment.mp4` (44.1 kHz stereo). `src/segment_audio.wav` is the 16 kHz mono copy made for Whisper: same sound (correlation 1.000, offset 0 ms), but half the bandwidth, so the full track is used for quality.
  - 6 voice regions = utterances from `truth.json` +- 0.15 s, 0.05 s raised-cosine fades: 3.95-5.55, 6.49-7.23, 8.95-11.71, 13.67-16.87, 17.71-18.99, 19.31-28.57 s. Outside them the original audio is 14 dB lower (room stays). The slap (4.02 s) falls inside the first region, so it is at full level.
  - Speech normalised: -18.4 -> -16.0 LUFS (+2.4 dB), look-ahead limiter at -1.5 dBFS.
  - Music -24.0 LUFS before ducking, 6 dB lower under the voice regions (0.25 s ramps), 1 s fade-in, 1.5 s fade-out.
- Loudness, ffmpeg `ebur128` (also in `data/v2_loudness.json`):
  | what | integrated | true peak |
  |---|---|---|
  | voice stem | -16.0 LUFS (LRA 5.9) | -1.5 dBFS |
  | music before ducking | -24.0 LUFS | -9.1 dBFS |
  | music as mixed (ducked, faded) | -27.4 LUFS | -10.9 dBFS |
  | final mix, measured on both mp4 files | -16.8 LUFS (LRA 5.1) | -1.4 dBFS |
  The mix reads lower than the voice stem only because music fills the pauses and more quiet blocks pass the meter's gate.
  By window: SMITH's on-camera line 22.0-27.0 s voice -17.9, music under it -30.1 LUFS; ROCK's line 9.0-11.6 s voice -14.4 LUFS; pause 11.9-13.5 s room -33.9, music -26.0 LUFS.
- This is a measurement, not a listening test: I cannot hear the file. Worth one listen for taste (music choice, level of the slap).
- Checked the finished files, not the previews: ffprobe 1920x1080 and 1080x1920, 30 fps, H.264 yuv420p + AAC 48 kHz stereo, 864 frames, 28.80 s each. Voice in the final file against the source: offset 0.0 ms in two windows (corr 0.985 and 0.953), so the subtitles, which use the same time base, are in sync. Frames pulled from both mp4 files at 0.3, 4.0, 10.2, 12.5, 14.5, 16.2, 23.4, 27.5, 28.0 s: correct.
- Stills (taken from the final render, lossless): `out/v2_still_1_slap.png` (4.00 s), `v2_still_2_smith_close.png` (23.40 s, gaze lines), `v2_still_3_rock_stage.png` (10.20 s), `v2_still_4_panel_word.png` (25.70 s).
- Preview and stem files in `cache/v2/` and the downloaded originals moved to the Trash.

## v2: where it differs from the brief, and why
- Voice source is the audio track of `src/segment.mp4`, not `src/segment_audio.wav` (same recording, the wav is 16 kHz mono).
- The gaze lines end on the other person's eyes only when the data says this person looks at them; two people in one frame is not enough. In this clip that is 0.1 s for SMITH and never visible for ROCK, so in practice every line runs to the edge of the picture.
- ROCK has almost no gaze lines: on stage he faces the camera, the in-image part of his gaze is under 0.15 (median 0.13) and its direction flips between left and right. Lines are drawn only above 0.15-0.25. SMITH has them in all 791 frames.
- "Graphs flat" without a lock: the MOUTH CONTOUR graph is flat. The AUDIO waveform keeps running, because the audio is real also when no face is tracked (slap, off-camera shout).
- Three speaker-off-camera stretches inside SMITH's close-up (ROCK talks, 17.8-19.2, 20.1-22.0, 27.1-28.6 s): the brackets, mesh and inset leave SMITH and the panel shows ROCK's last close-up dimmed, as the brief defines "current speaker". SMITH's gaze lines stay.
- `truth.json` itself is unchanged; two display times differ from it ("Oh" 4.00 -> 4.10 s, off-camera "Keep" 14.00 -> 13.82 s).

## v2 step 4: changes after Mykhailo's review (19.12, about 16:50-17:05)
Same data, no re-tracking, sound untouched. Preview of the whole clip, 4 frames looked at before the final render (Rock on stage 10.2 s, Smith close-up 23.4 s, Rock off camera 20.5 s, 9x16 bottom 20.5 / 25.7 / 28.0 s), plus a zoom on the typing and on the small-face mesh. PASS.
1. Panel stays on SMITH while ROCK speaks off camera (`KEEP_PANEL_ON`). Rule per utterance: the speaker is not tracked at all during the line and the other person is tracked for at least 90 % of it. Three lines: 17.86-18.84, 20.04-21.88, 26.88-28.42 s. Tag, close-up, brackets, mesh, inset and MOUTH CONTOUR stay on SMITH from the cut at 16.56 s to 28.62 s. This replaces the fourth point of the list above.
   - ROCK's words in these three lines are in the subtitles (and the transcript) but not in ACTIVE WORD: the panel reads SMITH's lips and these words do not come from them.
   - The mirror case is unchanged: SMITH shouts off camera over ROCK's stage shot (13.8-16.6 s), panel shows SMITH's last close-up dimmed.
2. Words type in letter by letter over their first 0.12 s (`TYPE_IN`), in the subtitles, in ACTIVE WORD and in the current transcript line. The subtitle box keeps the full width of its line from the first letter, so the text does not jump sideways.
3. Face mesh on every tracked face wider than 80 px (`MESH_MIN_FW`), dot radius = close-up radius x face width / 291 px, not below 0.4 px, 25 % white, 0.2 s ramps. New: SMITH walking back to his seat (5.7-9.5 s, 80-131 px) and ROCK in the first 0.46 s (178 px). ROCK on stage is 62-71 px wide, under the 80 px limit: no mesh there.
4. 9x16: `TRANSCRIPT` block under AUDIO, last 3 spoken lines (one line per utterance, 27 px), earlier ones black, the current one red, profanity masked. To make room the AUDIO graph went from 116 to 96 px high.
Final render 17:01: both files 28.80 s, 864 frames, H.264 yuv420p + AAC 48 kHz; mix -16.8 LUFS, LRA 5.1, peak -1.4 dBFS (same as step 2). Frames pulled back from both final files: correct.

## v2 step 5: mesh limit 80 -> 60 px (19.12, about 17:15-17:22)
Mykhailo's decision after step 4. `MESH_MIN_FW = 60`: ROCK on stage (62-71 px wide, 6.54-16.56 s) now has the mesh too; dot radius there is the 0.4 px floor. Looked at his face at 4x in both formats before the render: separate dots, denser around the eyes and mouth, PASS. The mesh follows the tracked face, not the speaker, so it stays on ROCK also while SMITH shouts off camera (13.8-16.6 s, no brackets there). Nothing else changed. Final render 17:20: both files 28.80 s, 864 frames, mix -16.8 LUFS, LRA 5.1, peak -1.4 dBFS.

# v3: hook re-cut (19.12, from about 17:25; commit times are the reference, the clock was not read while working)
New brief from Mykhailo (hook, panel follows the speaker, readable gaze lines, emphasis on SMITH's line, loop). New script `build_video_v3.py` (copy of v2 with the changes below); `build_video_v2.py` and `out/lipread_v2*.mp4` are not touched. Same data, no re-tracking. Outputs: `out/lipread_v3.mp4`, `out/lipread_v3_9x16.mp4`, 6 stills `out/v3_still_*.png`, numbers in `data/v3_loudness.json`.

## What changed
1. Hook. The video opens on SMITH's "Yes." (source 19.22-19.94 s, 22 frames): open mouth, gaze lines and the SMITH tag from frame 0. Cut in the pause after "Wow dude." (ends 18.84) and before "It was" (starts 20.04), so no word is cut. Then one cut back to the walk-up at the camera cut (source 0.46 s). The 0.46 s of ROCK before that cut is dropped (it would be a second cut 0.5 s after the first one).
2. Panel follows the voice again (`KEEP_PANEL_ON` empty): ROCK off camera at 17.86-18.84, 20.04-21.88, 26.88-28.42 s -> tag ROCK, his last tracked close-up at 40 %, his words in ACTIVE WORD; brackets and eye inset leave SMITH, the mesh and gaze lines stay (they follow tracked faces). ROCK is not in the picture in those seconds, so nothing can be tracked on him. This reverses the 16:50 decision "keep the panel on Smith"; v2 keeps that one.
3. Gaze. Colour unchanged (#FFB020). In SMITH's close-up gaze.json says "looking_at ROCK" in 598 of 603 frames, but ROCK is never in that shot. So where the two lines leave the picture there is now a small picture of ROCK (his last tracked close-up, amber border) and a label "GAZE -> ROCK" under it; the lines end on the picture. End point = measured gaze, 1 s moving average (51 frames; with 0.5 s the picture slid 3.5 px per frame, now 2.0). The arrow is drawn, Helvetica has no arrow glyph. Shown only where the person is tracked, the data names the other person and that person is out of frame (runs of 15 frames or more).
4. SMITH's long line (both times, 13.82-16.72 off camera and 22.08-26.88 on camera): each ACTIVE WORD starts 28 % larger and settles in 0.30 s. Gaze lines are on SMITH in all frames of the close-up.
5. Length 28.87 s (866 frames): hook 0.73 s + source 0.46-28.56 s. No black frames (blackdetect: 0 in both files). Cuts added by me: one, hook -> walk-up.
6. Last frame = source 28.56 s, SMITH's close-up with gaze lines; the 0.18 s stage shot after it is dropped. First and last frame are the same shot.

## Checks
- Preview of the whole cut, frames looked at in both formats: first frame, "Yes.", first frame after the cut, slap, ROCK on stage, SMITH off camera, ROCK off camera, word pop, close-up, last frame. Found and fixed before the final render: arrow glyph missing (box), enlarged word too close to its label, target picture sliding.
- Final (shortly before the 18:03 commit): 1920x1080 and 1080x1920, 30 fps, H.264 yuv420p + AAC 48 kHz, 866 frames, 28.867 s. PASS.
- Sound vs source at four places (hook "Yes.", slap, SMITH's line, last line): lag 0.0 ms, corr 1.000 / 0.976 / 0.959 / 0.980. PASS.
- Loudness (ebur128): voice -16.0 LUFS (LRA 6.2, TP -1.5), music -24.0 before ducking, -27.5 as mixed, mix -16.9 LUFS (LRA 5.4, peak -1.5 dBFS) in both files. Not listened to, measured only.

## Where it differs from the brief, and why
- "Do not add music": nothing was added. The CC0 track that v2 already has is kept at the same levels, laid over the new cut. `--no-music` renders voices only.
- "Tracking follows whoever is speaking": true for the tag, close-up and ACTIVE WORD. Brackets cannot follow ROCK while he is off camera.
- "Make sure the target is visible in frame": done with a picture of the target, because the two men are never in SMITH's close-up together.
- 0.46 s at the start and 0.24 s at the end of the source are not in the cut.

## v3 step 2: music stays (19.12, 18:19)
Mykhailo first asked for voices only, then for the music after all, while the voice-only render was running. That render was stopped before it finished; nothing of it is kept. Re-rendered with `--final` at 18:19: same picture and the same mix as step 1 (both files 866 frames, 28.867 s, -16.9 LUFS, LRA 5.4, peak -1.5 dBFS, music -27.5 LUFS as mixed; blackdetect 0; file sizes identical to step 1). Correction: the times first written in the v3 header and for the final render were estimates and were wrong; fixed above.
