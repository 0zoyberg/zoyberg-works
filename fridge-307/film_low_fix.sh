#!/bin/bash
# two repairs after the main render: 72 to 92 the leg under the lifted paw gets light past the paw, 127 to 140 the blink comes 4 frames earlier. Then the film is joined again. Finished frames are skipped, so it can be started again.
B=/Applications/Blender.app/Contents/MacOS/Blender; cd "$(dirname "$0")"; X=out/frames_low_fix; N=out/frames_low; J=out/frames_low_all; mkdir -p $X $J
go() { caffeinate -i $B -b --factory-startup --python-exit-code 1 -P film_low.py; }
echo "leg $(date +%H:%M)"; FILL=1 LEGB=1.7 SAMPLES=36 RANGE=72,92 FOLDER=$X go > out/film_low_fix1.log 2>&1 || exit 1
echo "blink $(date +%H:%M)"; SAMPLES=36 RANGE=127,140 FOLDER=$X go > out/film_low_fix2.log 2>&1 || exit 1
n=$(ls $X | grep -c '^[0-9]\{4\}\.png$'); echo "repaired frames $n $(date +%H:%M)"; [ "$n" -eq 35 ] || exit 1
for f in $(seq -f %04g 1 276); do for d in $X $N out/frames; do [ -f $d/$f.png ] && { cp -p $d/$f.png $J/; break; }; done; done
[ "$(ls $J | grep -c '^[0-9]\{4\}\.png$')" -eq 276 ] && ffmpeg -v error -y -framerate 24 -i $J/%04d.png -c:v libx264 -pix_fmt yuv420p -crf 14 -an -movflags +faststart out/film_low.mp4 && ffprobe -v error -count_frames -show_entries stream=codec_type,codec_name,width,height,pix_fmt,r_frame_rate,nb_read_frames,duration -of csv=p=0 out/film_low.mp4
