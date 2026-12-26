#!/bin/sh
# 3x crops of the three film frames, for looking at the paw
cd out/paw && ffmpeg -v error -y -i paw_0100.png -i paw_0126.png -i paw_0170.png -filter_complex "[0]crop=260:360:300:440,scale=780:-1:flags=lanczos[a];[1]crop=260:360:430:560,scale=780:-1:flags=lanczos[b];[2]crop=260:360:290:600,scale=780:-1:flags=lanczos[c];[a][b][c]hstack=inputs=3" zoom3x.png
