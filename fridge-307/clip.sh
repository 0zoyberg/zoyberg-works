#!/bin/bash
# STOP A clip: frames 50 to 230 in grey, 540 px wide, joined at 24 fps
cd "$(dirname "$0")"; F=out/cat_motion_frames; rm -rf "$F"; RANGE=50,230 FOLDER=$F /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python-exit-code 1 -P grey.py 2>&1 | grep -E "Error|line |error|built|pieces|skin:|frames,"
ffmpeg -v error -y -framerate 24 -start_number 50 -i $F/%04d.png -vf "pad=540:676" -c:v libx264 -pix_fmt yuv420p -crf 14 -an -movflags +faststart out/cat_motion.mp4 && ffprobe -v error -count_frames -show_entries stream=width,height,nb_read_frames -of csv=p=0 out/cat_motion.mp4
