#!/bin/bash
# the six full-size stills.  Usage: six.sh FOLDER TAG
cd "$(dirname "$0")"; mkdir -p out/stills/$1; for p in 74,100,126 150,170,200; do SAMPLES=${SAMPLES:-36} OUT=out/stills/$1 ./lowstill.sh $p $2; done
