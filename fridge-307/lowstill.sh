#!/bin/bash
# furred test pictures.  Usage: lowstill.sh FRAMES TAG [CROP]   SCALE, SAMPLES, DENS from outside
cd "$(dirname "$0")"; ONLY=$1 TAG=_$2 CROP=$3 KEEP= OUT=${OUT:-out/tests/low} SCALE=${SCALE:-100} SAMPLES=${SAMPLES:-24} /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python-exit-code 1 -P film_low.py 2>&1 | grep "strands\|scene ready\|^frame\|Error\|line [0-9]"
