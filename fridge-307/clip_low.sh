#!/bin/bash
# the low cat in grey, frames 50 to 230, then the check of every frame. Writes out/cat_motion_low.mp4. The earlier clip stays as it is
cd "$(dirname "$0")"; B=/Applications/Blender.app/Contents/MacOS/Blender; D=out/cat_motion_low_frames; rm -rf "$D"; mkdir -p "$D"
RANGE=50,230 FOLDER=$D $B -b --factory-startup --python-exit-code 1 -P grey.py 2>&1 | grep -E "Error|line [0-9]|built|frames,"
[ "$(ls $D | wc -l)" -eq 181 ] && ffmpeg -v error -y -framerate 24 -start_number 50 -i $D/%04d.png -vf "crop=540:674:0:0" -c:v libx264 -pix_fmt yuv420p -crf 16 -an -movflags +faststart out/cat_motion_low.mp4 && ffprobe -v error -count_frames -show_entries stream=width,height,r_frame_rate,nb_read_frames -of csv=p=0 out/cat_motion_low.mp4
[ "$CHECKS" = 0 ] && exit 0
EVERY=500 $B -b --factory-startup --python-exit-code 1 -P cat_numbers.py | grep "ok  \|FAIL"
CHECK=52,225 STEP=${STEP:-1} $B -b --factory-startup --python-exit-code 1 -P cat_check.py 2>&1 | grep "^C \|Error\|line [0-9]\| s$"
