# V2 supported-rig motion candidate

The installed V1 passed four seconds of level qualification, then stopped during the transition to stand. The recorded outcomes identify POWER or IMU. V1 stopped updating its live rail characteristic while the motion loop owned the receiver. It also read local interlocks twice when assigning a fault, which could label a transient local failure as POWER. These observations leave the physical cause unresolved. [Recorded runs](../../../direction_trials/evidence/wireless-qualification.json)

V2 was installed and verified on the same Bittle on December 5. On a level belly support it completed the Bluetooth soft stand and returned to idle on STOP. A separate 200 ms left-turn request reached the gait phase, then the board estimated 6.974 V and stopped before the lease completed. The preflight and recovered readings were 7.733 V and 7.727 V. This test identifies the sampled trip condition. It does not isolate a bad pack, connector or servo. The USB data cable was attached. No floor heading or arrival was tested. [Physical records](../../../direction_trials/evidence/v2-supported.json)

V2 stages the existing keyed BLE and volatile enrollment profile, then adds a soft stand, a single target-gated walk, and two diagnostic attributes. The v1 stage entry point still builds the deployed profile. The v2 build includes both new and existing motion opcodes. It starts at stock full rest. It has no OTA installer.

## Operator and receiver decisions

1. The operator requests either a soft stand or a target walk from the client on an attended supported rig. The receiver checks local rest, rail and IMU, then collects at least 40 fresh FIFO updates over four seconds. The stock IMU exception, ±15° tilt, 7.5–12.5 m/s² acceleration, 200 ms sample freshness, 450 ms heartbeat, 7.0 V rail and whole-session 20 s limits still apply. The client signs every accepted command against the current receiver challenge.
2. Opcode 13 builds the existing commanded stand pose one joint at a time. At most one two-degree update can occur per eight milliseconds. The full ramp has a four-second deadline. Staggering writes is intended to spread startup load. Actual current draw and torque require measurement. The commanded angle reflects the PWM request.
3. Opcode 12 is accepted only after this soft stand reaches READY. It starts the real one-use scanner and circuit in that session. Two adjacent qualifying 1.5 s windows must select the enrolled target. The receiver checks recent enrolled reports, role contrast and the near limit before every joint write. Losing eligibility ends the trial. One six-second deadline bounds the entire walk, with no automatic restart. Older operations retain their original 200 ms gait and 250 ms stand limits.
4. STOP, disconnect, stale IMU, rail failure, loss of target eligibility, or expired heartbeat invalidates movement. The main loop releases PWM on observing invalidation. A currently executing write can finish. A stall of the main task can leave its last commanded pose energized. A fixture, physical cutoff and observation of final leg movement are still required. A rail and IMU check do not detect an obstacle. Floor locomotion, motion while charging, autonomous obstacle handling and arrival are unverified.

## Diagnostic reads

Live POWER receives the ADC samples already collected by the motion interlock, at up to 20 Hz for healthy samples and immediately when the guard rejects a sample. It continues sampling at 2 Hz in terminal motion ownership. The separately age-tagged stock battery flag still identifies when stock code last evaluated it.

After a fault the receiver freezes the phase, outcome, receiver timestamp, active gait, instantaneous and minimum ADC count, rail age, local interlock bits, heartbeat age, FIFO sample age and gap, callback delay, pitch, roll, acceleration magnitude and stock IMU exception. Characteristic suffixes 6 and 7 each carry 20 little-endian bytes, readable by the authenticated connection. The client signs STOP before reading and decoding the two pages. The frozen record survives STOP and clears on the next accepted claim. Live voltage may recover before an operator reads it. GPIO37 reports the stock ADC estimate, and an external meter or oscilloscope is needed for an independent under-load trace. Sampling can miss transients between reads.

## Offline build and verification

Use the pinned OpenCat and Arduino core from the [BiBoard build guide](../../README-build.md), a new private directory, and a per-build private key. V2 staging already applies the enrollment overlay.

```bash
python -m fly_nose_io.competition.biboard.ble_motion.v2.stage "$OPENCAT" "$STAGE" --key "$KEY_FILE"
uvx --from platformio==6.1.18 pio run -d "$STAGE" -e bittle_v1
d=fly_nose_io/competition/biboard/ble_motion/v2/tests
c++ -std=c++11 -Wall -Wextra -Werror -DFLYNOSE_DOG_WINDOW_MS=1500 -I"$d" \
  -I"$STAGE/src/competition/edge/src" -I"$STAGE/src" "$d/receiver.cpp" -o "$STAGE/receiver-test"
"$STAGE/receiver-test"
python -m unittest fly_nose_io.competition.biboard.ble_motion.v2.tests.test_client
```

The receiver test runs the production gates and write loop with a host clock, synthetic phone packets and decisions, a mock ADC and mock PWM. It checks the full six-second run, freshness and decoy cuts, disconnect during a frame, heartbeat and session expiry, frozen rail/IMU records and the single-read local interlock. It exercises the pinned source rest-to-stand angle references of +75° and −55° and checks the maximum per-joint delta. Timers in this test advance by simulated time. The linked BiBoard image uses the actual scanner, classifier and stock PWM code.

After a separately authorized installation, the client entry point is `python -m fly_nose_io.competition.biboard.ble_motion.v2.client soft-stand --address "$DOG_ADDRESS" --key "$KEY_FILE" --attended-supported-rig`. Use the enrolled two-phone setup and a fresh boot for a later `target-walk` run. The supported stand, trip diagnosis, deliberate stop and disconnect need physical acceptance first.

The same client accepts `left` or `right` for one manually selected 200 ms supported turn after the soft stand. `disconnect-at-stand` drops the operator link once the receiver reports ready. The observer measures leg movement and settling. Leave motor tests paused when the rail trips. Petoi specifies charging the separate pack through its own 5 V USB-C input until its charging indicator is green. [Bittle X V2 battery instructions](https://guide.petoi.com/product/bittle-x-v2/quick-start-guide/boot-up)

For a pack label ending in **3060**, Petoi lists model **ZCF503060**, rated 1000 mAh / 7.4 Wh. Check the full printed model before interpreting the indicator. For ZCF503060, blue indicates available power, red during charging indicates a charge in progress, and green indicates completion. Petoi specifies a 5 V, 1 A USB charger and says the pack disconnects its output while charging. [Petoi’s ZCF503060 specifications and indicator guide](https://docs.petoi.com/technical-support/battery)

The operator subsequently reported that the replacement dog's back-cover ribbon may be detached. This is an observation pending visual identification. Petoi documents the inside-cover flexible circuit as the touch sensor. The installed motion profile omits initialization of the optional touch module. The turn diagnostic recorded a rail cutoff, a healthy IMU sample and a fresh operator heartbeat. No cover status sensor was read. [Petoi back-touch circuit](https://docs.petoi.com/extensible-modules/back-touch-sensor) · [Installed build stage](../stage.py)
