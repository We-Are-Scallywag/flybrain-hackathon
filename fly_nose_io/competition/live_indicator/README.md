# Live enrolled radio into the Fly Nose circuit

The Spark received **20 reports for the operator-enrolled iPhone 16 Pro session** during a 20 s acquisition on physical `hci0`. The other selector, supplied as an inactive iPhone 17 comparison, yielded zero reports. Each 500 ms window ran through the live Fly Nose indicator while capture was active. Teaching succeeded at 1.000 s. After teaching, the circuit selected the target 19 times and abstained 19 times. Strongest RSSI and exact-selector lookup produced the same choices. Only one enrollment was heard, so this trial measures live sensing and inference without a two-phone discrimination comparison. The program has no actuator interface. [Enrolled raw rows](evidence/iphone16-target/enrolled.jsonl) · [Timestamped decisions](evidence/iphone16-target/decisions.jsonl) · [Independent replay audit](evidence/iphone16-target/audit.json)

| Observed during this trial | Result |
| --- | --- |
| Complete windows | 40, all computed before the capture call returned |
| Empty windows | 20/40 target, 40/40 comparison; RSSI and similarity are null when absent |
| Target report RSSI at the Spark | −67 to −56 dBm, median −56.5 dBm |
| Fly similarity in target-present windows | 0.834 to 1.000, including teaching |
| Closing callback to decision, all 40 windows | Median 1.38 ms, p95 5.89 ms, maximum 6.98 ms |
| Closing callback to decision, 20 windows with a circuit score | Median 4.39 ms, p95 6.14 ms, maximum 6.98 ms |
| Nominal window end to decision, all 40 | Median 43.84 ms, p95 97.57 ms, maximum 101.29 ms |
| Largest absolute score difference from independent offline replay | 0.0 |

The receiver callback timestamps each report after receipt by Linux. Each decision is made synchronously in the first capture callback whose timestamp closes its half-open window, before the next HCI read. The callback latency includes reduction, optional teaching, scoring and selector comparison, and ends before JSON output. The nominal-end measurement uses the initial zero-tick callback as the local epoch and includes waiting for a row or heartbeat after the boundary. Neither latency is phone-transmit-to-decision latency. Counts are receiver-reported observations; transmitter advertising rate and total packets sent were unmeasured. No bystander rows, Bluetooth addresses or local names are recorded. Session UUIDs select advertisements and do not authenticate a handset.

## Reproduce or audit

From the repository root, use Linux with BlueZ and Python 3.12. The capture uses the existing enrolled HCI decoder, the shared observation reducer and the original sparse Fly Nose network with real connectivity, seed 0. Both candidate scores use the same one-shot pattern. The first target window activating a Kenyon cell teaches the circuit. A tie or absence remains explicit. Fresh capture takes an exclusive output directory and preserves an incomplete attempt under `.partial`. [Acquisition](run.py) · [Original HCI decoder](../linux_ble/capture.py) · [Model](../../../flybrain/demos/fly-nose/src/fly_nose/model.py) · [Acquisition metadata and pack hash](evidence/iphone16-target/capture.json)

```sh
export PYTHONPATH="$PWD:$PWD/flybrain/demos/fly-nose/src:$PWD/flybrain/packages/flybrain-data/src"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
runpy() { uv run --no-project --python 3.12 --with scipy==1.18.1 --with pandas==3.1.2 --with pyarrow==26.0.1 --with dbus-fast==5.2.0 python "$@"; }
runpy -m fly_nose_io.competition.live_indicator.audit fly_nose_io/competition/live_indicator/evidence/iphone16-target
runpy -m unittest -v fly_nose_io.competition.live_indicator.test_indicator
```

For a new observed session, use `runpy -m fly_nose_io.competition.live_indicator.run "$NEW_TRIAL_DIR" --target "$TARGET_UUID" --decoy "$COMPARISON_UUID" --adapter 0 --duration-ms 20000 --sudo-filter --verbose`. The optional sudo flag grants the socket helper permission for the Linux HCI event filter. The diagnostic prints only per-window numeric results for the two enrollments. A genuine two-source comparison requires two simultaneously observed enrolled streams and independent evidence of which phones advertised. The bundled 16 Pro trial stands separately.

Two software fixture tests cover boundary packets, teaching after a weak first window, missing data, comparator results, order of live publication, and rejection of unenrolled or duplicate selectors. The physical acquisition also passed a complete replay with a newly initialized model. The audit recomputes every decision from the raw file with the upstream scorer and verifies all counts, scores, choices, ages and callback clock ordering. [Fixture tests](test_indicator.py) · [Offline verifier](audit.py)

## Live close-out with the stable iPhone 17 Pro Max

With Brett's confirmed target `707832C4-B2F2-4F2B-86C6-2A4950960BC3`, the Spark received 21 reports during a 15-second foreground run. The real-time model learned in the first 500 ms. Across the remaining 29 windows it selected the target 20 times and abstained in all nine empty windows. All 30 decisions completed during acquisition and separate replay matched every score. The exact-selector and strongest-signal baselines returned the same decisions. This trial used one enrolled device and did not send motor commands. [Physical input](evidence/stable-iphone17-target/enrolled.jsonl) · [Live decisions](evidence/stable-iphone17-target/decisions.jsonl) · [Replay and timing](evidence/stable-iphone17-target/audit.json)

For this one-phone version, omit `--decoy` from the two-device command. The live indicator and replay then create only a target slot. Add the 16 Pro's current confirmed UUID to run the two-phone comparison.
