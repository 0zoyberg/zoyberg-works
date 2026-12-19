#!/bin/zsh
# make_clips.sh — assemble kraken_final.mp4 (15 s), kraken_process.mp4 (6 s), kraken_proof.mp4 (6 s) from rendered frames.  ./make_clips.sh [final|process|proof|all]
cd ~/zoyberg-work/kraken-fable
what=${1:-all}
ENC=(-c:v libx264 -preset slow -crf 14 -pix_fmt yuv420p -movflags +faststart -r 24)
BG=0x0B0C10

if [[ $what == final || $what == all ]]; then
  rm -rf final_seq; mkdir -p final_seq
  ffmpeg -v error -y -f lavfi -i color=c=black:s=1080x1350 -frames:v 1 final_seq/_black.png
  n=0
  for rng in "1 1 60" "2 101 160" "3 201 272" "4 301 372" "5 401 496"; do
    set -- ${=rng}; s=$1
    for f in $(seq $2 $3); do
      src=frames/shot$s/$(printf %04d $f).png
      if [[ $s == 5 && $f -ge 490 ]]; then src=final_seq/_black.png; fi      # cut to black on impact
      [[ -f $src ]] || { echo "MISSING $src"; exit 1; }
      ln -sf "$PWD/$src" final_seq/$(printf %04d $n).png; n=$((n+1))
    done
  done
  echo "final frames: $n"
  ffmpeg -v error -y -framerate 24 -i final_seq/%04d.png $ENC kraken_final_master.mp4 && echo "kraken_final_master.mp4 ok (crf 14)"
  ffmpeg -v error -y -framerate 24 -i final_seq/%04d.png -c:v libx264 -preset slow -crf 19 -pix_fmt yuv420p -movflags +faststart kraken_final.mp4 && echo "kraken_final.mp4 ok (crf 19)"
fi

if [[ $what == process || $what == all ]]; then
  # stage 01 = the concept sheet, stage 08 = a frame of the final render
  ffmpeg -v error -y -f lavfi -i color=c=${BG}:s=1080x1350 -i ref/concept_sheet.png -filter_complex "[1]scale=1080:-1[c];[0][c]overlay=0:(H-h)/2" -frames:v 1 stages/01_concept.png
  cp frames/shot4/0364.png stages/08_final.png
  mkdir -p process_tmp; i=1
  for st in 01_concept 02_clay_blockout 03_sculpted_clay 04_wireframe 05_materials 06_glow_on 07_rig_bones 08_final; do
    ffmpeg -v error -y -i stages/$st.png -i labels/st_0$i.png -filter_complex "[0]scale=1080:1350,drawbox=x=0:y=1222:w=1080:h=128:color=black@0.45:t=fill[a];[a][1]overlay=0:1238" -frames:v 1 process_tmp/$i.png
    i=$((i+1))
  done
  # 7 stages of 0.9 s + the final one 1.1 s, 0.2 s cross-fades -> 6.0 s
  ffmpeg -v error -y -loop 1 -t 0.9 -i process_tmp/1.png -loop 1 -t 0.9 -i process_tmp/2.png -loop 1 -t 0.9 -i process_tmp/3.png -loop 1 -t 0.9 -i process_tmp/4.png \
    -loop 1 -t 0.9 -i process_tmp/5.png -loop 1 -t 0.9 -i process_tmp/6.png -loop 1 -t 0.9 -i process_tmp/7.png -loop 1 -t 1.3 -i process_tmp/8.png \
    -filter_complex "[0]fps=24,format=yuv420p[v0];[1]fps=24,format=yuv420p[v1];[2]fps=24,format=yuv420p[v2];[3]fps=24,format=yuv420p[v3];[4]fps=24,format=yuv420p[v4];[5]fps=24,format=yuv420p[v5];[6]fps=24,format=yuv420p[v6];[7]fps=24,format=yuv420p[v7];\
[v0][v1]xfade=transition=fade:duration=0.2:offset=0.7[x1];[x1][v2]xfade=transition=fade:duration=0.2:offset=1.4[x2];[x2][v3]xfade=transition=fade:duration=0.2:offset=2.1[x3];\
[x3][v4]xfade=transition=fade:duration=0.2:offset=2.8[x4];[x4][v5]xfade=transition=fade:duration=0.2:offset=3.5[x5];[x5][v6]xfade=transition=fade:duration=0.2:offset=4.2[x6];[x6][v7]xfade=transition=fade:duration=0.2:offset=4.9[x7]" \
    -map "[x7]" -t 6 $ENC kraken_process.mp4 && echo "kraken_process.mp4 ok"
  rm -rf process_tmp
fi

if [[ $what == proof || $what == all ]]; then
  rm -rf proof_seq; mkdir -p proof_seq; n=0; i=0
  for v in front side back q34; do
    # concept panel (444x887 of the 1776x887 sheet) and the render (352 px/unit, 600x887) at the same scale: x0.9 -> 400x798 and 540x798
    ffmpeg -v error -y -f lavfi -i color=c=${BG}:s=1080x1350 -i ref/concept_sheet.png -i proof/ortho_$v.png -i labels/concept.png -i labels/render.png -i labels/$v.png -filter_complex \
      "[1]scale=1776:887,crop=444:887:$((444*i)):0,scale=400:798,pad=540:798:70:0:color=0x9C9C9E[c];color=c=0x9C9C9E:s=540x798[g];[2]scale=540:798[r0];[g][r0]overlay=0:0[r];\
[0][c]overlay=0:276[a];[a][r]overlay=540:276[b];[b][3]overlay=0:160[d];[d][4]overlay=540:160[e];[e][5]overlay=0:1110" -frames:v 1 proof/angle_$v.png
    for k in $(seq 1 16); do ln -sf "$PWD/proof/angle_$v.png" proof_seq/$(printf %04d $n).png; n=$((n+1)); done
    i=$((i+1))
  done
  ffmpeg -v error -y -framerate 24 -i proof/turn_%03d.png -i labels/turn.png -filter_complex "[0][1]overlay=0:1238" -start_number $n proof_seq/%04d.png
  echo "proof frames: $(ls proof_seq | wc -l)"
  ffmpeg -v error -y -framerate 24 -i proof_seq/%04d.png $ENC kraken_proof.mp4 && echo "kraken_proof.mp4 ok"
fi
