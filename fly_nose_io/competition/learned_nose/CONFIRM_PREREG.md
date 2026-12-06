# Learned nose: confirmatory registration (frozen before any CONFIRM training or inference)

**Candidate and what selected it.** The DEV protocol frozen in `68bbf56` (crash-only device-index fix `97f7e79`), implemented and scored in `211a64c`. On 3,600 paired DEV rows from 20 novel chemicals, the unchanged FlyNose connectome scored 87.83%. The one-hidden-layer episodic ANN at its pre-declared 256-step checkpoint scored 78.78% (paired difference −9.06 pp, 95% interval −16.06 to −2.53). Degree-rewired wiring scored 9.06%, random wiring 7.75%. Receptor-class averaging (`class_mean`) scored 95.75%, above both. This registration tests whether the FlyNose-over-ANN and FlyNose-over-topology-control orderings hold on new inputs. Nothing about the candidate changes.

**What kind of held-out test this is.** This is a new-input held-out comparison, not a test on chemicals unknown to the team. The test chemicals are the 55 reserved InChIKeys (`experiment.source(CONFIRM)`, pool `reserved`). The team already knows these identities from other assays. `olfactory_reliability` scored all 55 in its own CONFIRM run with the same episode generator (`638000–638099`, seeds `63080–63089`). There, FlyNose connectome scored 95.03% and `class_mean` 99.25%. `odor_dog` also used them in its embodied CONFIRM. So FlyNose's approximate accuracy on this pool is already known. What is new here: the episode stream, every noise and mask draw, the network/calibration seeds, every trained ANN, and the ANN-vs-FlyNose contrast on this pool. The ANN has never seen any of these 55 chemicals, and none of them is in the DEV pool. As of this commit, no learned-nose code has read the reserved pool. Before this commit, the runner was exercised only on DEV data: a DEV-only selftest (`confirm.py --selftest`) and a code-path rehearsal on DEV chemicals relabelled with fake keys, whose numbers are not evidence and are not reported.

**Frozen, unchanged from DEV.**
- Architecture: `h = ReLU(W x)`, W 344 × 1134, no bias, PyTorch-default uniform init drawn from `torch.Generator` seeded by the network seed. The readout is `h`.
- Training data and budget: the same 35 DEV TRAIN chemicals (`run.split`), the exact 256 distinct 12-query DEV training episodes `619000–619255`, in order, one Adam step each (lr 1e-3, default betas, no weight decay), symmetric InfoNCE at τ = 0.1 over the true query↔reference pairing. No augmentation is added. No CONFIRM data enters any update. The runner asserts that the training-episode input hashes are byte-identical to `dev/train_inputs.sha256`.
- Permuted-pair control: the same schedule with targets from `SeedSequence([seed, episode, 7171])`.
- FlyNose: the whole unchanged 16-step pipeline via `load_variant(v, seed)` and `FlyNose(pack, seed)`, with all 344 PN terminal rates as the readout.
- Application and scoring: `experiment.episode` generator, one labelled reference and one query per candidate, 12-way, disjoint per-glomerulus ORN half-samples, `experiment.classify` cosine nearest-reference with the episode's tie order. No fitted readout. Choices come from features alone. The runner asserts, for every CPU-scored arm and episode, that choices are invariant to two relabellings of the truth. GPU choices are computed with no access to `order`.

**New, fixed now.**
- Network/calibration seeds: `63070–63076` (7 seeds) for the ANN init and for all three FlyNose variants.
- Test episodes: `639500–639599` (100), drawing 12 of the 55 reserved chemicals each.
- Arms (exactly 7, nothing else is evaluated): `flynose_connectome`, `flynose_rewired`, `flynose_random`, `class_mean`, `mlp_paired@0` (untrained), `mlp_paired@256`, `mlp_permuted@256`. No other checkpoint is trained past 256 steps or evaluated.
- Rows: 7 seeds × 100 episodes × 12 queries = 8,400 paired rows per arm. Chance is 8.33%.

**Uncertainty.** The same paired crossed-cluster bootstrap as DEV: weights are the product of independent resamples over network seed, episode and true chemical; 2,500 draws; report seed `SeedSequence([639500, 2500])`; 95% percentile intervals.

**Decision rule (fixed now).**
- Primary pass conditions. All three are required. Each paired 95% interval must lie strictly above zero:
  1. `flynose_connectome − mlp_paired@256`
  2. `flynose_connectome − flynose_rewired`
  3. `flynose_connectome − flynose_random`
- ANN validity self-audit. Both are required for the comparison to be interpretable, with intervals strictly above zero: `mlp_paired@256 − mlp_paired@0` and `mlp_paired@256 − mlp_permuted@256`.
- Verdict:
  - `INCONCLUSIVE` if either validity check fails.
  - Otherwise `CONFIRMED` if all three primary conditions hold.
  - Otherwise `REVERSED` if the interval for condition 1 lies strictly below zero.
  - Otherwise `NOT CONFIRMED`.
- Descriptive only: `class_mean − flynose_connectome`, `class_mean − mlp_paired@256`, `mlp_permuted@256 − mlp_paired@0`.
- Scope of any claim: one untuned 1134→344 ReLU network at one fixed budget (3,072 labelled pairs). A CONFIRMED result says nothing about other architectures, tuned MLPs, larger budgets or other model families. Receptor-class averaging is expected to beat both, as it did in DEV and in `olfactory_reliability`.

**Controls self-audit (runner and `confirm_audit.py`).**
- Rewired and random wiring hashes differ from the connectome for every seed.
- The connectome is seed-independent, and the rewired controls differ across seeds.
- Paired@0 and permuted@0 weights are identical. Paired@256 and permuted@256 differ from init.
- Test input hashes are disjoint from the training input hashes.
- The reserved pool is disjoint from all 55 DEV chemicals. Every prediction lies in its episode's 12-chemical gallery.
- All arms are paired on identical (seed, episode, query, truth).
- The audit recomputes every count and every contrast point estimate from raw rows with the standard library, and re-derives the verdict from the summary intervals.

**Compute and parity.** GPU: TF32 off, deterministic algorithms, and a 512 MiB allocator cap plus a peak assertion. Every ANN test prediction is recomputed in float64 NumPy from the CPU weights with `experiment.classify`. Reported: top-1 mismatches (the audit requires 0), queries whose full 12-reference ranking differs, truth-rank mismatches, and max absolute cosine difference. Primary scores use the GPU choices.

**Run exactly once, no overwrites.**
1. Stage 1: this file, `confirm.py` and `confirm_audit.py` are committed (the prereg commit).
2. Stage 2: a later commit adds `CONFIRM_LOCK.json`, which holds the prereg commit SHA and the SHA-256 of this file, `confirm.py`, `confirm_audit.py` and `run.py`.
3. Before the reserved pool is read or any training starts, `confirm.py` verifies that:
   - the prereg commit is an ancestor of HEAD;
   - the locked files are committed and clean;
   - every hash matches;
   - this file is byte-identical to its prereg-commit version;
   - no `confirm/` output exists in the prereg commit.
4. It then creates `confirm/` with an exclusive `mkdir` and writes every output with exclusive-create. A second run, or a run over existing outputs, fails.
5. If the run crashes, the crash and any rerun are disclosed. Nothing is deleted silently.
6. All outcomes are released, whichever verdict results: per-query raw truth, prediction, tie count and rank of truth for all 7 arms; test-input hashes; every checkpoint weight hash (the weights themselves are reproducible from seed and committed code); summary; run metadata with the provenance (HEAD, lock hash); and `SHA256SUMS`.

`run.py` is unchanged, and `run.py --out X` must still reproduce `dev/SHA256SUMS` byte for byte (verified before this commit).
