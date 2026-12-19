#!/bin/zsh
# render_film.sh MODE [CHUNK] - renders the film in chunks, one fresh Blender process per chunk.
#   ./render_film.sh preview      50 %, every 3rd frame -> dev/preview/
#   ./render_film.sh full         100 %, all frames -> film/frames/, then film/film.mp4
cd "${0:A:h}"
B=/Applications/Blender.app/Contents/MacOS/Blender
MODE=${1:-preview}; CH=${2:-60}
for ((a = 1; a <= 900; a += CH)); do
  b=$((a + CH - 1)); ((b > 900)) && b=900
  $B -b smilodon.blend -P render_film.py -- $MODE $a $b 2>&1 | grep -E "RENDERED|Error|Traceback"
done
[[ $MODE == full ]] && $B -b smilodon.blend -P render_film.py -- encode 2>&1 | grep -E "FILM|ENCODE|Error"
