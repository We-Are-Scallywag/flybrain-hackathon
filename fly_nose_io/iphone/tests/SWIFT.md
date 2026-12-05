# Swift circuit replay on ARM64 Linux

On December 5, 2026, the native Swift release executable read the model export included in the iPhone project. It ran the same inference, enrollment, window and responder source files that Xcode includes in the app. Absolute score errors below are measured against the Python model.

| Replay set | Windows | Kenyon-cell bit mismatches | Largest absolute score error |
|---|---:|---:|---:|
| Model export’s six embedded examples | 6 | 0 of 15,582 | 3.07 × 10⁻⁸ |
| Six synthetic target/decoy UUID pairs | 36 | 0 of 93,492 | 5.36 × 10⁻⁸ |

Each window contains 2,597 cell states. The comparator allows a score error of 10⁻⁵ and requires exact bits, token maps and the expected model pack identifier. The Python fixture generator hashes the source pack. The Swift reference check compares the pack identifier declared by the export.

The observation tests also exercised ambiguous and unenrolled packets, unavailable RSSI, half-open 500 ms windows, accumulator reset, even and odd medians, and pre-enrollment preview scores. For each assigned pair the test first delivered a target at −112 and −106 dBm with a decoy present. No target cells fired. Both readings stayed unknown. The next valid target window taught the same enrollment. Running the same executable checks with the previous responder produced 36 failures and a maximum score error of 1. That responder stored the empty pattern and reported a similarity of 1 for the first weak target.

## Bounded enrollment and observation check

[ObservationCheck.swift](ObservationCheck.swift) runs the production enrollment filter, accumulator, circuit and responder. The independent oracle specifies target/decoy reading kinds, the taught flag, pair ID and open-window index. Python-generated fixture masks, counts and scores supply the expected Kenyon-cell output. The test checks every prefix of every four-event history using this alphabet.

| Event | Input or transition |
|---|---|
| Empty | Close one window with no reports. |
| Weak target | Receive two target reports at −112 and −106 dBm. |
| Decoy only | Receive three equal-level decoy reports with median −77 dBm. |
| Viable target | Receive three target reports with median −68 dBm. |
| Target and decoy | Receive the decoy first, then the viable target in the same window. |
| Strong decoy | Receive three decoy reports with median −55 dBm. |
| Foreign reports | Receive the other pair’s UUID and an unavailable target RSSI of 127. |
| Restart | Discard the responder and accumulator. Start with the other fixed pair. |
| Stall | Buffer a viable target, then advance six windows before handling a callback. |

The bounds are two assigned version-4 UUID pairs from the Python fixture, two enrollment modes (target only and target plus decoy), nine input classes and four events per history. The full search passed all 13,122 histories and 14,760 prefix transitions. The ARM64 release executable completed the state, clock and Python parity checks together in 8.58 seconds. For each transition, the test checks the stored target mask against Python, the window index, enrollment, per-slot unknown/empty/teaching/response results and, when applicable, packet count, median, active-cell count and similarity. A restart in this test models the creation of fresh portable state. Apple delegate delivery and notification timing remain outside the model.

A separate clock check covers 135 combinations of initial and next window index and buffered samples. A jump of one million windows with a pending report produces exactly two outputs, the buffered window and the most recent empty window. The app timestamps reports when their delegates run on the main queue. With that convention the intermediate windows contain no samples and cannot alter the learned pattern. The open index still advances across all elapsed windows. In a disposable build that dropped the buffered input during catch-up, the same executable reported 5,877 failed assertions. The repaired version reported zero.

The scanner lifecycle review followed Start, Stop, background entry, radio loss, one-shot timer replacement and haptic emission in [Sniffer.swift](../FlyNose/Sniffer.swift). End clears the active manager before detaching the delegate, invalidates the current timer and discards the observation state. New code checks a timer callback’s identity, coalesces delayed empty windows, and permits a haptic only for the latest completed window while the app is active. The scanner supplies the main dispatch queue for central events. Its timer selector now takes the timer argument Apple documents. The Apple-facing source was syntax-parsed. Scheduling, radio delivery and haptic behavior on iOS still require an observed device run. [Apple timer selector](https://developer.apple.com/documentation/foundation/timer/scheduledtimer%28timeinterval%3Atarget%3Aselector%3Auserinfo%3Arepeats%3A%29) · [Apple central event queue](https://developer.apple.com/documentation/corebluetooth/cbcentralmanager/init%28delegate%3Aqueue%3Aoptions%3A%29)

## Run from the repository root

The release test ran with Swift 6.2.3 in Swift 5 language mode on Linux `aarch64-unknown-linux-gnu`. The script copies the app sources into a temporary Swift package, parses the six app source files and compiles the numerical and observation sources along with the test harness. The Docker command mounts the checkout read-only.

```sh
docker run --rm --platform=linux/arm64 \
  --mount "type=bind,source=$PWD,target=/src,readonly" \
  swift@sha256:6dd90eb2359663a2cde8f03e9951f488b23134b3b8fce20e9dcb6cada75dd803 \
  /src/fly_nose_io/iphone/tests/linux-check.sh
```

The image is the official `swift:6.2.3-noble` image, pinned by digest. SwiftPM resolves the test-only dependencies using the checked-in lockfile. Linux uses Apple’s `Crypto.SHA256` from swift-crypto 3.15.1. The iOS target imports the system’s `CryptoKit`. [Swift Docker instructions](https://www.swift.org/install/linux/docker/) · [Apple swift-crypto at the tested revision](https://github.com/apple/swift-crypto/tree/95ba0316a9b733e92bb6b071255ff46263bbe7dc)

The original Python fixture file regenerated byte-for-byte with Python 3.12, NumPy 2.5.5, pandas 3.1.2 and PyArrow 26.0.1. Its SHA-256 was `19f26a2e4f57d5111be2e776dc0cb1a171d3c8746a6c0aaa74fcd860d1818951`. With the team model and data pack available, reproduce the check in a temporary directory.

```sh
test_dir=fly_nose_io/iphone/tests
gold_dir=$(mktemp -d)
cp "$test_dir/make_vectors.py" "$gold_dir/"
OPENBLAS_NUM_THREADS=4 \
PYTHONPATH="$PWD/flybrain/demos/fly-nose/src:$PWD/flybrain/packages/flybrain-data/src" \
  uv run --no-project --python 3.12 --with numpy==2.5.5 --with pandas==3.1.2 \
    --with pyarrow==26.0.1 python "$gold_dir/make_vectors.py"
cmp "$gold_dir/live_vectors.json" "$test_dir/live_vectors.json"
node "$test_dir/check_live.mjs"
python3 "$test_dir/check_project.py"
```

The T3 device inventory listed a Linux host, zero devices and no macOS/Xcode simulator host. The Swift frontend parsed the Apple-only source syntax. Apple-framework type checking, signing, CoreBluetooth reception, phone inference time, haptics and the scanner display still need a Mac build and an observed phone run. All RSSI values used in these tests are synthetic.
