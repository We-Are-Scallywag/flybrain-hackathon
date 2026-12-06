# ESP32 execution of the two radio search controllers

An ARM64 Linux host boots an ESP32 ROM, SPI bootloader and Xtensa application in Espressif QEMU. The firmware calls the [single-receiver active-search controller](../../biboard/ble_motion/active_search/plan.h) and the [four-site direction estimator](../four_site_firmware/choose.h) directly. A simulator can request a direction from the live guest before it chooses its next action.

## Reproduce

On ARM64 Linux, with Python 3.10+, uv, a native C++ compiler and the QEMU shared libraries available, run from this directory. The build downloads the PlatformIO toolchain on first use. On the test machine every system library was already installed.

```sh
work=$(mktemp -d)
release=esp-develop-9.2.2-20261109
asset=qemu-xtensa-softmmu-esp_develop_9.2.2_20261109-aarch64-linux-gnu.tar.xz
curl -fL "https://github.com/espressif/qemu/releases/download/$release/$asset" -o "$work/$asset"
(cd "$work" && echo "dad4a8f44b5649b1f110963d479a77edb0ad2484cde79403e3a19c50efdd5281  $asset" | sha256sum --check)
tar xf "$work/$asset" -C "$work"
qemu="$work/qemu/bin/qemu-system-xtensa"
python build.py "$work/build"
python verify.py --build "$work/build" --qemu "$qemu" --out "$work/report.json"
```

The builder uses PlatformIO 6.1.18, espressif32 6.10.0, ESP32 Arduino core 2.0.17 and GCC 8.4.0 for the guest. The native comparator used GCC 16.1.1 with undefined-behavior instrumentation. This is a standalone controller image. The staged Petoi firmware uses a different Arduino core version (2.0.12). Binary hashes identify a particular build and can vary with local paths and compiler metadata. The report includes both source hashes and per-case input/output hashes for independent comparison.

## Drive the four-site guest

```sh
python bridge.py --build "$work/build" --qemu "$qemu" --audit "$work/queries.jsonl"
```

Write one JSON matrix to standard input per line, then read one integer from standard output. In a persistent process each query starts a fresh observation matrix. Rows are forward, left, back, right. Each row contains 12 half-dBm integers in chronological order from two equal halves of a stationary, enrolled-target dwell. For example, −61.5 dBm is `-123`. Missing is `-32768`. Returned `0,1,2,3` means forward, left, back, right, and `-1` means abstain. EOF ends the process. Invalid input terminates the bridge. Diagnostic output goes to stderr. The audit file must be a new path. It records the flash digest, input matrix digest (little-endian signed 16-bit row-major), UART request/response digests and returned decision. The request digest covers command frames before the per-batch length prefix.

## What the tests cover

The final [execution report](report.json) records 51 cases, 4,159 matching native/guest command responses and 2,099 output-state checks. Those checks include 1,974 independently recorded post-arm room ticks. In a synthetic case, both medians increased by 3 dB while their interquartile intervals overlapped. The updated search controller abstained. The [initial report](initial_report.json) retains the previous build and source digests for the earlier four-site simulator integration. The four-site estimator source is identical in both.

The virtual UART performs a caller-chosen challenge and reports intermediate controller state after every command. The verifier compares every response byte to the native executable. It independently checks expected directions, abstentions, pulse deadlines, rejected inputs, terminal states, alternating exploratory turns and a clock rollover. A QEMU translated-block trace matched against the firmware ELF symbol addresses identifies Xtensa instructions in both controllers. Instruction counts in the report describe translated code in this workload; the run supplies no timing or cycle-accuracy benchmark.

Two compact traces came from the independent [MuJoCo firmware/room integration](../firmware_room/README.md). Each source row contains a physics tick every 2 ms. The fixture retains elapsed time, enrolled report tuples, the actual search-arm and stand-restored markers, and expected state from the receiver. Ground-truth coordinates, body orientation and motor commands are excluded. Only time and receiver inputs cross the emulated UART. Step, reason and move count are compared on the host after the guest responds. Before arming, the room model owns the upstream circuit and safety gates.

| Fixture | Source SHA-256 before projection | Result in recorded run |
|---|---|---|
| `room-fast.jsonl.gz` | `706edb69eb66a3523597a7d91ec5d43461cc237d3c52922e0767ce5d40da85d7` | 555 post-arm ticks. Raw simulated IMU ended the receiver eight milliseconds into the first forward probe. Its plan still reported forward at fault time. |
| `room-revised.jsonl.gz` | `ddf5fe305a8857e9067683fcd4490165df23991089d4224cac08ad0f6f1f46aa` | 1,419 post-arm ticks. With the stated ideal IMU, the policy requested forward, restored stand and finished on ambiguous evidence. |

The final room simulator reproduced the entire ideal-IMU source file byte for byte after the interquartile guard was added. The full source traces used the dynamics worker's 350 ms and 1,000 ms inference latency assumptions, respectively. The CPU verifier replays the sampled evidence and rechecks every post-arm state transition. The separate bridge lets a robot simulation use the live guest direction in its feedback loop. The four-site estimator assumes independently validated probe geometry, orientation, freshness and enrollment. Those validations belong upstream. No coordinates, phone identities or intended directions are accepted at its UART input.

Espressif documents ESP32 CPU, UART, flash and LEDC support, with Bluetooth, I²C and GPIO routing absent from this emulator. Radio callbacks and pose-complete events here are supplied test inputs. A physical BiBoard's GAP delivery, IMU bus, servo power, stopping distance and watchdog remain hardware questions. Network emulation is disabled and the UART uses process pipes. The emulator is GPL software, downloaded separately. [Espressif supported-peripherals matrix](https://github.com/espressif/esp-toolchain-docs/blob/main/qemu/README.md) · [Espressif ESP-IDF guide](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-guides/tools/qemu.html) · [Official build and source tag](https://github.com/espressif/qemu/releases/tag/esp-develop-9.2.2-20261109).
