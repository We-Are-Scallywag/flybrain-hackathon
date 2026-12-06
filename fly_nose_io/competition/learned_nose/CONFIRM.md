# Learned nose CONFIRM: FlyNose vs. the frozen 256-step ANN on the 55 reserved chemicals

**Verdict (preregistered rule): CONFIRMED.** On 100 new 12-way episodes (`639500–639599`) drawn from the 55 reserved chemicals, with 7 new network/calibration seeds (`63070–63076`), the unchanged FlyNose connectome identified 94.19% of queries. The frozen 256-step episodic ANN identified 86.40%. The paired difference is +7.79 pp, with a 95% interval of +4.02 to +12.17. FlyNose also beat degree-rewired wiring by +85.56 pp and random wiring by +85.40 pp. All three primary intervals exclude zero, and both ANN validity checks pass.

Provenance: prereg `39eb212` → stage-2 lock `1125054` (`CONFIRM_LOCK.json`, sha256 `dd03edfb…5a53`). The run executed exactly once at HEAD `1125054`, and the runner verified the lock before reading the reserved pool. [Prereg](CONFIRM_PREREG.md) · [Runner](confirm.py) · [Stdlib audit](confirm_audit.py) · [Outputs](confirm/)

This is a held-out comparison on new inputs only. These 55 chemical identities were already known to the team from other assays: `olfactory_reliability` CONFIRM measured FlyNose connectome at 95.03% on this pool, and `odor_dog` also used it. What is new here is the stream, the noise and mask draws, the seeds, the trained networks, and the ANN contrast. None of the 55 chemicals was in the ANN's training data or the DEV pool.

| Arm (7 seeds × 100 episodes × 12 queries = 8,400) | Correct | Accuracy, % [95%] |
|---|---:|---:|
| Receptor-class means (uses receptor labels) | 8,281 | 98.58 [97.20, 99.59] |
| **FlyNose connectome** | **7,912** | **94.19 [91.28, 96.66]** |
| **ANN, 256 steps (frozen DEV primary)** | **7,258** | **86.40 [81.92, 90.18]** |
| Permuted-pair control, 256 steps | 1,106 | 13.17 [10.23, 16.31] |
| FlyNose random wiring | 738 | 8.79 [7.23, 10.50] |
| ANN untrained (0 steps) | 731 | 8.70 [6.93, 10.64] |
| FlyNose degree-rewired | 725 | 8.63 [6.17, 11.55] |

| Contrast | Role | Diff, pp [paired 95%] | Passes |
|---|---|---:|:---:|
| connectome − ANN@256 | primary | +7.79 [+4.02, +12.17] | yes |
| connectome − rewired | primary | +85.56 [+81.33, +89.29] | yes |
| connectome − random | primary | +85.40 [+82.11, +88.49] | yes |
| ANN@256 − ANN@0 | validity | +77.70 [+73.13, +81.76] | yes |
| ANN@256 − permuted@256 | validity | +73.24 [+67.23, +78.78] | yes |
| class_mean − connectome | descriptive | +4.39 [+2.13, +7.02] | — |
| class_mean − ANN@256 | descriptive | +12.18 [+8.49, +16.66] | — |
| permuted@256 − ANN@0 | descriptive | +4.46 [+1.20, +8.11] | — |

Chance is 8.33%. The interval is a paired crossed bootstrap over seed, episode and true chemical, with 2,500 draws and seed `SeedSequence([639500, 2500])`.

## Notes

- **Simple glomerular averaging beats both.** `class_mean` beats FlyNose by +4.39 pp and the ANN by +12.18 pp. It receives the generator's receptor labels, which neither model does. The DEV ordering (class_mean > FlyNose > ANN) replicated.
- **The permuted control is slightly above chance.** It scored 13.17%, which is +4.46 pp over the untrained net, and that interval excludes zero. DEV showed the same thing (12.89%). A random target permutation agrees with the true pairing for about 1 in 12 queries, so this control still receives a small amount of real pairing signal. Its training loss stayed at chance (last 16 steps ≈ 2.49 ≈ ln 12 for every seed), while paired training reached about 0.21. This is not evidence of leakage, but the control is not a pure null.
- **Scope.** One untuned 1134→344 ReLU network at one fixed budget: 256 Adam steps, 3,072 labelled pairs, the exact DEV training episodes. This result makes no claim about tuned MLPs, larger networks, larger budgets or other model families. The ANN's spread across seeds (1,003–1,051 correct) is wider than FlyNose's (1,130–1,131).
- **Code path exercised before the prereg commit.** A DEV-only selftest showed that the 256-step trainer reproduces the DEV checkpoint hashes, and that all 840 DEV rows match across the 7 arms. A rehearsal also ran on DEV chemicals relabelled with fake keys. Its numbers are not evidence. Its `class_mean` total happened to equal 8,281 too, but the per-row errors differ in 210 of 8,400 rows and the chemicals differ, so the reserved pool was really used.

## Controls self-audit, parity, compute

- `confirm_audit.py` uses the standard library only. It passed every check:
  - SHA256SUMS, plus lock and provenance consistency (HEAD and lock hash in `STARTED` and `run.json`);
  - training chemicals equal the DEV TRAIN set, and the reserved pool is disjoint from all 55 DEV chemicals;
  - 8,400 rows per arm, all paired on identical (seed, episode, query, truth), and every prediction in its episode's 12-chemical gallery;
  - `correct` ⇔ predicted = truth ⇔ rank of truth 1;
  - every count and contrast point estimate recomputed from raw rows, and the verdict re-derived from the rule;
  - test input hashes disjoint from training inputs;
  - paired@0 = permuted@0 weights, and paired@256 and permuted@256 distinct from init;
  - connectome wiring seed-independent, rewired and random distinct from the connectome for every seed, and rewired distinct across seeds;
  - zero top-1 parity mismatches.
- Label-blindness: for every CPU-scored arm and episode, choices were asserted unchanged under two relabellings of the truth.
- CPU/GPU parity. All 25,200 ANN test queries were recomputed in float64 NumPy:
  - top-1 mismatches: 0;
  - truth-rank mismatches: 0;
  - queries with any difference in the full 12-reference ranking: 2, from float32 near-ties below rank 1;
  - max absolute cosine difference: 1.11 × 10⁻⁶.
- Compute: RTX Spark N1X, PyTorch 2.15.0+cu132, TF32 off, deterministic algorithms.
  - Peak allocated GPU memory: 64.6 MiB (512 MiB cap).
  - ANN training: 4.99 s for 14 models × 256 steps. Inference: 29 ms for 21 evaluations.
  - FlyNose: 38 s on CPU for 21 variant × seed runs.
  - Wall clock: 45 s.
- `run.py` was not changed (hash locked), and `run.py --out X` reproduced `dev/SHA256SUMS` byte for byte before the prereg.

```bash
export PYTHONPATH=.:flybrain/demos/fly-nose/src:flybrain/packages/flybrain-data/src OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
PY=/home/bbopen/Projects/infodesk-analyst-index/.venv/bin/python
$PY fly_nose_io/competition/learned_nose/confirm_audit.py            # audit the committed release
$PY -m fly_nose_io.competition.learned_nose.confirm --selftest /tmp/ln-selftest   # DEV-only equivalence check
```

`confirm.py` refuses to run over an existing `confirm/` directory by design. No second CONFIRM run was made, so byte-for-byte reproduction of `confirm/` is untested. Determinism is supported indirectly: the same trainer and pipeline reproduced the DEV hashes and rows in the selftest. An independent rerun would check out `1125054` with `--out` pointed to a new directory, then compare `predictions.csv.gz`, `summary.json`, `checkpoints.sha256` and `test_inputs.sha256`. `run.json` and `STARTED` hold timings and HEAD.
