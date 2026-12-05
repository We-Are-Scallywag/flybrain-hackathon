# Learned nose: development protocol (frozen before scoring)

Question: under the same 12-way, one-reference, disjoint-ORN-mask task as `olfactory_reliability`, does a small artificial neural network trained by episodic metric learning beat Brian's unchanged FlyNose circuit on chemicals it never saw in training? This file was committed before any test episode was generated or scored. DEV only. No CONFIRM run, reserved odor, reserved stream or confirmation statistic is used.

## Data and splits

- Generator: `olfactory_reliability.experiment.episode` and `source(DEV)`, imported unchanged. The only change is the pool of source rows passed in: training episodes draw 12 of the 35 training chemicals and test episodes draw 12 of the 20 novel chemicals.
- Chemical split, fixed by rule: sort the 55 DEV InChIKeys by `sha256("learned_nose/split/v1:" + key)`. The first 35 are TRAIN and the last 20 are NOVEL. The runner asserts that the two sets are disjoint.
- Episode streams: training uses 619000–619255 (256 episodes, in that order). Test uses 619400–619499 (100 episodes). No other stream is used. The runner asserts that no test input hash appears among the training input hashes.
- Every episode draws fresh masks: disjoint per-glomerulus half-samples of individual ORNs for the reference and the query, with lognormal and additive noise and total drive 4 per view, exactly as in the generator.

## Networks

- ANN: one hidden layer, `h = ReLU(W x)`, with `W` of shape 344 × 1134 (344 = the fly's PN count), no bias, PyTorch default `Linear` initialization drawn from `torch.Generator` seeded by the network seed. Network seeds 61090, 61091 and 61092. The readout is the hidden vector `h`.
- Training (TRAIN chemicals only): one Adam step (lr 1e-3, default betas, no weight decay) per episode. For each episode, L2-normalize `h` for the 12 references and 12 queries. Logits are cosine/τ with τ = 0.1. The loss is the symmetric InfoNCE cross-entropy whose targets are the true query↔reference pairing (`order`). This pairing is the only supervision. No chemical identity, class label, mask, receptor class or glomerulus label enters the network or the loss.
- Budget and checkpoints (counted in gradient steps):
  - primary: single pass over the 256 distinct training episodes, with checkpoints at 0, 1, 4, 16, 64 and **256** (primary checkpoint, declared now);
  - secondary, disclosed: 4 and 16 passes over the same 256 episodes, giving checkpoints at 1024 and 4096. Masks repeat across passes in this regime.
- Negative control `mlp_permuted`: identical init, inputs, optimizer and schedule, but the targets are a permutation drawn from `SeedSequence([network_seed, episode_seed, 7171])`, independent of the true pairing. If the trained network gains accuracy here, the evaluation is leaking.

## Test arms (same 100 novel-chemical episodes, same inputs, same tie order)

- `flynose_connectome`, `flynose_rewired`, `flynose_random`: the unchanged 16-step FlyNose dynamics, `load_variant(v, seed)` with seeds 61090–61092. The readout is all 344 PN terminal rates.
- `raw_orn`; `class_mean` (mean per measured receptor class, which uses the generator's receptor labels).
- `mlp_paired@c` and `mlp_permuted@c` for every checkpoint c. At c = 0 both are the untrained random ReLU network.
- Every arm is scored by the same cosine nearest-reference readout (`experiment.classify` semantics), with no fitted readout parameters. Predictions are computed from features only. The truth `order` is used only to score afterwards. The runner asserts that choices are invariant to the scoring labels.

## Score, uncertainty, decision rule

- Primary metric: 12-way top-1 accuracy over 3 seeds × 100 episodes × 12 queries = 3,600 rows per arm. Chance is 8.33%.
- Paired crossed-cluster bootstrap over network seed, episode and novel chemical, 2,500 draws, report-only seed `SeedSequence([619400, 2500])`. 95% percentile intervals.
- Primary contrasts (fixed now): `mlp_paired@256 − flynose_connectome`, `mlp_paired@256 − mlp_paired@0`, `mlp_paired@256 − mlp_permuted@256`, `flynose_connectome − flynose_rewired`, `flynose_connectome − flynose_random`, `class_mean − mlp_paired@256`. Every other checkpoint is reported, but no checkpoint is selected after looking at test results.
- Winner rule: the arm that wins FlyNose vs. trained ANN is the one whose paired 95% interval for `mlp_paired@256 − flynose_connectome` excludes zero in its favor; otherwise the result is "unresolved". The secondary checkpoints are described descriptively with the same interval, but they do not change the primary verdict.

## Compute, parity, hashes

- GPU: TF32 off, deterministic algorithms, own tensor allocations capped at 512 MiB (allocator fraction plus an assertion on peak allocated). Report CUDA event times for training and test inference, along with peak allocated and reserved memory.
- CPU/GPU parity: recompute every ANN test prediction in float64 NumPy from the CPU copy of the weights using `experiment.classify`, and report the number of mismatches and the maximum absolute cosine-score difference.
- Release: raw per-query predictions (true and predicted InChIKey), training and test input hashes, checkpoint weight hashes, summary and run metadata, and `SHA256SUMS`.
