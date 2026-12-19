#!/bin/bash
set -e
S=/private/tmp/claude-501/s/919106773496/scratchpad/v5; cd $S
V=~/zoyberg-work/colosseum-v2-fable/replay.mp4; O=~/zoyberg-work/colosseum-v2-fable/post/variants; mkdir -p $O
ENC="-c:v libx264 -crf 18 -preset medium -pix_fmt yuv420p -r 30 -c:a aac -b:a 192k -movflags +faststart"
BE=15.7333
ffmpeg -v error -y -i $V -i sq_main.png -loop 1 -t 24 -i sq_card.png -filter_complex "
[0:v]trim=19.4:20.6,setpts=PTS-STARTPTS,fps=30[iv];[0:v]setpts=PTS-STARTPTS,fps=30[mv];[iv][mv]concat=n=2:v=1:a=0[base];
[base][1:v]overlay[b1];[2:v]format=rgba,fade=t=in:st=17.2:d=0.4:alpha=1[cd];[b1][cd]overlay=enable='gte(t,17.2)'[v];
[0:a]adelay=1200:all=1[a]" -map "[v]" -map "[a]" -t 23.93 $ENC $O/v1_clean_1x1.mp4 && echo v1 ok
ffmpeg -v error -y -i $V -loop 1 -t 1.8 -r 30 -i ref.jpg -i sq_main.png -i sq_reflabel.png -loop 1 -t 24 -i sq_card.png -filter_complex "
[2:v]split[m1][m2];
[1:v]scale=1296:1296,zoompan=z='1+0.06*on/54':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1080x1080:fps=30,setsar=1[rz];[rz][3:v]overlay,format=yuv420p[ra];
[0:v]trim=19.4:20.9,setpts=PTS-STARTPTS,fps=30,setsar=1[fin];[fin][m1]overlay,format=yuv420p[fa];
[ra][fa]xfade=transition=fade:duration=0.5:offset=1.3[ab];
[0:v]trim=0:$BE,setpts=(PTS-STARTPTS)/1.3,fps=30[c1];[0:v]trim=$BE,setpts=PTS-STARTPTS,fps=30[c2];[c1][c2]concat=n=2:v=1:a=0,setsar=1[c];
[c][m2]overlay[cm];[4:v]format=rgba,fade=t=in:st=12.5:d=0.4:alpha=1[cd];[cm][cd]overlay=enable='gte(t,12.5)',format=yuv420p[cc];
[ab][cc]concat=n=2:v=1:a=0[v];
[0:a]atrim=0:$BE,asetpts=PTS-STARTPTS,atempo=1.3[a1];[0:a]atrim=$BE,asetpts=PTS-STARTPTS[a2];[a1][a2]concat=n=2:v=0:a=1,adelay=2800:all=1[a]" -map "[v]" -map "[a]" -t 21.9 $ENC $O/v2_reference_first_1x1.mp4 && echo v2 ok
ffmpeg -v error -y -i $V -i ref.jpg -i wide.png -f lavfi -i color=c=0x0a0a0b:s=1920x1080:r=30 -filter_complex "
[1:v]scale=900:900[r];[0:v]scale=900:900,fps=30[vv];[3:v][r]overlay=40:104[a];[a][vv]overlay=980:104:shortest=1[b];[b][2:v]overlay[v]" -map "[v]" -map 0:a -t 22.73 $ENC $O/v3_side_by_side_16x9.mp4 && echo v3 ok
ffmpeg -v error -y -i $V -i sq_main.png -loop 1 -t 13 -i sq_card.png -filter_complex "
[0:v]trim=0:10.2333,setpts=(PTS-STARTPTS)/4,fps=30[s1];[0:v]trim=10.2333:13.0333,setpts=PTS-STARTPTS,fps=30[s2];
[0:v]trim=13.0333:$BE,setpts=(PTS-STARTPTS)/2,fps=30[s3];[0:v]trim=$BE,setpts=(PTS-STARTPTS)/1.4,fps=30[s4];
[s1][s2][s3][s4]concat=n=4:v=1:a=0[base];[base][1:v]overlay[b1];[2:v]format=rgba,fade=t=in:st=7.0:d=0.4:alpha=1[cd];[b1][cd]overlay=enable='gte(t,7.0)'[v];
[0:a]atrim=0:10.2333,asetpts=PTS-STARTPTS,atempo=4[a1];[0:a]atrim=10.2333:13.0333,asetpts=PTS-STARTPTS[a2];[0:a]atrim=13.0333:$BE,asetpts=PTS-STARTPTS,atempo=2[a3];[0:a]atrim=$BE,asetpts=PTS-STARTPTS,atempo=1.4[a4];[a1][a2][a3][a4]concat=n=4:v=0:a=1[a]" -map "[v]" -map "[a]" -t 11.7 $ENC $O/v4_ruin_cut_1x1.mp4 && echo v4 ok
ffmpeg -v error -y -i $V -i band.png -loop 1 -t 24 -i band_card.png -filter_complex "
[0:v]trim=19.4:20.6,setpts=PTS-STARTPTS,fps=30[iv];[0:v]setpts=PTS-STARTPTS,fps=30[mv];[iv][mv]concat=n=2:v=1:a=0,pad=1080:1350:0:135:color=0x0a0a0b[base];
[base][1:v]overlay[b1];[2:v]format=rgba,fade=t=in:st=17.2:d=0.4:alpha=1[cd];[b1][cd]overlay=enable='gte(t,17.2)'[v];
[0:a]adelay=1200:all=1[a]" -map "[v]" -map "[a]" -t 23.93 $ENC $O/v5_bands_4x5.mp4 && echo v5 ok
for f in $O/*.mp4; do echo "$(basename $f) $(ffprobe -v error -show_entries format=duration,size -of csv=p=0 $f)"; done
for n in v1_clean_1x1 v2_reference_first_1x1 v4_ruin_cut_1x1 v5_bands_4x5; do d=$(ffprobe -v error -show_entries format=duration -of csv=p=0 $O/$n.mp4); ffmpeg -v error -y -i $O/$n.mp4 -vf "fps=6/$d,scale=-1:400,tile=6x1" -frames:v 1 chk_$n.jpg; done
ffmpeg -v error -y -i $O/v3_side_by_side_16x9.mp4 -vf "fps=3/22.7,scale=800:-1,tile=3x1" -frames:v 1 chk_v3.jpg
ffmpeg -v error -y -i chk_v1_clean_1x1.jpg -i chk_v2_reference_first_1x1.jpg -i chk_v4_ruin_cut_1x1.jpg -filter_complex vstack=3 chk_sq.jpg
