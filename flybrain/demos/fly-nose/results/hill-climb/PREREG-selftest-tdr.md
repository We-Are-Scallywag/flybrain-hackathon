# PREREG: real wiring vs shuffled and random on the selftest target/decoy ratio (CONFIRM)

Committed before any CONFIRM run. Runs only after the orchestrator says go. ONE run.

## Hypothesis (from DEV: lane 1 33af0b6, 30 seeds; lane 2 8f1f632, 10 seeds)
The real connectome gives a higher target/decoy approach ratio than both shuffled ("rewired") and
random wiring. DEV lane 1: tdr real 4.86 / shuffled 2.43 / random 4.06, real - shuffled +2.43
(+2.23, +2.64), real - random +0.80 (+0.61, +1.01); tdr_hi 4.23 / 2.43 / 3.08.

## Exactly what runs
- Code: `fly_nose.selftest.evaluate(variant, seed)` unchanged at the commit of this file, called
  by `results/hill-climb/confirm_tdr.py` (committed with this file).
- Variants: connectome, rewired, random. Same code, calibration routine and inputs.
- Seeds: 63000-63029 (30 CONFIRM control seeds). Note: `evaluate` uses the same seed for the
  control wiring (`make_control`), the trial stream (`default_rng(seed)`: 10 targets, 40 decoys,
  20 same-manufacturer decoys per target) and calibration (`default_rng(10000 + seed)` =
  73000-73029). All inside the CONFIRM pool, never used before.

## Metrics
- Primary: `tdr` = target approach at -60 dBm / mean approach of 40 random decoys at -60 dBm,
  averaged over 10 targets (per seed).
- Secondary: `tdr_hi` = target at -70 dBm / decoys at -50 dBm (decoys 20 dB louder).
- Reported, not tested: `dec` (mean decoy approach), `tgt`, `conf_hi`, `tdr_mfr`, `inv`, `sparse`.

## Pass rule
Per seed, paired differences d1 = tdr(connectome) - tdr(rewired), d2 = tdr(connectome) - tdr(random).
Bootstrap over the 30 seeds, 5000 resamples, `numpy.random.default_rng(0)`, percentile 95% CI.
PASS only if the CI of d1 AND the CI of d2 are both entirely > 0. Same rule reported for
`tdr_hi` (secondary; it cannot rescue a primary fail).

## Disclosed contradiction (must be reported next to any pass)
A higher ratio does not mean better picking. In DEV recognition (lane 1, 12 loudness x noise
cells) shuffled wiring picks the target as often or more often than real wiring in every cell
(11 with CI clear of 0), and the pre-registered recognition test (a675fbe) found real 27.0% vs
shuffled 36.7%. The ratio rises mainly because real wiring scores all non-targets lower
(DEV decoy approach 0.22 vs 0.42 shuffled). A pass supports only: "the real wiring gives
non-target adverts lower match scores than shuffled or random wiring". It does not support
"the real wiring recognises phones better".

## Afterwards
A second agent recomputes the CIs from `confirm_tdr_seeds.csv`, then completion-refuter.
