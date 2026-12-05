# Fly Nose judging cut

[Play the narrated film](fly-nose-judging-cut.mp4) · [Read the English captions](fly-nose.en.srt) · [Scene timings](chapters.json)

The 2:19.80 film uses recorded simulation trials, computed fly-circuit activity and host benchmarks. The physical-phone chapter still needs a device recording. Nobody has observed a physical robot run in these trials. This local candidate has not been submitted. The matched navigation panel in this cut is the original 16-case diagnostic at team revision ed6d4f4.

## What appears on screen

| Time | Evidence |
|---|---|
| 0:00–0:24 | The arm-free, photo-based V2 Bittle visual proxy and the right-hemisphere FlyWire extraction. |
| 0:24–0:54 | A computed pattern in each of 2,597 Kenyon cells for three synthetic input windows. An independent three-seed rerun compares the same recognition metric with original, rewired and random connections. |
| 0:54–1:20 | Recorded point-motion trials in the captured venue. The first two use the circuit. The chair test uses a separately identified scripted probe and independent stop. |
| 1:20–1:36 | Sixteen matched navigation starts, two arrivals per controller. The filled squares show which starts succeeded, in recorded trial order. |
| 1:36–1:46 | A separate Bittle V1 MuJoCo gait experiment showing body movement after command expiry. |
| 1:46–1:55 | Warm single-window dense and sparse model timings on the RTX Spark N1X ARM CPU. |
| 1:55–2:10 | Linux JavaScript reference checks for the standalone replay. The physical-phone shot can replace this card. |
| 2:10–2:20 | Credits and a proposed motion probe. |

[Original clips, logs and rebuild instructions](../fly-nose-video/README.md) · [Navigation methods](../fly-nose-comparison/README.md) · [On-site compute measurement](../fly-nose-device/README.md) · [Phone replay](../fly-nose-phone/README.md) · [Team plan and entry evidence](../fly-nose-event-rules.md)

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

## Delivery verification

The distributed MP4 decoded all 3,355 frames and the complete narration stream. It is 1280 × 720, 24 fps, H.264 with 48 kHz mono AAC and 26 English captions. Measured loudness is −16.7 LUFS integrated, with a −1.2 dB true peak. Twelve chapter-midpoint images were inspected for readability. The signed-in account, private repository details, room photos and Bluetooth device addresses do not appear in the cut.

SHA-256: `7351d1c7ebfcbf24653268989d9ddfc4b9fb793dcc1c20d13926dbc3f56f025d`.

## Credits

FlyWire Consortium, Dorkenwald et al. and Schlegel et al. supplied the v783 connectivity and annotations, CC BY 4.0. The team selected a right-side subgraph, thresholded neuron pairs and computed the panels shown. [Dataset](https://doi.org/10.5281/zenodo.10676866) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

Required Notice: Copyright (c) 2026 Neuraffica, Inc. (https://neuraffica.com)

The Fly Nose model builds on the Neuraffica flybrain kit. Room geometry came from the team's OpenPlan3D capture. Petoi's official meshes and the Graves Reid and Marc Hesse MuJoCo adaptations inform the simulated gait body. The opening robot is the team's separately drawn SolidCraft V2 proxy. [Starter-kit license](../../../flybrain/LICENSE.md) · [Model sources and notices](../../../fly_nose_io/models/bittle_x/SOURCES.md) · [V2 model provenance](../../../fly_nose_io/models/bittle_x_v2/README.md)
