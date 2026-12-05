# Fly Nose sensing and robot interface

Brian can exercise the same observation and action interface with a synthetic fixture, an emulated BLE capture, or the output of a XIAO capture. The radio and gait measurements on the team's two phones and Bittle are pending. Keep the dog supported for the first physical checks.

## Run from the repository root

```sh
python -m fly_nose_io.replay fly_nose_io/fixtures/synthetic.raw.jsonl \
  --target 00000000-0000-4000-8000-000000000001 \
  --also-enrolled 00000000-0000-4000-8000-000000000002
python -m fly_nose_io.actuator.mock fly_nose_io/actuator/example.jsonl
python -m fly_nose_io.simulation.room
uv run --no-project --with pyserial==3.5 python -m unittest \
  fly_nose_io.verification.test_replay fly_nose_io.actuator.test_mock \
  fly_nose_io.actuator.test_identify fly_nose_io.scanner.tests.test_capture \
  fly_nose_io.simulation.test_room
python -m fly_nose_io.actuator.check_model --compare
```

The fixture's three target windows contain 0, 2 and 0 reports. The middle median is −65 dBm. The stronger decoy contributes zero reports to the target. The third window retains the 860 ms age of the last target packet. [Expected output](fixtures/synthetic.observations.jsonl)

| Handoff | Where to start | Evidence or dependency |
|---|---|---|
| Phone advertising | [iPhone app and two-phone procedure](iphone/README.md) | New UUID per foreground session. Xcode build, signing and reception require Apple devices. The scanner guide also gives a foreground LightBlue procedure. |
| XIAO firmware and calibration | [Build, capture and analysis](scanner/README.md) | Target build and host pseudo-terminal tests. Reports and heartbeats share a monotonic scanner clock. Enrollment is explicit and session scoped. |
| Brian's model | [Circuit adapter](integration/README.md) | Uses Brian's existing `fly_nose` package and pack. This directory is `fly_nose_io` so both packages can load in one process. |
| Safe action interface | [Mock and restrained bench procedure](actuator/README.md) | Virtual receiver enforces leases and independent overrides. Physical UART, firmware and receiver-side cutoff need an identified robot. |
| Trial record | [Room and controller hook](simulation/README.md) | Full records include controller/version, geometry, observations, actions, outcome, arrival time, traveled path, wrong-target locks and interventions. Success in the simulation uses coordinates. |
| Captured room | [OpenPlan3D archive, drawings and replay instructions](rooms/50x10kh6/README.md) | The capture supplies the geometry. Trial poses and radio observations are synthetic. |
| Robot geometry | [V2 SolidCraft and STEP model](models/bittle_x_v2/README.md) and [articulated V1 GLBs](models/bittle_x/README.md) | The V2 exterior is estimated from product photos. The V1 GLBs reproduce the pinned MuJoCo geometry in two poses. |
| Post-command motion | [Bittle dynamics](dynamics/README.md) | Headless Bittle X simulation distinguishes the last requested gait from subsequent body motion. |
| Sources and compute | [Prior work and emulator evidence](evidence/README.md) | Licenses, versions, measured conditions and transfer limits. Includes a saved virtual capture. |

## Interface v1

A scanner capture covers a single boot and enrollment, starting at tick zero. Save the original received report rows before aggregation. Each completed observation has these fields.

| Field | Meaning |
|---|---|
| `timestamp_ms`, `window_ms` | End and width of a half-open interval in scanner-local monotonic milliseconds. A report exactly at the end goes into the next window. |
| `target_id` | Enrolled canonical lowercase service UUID. This selects reports. A sender can copy the value. |
| `median_rssi_dbm`, `packet_count` | Median and number of matching callback reports. Zero reports gives null. A single sample supplies no bearing. |
| `last_packet_age_ms` | Time since the last matching report at window end, including across empty windows. Null until the first matching report. |
| `heading_rad`, `heading_valid` | Null and false for standalone scanner output. The simulated room supplies a measured-in-simulation heading relative to its +x axis; positive rotation is counterclockwise. Calibrate the real reference and sign independently. |
| `obstacle`, `stop` | True, false or null (unknown). Scan-only replay supplies null for both. A supervisor owns real safety samples and freshness. |

A controller returns `{"action":"left","duration_ms":250,"seq":7}`, for example. The mock accepts forward, left and right for 1–500 ms, and stop with duration zero. It consumes increasing sequence numbers within a receiver session. A stop overrides in-flight motion. A stale safety sample, missing target, obstacle or external stop can disarm the mock independently of a controller decision. The mock needs advancing receiver time. Calling it on a host cannot halt a disconnected robot. [Actuator semantics and expiry tests](actuator/README.md)

## Evidence and next physical test

- TLC explored all 1,093 states through six target, decoy or close-window events. The current count, the last target index and the last published count matched an independent history definition. Counting a decoy as a target in a temporary mutation violated the current-window invariant after one event. The Python reducer also passed an independent timestamp-and-median oracle on all 729 six-event words. Re-run TLC with `java -cp /path/to/tla2tools.jar tlc2.TLC -config Enrollment.cfg Enrollment` in the [verification directory](verification/Enrollment.tla). These checks assume ordered events and cover the stated finite bound.
- In the [Bumble capture](evidence/emulated_ble.jsonl), both enrolled virtual peripherals and a third unregistered peripheral advertised. Stopping the target left two consecutive empty target windows while the decoy continued. RSSI in this emulator is fixed. With the [kinematic room](simulation/README.md), injecting an independent obstacle interrupted an active forward lease while target reports continued.
- The scanner-only target build used 46,100 B of static RAM and 838,681 B of flash sections. Brian's `f48da07` pack stores 46,665 edges for 4,337 neurons. Its host implementation constructs a dense float32 weight matrix of 75,238,276 B before other arrays. The compressed pack size is insufficient for estimating deployed memory. The next device-compute test requires Brian's MCU representation, joint scanner/model build, heap low-water marks and inference timings under live scanning.
- First bench session: identify the XIAO separately, then capture the foreground 17 Pro Max alone, the 16 Pro alone, both, and neither. Record fixed geometry at 1, 2 and 4 m with orientation and obstruction. Include empty windows and failed runs. Use the scanner calibration CLI on each completed capture. [Bench commands](scanner/README.md)
- With the Bittle supported, record the board markings, ground, supply and UART levels. After checking the identified USB endpoint and securing the robot, the optional identity recorder sends one `?\n` and timestamps the raw reply. Run `uv run --no-project --with pyserial==3.5 python -m fly_nose_io.actuator.identify --port "$ROBOT_PORT" --output identity.jsonl`. Opening USB can reset the board. Inspect the bytes and leave persistent configuration and firmware intact. Verify gait semantics, operator stop, obstacle handling and board-local link-loss timeout using physical observation before a clear-room floor trial. [Detailed acceptance sequence](actuator/README.md)
- The first floor trial uses a stationary enrolled target in one clear room. Record pose and path independently by floor marks or overhead video. Set the arrival radius and interruption criteria before starting. Preserve all trials and assign failure or success against that independent evidence. In physical trials a wrong-target lock needs an observed attribution event or a defined commitment to the decoy. The synthetic wrong-lock counter specifically checks attribution in a decoy-only window.

The [team plan](https://github.com/We-Are-Scallywag/flybrain-hackathon/blob/main/PLAN.md) assigns circuit design and comparisons to Brian. This package exercises that interface independently of his evaluation. Coordination stays in the team repository until access to Brian's Vercel Board is available.
