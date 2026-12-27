#!/bin/bash
# Step 3: STOP A images. One Blender after another, then one sheet beside refs/key_sparks.jpg.
cd "$(dirname "$0")"; B=/Applications/Blender.app/Contents/MacOS/Blender
run(){ [ -s out/$1.png ] || caffeinate -i $B -b --factory-startup --python-exit-code 1 -P s2_wall.py -- "$@" 2>&1 | grep -E 'TIME|Error'; }
run stopA_lamp 1080 606 64 1 1
run stopA_cold 1080 606 64 0 1
run stopA_film 1080 606 48 1 0
ffmpeg -v error -y -i out/stopA_cold.png -i out/stopA_lamp.png -i refs/key_sparks.jpg -filter_complex '[0][1]vstack,scale=-2:1100[a];[2]scale=1100:1100[b];[a][b]hstack' -frames:v 1 -q:v 2 out/stopA_vs_key_sparks.jpg && echo SHEET
