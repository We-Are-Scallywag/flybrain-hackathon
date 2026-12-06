# Measured-pose direction search

This offline coordinator takes synchronized position, yaw, enrolled radio windows and independently observed clearance. It proposes one turn and one 35 cm step on an open floor. The initial measured nose direction defines the forward axis, so the dog can start at any heading in the room. One room frame stays fixed while the dog moves. The scorer keeps phone coordinates separate. A terminal `reached_step` records an independently measured robot waypoint. It carries no arrival claim.

The Spark enumerates an ASUS FHD webcam. Its view of this dog, optical calibration, frame latency and room scale have yet to be established. The BiBoard client supplies enrolled counts and RSSI medians in sensor mode. Its v2 motion diagnostics report pitch, roll, acceleration and commanded posture. Room x/y, validated yaw, foot travel and independent clearance are missing from that interface. [Measured wireless record](../../../direction_trials/evidence/wireless-qualification.json) · [Optical and heading qualification](../../../direction_trials/actuation.md) · [V2 profile](../v2/README.md)

## Run a measured trace

Run from the repository root with Python and a host C++11 compiler. The native wrapper compiles the existing motion supervisor into a private temporary directory. The process reads JSON lines on stdin and emits a dry-run intent for every row on stdout.

```sh
python -m fly_nose_io.competition.biboard.ble_motion.direction_search.coordinator \
    --target-id "$ENROLLED_TARGET" --decoy-id "$ENROLLED_DECOY" \
    < recorded_frames.jsonl > proposed_intents.jsonl
python -m unittest fly_nose_io.competition.biboard.ble_motion.direction_search.test_coordinator -v
```

All timestamps are integer milliseconds in one mapped monotonic receiver clock. Preserve acquisition times through transport. Every row includes `event` and a strictly increasing `now_ms`. Every event except `stop` needs the fields in this illustrative first row. Replace numbers with calibrated readings at acquisition. The robot pose refers to the same antenna reference point throughout, with optical and independent yaw measured in radians counterclockwise in the same room axes. World x/y are metres. A calibrated tracker must invalidate the stream on occlusion, frame change or excessive uncertainty. Optical uncertainty needs to be small compared with the 3.5 cm position and 10° yaw tolerances. [Supervisor input contract](../../../direction_trials/probe_motion/README.md)

```json
{"event":"center","now_ms":1050,"pose_ms":1037,"compass_ms":1042,"pose_valid":true,"compass_valid":true,"frame_id":"calibration-A","x_m":1.4,"y_m":2.2,"yaw_rad":1.23,"compass_rad":1.21}
```

1. Send a `center` row at the starting position. For this first integration, a handler or external fixture moves the antenna to the four measured probe sites. Submit `sample` rows with fresh pose/yaw coverage at intervals below 100 ms while moving and dwelling. The 35 cm sites are forward, left, back and right in the original body frame. Hold original yaw, height and posture during each station. The coordinator checks horizontal geometry and two yaw streams. The operator or fixture must establish constant height and posture.
2. Attach the optional `window` object to a sample row when a real observation arrives. Example keys and units appear below. Roles are target then decoy; zero packets require a null median. Times span a complete 1.5 s window. Map the sensor clock into the tracking clock separately for each boot, carry its uncertainty as `clock_error_ms` (maximum 25 ms) and exclude teaching/partial windows before ingestion. The coordinator requires uninterrupted measured dwell coverage of the entire acquisition interval plus clock uncertainty. A result delivered up to 8 s later can still match the earlier pose. No observations from unknown IDs are recorded. Supply at least four complete windows per site within the 120 s probe budget.
3. Return to the measured center and reference yaw. Send `arm` with an independently surveyed clear adjacent edge and current guard. The coordinator returns stop when pose, clearance or directional confidence is missing. The existing target-only policy compares halves of opposite probe series, so a strong decoy cannot determine the direction.
4. Continue with `tick` rows. Refresh guard, map and pose on their acquisition clocks. Every active output includes a new sequence and an absolute, exclusive deadline bounded by the oldest source's 100 ms lease. The actual native supervisor checks optical/independent yaw, alignment, pivot drift and geometric progress. Wall-clock elapsed time never marks an operation reached. A live obstacle, lost source, discontinuity, operator `stop` or exhausted travel/time budget ends the run. A halted coordinator stays at stop. Record externally observed motion separately from these proposed intents.

These examples show additional fields on a `sample` row and on an `arm` or `tick` row, respectively.

```json
{"window":{"ids":["target-session","decoy-session"],"start_ms":6000,"end_ms":7500,"clock_error_ms":12,"counts":[14,9],"rssi_dbm":[-62,-73]}}
{"edge_updates":[{"a":[0,0],"b":[0,1],"status":"clear","at_ms":32080}],"guard":{"at_ms":32115,"rotation_clear":true,"clear_edges":[[[0,0],[0,1]]],"path":"clear","power_posture_ok":true,"target_live":true,"link_live":true,"operator_enabled":true}}
```

Grid coordinates are 35 cm offsets. The example edge goes from center to the left mark. `edge_updates` accepts clear, blocked or unknown neighboring traversals and retains them for 2.5 s. Each planned translation requires a matching *directed* entry in current `guard.clear_edges`. A turn requires a freshly observed entire pivot sweep. Set guard time to the oldest constituent reading, allowing for body/leg footprint, measurement error, and independently measured stop distance. A supervising human providing clearance must be recorded as such. For a previously observed blocked direct edge, an alternate route needs independently observed clear corridors, at most three edges, a 30 s deadline and ≤1.25 m of observed center travel. In open space the direct edge takes precedence. Clearance and live target are independent inputs.

## Qualification boundary

The host checks replay synthetic inputs for unknown heading, changed decoy strength, lost/flat target, interrupted dwell, delayed observations, a blocked straight path, changing clearance, missing poses, clock gaps, and movement confirmed only by coordinates. No physical trajectory or camera frame has passed through this implementation. To collect the first real trace, calibrate a camera view of an antenna marker and nose reference, qualify an independent heading source, and record independent clearance in the same room frame. Preserve the original images, clock mapping, body/antenna offset and uncertainty separately.

The existing v2 gait primitives have fixed 200 ms manual pulses and a one-operation commissioning session. A 200 ms pulse exceeds this coordinator's maximum 100 ms lease. The coordinator has no actuator transport. A future receiver adapter would have to enforce each shorter absolute deadline, independent stop and interlocks locally under a separately qualified profile; forwarding these intents as v2 BLE opcodes would violate their timing contract.
