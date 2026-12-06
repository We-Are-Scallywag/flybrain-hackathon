#!/bin/zsh
# usage: gen_clip.sh <name> <start still name in work/stills> <prompt>
# One 5 s kling_4_0_flash image-to-video clip into clips/<name>.mp4 (+ .json)
set -u
SR=/Users/brianburkett/Projects/we-are-scallywag/scallywag-labs/flybrain-hackathon/video/shit-reel
name=$1; still=$2; prompt=$3
STYLE=" Early-1950s educational film footage, faded Technicolor, 16mm grain. Keep every object's design, colours and proportions exactly as in the first frame. No new objects, no text appears."
higgsfield generate create kling_4_0_flash --mode image-to-video --start-image $SR/work/stills/$still.png --duration 5 --prompt "$prompt$STYLE" --wait --wait-timeout 15m --json > $SR/clips/$name.json 2> $SR/clips/$name.err
url=$(python3 -c "import json,sys;d=json.load(open(sys.argv[1]));d=d[0] if isinstance(d,list) else d;print(d.get('result_url') or '')" $SR/clips/$name.json)
if [[ -n "$url" ]]; then curl -s -o $SR/clips/$name.mp4 "$url" && echo "ok $name"; else echo "FAIL $name"; head -c 400 $SR/clips/$name.err; fi
