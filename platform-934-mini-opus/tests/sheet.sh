#!/bin/zsh
# sheet.sh cols out.png frame,frame,... [prefix]   tiles tests/PREFIX_FFF.png
cd "$(dirname "$0")"; fr=(${(s:,:)3}); p=${4:-fx}; : > .list; for f in $fr; do printf "file '%s_%03d.png'\nduration 1\n" $p $f >> .list; done
ffmpeg -v error -y -f concat -safe 0 -i .list -frames:v 1 -vf "tile=${1}x$(( (${#fr}+$1-1)/$1 )):padding=4" -pix_fmt rgb24 $2
