#!/bin/bash
# the film with the low cat: only the frames that show the cat are rendered (50 to 227), all others come from the first film. Finished frames are skipped, so it can be started again at any time. One Blender at a time.
B=/Applications/Blender.app/Contents/MacOS/Blender; cd "$(dirname "$0")"; N=out/frames_low; J=out/frames_low_all; mkdir -p $N $J; A=50; Z=227; n() { ls "$1" | grep -c '^[0-9]\{4\}\.png$'; }
for try in 1 2 3 4; do [ "$(n $N)" -ge $((Z-A+1)) ] && break; echo "start $try $(date +%H:%M)"; SAMPLES=36 RANGE=$A,$Z FOLDER=$N caffeinate -i $B -b --factory-startup --python-exit-code 1 -P film_low.py > out/film_low.log 2>&1; done
echo "new frames $(n $N) $(date +%H:%M)"; [ "$(n $N)" -eq $((Z-A+1)) ] || exit 1
for f in $(seq -f %04g 1 276); do if [ -f $N/$f.png ]; then cp -p $N/$f.png $J/; else cp -p out/frames/$f.png $J/; fi; done
[ "$(n $J)" -eq 276 ] && ffmpeg -v error -y -framerate 24 -i $J/%04d.png -c:v libx264 -pix_fmt yuv420p -crf 14 -an -movflags +faststart out/film_low.mp4 && ffprobe -v error -count_frames -show_entries stream=codec_name,width,height,pix_fmt,r_frame_rate,nb_read_frames,duration -of csv=p=0 out/film_low.mp4
