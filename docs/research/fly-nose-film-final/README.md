# Fly Nose judging cut

[Play the narrated film](fly-nose-judging-cut.mp4) · [Read the English captions](fly-nose.en.srt) · [Scene timings](chapters.json)

The private team master follows a simulated robot choosing between two phones, then compares its fly wiring with shuffled wiring and conventional algorithms. The original wiring scored lower on recognition, and steering showed no advantage over the controls. In a separate battery-only trial, an operator saw the Bittle’s center enter a marked circle and the dog stop upright after a manual wireless command. The hardware chapter presents the records. All moving robot images in the film come from logged simulations. Narration is synthetic. Submission remains with the team.

## What appears on screen

| Time | Evidence |
|---|---|
| 0:00–0:07 | A photo-based Bittle V2 proxy introduces the two-phone task. |
| 0:07–0:19 | The right-side FlyWire olfactory subgraph contributes 4,337 neurons. |
| 0:19–0:41 | Seed 4001 and aggregate arrivals across 48 two-phone fields. Motion is kinematic. |
| 0:41–0:53 | Pattern overlap under a weaker target and a louder synthetic decoy. |
| 0:53–1:11 | One noisy teaching advert and ten candidates. In 900 trials per method, fly wiring identifies the target 27.0% of the time, shuffled wiring 36.7%, and field overlap 59.2%. |
| 1:11–1:28 | Target-given population steering. Fly reaches 18.2%, shuffled 18.7%, and filtered RSSI 25.3%. The unrelated-odor control leaves the effect of learning unresolved. |
| 1:28–1:37 | A 3D replay follows estimated-source steering in the captured room. Ground truth appears only to the viewer. |
| 1:37–1:54 | A separate 75-field matched study yields 25/75 vs 16/75 target arrivals for spatial and filtered RSSI. Real and shuffled gates leave the spatial commands unchanged. |
| 1:54–2:10 | Scanned geometry cuts the walk at 16 cm torso clearance. Removing the wall lets the probe proceed. |
| 2:10–2:25 | MuJoCo on flat ground. Restarting the gait times out. Resuming reaches the goal at 9.05 simulated seconds, as does the conventional control. |
| 2:25–2:52 | Operator observation from a 3 s manual wireless gait. The Bittle’s center entered the marked circle and it stopped upright. The corrected iPhone listen received 28 enrolled reports in 25 s. |
| 2:52–2:57 | Results and credits. |

## Reading the evidence

The [two-phone insert](two-phone-trials.mp4) shows the first held-out seed where the fly reached its taught target and strongest signal reached the decoy. It plots recorded decision poses and terminal positions. The simulated target pose, decoy pose and colors are viewer annotations. Each selector drives the same movement method. In 48 cases, target/decoy arrivals respectively were 27/0 for fly connectivity, 5/26 for strongest signal, 28/0 for exact UUID and 27/0 for rewired. The remaining cases timed out or hit an obstacle. Zero decoy arrivals can coexist with wrong selections during a path. The shared safety supervisor checked target presence independently for all methods. The fly wiring changed which candidate was used compared with strongest signal, while exact UUID and rewired controls matched or exceeded its arrival count. [Dual-source design](../../../fly_nose_io/competition/navigation/dual/PROTOCOL.md) · [Results](../../../fly_nose_io/competition/navigation/dual/results/heldout.json)

The preregistered recognition task teaches each method one synthetic advert, drops or replaces fields independently, and presents ten candidates including nine louder decoys. Of 900 matched trials per method, the fly correctly selected 243, shuffled wiring 330 and the strongest conventional matcher 533. Jaccard scores the intersection of advertised fields divided by their union. Fly minus shuffled was −9.7 percentage points (paired 95% bootstrap interval −12.9 to −6.4). This test measures recognition in corrupted synthetic packets. The 48-field duel measures arrival with intact session IDs. The figure recounts the raw trial rows at build time. [Preregistered rules](../../../flybrain/demos/fly-nose/results/recognition/PREREG.md) · [All six methods and intervals](../../../flybrain/demos/fly-nose/results/recognition/summary.md) · [Trial rows](../../../flybrain/demos/fly-nose/results/recognition/trials.csv)

The team’s population-code steering panel supplied target identity on 75 simulated fields. The fly reached the target in 41/225 runs (18.2%), shuffled wiring in 42/225 (18.7%) and filtered RSSI in 19/75 (25.3%). Neural policies pool three seeds. Arrivals use a 0.5 m radius and 180 simulated seconds. Fly minus filtered was −7.1 percentage points (95% field-cluster bootstrap interval −17.3 to +2.7). Fly minus shuffled was −0.4 points (−8.0 to +7.1). The intended learning control learned an unrelated odor, produced a nearly flat response and averaged 54 wall hits per run. These comparisons leave the value of one-shot learning unresolved. [Corrected team scorecard](../../../flybrain/demos/fly-nose/results/RESULTS-CARD.md) · [Population readout and intervals](../../../flybrain/demos/fly-nose/results/pop/summary.md) · [Trial rows](../../../flybrain/demos/fly-nose/results/pop/trials.csv)

The spatial follow-up used 75 fresh matched fields across five layouts and the same target-filtered interface. Spatial fitting reached 25 targets (33.3%) and filtered RSSI reached 16 (21.3%). The 15 gains, 6 losses and 54 ties give a two-sided exact paired p-value of 0.078. The layout-stratified 95% bootstrap interval for the 12.0-point difference is +1.3 to +24.0 points. Spatial search recorded 1,562 contact ticks versus 752 for filtered RSSI. Repeated contact can generate multiple ticks. All 75 command sequences were identical for spatial alone, spatial with the fly gate, and spatial with the shuffled gate. The card recounts arrivals, contact ticks, paired signs and command hashes directly from the held-out CSV. In the team’s target-filtered simulator, the wrong-target flag is a property of a failed trajectory’s proximity to the decoy. Candidate selection is measured separately in the two-phone panel. [Frozen protocol](../../../fly_nose_io/competition/matched_search/PROTOCOL.md) · [Matched CSV](../../../fly_nose_io/competition/matched_search/results/heldout.csv) · [Independent audit](../../../fly_nose_io/competition/matched_search/audit.py)

The physical chapter uses the identified Bittle X, firmware B10_260527, powered by its own battery. With the feet supported, an operator sent one 250 ms gait request through stock Bluetooth GATT. The operator reported “Feet cycled briefly, then stayed still.” An early firmware notification triggered a fallback powered stand. Physical stopping latency remains unmeasured. The 1 s floor command has a board acknowledgment only. During the separate 3 s manual wireless floor command, the operator reported “Center entered the circle and dog stopped upright”. The host requested stand 3.0033 s after the forward write began. That interval measures two host writes. The operator placed the circle and commanded the gait. The trial provides no measurement of autonomous phone homing. Brian installed the signed advertiser on his iPhone 16 Pro. A first 12 s listen on the Spark used the mistyped selector B227 and returned zero matches. With the corrected B277 selector, the Spark received 28 enrolled reports in 25 s. After the one teaching window, replaying the captured stream through the fly circuit, strongest-signal and exact-UUID controls yielded 26 target selections and 23 abstentions for each. The capture contained zero decoy reports. The gait trials were manually commanded, separate from this signal replay. [Bench records and operator observation](../../../fly_nose_io/competition/untethered/evidence/README.md) · [Three-second floor exchange](../../../fly_nose_io/competition/untethered/evidence/battery-floor-circle-3s.jsonl) · [Verbatim floor observation](../../../fly_nose_io/competition/untethered/evidence/observations.json) · [Supported command](../../../fly_nose_io/competition/untethered/evidence/battery-supported-pulse.jsonl) · [Correct-session capture](../../../fly_nose_io/competition/linux_ble/evidence/physical-signed-iphone16-b277.jsonl) · [Replay scores](../../../fly_nose_io/competition/linux_ble/evidence/physical-signed-iphone16-b277-scores.json) · [Mistyped-selector capture](../../../fly_nose_io/competition/linux_ble/evidence/physical-signed-iphone16-initial.jsonl)

The [24-second 3D shot](heldout-3d.mp4) reconstructs seed 1000 of the separate spatial-fit panel. [Trace schema, camera, selection rule, licenses and standalone reproduction](HELDOUT.md) · [Wiring and recognition tests](../../../fly_nose_io/competition/recognition/README.md) · [Radio transfer](../../../fly_nose_io/competition/navigation/results/transfer.json)

The wall chapter crops the right-hand terminal pose in the [scanned-room MuJoCo still](../../../fly_nose_io/competition/venue_body/venue-cutoffs.png). With both emitters active, the simulated geometry sensor cut forward motion at 2.162 s, 15.997 cm from torso to wall. Twelve milliseconds earlier the target packet was −64 dBm and the decoy −40 dBm. The torso subsequently moved 1.04 cm from its cutoff pose. Both controllers triggered the stop. In the probe’s wall-removal control the body reached the same pose at 2.162 s and kept moving, with the next solid 1.326 m away. All four venue tests passed again during the edit. [Trial records and control](../../../fly_nose_io/competition/venue_body/README.md) · [Wall-removal test](../../../fly_nose_io/competition/venue_body/test_venue.py)

The [15-second gait comparison](../../../fly_nose_io/competition/embodied/bittle-closed-loop.mp4) shows the V1 model on a flat floor. Every 20 ms body and joint pose comes from a saved closed-loop trial. Synthetic radio depends on the simulated body’s position. Replay runs at real simulated speed, with one second on the start pose and a final hold. The gold ring marks the 7 cm arrival radius around the target 24 cm ahead. The independent variable is whether the gait restarts or resumes once a new 250 ms command arrives. The alternate case places the target 24 cm to the side. Actual BiBoard gait phase remains unmeasured. [Initial trials](../../../fly_nose_io/competition/embodied/results/measurements.json) · [Gait-phase follow-up](../../../fly_nose_io/competition/embodied/PHASE.md) · [Follow-up results](../../../fly_nose_io/competition/embodied/results/phase/measurements.json) · [Swift test record](../../../fly_nose_io/iphone/tests/SWIFT.md)

[Earlier clips and circuit still](../fly-nose-video/README.md) · [On-site compute measurement](../fly-nose-device/README.md) · [Phone replay](../fly-nose-phone/README.md) · [Entry checklist](../fly-nose-event-rules.md)

## Optional observed device insert

The complete cut includes a physical evidence card. If the team supplies an observed phone or Bittle recording, the editor can replace the chapter marked `phone` in [the timing file](chapters.json). Keep the original take and identify whether it shows replay or a live signal. Review the visible result against the corresponding receipt before changing the narration.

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

FFmpeg decoded all 4,258 video frames and the complete audio stream. FilmCraft and FFprobe identified 1280 × 720 H.264 at 24 fps with mono 48 kHz AAC. The encoded container runs 177.500 seconds. The 42 ordered English cues end at 00:02:57.055. Integrated loudness measured -16.6 LUFS with a -1.2 dBTP true peak. All 12 chapter midpoints and the MuJoCo arrival and timeout frames were checked. The corrected steering card, matched-search card and physical bench card were compared with their underlying data.

The MP4 is 5,772,586 bytes. SHA-256 `b2f91c30d62c5bbc8172120bdf46a98c863cb4e28659596a8c37c9b6844ee108`.

## Credits

FlyWire Consortium, Dorkenwald et al. and Schlegel et al. supplied the v783 connectivity and annotations, CC BY 4.0. The team selected a right-side subgraph, thresholded neuron pairs and computed the panels shown. [Dataset](https://doi.org/10.5281/zenodo.10676866) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

Required Notice: Copyright (c) 2026 Neuraffica, Inc. (https://neuraffica.com)

The Fly Nose model builds on the Neuraffica flybrain kit. Room geometry came from the team's OpenPlan3D capture. Petoi's official meshes and the Graves Reid and Marc Hesse MuJoCo adaptations inform the simulated gait body. The opening robot is the team's separately drawn SolidCraft V2 proxy. [Starter-kit license](../../../flybrain/LICENSE.md) · [Model sources and notices](../../../fly_nose_io/models/bittle_x/SOURCES.md) · [V2 model provenance](../../../fly_nose_io/models/bittle_x_v2/README.md)
