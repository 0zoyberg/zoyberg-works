#!/bin/zsh
# the whole film as one background job; every segment gets a fresh Blender. Safe to stop and start again.
cd "$(dirname "$0")"; mkdir -p build/film; bad=0
while true; do
  n=$(ls build/film | grep -c '^raw_'); [ $n -ge 360 ] && echo "ALL 360 DONE $(date)" && break
  caffeinate -is ./run.sh render_film.py >> build/film.log 2>&1
  m=$(ls build/film | grep -c '^raw_')
  if [ $m -le $n ]; then bad=$((bad+1)); echo "no progress at $m frames, try $bad, $(date)"; [ $bad -ge 3 ] && tail -5 build/film.log && exit 1; else bad=0; fi
done
