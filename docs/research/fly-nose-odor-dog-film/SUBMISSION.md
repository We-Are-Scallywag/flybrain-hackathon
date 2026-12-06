# A dog with a fly’s nose

[Play the full alternate film](fly-nose-odor-dog-submission.mp4) · [English captions](submission.en.srt) · [Chapter times](submission.chapters.json)

A simulated Bittle learned an odor example, walked past two stations, and used the fly circuit’s recognition output to decide where to stop. It succeeded throughout 39 of 40 independently sampled held-out episodes. Averaging the sensory neurons within each known receptor class succeeded throughout all 40. Actual iPhone radio, on-chip inference and physical robot movement appear as separate experiments. The film uses synthesized narration and has not been submitted.

## What each shot shows

| Chapter | Record and interpretation |
|---|---|
| A dog with a fly’s nose | The first frozen development example, with ethyl decanoate at the near station. The visible dog is a Petoi V1 geometry proxy in MuJoCo. The 28 collidable wall boxes and 31 furniture boxes come from the team’s OpenPlan3D capture. The flat floor comes from the upstream simulator. The opening replays stored joint poses through one second of standing and holds on that final frame. [Simulation inputs](../../../fly_nose_io/competition/odor_dog/PROTOCOL.md) |
| Two chemical fingerprints | The film looks up target ethyl decanoate and decoy methanol by the recorded first-world assignments. The bars show the values tabulated in DoOR across 23 receptor classes, on a common scale. DoOR already incorporated the receptor-specific spontaneous-rate offset. The frozen experiment added it a second time before rectification, normalization and synthetic sampling. All comparator arms share that transform. The noisy repeat presentations were simulated. [Source matrix](../../../fly_nose_io/competition/olfactory_reliability/data/hallem_responses.csv) · [World assignments](../../../fly_nose_io/competition/odor_dog/results/worlds.json) |
| Station swap | The second record repeats the first development episode with the target at the far station. Native and role-shuffled wiring have the same gait, station placement and odor inputs. The native circuit passes the near station at 2.30 s and requests stop at 6.56 s. The shuffled network keeps walking until its 9.50 s timeout. Each robot has its own MuJoCo trajectory. Gold and blue rings identify station contents to the viewer. [Development trajectories](../../../fly_nose_io/competition/odor_dog/results/) |
| Independent embodied holdout | A correct stop requires a recognizer-issued command and torso within 5 cm of the hidden target after one second of standing. Each of 40 fresh episodes gets two target orders and six wiring/calibration seeds. Native succeeds on all 12 trials in 39 episodes and times out on all 12 in episode 639319. Across 480 trajectories per method the counts are 468 native, 25 shuffled, 37 random and 480 receptor-class means. The same 40 independent episodes underpin each arm. [Registered endpoint](../../../fly_nose_io/competition/odor_dog/CONFIRM_PREREG.md) · [Held-out trajectories](../../../fly_nose_io/competition/odor_dog/confirm/) |
| Chemical identification | A separate 12-way task shows the same selected 4,337-neuron FlyWire olfactory model with 344 terminal projection neurons. Fifty-five chemicals were withheld from development. On 1,200 queries crossed with ten network/calibration seeds, native recognition was 95.025%, shuffled 8.483%, random 8.358% and ordinary receptor-class means 99.250%. The control uses the class mapping that generates the synthetic missing-input patterns. [Assay and raw predictions](../../../fly_nose_io/competition/olfactory_reliability/README.md) |
| Trained neural-network comparison | On a separate panel of 1,200 fresh 12-way queries from the same 55 reserved chemicals, seven repeated seeds produced 8,400 decisions per method. The fly scored 7,912/8,400 (94.19%), one fixed 1,134-to-344 ReLU network 7,258/8,400 (86.40%) and receptor-class means 8,281/8,400 (98.58%). The network trained on 35 other chemicals for 256 episodes, one update per episode and 3,072 labelled pairs total. The paired fly-minus-network interval was +4.02 to +12.17 percentage points. This comparison covers one architecture and training budget. [Protocol](../../../fly_nose_io/competition/learned_nose/CONFIRM_PREREG.md) · [Raw predictions, control results and intervals](../../../fly_nose_io/competition/learned_nose/CONFIRM.md) |
| Which details of the wiring mattered? | The narrower GPU development test used the direct sensory-to-projection-neuron layer and twelve noise settings. With saturating readout, native 56.05% and the label-preserving shuffle 55.78% differ by 0.27 points. The exploratory 95% interval spans −0.52 to +1.07 points. An ordinary mean of positive observations reached 75.59%. This constrains what the film can attribute to individual connections. [GPU conditions, controls and data](../../../fly_nose_io/competition/olfactory_gpu/README.md) |
| Physical microcontroller | A signed iPhone 16 Pro and XIAO ESP32-S3 ran a radio test using the packed 4,337-neuron circuit and BLE inputs. The bar chart shows the board's actual 60 complete half-second windows: 490 enrolled target reports, one teaching window, 59 target intents. The pinned Python replay matched all 60 decisions and all 120 scores at printed precision. This record contains diagnostic LED commands. [Real positive-control readout and replay](../../../fly_nose_io/evidence/xiao-sense/xiao-16-positive-fp32/) |
| Two enrolled phones | In a subsequent optimized physical scan the intended 17 Pro Max target produced zero enrolled reports. The 16 Pro, now a decoy, produced 542. All 65 complete windows reported stop. The trial establishes role-specific behavior for the heard phone. Simultaneous discrimination of two physically heard phones on the XIAO remains open. [Final two-role scan](../../../fly_nose_io/evidence/xiao-sense/xiao-17-optimized/) |
| Physical motor test | This card uses the physical wireless command log and direct operator observation. The battery-powered Bittle X received an operator-triggered three-second forward command. The stand request followed 3.0033 s later. The operator saw its center enter the marked circle and the dog stop upright. Physical stop latency, arrival time and path length were unmeasured. This run did not use phone-guided motion. [Robot receipts](../../../fly_nose_io/competition/untethered/evidence/battery-floor-circle-3s.jsonl) · [Operator observation](../../../fly_nose_io/competition/untethered/evidence/observations.json) |

## Rebuild and verify

Use the same source-model revision, pre-rendered shots and local Piper voice as the [short evidence film](README.md#rebuild). Run these commands from the repository root. The assembly scripts share a caption/audio encoder and use separate output names for the two films.

```sh
clip=docs/research/fly-nose-odor-dog-film
work=$(mktemp -d)
voice=/tmp/flynose-voice/en_US-ljspeech-medium.onnx
model=/tmp/flynose-research-mujoco
export PYTHONPATH="$PWD:$PWD/flybrain/demos/fly-nose/src:$PWD/flybrain/packages/flybrain-data/src"
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MUJOCO_GL=egl \
  uv run --no-project --python 3.12 --with mujoco==3.3.7 --with scipy --with pandas --with pyarrow --with pillow \
  python "$clip/render_motion.py" --model "$model" --out "$work/shots"
uv run --no-project --python 3.12 --with piper-tts==1.9.0 \
  python docs/research/fly-nose-film-final/voice.py "$voice" "$work/waves" --script "$clip/submission-narration.json"
uv run --no-project --python 3.12 --with pillow \
  python "$clip/submission.py" --waves "$work/waves" --shots "$work/shots" --out "$work/rendered"
uv run --no-project --python 3.12 --with pillow python "$clip/verify.py" "$work/rendered" --submission
```

The short and full cuts both use recorded physics poses. The fingerprint graphic derives from the Hallem and Carlson assay in DoOR.data, distributed under CC BY-SA 4.0. The film attributes FlyWire Consortium, Neuraffica, Petoi, Graves Reid, Marc Hesse, Scallywag, OpenPlan3D and the Piper LJ Speech voice. [Source revisions, attribution, licenses and notices](README.md#credits)

## Export verification

The final container is 2:14.500 with 3,362 H.264 frames at 25 fps, 1280 × 720 resolution, and 48 kHz mono AAC. FFmpeg decoded the entire audio and video streams. Integrated speech loudness was −16.6 LUFS and true peak −1.1 dBTP. The verifier checked all ten chapter boundaries and matched the 39 ordered subtitle cues word for word to the narration script. The last cue ends at 2:14.061. Every chapter midpoint was visually inspected after the final encode, including the revised chemical-profile card and the separate trained-network comparison.

The local MP4 is 4,416,962 bytes. Its SHA-256 is `acf62bb7c21000eb911753bda29390a99946f0c72039953925025dd25515b32b`. The [caption file](submission.en.srt) has SHA-256 `84b214152847b790f35a48ce57f508bc0c42dcabe845ef1959357fd76fc15e56`. The prior 60.4-second evidence clip and 2:57 alternate master retained their original SHA-256 digests `9b52f224920aeaab0647e96426809326b59a96ae7018ac61ae5de1ada552fcad` and `b2f91c30d62c5bbc8172120bdf46a98c863cb4e28659596a8c37c9b6844ee108`.
