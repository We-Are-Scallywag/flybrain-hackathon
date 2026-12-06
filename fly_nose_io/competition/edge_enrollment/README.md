# Enroll two foreground iPhones over XIAO USB

This optional firmware accepts a new target/decoy pair after each reset. It reuses the existing XIAO scanner and 4,337-neuron Fly Nose circuit. The pair lives in RAM for a single 120-second scan. Keeping the board powered preserves that session when USB is removed. Power loss, reset, or a phone restarting its advertising session requires another USB enrollment. A cold boot on battery waits for USB. [Edge model and scanner](../edge/README.md)

## Build and provision

From the checkout root, these commands build the application and run the in-memory tests. The tests use Python 3.10+, a C++11 compiler, OpenSSL headers and libcrypto.

```sh
uvx --from platformio==6.1.18 pio run --project-dir fly_nose_io/competition/edge_enrollment -e xiao_usb_enroll
python -m unittest -v fly_nose_io.competition.edge_enrollment.test_enrollment
```

For a XIAO already running this variant, start the two foreground advertisers, copy each displayed session UUID, then reset the XIAO. Have the bench operator verify its USB CDC path. From the checkout root, provision both sessions together using pySerial 3.5.

```sh
uv run --no-project --with pyserial==3.5 python -m fly_nose_io.competition.edge_enrollment.provision \
  --port "$XIAO_PORT" --target "$TARGET_UUID" --decoy "$DECOY_UUID"
```

The host waits for the versioned readiness message, sends one pair, then checks both returned IDs and all six channels against the shared Python exporter. An incomplete acknowledgement leaves the outcome unknown. Reset the XIAO before retrying. To capture the first diagnostic window, a collector can call `provision(open_serial_port, target, decoy)` and continue reading that same port. The signed-phone selectors identify advertised services and provide no authentication. [Host command](provision.py) · [Channel mapping](../edge/model_export.py)

## Boot and observations

The device accepts exactly `ENROLL <target> <decoy>` with LF or CRLF, two canonical nonzero lowercase UUIDs, and distinct unordered channel sets. It discards malformed or overlong lines, never echoes rejected inputs, and keeps Bluetooth off until a complete pair passes. A valid frame commits both IDs and their chip-computed SHA-256 channel indices at once. Its acknowledgement confirms only that configuration. The shared model self-test and passive BLE startup then run. Once scanning starts, USB enrollment is closed until reset.

The scanner accepts explicit 128-bit service-list entries from primary advertising data. Its raw and windowed outputs contain only the two enrolled roles. Forward/stop is a diagnostic indicator on the XIAO. There is no motor transport. The build script imports the upstream scanner source with a boot hook and links the same window reducer and model. [Boot hook](src/usb_session.h) · [Enrollment parser](src/pair.h) · [Build integration](prepare.py)

## Evidence on December 5, 2026

- The Seeed XIAO ESP32-S3 variant linked with PlatformIO 6.1.18 and Espressif32 6.10.0. Static RAM was 81,900 / 327,680 bytes. Flash sections used 1,198,889 / 3,342,336 bytes. The 1,199,248-byte local application image had SHA-256 `693ad7d9825ac361a73ede72eb1952a2d10f1244667424f42e544ae3a4a2ac82`. Its bytes contain the USB READY marker and neither compile-time fixture ID.
- All nine host tests passed. The production C++ decoder using OpenSSL matched Python's channel order for 128 seeded, synthetic session IDs. A distinct UUID pair with the same unordered channel set was rejected. Missing, truncated, control-byte, overlong, duplicate, nil, noncanonical, and extra-channel frames never produced a valid pair. Host tests covered short writes, stale input before READY, duplicate READY, and missing, partial or inconsistent readback.
- A native end-to-end fixture provisioned the shared C++ scanner, injected a target advertisement at −68 dBm, taught the model, and selected that target at −77 dBm against a −55 dBm decoy. This used synthetic packets. The ESP32-S3 build uses mbedTLS. The December 5 bench run verified USB enrollment, on-chip channel readback, radio reception from a real iPhone and circuit timing. Battery transitions and simultaneous two-phone reception remain open. [Bench readouts and timings](../../evidence/xiao-sense/README.md) [Native fixture](tests/native.cpp) · [Test cases](test_enrollment.py)
