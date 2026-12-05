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

NOT DONE (successor): glomerulus-preserving shuffle control (8e ADD 1; Brett's version: swaps
only within (pre glomerulus, post glomerulus) groups, run.py swaps()/weights_for() on
origin/bbopen/sim-competition fly_nose_io/competition/olfactory_gpu/run.py) on DEV 61080-61099
and as a variant in confirm_lane3.py.
