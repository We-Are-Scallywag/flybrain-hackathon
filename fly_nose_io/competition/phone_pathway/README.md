# How a phone activates the Fly Nose circuit

The iPhone 16 Pro supplied one measured −54 dBm input. We supplied the same strength to the iPhone 17 Pro Max model input to ask what changes when only the session ID changes. The two IDs recruited different receptor groups. After 16 model steps, 266 and 274 Kenyon cells were active, with 28 cells in common. Removing the direct receptor-to-projection connections while holding the input and model calibration fixed erased both patterns. [Figure PNG](phone-pathway.png) · [Figure SVG](phone-pathway.svg) · [Numerical record](pathway.json)

![Measured and counterfactual radio inputs, simulated Kenyon-cell activity, and two wiring comparisons](phone-pathway.png)

**Figure caption.** The left handset uses a measured radio window. The right handset uses an injected −54 dBm value and its enrolled session UUID. Each colored square represents an active Kenyon cell at step 16. Both maps use the same cell order from the circuit pack. The layout indexes cells and carries no anatomical coordinates. The bars divide summed projection-neuron (PN) rates among cells whose annotated glomerulus matches the input, other labelled cells and unassigned cells. Removing only the direct receptor-to-PN edges is a causal intervention within this simulation. The diagram concerns a selected right-hemisphere circuit. It contains no live neural recordings, gait commands or evidence of navigation.

## From received radio to receptor input

The Spark's physical Linux HCI acquisition at commit `0e6b1f4` recorded 28 B277 reports in 25 seconds. The first half-second contained one report at 91 ms and −54 dBm, also the median across the 28 reports. It was the actual teaching window for the single-transmitter replay. This figure uses that measured first window. The 16 Pro was the target then and is the current comparison phone. The team supplied the current D86F 17 Pro Max target selector. The 17's radio level here is entirely counterfactual. Re-enrolling a phone with a different UUID changes its artificial inputs. [Raw 16 Pro capture](../linux_ble/evidence/physical-signed-iphone16-b277.jsonl) · [Archived 50-window scoring](../linux_ble/evidence/physical-signed-iphone16-b277-scores.json)

| Phone and session UUID | Three encoder indices | Anatomical glomerulus → driven receptor count |
|---|---|---|
| 16 Pro · `69f6aee6-9264-4773-b277-e8c8d79f6db5` | 51, 3, 10 | VM7d → 17, DA3 → 16, DL1 → 34 |
| 17 Pro Max · `d86f5d29-2062-4dfb-9200-540987c7829c` | 22, 2, 7 | DP1l → 12, DA2 → 22, DC2 → 12 |

The encoder hashes `uuid:<lowercase UUID>` and selects three distinct indices among 53 glomeruli. RSSI sets the same 0.92 model drive on every receptor in those three groups. Anatomical group sizes differ, so 67 and 46 of the 1,134 receptors receive input. Bluetooth supplies the token and strength. The software assigns each token to these receptor groups. [Production encoder](../../../flybrain/demos/fly-nose/src/fly_nose/encoder.py)

## What the wiring changes

Hold the 16 Pro input fixed. In the recorded FlyWire wiring, 11.66 of 23.02 total PN rate units land in PNs annotated with its three input glomeruli. Rearranging partners while preserving each neuron's degree within cell-role blocks puts 0.61 of 23.22 units there. The total response is similar while the neurons carrying it change. The 17 stimulus shows the same routing difference, with 7.92 of 27.93 units in its three matching glomeruli in the intact circuit and 0.40 of 18.96 after rewiring.

Of the 344 PNs, the supplied annotations assign 139 to a named glomerulus. The remaining 205 contribute 9.08 and 12.45 rate units in the intact circuit for the 16 and 17 inputs. The plot includes them in each denominator. Restricted to labelled PNs, 83.6% and 51.1% of the respective activity matches the driven glomeruli. The JSON includes the rates for every named group. [Annotation extraction](../../../flybrain/demos/fly-nose/src/fly_nose/build.py)

| Model, seed 0 | KCs active 16 / 17 | KCs shared | MBON rate sums 16 / 17 | 17 code versus 16 template |
|---|---:|---:|---:|---:|
| FlyWire | 266 / 274 | 28 | 0.943 / 0.820 | 0.089 |
| Degree-preserving rewiring | 313 / 391 | 71 | 1.059 / 6.539 | 0.221 |
| Random edge placement | 227 / 168 | 30 | 15.486 / 14.504 | 0.075 |
| Direct receptor → PN inputs removed after calibration | 0 / 0 | 0 | 0.006 / 0.010 | 0.000 |

The 48 mushroom-body output neurons (MBONs) have simulated rates of their own. Recognition uses a different quantity, a cosine of the binary Kenyon-cell patterns weighted by each cell's outgoing connections to MBONs. The intact run produced positive rates in 35 and 39 MBONs respectively. The JSON retains every MBON's rate, cell type and FlyWire root ID and both template directions. Each null graph gets the same calibration algorithm and seed, then its own 16 Pro template. Random placement produced a lower cross-phone similarity than the intact circuit for this pair. These single-seed examples illustrate routing and do not estimate a recognition advantage. [Model and readout](../../../flybrain/demos/fly-nose/src/fly_nose/model.py) · [Control definitions](../../../flybrain/packages/flybrain-data/src/flybrain_data/controls.py)

The direct-edge intervention starts from the calibrated intact model, removes exactly its 2,100 ORN → PN ordered pairs, and leaves the remaining 44,565 pairs, gains, thresholds, normalization and intact templates in place. Total PN activity falls to 1.04 and 1.49 units. Inputs to local neurons remain, so indirect routes can still carry activity. The small residual MBON rates coexist with zero active KCs. We did not identify every remaining contributing path. An “active” cell here has a positive final model rate in arbitrary units.

## Reproduce

Run from the repository root. The script verifies the committed model and raw-observation hashes, checks both UUID channel lists against the independent edge exporter, checks both stimulations against the public model API and checks the 16 Pro replay against all 27 populated historical windows. All original populated-window scores matched exactly in this environment. The 23 empty windows have missing scores. It uses the full 4,337-neuron selected pack, 46,665 directed pairs and the team's 16-step dynamics. No new training, holdout evaluation, operator commands or radio collection are part of the replay. [Replay script](trace.py) · [Figure generator](figure.py)

```sh
src=flybrain/demos/fly-nose/src:flybrain/packages/flybrain-data/src
dir=fly_nose_io/competition/phone_pathway
PYTHONPATH=".:$src" OPENBLAS_NUM_THREADS=2 uv run --no-project --python 3.12 \
  --with numpy==2.5.5 --with scipy==1.18.1 python "$dir/trace.py"
MPLBACKEND=Agg uv run --no-project --python 3.12 \
  --with numpy==2.5.5 --with matplotlib==3.11.2 python "$dir/figure.py"
```

The numerical file includes input and source hashes, software versions, per-stage counts, masks and rate sums. Its model pack SHA-256 is `9596f0404a6b78f2d0e4b749bf3c67ecfaa30af256e995c9d850637cc53fdf23`. FlyWire Consortium, Dorkenwald et al. and Schlegel et al. supplied the v783 reconstruction and annotations under CC BY 4.0. The team model uses reconstructed connectivity, predicted transmitter signs and artificial rate dynamics. [FlyWire dataset](https://doi.org/10.5281/zenodo.10676866) · [Data license](https://creativecommons.org/licenses/by/4.0/) · [Starter-kit terms](../../../flybrain/LICENSE.md)

Required Notice: Copyright (c) 2026 Neuraffica, Inc. (https://neuraffica.com)
