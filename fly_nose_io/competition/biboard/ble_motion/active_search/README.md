# Experimental onboard search from an unknown starting heading

The BiBoard chooses whether to keep its current heading or attempt a turning gait after a short translational probe. It compares target RSSI at two commanded stops. Initial orientation can be arbitrary. The result describes a local signal change; actual displacement, direction to the phone and arrival require external observation.

## Receiver behavior

The staged image includes the V2 boot-to-rest check, volatile target/decoy enrollment, soft stand, read-only rail and latched trip diagnostics. The operator must maintain independent clearance around the dog, including the space it may enter while turning. Signed opcode 14 authorizes one open-floor search **after** a four-second local IMU qualification and the separately acknowledged V2 soft stand. Other opcodes keep their V2 semantics. The GATT operator can cancel with STOP or by disconnecting; the signed heartbeat expires at 450 ms. The 7.0 V instantaneous rail threshold and V2 local interlocks are unchanged. [V2](../v2/README.md) · [Enrollment](../../ble_enrollment/README.md)

1. The receiver arms its real BLE scanner and 4,337-neuron FlyWire role-recognition path once. Two adjacent 1.5 s windows must qualify under the existing paired gate. Among its conditions are target selection over decoy, target median at least 4 dB above the decoy and below the near threshold, and recent reports from both IDs. Search requires the same live packet check (two reports per role younger than 750 ms), two adjacent qualifying classifier windows, and a current target decision. A result from a window ending at E is accepted only before E + 1.5 s. Its next adjacent result must therefore arrive before E + 3 s. The search cutoff uses this existing classifier deadline from **window closure**, never resets it on delivery, and immediately halts on a newly rejected window. The legacy V2 trail gate still uses its shorter E + 2 s allowance. The archived unknown-heading trial logged 816.7 ms median compute on target windows and intermittent deassertions of that legacy shadow gate. Stronger decoy, target loss, near cutoff or stale inference can end the session before any move.
2. Start at the commanded stand; allow 200 ms for settling, then collect **two consecutive 450 ms bins** of enrolled packets in place. The GAP callback timestamps each receipt on the board. Each bin requires two or more reports for **each** role; more than 32 target samples in a half is an explicit capacity failure. Compute each half's target median in 0.5 dB units. Decoy strength affects eligibility but never substitutes for target amplitude in the comparison.
3. Take one forward probe on a finite 320 ms lease. The handler requests at most one 2° joint increment per 4 ms, in the order 8,10,9,11,12,14,13,15. A table frame advances only after all eight slots. Missed ticks make no catch-up writes. Thus one pulse can request at most 80 individual updates, or ten complete frames of the 116-frame forward or 72-frame turning table. Restore the commanded stand with the same slew and a 1.8 s limit. Collect the next dwell only after the eight commanded angles reach stand and the settling interval passes. Physical settling and contact forces are unobserved.
4. Continue forward only if both new target medians have risen by at least 2 dB versus their respective prior halves, and each new lower quartile exceeds its previous upper quartile by at least 2 dB. Use the symmetric median and quartile checks on decline, then attempt a turn: first left, then alternating right/left on later tumbles. Its side is an exploration choice. Establish a **new baseline after turning**, so a change due to antenna rotation cannot count as translational improvement. Disagreeing signs, small changes or a plateau end the search with an ambiguous result. No fresh input, an invalid reading or an overfull bin terminates the run.
5. Stop after at most four gait pulses or 8.5 s of active search, subject throughout to the V2 20 s limit starting at initial claim. Each attempted write rechecks local battery, IMU, stock state, radio, authorization epoch, heartbeat and action time. A fault releases PWM when the cooperative loop observes it; an in-flight write can finish. A stalled task may hold its last energized pose. The operator must own an independent physical cutoff.

Rail droop, travel distance, turning angle, homing rate and obstacle handling all require physical measurements on this profile. Its first forward move is an exploratory sample. A flat signal or a probe too small for the antenna to move to a distinguishable field location can result in one pulse and an abstention.

## Offline build and checks

From the repository root, set `FLYNOSE_ARDUINO_CORE` and `OPENCAT` as in the BiBoard build guide. Choose a fresh private stage directory and a mode-0600 key. The image contains that key. The commands below build and test without opening a device. [Toolchain and board pin](../../README-build.md)

```sh
python -m fly_nose_io.competition.biboard.ble_motion.active_search.stage "$OPENCAT" "$STAGE" --key "$KEY_FILE"
uv run --no-project --with platformio==6.1.18 pio run -d "$STAGE" -e bittle_v1
python fly_nose_io/competition/biboard/ble_motion/active_search/verify.py "$STAGE"
```

I built the ESP32 image from the pinned B10_250717 staging path and compiled the host checks with C++11 and UBSan. The link report used 1,607,309 bytes of program storage and 55,496 bytes of static RAM. The native receiver tests exercised the staged production gate and search PWM loop with synthetic packet inputs, a clock, ADC and interceptable PWM sink. Mirroring the longitudinal RSSI change from +4 to −4 dB changed the second scheduled action from forward to left-turn. Conflicting changes in the two halves stopped at the same location in the test state machine. Tests also covered empty/missing target, decoy dominance, input capacity, aborted restore, cumulative budget, STOP, heartbeat expiry, under-voltage, tilt and disconnect during a write. A separate ROM-booted Xtensa guest executed the same plan header and matched all 4,159 native response frames, including 1,974 room states after arm. [Xtensa runner](../../../direction_trials/xtensa_emulator/)

The host client has offline checks for independent clearance, confirmed posture order, refusal of a receiver lacking the profile, and signed STOP on both normal and failed runs.

Run the actual comparison code against the archived stationary sniff to reproduce its negative control.

```sh
python fly_nose_io/competition/biboard/ble_motion/active_search/stationary.py
python -m unittest fly_nose_io.competition.biboard.ble_motion.active_search.test_client
```

The stationary sniff contains 596 enrolled packet events. Across five disjoint simulated pairs of 1.1 s dwells, a preliminary median-only rule called two forward moves despite the stationary receiver. The final rule abstained on four pairs and stopped on missing data for one. The rule was changed after observing this capture. In a second, sensor-only capture, all 18 sampled pairs abstained. Neither replay includes commanded physical movements. [Stationary capture](../../../direction_trials/evidence/unknown-heading-sniff-events.jsonl) · [Second capture](../../evidence/usb-replacement-sniff/sniff02-events.jsonl)

Independent MuJoCo trials with the staged handler, gait tables and model provide a separate check on actuator authority. The raw simulated IMU tripped early in the first probe. With idealized IMU feedback for diagnosis, an isolated 320 ms forward prefix moved about 3.6 mm and rotated about 4.2°. The complete policy abstained after its first probe in the simulated clean, flat and four noisy field cases. The current profile has no demonstrated ability to find a phone from an unknown heading. [Firmware-in-physics experiment and limits](../../../direction_trials/firmware_room/README.md)

## On-device installation and remaining motion tests

The replacement Bittle now runs this application. An independent USB verification checked all 1,613,056 application bytes against the build. After reboot, the ESP32 advertised its search service, reported idle at 7.758 V, returned its authenticated search page with zero moves and acknowledged STOP. [Installation record](../../../direction_trials/evidence/active-search-install.json)

The previous V2 supported left-turn run reached READY, then reported an estimated 6,974 mV at its local power trip. This profile keeps the same cutoff. A charged, independently checked supply and safe behavior while loaded are prerequisites for further powered testing. [Prior physical evidence](../../../direction_trials/evidence/v2-supported.json)

With team approval and the operator at the switch, first check the firmware identity, stopped startup and role counts at rest. Use a supported rig to test soft stand, each staggered gait, deliberate STOP, heartbeat/link loss, radio dropout, rail behavior and actual last limb movement. Use independent video and marked floor positions to measure how far this 320 ms prefix really translates and turns on the intended surface. If displacement is too small relative to position uncertainty, record an indeterminate field sample. Supervise all floor trials and keep cables, obstacles and drop-offs out of the full reachable area.

The future physical client is `python -m fly_nose_io.competition.biboard.ble_motion.active_search.client --address "$DOG_ADDRESS" --key "$KEY_FILE" --attended-clear-open-floor`. Supply any optional runtime UUID pair **before** claim/arm. This opt-in client reads the search-specific authenticated GATT page before requesting a posture. The host prints stage, chosen action, target/decoy counts, half-window medians and differences; it does not supply gait choices. Preserve receiver timestamps/diagnostics and overhead ground truth. Score all blind initial headings, distance before/after, abstentions, contact and interventions, including failures.
