# Pre-registration: target/decoy approach ratio, real vs shuffled vs random wiring

> SUPERSEDED (2:38 PM PT): the binding pre-registration is d8's `flybrain/demos/fly-nose/results/hill-climb/PREREG-selftest-tdr.md` (2d00af9), committed at the same time with its runner `confirm_tdr.py`. Its bootstrap settings (5000 resamples, rng 0) govern. This draft is kept only as a record and must not be used to judge the run.

Written and committed BEFORE any CONFIRM run (Dec 5 2026, ~2:35 PM PT). Seeds: docs/research/hill-climb/SEEDS.md.
Status: DRAFT, not yet authorised to run. It runs only after Brian's go (relayed by comms) AND lane 1's
30-seed DEV result agrees with lane 2 (branch hill-climb-lane2, 8f1f632).

## Disclosed up front
On DEV, recognition accuracy goes the OTHER way: shuffled wiring picks the right phone more often than
real wiring (+10.2 pts, lane 2; also the pre-registered recognition test a675fbe: real 27.0% vs shuffled
36.7%). Lane 4 (578ab11) found real wiring ranks targets above similar decoys WORSE than both controls.
So a pass here supports only this narrow claim: the real wiring keeps the learned phone's average
response further above decoys' average response. It is NOT a recognition or navigation advantage.
Recognition top-1 on the same CONFIRM networks is reported beside it, whatever it shows.

## Task and metric (unchanged code: fly_nose.selftest.evaluate, commit at run time recorded)
For each variant in (connectome, rewired, random) and each CONFIRM control seed s in 63000-63029 (30 seeds):
`r = evaluate(variant, s)`.
- PRIMARY `tdr`: mean over 10 learned targets of approach(target at -60 dBm) / mean approach(40 decoys at -60 dBm).
- SECONDARY `tdr_hi`: same with the target at -70 dBm and decoys at -50 dBm (decoys 20 dB louder).
Note: evaluate() seeds its own trial stream with the control seed, so CONFIRM seeds give fresh devices.
Any seed where a ratio is infinite (zero decoy approach) is listed and excluded from that metric's CI,
and the count is reported.

## Test and pass rule
Paired per-seed differences d1 = real - rewired, d2 = real - random. 95% percentile bootstrap CI over
seeds, 10,000 resamples, numpy default_rng(63063).
PASS (primary) = lower CI bound of d1 > 0 AND lower CI bound of d2 > 0 on `tdr`.
`tdr_hi` is reported with the same rule; it is claimed only if it also passes.
Run ONCE. No re-runs, no seed changes, no metric changes after the run.

## Shown beside it (not part of the pass rule)
Recognition top-1 (fly_nose.recognition, K=10, the a675fbe noise regime) for the same 30 CONFIRM
control seeds, 30 trials each, trial seeds 630000 + 100*(s-63000) + i.

## After the run
1. Raw per-seed rows to results/hill-climb/confirm-tdr/raw.csv, committed.
2. A second agent recomputes d1, d2 and the CIs from raw.csv independently.
3. completion-refuter on the claim.
