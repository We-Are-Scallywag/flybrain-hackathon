#!/bin/zsh
# usage: gen_still.sh <name> <dog:0|1> <prompt>
# Generates one nano_banana_2 still into work/stills/<name>.png (+ .json)
set -u
ROOT=/Users/brianburkett/Projects/we-are-scallywag/scallywag-labs/flybrain-hackathon
OUT=$ROOT/video/shit-reel/work/stills
mkdir -p $OUT
name=$1; dog=$2; prompt=$3
STYLE=" Style: a frame from an early-1950s American educational industrial film, retro-futuristic 'world of tomorrow' science laboratory, faded early Technicolor palette of warm cream, muted teal, brick red and mustard yellow, slightly soft focus, 16mm film grain, faint dust and scratches, soft tungsten studio lighting, 16:9. No logos, no brand names, no watermarks, no extra text beyond what is specified."
DOG=" The robot dog must exactly match the robot in the reference images (a small palm-sized Petoi Bittle quadruped): flat matte black rectangular body, golden-yellow upper legs with black lower legs, visible round servo joints, a golden-yellow dog head with two pointed ears and a ribbed snout, and a thin curved black tail. Keep its real proportions and colours; do not restyle it as chrome."
args=()
if [[ $dog == 1 ]]; then
  prompt="$prompt$DOG"
  args=(--image $ROOT/fly_nose_io/models/bittle_x_v2/preview.png --image $ROOT/fly_nose_io/models/bittle_x/preview_stand.png --image $ROOT/video/shit-reel/stills/thumb/d6b.jpg)
fi
higgsfield generate create nano_banana_2 --prompt "$prompt$STYLE" --aspect_ratio 16:9 "${args[@]}" --wait --wait-timeout 10m --json > $OUT/$name.json 2> $OUT/$name.err
url=$(python3 -c "import json,sys;d=json.load(open(sys.argv[1]));d=d[0] if isinstance(d,list) else d;print(d.get('result_url') or '')" $OUT/$name.json)
if [[ -n "$url" ]]; then curl -s -o $OUT/$name.png "$url" && sips -Z 1100 -s format jpeg $OUT/$name.png --out $OUT/$name.thumb.jpg >/dev/null && echo "ok $name"; else echo "FAIL $name"; head -c 300 $OUT/$name.err; fi
