# Supervised live search

The first run on the actual Linux Bluetooth receiver heard **zero enrolled target and zero decoy reports in 30 seconds**. The operator had reported both advertisers active and a clear lane, with the Spark able to travel beside the dog. The radio preflight ended the trial before a serial port opened. There was no gait request or arrival measurement. [Per-run tally](evidence/hardware-trials.csv) · [Raw capture](evidence/preflight.raw.jsonl) · [Trial decisions](evidence/trial.jsonl)

Other listens also had no matching service UUID. A separate 18-second diagnostic counted 1,686 anonymous controller advertising-report events and found neither exact UUID in either byte order anywhere in those event payloads. Another BlueZ scan received five reports matching the physical Bittle's USB-reported local name. A separate exact-enrollment discovery also saw the robot without connecting. [Discovery receipt](evidence/robot-ble-discovery.json) These observations establish functioning receive paths. The actual iPhone transmit power, packet rate and origin of unrelated traffic remain unknown. [Receiver check outcomes](evidence/receiver-checks.json)

## Run a trial

The sensor is the laptop radio. Keep it beside the robot in the same orientation during movement. Place the stationary target ahead in a short clear lane and record the initial distance independently. Keep the decoy distinct. A present operator supplies obstacle supervision and can interrupt the process or cut power. Coordinate sole robot transport ownership before starting. The initial physical command exchange can reset the board.

From the repository root, use a new output path each time. Leave a data cable attached for this USB transport. The two foreground phones must advertise their session IDs in the **128-bit service list**. UUIDs present only in a GATT characteristic or in Apple’s overflow area may be invisible to this receiver. [Apple advertising constraints](https://developer.apple.com/documentation/corebluetooth/cbperipheralmanager/startadvertising(_:))

```bash
export PYTHONPATH="$PWD:$PWD/flybrain/demos/fly-nose/src:$PWD/flybrain/packages/flybrain-data/src"
OPENBLAS_NUM_THREADS=4 uv run --no-project --python 3.12 --with scipy --with pandas --with pyarrow --with pyserial==3.5 --with dbus-fast==5.2.0 \
  python -m fly_nose_io.competition.live_search.run \
    --target "$TARGET_UUID" --decoy "$DECOY_UUID" --output "$NEW_TRIAL_DIR" \
    --listen-ms 30000 --max-commands 1 --supervised-clear-lane --receiver-travels-with-robot
```

The preflight requires a recent target window with a nonempty Kenyon-cell response. It then identifies the actual board and starts a **new** physical capture before teaching. Each 500 ms window compares the target and decoy with the trained circuit. Motion requires a unique target selection, fresh observations and an all-clear supervisor. The implemented action is a finite native forward pulse capped at 250 ms. Missing signal, an expired trial, an invalid serial transaction or operator stop ends the trial. A timed serial reply is firmware evidence. Measure physical distance, stopping, and arrival independently. Turning, automatic following around the room and a robot-side link-loss watchdog remain hardware validation tasks. [Controller](controller.py) · [Transport](transport.py) · [Bench results](../../actuator/bench_2026_12_05/README.md)

For cable-free work, distinguish wireless motor commands from sensing at robot position. The stock robot advertises a BLE command service, while the XIAO is the separate intended onboard phone scanner. [Wireless diagnostic and firmware findings](../untethered/README.md)
