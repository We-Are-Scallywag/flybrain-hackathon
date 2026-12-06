# Fly Nose: independent work lanes

These are proposed owners, not assignments communicated to anyone. The team repository's PLAN.md is the project direction. The common interface below lets both lanes proceed independently; freeze a version before collecting comparison trials.

## Brian — circuit, models and evaluation

- Inspect the team FlyWire data and choose a tractable olfactory circuit. Record source dataset version, neuron IDs, edges, signs, encoders, output mapping and fitted parameters. Distinguish an extracted circuit from hand-designed downstream behavior.
- Build a model adapter against recorded or simulated observation windows; include degree-preserving rewiring and a standard RSSI trend/search baseline with matching inputs and action limits. A model-free fly-inspired search is a useful additional behavioral comparator, not a connectome control.
- Evaluate on held-out simulated RF fields with packet loss, reflected local maxima, decoys and obstacles; report seeds and assumptions. FlyGym's olfactory example is a behavioral reference, not evidence that its plume controller is connectome-derived.
- Export a candidate small model for XIAO and measure memory and latency when hardware access is available. Use NVIDIA hardware for larger experiments where practical, without assuming a Jetson fits on the dog.

## BB Open — sensing, robot and field evidence

- Test foreground opt-in advertisements from the iPhone 17 Pro Max and 16 Pro; use distinct session service UUIDs. Log only enrolled devices. Test screen-on and loss behavior, packet rates, orientations and repeatability. Service IDs are selectors, not authentication.
- Implement timestamped XIAO RSSI logging; bench-test UART and robot control, voltage, common ground, stop behavior and watchdog. Preserve existing firmware unless the team authorizes a change. Verify actual hardware and wiring before energizing.
- Measure known-location radio data and gait behavior. Test obstacle handling independently; RSSI cannot see a wall. Keep a physical operator ready to stop the robot, since a lost link can prevent a host stop command.
- Supply logs and a simulated or scripted action endpoint to Brian without waiting for the model. Evaluate any Jetson power, mounting, cooling and payload separately before putting it on the robot.

## Shared interface, version 1

Observation window: monotonic timestamp, target session ID, median RSSI in dBm or null, packet count, window duration, most recent packet age, heading in radians and heading validity, and obstacle/stop status. Missing samples are null, not weak RSSI. Do not store phone MAC addresses by default.

Action: one of forward, left, right, stop, plus a finite duration and sequence number. The actuator must enforce duration bounds locally; stop, timeout, obstacle and invalid data override movement. Confirm actual robot firmware behavior before relying on a watchdog.

Trial record: controller/version, trial seed, environment, start and target positions, raw observations, actions, success radius, success/failure, time, path length and interventions. Compare candidates with equal sensor input, tuning budget, physical conditions and action limits. Independently verify arrival.

## Integration order

1. Both lanes exchange a small synthetic fixture and agree units and missing-data semantics.
2. Replay actual XIAO logs through models; replay is not a closed-loop success metric.
3. In a clear single room, run matched stationary-target trials with a decoy, starting with a supervised simple baseline and then the candidate. Record all attempts.
4. Run the nearby-office demonstration only if sensing, obstacle handling and stopping are reliable. Record a backup video and show real measurements separately from simulated results.

## References

[Research: robotics and edge platforms](research/robotics-edge-landscape.md) and [Bluetooth olfaction](research/bluetooth-olfaction.md) contain source links and limits. Available compute: RTX Spark N1X with 128 GB on site; DGX Spark at home. Check OS, drivers, CUDA, framework compatibility and connectivity before selecting a runtime. Person assignments remain proposed.
