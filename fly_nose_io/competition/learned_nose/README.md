# Learned nose: a trained ANN vs. FlyNose on novel chemicals (DEV)

**Verdict (pre-registered primary contrast): FlyNose wins.** On 100 fresh 12-way episodes built from 20 chemicals the ANN never saw, the unchanged FlyNose connectome identified 87.83% of queries. The one-hidden-layer ReLU network trained by episodic contrastive learning on 256 episodes of 35 other chemicals identified 78.78%. The paired difference is −9.06 percentage points (95% interval −16.06 to −2.53), which excludes zero. Receptor-class means, which receive the generator's receptor labels, beat both with 95.75%. The protocol was frozen and committed (`68bbf56`, then a crash-only device-index fix in `97f7e79`) before any test episode existed. [Protocol](PROTOCOL.md) · [Runner](run.py) · [Raw-file audit](audit.py)

| Arm (3 seeds × 100 episodes × 12 queries = 3,600) | Correct | Accuracy, % [95%] | minus FlyNose connectome, pp [paired 95%] |
|---|---:|---:|---:|
| Receptor-class means (uses receptor labels) | 3,447 | 95.75 [91.85, 98.56] | +7.92 |
| **FlyNose connectome, 344 PN readout** | **3,162** | **87.83 [82.21, 92.74]** | reference |
| ANN, 1,024 steps (4 passes, secondary) | 2,912 | 80.89 [72.78, 88.29] | −6.94 [−14.69, −0.03] |
| **ANN, 256 steps (primary)** | **2,836** | **78.78 [70.95, 86.32]** | **−9.06 [−16.06, −2.53]** |
| ANN, 4,096 steps (16 passes, secondary) | 2,702 | 75.06 [63.16, 85.55] | −12.78 [−22.82, −4.43] |
| ANN, 64 steps | 2,542 | 70.61 [60.46, 80.52] | −17.22 [−26.09, −8.64] |
| ANN, 16 steps | 1,541 | 42.81 [33.47, 52.63] | −45.03 |
| ANN, 4 steps | 730 | 20.28 [16.48, 24.71] | −67.56 |
| Permuted-pair control, 256 steps | 464 | 12.89 [8.68, 17.40] | — |
| ANN, 1 step | 354 | 9.83 | −78.00 |
| FlyNose degree-rewired | 326 | 9.06 | −78.78 [−85.19, −71.81] |
| Raw ORNs | 303 | 8.42 | — |
| FlyNose random wiring | 279 | 7.75 | −80.08 [−85.47, −73.93] |
| ANN before training (0 steps, random ReLU) | 261 | 7.25 | −80.58 |

Chance is 8.33%. Training produced a large and real effect: ANN@256 minus ANN@0 is +71.53 pp [63.60, 78.92] and minus the permuted control +65.89 pp [55.91, 75.36]. All permuted-control checkpoints are in `dev/summary.json`. They peak at 12.89% at 256 steps, while their training loss is still at chance (2.49 ≈ ln 12), and fall back to 8.58% by 4,096 steps. Some above-chance result is expected without leakage: a random target permutation agrees with the true pairing for about 1 of 12 queries per episode, so the control still receives a small amount of real pairing signal. The secondary 1,024-step checkpoint comes closest to FlyNose, and its interval only just excludes zero. Training longer did not catch up: 4,096 steps scored lower, with near-zero training loss (overfitting the 256 reused episodes). The secondary checkpoints do not change the primary verdict, and no checkpoint was chosen after seeing test results.

## Conditions under which this holds

- 12-way one-shot identification, with disjoint per-glomerulus half-samples of ORNs for the reference and the query, lognormal (σ 0.5) and additive (SD 0.12) noise, total drive 4. The `olfactory_reliability.experiment.episode` generator was imported unchanged.
- ANN: 1134 → 344 ReLU, no bias, Adam lr 1e-3, symmetric InfoNCE with τ 0.1. One step per episode, 12 labeled query↔reference pairs per step, so 3,072 pairs at the primary checkpoint. The hyperparameters were not tuned, and a larger network, a different learning rate or more distinct training episodes might close the gap. This DEV run did not test those.
- Supervision is pairing only: no chemical labels, receptor labels, masks or metadata reach the ANN. TRAIN (35) and NOVEL (20) chemicals are disjoint, and so are the training (619000–619255) and test (619400–619499) streams and their input hashes. Readouts choose from features before the truth is consulted. The runner asserts that choices do not change when the scoring labels change.

## Computational comparison

| | FlyNose connectome | Trained ANN |
|---|---|---|
| Labeled training data | none | 3,072 query↔reference pairs (primary) |
| Training compute | none | 256 Adam steps; CUDA ≈ 0.38 s per model at 256 steps (36.16 s for all 6 models × 4,096 steps, launch-bound) |
| Inference work per view | 16 steps over 46,665 sparse edges ≈ 0.75 M MAC | 1134×344 dense ≈ 0.39 M MAC |
| Measured inference, 100 episodes | 0.82 s, CPU NumPy, 1 thread | ≈ 1.15 ms CUDA (55.33 ms for 48 checkpoint × seed evaluations) |
| Prior | full reconstructed olfactory wiring (4,337 cells) | none (random init) |

FlyNose gives higher accuracy with zero labeled data or training. The ANN's advantage is cheaper, GPU-friendly inference, and it reaches about 90% of FlyNose's accuracy after about 0.4 s of GPU training. The wall-clock rows compare different hardware and are not like-for-like.

## Compute, parity, reproducibility

NVIDIA RTX Spark N1X, PyTorch 2.15.0+cu132, CUDA 13.2, TF32 off, deterministic algorithms. Peak allocated tensor memory was 64.65 MiB and peak reserved 82.00 MiB, under the 512 MiB cap enforced by allocator fraction and assertion; driver and context memory is excluded. CPU/GPU parity: all 57,600 ANN test predictions were recomputed in float64 NumPy with `experiment.classify`. There were 0 mismatches, and the maximum absolute cosine difference was 1.27 × 10⁻⁵. A second full run reproduced all five hashed outputs byte for byte. `audit.py` (standard library only) re-derives every count from the raw predictions. It checks pairing across all 21 arms, gallery membership, that test chemicals and streams are novel, and that the train and test input hashes are disjoint. The whole run took 56 s wall clock.

```bash
export PYTHONPATH=.:flybrain/demos/fly-nose/src:flybrain/packages/flybrain-data/src OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
PY=/home/bbopen/Projects/infodesk-analyst-index/.venv/bin/python
$PY -m fly_nose_io.competition.learned_nose.run --out /tmp/learned-nose && diff /tmp/learned-nose/SHA256SUMS fly_nose_io/competition/learned_nose/dev/SHA256SUMS
$PY fly_nose_io/competition/learned_nose/audit.py
```

Limits: there are only three network seeds and 20 novel chemicals, and all odors come from one Hallem–Carlson campaign under one synthetic noise model. This is a DEV result, not a confirmation. No CONFIRM pool, reserved odor or reserved stream was read beyond `experiment.source(DEV)` filtering its CSV rows.
