# Active spatial search on 75 unseen fields

A controller that fit a source location from several robot positions reached **25/75 targets (33.3%)**, compared with **16/75 (21.3%)** for Brian’s frozen filtered-RSSI controller. Spatial search won 15 paired fields, lost 6 and tied 54. The estimated gain was 12.0 percentage points, with a layout-stratified bootstrap 95% interval of +1.3 to +24.0 points. A two-sided exact test on the 21 discordant pairs returned **p = 0.078**. The gain on this panel comes with appreciably more wall contacts. The two uncertainty methods differ on whether the advantage clears a conventional 5% threshold. [Frozen protocol](PROTOCOL.md) · [Paired field signs](results/field_signs.csv) · [All 300 trial outcomes](results/heldout.csv)

| Synthetic outcome | Filtered RSSI | Spatial alone | Spatial + fly gate | Spatial + shuffled gate |
| --- | ---: | ---: | ---: | ---: |
| Target arrivals | 16 | 25 | 25 | 25 |
| Timeouts | 59 | 50 | 50 | 50 |
| Wrong-target flag on failure | 27 | 20 | 20 | 20 |
| Touched decoy radius at any time | 12 | 9 | 9 | 9 |
| Collision events | 752 | 1,562 | 1,562 | 1,562 |
| Average collision events per trial | 10.0 | 20.8 | 20.8 | 20.8 |
| Mean travel distance | 18.70 m | 15.12 m | 15.12 m | 15.12 m |
| Mean time including timeouts | 166.3 s | 162.1 s | 162.1 s | 162.1 s |

| Arrivals by layout (15 seeds each) | Open | Partial | Office | Two walls | Scanned venue |
| --- | ---: | ---: | ---: | ---: | ---: |
| Filtered RSSI | 10 | 6 | 0 | 0 | 0 |
| Each spatial variant | 13 | 4 | 3 | 0 | 5 |

Real and shuffled wiring each admitted **all 23,521 target-present windows**. Every command sequence matched spatial search alone across all 75 fields. Here the interface preselects the target UUID and presents one RSSI median. Given a teaching level, the circuit gate is a deterministic function of that scalar. This experiment supplies no evidence that wiring improved recognition or motion. Brian’s separate preregistered task with nine actual candidate decoys addresses recognition. Wrong-target in these steering trials means a failed trajectory ended within the decoy radius or stayed closer to the decoy than the target throughout the last 30 simulated seconds. It does not mean the controller selected the decoy ID. Collision counts are contact events in Brian’s simulated point-body model, which blocks travel at walls. This contact-based search has no physical navigation qualification. [Numerical summary](results/summary.json) · [Brian’s recognition experiment](../../../flybrain/demos/fly-nose/results/recognition/summary.md)

## What each controller could see

The runner passes only the ten Interface v1 fields. Policies receive target-filtered RSSI, packet count and age, noisy heading, contact and stop indicators, and a single target teaching window at a nominal 1 m. Each policy acts every 500 ms. Only `Sim` owns the room, absolute robot pose, exact motion, final distances, target and decoy coordinates and arrival decision. The virtual environment reports current contact following a forward command. Learning that a wall is present can require contact. No policy gets raw decoy reports or a future sensor value. [Observation and action port](../../../flybrain/demos/fly-nose/src/fly_nose/interface.py) · [Runner](run.py) · [Unchanged physics and scoring](../../../flybrain/demos/fly-nose/src/fly_nose/sim.py)

Spatial search integrates commanded forward steps with the measured compass in a frame fixed to the starting heading. Two short probes provide a spatial baseline. At each waypoint it fits a log-distance signal model to averaged measurements in 35 cm local cells, using a robust residual loss and a fitted calibration offset. It picks a short step toward its estimate, penalizing heavily sampled cells and recently contacted regions. An obstacle turns the controller toward the less visited side regardless of RSSI. After two seconds without a packet it pauses and can resume on a fresh observation. All spatial arms use integer-dBm readings. Brian’s original baseline keeps its published floating-point median and unchanged decision loop. This preserves the strongest published baseline. The simulator traces and the absolute pose of the target never enter the policy. [Spatial policy](policy.py) · [Earlier spatial-search prototype in a different environment](../navigation/PROTOCOL.md)

Brian’s original training set uses 18 fields (six seeds in each of three layouts). Each arm ran six configurations on those fields. The filtered controller reproduced the original winner of eight windows at gain 1. Spatial alone selected waypoints at 1.3 m with novelty coefficient 0.5. The same setting was locked for both gates. At these settings the filtered controller reached 8/18 training targets and spatial search reached 7/18. The protocol was committed at `2d3839d`; code, all 432 training runs and selected settings were frozen at `a27e437` before the 75 new fields were run. Source blobs of Brian’s simulator and policy match his `790bde4` release. [Selection](results/selected.json) · [Training rows](results/train.csv) · [Original filtered baseline](../../../flybrain/demos/fly-nose/src/fly_nose/policies.py)

## Reproduce

From the repository root, use Python 3.12 with NumPy 2.5.5, SciPy 1.18.1, pandas 3.1.2 and PyArrow 26.0.1. The shared circuit pack SHA-256 is `9596f0404a6b78f2d0e4b749bf3c67ecfaa30af256e995c9d850637cc53fdf23`. The gate uses the unmodified circuit, network seed 0, and the same taught UUID token. It evaluates each integer teaching level with `learn` and all candidate levels with `sniff_many`, caching the scores for each wiring. This is exact for the quantized inputs and gives the controller no field-specific outcome or calibration data.

```sh
export PYTHONPATH="$PWD:$PWD/flybrain/demos/fly-nose/src:$PWD/flybrain/packages/flybrain-data/src"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
runpy() { uv run --no-project --python 3.12 --with numpy==2.5.5 --with scipy==1.18.1 --with pandas==3.1.2 --with pyarrow==26.0.1 python "$@"; }
outdir=$(mktemp -d)
runpy -m unittest -v fly_nose_io.competition.matched_search.test_experiment
runpy -m fly_nose_io.competition.matched_search.run train --workers 10 --output "$outdir"
runpy -m fly_nose_io.competition.matched_search.run heldout --workers 10 --output "$outdir"
cmp "$outdir/heldout.csv" fly_nose_io/competition/matched_search/results/heldout.csv
python fly_nose_io/competition/matched_search/audit.py
```

Five diagnostics passed, including direct full-circuit agreement, no missing-data RSSI, rotational invariance, contact override, and upstream baseline equivalence. The independent standard-library audit checked all 300 arrival flags against final geometry, every timeout against the 180 s limit, all field signs, and all 108 baseline training outcomes against Brian’s committed CSV (distance tolerance `1e-12` m). On this host, training took 8.18 s and held-out execution 6.99 s using 10 worker processes. A 7-worker repeat took 7.79 s and produced byte-identical trial and field-sign CSVs. These are host benchmark runtimes. [Tests](test_experiment.py) · [Independent audit](audit.py)
