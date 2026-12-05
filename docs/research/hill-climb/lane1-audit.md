# Lane 1 audit of lane 3's model change (DEV only, seeds 61080-61099)

Candidate: lane3 = {split_apl: True, encoding: "orn_noise", rssi_sd_db: 6.0, p_detect: 0.7}.
Scripts: `flybrain/demos/fly-nose/results/hill-climb/lane1-audit/` (audit_a.py, audit_c.py,
replicate.py; raw `replicate_trials.csv`). No CONFIRM seed touched.

(a) Variant-specific leaks: none found.
- `orn_glom` labels identical across connectome/rewired/random (same hash); 2 of 1134 ORNs have
  glomerulus -1 (zero drive) in every variant.
- Calibration calls `_drive` once, so the ORN-noise RNG advances identically per variant: state
  after construction and the first drive are bit-identical across variants (seed 61080), and the
  end-of-run state is identical for every (config, seed) in the replication. The noise draws are
  common random numbers already; lane3.md's caveat ("not identical across variants") is wrong in
  the safe direction.
(b) CRN: holds by construction (above), so the replication below is a CRN run.
(c) lane3=None is bit-identical to main (same activity hash, approaches, gains, theta for all three
  variants, seed 61081). split_apl: PN/LN gains unchanged, KC/APL/MBON gains and KC theta
  recalibrate (the routine runs through _run). It stops scaling ALL non-PN KC input, i.e. KC->KC
  (942 edges) and MBON->KC (2) as well as APL->KC (2586); lane3.md says APL only. PN/LN rates also
  change, through feedback from KC-downstream cells (there are no KC->PN/LN edges). Random wiring
  has a degenerate calibration in main too (APL gain 8.6e6; 1419 with split_apl).
(d) What the shuffles do to ORN->PN: rewired = degree-preserving swaps inside the ORN->PN role
  block: each ORN keeps its PN out-degree and synapse counts, each PN keeps its ORN in-degree
  (2100 edges, 166 PNs with ORN input in both). Glomerular purity of a PN's ORN inputs drops from
  0.97 (real) to 0.31. Random: ORN edges land anywhere (only 908 reach PNs, spread over 316 PNs;
  purity 0.49 by small counts). So rewired is the right null for "glomerular convergence";
  random is a much weaker control.

Replication on DEV 61080-61099 (20 seeds, 40 trials/regime/seed; paired per seed, bootstrap 95%):
| config | regime | real | shuffled | random | real-shuf | real-rand |
|---|---|---|---|---|---|---|
| base | rec_hi | 0.310 | 0.370 | 0.138 | -6.0 (-9.1,-3.1) | +17.2 (+13.6,+21.0) |
| base | rec_lo | 0.610 | 0.746 | 0.237 | -13.6 (-16.6,-11.0) | +37.2 (+32.8,+41.5) |
| split+orn_noise | rec_hi | 0.312 | 0.263 | 0.156 | +5.0 (+1.1,+9.0) | +15.6 (+11.7,+20.0) |
| split+orn_noise | rec_lo | 0.639 | 0.490 | 0.283 | +14.9 (+11.5,+18.5) | +35.6 (+31.5,+39.6) |
Scorers on the same trials: match 0.515 / 0.894, jaccard 0.571 / 0.939 (rec_hi / rec_lo).
Verdict: the candidate replicates (third DEV sample), but the gain over shuffled comes from the
shuffled control getting worse under orn_noise (0.746 -> 0.490), not real getting better
(0.610 -> 0.639), and real stays far below a plain token-overlap matcher.

## Glomerulus-preserving shuffle control (8e ADD 1), DEV 61080-61099

Variant `glom_shuffle` (`model._glom_shuffle`, reached only through
`load_variant("glom_shuffle", seed)`): the role shuffle ("rewired", same seed) everywhere except
ORN->PN. That block is the real one after degree-preserving double-edge swaps restricted to
edges with the same (ORN glomerulus, PN glomerulus) labels, empty label = own group, 20 attempts
per edge, own RNG stream `default_rng([seed, 1])`. Built like Brett's `swaps()`/`weights_for()`
(origin/bbopen/sim-competition, olfactory_gpu/run.py). Asserted on every build: PN in-degree
unchanged, each edge's PN glomerulus label unchanged, block synapse total unchanged. Checked on
61080/61081: everything outside ORN->PN equals rewired; ORN out-degree kept; deterministic.

Limits, stated: only about 350 of the 2100 ORN->PN edges can move (344 and 373 on the two seeds
checked), because most (glomerulus, glomerulus) groups are nearly complete, so there are few legal
swaps. Synapse counts travel with the ORN end, so per-PN synapse totals from a glomerulus are not
exactly real; the edge pattern at glomerulus level is. And glom_shuffle differs from real in two
ways at once (ORN->PN shuffled within glomerulus, all other blocks role-shuffled), so
real - glom_shuffle does not isolate the ORN->PN block; glom_shuffle - rewired does (they differ
only in ORN->PN).

Same run as above with the variant added (`replicate.py`, one command; the 12800 rows of the
other variants reproduce the b2f569d CSV exactly; noise RNG end state identical across all four
variants for every config and seed). Paired per seed, bootstrap 95%, pp:
| config | regime | real | shuffled | glom_shuffle | real-glom | glom-shuf |
|---|---|---|---|---|---|---|
| base | rec_hi | 0.310 | 0.370 | 0.355 | -4.5 (-6.7,-2.4) | -1.5 (-5.0,+2.0) |
| base | rec_lo | 0.610 | 0.746 | 0.685 | -7.5 (-10.0,-5.0) | -6.1 (-8.5,-3.6) |
| split+orn_noise | rec_hi | 0.312 | 0.263 | 0.352 | -4.0 (-6.4,-1.6) | +9.0 (+5.4,+12.9) |
| split+orn_noise | rec_lo | 0.639 | 0.490 | 0.690 | -5.1 (-7.5,-2.3) | +20.0 (+17.0,+23.4) |
(Bootstrap ends differ by 0.1 from the table above
in places: same data, the resampling stream is shared across more pairs.)

Verdict: under the candidate, a circuit that keeps only "which glomerulus feeds which PN" and
shuffles everything else scores higher than the real wiring in both regimes (CIs exclude 0), and
beats the role shuffle by more than real does (+9.0 / +20.0 vs +5.0 / +14.9). So the candidate's
real-over-shuffled gap is explained by glomerular ORN->PN convergence alone; nothing in this run
shows the rest of the real wiring helping, and it is consistent with it hurting. Brett saw a tie
on odour profiles; here it is worse than a tie for real. DEV only, 20 seeds, not a CONFIRM.

`confirm_lane3.py` now runs glom_shuffle as a fourth variant and prints connectome-glom_shuffle
and glom_shuffle-rewired paired CIs. Still gated by --go; not run.

## Confirm runner additions (8e's second ask), not run on CONFIRM

`confirm_lane3.py` now also runs: dose configs `detect1.0` / `detect0.4` (the fixed config with
p_detect 1.0 / 0.4, all four variants); the `glom_cos` matcher (no circuit, same noisy per-ORN
drive averaged per glomerulus) at each of the three noise levels; a pooled metric (per seed top-1
over all 80 trials) with the four paired CIs; the dose trend per seed, (connectome-rewired at
detect0.4) minus (same at detect1.0), also for connectome-glom_shuffle; `--workers N`.
Hidden `--dev-smoke DIR` runs the identical pipeline on DEV 61090-61091 into DIR. Smoke run once:
output in `results/hill-climb/lane1-audit/confirm_lane3_dev_smoke.log` (2 seeds: a plumbing check,
not a result). Checks on the smoke: 3360 trial rows and 32 selftest rows as expected; candidate
and unfixed rows equal `replicate.py`'s rows for the same seeds, trial by trial (640 + 640);
glom_cos equals `lane3/run_glommatch.py 6.0 0.7` per seed (0.500/0.825, 0.500/0.875);
`--workers 3` and `--workers 5` give byte-identical CSVs. No 63xxx seed has been touched.

Pool cut (8e, after the sim-competition lane used parts of the CONFIRM pool): the runner now uses
control seeds 63030-63069 only (40; trial seeds 633000-636999; calibration 73030-73069). DEV smoke
rerun: CSVs and printed lines byte-identical to the first smoke. Whole-word grep of every branch on
origin (*.py, *.md, *.sh, *.toml, *.yaml) for any 63xxx / 73xxx / 63xxxx number: nothing uses a
control seed in 63030-63069, a trial seed in 633000-636999, or 73030-73069, other than this runner.
One near-hit: PREREG-tdr.md uses numpy default_rng(63063) as a bootstrap resampling seed (not a
control or trial seed). Used elsewhere in the pool: 63000-63029 (tdr), 63070-63076, 63080-63089,
63093-63098, 638000-638099, 639300-639339, 639500-639599 (sim-competition lane).

## Hybrids: which real block costs points against glom_shuffle (8e's third ask), DEV 61080-61099

Candidate config (split_apl + orn_noise 6 dB / 0.7), 20 seeds, 80 trials per seed, pooled top-1,
paired per seed, bootstrap 95%, pp. Script `results/hill-climb/lane1-audit/hybrids.py` (one
command), trials in `hybrids_trials.csv`. Built like lane 2's hybrids.py: whole role blocks copied
between packs made with the same control seed. `shuf_<g>` = real with group g role-shuffled;
`shuf_rest` = real ORN->PN, all else role-shuffled; `real_<g>` = glom_shuffle with group g put back
to real. Groups: ln = every block with an LN at either end; other = what is left after ORN->PN,
ln, APL, PN->KC, KC->KC, KC->MBON. APL blocks are in no group: one neuron, the shuffle cannot change
them (0 cells differ). Checks: the five single shuffles together equal shuf_rest exactly; the
connectome / rewired / glom_shuffle rows equal replicate.py's rows trial by trial (4800).

real edges / synapses per group: {'orn_pn': (2100, 41157), 'apl': (5420, 106933), 'ln': (18768, 337859), 'pn_kc': (10304, 140874), 'kc_kc': (942, 5331), 'kc_mbon': (7485, 55237), 'other': (1646, 24226)}
| variant | pooled | rec_hi | rec_lo | minus real (pooled, pp) | minus glom_shuffle (pooled, pp) |
|---|---|---|---|---|---|
| connectome | 0.476 | 0.312 | 0.639 | +0.0 (+0.0,+0.0) | -4.6 (-6.7,-2.3) |
| rewired | 0.376 | 0.263 | 0.490 | -9.9 (-12.6,-7.2) | -14.5 (-17.1,-11.9) |
| glom_shuffle | 0.521 | 0.352 | 0.690 | +4.6 (+2.3,+6.7) | +0.0 (+0.0,+0.0) |
| shuf_rest | 0.522 | 0.355 | 0.689 | +4.6 (+2.5,+6.8) | +0.1 (-0.3,+0.4) |
| shuf_ln | 0.509 | 0.348 | 0.671 | +3.4 (+1.7,+4.9) | -1.2 (-2.4,+0.1) |
| shuf_pn_kc | 0.504 | 0.338 | 0.671 | +2.9 (+1.6,+4.3) | -1.7 (-3.2,-0.2) |
| shuf_kc_kc | 0.475 | 0.312 | 0.638 | -0.1 (-0.2,+0.0) | -4.6 (-6.8,-2.4) |
| shuf_kc_mbon | 0.476 | 0.312 | 0.639 | +0.0 (+0.0,+0.0) | -4.6 (-6.7,-2.3) |
| shuf_other | 0.466 | 0.312 | 0.619 | -1.0 (-1.7,-0.3) | -5.6 (-7.9,-3.2) |
| real_ln | 0.488 | 0.325 | 0.651 | +1.3 (-0.2,+2.9) | -3.3 (-5.2,-1.4) |
| real_pn_kc | 0.508 | 0.345 | 0.670 | +3.2 (+1.3,+4.9) | -1.4 (-2.4,-0.3) |
| real_kc_kc | 0.521 | 0.351 | 0.690 | +4.5 (+2.3,+6.6) | -0.1 (-0.2,+0.0) |
| real_kc_mbon | 0.521 | 0.352 | 0.690 | +4.6 (+2.3,+6.7) | +0.0 (+0.0,+0.0) |
| real_other | 0.523 | 0.355 | 0.691 | +4.8 (+2.8,+6.8) | +0.2 (-0.2,+0.6) |

Reading:
- The within-glomerulus ORN->PN swap does nothing: shuf_rest (real ORN->PN) equals glom_shuffle
  (+0.1). All of the 4.6 points come from blocks outside ORN->PN.
- Two groups carry it. LN blocks: shuffling them in real gains +3.4 (+1.7,+4.9); putting real LN
  wiring back into glom_shuffle loses 3.3 (-5.2,-1.4). PN->KC: shuffling gains +2.9 (+1.6,+4.3);
  putting it back loses 1.4 (-2.4,-0.3). They are not additive (3.4 + 2.9 > 4.6).
- KC->KC: nothing (-0.1). KC->MBON: exactly 0 by construction (the readout uses each KC's summed
  output weight, which the shuffle keeps). other: shuffling it costs 1.0 (-1.7,-0.3), so that
  real wiring helps a little.
- LN is the larger share and the more robust one in both directions. The LN path has known open
  model questions (LN signs in build.py, LN->ORN removed by the ORN clamp; branch hill-climb-g2rep),
  so this cost may be the model's, not the fly's. Same finding as lane 2 on the old model
  (shuffling PN->KC or LN helped). DEV only; not a confirmed result.
