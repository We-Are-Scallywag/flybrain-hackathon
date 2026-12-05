#!/usr/bin/env bash
# Mux captured PNGs to an MP4.
#   mux.sh <frames_dir> <output_mp4> [fps]
set -euo pipefail

FRAMES="${1:?frames dir}"
OUT="${2:?output mp4}"
FPS="${3:-30}"

FFMPEG="/c/Users/brian/ffmpeg/ffmpeg-master-latest-win64-gpl-shared/bin/ffmpeg.exe"

# Figure out the PNG filename pattern.
first=$(ls "$FRAMES"/*.png 2>/dev/null | head -1 || true)
if [ -z "$first" ]; then
    echo "mux: no PNGs in $FRAMES" >&2; exit 2
fi
base=$(basename "$first")
# split numeric suffix
if [[ "$base" =~ ^(.*[^0-9])([0-9]+)\.png$ ]]; then
    prefix="${BASH_REMATCH[1]}"
    digits=${#BASH_REMATCH[2]}
else
    echo "mux: cannot parse $base" >&2; exit 3
fi
pattern="${FRAMES}/${prefix}%0${digits}d.png"
echo "mux: pattern=$pattern -> $OUT"

"$FFMPEG" -y -framerate "$FPS" -i "$pattern" \
    -c:v libx264 -pix_fmt yuv420p -crf 20 -preset veryfast "$OUT"

echo "mux: done -> $OUT"
