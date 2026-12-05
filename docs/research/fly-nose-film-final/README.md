# Fly Nose judging cut

[Play the narrated film](fly-nose-judging-cut.mp4) · [Read the English captions](fly-nose.en.srt) · [Scene timings](chapters.json)

The 2:52.30 film follows a fly-circuit selector and a strongest-signal selector through the same simulated two-phone search. The 48-field trials use kinematic motion. MuJoCo trials close the radio and control loop through a simulated Bittle body and test a stop against a wall from the venue scan. The film also includes the computed fly-circuit activity and ARM64 host measurements. The physical-phone chapter still needs an observed device recording. The submission candidate has not been submitted.

## What appears on screen

| Time | Evidence |
|---|---|
| 0:00–0:17 | An arm-free, photo-based V2 Bittle visual and the 4,337 selected FlyWire neurons. |
| 0:17–0:46 | Two enrolled phones in a kinematic room simulation. In seed 4001 the fly reaches the target and the strongest-signal selector reaches the decoy. All 48 paired fields appear beside the replay. |
| 0:46–1:15 | Kenyon-cell responses to synthetic input, followed by the target-given 75-field steering benchmark. All four plotted methods receive the target’s windows. |
| 1:15–1:32 | 3D replay of logged kinematic poses from the first conventional-probe miss recovered by the estimator in the milder field family. The map shows viewer ground truth. |
| 1:32–1:47 | 48 paired kinematic fields. Both spatial-fit methods reach 32 targets, the simple probe 5 and the stock fly 2. The unchanged fit reaches zero on the severe transfer panel. |
| 1:47–2:02 | A scanned wall cuts the forward command with the simulated torso 16.00 cm away. The target and decoy are both audible. Removing only that wall lets the conventional probe move through the same pose. |
| 2:02–2:20 | Side-by-side replay of MuJoCo body and joint trajectories on a flat floor. Both robots run the fly policy. Gait restart times out, while resumed gait reaches the 7 cm goal at 9.05 simulated seconds. |
| 2:20–2:28 | The signal-strength probe also reaches the straight target at 9.05 s. A target 24 cm to the side defeats both controllers. |
| 2:28–2:35 | Warm single-window inference on the RTX Spark N1X ARM CPU. |
| 2:35–2:47 | The portable Swift part of the iPhone app runs on ARM64 Linux and matches every cell decision from 42 Python windows. This chapter accepts a real device recording. |
| 2:47–2:52 | Credits. |

## Reading the evidence

The [two-phone insert](two-phone-trials.mp4) shows the first held-out seed where the fly reached its taught target and strongest signal reached the decoy. It plots recorded decision poses and terminal positions. The simulated target pose, decoy pose and colors are viewer annotations. Each selector drives the same movement method. In 48 cases, target/decoy arrivals respectively were 27/0 for fly connectivity, 5/26 for strongest signal, 28/0 for exact UUID and 27/0 for rewired. The remaining cases timed out or hit an obstacle. Zero decoy arrivals can coexist with wrong selections during a path. The shared safety supervisor checked target presence independently for all methods. The fly wiring changed which candidate was used compared with strongest signal, while exact UUID and rewired controls matched or exceeded its arrival count. [Dual-source design](../../../fly_nose_io/competition/navigation/dual/PROTOCOL.md) · [Results](../../../fly_nose_io/competition/navigation/dual/results/heldout.json)

The primary team steering benchmark comprises 1,350 held-out trials on 75 fields across all arms. The film plots four target-given arms. The fly arrived in 43/225 runs (19.1%), rewired in 46/225 (20.4%), no-learning in 18/225 (8.0%) and filtered RSSI in 19/75 (25.3%). Neural policies pool three seeds. Arrival is within 0.5 m in 180 simulated seconds. With field-cluster bootstrap, the fly’s paired success difference against no-learning was +11.1 percentage points (95% interval +4.0 to +19.1). Against filtered RSSI it was −6.2 points (−13.3 to +0.4). The chart recounts the checked-in trial CSV at build time. [Full benchmark and intervals](../../../flybrain/demos/fly-nose/results/summary.md) · [Trial rows](../../../flybrain/demos/fly-nose/results/trials.csv)

The [24-second 3D shot](heldout-3d.mp4) reconstructs seed 1000 of the separate spatial-fit panel. [Trace schema, camera, selection rule, licenses and standalone reproduction](HELDOUT.md) · [Wiring and recognition tests](../../../fly_nose_io/competition/recognition/README.md) · [Radio transfer](../../../fly_nose_io/competition/navigation/results/transfer.json)

The wall chapter crops the right-hand terminal pose in the [scanned-room MuJoCo still](../../../fly_nose_io/competition/venue_body/venue-cutoffs.png). With both emitters active, the simulated geometry sensor cut forward motion at 2.162 s, 15.997 cm from torso to wall. Twelve milliseconds earlier the target packet was −64 dBm and the decoy −40 dBm. The torso subsequently moved 1.04 cm from its cutoff pose. Both controllers triggered the stop. In the probe’s wall-removal control the body reached the same pose at 2.162 s and kept moving, with the next solid 1.326 m away. All four venue tests passed again during the edit. [Trial records and control](../../../fly_nose_io/competition/venue_body/README.md) · [Wall-removal test](../../../fly_nose_io/competition/venue_body/test_venue.py)

The [15-second gait comparison](../../../fly_nose_io/competition/embodied/bittle-closed-loop.mp4) shows the V1 model on a flat floor. Every 20 ms body and joint pose comes from a saved closed-loop trial. Synthetic radio depends on the simulated body’s position. Replay runs at real simulated speed, with one second on the start pose and a final hold. The gold ring marks the 7 cm arrival radius around the target 24 cm ahead. The independent variable is whether the gait restarts or resumes once a new 250 ms command arrives. The alternate case places the target 24 cm to the side. Actual BiBoard gait phase remains unmeasured. [Initial trials](../../../fly_nose_io/competition/embodied/results/measurements.json) · [Gait-phase follow-up](../../../fly_nose_io/competition/embodied/PHASE.md) · [Follow-up results](../../../fly_nose_io/competition/embodied/results/phase/measurements.json) · [Swift test record](../../../fly_nose_io/iphone/tests/SWIFT.md)

[Earlier clips and circuit still](../fly-nose-video/README.md) · [On-site compute measurement](../fly-nose-device/README.md) · [Phone replay](../fly-nose-phone/README.md) · [Entry checklist](../fly-nose-event-rules.md)

## Replace the phone chapter

Film the iPhone in landscape with another camera in one uninterrupted take. For the [offline phone replay](../fly-nose-phone/README.md), show a finger tapping **Run circuit on this device** and hold on the reference checks and timings. For the [native scanner](../../../fly_nose_io/iphone/README.md), show the enrolled session teaching and at least one subsequent observation. Record the model and iOS version, name the input as fixed packets or live radio, and keep the original recording.

Copy `narration.json` and edit the `phone` lines to match what the camera recorded. Supply that script to both build commands below. Use `--phone-footage /path/to/phone.mov` in the film command. It plays the replacement at normal speed from its first frame, fits the frame without stretching, and uses the newly recorded narration. The narration duration sets this chapter's length. Trim any lead-in first and ensure the take covers the entire chapter. Credits and all other chapters keep their own timings.

## Rebuild locally

Use Python 3.12, Pillow, FFmpeg with H.264/AAC/libass and the Liberation fonts. The neural voice is Piper 1.9.0 with the English LJ Speech medium voice. The model card credits Bryce Beattie and the public-domain LJ Speech recordings. The voice model downloads from a pinned revision. The film contains synthetic narration. [Voice model card](https://huggingface.co/rhasspy/piper-voices/blob/a6a610ca99eea18a5730d7db5b46ad129b80d5ac/en/en_US/ljspeech/medium/MODEL_CARD) · [LJ Speech dataset](https://keithito.com/LJ-Speech-Dataset/)

Run from this directory. Voice synthesis can produce small timing variations between rebuilds. The editor writes the English SRT and scene times from the actual PCM durations, burns in the captions, and applies loudness normalization. For human narration, supply one 22,050 Hz mono signed-16-bit PCM WAV per line with the same scene ID and zero-based line index.

```sh
mkdir -p /tmp/fly-nose-voice /tmp/fly-nose-lines /tmp/fly-nose-cut
voice_url=https://huggingface.co/rhasspy/piper-voices/resolve/a6a610ca99eea18a5730d7db5b46ad129b80d5ac/en/en_US/ljspeech/medium
for spec in en_US-ljspeech-medium.onnx en_US-ljspeech-medium.onnx.json; do
  curl --fail --location "$voice_url/$spec" --output "/tmp/fly-nose-voice/$spec"
done
uv run --no-project --python 3.12 --with piper-tts==1.9.0 python voice.py \
  /tmp/fly-nose-voice/en_US-ljspeech-medium.onnx /tmp/fly-nose-lines
uv run --no-project --python 3.12 --with pillow python make_film.py \
  /tmp/fly-nose-lines --out /tmp/fly-nose-cut
ffmpeg -v error -i /tmp/fly-nose-cut/fly-nose-judging-cut.mp4 -f null -
```

To rebuild the two-source insert, run `uv run --no-project --python 3.12 --with mujoco==3.3.7 --with pillow python render_duel.py` from this directory. The warp-free map advances only at logged decision samples and the terminal pose. The encoded insert runs 23 seconds at 24 fps. The full film scales the two kinematic inserts to their narrated chapter lengths. It plays the separate physics clip at normal speed and holds the result until the narration finishes.

## Delivery verification

The 5,808,831-byte MP4 decoded all 4,133 video frames and its complete narration stream. It is 1280 × 720, 24 fps, H.264 with 48 kHz mono AAC. All 40 English caption cues are ordered and end within the film. Measured loudness is −16.7 LUFS integrated, with a −1.0 dB true peak. All 13 chapter midpoints and the arrival and timeout frames in the physics segment were inspected. The signed-in account, private repository details, room photos and Bluetooth device addresses do not appear in the cut.

SHA-256: `03650ec83f7c960c1ce58a847050baccb6dc73a9eb3734c1b2bfdaecb917b930`.

## Credits

FlyWire Consortium, Dorkenwald et al. and Schlegel et al. supplied the v783 connectivity and annotations, CC BY 4.0. The team selected a right-side subgraph, thresholded neuron pairs and computed the panels shown. [Dataset](https://doi.org/10.5281/zenodo.10676866) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

Required Notice: Copyright (c) 2026 Neuraffica, Inc. (https://neuraffica.com)

The Fly Nose model builds on the Neuraffica flybrain kit. Room geometry came from the team's OpenPlan3D capture. Petoi's official meshes and the Graves Reid and Marc Hesse MuJoCo adaptations inform the simulated gait body. The opening robot is the team's separately drawn SolidCraft V2 proxy. [Starter-kit license](../../../flybrain/LICENSE.md) · [Model sources and notices](../../../fly_nose_io/models/bittle_x/SOURCES.md) · [V2 model provenance](../../../fly_nose_io/models/bittle_x_v2/README.md)
