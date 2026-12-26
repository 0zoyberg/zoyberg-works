#!/bin/bash
# grey test frames side by side.  Usage: sheet.sh NAME COLS f1,f2,...   (DRAFT=1 coarse, VIEW=side|top|front)
cd "$(dirname "$0")"; O=out/tests/grey/$1; rm -rf "$O"; ONLY=$3 OUT=$O /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python-exit-code 1 -P grey.py 2>&1 | grep -E "Error|line |error|built|pieces|skin:"
ffmpeg -v error -y -pattern_type glob -i "$O/*.png" -vf "tile=$2" -frames:v 1 out/tests/grey/$1.png
