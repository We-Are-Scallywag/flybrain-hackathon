# Lane 1 audit of the g2 replication (DEV only)

Dec 5 2026, about 3:40 to 4:50 PM PT. Audits branch `hill-climb-g2rep` fa13f23
(`docs/research/hill-climb/g2rep.md`). Nothing here touches a CONFIRM seed and nothing here is a
claim beyond DEV. Branch: `hill-climb-g2rep-main` (fa13f23 cherry-picked onto main, `model.py`
resolved by hand so `FlyNose(pack, seed, lane3=..., g2=...)` keeps both flag sets; then
`origin/main` merged in).

Files, all in `flybrain/demos/fly-nose/results/hill-climb/g2audit/`: `digest.py` (output hash),
`g2audit.py` (the one run), `analyse.py` (tables, no model runs), `g2audit_trials.csv` (57,600
trial rows), `g2audit_diag.jsonl` (720 rows: calibration and test-time state), `tables.md`
(analysis output, full). `g2audit_epyc.log` is the run's log (empty: no warnings, no errors).

## Status: what is finished and what is not

Finished: parts 1 to 4 below, on control seeds 61080-61099 (20 seeds, fresh for g2: the
replication used 61030-61059). Run once on epyc01-dev, 28 workers; a first run on the Mac was
paused by the orchestrator for the video encode and then killed, no output kept from it.

Not done:
- The LN fix configs (`ln_orn`, `ln_sign`) were only hash-checked, not audited.
- The fairness variants of (a) (`role`, `orig`, `nts`) were not rerun; `nts` cannot take
  glom_shuffle as written (it rebuilds the control by name).
- Recalibration (below) was not run for the hybrids.
- No refuter pass on this audit yet.

Cross-box note: the same `digest.py` command gives different hashes on epyc01-dev (x86, numpy
2.5.4, scipy 1.18.1) and on the Mac (arm, numpy 2.4.6, scipy 1.17.1), so runs are not
bit-comparable across the two. Recognition rates for the original model agree to three decimals
with the Mac runs of the same seeds (real 0.310 / 0.610, shuffled 0.370 / 0.746, glom_shuffle
0.355 / 0.685). All numbers below are from epyc01-dev.

## 1. Leaks, variant-specific paths, default bit-identical

- Hash check (sha256 over gains, thresholds, pn_ref, every approach score and KC pattern of the
  80 recognition trials, seed 61085, on the Mac): the merged branch equals main for the default
  model and for the lane 3 candidate on connectome / rewired / random / glom_shuffle; it equals
  fa13f23 for `a`, `abcd` and `abcd` + `ln_orn` + `ln_sign="known"` on connectome / rewired /
  random. See "Re-check after merging main" at the end.
- Code read of the g2 diff: one calibration routine and one stepping loop for every wiring; no
  branch on the wiring's name in `a` or `abcd`. Two paths do look at the wiring, both only in the
  fairness variants: `frac_in="nts"` branches on `pack.variant` and `frac_in="orig"` reads the
  real connectome's row sums. Trials, adverts and tie-break seeds are the same for every wiring
  and there is no noise draw in these configs, so there is nothing to keep in step.
- Not a leak, but worth knowing: with (a) the KC->MBON weights are row-normalised too, so the
  readout weight per KC (`kc_weight`) changes with the flag.

## 2. Is the shuffled control's collapse under "all four" a calibration failure? No.

The gate question: is the shuffled (role-shuffled, "rewired") network fairly calibrated under
the g2 changes? **Yes, by every measure taken here.** Its collapse is real, not a calibration
artefact. Evidence, means over 20 seeds, measured at test time on the 800 candidate adverts per
seed (not on the calibration odors):

| abcd | real | shuffled | random | glom_shuffle |
|---|---|---|---|---|
| KC active fraction at calibration (target 0.10) | 0.100 | 0.100 | 0.100 | 0.100 |
| KC active fraction at test | 0.108 | 0.110 | 0.115 | 0.111 |
| adverts with no active KC | 0 | 0 | 0 | 0 |
| total PN rate / pn_ref at test | 1.01 | 1.02 | 1.26 | 1.01 |
| adverts with the normalisation scale at its cap | 0 | 0 | 0 | 0 |
| PNs at the rate ceiling | 0 | 0 | 0 | 0 |
| gains PN / LN / KC / APL / MBON | 24.9 / 0.51 / 0.39 / 64 / 8.4 | 33.1 / 0.61 / 0.41 / 36 / 12.7 | 16 / 9.7 / 10.2 / 5.8e7 / 3.8 | 30 / 0.64 / 0.45 / 39 / 13.1 |
| cosine between the 10 candidates of a trial, PN rates | 0.910 | 0.985 | 0.700 | 0.962 |
| cosine between the 10 candidates of a trial, KC code | 0.340 | 0.847 | 0.498 | 0.515 |

- Sparsity, PN level and normalisation are on target at test time for shuffled, the same as for
  real. Its gains are the same order as real's.
- Direct test: set pn_ref and the KC threshold again on test-like adverts (100 candidate adverts
  from trial offsets 90-99, which no test uses; same routine for every wiring), then rerun
  recognition. Nothing moves under abcd: shuffled 0.338 -> 0.335 pooled, real 0.573 -> 0.573,
  real - shuffled +23.5 -> +23.7.
- What does go wrong in shuffled: the candidates of a trial look almost the same at the PN layer
  (cosine 0.985) and, with the graded readout (d), in the KC code (0.847, against 0.34 for real).
  That is the wiring (no glomerular convergence, so every PN sees a mix of everything), which one
  gain per role and one threshold cannot undo. It matches the helper's own "decoy approach 0.86".

Two limits on that "yes":
- The random control is NOT sensibly calibrated, in any config including the original model: its
  APL gain is 5.8e7 under abcd (2.2e8 in the original, 1.2e11 under a) because the APL gets almost
  no input there, and its test-time KC fraction is off target without recalibration in `none` and
  `a` (0.16). Treat real - random as weaker evidence than real - shuffled.
- "Fair" here means the same procedure hitting the same targets on the test stimuli. It does not
  mean the model could not be changed so that shuffled copes (for example by subtracting the
  common PN signal). That would be a model change, not a calibration.

Side finding, original model: there it is REAL that is off at test time (total PN rate is 0.57
of pn_ref for real, 1.15 for shuffled). After the same recalibration real goes 0.460 -> 0.511
pooled, shuffled stays 0.556, and real - glom_shuffle goes from -6.0 (-7.9,-4.1) to -0.4
(-1.9,+1.0). So part of the original model's "real loses" is its calibration not carrying over
to the test adverts. Not tested under the lane 3 config. A lead, not a result.

## 3. Does real beat glom_shuffle under the g2 changes? No (tie under all four, loss under a)

Top-1, per seed means, paired per seed, bootstrap 95% (5000, `default_rng(0)`), pp.

| config | scope | real | shuffled | random | glom_shuffle | real-shuf | real-rand | real-glom | glom-shuf |
|---|---|---|---|---|---|---|---|---|---|
| none | pooled | 0.460 | 0.558 | 0.188 | 0.520 | -9.8 (-12.0,-7.6) | +27.3 (+24.1,+30.5) | -6.0 (-7.9,-4.1) | -3.8 (-6.1,-1.4) |
| a | rec_hi | 0.329 | 0.277 | 0.145 | 0.414 | +5.1 (+2.1,+8.0) | +18.4 (+14.6,+22.2) | -8.5 (-10.4,-6.5) | +13.6 (+10.5,+16.9) |
| a | rec_lo | 0.725 | 0.640 | 0.321 | 0.828 | +8.5 (+4.6,+12.3) | +40.4 (+36.4,+44.2) | -10.2 (-12.0,-8.5) | +18.8 (+14.8,+22.5) |
| a | pooled | 0.527 | 0.459 | 0.233 | 0.621 | +6.8 (+4.4,+9.3) | +29.4 (+26.7,+32.2) | -9.4 (-10.8,-7.9) | +16.2 (+13.6,+18.8) |
| abcd | rec_hi | 0.367 | 0.291 | 0.222 | 0.412 | +7.6 (+3.1,+12.3) | +14.5 (+10.1,+19.2) | -4.5 (-7.4,-1.5) | +12.1 (+8.4,+16.0) |
| abcd | rec_lo | 0.779 | 0.385 | 0.434 | 0.740 | +39.4 (+33.8,+44.7) | +34.5 (+29.0,+39.4) | +3.9 (+0.4,+7.6) | +35.5 (+30.1,+40.5) |
| abcd | pooled | 0.573 | 0.338 | 0.328 | 0.576 | +23.5 (+19.9,+26.9) | +24.5 (+20.7,+28.3) | -0.3 (-2.8,+2.2) | +23.8 (+20.1,+27.6) |

- g2's result replicates again on these 20 seeds (abcd: real 36.7 / 77.9, shuffled 29.1 / 38.5).
- A network that keeps only "which glomerulus feeds which PN" and role-shuffles everything else
  does as well as the real wiring under all four (pooled -0.3, CI spans 0), and better under (a)
  alone (+9.4 for glom_shuffle). Under all four real is ahead in the low-noise regime (+3.9,
  CI just clear of 0) and behind in the high-noise one (-4.5).
- So this is the same convergence story as lane 3: the win over the role shuffle is ORN->PN
  glomerular convergence. A confirm of "real beats shuffled" under the g2 model would be expected
  to pass and would not show that the rest of the fly's wiring helps.

## 4. Hybrids (pooled top-1, pp)

Same construction as `lane1-audit/hybrids.py`. `shuf_<g>` = real with group g role-shuffled;
`real_<g>` = glom_shuffle with group g put back to real; `shuf_rest` = real ORN->PN, rest shuffled.

| config | variant | pooled | minus real | minus glom_shuffle |
|---|---|---|---|---|
| a | shuf_rest | 0.624 | +9.8 (+8.4,+11.0) | +0.4 (+0.0,+0.8) |
| a | shuf_ln | 0.560 | +3.3 (+1.5,+5.1) | -6.1 (-8.2,-3.8) |
| a | shuf_pn_kc | 0.552 | +2.5 (+0.8,+4.2) | -6.9 (-8.9,-4.9) |
| a | shuf_other | 0.591 | +6.4 (+5.2,+7.7) | -2.9 (-4.8,-1.1) |
| a | real_ln | 0.614 | +8.7 (+7.6,+9.9) | -0.7 (-1.9,+0.6) |
| a | real_pn_kc | 0.623 | +9.6 (+8.3,+11.0) | +0.3 (-1.3,+1.8) |
| abcd | shuf_rest | 0.577 | +0.4 (-2.1,+2.8) | +0.1 (-0.2,+0.3) |
| abcd | shuf_ln | 0.566 | -0.7 (-2.2,+0.9) | -1.0 (-3.3,+1.3) |
| abcd | shuf_pn_kc | 0.605 | +3.2 (+1.5,+5.0) | +2.9 (+0.1,+5.7) |
| abcd | shuf_other | 0.534 | -3.9 (-6.1,-1.7) | -4.2 (-6.9,-1.5) |
| abcd | real_ln | 0.566 | -0.7 (-2.9,+1.4) | -1.0 (-3.7,+1.7) |
| abcd | real_pn_kc | 0.568 | -0.6 (-2.5,+1.6) | -0.9 (-2.9,+1.4) |

- Under (a) alone every shuffled block helps (LN +3.3, PN->KC +2.5, other +6.4): the real wiring
  outside ORN->PN costs points, as in lane 3.
- Under all four the LN blocks no longer matter (-0.7), shuffling PN->KC still helps (+3.2), and
  the "other" blocks are the one place real wiring helps (-3.9 when shuffled). Net: a tie.
- In both configs the within-glomerulus ORN->PN swap does nothing (shuf_rest = glom_shuffle).

## Verdict

1. No leak and no wiring-specific path in `a` / `abcd`; default and lane 3 outputs unchanged.
2. Gate: the shuffled network IS fairly calibrated under the g2 changes (targets met at test
   time; recalibrating on test-like adverts changes nothing). Its collapse is a wiring effect.
   The random control is not well calibrated (APL gain), in every config.
3. Real does not beat the glomerulus-preserving shuffle under the g2 changes (tie under all four,
   loss under (a)). The g2 win is the convergence story again.
4. DEV only, 20 seeds that lane 1 has used before for other audits; one run; no refuter yet.

## Re-check after merging main (9878647), on the Mac, seed 61085

Same `digest.py` hash, merged branch against a clean export of `origin/main` and of fa13f23:
default model and lane 3 candidate equal main on connectome / rewired / random / glom_shuffle
(8 of 8); `a` and `abcd` equal fa13f23 on connectome / rewired / random (6 of 6). The merge
touched no file in `fly_nose/` other than adding main's `hybrids.py` and `tasks_olf.py`.
