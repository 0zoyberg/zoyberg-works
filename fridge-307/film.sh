#!/bin/bash
# the film: frames 1 to 276, then the clay pass 120 to 170, then film.mp4. Finished frames are skipped, so it can be started again at any time. One Blender at a time.
B=/Applications/Blender.app/Contents/MacOS/Blender; cd "$(dirname "$0")"; mkdir -p out/frames out/clay
n() { ls "$1" | grep -c '^[0-9]\{4\}\.png$'; }
for try in 1 2 3 4; do [ "$(n out/frames)" -ge 276 ] && break; echo "film, start $try: $(date +%H:%M)"; RANGE=1,276 FOLDER=out/frames caffeinate -i $B -b --factory-startup --python-exit-code 1 -P film.py > out/film.log 2>&1; done
echo "frames $(n out/frames) $(date +%H:%M)"
for try in 1 2; do [ "$(n out/clay)" -ge 51 ] && break; CLAY=1 EXPO=-1 RANGE=120,170 FOLDER=out/clay caffeinate -i $B -b --factory-startup --python-exit-code 1 -P film.py > out/clay.log 2>&1; done
echo "clay $(n out/clay) $(date +%H:%M)"
[ "$(n out/frames)" -eq 276 ] && ffmpeg -v error -y -framerate 24 -i out/frames/%04d.png -c:v libx264 -pix_fmt yuv420p -crf 14 -an -movflags +faststart out/film.mp4 && ffprobe -v error -count_frames -show_entries stream=codec_name,width,height,pix_fmt,r_frame_rate,nb_read_frames,duration -of csv=p=0 out/film.mp4
