# A dog with a fly’s nose

[Full judging alternate and evidence](SUBMISSION.md) · [Play the 60.4-second evidence film](odor-dog-evidence.mp4) · [English captions](odor-dog.en.srt) · [Chapter times](chapters.json)

A virtual Bittle walks past two odor stations in the team's scanned room. The fly circuit can request a stop when a station's measured chemical profile matches the enrolled example. On 480 held-out simulated runs per method, native wiring stopped correctly 468 times, shuffled wiring 25, random wiring 37 and receptor-class averaging 480. A separate physical bench chapter shows a real iPhone radio capture and on-chip diagnostic decisions. The soundtrack uses synthetic English narration. This standalone cut has not been submitted.

## What the film shows

| Start | Evidence |
|---|---|
| 0:00 | The first nominal development episode, 618200, with the enrolled target in the near station. The gold ring marks ethyl decanoate and blue marks methanol. The native circuit requested stop at 2.30 simulated seconds. The inset shows collision footprints from the OpenPlan3D capture and the location of the test aisle. |
| 0:08.64 | An independent chemical identification experiment used 55 withheld measured odor profiles, twelve odors per episode and simulated disjoint sensory-neuron samples. The card recounts 1,200 queries crossed with ten wiring/calibration seeds. Native accuracy was 95.03%, shuffled 8.48%, random 8.36% and class mean 99.25%. |
| 0:20.32 | The immediately following record repeats the first episode with the target at the far station. Native and shuffled robots receive the same inputs. The native circuit passed the near decoy at 2.30 s and requested stop at 6.56 s. Its final torso position after one second of standing was 2.54 cm from the target. The shuffled robot kept walking until its 9.50 s timeout. The lower panel gives results from the separate registered embodied holdout, 40 fresh episodes × two station orders × six seeds. Each arm ran its own physics trajectory. |
| 0:38.44 | A separate one-layer GPU development experiment compared noise-perturbed measurements from 55 development chemicals. Saturating readout gave native 56.05%, a glomerulus-preserving shuffle 55.78%, and ordinary positive-observation pooling 75.59%. The 0.27-point native difference from the anatomically matched shuffle has an exploratory interval of −0.52 to +1.07. |
| 0:49.08 | Actual XIAO ESP32-S3 and enrolled iPhone 16 Pro. Each bar counts accepted target advertisements in one completed 500 ms device window. The 30 s record contains 490 target reports, zero decoy reports, one teaching window and 59 target LED intents. The Python circuit matched all 60 reported selections. Robot gait was outside the output path for this test. |

The chemical holdout and the robot simulation use the team’s selected 4,337-neuron fly olfactory circuit and 344 PN outputs. The GPU control comparison uses only its direct ORN-to-PN projection. The chip test uses a BLE advertising identifier and received signal strength as input. These experiments address different questions. The class-mean control had the highest score in both held-out tasks. [Chemical design and scores](../../../fly_nose_io/competition/olfactory_reliability/README.md) · [Embodied design](../../../fly_nose_io/competition/odor_dog/CONFIRM_PREREG.md) · [Embodied held-out results](../../../fly_nose_io/competition/odor_dog/confirm/summary.json) · [GPU grid and controls](../../../fly_nose_io/competition/olfactory_gpu/README.md) · [Physical chip and replay](../../../fly_nose_io/evidence/xiao-sense/xiao-16-positive-fp32/)

## Motion, measurements and timing

The opening and split screen use the first two records in each frozen development trace regardless of their outcomes. The source is the team's eight-actuator V1 Bittle proxy with Petoi-derived meshes, 28 wall boxes, 31 furniture boxes and the original flat floor. Each video frame uses one of the logged 20 ms, 16-coordinate MuJoCo poses. At 25 fps the renderer takes every second saved sample. It recomputes geometry transforms from that pose without generating any new movement. After a trial's standing interval ends, the last pose and its clock stay visible. Ring radius is 2.5 cm, the model’s virtual odor sensing distance. The colored rings and map dot are viewer annotations. Chosen station assignment, coordinates and scoring radius never enter the recognition circuit. [Frozen first-episode protocol](../../../fly_nose_io/competition/odor_dog/PROTOCOL.md) · [First-episode station identities](../../../fly_nose_io/competition/odor_dog/results/worlds.json) · [Pose results](../../../fly_nose_io/competition/odor_dog/results/)

The verify script decoded all 1,508 video frames and the entire audio stream. It checked 13 ordered subtitle cues, all chapter boundaries, 3,194 timestamped joint poses from the first paired episode across four arms, and the final target distance from the map coordinates. Maximum native-to-map discrepancy was 8.9 × 10⁻¹⁶ m. The verifier recounted each of the four 480-run held-out totals using a recognizer-triggered stop and final geometric distance ≤5 cm. All five chapter midpoints and both sides at the decoy, target stop and timeout were inspected visually.

The container is H.264 1280 × 720 at 25 fps with 48 kHz mono AAC. Integrated loudness was −16.9 LUFS and true peak −1.3 dBTP. The final spoken cue ends at 59.882 s. Video duration is 60.320 s, encoded container duration 60.400 s and file size 2,458,224 bytes. MP4 SHA-256 is `9b52f224920aeaab0647e96426809326b59a96ae7018ac61ae5de1ada552fcad`. SRT SHA-256 is `6d191680564aca36d68dc9fe7076958b5067668084d7c0385e6320553457bcab`.

## Rebuild

Start at the repository root. Use the [pinned Bittle MuJoCo checkout](https://github.com/MarcHesse/bittle-mujoco/tree/e00a6ab1495c421c0ed522cdf4eb1d3fc436c249) and the [voice setup](../fly-nose-film-final/README.md). The renderer used one EGL context at 660 × 360 and rendered the two robot views sequentially. FFmpeg encoded video on CPU.

```sh
export PYTHONPATH="$PWD:$PWD/flybrain/demos/fly-nose/src:$PWD/flybrain/packages/flybrain-data/src"
clip=docs/research/fly-nose-odor-dog-film
work=$(mktemp -d)
model=/tmp/flynose-research-mujoco
voice=/tmp/flynose-voice/en_US-ljspeech-medium.onnx
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MUJOCO_GL=egl \
  uv run --no-project --python 3.12 --with mujoco==3.3.7 --with scipy --with pandas --with pyarrow --with pillow \
  python "$clip/render_motion.py" --model "$model" --out "$work/shots"
uv run --no-project --python 3.12 --with piper-tts==1.9.0 \
  python docs/research/fly-nose-film-final/voice.py "$voice" "$work/waves" --script "$clip/narration.json"
uv run --no-project --python 3.12 --with pillow \
  python "$clip/make_segment.py" --waves "$work/waves" --shots "$work/shots" --out "$work/rendered"
python "$clip/verify.py" "$work/rendered"
```

Piper can yield slight differences in spoken duration on a rebuild. The assembler checks a 40–65 s duration and generates the SRT against the actual audio. The verifier can also be run directly on the committed media.

## Credits

Hallem and Carlson measured the receptor responses and Münch and Galizia supplied DoOR.data. The numerical analysis derives from the team's 23-channel subset of the `Hallem.2006.EN` assay under CC BY-SA 4.0. FlyWire Consortium, Dorkenwald et al. and Schlegel et al. supplied v783 connectivity and annotations under CC BY 4.0. Neuraffica supplied the starter kit. Required Notice: Copyright (c) 2026 Neuraffica, Inc. (https://neuraffica.com). Petoi, Graves Reid and Marc Hesse supplied the upstream mesh and dynamics components. Scallywag supplied the room capture, analysis and simulator adaptation. Piper’s LJ Speech voice supplied the synthetic narration. [DoOR attribution and modifications](../../../fly_nose_io/competition/olfactory_reliability/data/LICENSE.md) · [Primary olfaction study](https://doi.org/10.1016/j.cell.2006.01.050) · [FlyWire dataset](https://doi.org/10.5281/zenodo.10676866) · [Starter-kit license](../../../flybrain/LICENSE.md) · [Petoi and MuJoCo geometry licenses](../../../fly_nose_io/models/bittle_x/SOURCES.md) · [Voice model card](https://huggingface.co/rhasspy/piper-voices/blob/a6a610ca99eea18a5730d7db5b46ad129b80d5ac/en/en_US/ljspeech/medium/MODEL_CARD)
