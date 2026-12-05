#!/bin/bash
# Rebuilds video/out/flynose.mp4 (180 s, 1920x1080, 30 fps, h264/yuv420p, silent AAC). Run from anywhere.
set -euo pipefail
cd "$(dirname "$0")"
FF=/opt/homebrew/bin/ffmpeg
mkdir -p work out seg
rm -f seg/*.mp4 work/*.png
uv run --with pillow python make_cards.py

ENC="-c:v libx264 -preset veryfast -crf 20 -pix_fmt yuv420p -r 30 -an"
SC="scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2:black,setsar=1,fps=30,format=yuv420p"
card() { $FF -y -loglevel error -loop 1 -framerate 30 -t "$2" -i "work/$1" $ENC "$3"; }

# 1: idea, 25 s
card idea1.png 12.5 seg/a1.mp4; card idea2.png 12.5 seg/a2.mp4
$FF -y -loglevel error -i seg/a1.mp4 -i seg/a2.mp4 -filter_complex "[0][1]concat=n=2:v=1:a=0" $ENC seg/s1.mp4
# 2: recognition, 35 s
card recognition.png 35 seg/s2.mp4
# 3: baseline, 40 s (unreal clip on the right if present)
if [ -f in/unreal.mp4 ]; then
  $FF -y -loglevel error -loop 1 -framerate 30 -t 40 -i work/baseline_narrow.png -stream_loop -1 -i in/unreal.mp4 \
    -filter_complex "[1:v]scale=700:-2:force_original_aspect_ratio=decrease,fps=30[u];[0:v][u]overlay=1180:(H-h)/2:shortest=1,format=yuv420p" -t 40 $ENC seg/s3.mp4
else
  card baseline_full.png 40 seg/s3.mp4
fi
# 4: robot footage, 65 s (trim or hold last frame to fit)
shopt -s nullglob
clips=(in/dog_*.mp4 in/dog_*.mov)
if [ ${#clips[@]} -eq 0 ]; then
  card dog_pending.png 65 seg/s4.mp4
else
  inputs=(); fc=""; i=0
  for c in "${clips[@]}"; do
    inputs+=(-i "$c")
    if [ -f work/cap_$i.png ]; then
      inputs+=(-loop 1 -i work/cap_$i.png)
      fc+="[$((2*i))]${SC}[v$i];[v$i][$((2*i+1))]overlay=0:0:shortest=1[c$i];"
    else
      fc+="[$i]${SC}[c$i];"
    fi
    i=$((i+1))
  done
  # captions need consistent input indexing; rebuild when mixed
  fc=""; inputs=(); idx=0
  for n in $(seq 0 $((i-1))); do
    inputs+=(-i "${clips[$n]}"); v=$idx; idx=$((idx+1))
    if [ -f work/cap_$n.png ]; then
      inputs+=(-loop 1 -i work/cap_$n.png); cp=$idx; idx=$((idx+1))
      fc+="[$v:v]${SC}[v$n];[v$n][$cp:v]overlay=0:0:shortest=1[c$n];"
    else
      fc+="[$v:v]${SC}[c$n];"
    fi
  done
  cl=""; for n in $(seq 0 $((i-1))); do cl+="[c$n]"; done
  $FF -y -loglevel error "${inputs[@]}" -filter_complex "${fc}${cl}concat=n=$i:v=1:a=0,tpad=stop_mode=clone:stop_duration=65,trim=duration=65,setpts=PTS-STARTPTS[o]" -map "[o]" $ENC seg/s4.mp4
fi
# 5: close, 15 s
card close.png 15 seg/s5.mp4

# concat + silent audio, exactly 180 s
printf "file '../seg/s%s.mp4'\n" 1 2 3 4 5 > work/list.txt
$FF -y -loglevel error -f concat -safe 0 -i work/list.txt -f lavfi -i anullsrc=r=44100:cl=stereo \
  -c:v copy -c:a aac -b:a 64k -t 180 -movflags +faststart out/flynose.mp4

# check frames, one per segment (mid-point)
t=0; n=1
for d in 25 35 40 65 15; do
  $FF -y -loglevel error -ss $(echo "$t + $d/2" | bc -l) -i out/flynose.mp4 -frames:v 1 out/check_$n.png
  t=$((t+d)); n=$((n+1))
done
/opt/homebrew/bin/ffprobe -v error -show_entries format=duration -of csv=p=0 out/flynose.mp4
