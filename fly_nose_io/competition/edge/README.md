# Untethered XIAO BLE and Fly Nose circuit

The scanner and the complete 4,337-neuron Fly Nose subgraph cross-compiled together for the Seeed XIAO ESP32-S3. Two application builds used different enrolled UUID pairs. Native execution of the same C++ inference matched every Python reference cell decision. The board, battery, antenna, BLE radio and LED have not been exercised with this image.

| Verification on December 5, 2026 | Result |
|---|---:|
| Signed FlyWire neuron pairs updated per model tick | 46,665 |
| Model ticks per inference | 16 |
| Six embedded and 36 additional Python windows | 0 differences in 109,074 Kenyon-cell bits |
| Maximum absolute similarity error | 5.36 × 10⁻⁸ |
| One native C++ inference, 42 calls on ARM64 Linux, median | 0.373 ms |
| Xtensa linker static RAM | 81,788 / 327,680 bytes |
| Xtensa linker flash sections | 1,197,189 / 3,342,336 bytes |
| Fixture application image size | 1,197,552 bytes |

The host timings include the native call, bit-mask copy and similarity calculation for one candidate. A two-candidate window adds a second inference, two medians, packet handling and diagnostics. The ELF symbol table places the link weights, offsets and source indices in flash read-only data. The responder occupies 35,692 bytes of static DRAM. The static RAM figure excludes dynamic Bluetooth allocations, task stacks and other runtime overhead. The XIAO's window latency, heap margin and scan capacity remain unmeasured. [Native results](results/native.json) · [Both link records and SHA-256 hashes](results/link.json) · [Fixture application image for the XIAO ESP32-S3](results/xiao-fixture-app.bin)

## What boots on the XIAO

The two session UUIDs and their three SHA-256-selected glomerular channels are provisioned together at build time. The normal build refuses absent, duplicate, nil or malformed UUIDs. Startup runs all six supplied reference windows through the packed circuit before starting a 120-second passive BLE scan. It never waits for USB or a network connection. A phone that rotates its advertised UUID requires a newly provisioned image. These UUIDs identify a session and provide no authentication.

The scan callback uses the team scanner’s existing 128-bit service-list parser. It retains only an enrolled role, monotonic timestamp and RSSI. There is space for 128 pending packets. The foreground loop closes exact half-open 500 ms windows, reduces each role’s accepted samples to a median, and passes the two observations through the same signed sparse model. The first target window with active Kenyon cells teaches the reference and produces a stop indication. Later windows select the largest similarity at or above the shared 0.5 threshold. Equal qualifying scores abstain. The built-in orange LED displays forward intent only while the target wins. A missing target, low score, tie, decoy win, scan fault, overflow or overrun produces stop. The LED is turned off before each inference. Both emitters and all reported RSSIs in the tests were synthetic. [Parser](../../scanner/src/enrollment.h) · [Sparse C++ inference](src/circuit.h) · [Half-second reducer](src/window.h) · [Chip callback and indicator](src/main.cpp)

Optional USB diagnostics carry the accepted raw packet rows, counts, nullable medians, scores, role selection, intent, MCU compute time and internal 8-bit heap low-water mark. Role 0 is the explicitly enrolled target and role 1 is the decoy. USB output is best-effort. A cumulative counter records omitted diagnostic lines. Without a reader the device retains only the bounded working window and taught pattern. The stock Petoi board receives no signals from this firmware.

## Build and reproduce

Run from this directory. Python 3.10+, a native C++11 compiler and PlatformIO 6.1.18 are required. The pinned PlatformIO Espressif32 6.10.0 platform uses Arduino-ESP32 2.0.17, ESP-IDF 4.4.7 and Xtensa GCC 8.4.0. The source export and Python fixture file are taken from this checkout. Build products appear in `.pio/build/<environment>/`.

```sh
python verify.py
uvx --from platformio==6.1.18 pio run -e xiao_fixture
```

The explicitly named fixture build uses target `00000000-0000-4000-8000-000000000001` and decoy `00000000-0000-4000-8000-000000000002`. To build for an assigned pair, set `FLYNOSE_TARGET_UUID` and `FLYNOSE_DECOY_UUID` to the foreground advertisers’ exact lowercase session strings and run the following command.

```sh
uvx --from platformio==6.1.18 pio run -e xiao
```

The recorded `xiao` build used the first seeded pair from the [additional Python vectors](../../iphone/tests/live_vectors.json). We also ran the build with both variables unset and verified it refused to produce a newly provisioned image. The fixture BIN is the application partition for this XIAO board. It contains neither a bootloader nor a partition table. Placing it on a Petoi BiBoard would replace the robot firmware and is outside this design.

[verify.py](verify.py) compares all 2,597 output bits per window and each similarity score against Python. It separately injects raw legacy advertisements. A target at −112 dBm and a −40 dBm decoy leave teaching pending. With the target taught at −68 dBm, an enrolled −77 dBm target scores 0.962 and a stronger −55 dBm decoy scores 0.077. The tested path also covers an unrelated UUID, manufacturer data, unavailable RSSI, a packet exactly on the window boundary, decoy-only and empty windows, a weak taught target, deadline overrun and queue overflow. The two memory budgets above come from the target linker. The host ran the model reference check and window fixtures.

## Hardware handoff

First check the board variant, attached U.FL antenna and bounded 120-second session with an assigned phone pair. Measure packet delivery, dropped diagnostic lines, per-window latency, internal heap low-water mark and power on the actual board, both with USB logging and on battery. The LED is an on-board diagnostic. Real Bittle control still needs a separately verified interface to the stock BiBoard, independently observed stop behavior, an operator override and obstacle handling. The measured USB-host transaction is a separate path. [Seeed board, LED and antenna documentation](https://wiki.seeedstudio.com/xiao_esp32s3_getting_started/) · [Espressif BLE GAP API](https://docs.espressif.com/projects/esp-idf/en/v4.4.7/esp32s3/api-reference/bluetooth/esp_gap_ble.html) · [Bittle USB bench record](../../actuator/bench_2026_12_05/README.md)

## Source and rights

Model tables come from the team’s pinned, seed-0 right-hemisphere olfactory/mushroom-body extraction. The generator checks both the source pack identifier and a SHA-256 covering the exported numerical arrays and parameters. Float32 weights and rate storage, Float64 accumulation, Kenyon-cell normalization and ORN clamping follow the shared phone export. FlyWire Consortium, Dorkenwald et al. and Schlegel et al. supplied v783 reconstruction data under CC BY 4.0. The C++ port and enrollment-specific build configuration are team adaptations. [Phone export and model lineage](../../../docs/research/fly-nose-phone/README.md) · [FlyWire data](https://doi.org/10.5281/zenodo.10676866) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

Required Notice: Copyright (c) 2026 Neuraffica, Inc. (https://neuraffica.com)

The starter kit uses PolyForm Noncommercial 1.0.0. The XIAO build uses the same Arduino and Espressif components as the existing scanner. [Starter-kit terms](../../../flybrain/LICENSE.md) · [Scanner dependencies and licenses](../../scanner/README.md#reuse-and-remaining-evidence)
