#!/bin/bash
# head and paw alone, three views each, one sheet: out/tests/shape/all.png
cd "$(dirname "$0")"; /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python-exit-code 1 -P shot.py 2>&1 | grep "^SIZE\|^head \|Error\|error:\|, line"; cd out/tests/shape
ffmpeg -v error -y -i head_front.png -i head_quarter.png -i head_side.png -i paw_front.png -i paw_quarter.png -i paw_side.png -filter_complex "[0][1][2]hstack=3[a];[3][4][5]hstack=3[b];[a][b]vstack,scale=1620:-1" all.png
