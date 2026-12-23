#!/bin/sh
# build + renders in one go: one.sh job job ...
B=/Applications/Blender.app/Contents/MacOS/Blender
$B -b --factory-startup -P src/build.py 2>&1 | grep -E "BUILD|rror|line " | cut -c1-160
caffeinate -i $B -b scene.blend -P src/still.py -- "$@" 2>&1 | grep -E "RENDER|LEAN|rror|line "
