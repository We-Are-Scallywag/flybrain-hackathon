# Hill-climb lane 2: which wiring block carries the effect? (DEV only)

Dec 5 2026, 2:15-2:35 PM PT. DEV seeds only (SEEDS.md): control/network seeds 61000-61099
(calibration 71000+), recognition trial seeds 610000 + (seed-61000)*100 + i, 100 trials per seed.
No PREREG, no CONFIRM run, no claim. Everything below is exploration.

## Method

- `fly_nose/hybrids.py`: a hybrid = the real pack with the counts of ONE role block copied from the
  full `rewired` control at the same seed (same `make_control` call, so each shuffled block is
  exactly what the full rewired control has there). Blocks: ORN->PN; PN->KC; LN (every block with
  LN at either end); KC->MBON; APL (every block with APL at either end). Plus `apl_off` (real
  wiring, all APL synapses removed). `load_variant` and the three existing variants are untouched.
- Every variant runs the same FlyNose code and calibration, the same selftest (`selftest.evaluate`,
  loader swapped for the hybrid-aware one) and the same recognition trials (`recognition.make_trial`
  with DEV seeds, scored with `recognition.evaluate`).
- Metrics: T/D at matched loudness (`tdr`), T/D with decoys 10-20 dB louder (`tdr_hi`), mean decoy
  approach (`dec`), recognition top-1 (`top1`, chance 10%).
- Paired per-seed difference (variant - connectome), bootstrap 95% CI over seeds (5000 resamples).
- Raw: `flybrain/demos/fly-nose/results/hill-climb/lane2/raw.jsonl`; table: `table.md` (made by
  `analyze.py`); runner: `run.py`.
- Runtime: about 45 s per variant per seed with 5 workers on the shared Mac, so the run was cut at
  the deadline with fewer than the 20 seeds asked for (n per row in the table). `apl_off` runs
  last per seed, so it has fewer seeds.

## Results (paired diff vs full real, 95% bootstrap CI; * = CI excludes 0)

See `flybrain/demos/fly-nose/results/hill-climb/lane2/table.md` (copied below at commit time).

Seeds 61000-61019 were launched; the run was stopped at 2:30 PM PT with 66 of 180 rows done.

| variant (block shuffled) | n seeds | T/D same loudness: diff vs real [95% CI] | T/D decoys 10-20 dB louder: diff vs real [95% CI] | decoy approach: diff vs real [95% CI] | recognition top-1: diff vs real [95% CI] |
|---|---|---|---|---|---|
| connectome (mean level) | 10 | 4.737 | 4.203 | 0.221 | 0.267 |
| rewired | 10 | -2.294 [-2.570, -2.063] * | -1.764 [-2.087, -1.500] * | +0.195 [+0.176, +0.216] * | +0.102 [+0.071, +0.128] * |
| random | 10 | -0.894 [-1.247, -0.561] * | -1.280 [-1.617, -1.015] * | +0.045 [+0.025, +0.065] * | -0.119 [-0.158, -0.080] * |
| shuf_orn_pn | 10 | -2.377 [-2.687, -2.108] * | -2.092 [-2.428, -1.792] * | +0.214 [+0.187, +0.238] * | +0.012 [-0.022, +0.044] |
| shuf_pn_kc | 6 | +0.648 [+0.460, +0.829] * | +0.491 [+0.344, +0.618] * | -0.021 [-0.026, -0.015] * | +0.012 [+0.003, +0.022] * |
| shuf_ln | 5 | +0.238 [+0.078, +0.388] * | +0.680 [+0.525, +0.830] * | -0.010 [-0.015, -0.005] * | +0.070 [+0.046, +0.094] * |
| shuf_kc_mbon | 5 | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] |
| shuf_apl | 5 | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] | +0.000 [+0.000, +0.000] |
| apl_off | 5 | -0.014 [-0.119, +0.079] | +0.218 [+0.108, +0.342] * | -0.000 [-0.003, +0.003] | +0.058 [+0.038, +0.078] * |

* = CI excludes zero. Negative T/D / top-1 diff = the shuffle HURT (real block helps); positive decoy diff = shuffle raised decoy approach.


## Hypotheses, one per block

| # | hypothesis | verdict (DEV) |
|---|---|---|
| H1 | The real ORN->PN block (glomerular convergence) carries the selftest T/D advantage | SUPPORTED on DEV. Shuffling ORN->PN alone reproduces the whole full-rewired T/D drop and decoy-approach rise. But it does not change recognition top-1 (+1.2 pp, CI -2.2 to +4.4), while the full rewired control is +10 pp better than real on top-1. |
| H2 | The real PN->KC block carries it | REJECTED. Shuffling it slightly raises T/D and top-1 (the real block is a little worse). |
| H3 | The real LN block carries it | REJECTED. Shuffling it raises T/D (louder decoys) and top-1. |
| H4 | The real KC->MBON block carries it | UNTESTABLE with this shuffle: the result is identical to real at every seed. The swap keeps each KC's synapse counts, so each KC's total MBON weight (the only thing the readout uses) is unchanged. Needs a different null (e.g. permute KC->MBON weights across KCs). |
| H5 | The real APL wiring carries it | UNTESTABLE with this shuffle: there is one APL neuron, so no degree-preserving swap can move an APL edge (shuffled = real exactly). |
| H6 | APL feedback matters at all | `apl_off` vs real: removing APL leaves matched-loudness T/D unchanged (CI spans 0) and raises louder-decoy T/D and top-1 (+5.8 pp); real APL does not help these metrics. |

## Reading

The only block whose real wiring separates from a shuffle in the real-is-better direction on the
selftest is ORN->PN, and that same shuffle leaves recognition top-1 unchanged. So the selftest T/D "effect"
looks like a property of how the real glomerular map spreads (or concentrates) ORN drive onto PNs
under this encoder, not a general recognition advantage. A likely mechanism to check next: the
encoder hashes tokens to glomeruli; the real ORN->PN map keeps each glomerulus on few PNs, so
unrelated adverts overlap less (low decoy approach) without helping pick noisy copies of the target. Not claimed; DEV only.
