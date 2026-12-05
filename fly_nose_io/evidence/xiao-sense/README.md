# Real iPhone radio and Fly Nose inference on the XIAO ESP32-S3

On December 5 the operator attached the 2.4 GHz antenna and camera expansion. The XIAO reported an ESP32-S3 rev 0.2, 8 MiB flash and 8 MiB embedded PSRAM. The Spark captured the full 8,388,608-byte original flash and verified its digest against the board before installation. A separate local backup holds the binary, integrity record and restore instructions. The scanner controls the XIAO diagnostic LED. The camera and robot were separate from the experiment.

## Stable iPhone 17 Pro Max session

Brett matched the 17 Pro Max’s foreground Advertising screen to `707832c4-b2f2-4f2b-86c6-2a4950960bc3`. After reconnecting the XIAO, we provisioned this phone as the target. The firmware requires two selectors, so the other slot held a locally generated UUID that we did not advertise. The 16 Pro’s replacement UUID was still pending. The Spark recorded USB output while the XIAO received BLE and ran inference.

In a 35 s host capture the XIAO retained **652 target reports** in 67 complete 500 ms windows. The first window taught the pattern, and all 66 subsequent windows selected the target. Packet RSSI ranged from −81 to −34 dBm with a median of −50 dBm. The median time to compute a target selection was 196.35 ms. The device reported zero scan faults and zero dropped USB output lines. Independent Python replay matched all 67 decisions and all 134 printed scores within the serial rounding tolerance. A single transmitting phone tests the physical sensor-to-indicator path. Discrimination requires both handsets. [USB enrollment](stable-17-positive/enrollment.json) · [Raw on-device reports](stable-17-positive/readout.jsonl) · [Timing and packet audit](stable-17-positive/audit.json) · [Independent replay](stable-17-positive/python-replay.json)

### Operator-observed pause and restart

In a fresh 80 s capture the XIAO learned the 17 Pro Max once. Brett paused and restarted foreground advertising without refreshing the UUID. He saw the indicator go off and come back on. The USB log shows four consecutive phases on the XIAO clock.

| Phase | End times of 500 ms windows | Windows | Target reports | XIAO output |
|---|---|---:|---:|---|
| Teach | 0.5 s | 1 | 9 | Learn the reference, indicator off |
| Before pause | 1.0–34.5 s | 68 | 645 | Target selected |
| Signal absent | 35.0–41.5 s | 14 | 0 | Stop in every window |
| Signal returned | 42.0–78.5 s | 74 | 703 | Target selected without reteaching |

The first window with returning packets contained two reports and had a target similarity of 0.9572. Independent Python replay reproduced the 157 decisions and 314 scores within the printed precision. The 1,357 reports all matched the target. The XIAO reported zero USB drops and zero scan faults. The 14 empty windows cover seven seconds of receiver time. The operator's taps have no synchronized timestamps for measuring switch latency. This run demonstrates a physical phone controlling a visible XIAO indicator through the circuit. It provides no two-phone comparison or robot gait measurement. [Operator observation](stable-17-pause-resume/operator-observation.json) · [Raw on-device reports](stable-17-pause-resume/readout.jsonl) · [Timing and packet audit](stable-17-pause-resume/audit.json) · [Independent replay](stable-17-pause-resume/python-replay.json)

## Earlier phone sessions

| Receiver and enrolled target | Target reports | Decoy reports | Observed outcome |
|---|---:|---:|---|
| Spark, iPhone 17 Pro Max | 0 | 34 | The 30 s two-session trial could not teach the target. |
| XIAO, iPhone 17 Pro Max, initial image | 0 | 8 retained | The first window missed its processing deadline. The scanner latched stop and repeated the fault. |
| XIAO, iPhone 17 Pro Max, revised image | 0 | 368 | All 44 complete half-second windows indicated stop. |
| XIAO, iPhone 16 Pro as the positive control, revised image | 490 | 0 | The first complete window taught the circuit. Each of the remaining 59 selected the 16 and reported forward intent. |

The 17's service UUID had previously been heard by the Spark and confirmed on its screen. The XIAO evidence captures the 16 alone, tested in both enrollment roles in separate sessions. The two-phone discrimination result remains open. The readouts record commanded LED state; they do not witness physical light changes.

The corrected application retained all 16 recurrent updates of the 4,337-neuron packed model. It uses float32 accumulation for incoming synapses and returns the empty mask directly for zero input. The native verification found zero mismatches over 109,074 Kenyon-cell bits, with maximum fixture score error below 0.00000006. The initial application SHA-256 was `693ad7d9825ac361a73ede72eb1952a2d10f1244667424f42e544ae3a4a2ac82`; the revised application was `7d862fad63795b0cdecebe1117c0c7a99445ab96896a2dfecee44c7691b41e8a`. Esptool independently verified the written images.

With the 16 enrolled as target, the board reported a median **305.721 ms** for the 59 selections, range 304.852–306.655 ms. The teaching window took 304.344 ms. Reported minimum internal free heap was 228,548 bytes and the cumulative count of omitted USB lines stayed at zero. Independent replay of the raw on-board packet windows matched all 60 scored decisions and 120 printed scores. Computation for two simultaneously active inputs remains unmeasured in these captures. [Real device readout](xiao-16-positive-fp32/readout.jsonl) · [Python replay](xiao-16-positive-fp32/python-replay.json) · [Raw-window audit](xiao-16-positive-fp32/audit.json)

The revised-image decoy-only run had a median 38 µs per window while waiting for a target. [Decoy-only XIAO capture](xiao-17-target-fp32/readout.jsonl) · [First image deadline fault](xiao-17-target-01/readout.jsonl) · [Spark dual-enrollment attempt](spark-17-target/capture.json) · [Native fixtures](fixture-native.json)

The run artifacts contain only the enrolled roles and their observations. The phone pair can be reprovisioned over USB after reset without reflashing; a powered scan ends after 120 seconds. To reproduce on this image use the combined provisioning and capture entry point from the repo root.

```bash
uv run --no-project --with pyserial==3.5 python -m fly_nose_io.competition.edge_enrollment.capture \
  --port "$XIAO_PORT" --target "$TARGET_UUID" --decoy "$DECOY_UUID" \
  --seconds 40 --output "$NEW_TRIAL_DIRECTORY"
```

## Processing two roles within a window

The final scanner image uses the ESP32-S3's single-precision arithmetic for rate updates and normalization. It holds the ORN inputs fixed through the 16 updates. The scanner image, SHA-256 `03182eb51b535c98464ae451daa514c691c856ef4e75580c97d4a5ad68f4368e`, was physically written and verified. The [validator](../../competition/edge/timing_validation.py) matched all 1,537,424 output bits against the pinned Python model over the complete representable RSSI domain for these two UUIDs, including missing input. The largest difference across 21,025 distinct pattern-pair scores was below 0.000000094. [Validation output](full-domain-validation.json)

A separate bench image fed synthetic pairs of RSSIs into the **physical** processor. Four two-role decisions took **386.067–386.100 ms**. This measures the model with Bluetooth disabled. Each pair was typed into the test fixture with a known target and decoy. Live simultaneous two-phone reception and computation under full radio load still need a paired capture. [Input pairs and raw on-chip timings](paired-timing.json) · [Bench-only firmware](../../competition/edge_enrollment/src/timing.h)

After reinstalling the normal scanner, a fresh physical iPhone 16 positive-control run returned 261 radio reports and 33 complete windows, including teaching and 32 target selections. The median populated selection took **196.635 ms** (range 196.132–197.224 ms). The raw replay matched all 33 decisions. We then restored the intended 17 target and 16 decoy roles. All 65 complete windows reported stop while hearing 542 matching 16 reports and zero matching 17 reports. Both radio sessions had zero USB drops and zero scan faults. The first full-flash backup is preserved. [16 target replay](xiao-16-optimized/python-replay.json) · [Restored enrollment and real readout](xiao-17-optimized/readout.jsonl)
