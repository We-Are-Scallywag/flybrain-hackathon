# Recognizing one enrolled target among two sessions

The direct token template ranked all 256 identifiable held-out cases correctly. Across the same 64 enrollment pairs and three calibration seeds, the original fly model averaged 82.1% rank accuracy. Removing RSSI amplitude from identity scoring improved the fly model on a second fresh panel, from 87.8% to 96.4%. The direct template reached 100% there too.

## Evidence for Brian

| Input | Exact UUID | Token template | Encoder cosine | Fly | Rewired | Random |
|---|---:|---:|---:|---:|---:|---:|
| Session UUID only | 100.0% | 100.0% | 100.0% | 94.0% | 97.4% | 95.3% |
| All features | 100.0% | 100.0% | 100.0% | 90.6% | 100.0% | 91.7% |
| Name omitted | 100.0% | 100.0% | 100.0% | 74.0% | 93.2% | 81.2% |
| Session UUID omitted | 50.0% | 100.0% | 100.0% | 69.8% | 95.8% | 69.3% |
| Same shared service only | 50.0% | 50.0% | 50.0% | 50.0% | 50.0% | 50.0% |

The primary paired difference in accuracy between the fly model and the Jaccard token template was −17.9 percentage points (95% bootstrap interval −23.2 to −13.0). The four distinguishable regimes received equal weight. All models tied on every identical-input pair from the fifth regime. There were 64 unique families on this panel. One tie per pair earns half credit. [Family-cluster intervals](results/paired_uncertainty.json) · [Primary counts of correct, wrong and tied rankings](results/holdout.json)

A hardware loop must decide on a single observation. Frozen single-window thresholds also exposed mistakes. With UUID-only candidates the fly models jointly accepted 108 of 192 true-target windows, missed 84, and accepted 3 of 192 decoys. The exact matcher and token template each accepted 64 of 64 targets and zero of 64 decoys. Counts of 192 repeat the same 64 identities over three neural calibrations. [Per-seed confusion counts](results/holdout_thresholds.json)

On the second panel, ranking with normalized input improved the original wiring by 8.6 percentage points (95% paired bootstrap 3.6 to 13.8) on the four identifiable regimes. The original fly wiring ranked 337 of 384 correctly with raw RSSI and 370 of 384 after normalization. The token template ranked all 128 correctly. All methods tied when both windows were identical. Random wiring also benefited from the engineering change. Recognition was tested in isolation; no robotic or physical effect was evaluated. [All secondary counts](results/iteration2.json) · [Film-ready chart](recognition.png)

Use exact session selection on hardware, keep raw signal strength for motion and reserve neural scores for a separately identified one-shot recognition experiment. For a judging comparison, compare each recognizer on exactly the same inputs, include the conventional template and label which control wins. Brian’s original ratio of teaching-stimulus score to mean decoy score answers a different question from ranking fresh target observations. These results supply no basis for identifying unnamed attendees.

## Scope

Two experiments isolate identity scoring from robot navigation. All identities, RSSI values, field omissions and packets are synthetic. The current iPhone app advertises only a session UUID. In the room integration the scanner filters on the enrolled target before inference, so that path answers a different question. Here each model must score each candidate's own observed fields before the judge uses the hidden target label.

## What ran

The first panel uses 64 unseen enrollment pairs from four data seeds, each in five conditions. The target and decoy are shown individually in randomized order. A template is taught at −60 dBm; one candidate is stronger than the other with the target equally likely by design to be the stronger or weaker one. Rank accuracy awards 1 point for putting the target first and 0.5 for a tie. Every neural variant ran with three calibration seeds, giving 192 ranked pairs per condition but only 64 distinct identity pairs. Conventional models were deterministic across neural calibration seeds and evaluated once per pair.

The exact-UUID baseline tests whether the query contains the enrolled target session. The Jaccard baseline measures the fraction of unique query or teaching tokens that they share. Encoder cosine compares the teaching and candidate activation vectors immediately after hashing tokens into artificial glomerular channels. Neural models run sixteen recurrent updates and score weighted overlap with the target's taught Kenyon-cell pattern. Degree-preserving rewiring and matched random graphs share the real network's neuron count, edge count and calibration procedure. One-shot teaching, features, candidate windows and labels are identical across competing methods. The probability of these specific feature omissions in a real phone capture remains unknown. [Frozen methods and seed assignment](DESIGN.md)

The single-window evaluation fixes a threshold from the 16 development identities per method and calibration seed and tests acceptance of each candidate independently. The second panel rescales all present adverts to teaching strength only on the recognition path. It evaluates 32 additional identity pairs with unchanged controls, separately retaining the original observed RSSI in the records. It tests whether an input-mapping choice can account for losses. It supplies no movement signal or physical measurements. [Threshold protocol](THRESHOLD.md) · [Second-panel protocol](ITERATION.md)

The radio gain ablation is an engineering intervention. In biological experiments, Olsen et al. recorded Drosophila projection-neuron activity and found population-input-dependent gain control in the antennal lobe. Those measurements do not validate replacing radio observations with a fixed amplitude. No biological data or code from that paper are bundled. [Olsen et al., Neuron (2010)](https://doi.org/10.1016/j.neuron.2010.04.009)

## Reproduce

From the repository root on an ARM or x86 host with uv and Python 3.12:

```sh
export PYTHONPATH="$PWD/flybrain/demos/fly-nose/src:$PWD/flybrain/packages/flybrain-data/src"
export OPENBLAS_NUM_THREADS=3
r=fly_nose_io/competition/recognition
uv run --no-project --python 3.12 --with numpy==2.5.5 --with pandas==3.1.2 --with pyarrow==26.0.1 \
  python -m unittest -v fly_nose_io.competition.recognition.test_compare
uv run --no-project --python 3.12 --with numpy==2.5.5 --with pandas==3.1.2 --with pyarrow==26.0.1 \
  python "$r/compare.py" dev "$r/results"
python "$r/threshold.py" fit "$r/results"
uv run --no-project --python 3.12 --with numpy==2.5.5 --with pandas==3.1.2 --with pyarrow==26.0.1 \
  python "$r/compare.py" holdout "$r/results"
python "$r/threshold.py" evaluate "$r/results"
OPENBLAS_NUM_THREADS=2 uv run --no-project --python 3.12 --with numpy==2.5.5 --with pandas==3.1.2 --with pyarrow==26.0.1 \
  python -m fly_nose_io.competition.recognition.normalize "$r/results"
uv run --no-project --python 3.12 --with numpy==2.5.5 python "$r/uncertainty.py"
```

The shipped pack in the team repository had SHA-256 `9596f0404a6b78f2d0e4b749bf3c67ecfaa30af256e995c9d850637cc53fdf23`. Recorded runs used its original NumPy implementation on the on-site RTX Spark N1X's ARM CPU. The exact UUID, token template and input-vector comparators use no physiological fitting. Figures are conditional on the finite synthetic design, model/calibration seeds and floating-point implementation. [Base team circuit](https://github.com/We-Are-Scallywag/flybrain-hackathon/tree/ed6d4f4/flybrain/demos/fly-nose) · [FlyWire v783 connectivity](https://zenodo.org/records/10676866)

## Data lineage

| Component | Frozen record |
|---|---|
| Primary families, sensor regimes, metrics | [Design commit](https://github.com/We-Are-Scallywag/flybrain-hackathon/commit/88f6ecd) |
| Rankings implementation | [Evaluator commit](https://github.com/We-Are-Scallywag/flybrain-hackathon/commit/1c48c74) |
| Threshold selection rule | [Single-window specification](https://github.com/We-Are-Scallywag/flybrain-hackathon/commit/e552257) |
| Development scores and fitted thresholds | [Freeze before first holdout](https://github.com/We-Are-Scallywag/flybrain-hackathon/commit/5b97c8f) |
| Secondary fresh seeds and fixed transform | [Normalization commit](https://github.com/We-Are-Scallywag/flybrain-hackathon/commit/36379de) |
| Clustered contrasts | [Uncertainty commit](https://github.com/We-Are-Scallywag/flybrain-hackathon/commit/633de3a) |

Every scored pair and method, including ties and errors, is stored in [dev.csv](results/dev.csv), [holdout.csv](results/holdout.csv) and [iteration2.csv](results/iteration2.csv). Identity tokens, randomized candidate ordering and field subsets regenerate from the data seed, family and condition using `synthetic_pairs`. Separate means on neural calibration seeds are available by grouping `network_seed`. The CSVs store scores at nine significant digits. [Frozen decision thresholds](results/thresholds.json) and [per-seed threshold confusion counts](results/holdout_thresholds.json) are included.
