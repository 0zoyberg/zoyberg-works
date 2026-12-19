#!/bin/zsh
# Renders the film from archelon.blend (built by build.py) and encodes film/film.mp4.
#   ./render_film.sh preview   -> 50 % resolution, every 3rd frame  -> film/preview/
#   ./render_film.sh [procs]   -> full 1080x1350, 900 frames -> film/frames/ -> film/film.mp4
# The full render is resumable: frames that already exist are skipped, and if the Blender
# processes die (out of memory, killed from outside) they are started again until all 900 exist.
cd "$(dirname "$0")"
B=/Applications/Blender.app/Contents/MacOS/Blender
FF=/opt/homebrew/bin/ffmpeg
N=900
if [[ "$1" == "preview" ]]; then
  mkdir -p film/preview
  $B -b archelon.blend --python-expr "import bpy; bpy.context.scene.render.resolution_percentage=50" \
     -o //film/preview/p_#### -s 0 -e 899 -j 3 -a > _dbg/render_preview.log 2>&1
  echo PREVIEW_DONE
  exit 0
fi
PROCS=${1:-2}
mkdir -p film/frames
caffeinate -i -w $$ &
pids=()
trap 'kill $pids 2>/dev/null; exit 1' TERM INT

good_frames() {          # delete placeholders and truncated PNGs, print how many good frames exist
  local n=0 f
  for f in film/frames/f_*.png(N); do
    if [[ "$(tail -c 8 "$f" | xxd -p)" == "49454e44ae426082" ]]; then
      n=$((n + 1))
    else
      rm -f "$f"
    fi
  done
  echo $n
}

attempt=0
while true; do
  have=$(good_frames)
  echo "$(date +%H:%M:%S) attempt $attempt: $have / $N frames"
  [[ $have -ge $N ]] && break
  attempt=$((attempt + 1))
  [[ $attempt -gt 60 ]] && { echo "giving up after 60 attempts"; exit 1; }
  pids=()
  for i in $(seq 1 $PROCS); do
    # no overwrite + placeholders: the processes share the frame range without rendering a frame twice
    $B -b archelon.blend --python-expr "import bpy; r=bpy.context.scene.render; r.use_overwrite=False; r.use_placeholder=True" \
       -o //film/frames/f_#### -s 0 -e $((N - 1)) -a >> _dbg/render_$i.log 2>&1 &
    pids+=($!)
    sleep 2
  done
  wait $pids
done
$FF -y -framerate 30 -start_number 0 -i film/frames/f_%04d.png -frames:v $N -c:v libx264 -preset slow -crf 16 \
    -pix_fmt yuv420p -movflags +faststart film/film.mp4 > _dbg/encode.log 2>&1 && echo FILM_DONE
