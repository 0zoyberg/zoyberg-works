#!/bin/sh
# all texture parts at once (about 1.5 GB each)
for p in "wall" "arcade marble" "cath"; do .venv/bin/python src/textures.py $p & done; wait
