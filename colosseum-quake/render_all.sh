#!/bin/zsh
# Render every frame of the video, never more than 3 Blender processes at once.
cd "$(dirname "$0")"
B=/Applications/Blender.app/Contents/MacOS/Blender
batch() {   # batch job K N [job K N ...]
  while [ $# -gt 0 ]; do
    caffeinate -i $B -b -P render_video.py -- $1 $2 $3 > out/render_$(basename $1 .json)_$2.log 2>&1 &
    shift 3
  done
  wait
}
date "+%H:%M:%S start"
batch out/job_main.json 0 3 out/job_main.json 1 3 out/job_main.json 2 3
date "+%H:%M:%S main done"
batch out/job_orbit.json 0 3 out/job_orbit.json 1 3 out/job_orbit.json 2 3
date "+%H:%M:%S orbit done"
batch out/job_cell_0.json 0 1 out/job_cell_1.json 0 1 out/job_cell_2.json 0 1
batch out/job_cell_3.json 0 1 out/job_cell_4.json 0 1 out/job_cell_5.json 0 1
batch out/job_cell_6.json 0 1 out/job_cell_7.json 0 1 out/job_cell_8.json 0 1
date "+%H:%M:%S cells done"
grep -h RENDERED out/render_*.log
