#!/bin/zsh
# make_replay.sh — assemble the build replay: plate (4 concept views) + viewport frames + UI overlay + synthesised sound -> kraken_replay.mp4
# ./make_replay.sh [step]     step = 2 when only every second frame is rendered (12 fps doubled to 24)
cd ~/zoyberg-work/kraken-fable || exit 1
step=${1:-1}; fr=$((24/step))
ffmpeg -v error -y -f lavfi -i color=c=0x141416:s=1080x1080 -i ref/concept_sheet.png -filter_complex "[1]scale=1776:887,split=4[a][b][c][d];\
[a]crop=380:887:32:0,scale=-1:196,pad=172:196:(ow-iw)/2:0:color=0x9C9C9E[t0];[b]crop=380:887:476:0,scale=-1:196,pad=172:196:(ow-iw)/2:0:color=0x9C9C9E[t1];\
[c]crop=380:887:920:0,scale=-1:196,pad=172:196:(ow-iw)/2:0:color=0x9C9C9E[t2];[d]crop=380:887:1364:0,scale=-1:196,pad=172:196:(ow-iw)/2:0:color=0x9C9C9E[t3];\
[0][t0]overlay=24:110[p0];[p0][t1]overlay=24:318[p1];[p1][t2]overlay=24:526[p2];[p2][t3]overlay=24:734" -frames:v 1 replay/plate.png
ffmpeg -v error -y -loop 1 -framerate $fr -i replay/plate.png -framerate $fr -pattern_type glob -i 'replay/v_*.png' -framerate $fr -pattern_type glob -i 'replay/ui_*.png' -i replay/replay_audio.wav \
  -filter_complex "[0][1]overlay=220:110:shortest=1[a];[a][2]overlay=0:0,fps=24,format=yuv420p[v]" -map "[v]" -map 3:a -c:v libx264 -preset slow -crf 18 -c:a aac -b:a 192k -t 24 -movflags +faststart kraken_replay.mp4 \
  && echo "kraken_replay.mp4 ok" && ffprobe -v error -show_entries format=duration,size -of default=nw=1 kraken_replay.mp4
