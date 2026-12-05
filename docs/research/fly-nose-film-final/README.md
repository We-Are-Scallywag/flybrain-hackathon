# Fly Nose judging cut

[Play the narrated film](fly-nose-judging-cut.mp4) · [Read the English captions](fly-nose.en.srt) · [Scene timings](chapters.json)

The 2:51.00 private team master follows a simulated robot that must choose between two phones. It shows where one-shot learning helped steering, how the original fly wiring performed against shuffled wiring and a field-overlap matcher, and what the physical robot acknowledged. All on-screen robot movement comes from logged simulation traces. The physical chapter uses the actual USB and radio trial records. The audio is synthetic narration. The film has not been submitted.

## What appears on screen

| Time | Evidence |
|---|---|
| 0:00–0:19 | Photo-based V2 Bittle model and the 4,337 selected FlyWire neurons. |
| 0:19–0:48 | Two enrolled phones in a kinematic room simulation. In seed 4001 the fly reaches the target and the loudest-signal selector reaches the decoy. Results from all 48 paired fields appear beside the replay. |
| 0:48–0:59 | Kenyon-cell activity under weaker target and louder decoy input. |
| 0:59–1:17 | One noisy synthetic learning advert and ten candidates. Across 900 trials per approach, fly wiring picked the target 27.0% of the time, shuffled wiring 36.7%, and the Jaccard field-overlap matcher 59.2%. |
| 1:17–1:33 | Population-code steering on 75 unseen simulated fields with target identity supplied. Filtered signal strength reaches 25.3%, fly 18.2%, shuffled 18.7%, and fly without learning 5.3%. |
| 1:33–1:50 | 3D replay of logged kinematic poses from the first conventional-probe miss recovered by the estimator. The map shows the viewer ground truth. |
| 1:50–2:04 | On 48 paired kinematic fields, both spatial-fit methods reach 32 targets, the simple probe 5 and the stock fly 2. The unchanged fit reaches zero on the severe transfer panel. |
| 2:04–2:20 | A scanned wall cuts forward motion when the simulated torso is 16.00 cm away. Removing that wall lets the conventional probe continue through the same pose. |
| 2:20–2:35 | MuJoCo trial replay. Restarting the gait times out. Resuming the gait reaches the goal at 9.05 simulated seconds, as does the signal-strength control. |
| 2:35–2:46 | The Bittle acknowledges a replay-driven buzzer command. A separate 30-second live radio trial hears zero enrolled packets and sends no gait command. |
| 2:46–2:51 | Conclusions and credits. |

## Reading the evidence

The [two-phone insert](two-phone-trials.mp4) shows the first held-out seed where the fly reached its taught target and strongest signal reached the decoy. It plots recorded decision poses and terminal positions. The simulated target pose, decoy pose and colors are viewer annotations. Each selector drives the same movement method. In 48 cases, target/decoy arrivals respectively were 27/0 for fly connectivity, 5/26 for strongest signal, 28/0 for exact UUID and 27/0 for rewired. The remaining cases timed out or hit an obstacle. Zero decoy arrivals can coexist with wrong selections during a path. The shared safety supervisor checked target presence independently for all methods. The fly wiring changed which candidate was used compared with strongest signal, while exact UUID and rewired controls matched or exceeded its arrival count. [Dual-source design](../../../fly_nose_io/competition/navigation/dual/PROTOCOL.md) · [Results](../../../fly_nose_io/competition/navigation/dual/results/heldout.json)

The preregistered recognition task teaches each method one synthetic advert, drops or replaces fields independently, and presents ten candidates including nine louder decoys. Of 900 matched trials per method, the fly correctly selected 243, shuffled wiring 330 and the strongest conventional matcher 533. Jaccard scores the intersection of advertised fields divided by their union. Fly minus shuffled was −9.7 percentage points (paired 95% bootstrap interval −12.9 to −6.4). This test measures recognition in corrupted synthetic packets. The 48-field duel measures arrival with intact session IDs. The figure recounts the raw trial rows at build time. [Preregistered rules](../../../flybrain/demos/fly-nose/results/recognition/PREREG.md) · [All six methods and intervals](../../../flybrain/demos/fly-nose/results/recognition/summary.md) · [Trial rows](../../../flybrain/demos/fly-nose/results/recognition/trials.csv)

The 75-field panel uses the team’s current population-code readout. Of 1,050 held-out trials across all arms, the fly reached the target in 41/225, shuffled in 42/225, no-learning in 12/225 and filtered RSSI in 19/75. Neural policies pool three seeds. The chart counts arrivals within 0.5 m in 180 simulated seconds. The fly gained 12.9 percentage points over no learning (field-cluster bootstrap 95% interval +6.7 to +20.0). Its difference from filtered RSSI was −7.1 points (−17.3 to +2.7) and from shuffled wiring −0.4 points (−8.0 to +7.1). The earlier scalar-readout version returned 19.1%, 20.4%, 8.0% and 25.3% for those same arms. [Team scorecard](../../../flybrain/demos/fly-nose/results/RESULTS-CARD.md) · [Current benchmark and intervals](../../../flybrain/demos/fly-nose/results/pop/summary.md) · [Current trial rows](../../../flybrain/demos/fly-nose/results/pop/trials.csv) · [Earlier readout](../../../flybrain/demos/fly-nose/results/summary.md)

In the physical chapter, virtual HCI reports drove the circuit on the Spark CPU. The selected target prompted one USB buzzer request to the identified Bittle X. Its token reply arrived 402.8 ms later. The receipt establishes a command exchange. The video includes no buzzer recording. In the distinct live two-phone attempt, zero enrolled reports reached the receiver in 30 seconds, preflight ended before the serial device opened, and the trial record has zero accepted motion commands. [Buzzer receipt](../../../fly_nose_io/actuator/recognition-cue-receipt.json) · [Live trial](../../../fly_nose_io/competition/live_search/evidence/trial.jsonl) · [Radio capture](../../../fly_nose_io/competition/live_search/evidence/preflight.raw.jsonl)

The [24-second 3D shot](heldout-3d.mp4) reconstructs seed 1000 of the separate spatial-fit panel. [Trace schema, camera, selection rule, licenses and standalone reproduction](HELDOUT.md) · [Wiring and recognition tests](../../../fly_nose_io/competition/recognition/README.md) · [Radio transfer](../../../fly_nose_io/competition/navigation/results/transfer.json)

The wall chapter crops the right-hand terminal pose in the [scanned-room MuJoCo still](../../../fly_nose_io/competition/venue_body/venue-cutoffs.png). With both emitters active, the simulated geometry sensor cut forward motion at 2.162 s, 15.997 cm from torso to wall. Twelve milliseconds earlier the target packet was −64 dBm and the decoy −40 dBm. The torso subsequently moved 1.04 cm from its cutoff pose. Both controllers triggered the stop. In the probe’s wall-removal control the body reached the same pose at 2.162 s and kept moving, with the next solid 1.326 m away. All four venue tests passed again during the edit. [Trial records and control](../../../fly_nose_io/competition/venue_body/README.md) · [Wall-removal test](../../../fly_nose_io/competition/venue_body/test_venue.py)

The [15-second gait comparison](../../../fly_nose_io/competition/embodied/bittle-closed-loop.mp4) shows the V1 model on a flat floor. Every 20 ms body and joint pose comes from a saved closed-loop trial. Synthetic radio depends on the simulated body’s position. Replay runs at real simulated speed, with one second on the start pose and a final hold. The gold ring marks the 7 cm arrival radius around the target 24 cm ahead. The independent variable is whether the gait restarts or resumes once a new 250 ms command arrives. The alternate case places the target 24 cm to the side. Actual BiBoard gait phase remains unmeasured. [Initial trials](../../../fly_nose_io/competition/embodied/results/measurements.json) · [Gait-phase follow-up](../../../fly_nose_io/competition/embodied/PHASE.md) · [Follow-up results](../../../fly_nose_io/competition/embodied/results/phase/measurements.json) · [Swift test record](../../../fly_nose_io/iphone/tests/SWIFT.md)

[Earlier clips and circuit still](../fly-nose-video/README.md) · [On-site compute measurement](../fly-nose-device/README.md) · [Phone replay](../fly-nose-phone/README.md) · [Entry checklist](../fly-nose-event-rules.md)

## Optional observed device insert

The complete cut includes a physical evidence card. If the team supplies an observed phone or Bittle recording, the editor can replace the chapter at 2:35. Keep the original take and identify whether it shows replay or a live signal. Review the visible result against the corresponding receipt before changing the narration.

Copy `narration.json` and update the `phone` lines to match the footage. Pass `--script /path/to/edited.json` to both rebuild commands and add `--phone-footage /path/to/observed.mov` to `make_film.py`. The editor plays the picture at normal speed, uses the supplied narration as the audio, and sizes the chapter to those lines. Trim lead-in and supply enough footage to cover the chapter. The export checks both picture and encoded container duration against the three-minute limit.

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

FFmpeg decoded all 4,103 video frames and the complete mono narration. FilmCraft CLI 0.17.0 and FFprobe identified H.264, 1280 × 720, 24 fps and 48 kHz AAC. Video duration is 170.958 s and container duration is 171.000 s. The 40 English cues are ordered, with the last ending at 170.595 s. Integrated loudness measured −16.6 LUFS and true peak −1.2 dBTP. All 12 chapter midpoints and the physics arrival and timeout frames were inspected. The recognition, steering and physical evidence cards were checked against the raw rows. Only logged kinematic and MuJoCo renders appear as moving robot shots.

MP4 size is 5,806,892 bytes. SHA-256 `6028c29a197b6a5a1e82d5c373298e4b95d9048b77ec485b1d10c61bf9cf9431`.

## Credits

FlyWire Consortium, Dorkenwald et al. and Schlegel et al. supplied the v783 connectivity and annotations, CC BY 4.0. The team selected a right-side subgraph, thresholded neuron pairs and computed the panels shown. [Dataset](https://doi.org/10.5281/zenodo.10676866) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

Required Notice: Copyright (c) 2026 Neuraffica, Inc. (https://neuraffica.com)

The Fly Nose model builds on the Neuraffica flybrain kit. Room geometry came from the team's OpenPlan3D capture. Petoi's official meshes and the Graves Reid and Marc Hesse MuJoCo adaptations inform the simulated gait body. The opening robot is the team's separately drawn SolidCraft V2 proxy. [Starter-kit license](../../../flybrain/LICENSE.md) · [Model sources and notices](../../../fly_nose_io/models/bittle_x/SOURCES.md) · [V2 model provenance](../../../fly_nose_io/models/bittle_x_v2/README.md)
