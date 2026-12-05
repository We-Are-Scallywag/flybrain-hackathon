# PREREG: does the ORN->PN convergence advantage carry over to Bluetooth adverts under per-sensor noise? (CONFIRM)

Committed before any CONFIRM run of this test. ONE run. This is the only pre-registration for the
lane 3 candidate. Written by the orchestrator (flybrain-hackathon-8e), Dec 5 2026.

## Background (all DEV, exploratory; see docs/research/hill-climb-log.md)

On the original model the real wiring loses to role-shuffled wiring on recognition (pre-registered
test a675fbe: 27.0% vs 36.7%). Two model changes, applied to every variant, reverse that on DEV:

1. `split_apl`: the PN divisive normalisation scales only the PN->KC input, not the other KC inputs
   (APL->KC, KC->KC, MBON->KC). A modelling fix from an outside review.
2. `orn_noise`: each ORN hears its own copy of an advert: RSSI + N(0, 6 dB) per ORN, and each token
   is detected by each ORN independently with p = 0.7. Physical grounds: real receptor neurons are
   independent noisy sensors; for a radio, each packet reception has its own fading and loss
   (5-10 dB RSSI jitter and tens of percent packet loss are ordinary for Bluetooth adverts).
   The original encoder copied one noiseless number to all 5-66 ORNs of a glomerulus, so ORN->PN
   convergence had nothing to average. The levels 6 dB / 0.7 were picked once by lane 3 before any
   result and never tuned.

This choice was made after seeing losses. DEV evidence: lane 3 (16 seeds), replication (30 fresh
seeds), audit (20 more seeds, no leak, common random numbers hold), dose-response (30 seeds per
point: the lead over shuffled grows with noise and is absent with perfect detection).

Known before this run, and part of the claim's limits whatever the outcome:
- The lead over shuffled comes from shuffled wiring getting worse under per-ORN noise; real stays
  about where it was. Real with both changes is below shuffled on the original model.
- A glomerulus-preserving shuffle (role shuffle everywhere, ORN->PN swapped only within
  glomerulus) beat real on DEV (-4.0 and -5.1 points for real, 20 seeds).
- Plain matchers beat the circuit by 20+ points on the same trials, including one that just
  averages the same noisy ORNs per glomerulus.
- This is the known convergence mechanism (Bhandawat et al. 2007; Jeanne & Wilson 2015) and the
  same one Brett's lane confirmed on measured odour profiles (prereg 8ad1168).

## Exactly what runs

- Code: `flybrain/demos/fly-nose/results/hill-climb/confirm_lane3.py` at the commit of this file,
  unchanged, with `--go`. `--workers` may be any number; it cannot change results (each task seeds
  its own RNG). Run on epyc01-dev from an rsynced copy of `flybrain/` at this commit.
- Control seeds 63030-63069 (40). Trial seeds 630000 + (seed - 63000) * 100 + offset, i.e. within
  633000-636999. Calibration 73030-73069. None used before by any lane (63000-63029 by the tdr
  confirm; 63070+ partly by the sim-competition lane, so excluded).
- Variants: connectome, rewired, random, glom_shuffle. Same code, calibration routine, trials and
  noise draws for all.
- Configs: `split+orn_noise` (the candidate: split_apl, 6 dB, detect 0.7); `detect1.0` and
  `detect0.4` (same, other detection probability); `unfixed` (original model, reported only).
- Per seed: 40 recognition trials at test noise (P_DROP 0.3, P_CHANGE 0.2, offsets 0-39) and 40 at
  low noise (0.1, 0.05, offsets 50-89), 10 candidates, top-1. Scorers match, jaccard and glom_cos
  on the same trials.

## Tests

All: per-seed paired difference, percentile bootstrap over the 40 seeds, 5000 resamples,
`numpy.random.default_rng(0)` fresh per comparison, 95% CI, as the runner prints.

PRIMARY (config `split+orn_noise`, pooled top-1 over all 80 trials per seed). PASS only if BOTH:
- P1: connectome - rewired, CI entirely > 0.
- P2: connectome - random, CI entirely > 0.

SECONDARY (cannot rescue a primary fail; each reported as pass / fail on its own):
- S1: P1 and P2 in each regime separately (test noise; low noise).
- S2 (dose-response): pooled trend, (connectome - rewired at detect0.4) minus (connectome - rewired
  at detect1.0), CI entirely > 0.
- S3 (which level of wiring matters): connectome - glom_shuffle, pooled, candidate config.
  Prediction from DEV: real does NOT beat it (difference <= 0). Also glom_shuffle - rewired,
  prediction > 0.

REPORTED, not tested: the `unfixed` config for all variants; match, jaccard and glom_cos accuracy
and connectome - glom_cos; the selftest block; absolute accuracies of every variant in every
config.

## What each outcome lets us say

- Primary PASS: "With two model changes applied to every variant (listed), and each sensor cell
  hearing its own noisy, lossy copy of an advert, the real fly wiring recognises a learned phone
  more often than role-shuffled and random wiring (simulation, confirmed on untouched seeds)."
  It must be followed by: what S3 showed (if real does not beat glom_shuffle: "the advantage is
  explained by keeping receptor channels together; the specific connections beyond that did not
  help"), the plain-matcher numbers, and that real is not better than the original model's best
  variant in absolute terms.
- Primary PASS and S2 PASS: add "the advantage grows as sensors get noisier, as the convergence
  mechanism predicts."
- Primary FAIL: no recognition claim for the real wiring. Report it as a failed confirm.
- Nothing here supports: a good phone recogniser, better steering, a win over simple matchers, or
  that specific neuron-to-neuron connections matter.

## Afterwards

A second agent recomputes every test from `confirm_lane3_trials.csv`; then completion-refuter.
Whether any of it goes in the video or the form is Brian's decision.
