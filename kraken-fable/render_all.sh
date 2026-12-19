#!/bin/zsh
# final render: Cycles for shots 2-3, EEVEE for 1, 4, 5. Resumable (existing frames are skipped), each shot retried up to 3 times.
cd ~/zoyberg-work/kraken-fable
B=/Applications/Blender.app/Contents/MacOS/Blender
date +%s > logs/render_start.txt
for s in 2 3 1 4 5; do
  for try in 1 2 3; do
    $B -b kraken_shots_std.blend --python krender.py -- $s >> logs/render_shot$s.log 2>&1
    grep -q "SHOT $s DONE" logs/render_shot$s.log && break
  done
done
date +%s > logs/render_end.txt
echo "RENDER ALL DONE $(ls frames/shot*/*.png | wc -l) frames"
