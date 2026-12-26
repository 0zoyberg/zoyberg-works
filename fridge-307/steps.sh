#!/bin/bash
# full-size stills, then the overlap check in three parts. One Blender at a time.
B=/Applications/Blender.app/Contents/MacOS/Blender; cd "$(dirname "$0")"; G="Error|line |error|CHECK|^frame |ready"
[ -n "$STILLS" ] && ONLY=$STILLS OUT=${OUT:-out/stills} TAG=$TAG $B -b --factory-startup --python-exit-code 1 -P film.py 2>&1 | grep -E "$G"
if [ -n "$CHECKS" ]; then for r in 1,110 111,170 171,276; do CHECK=$r REPORT=overlap_${r/,/_}.txt $B -b --factory-startup --python-exit-code 1 -P check.py 2>&1 | grep -E "$G"; done; fi
