#!/bin/sh
# strip.sh in.mp4 out.mp4 : lossless remux without encoder text and tags
ffmpeg -v error -y -i "$1" -map 0 -c copy -bsf:v filter_units=remove_types=6 -map_metadata -1 -map_metadata:s:v -1 -map_metadata:s:a -1 \
 -metadata:s:v handler_name= -metadata:s:a handler_name= -metadata:s:v encoder= -fflags +bitexact -movflags +faststart "$2"
