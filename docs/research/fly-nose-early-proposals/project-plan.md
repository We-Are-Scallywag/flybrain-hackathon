# Fly-sniff: a connectome-guided Bluetooth search dog

## Goal

A Petoi dog searches for a consenting participant's phone broadcasting a dedicated BLE beacon. The robot samples signal strength while moving, remembers which headings produced improving signal, and displays its inferred search state. The radio is a proxy for smell: BLE leaves no persistent physical trail. An actual trail would require deployed beacons or recorded locations; this project seeks the current transmitter.

## Submission and judging

The [event deck](https://docs.google.com/presentation/d/1vBAjmrlPlT78JMPaHn-cTZRKflH5XX3r2Rh_ZjvX-lk/edit) says submissions close at 4:00 PM on Dec 5, with one Google Form submission per team and a YouTube video of up to three minutes. It labels rule 2 “Beat a baseline” and says to compare against a standard baseline and show numbers. Judges look for creative thinking, hardware/software integration, and how well the brain drives the device. Plan the experiment to test whether the candidate actually beats a baseline; report the result honestly. Reserve time to record and submit.

## Kit configuration

The [hardware guide](https://github.com/Neuraffica/flybrain/blob/main/docs/hardware.md) specifies a Petoi Bittle X with arm, BiBoard V1 (ESP32-U4WDH), and a separate Seeed XIAO ESP32-S3 Sense. The upstream team tested a Bittle X+Arm with firmware B10_250330; another unit is reported with B10_251121. Use the XIAO as the intended BLE scanner and edge controller, with the BiBoard running the robot and communicating over UART; the guide marks BiBoard UART2 pinout and XS behavior as unverified. The repo does not identify the target phone or its operating system. Start with a foreground advertiser and test whichever phone is available; a carried beacon is the fallback. These are kit assumptions, not verification of our physical unit.

## Hackathon contract

The [starter kit](https://github.com/Neuraffica/flybrain) requires fly connectivity to shape the model, a standard baseline with numbers, and execution on a device. Its `fly-compass` demo supplies a connectome-derived E-PG ring and rewired control; `dog-follow` supplies gait selection and a working robot interface. Neither is a ready-made olfactory controller. Use the actual ring implementation and its supplied shuffled control, retain provenance and license, and report precisely which computation uses connectivity. A hand-written search state machine alone does not satisfy the first rule.

## Proposed architecture

1. **Beacon:** opt-in phone app advertises a session-specific service ID. If phone OS/background constraints prevent reliable advertising, use an explicit BLE beacon carried with the phone. Do not depend on a permanent phone MAC address or scan for arbitrary people.
2. **Antenna:** ESP32 scans only for the enrolled service, timestamps each packet, and streams RSSI and packet counts to the controller. A scan window with zero packets is missing data, not an invented low RSSI. Record raw readings. Measure scan cadence while robot communication is active before deciding whether the existing board can do both, or a separate ESP32 is needed.
3. **Sensor adaptation:** use median RSSI per fixed window, retain sample count and age, and compare windows at distinct *positions*, not just rotations. RF reflections and body orientation can invert apparent gradients. One omnidirectional receiver cannot infer direction from one stationary sample; two nearby receivers also need calibration and should not be assumed to provide a reliable stereo nose.
4. **Navigation:** advance in short, bounded probes, then compare signal against the previous position with a noise margin. Reinforce the heading of successful probes; alternate bounded turns when evidence weakens, and stop after a loss timeout. Use the E-PG network as the candidate's heading memory and the IMU as its cue, with the same sensory inputs for a rewired-ring control and a simple numerical heading-memory baseline. The kit reports the ring does not integrate angular velocity well alone, so use measured yaw as a cue and report that it is a heading-memory component, not a proven biological olfactory circuit. The controller's direction policy is a hypothesis to test, not a claimed connectome model of smell.
5. **Motor and watchdog:** reuse the upstream Bittle link and bounded gaits. Default to observe-only; stop on stale data, connection failure, excessive tilt, timeout or operator stop. A host-side stop cannot halt the last gait after a broken link: establish a verified robot-side watchdog or maintain physical supervision and a clear space before motion.

## Experiment

First collect stationary beacon logs at known positions and orientations, with packet gaps and moving people, to find whether the signal differences exceed noise. Use the same recorded RF maps and random seeds for all controllers; replay alone cannot establish closed-loop performance, so also run a simulator with a position-dependent field and independently measured or explicitly synthetic noise. Then test on the floor with a stationary beacon and predeclared starting positions, alternating controller order. Do not tune on the held-out layouts.

Compare (a) connectome ring, (b) rewired ring with matching inputs, (c) ordinary heading integrator with the same search policy, and (d) a simple signal-gradient/random-search baseline. Give equal observations, action limits, calibration and tuning budgets. Record per trial: start and target positions, success within a physically measured radius, time, path length, collisions or interventions, loss duration and controller failures. Report all trials, distributions and trial count, and separate simulated from real data. A confidence threshold based on RSSI is not proof of physical arrival; independently mark arrival.

## Implementation sequence

- Identify exact Petoi model, board, firmware, available ESP32 and phone OS; check ports and power without flashing.
- Run upstream mock compass and robot probe; establish stop behavior and IMU sign on the actual unit.
- Build the opt-in beacon and scanner; measure packet yield and RSSI against known geometry. Establish that BLE scanning and robot link coexist.
- Connect logged RSSI windows and measured heading to a bounded-search simulator; run the full set of controls, then perform supervised hardware trials only after the watchdog is demonstrated.
- Package a Flydeck demo and dashboard with beacon age, signal history, heading memory, state, stop and trial logs. Report the connectivity-derived component and the comparison honestly.

## Decision gates

No stable beacon: carry a dedicated beacon rather than attempt to identify a phone invisibly. No usable RSSI gradient: report the negative result and investigate a calibrated directional antenna or UWB as an explicitly different sensor. No reliable turn feedback: limit to sensing and simulation. No robot-side stop on link loss: no unattended movement. No measured advantage over a baseline: present the results as an experiment, not a performance claim.
