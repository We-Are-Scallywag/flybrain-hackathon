# Fly Nose on an articulated Bittle

A change to the gait clock reversed the result on the easiest start. With a stationary synthetic source 24 cm straight ahead, the FlyWire controller and the conventional RSSI probe both timed out when each walking command restarted at frame zero. Both reached the 7 cm arrival radius in **9.050 simulated seconds** when the actuator remembered the last frame across pauses. Neither reached the same source 24 cm to the side.

[Watch the 15-second comparison](bittle-closed-loop.mp4). It renders the saved joint and body poses for the two aligned FlyWire runs at 1× simulation speed. The dotted ring marks the independently scored arrival region. Both panels hold their final trial pose at cutoff. The additional one-second powered-standing observations are in the results. [Original study design](PROTOCOL.md) · [Follow-up design frozen before running the second convention](PHASE.md).

## What drove the robot

The upstream MuJoCo Bittle X V1 has a floating body and eight commanded leg joints. Every 2 ms the receiver supplies a gait or powered stand. MuJoCo integrates joint actuation, contact and body dynamics. At each synthetic advertisement the emitter model uses the torso's resulting XY position to produce an RSSI. The shared reducer selects the enrolled target and sends a 500 ms observation to the policy. A stronger enrolled decoy continues to advertise. Only the scorer and radio generator see the source coordinates. Reported headings use the actual simulated body orientation. The flat floor has no room furniture. [MuJoCo step implementation and API](https://mujoco.readthedocs.io/en/3.3.7/APIreference/APIfunctions.html#mj-step).

The fly arm runs the 4,337-neuron selected olfactory circuit, seed 0, with its learned target readout and the team's surge/cast action adapter. The probe takes a forward sample and turns left when a forward sample loses RSSI. Both receive the same observation interface and maximum 250 ms walking lease. Each can leave motion early under the same receiver overrides. The first observed window teaches or initializes the policy. Radio obeys a deterministic log-distance formula with fixed power, whole-dBm quantization and one packet every 100 ms per active emitter. These controlled runs establish sensitivity to actuator behavior with a single target identity and two search poses. Physical BLE, an iPhone antenna, V2 mechanics and a robot-side watchdog still need hardware measurement. [Circuit adapter](../../integration/circuit.py) · [Probe](../navigation/policies.py) · [Receiver](../../actuator/mock.py).

## Results on flat ground

| Scenario | Restart walking frame after each stand | Resume walking frame after each stand |
|---|---|---|
| Source 24 cm ahead | Both timed out at 12 s. Closest approach 13.8 cm. | Both reached 6.99 cm at 9.050 s with 17 forward requests each. |
| Source 24 cm left | Both timed out at 12 s. Closest approach 12.4 cm. | Both timed out at 12 s. Closest approach 22.2 cm. |
| Independent obstacle asserted at 1.120 s | Both canceled an active forward lease at 1.120 s. | Same outcome. Body excursion reached 8.3 mm over the next second. |
| Target stops transmitting at 1.100 s | Both disarmed at 2.000 s. The decoy continued. | Same outcome. The first complete empty target window contained no median RSSI. |

Restarting the gait let the robot repeat the first 13 of 116 walking frames on every 250 ms lease. The fly controller requested forward 22 times in both original search poses. Its body nevertheless turned 125.1° and moved to (0.107, 0.308) m in the initial body frame. The probe issued four left requests in the aligned original and none in the lateral original. With resumed phase, the aligned robot crossed the arrival boundary at (0.170, −0.001) m, yaw 19.7°. The body's cumulative XY path was 0.624 m because each stride includes side-to-side movement. The same 17 forward requests and trajectory under both policies give no evidence of a fly-specific advantage on this start.

At the obstacle event the stop command took effect in the same 2 ms simulator tick. Over the next second the torso traversed 22.3 mm of cumulative path with 8.3 mm maximum excursion from its cutoff position. At arrival the maximum excursion was 22.8 mm, with the robot finishing its standing tail 5.76 cm from the source. During the loss test the last packet occurred at 1.050 s. One more nonempty window closed at 1.500 s. The [1.500, 2.000) s empty window disarmed the receiver 900 ms after the transmitter stopped, by which time the previous lease had already expired. These are simulated stop command and displacement measurements. Braking distance, steady-state stand, sensor latency and obstacle detection on the venue robot remain open.

## What the commands mean in this model

Displacement below is the signed projection along the original body heading. Positive yaw is left. Each row starts from one second of settled powered standing. The 5 s tests renew 250 ms leases continuously, which preserves gait phase throughout those tests.

| Gait | Active time | Forward (mm) | Leftward (mm) | Yaw (°) |
|---|---:|---:|---:|---:|
| Walk `wkF` | 250 ms | +2.1 | −1.3 | +2.46 |
| Walk `wkF` | 500 ms | +0.6 | +3.5 | −2.83 |
| Walk `wkF` | 5 s | +167.5 | +4.8 | +0.34 |
| Pivot `vtL` | 250 ms | −3.0 | −3.6 | +2.86 |
| Pivot `vtL` | 500 ms | −9.8 | −3.2 | +4.05 |
| Pivot `vtL` | 5 s | −14.9 | +11.8 | +30.09 |

Continuous forward speed was **0.0335 m/s** along the initial heading. The point simulator assumes 0.6 m/s, about 18 times this value. Its nominal 45° quarter-second pivot also exceeds the measured 2.86° in the body model. A 250 ms `wkF` cutoff was followed by 19.6 mm maximum torso excursion during powered standing. The pinned gait table has no `vtR`. A direct regression test requests right and verifies `unsupported_right`, disarm and standing at the first decision. Neither gait convention is established for a real BiBoard. [Pinned OpenCat gait conversion](https://github.com/MarcHesse/bittle-mujoco/blob/e00a6ab1495c421c0ed522cdf4eb1d3fc436c249/gaits.py) · [Nominal point motion](../../simulation/room.py).

## Reproduce

Run from the repository root with Python 3.12 and uv. The external simulator checkout supplies the model and meshes at the pinned revision. The archive below retains both original measurements.

```bash
git clone https://github.com/MarcHesse/bittle-mujoco.git /tmp/flynose-research-mujoco
git -C /tmp/flynose-research-mujoco checkout --detach e00a6ab1495c421c0ed522cdf4eb1d3fc436c249
export BITTLE_MODEL_DIR=/tmp/flynose-research-mujoco
export PYTHONPATH="$PWD/flybrain/demos/fly-nose/src:$PWD/flybrain/packages/flybrain-data/src"
export OPENBLAS_NUM_THREADS=3
deps=(uv run --no-project --python 3.12 --with mujoco==3.3.7 --with numpy==2.5.5 --with scipy==1.18.1 --with pandas==3.1.2 --with pyarrow==26.0.1)
"${deps[@]}" python -m fly_nose_io.competition.embodied.run "$BITTLE_MODEL_DIR" --out /tmp/fly-body-restart
"${deps[@]}" python -m fly_nose_io.competition.embodied.run "$BITTLE_MODEL_DIR" --resume-phase --out /tmp/fly-body-resume
"${deps[@]}" python -m unittest -v fly_nose_io.competition.embodied.test_embodied
MUJOCO_GL=egl uv run --no-project --python 3.12 --with mujoco==3.3.7 --with pillow python fly_nose_io/competition/embodied/film.py "$BITTLE_MODEL_DIR"
```

The physics and neural inference ran headlessly on the local ARM64 CPU. The clip renderer additionally uses EGL and FFmpeg. The 12 s timeouts each model 14.0 s including initial settle and final standing. Those trials took 0.19–0.76 wall seconds after model load and circuit initialization in the first recording. CPU wall time varies with load and is unrelated to phone or servo latency. A second independent run using the team's updated sparse circuit at ea350b8 reproduced both complete compressed traces byte for byte and all non-wall-time numerical metrics. Four tests passed, including an actual MuJoCo run requesting the unsupported pivot.

Each JSONL line contains the case, controller, raw enrolled packets, post-reduction windows, requested action, receiver snapshot, motion transitions, torso XY/yaw/height, and MuJoCo generalized positions every 20 ms plus the exact cutoff. The two summary files include counts implicit in the observation stream, study clocks, closest radius, stopping reason, body path and one-second standing tails. [Restart measurements](results/measurements.json) · [Restart traces](results/traces.jsonl.gz) · [Resume measurements](results/phase/measurements.json) · [Resume traces](results/phase/traces.jsonl.gz).

The external MJCF and dynamics derive from Marc Hesse's Apache-2.0 V1 model, using Petoi-derived visual meshes (MIT, Toshinori Kitamura) and OpenCat gait tables (MIT, Rongzhong Li). Upstream's measured V1 mass and stand dimensions do not establish our assumed gait frame rate, tabletop gait speed, V2 dimensions or RF behavior. The film renders those attributed meshes. [Pinned model, requirements and measurements](https://github.com/MarcHesse/bittle-mujoco/tree/e00a6ab1495c421c0ed522cdf4eb1d3fc436c249) · [License and model attribution](https://github.com/MarcHesse/bittle-mujoco/blob/e00a6ab1495c421c0ed522cdf4eb1d3fc436c249/LICENSE_BITTLE.txt) · [Visual mesh notice](https://github.com/MarcHesse/bittle-mujoco/blob/e00a6ab1495c421c0ed522cdf4eb1d3fc436c249/LICENSE_BITTLE_URDF.txt).
