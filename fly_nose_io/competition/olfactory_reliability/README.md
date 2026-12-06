# Odor identity across independent receptor-neuron samples

Can reconstructed projection neurons preserve odor identity when different sensory neurons carry each presentation? The output is a 12-way odor identity for a held-out presentation after one labeled example per odor. Every classifier receives the same individual neurons, sample masks, total drive, noise, candidate odors, tie order and one-example budget. Brian’s unchanged FlyNose circuit simulates all 4,337 cells in the olfactory pack for 16 steps. The classifier reads all 344 projection neurons at the last step. This is an early olfactory representation experiment. The robot’s BLE recognition and navigation benchmarks have separate inputs, endpoints and results.

## Held-out result

The single registered confirmation run compared 12 odors per episode using 55 chemicals unseen in development. These are 1,200 distinct noisy queries crossed with ten wiring/calibration seeds. The registered numerical condition required 95% paired lower limits above zero against both wiring controls. Real wiring met that condition. Receptor-class means ranked first overall.

| Representation | Correct out of 12,000 | Accuracy | Real minus comparator in percentage points, paired 95% interval |
|---|---:|---:|---:|
| Receptor-class means | 11,910 | 99.250% | −4.23 [−6.39, −2.37] |
| Gaussian projection of class means | 11,893 | 99.108% | −4.08 [−6.21, −2.27] |
| **Reconstructed fly wiring, PN readout** | **11,403** | **95.025%** | Reference |
| Signed sparse projection of individual neurons | 1,047 | 8.725% | +86.30 [+83.30, +88.97] |
| Role-block rewiring, PN readout | 1,018 | 8.483% | +86.54 [+82.93, +89.70] |
| Random wiring, PN readout | 1,003 | 8.358% | +86.67 [+84.07, +89.04] |
| Original individual neurons | 980 | 8.167% | +86.86 [+83.51, +90.01] |

Within this severe loss-of-input simulation the recorded receptor classes carry enough information to do the task. The real fly circuit recovers most of that identity through its population of projection neurons. The two wiring controls lose it. All three neural arms use the identical rate model and readout. The comparison leaves open which anatomical detail beyond receptor-class convergence matters. Molecules share chemical properties, all odor profiles came from one experimental campaign, and the same noise model generated every episode. Broader real-world reliability requires separate evidence.

The evaluator reported 11.50 seconds. An independent raw-file check within this implementation re-derived every score from the saved predicted and true molecule IDs, validated all 84,000 rows and verified all candidate choices occupied an episode gallery. The team’s separate reviewer and completion-refuter review are tracked by the project lead. The confirmation evaluator has run once. The preregistration and frozen evaluator are in commit `8ad1168`. See `confirm/summary.json` for all intervals and per-network totals, `confirm/inputs.sha256` for all 100 episode signatures, and `confirm/predictions.csv.gz` for every raw choice. The three SHA-256 digests in manifest order are recorded in `confirm/SHA256SUMS`.

## What was measured

Hallem and Carlson measured fly-receptor spike-rate responses to odors using an empty-neuron system. The DoOR record describes purified air and a 10⁻² dilution, with water or paraffin oil depending on the compound. We used DoOR’s tabulated responses for 110 chemicals and 23 uniquely mapped receptor classes. Or33b has an ambiguous mapping and was excluded. A later comparison with the original Table S1 established that DoOR had already added each receptor’s spontaneous rate to the published odor-evoked value. The frozen preprocessing added that offset a second time and rectified the output. This convention applied to every method. The rates in the model are synthetic drives derived from the published profiles. [Primary-source reconciliation](../cross_study/primary_reconciliation.json) · [Development sensitivity to the offset](../baseline_sensitivity/README.md). The source matrix, its hashes and CC BY-SA 4.0 attribution are in `data/`. [Hallem and Carlson](https://doi.org/10.1016/j.cell.2006.01.050) · [DoOR study conditions](https://github.com/ropensci/DoOR.data/blob/db323a496577c4b4a72b5c2fcd1859e07521ffb5/data/door_dataset_info.csv) · [DoOR 2.0](https://doi.org/10.1038/srep21841)

Bhandawat et al. measured reliability and separation of real fly projection-neuron responses. Their observations motivated the question. Our two-view manipulation, fixed total input, synthetic perturbations and model outputs are separate from their measurements. Each episode uses disjoint half-samples within each receptor class, shared across all its odors. This severe intervention makes every raw reference/query dot product exactly zero. Receptor-class means exploit the known mapping used to generate the views. The role-preserving rewiring control keeps degrees inside ORN/PN and other role blocks but scrambles glomerular assignment. A difference from this control can therefore reflect coarse receptor-class convergence. [Bhandawat et al.](https://www.nature.com/articles/nn1976)

## Development

The registration in `DEV_PROTOCOL.md` preceded scoring. Numbers pool 1,200 fresh queries from 100 episodes, crossed with 3 network/calibration seeds. The real network has the same anatomical edges across seeds. Each random or shuffled network has fresh edges. The same 55 chemicals recur across episodes. Intervals in `dev/summary.json` use a paired crossed bootstrap over episode, chemical identity and network seed. Chance is 1/12 or 8.33%.

| Representation | Correct out of 3,600 | Accuracy |
|---|---:|---:|
| Receptor-class means | 3,567 | 99.08% |
| Gaussian projection of class means | 3,557 | 98.81% |
| Reconstructed fly wiring, PN readout | 3,302 | 91.72% |
| Random wiring, PN readout | 312 | 8.67% |
| Role-block rewiring, PN readout | 303 | 8.42% |
| Original individual neurons | 294 | 8.17% |
| Signed sparse projection of individual neurons | 281 | 7.81% |

Real wiring led rewired by 83.31 percentage points (paired 95% interval 78.21 to 87.52) and random by 83.06 (78.80 to 86.82). Receptor-class pooling led the fly circuit by 7.36 points (4.58 to 10.77). The sparse projection matches the fly's PN count and each PN's direct ORN fan-in. The Gaussian projection gets the same receptor labels as class pooling and expands 23 class means to 344 dimensions. Neither trains parameters on labels. Only the fly and wiring controls perform 16 steps with the full olfactory pack. No classifier receives the clean template, query identity or chemical name as a feature.

## Reproduction and audit

From the repository root on Linux, the Python environment used CPython 3.12.16, NumPy 2.5.5, SciPy 1.18.1, pandas 3.1.2, and PyArrow 26.0.1. This run used local CPUs. All measurements needed to reproduce the development results are included.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export PYTHONPATH=.:flybrain/demos/fly-nose/src:flybrain/packages/flybrain-data/src
PY=(uv run --no-project --python 3.12 --with 'numpy==2.5.5' --with 'scipy==1.18.1' --with 'pandas==3.1.2' --with 'pyarrow==26.0.1' python)
pkg=fly_nose_io.competition.olfactory_reliability
dir=fly_nose_io/competition/olfactory_reliability
"${PY[@]}" -m unittest -v "$pkg.test_dev"
"${PY[@]}" -m "$pkg.experiment" --panel dev --workers 6 --out /tmp/flynose-odor-dev-reproduction
diff -qr "$dir/dev" /tmp/flynose-odor-dev-reproduction
python "$dir/audit.py" dev
python "$dir/audit.py" confirm
(cd "$dir/confirm" && sha256sum -c SHA256SUMS)
```

The first DEV run took 3.86 seconds as reported by the evaluator. After parameterizing the untouched pool, a second DEV run produced the same compressed predictions, episode hashes and summary byte for byte. The raw audit independently checks completeness, per-network correct counts, pairing, estimated labels against known outcomes, chemical pools, 12-way tie behavior for the raw ORNs, and whether choices belong to the presented gallery. It reads predictions and skips neural inference. The frozen confirmation definition and seed blocks are in `CONFIRM_PREREG.md`.

To reconstruct the source matrix from DoOR.data, check out revision `db323a496577c4b4a72b5c2fcd1859e07521ffb5` locally and run `"${PY[@]}" -m "$pkg.extract" /path/to/DoOR.data --out /tmp/flynose-odor-source`; compare the resulting CSV and JSON with `data/`. Each source file's SHA-256 is recorded in `data/source.json`. [Source revision](https://github.com/ropensci/DoOR.data/tree/db323a496577c4b4a72b5c2fcd1859e07521ffb5)
