#!/bin/zsh
# full-size timing of typical frames, 12 samples each, one Blender after another
cd "$(dirname "$0")/.."; export NOISE=.01
for q in 1,2,60,118 147,150 152,175,230,300 336,343 347,350; do ./run.sh tests/fx.py $q 100 12 steam | grep -E '^FX|rror|line'; done
