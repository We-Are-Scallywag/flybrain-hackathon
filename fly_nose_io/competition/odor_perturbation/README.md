# How small an odor change can Fly Nose distinguish?

A 5% shift toward another odor's receptor pattern left Fly Nose at chance when it had to distinguish the original from the near-copy (49.4% error, 95% simulation interval 48.1–50.6%). Yet when it knew the two original odors and encountered that same 5% shifted sample, it still recognized the original 99.1% of the time. One test measures fine discrimination, the other measures how well a familiar identity survives a change.

These are simulated responses of the team's 4,337-cell olfactory subcircuit. The 20 original odors have published receptor recordings. We transformed those recordings in software and added synthetic presentation noise. A 5% shift means moving each receptor value 5% of the way from its value for odor A toward its value for odor B. It changes the average angle between the two 23-channel profiles by 2.15°. It is not a concentration, a recipe for mixing chemicals, or a behavioral threshold for living flies.

## Two-choice error

| Receptor shift | Fly wiring | Trained MLP | Receptor-class mean | Degree-rewired | Random wiring |
|---|---:|---:|---:|---:|---:|
| 0% | 50.4% | 50.1% | 50.5% | 50.4% | 50.6% |
| 5% | 49.4% | 48.8% | 49.3% | 50.4% | 50.1% |
| 10% | 45.5% | 46.5% | 44.9% | 50.1% | 50.2% |
| 20% | 33.5% | 39.7% | 28.9% | 49.9% | 50.5% |
| 30% | 22.1% | 31.4% | 15.3% | 49.7% | 50.4% |
| 50% | 7.4% | 14.3% | 2.7% | 48.8% | 51.9% |
| 100% | 0.6% | 1.3% | 0.1% | 50.6% | 52.3% |

![Two-choice errors for each representation](confusion.png)

Each trial enrolled one noisy original and one noisy near-copy. Two independent queries, one of each, were assigned to their cosine-nearest enrolled example. Across the 380 ordered pairs, four repeats and two queries give 3,040 decisions per perturbation level per method. The two circuits with scrambled wiring hover around chance. Native glomerular convergence helps when different ORNs in each class supply the gallery and query. Class averaging receives the generator's receptor labels and gives the lowest error at the moderate and larger shifts. This comparison uses one trained network, one calibration seed and one fly reconstruction. Intervals resample mask/noise repeats within each pair, conditional on this panel and wiring. [Fixed protocol](PROTOCOL.md) · [All nine levels, both error directions and intervals](summary.csv) · [Raw predictions and similarity margins](predictions.csv.gz)

## Recognizing an altered version of a familiar odor

A secondary analysis replaced the near-copy reference with the full odor B. The same circuit called the altered sample A in **98.8%** of trials at 10% shift, **96.1%** at 20%, **88.2%** at 30%, and **51.25%** halfway between the profiles. At each fraction this uses the same 1,520 noisy variant queries and feature vectors as the discrimination task. The two reference patterns now sit farther apart. This secondary analysis was added after seeing the first curve. [Secondary design](SECONDARY.md) · [All five models](generalization.csv)

## Reproduce

From the repository root in a CUDA environment with PyTorch, NumPy, SciPy and Matplotlib:

```bash
export PYTHONPATH=.:flybrain/demos/fly-nose/src:flybrain/packages/flybrain-data/src
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
p=fly_nose_io/competition/odor_perturbation
python -m fly_nose_io.competition.odor_perturbation.run --out "$p"
python "$p/audit.py"
python "$p/plot.py"
```

The MLP runs on the RTX Spark GPU. The FlyWire model uses the project's original sparse CPU implementation and terminal projection-neuron rates. We reproduced the MLP's archived 256-step checkpoint by hash. Its 35 DEV training odors are disjoint from all 20 odors used here. This replay uses the as-distributed rates, clipped and peak-normalized, with no additional spontaneous offset. The MLP retains the original training preprocessing. Its accuracy includes that change of input convention. Measured profiles and their adaptations retain CC BY-SA 4.0 attribution. [Source data and license](../olfactory_reliability/data/LICENSE.md) · [Input correction](../baseline_sensitivity/README.md) · [Original chemical recordings](https://doi.org/10.1016/j.cell.2006.01.050)

## Trying the idea with the dog's beacon encoder

We compiled the embedded Kenyon-cell matcher on the host and replayed synthetic BLE windows through its enrollment and packet parser. A UUID maps to three artificial sensory channels. We chose distinct valid target and decoy UUIDs with exactly zero, one, two, or all three channels in common. Across 64 targets, 63 produced a teaching pattern at −60 dBm. When both beacons were tested at that same strength, mean decoy similarity to the learned target pattern rose from **0.047 → 0.278 → 0.574 → 1.000** with increasing overlap. The target won 63, 63, 61 and 0 of the 63 teachable cases, respectively. The other decisions were ties.

When both beacons were tested 10 dB weaker than at teaching, a two-channel-overlap decoy won 5 of 64 cases. The other outcomes were 54 target, one tie, three neither, and one unsuccessful teaching attempt. With zero overlap there were zero decoy wins. A one-bit change to a UUID produced zero shared channels in 6,510 of 7,808 valid neighbors. For a controlled robot demonstration, choose a UUID pair by its encoded channel overlap. These host replays used no radio, motors or measured phone readings. They score target versus decoy similarity; a motor command also requires the separate motion gate.

The first foil generator reused some decoys across targets, particularly for zero overlap. The second used an independent stream for each target and obtained 64 distinct foils per overlap level. Both are reproducible. Run `python -m fly_nose_io.competition.odor_perturbation.beacon_overlap` from the repository root in the scientific environment with a C++ compiler and OpenSSL development headers. Pass `--first-stream` for the first draw. [Main replay](beacon_summary.csv) · [First draw](beacon_summary_first_stream.csv) · [Implementation](beacon_overlap.py)

### Resolving the 30–50% interval

We reran the native circuit after inspecting the first curve, keeping every ordered odor pair and every mask/noise draw fixed. At 30%, 35%, 40%, 45% and 50% shifts, fine-discrimination errors were 22.1%, 17.3%, 13.4%, 10.7% and 7.4%. On the separate fixed-reference task, the altered sample was called the original A in 88.2%, 80.2%, 71.9%, 61.6% and 51.25% of trials. The first curve changes gradually at this resolution while the second approaches an even A/B split. These are averages across odor pairs; individual pairs can switch at different points. All overlapping original levels reproduce. [Counts and rates](midpoints.csv) · [Reproduce with the experiment environment](midpoints.py)
