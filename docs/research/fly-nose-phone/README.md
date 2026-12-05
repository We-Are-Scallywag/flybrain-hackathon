# Run the Fly Nose circuit on a phone

[fly-nose-phone.html](fly-nose-phone.html) is a 491,304-byte standalone page with the calibrated weights, two enrolled session maps, input packets and Python reference outputs embedded. It makes zero runtime network requests. Open the file in a JavaScript-capable browser, or open it in iPhone Safari from a team-controlled private static host. A file preview or GitHub source view may only display the document. Tap **Run circuit on this device**, then **Save run receipt**. The JSON includes UTC time, browser, pack hash, all 30 inference measurements and reference checks. Keep the original alongside a recording of the phone running the test. To document a phone run, record the phone model, OS/browser version, reference check and the displayed median and p95 latency. On Linux, Chromium downloaded the receipt and passed all 30 rows without a network request. An iPhone/Safari run is pending.

The page calculates all 16 rate updates on demand using the 46,665 signed nonzero weights of the 4,337-neuron [team model at ed6d4f4](https://github.com/We-Are-Scallywag/flybrain-hackathon/tree/ed6d4f4efc10c5132e850a9c0f7ecdfcfa6de340/flybrain/demos/fly-nose). The export freezes the Python calibration (seed 0) and SHA-256 mappings for two synthetic session tokens. It trains the target pattern anew when the replay runs. Weighted Kenyon-cell overlap determines each similarity. Golden scores and masks are used exclusively for checking the result after inference. Float32 storage with JavaScript accumulation changes the summation order relative to the dense Python kernel.

This is an isolated recognition test on two enrolled IDs. Each window feeds synthetic samples from one ID directly to the circuit. The room supervisor separately filters the enrolled target; this page does not evaluate that filter, live BLE or robot navigation. Six fixtures cover self-match, changed target strength, two decoy strengths, empty input and target return. The held-out target and equal-strength decoy both have a median of −77 dBm.

| Window | Active KCs | Computed similarity |
|---|---:|---:|
| Teach target | 527 | 1.000000 |
| Held-out target | 476 | 0.961643 |
| Decoy at equal RSSI | 25 | 0.029795 |
| Stronger decoy | 96 | 0.076926 |
| Missing packets | 0 | 0.000000 |
| Returning target | 571 | 0.972101 |

On 2026-12-05, Node 26.13.1 and WebKitGTK JavaScriptCore 2.54.3 on AArch64 Linux ran the JavaScript extracted from the deliverable. All 2,597 KC bits agreed with Python on each of the six fixtures in both engines. Maximum absolute similarity error was 3.07 × 10⁻⁸ (limit 10⁻⁵). In-browser timing covers input encoding, one 16-step inference and scoring, omitting golden checks, page rendering, data download, radio collection and calibration. It measures 30 windows after six warm-up windows. It is an in-browser measurement, not a device-wide power, memory or sustained-load benchmark.

## Open on a phone without a hosting account

1. In the signed-in private repository, download the standalone HTML file using **Download raw file**, then save it to **On My iPhone** in Files.
2. Open the free Scriptable app. Tap **+**, paste the contents of the [local launcher](open-in-scriptable.js), then run it and choose the saved HTML. It reads the one chosen file into a local WebView. [App Store](https://apps.apple.com/us/app/scriptable/id1405459188) · [File picker API](https://scriptable.app/docs/reference/documentpicker/) · [WebView API](https://scriptable.app/docs/reference/webview/)
3. Use the other phone to film the screen and the tap on **Run circuit on this device**. Show the six computed rows and timings. Close the WebView with **Done**. The launcher then offers to save the JSON receipt to Files. Record the phone model and OS version alongside the take.

The fixture inputs are synthetic. The screen, receipt and observed tap together document execution on that particular phone. The Linux browser and JavaScriptCore checks cover the page. The Scriptable file picker, WebView and export still require an iPhone run.

## Rebuild and verify

From this directory, with a checkout of the team repository at ed6d4f4:

```sh
export TEAM_ROOT=/absolute/path/to/flybrain-hackathon
export PYTHONPATH="$TEAM_ROOT/flybrain/demos/fly-nose/src:$TEAM_ROOT/flybrain/packages/flybrain-data/src"
export OPENBLAS_NUM_THREADS=4
uv run --no-project --python 3.12 --with numpy==2.5.5 --with pandas==3.1.2 --with pyarrow==26.0.1 python export.py
node verify.js
/usr/lib/webkit2gtk-4.1/jsc verify.js
```

## Attribution

The JavaScript kernel adapts Brian’s Fly Nose rate equations. The team extracted and thresholded the right-hemisphere olfactory and mushroom-body circuit from the FlyWire v783 reconstruction, Dorkenwald et al. (2024) and Schlegel et al. (2024). This artifact converts those signed weights to compressed sparse row form, freezes seed-0 calibration and uses two synthetic session IDs. [FlyWire source data](https://doi.org/10.5281/zenodo.10676866) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · [Team model](https://github.com/We-Are-Scallywag/flybrain-hackathon/tree/ed6d4f4efc10c5132e850a9c0f7ecdfcfa6de340/flybrain/demos/fly-nose)

Required Notice: Copyright (c) 2026 Neuraffica, Inc. (https://neuraffica.com)

[PolyForm Noncommercial License 1.0.0](https://polyformproject.org/licenses/noncommercial/1.0.0)
