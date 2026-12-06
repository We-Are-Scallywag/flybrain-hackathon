# Bittle actuator handoff

Brian can run a controller against a virtual Bittle now. From the checkout root:

```sh
python -m fly_nose_io.actuator.mock fly_nose_io/actuator/example.jsonl
python -m unittest fly_nose_io.actuator.test_mock -v
python -m fly_nose_io.actuator.check_model --compare
```

The first command also accepts JSONL on standard input. Every input returns one status row. In the synthetic example, forward expires at 260 ms, an obstacle cancels the left turn at 310 ms, and after rearming the duplicate sequence 3 stays stopped. A separate signal-loss event at 410 ms interrupts the right turn. This endpoint uses virtual time, has no serial driver, and never opens a device.

## Action and safety contract

Import `MockActuator` from `fly_nose_io.actuator.mock`. One instance represents one ordered, in-process controller session. Set a fresh safety sample with `update_safety(now_ms, obstacle=False, stop=False, signal_ok=True)`, explicitly `arm(now_ms)`, then call `command(now_ms, {"action":"forward","duration_ms":250,"seq":1})`. All methods return motion, deadlines, arm status, and the reason for the last state change or command decision. Send `tick(now_ms)` even during controller silence. Safety and arm belong to the supervisor. Only the action comes from the controller.

| Input | Receiver behavior |
|---|---|
| Motion | Accept forward, left or right for 1–500 integer milliseconds, while idle and armed. A busy receiver consumes the new sequence without extending or queuing motion. |
| Sequence | Strictly increasing unsigned 32-bit integer per session, including consumed requests while disarmed. A restart starts a fresh mock session. A future transport must discard pending input and isolate old sessions before rearming. |
| Stop action | Canonical shape has duration zero. Stops and disarms immediately, including a duplicate or earlier sequence. Malformed action payloads also halt and disarm. |
| Safety sample | Only a newly acquired, complete all-clear sample extends freshness. Obstacle, operator stop, loss of target or unknown input immediately halt and disarm. A later clear sample never arms on its own. Use a target-specific presence/age gate and a separately measured obstacle/stop input. |
| Time | Use a nondecreasing integer millisecond clock in the receiver. Lease ends at equality. A clear sample expires after 1,500 ms. A backward clock halts, clears freshness and raises. Advance time to model gaps. |

500 ms and 1,500 ms are proposed mock limits. The physical unit needs measured braking distance, halt latency and sensor cadence to set its limits. All mock sensor channels are sampled together. Hardware inputs with different clocks or ages need individual freshness checks before forming an all-clear sample. A host that stalls can also stall its timers. A real receiver needs a cutoff on the robot side of the last link that can break.

## Verification scope

The first runnable artifact was an independent countdown model in `check_model.py`. It explores all reachable abstract states from disarmed startup. The model has six 250 ms safety ticks, two movement lengths, all three directions, stop, arm, four distinct unsafe events, elapsed time, safety refresh and three sequence numbers. The run checks monotone sequence consumption, bounded leases, stop priority, explicit rearm, and no lease extension in motion. It reached **160 states and 4,480 directed transitions**. Repeating with `--compare` checked the mock’s motion, arm state, sequence, lease deadline and safety deadline against the model on each transition. A temporary mutation that ignored obstacle input caused a mismatch.

The seven unittest cases include every integer duration from 1 through 500, exact deadline boundaries, malformed types, invalid ranges, duplicate requests, clock regression, stale safety and CLI parsing. The exhaustive result applies to the finite input alphabet above. It assumes atomic, ordered events and a clock that advances. Device scheduling, BLE delivery, physical inertia and real sensors remain bench measurements.

## What to reuse

| Source | Reusable detail and limits |
|---|---|
| [Starter Bittle link](https://github.com/Neuraffica/flybrain/tree/743023129360bc857d0ee621aa7d58b4ea898de0/packages/flybrain-edge/src/flybrain_edge/bittle) | Python ≥3.11, pyserial, Bleak and the starter model package. Reuse the approach of identifying firmware, serializing one write at a time, parsing split replies and preserving captures. Its command queue and host rest-on-exit cannot establish a cutoff after link loss. The authors include a real BLE capture from B10_250330. |
| [Flydeck runner](https://github.com/Neuraffica/flybrain/blob/743023129360bc857d0ee621aa7d58b4ea898de0/apps/flydeck/src/flydeck/runner.py), [fly-compass](https://github.com/Neuraffica/flybrain/tree/743023129360bc857d0ee621aa7d58b4ea898de0/demos/fly-compass) | Flydeck separates simulation and live runs and requests rest by interrupting the child process. The compass group measured left/right turns and yaw sign on their B10_250330 Bittle X+Arm. They observed asymmetric turning on carpet. Borrow the supported/manual heading-sign check and independent stop observation. |
| [Fly-pursuit](https://github.com/Neuraffica/flybrain/tree/743023129360bc857d0ee621aa7d58b4ea898de0/demos/fly-pursuit), [onboard pursuit](https://github.com/Neuraffica/flybrain/blob/743023129360bc857d0ee621aa7d58b4ea898de0/firmware/bittle/fly_pursuit/README.md), [escape](https://github.com/Neuraffica/flybrain/blob/743023129360bc857d0ee621aa7d58b4ea898de0/firmware/bittle/fly_escape/README.md) | Pursuit used an AI Vision camera and head tracking on B10_251121. Escape's slim B10_250330 build was compiled; the authors flashed a second B10_251121 unit with more partition space. Their evidence pattern separates build, flash, USB/BLE timing and observed motion. These experiments use different sensors and behaviors. |
| [OpenCatEsp32 command parser](https://github.com/PetoiCamp/OpenCatEsp32-Quadruped-Robot/blob/32dbb50c840c4105e552c3fb554f9a06cd11ce21/src/moduleManager.h), [gait handler](https://github.com/PetoiCamp/OpenCatEsp32-Quadruped-Robot/blob/32dbb50c840c4105e552c3fb554f9a06cd11ce21/src/reaction.h), [Petoi protocol](https://docs.petoi.com/apis/serial-protocol) | Candidate BiBoard build uses 115200 baud. Lowercase ASCII gait commands end with LF; uppercase frames use a tilde. The inter-byte parser timeout does not bound gait execution. In this revision a positive forward parameter below 200 counts cycles; from 200 it denotes milliseconds. Left/right parameters represent angles when gyro turning is compiled in. Directly formatting model durations as Petoi skill arguments is unsafe. |
| [BiBoard V1 guide](https://docs.petoi.com/biboard/biboard-v1-guide), [Serial2 setup](https://docs.petoi.com/apis/raspberry-pi-serial-port-as-an-interfac/for-biboard-v1), [pin definitions](https://github.com/PetoiCamp/OpenCatEsp32-Quadruped-Robot/blob/32dbb50c840c4105e552c3fb554f9a06cd11ce21/src/OpenCat.h), [XIAO pinout](https://wiki.seeedstudio.com/xiao_esp32s3_getting_started/) | The V1 guide identifies a Grove UART2 and a separate Pi header. Source for BiBoard_V1_0 selects RX2 GPIO9/TX2 GPIO10; vendor describes enabling Serial2 via XS. Match the specific board and connector before wiring. Firmware mode activation can persist and may displace another module. |

The starter is distributed under PolyForm Noncommercial 1.0.0, with a required Neuraffica notice when distributing covered software. OpenCatEsp32’s root license is MIT. This mock and model were written here; they contain no copied upstream implementation. [Starter license](https://github.com/Neuraffica/flybrain/blob/743023129360bc857d0ee621aa7d58b4ea898de0/LICENSE.md) · [OpenCatEsp32 license](https://github.com/PetoiCamp/OpenCatEsp32-Quadruped-Robot/blob/32dbb50c840c4105e552c3fb554f9a06cd11ce21/LICENSE)

I ran the starter's protocol and captured-radio regression suites at the pinned revision, using its uv environment. The 32 tests passed in 10.82 seconds. These include parsing a prior author's recorded Bittle replies; the replay did not involve a radio here.

```sh
uv run --package flybrain-edge --group dev pytest -q packages/flybrain-edge/tests/test_bittle_ble_capture.py packages/flybrain-edge/tests/test_bittle_protocol.py
```

## Site bench record

On December 5 a USB data cable connected the team's powered Bittle to the on-site Linux Spark. The CDC ACM port returned `Bittle X` and `B10_260527` at 115200 baud. The bench operator observed a supported head turn, its return and settling at rest. The firmware acknowledged a timed floor gait. Physical floor displacement, stopping latency and a robot-side link-loss watchdog remain unmeasured. The USB bridge descriptor alone cannot identify the board revision. An early query during boot captured unrelated startup output. The current identity probe requires adjacent model and firmware fields from after the query. [Physical bench logs, timing and audit](bench_2026_12_05/README.md)

In a separate supervised trial, the Spark ran the real circuit on the archived virtual HCI input. At the first scored window the target and decoy both measured −50 dBm **in emulation**. Fly similarity was 1.000 and 0.096. The Spark issued one two-note command to the physically identified Bittle over USB. The robot replied with the buzzer token about 403 ms after the host request. That measures the serial response. Physical cue audibility and duration require separate observation. [Receipt](recognition-cue-receipt.json) · [Single-cue program](recognition_cue.py)

For later hardware tests:

1. Support the robot with feet clear and power switch within reach. Photograph silkscreen, connector labels, installed sensors, antenna and power path. With equipment unpowered check pin mapping and common-ground continuity. Measure rails and transmitter idle levels with boards separately powered. Confirm both UART input ratings, compatible logic levels and TX-to-RX routing before joining signals. Keep bench supplies separate from each other’s power pins. Compare with the specific board diagrams above.
2. Identify the robot on its own USB data cable. Opening a serial port can reset the board. Save boot text and module list, then identify with a single `?\n` at 115200 8N1. Record response bytes, firmware, reset behavior, transition time and active modules. Stop at unexpected setup prompts. Preserve calibration and existing firmware. Verify the same query over the labeled companion UART only after electrical checks and confirmation of its current mode.
3. Inspect the identified firmware for a local motion lease with preemption. Rehearse a stationary timeout and relay status first. With legs still supported and the operator ready to cut power, test one bounded gait at a time. Timestamp command receipt, first step, stop request, and **last physical movement** using synchronized video or an independent observer. Capture actual latency and displacement for each valid direction. Distinguish a gait halt/standing posture from `d`, which requests rest and servo power-down in the cited revision and can collapse an unsupported dog. An echoed token alone is insufficient.
4. On the supported rig, deliberately disconnect the last command link mid-action while the robot stays powered. Repeat for a hung controller, signal loss with a clear obstacle input, and an obstacle/unknown sensor or operator stop with *good* RF. Measure worst observed coast time, test near expiry, and confirm stale/replayed commands or reconnect cannot restart movement. Use the independent power cutoff if the predeclared rig limit is reached. A failing cutoff leaves floor operation blocked. Save raw evidence even when the trial fails.
5. After passing on the actual assembly, use one clear room with a stationary enrolled target. Define the physical acceptance radius, stop distance, maximum time and operator intervention criteria before the run. Record path and arrival independently by marked floor coordinates and video. Keep a failed trial and its intervention in the trial record.
