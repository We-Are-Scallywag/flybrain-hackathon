# Fly Nose judging cut

[Play the narrated film](fly-nose-judging-cut.mp4) · [Read the English captions](fly-nose.en.srt) · [Scene timings](chapters.json)

The 2:18.90 film follows a fly-circuit selector and a strongest-signal selector through the same simulated two-phone search. It uses recorded held-out decisions, a second 3D search replay, computed fly-circuit activity and host benchmarks. The physical-phone chapter still needs an observed device recording. The submission candidate has not been submitted.

## What appears on screen

| Time | Evidence |
|---|---|
| 0:00–0:18 | An arm-free, photo-based V2 Bittle visual and a description of the 4,337 selected FlyWire neurons. |
| 0:18–0:45 | Two phones with concealed target labels. On seed 4001 the fly circuit reaches the target and the strongest-RSSI selector reaches the decoy. The chart reports all 48 paired fields, including exact UUID and rewired controls. |
| 0:45–1:13 | Measured Kenyon-cell patterns for synthetic input, wiring-control scores and new held-out rank accuracy against direct token matching. |
| 1:13–1:29 | 3D pose replay of the first conventional-probe miss recovered by the multi-position estimator in the milder field family. A viewer map shows ground truth. The policy receives radio windows and heading. |
| 1:29–1:44 | 48 paired navigation fields with all four methods. Both spatial-fit methods reach 32 targets, the simple probe 5 and the stock fly 2. The original spatial fit reaches zero targets on a severe distortion transfer panel. |
| 1:44–1:56 | Separate scripted obstacle and 3D gait clips show that an independent stop overrides motion and that a virtual body travels after command cutoff. |
| 1:56–2:03 | Warm single-window inference on the RTX Spark N1X ARM CPU. |
| 2:03–2:14 | Linux JavaScript reference checks for the offline phone-compatible replay. Replace this segment with a real recording when available. |
| 2:14–2:19 | Credits. |

## Reading the evidence

The [two-phone insert](two-phone-trials.mp4) shows the first held-out seed where the fly reached its taught target and strongest signal reached the decoy. It plots recorded decision poses and terminal positions. The simulated target pose, decoy pose and colors are viewer annotations. Each selector drives the same movement method. In 48 cases, target/decoy arrivals respectively were 27/0 for fly connectivity, 5/26 for strongest signal, 28/0 for exact UUID and 27/0 for rewired. The remaining cases timed out or hit an obstacle. Zero decoy arrivals can coexist with wrong selections during a path. The shared safety supervisor checked target presence independently for all methods. The fly wiring changed which candidate was used compared with strongest signal, while exact UUID and rewired controls matched or exceeded its arrival count. [Dual-source design](../../../fly_nose_io/competition/navigation/dual/PROTOCOL.md) · [Results](../../../fly_nose_io/competition/navigation/dual/results/heldout.json)

The [24-second 3D shot](heldout-3d.mp4) reconstructs seed 1000 of the separate spatial-fit panel. [Trace schema, camera, selection rule, licenses and standalone reproduction](HELDOUT.md) · [Wiring and recognition tests](../../../fly_nose_io/competition/recognition/README.md) · [Radio transfer](../../../fly_nose_io/competition/navigation/results/transfer.json)

[Earlier clips and circuit still](../fly-nose-video/README.md) · [On-site compute measurement](../fly-nose-device/README.md) · [Phone replay](../fly-nose-phone/README.md) · [Entry checklist](../fly-nose-event-rules.md)

## Replace the phone chapter

Film the iPhone in landscape with another camera. Show the physical phone and a finger tapping **Run circuit on this device** in one uninterrupted take. Hold the displayed cell checks and timings long enough to read them. Record the phone model and iOS version. Say whether its input was fixed packets or a live capture. Preserve that original clip when editing.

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

To rebuild the two-source insert, run `uv run --no-project --python 3.12 --with mujoco==3.3.7 --with pillow python render_duel.py` from this directory. The warp-free map advances only at logged decision samples and the terminal pose. The encoded insert runs 23 seconds at 24 fps. The full film scales the two inserts to their narrated chapter lengths.

## Delivery verification

The distributed MP4 decoded all 3,332 frames and the complete narration stream. It is 1280 × 720, 24 fps, H.264 with 48 kHz mono AAC and 33 English captions. Measured loudness is −16.8 LUFS integrated, with a −1.2 dB true peak. Twelve chapter-midpoint images were inspected for readability. The signed-in account, private repository details, room photos and Bluetooth device addresses do not appear in the cut.

SHA-256: `2ba8690c441a1248ebd8a29a6026bbdfd4ae84605d729e218238a30bc338d4c2`.

## Credits

FlyWire Consortium, Dorkenwald et al. and Schlegel et al. supplied the v783 connectivity and annotations, CC BY 4.0. The team selected a right-side subgraph, thresholded neuron pairs and computed the panels shown. [Dataset](https://doi.org/10.5281/zenodo.10676866) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

Required Notice: Copyright (c) 2026 Neuraffica, Inc. (https://neuraffica.com)

The Fly Nose model builds on the Neuraffica flybrain kit. Room geometry came from the team's OpenPlan3D capture. Petoi's official meshes and the Graves Reid and Marc Hesse MuJoCo adaptations inform the simulated gait body. The opening robot is the team's separately drawn SolidCraft V2 proxy. [Starter-kit license](../../../flybrain/LICENSE.md) · [Model sources and notices](../../../fly_nose_io/models/bittle_x/SOURCES.md) · [V2 model provenance](../../../fly_nose_io/models/bittle_x_v2/README.md)
