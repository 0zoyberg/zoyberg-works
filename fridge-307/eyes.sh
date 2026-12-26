#!/bin/bash
# the eyes again, frames 55 to 222: only the patch around them is rendered, then laid into out/frames with a soft edge. The first version of those frames stays in out/frames_eyes1. Can be started again at any time.
B=/Applications/Blender.app/Contents/MacOS/Blender; cd "$(dirname "$0")"; mkdir -p out/eyes out/frames_eyes1
n() { ls "$1" | grep -c '^[0-9]\{4\}\.png$'; }
for try in 1 2 3; do [ "$(n out/eyes)" -ge 168 ] && break; echo "start $try $(date +%H:%M)"; KEEP=1 CROP=.1528,.2890,.5667,.7148 RANGE=55,222 FOLDER=out/eyes caffeinate -i $B -b --factory-startup --python-exit-code 1 -P film.py > out/eyes.log 2>&1; done
echo "patches $(n out/eyes) $(date +%H:%M)"; [ "$(n out/eyes)" -eq 168 ] || exit 1
for f in $(seq -f %04g 55 222); do [ -f out/frames_eyes1/$f.png ] || cp -p out/frames/$f.png out/frames_eyes1/; done
[ "$(n out/frames_eyes1)" -eq 168 ] || exit 1
# patch: x 172 to 304, y 394 to 576, edge 8 px wide
A="255*clip(min(min(X\,131-X)\,min(Y\,181-Y))/8\,0\,1)"
ffmpeg -v error -y -start_number 55 -i out/frames_eyes1/%04d.png -start_number 55 -i out/eyes/%04d.png -filter_complex "[1]crop=132:182:172:394,format=gbrap,geq=r='r(X,Y)':g='g(X,Y)':b='b(X,Y)':a='$A'[p];[0]format=gbrp[b];[b][p]overlay=172:394:format=gbrp,format=rgb24" -frames:v 168 -start_number 55 out/frames/%04d.png || exit 1
echo "frames $(n out/frames) $(date +%H:%M)"
ffmpeg -v error -y -framerate 24 -i out/frames/%04d.png -c:v libx264 -pix_fmt yuv420p -crf 14 -an -movflags +faststart out/film.mp4 && ffprobe -v error -count_frames -show_entries stream=codec_name,width,height,pix_fmt,r_frame_rate,nb_read_frames,duration -of csv=p=0 out/film.mp4
