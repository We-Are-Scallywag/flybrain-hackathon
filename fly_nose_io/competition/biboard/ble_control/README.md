# Stationary Fly Nose over Bluetooth on BiBoard V1

This optional firmware lets a Linux host read the powered dog's rail voltage and request one stationary olfactory session over BLE. The BiBoard advertises a control service at boot. A signed command from the operator starts the model and enrolled-phone scan after the stock task verifies rest. The host reads the latest decision and both handset medians. The stock USB motion commands, calibration checks, undervoltage and IMU logic remain compiled. This base BLE protocol exposes two commands, sniff and stop. It was compiled and tested offline. Physical evidence from the contact demonstration applies to the [USB-controlled firmware](../JUDGE-INSTALL.md).

## Build a private application

Start with the Python, PlatformIO, upstream Petoi checkout and verified Arduino-ESP32 2.0.12 core from the [ordinary build instructions](../README-build.md#build-without-connecting-a-device). In that setup `$work/opencat` and `$FLYNOSE_ARDUINO_CORE` already exist. Use a fresh private directory on the installation host.

```bash
umask 077
private_build=$(mktemp -d "$HOME/fly-nose-gatt.XXXXXXXX")
python fly_nose_io/competition/biboard/ble_control/stage.py "$work/opencat" "$private_build/firmware" \
    --key "$private_build/control.key"
uv run --no-project --with platformio==6.1.18 pio run -d "$private_build/firmware"
```

The key is 32 random bytes in a mode-0600 file. Keep the key, generated source and compiled application private. The source repository and the ordinary judge image contain no shared operator key. An already-provisioned key may be supplied for a rebuild. Default enrolled transmitters are the target ending in 0BC3 and decoy ending in C351. The two `stage.py` flags `--target` and `--second` select other sessions.

The offline reference application occupied **1,604,000 of 1,966,080 bytes**, leaving 362,080 bytes in the measured app0 slot. Linked static RAM was 54,784 bytes. The partition binary matched the contact image. The ELF had the strong Arduino `btInUse`, GATT registration and GAP scanning symbols. Runtime heap while a host is connected and both phones are on air still requires measurement. Source and other-component notices are in the [judge package](../artifacts/NOTICE.md).

## Use a provisioned dog

Physical qualification requires the matching B10_250717 dog, its battery and a host with BlueZ and a BLE adapter. Installing a separate private image requires the same chip, partition, calibration and user backup checks as the [stock judge preparation](../JUDGE-INSTALL.md). The checksum gate there selects the exact judged binary. A newly keyed GATT binary requires its own independently verified hash, size and matching app slot. Keep the wired image and backup available. Have the operator support the dog for reset because stock OpenCat owns its startup posture.

From the checkout root, the following commands discover only the control service. If two dogs advertise it, specify `--address` with the intended dog's address. No IR receiver or remote is involved.

```bash
ctl() { uv run --no-project --with bleak==3.1.0 python -m fly_nose_io.competition.biboard.ble_control.client "$@"; }
ctl status
ctl sniff --key "$private_build/control.key"
```

Read the first voltage sample and its age before proceeding. A low or stale reading needs investigation. The measured rail in mV comes from GPIO37 through the stock V1 voltage fit. A new read occurs every 500 ms while the main loop runs. The separate stock low-battery flag is updated when OpenCat executes a fresh check. Either value becomes unknown at 2.5 s without an update. In sensor-only isolation the rail can stay fresh while the stock flag ages out. USB-only behavior was exercised with a **synthetic ADC value** of 191, yielding 2,271 mV. The physical BLE power read has not been exercised.

For the first sniff check leave the unit stationary at full rest, with both enrolled transmitters in foreground and someone at the power switch. The shell readout includes window end time in milliseconds, target/decoy report counts, median RSSI (half-dBm precision) and circuit scores. Missing reports have a null median. Each snapshot represents the latest 1.5 s window. A jump of more than 1,500 ms between noninitial sequence times means the client missed snapshots. The onboard acquisition and UART data still follow the original scanner. Physical connection intervals, packet counts, coverage and dropouts need a radio trial.

The first full-rest gate checks the task queue, active mode, current token, USB input, IMU exception and board configuration. A signed write first queues a request. Only `running` in a subsequent read confirms main-task admission; a model self-test or controller error can still terminate the session. The scanner and circuit have a 60 s lease. An owner disconnect or explicit stop cancels a pending or running wireless request. USB input also ends the sensor-only session. This mode then stays motor-isolated until reboot. USB sessions retain their existing owner and cancellation path.

## Wire format

All UUIDs end in `-31e1-4a8e-baad-f15b17e00001`. Service UUID prefix is `7656c400`.

| Prefix | Access | Value |
|---|---|---|
| `7656c401` | Read | 20 bytes, little-endian `<BBBBIHHHHhh`. Version, state, selection, reason, window end, two counts, two scores multiplied by 10,000, two signed half-dBm medians. Missing median is −32768. An unauthenticated link sees version and state only. |
| `7656c402` | Read | 16 random challenge bytes unique to the connection and refreshed after a successful command or authenticated wrong-state reply. |
| `7656c403` | Write with response | 17 bytes. First byte 1 = sniff, 2 = stop. Next 16 are the first 16 bytes of HMAC-SHA256 with the per-install key over ASCII `FlyNoseBLE1`, then 16 challenge bytes, then the opcode byte. Offset writes, prepared writes, unsigned writes and arbitrary stock commands are rejected. |
| `7656c404` | Read | 12 bytes, little-endian `<BBHII`. Version, flags, mV (65535 unknown), rail age and stock-flag age in ms (4294967295 unknown). Flag bits 0, 1, 2 mean valid voltage, last stock low-battery value, current stock flag valid. |

The signed request proves possession of the operator key to the board. BLE link encryption, authenticated status responses and resistance to an active relay have not been established. Host telemetry and discovery use ordinary ATT. Phone service UUIDs select observations independently of the operator key. The scanner and GATT share a single Bluedroid instance and GAP callback. Advertisements are prepared upon GATT service startup, scan parameters are submitted only after an authorized arm, and the host connection can then coexist with scanning.

## Offline verification

```bash
dir=fly_nose_io/competition/biboard/ble_control
out=$(mktemp -d)
for suite in protocol hooks; do
    c++ -std=c++17 -Wall -Wextra -Werror "$dir/tests/$suite.cpp" -o "$out/$suite" && "$out/$suite"
done
python -m unittest fly_nose_io.competition.biboard.ble_control.tests.test_client
```

Native tests cover both allowed opcodes, denial of every other opcode, truncation, invalid offsets, prepared writes, all 16 tag-byte changes, startup, losing a link before or during admission, USB cancellation, preserved wired ownership, null/stale rail values and encoded medians. The simulated client checks a fixed HMAC vector, replay refusal, a wrong key and decoding. No physical USB, Bluetooth or motor operation was part of this verification.
