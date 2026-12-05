# Replay an enrolled capture on a phone

Open [the standalone capture player](fly-nose-capture.html) in a JavaScript-capable browser. The single HTML file includes the calibrated 4,337-neuron pack and 46,665 signed connections. The device that opens it executes the 16 circuit updates for each present source/window. **Run virtual HCI example** uses the included virtual receiver trace. The import button takes a real or synthetic JSONL file already on the device.

1. Collect a completed [enrolled Linux HCI capture](../linux_ble/README.md) and retain the two session UUIDs from enrollment. Transfer the file privately to the replay device. No robot is needed.
2. Open the HTML in Safari from a team-controlled, trusted HTTPS origin, or a browser that permits scripts and Web Crypto on a local file. A Files/Quick Look or GitHub source preview may show the document without running it. The page requires no runtime requests and makes no BLE connection.
3. Choose the file, enter the two enrolled UUIDs, and declare the capture origin and receiver. An “unknown” origin is allowed. Tap **Run imported capture**, then **Save replay receipt**. Keep the original JSONL on the capture device. The receipt records its SHA-256, the model-pack hash, the operator's unverified capture-origin label, the declared capture receiver, the replay browser, and each window's counts, medians, scores and selections. A Linux capture replayed on an iPhone measures phone-side inference from recorded radio data.

The importer validates all rows before inference, rejects unknown sessions and extra fields, rejects missing heartbeats and incomplete captures, and retains only complete half-open 500 ms windows. A packet exactly on a boundary belongs to the following window. Missing data has a null median and score. With no usable target pattern, the display stays **unknown**, the fly selector abstains, and no window is scored. An initial target with zero active Kenyon cells does not teach. A later viable observation can teach once, and scoring starts the next window. The receipt retains every completed window; the on-screen table shows the last 24.

## Verification

Run from the repository root. Node 26 needs no package installation for the saved-reference check.

```sh
node fly_nose_io/competition/portable_capture/verify.js
export PYTHONPATH="$PWD:$PWD/flybrain/demos/fly-nose/src:$PWD/flybrain/packages/flybrain-data/src"
OPENBLAS_NUM_THREADS=4 uv run --no-project --python 3.12 --with numpy==2.5.5 --with scipy==1.18.1 --with pandas==3.1.2 --with pyarrow==26.0.1 \
  python -m fly_nose_io.competition.portable_capture.python_parity
```

On December 5, 2026, Node 26.13.1 matched fresh Python `score_capture` on all 16 windows of `vhci-target-retired.jsonl`, including per-source counts, RSSI medians, missing values, scoring flags and every policy choice. Maximum absolute score difference was **5.78 × 10⁻⁹**. Both implementations taught at 500 ms. On an additional synthetic fixture, a weak target at 1000 ms left the state unknown and a viable target taught at 1500 ms. A decoy-only capture remained untrained, and a separate fixture exercised a previously unseen enrolled UUID. Nine invalid-input checks passed.

An offline Chromium 158.0.8127.88 session at a 390 × 844 viewport ran the bundled example, imported the virtual HCI fixture via the file picker, and downloaded its receipt. The only network-observer request was the initial `file:` navigation. The capture hash matched the original bytes. iPhone Safari, the two physical phones and a real positive capture remain unverified.

## Rebuild

```sh
python fly_nose_io/competition/portable_capture/build.py
```

The builder reads the data payload from [the existing phone export](../../../docs/research/fly-nose-phone/fly-nose-phone.html), checks the agreed source pack SHA-256 and copies [its sparse engine](../../../docs/research/fly-nose-phone/engine.js) verbatim except for exposing the existing inference and scoring functions. The original synthetic teaching fixtures are discarded. For new IDs the player derives three glomerular channels by SHA-256 using the team's UUID-token encoder convention. [Team model](https://github.com/We-Are-Scallywag/flybrain-hackathon/tree/ed6d4f4efc10c5132e850a9c0f7ecdfcfa6de340/flybrain/demos/fly-nose)

FlyWire v783, Dorkenwald et al. and Schlegel et al. (2024). Required Notice: Copyright (c) 2026 Neuraffica, Inc. (https://neuraffica.com). The standalone page includes the dataset and software attribution. [FlyWire data](https://doi.org/10.5281/zenodo.10676866) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · [PolyForm Noncommercial](https://polyformproject.org/licenses/noncommercial/1.0.0)
