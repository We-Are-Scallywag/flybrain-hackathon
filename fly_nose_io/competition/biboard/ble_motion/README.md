# Restrained BLE commissioning

This optional image exposes one authenticated, explicitly requested 200 ms gait pulse. The target-triggered operation starts the onboard classifier in the current session and waits for two consecutive qualifying target windows plus fresh reports from both enrolled roles. Manual gait pulses exercise mechanics independently of classification.

The supported rig must hold the legs clear and have an attended physical power switch. Full stock rest and the final servo shutoff can lower the body. OpenCat warns that disabling PWM can produce a joint twitch. The software observes commanded leg angles, the real IMU and the ADC. A commanded stand does not measure physical foot position. Measure actual actuator response, direction and the last physical movement during each stop test.

## Build and check

Use the pinned OpenCat checkout, Arduino core, PlatformIO version and partition layout from the [BiBoard build instructions](../README-build.md). Keep the generated key, build directory and binary private. The binary contains the per-install key. From the hackathon checkout, with a fresh destination:

```sh
python -m fly_nose_io.competition.biboard.ble_motion.stage "$OPENCAT" "$STAGE" --key "$KEY_FILE"
python fly_nose_io/competition/biboard/ble_enrollment/overlay.py "$STAGE"
uvx --from platformio==6.1.18 pio run -d "$STAGE" -e bittle_v1
```

The second step adds authenticated volatile service UUID replacement. Enroll both service IDs before starting the classifier. The model and reference USB path remain compiled into this profile. On boot the profile runs stock calibration identity checks, initializes the robot and requests full rest. It skips optional module initialization, suppresses optional input polling and inhibits unsolicited exception-driven movements. Firmware startup and movement on the team unit require bench observation.

## Operate

Use the address of the identified dog and its corresponding private key. Commands below use confirmed GATT writes and a fresh challenge for each request.

```sh
uv run --no-project --with bleak python -m fly_nose_io.competition.biboard.ble_motion.client stand-only --address "$DOG_ADDRESS" --key "$KEY_FILE"
```

The client requests local rest confirmation, four seconds of fresh level data and an 8-joint stand. In `stand-only` it then sends STOP and verifies the receiver returned to idle. `disconnect-at-stand` closes the link and leaves physical release verification to the bench observer. `forward`, `back`, `left` and `right` each request one 200 ms bounded pulse. `target-forward` starts a fresh FlyWire session from READY. This one-shot classifier requires a fresh boot if an earlier sniff already used it. Its status includes last window end, report counts, classifier scores, selection, window count and target selections while waiting and pulsing. A successful pulse requires two valid consecutive windows through the original trail gate and fresh radio eligibility before each joint write. This operation provides no bearing or steering.

Every accepted HMAC write consumes its challenge. A delayed independent write cannot renew a past heartbeat. The main task checks battery ADC ≥7.0 V with the vendor BiBoard V1 conversion, IMU, exception and local input interlocks before movement. Qualification uses at least 40 new FIFO updates spanning ≥4 s, acceleration magnitude 7.5–12.5 m/s², tilt ≤15° and maximum 200 ms sample age. Movement requests span at most 250 ms for stand transition and 200 ms for gait; each pulse completes or faults before a new session. A 450 ms heartbeat timeout, 20 s whole-session cap, STOP or disconnect invalidates further movement. The main task releases PWM after observing a terminal state or invalidated epoch. An in-flight individual servo write and physical settling require measurement. Timing assumes the firmware tasks run. A stalled main task stops advancing frames but can leave the last PWM setpoint powered.

`wkF`, `bkF` and `vtL` come from the pinned OpenCat leg tables. The right-turn pulse swaps each adjacent leg pair of the `vtL` frame. Each write moves at most four commanded degrees toward its goal, with an eight-millisecond minimum frame spacing. The stock full-rest latch is set only after a complete local rest/shutdown handler runs. The initial resting pose, supported surface and turn direction need confirmation on the actual robot. No BLE UART passthrough is exposed.

## Verification

```sh
d=fly_nose_io/competition/biboard/ble_motion
c++ -std=c++11 -Wall -Wextra -Werror "$d/tests/gate.cpp" -o /tmp/fn-ble-gate && /tmp/fn-ble-gate
c++ -std=c++11 -Wall -Wextra -Werror -DFLYNOSE_DOG_WINDOW_MS=1500 "$d/tests/hooks.cpp" -o /tmp/fn-ble-hooks && /tmp/fn-ble-hooks
python -m unittest fly_nose_io.competition.biboard.ble_motion.tests.test_client -v
```

Both native programs passed. The hook test compiles the exact commissioning loop, injects loss of connection after joint two of eight, and exercises low voltage, missing/decoy decisions and consecutive eligible target decisions against the original window gate. Two Python tests checked terminal handling, deliberate disconnect and an ambiguous movement acknowledgement. The combined motion, sensing, power and enrollment image compiled for bittle_v1 with 55,048 static RAM bytes and 1,602,821 flash bytes. These are host checks and linker figures.
