#!/bin/bash
# every 3rd frame at 25 %, joined at 8 fps. Usage: preview.sh FIRST LAST   (skips frames that exist; delete out/preview to start again)
cd "$(dirname "$0")"; SCALE=25 SAMPLES=${SAMPLES:-24} RANGE=$1,$2 STEP=3 FOLDER=out/preview /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python-exit-code 1 -P film.py 2>&1 | grep -E "ready|Error|line |error"
ffmpeg -v error -y -framerate 8 -pattern_type glob -i 'out/preview/*.png' -vf "scale=540:-2:flags=lanczos" -c:v libx264 -pix_fmt yuv420p -crf 16 out/preview.mp4 && ffprobe -v error -show_entries stream=nb_frames,width,height -of csv=p=0 out/preview.mp4
