# Hill-climb: replication of outside agent g2's model changes (DEV only)

Run Dec 5 2026, about 2:50 to 3:35 PM PT, on epyc01-dev. Nothing here touches the CONFIRM pool
and nothing here is a claim beyond DEV.

Files, all in `flybrain/demos/fly-nose/results/hill-climb/g2rep/`:
`run_g2rep.py` (runner), `fair_a.py` (matrix statistics), `diag_sim.py` (how alike odors look
per layer), `analyse_g2rep.py` (every table below), `rows.jsonl` (one row per config x seed x
wiring, with the per-trial hits in `bits_hi` / `bits_lo`), `fair_a.jsonl`, `diag_sim.jsonl`,
`tables.md` (the analysis output, copied into the appendix).

## What was claimed

g2 edited `model.py` for all three wirings and reported, on DEV network seeds 61000-61002
(trial seeds 611000+), recognition top-1 of real 42.7% / shuffled 28.7% / random 27.3%. It
tried about ten variants on seed 61000 and its number includes that seed. Its four changes:

- (a) every neuron's incoming weights are divided by their sum, `W[i, :] /= sum|W[i, :]|`
- (b) divisive normalisation scales PN->KC input only, not APL->KC; cap raised from 20 to 1e4
- (c) calibration order: PN and LN gains set jointly 3 times; MBON gain and `pn_ref` refreshed
  before the final KC threshold
- (d) readout: `r[KC] > 0` replaced by `max(pre[KC] - theta, 0)`, in the threshold search, the
  stored pattern and the weighted cosine

## What was run

- Model: the four changes are flags, `FlyNose(pack, seed, g2={"frac_in", "split_norm",
  "calib_order", "readout", "ln_orn"})`. Same code path, calibration routine and inputs for every
  wiring. Nothing was tuned on these seeds; g2's diff was run as it stands.
- Bit-identical checks (sha256 over gains, thresholds, every approach score and KC pattern of
  the 80 recognition trials, seed 61030, all three wirings): `g2=None` equals `origin/main`'s
  `model.py`; all four flags on equals g2's uncommitted `model.py`. Both pass.
- Seeds: 30 fresh DEV network seeds 61030-61059 (calibration rng 71030-71059). Trial seeds
  `610000 + (seed - 61000) * 100 + i`: i = 0-39 with the recognition test's noise (30% of fields
  dropped, 20% changed), called `rec_hi`; i = 50-89 with lower noise (10%, 5%), called `rec_lo`.
  40 trials each, 10 candidates, chance 10%. The self-test devices come from
  `default_rng(610000 + (seed - 61000) * 100)`, as in `lane3/run_lane3.py`.
- Statistics: paired per-seed differences real - shuffled and real - random, percentile bootstrap
  95% CI over the 30 seeds, 5000 resamples, `default_rng(0)` for every interval. "win" = the CI is
  above zero against that control, "loss" = below, "tie" = spans zero. A claim needs a win
  against BOTH controls.
- 23 configs x 30 seeds x 3 wirings = 2070 rows, plus the token matchers. No run failed.

Token matchers on the same trials, for scale: field match 51.7% / 91.7%, Jaccard 55.8% / 95.0%
(`rec_hi` / `rec_lo`). No nose config, with any wiring, reaches them.

## H1. g2's final model makes real wiring beat both controls on recognition

| config | regime | real | shuffled | random | real - shuffled (95% CI) | real - random (95% CI) |
|---|---|---|---|---|---|---|
| none (original) | rec_hi | 27.6% | 37.2% | 16.1% | -9.6 pp (-12.1 to -7.0) loss | +11.5 pp (+8.9 to +14.0) win |
| none (original) | rec_lo | 59.2% | 76.8% | 27.9% | -17.6 pp (-19.0 to -16.0) loss | +31.2 pp (+28.0 to +34.5) win |
| all four (g2 final) | rec_hi | 40.0% | 31.7% | 24.8% | +8.3 pp (+4.2 to +12.5) win | +15.2 pp (+12.8 to +17.9) win |
| all four (g2 final) | rec_lo | 79.0% | 36.7% | 46.9% | +42.3 pp (+39.0 to +45.5) win | +32.1 pp (+28.4 to +35.6) win |

Verdict: **WIN on DEV, both regimes, both controls.** The claim replicates on seeds g2 never
saw (g2: 42.7 / 28.7 / 27.3; here 40.0 / 31.7 / 24.8). The original model's result also
replicates (real loses to shuffled).

Where the gap comes from (change against the original model, same wiring, paired by seed):

| config | regime | real | shuffled | random |
|---|---|---|---|---|
| all four | rec_hi | +12.4 pp (+9.7 to +15.2) | -5.5 pp (-9.4 to -1.6) | +8.7 pp (+5.7 to +11.6) |
| all four | rec_lo | +19.8 pp (+17.6 to +22.2) | -40.1 pp (-43.9 to -36.1) | +19.0 pp (+15.9 to +22.2) |

Real improves and shuffled gets worse. In the low-noise regime two thirds of the 42 pp gap is
the shuffled control falling from 76.8% to 36.7%.

Losses for g2's final model, same seeds: loudness invariance `inv` real 0.54 against shuffled
0.82 (loss, -0.28, CI -0.32 to -0.24) and random 0.62 (loss, -0.08, CI -0.14 to -0.03).
Target/decoy ratio: win against both (5.56 vs 1.17 and 2.41).

## H2. Change (a) is the one that flips the result

| config | regime | real | shuffled | random | real - shuffled (95% CI) | real - random (95% CI) |
|---|---|---|---|---|---|---|
| a only | rec_hi | 33.2% | 27.0% | 15.8% | +6.2 pp (+4.1 to +8.2) win | +17.3 pp (+14.8 to +19.9) win |
| a only | rec_lo | 72.0% | 63.7% | 29.4% | +8.2 pp (+5.3 to +11.1) win | +42.6 pp (+39.0 to +46.1) win |
| b only | rec_hi | 33.7% | 37.5% | 20.7% | -3.8 pp (-6.5 to -1.2) loss | +13.0 pp (+10.4 to +15.4) win |
| b only | rec_lo | 66.6% | 77.1% | 35.7% | -10.5 pp (-13.2 to -7.6) loss | +30.8 pp (+25.9 to +35.8) win |
| c only | rec_hi | 32.7% | 36.8% | 16.2% | -4.1 pp (-6.6 to -1.6) loss | +16.4 pp (+14.0 to +18.7) win |
| c only | rec_lo | 67.0% | 76.2% | 28.4% | -9.2 pp (-11.7 to -6.7) loss | +38.6 pp (+35.2 to +41.7) win |
| d only | rec_hi | 21.6% | 16.3% | 28.2% | +5.3 pp (+2.7 to +7.7) win | -6.7 pp (-8.7 to -4.4) loss |
| d only | rec_lo | 36.6% | 12.8% | 40.1% | +23.8 pp (+20.5 to +27.0) win | -3.5 pp (-7.2 to -0.1) loss |
| all but a | rec_hi | 33.6% | 35.1% | 31.7% | -1.5 pp (-4.6 to +1.5) tie | +1.9 pp (-0.4 to +4.0) tie |
| all but a | rec_lo | 70.1% | 72.7% | 68.4% | -2.6 pp (-5.7 to +0.7) tie | +1.7 pp (-1.6 to +4.8) tie |

Verdicts on DEV:
- **a only: WIN** against both, both regimes. Real +5.6 / +12.8 pp, shuffled -10.2 / -13.0 pp
  against the original model: the larger part of the gap is the shuffled control getting worse.
- **b only: LOSS** to shuffled. It fixes loudness invariance (real 0.26 -> 0.99) and lifts real
  by 6 to 7 pp without touching shuffled.
- **c only: LOSS** to shuffled. Same pattern as b (invariance 0.92, real +5 to +8 pp).
- **d only: LOSS** (beats shuffled, loses to random, and every wiring but random drops; real
  falls to 21.6% / 36.6%). With d alone the calibration misses the sparsity target, see below.
- **all but a: TIE** with both controls. Without (a) the three wirings are level.

So yes: (a) is the change that turns a loss or tie into a win.

## H3. Is (a) a principled fix, or a way to break the controls?

Fairness variants of (a), same seeds. `role`: one divisor per post-synaptic role (that role's
mean row sum) instead of one per neuron; it carries no per-neuron information. `orig`: every
row divided by the REAL connectome's row sum for that neuron, so the controls are not
re-normalised after shuffling. `nts`: the real matrix is normalised per neuron first and then
shuffled, each edge taking its normalised weight with it (same control wiring as usual).
For the real wiring `orig` and `nts` are the same matrix as (a).

| config | regime | real | shuffled | random | real - shuffled (95% CI) | real - random (95% CI) |
|---|---|---|---|---|---|---|
| a, orig | rec_hi | 33.2% | 27.5% | 21.9% | +5.7 pp (+3.2 to +8.4) win | +11.2 pp (+8.7 to +13.8) win |
| a, orig | rec_lo | 72.0% | 59.7% | 36.2% | +12.3 pp (+8.9 to +15.6) win | +35.8 pp (+30.5 to +41.1) win |
| a, nts | rec_hi | 33.2% | 18.9% | 16.9% | +14.2 pp (+12.4 to +16.2) win | +16.2 pp (+13.5 to +19.0) win |
| a, nts | rec_lo | 72.0% | 45.3% | 30.4% | +26.7 pp (+23.4 to +30.0) win | +41.6 pp (+38.2 to +45.0) win |
| a, role | rec_hi | 40.2% | 28.9% | 16.3% | +11.2 pp (+9.4 to +13.3) win | +23.8 pp (+21.6 to +26.2) win |
| a, role | rec_lo | 81.3% | 56.3% | 29.0% | +25.0 pp (+21.8 to +28.2) win | +52.3 pp (+48.3 to +56.5) win |
| all four, orig | rec_hi | 40.0% | 24.9% | 24.9% | +15.1 pp (+11.7 to +18.4) win | +15.1 pp (+11.7 to +18.5) win |
| all four, orig | rec_lo | 79.0% | 33.0% | 39.5% | +46.0 pp (+42.6 to +49.6) win | +39.5 pp (+35.3 to +43.7) win |
| all four, nts | rec_hi | 40.0% | 26.0% | 21.9% | +14.0 pp (+10.8 to +17.3) win | +18.1 pp (+14.6 to +21.8) win |
| all four, nts | rec_lo | 79.0% | 30.1% | 42.5% | +48.9 pp (+44.4 to +53.3) win | +36.5 pp (+32.3 to +40.9) win |
| all four, role | rec_hi | 21.6% | 22.7% | 19.2% | -1.1 pp (-3.8 to +1.8) tie | +2.4 pp (-0.3 to +5.1) tie |
| all four, role | rec_lo | 36.2% | 20.2% | 34.9% | +15.9 pp (+12.1 to +19.7) win | +1.2 pp (-3.8 to +6.4) tie |

What (a) does to the matrices (30 control seeds, medians; full table in the appendix):

- Row sums (what (a) divides by) are far more uneven in the real wiring: PN row sums have
  sd/mean 1.71 real, 1.10 shuffled, 0.48 random; max 8165 real, 2740 shuffled, 659 random.
  After (a) every neuron with input has row sum 1 in every wiring.
- The shuffle keeps each ORN's output, so the raw gain of a glomerulus onto all PNs is identical
  in real and shuffled (max/min 205 in both). After (a) it is 36 in real and 212 in shuffled:
  (a) evens out the glomerular channels only where a PN listens to one glomerulus. Real PNs
  take 98% of their ORN input from one glomerulus; shuffled PNs 41% (about 6 glomeruli each).
  That difference is the control's definition, not something (a) adds.
- (a) moves every wiring to a different operating point. Effective ORN->PN gain (calibrated
  gain x mean block input): 0.47 real and 0.47 shuffled in the original model; 3.7 real and
  5.9 shuffled with (a). LN->PN: 1.1 and 1.1 before; 11.7 and 17.5 after.
- With (a), unrelated devices look alike at the PN layer in every wiring (mean pairwise cosine
  of PN rates over 20 unrelated devices: original 0.48 real / 0.87 shuffled / 0.33 random;
  a only 0.86 / 0.98 / 0.46; all four 0.89 / 0.98 / 0.66). The input itself has cosine 0.16.
  At the KC layer with all four: 0.25 real, 0.86 shuffled, 0.45 random. The shuffled network's
  KC code has collapsed: its mean decoy approach is 0.86 (0.42 in the original model).

KC sparsity (target 10%; full table in the appendix):

- original, a, b, c: every wiring reaches 10% by the criterion the calibration uses (`r > 0`;
  mean over seeds 10.0% each, except random under b at 10.5%). By `pre > theta` at the last
  step the same networks have 0.0-1.3% of KCs above threshold (except random under b, 9.7%).
- d only: missed. real 13.3% [9.4, 15.6], shuffled 4.3% [0.5, 15.5], random 9.7% [7.1, 11.6]
  (mean [min, max] over seeds); median threshold 0 for real and shuffled.
- all but a: real and random 10.0%; shuffled 9.8% with a low seed at 4.9%.
- all four: 10.00% for every wiring and seed by its own criterion (`pre > theta`). By `r > 0` on
  self-test decoys the same networks have 46% (real), 78% (shuffled), 19% (random) of KCs active.

Plain verdict on (a):

1. It is not a trick of how the controls are handled. Dividing the controls by the real row
   sums, or normalising first and shuffling after, leaves the win in place and makes it larger.
2. It is a standard normalisation (input fraction), applied by the same code to every wiring.
3. But the evidence does not support calling it a fix that reveals a wiring advantage:
   - Most of the gap is the shuffled control getting worse (a only: real +5.6 pp, shuffled
     -10.2 pp; all four, low noise: real +19.8 pp, shuffled -40.1 pp). Under (a) the shuffled
     network stops telling devices apart at all.
   - A constant rescale per role does as much as (a) on its own (real 40.2% / 81.3%, shuffled
     down 8 and 20 pp), and added to b, c, d it collapses the REAL network too (decoy approach
     0.96, recognition 21.6% / 36.2%). A constant per role should change nothing if the
     calibration were free of scale. So results move with the absolute weight scale, which
     decides where the calibration lands against the rate ceiling (`RATE_MAX`). I did not
     isolate that mechanism further; it is an inference from the gains table.
   - (a) barely evens out the glomerular channels it is said to fix (sd/mean of glomerulus
     gain 0.83 -> 0.72 in real).
4. A check that drops the same-calibration rule on purpose (post hoc, paired on the same
   trials): real under g2's final model against shuffled under the ORIGINAL model, where
   shuffled does best: 40.0% vs 37.2%, +2.8 pp (CI +0.6 to +5.1) in `rec_hi`; 79.0% vs 76.8%,
   +2.3 pp (CI -0.3 to +4.7) in `rec_lo`, a tie. Each wiring at its best is 2 to 3 pp apart,
   not 8 to 42.

Summary: (a) looks like a change of operating regime that the shuffled control survives
badly, more than a principled fix. The DEV win is real under the rule "same code for all
wirings", and it is fragile: it depends on a control that has stopped working.

## H4. LN transmitter signs and LN->ORN inhibition (second outside agent)

Both statements about the code are true.

- Signs: `build.py` takes the sign from the predicted transmitter (`top_nt`): GABA and glutamate
  -1, everything else +1. Of the 213 right-hemisphere antennal-lobe LNs in the pack, 73 are
  glutamate and 71 GABA (-1); 45 acetylcholine, 20 serotonin and 4 dopamine are +1. Those 69
  excitatory-signed LNs carry 145,253 of the 250,246 LN output synapses in the pack (58%), and
  52,198 of 95,955 LN->PN synapses.
- Whether they should be inhibitory: the annotation file supports that for 2 neurons only. Its
  `known_nt` column (immunostaining) says GABA for il3LN6 (predicted ACh) and glutamate for
  v2LN36 (predicted serotonin). For 13 of the 24 serotonin/dopamine LNs (lLN1_bc, lLN2T types)
  `known_nt` says acetylcholine (Shang et al. 2007), which is +1; the other 11 have no entry.
  The predictions for these cells have low confidence (0.25-0.48). The claim that lLN1/lLN2
  types are GABAergic is from the literature and I could not check it against data in the repo.
- LN->ORN: `model.py` sets `pre[ORN] = drive` on every step, so nothing the network sends to
  ORNs has any effect: 19,687 LN->ORN synapses (2,104 pairs, 16,573 from inhibitory-signed LNs),
  plus 203 PN->ORN and 232 ORN->ORN.

Flag `ln_fix` = sign rule "known" + `ln_orn`:
- Sign rule "known" (`load_variant(..., ln_sign="known")`): the two LNs whose `known_nt` is
  inhibitory get -1; nothing else changes. Applied to the pack before the control is built.
- `ln_orn`: ORN pre-activation = drive + gain x network input, rate clipped at 0. One new gain,
  set by the common calibration so that the mean size of the network input on a driven ORN is
  0.2 of the mean drive (the same fraction `APL_FEEDBACK` uses; fixed before the run, not tuned).
  The net input came out inhibitory in real and shuffled (-0.15 and -0.19 of the drive).

| config | regime | real | shuffled | random | real - shuffled (95% CI) | real - random (95% CI) |
|---|---|---|---|---|---|---|
| original + ln_fix | rec_hi | 32.3% | 36.9% | 15.4% | -4.6 pp (-6.9 to -2.4) loss | +16.9 pp (+14.6 to +19.3) win |
| original + ln_fix | rec_lo | 67.3% | 76.4% | 27.1% | -9.2 pp (-11.7 to -6.5) loss | +40.2 pp (+36.6 to +43.8) win |
| g2 final + ln_fix | rec_hi | 36.2% | 28.7% | 24.0% | +7.5 pp (+4.0 to +10.7) win | +12.2 pp (+9.5 to +14.8) win |
| g2 final + ln_fix | rec_lo | 66.5% | 32.2% | 44.3% | +34.3 pp (+30.2 to +38.3) win | +22.2 pp (+17.8 to +26.8) win |

Loudness invariance `inv` (real / shuffled / random): original 0.26 / 0.71 / 0.21;
original + ln_fix 0.87 / 0.97 / 0.22 (real still below shuffled, -0.11, CI -0.12 to -0.09);
g2 final 0.54 / 0.82 / 0.62; g2 final + ln_fix 0.38 / 0.83 / 0.67 (loss to both).

Verdicts on DEV:
- **original + ln_fix: LOSS** to shuffled on recognition (win against random). It lifts real by
  4.7 / 8.1 pp and leaves both controls where they were; nearly all of that is the LN->ORN part
  (`none+orn`: real 32.2% / 67.6%); the two sign flips alone add 1 to 2 pp.
- **g2 final + ln_fix: WIN** against both, with the same caveat as H1 (shuffled at 28.7% / 32.2%).
  Real is lower than under g2's final model alone (36.2% vs 40.0%; 66.5% vs 79.0%).

Wider sign rules, run as sensitivity checks only (the data do not support them, see above).
"amine": the two known LNs plus all 24 serotonin/dopamine LNs set to -1. "all": every LN -1.

| config | regime | real | shuffled | random | real - shuffled (95% CI) | real - random (95% CI) |
|---|---|---|---|---|---|---|
| original + amine signs + ln_orn | rec_hi | 41.2% | 35.0% | 15.4% | +6.2 pp (+3.0 to +9.3) win | +25.8 pp (+22.8 to +28.7) win |
| original + amine signs + ln_orn | rec_lo | 78.2% | 69.7% | 25.3% | +8.5 pp (+4.2 to +13.8) win | +52.8 pp (+48.7 to +56.8) win |
| original + all LN -1 + ln_orn | rec_hi | 41.3% | 35.8% | 16.2% | +5.6 pp (+2.6 to +8.5) win | +25.1 pp (+21.8 to +28.4) win |
| original + all LN -1 + ln_orn | rec_lo | 77.6% | 69.1% | 31.2% | +8.5 pp (+4.5 to +13.1) win | +46.4 pp (+42.9 to +50.1) win |
| g2 final + amine signs + ln_orn | rec_hi | 24.4% | 26.2% | 19.6% | -1.8 pp (-4.7 to +1.2) tie | +4.8 pp (+1.7 to +7.9) win |
| g2 final + amine signs + ln_orn | rec_lo | 39.4% | 44.9% | 42.8% | -5.5 pp (-10.0 to -1.0) loss | -3.3 pp (-6.9 to +0.3) tie |
| g2 final + all LN -1 + ln_orn | rec_hi | 25.0% | 26.8% | 19.9% | -1.8 pp (-5.1 to +1.5) tie | +5.1 pp (+2.2 to +7.9) win |
| g2 final + all LN -1 + ln_orn | rec_lo | 42.1% | 46.1% | 36.9% | -4.0 pp (-9.0 to +1.3) tie | +5.2 pp (+1.3 to +9.0) win |

- **original + wider inhibitory LN signs + ln_orn: WIN on DEV** against both controls in both
  regimes, and here the gap comes from real improving (+13.6 / +19.0 pp) while shuffled moves
  -2.2 / -7.1 pp and random does not move. This is the only win in this file where the controls
  stay near their best. It rests on a sign rule the repo's data do not support, it is one of
  23 configs tried on these seeds, and it is DEV only.
- **g2 final + wider signs + ln_orn: TIE / LOSS.** The two routes do not add up; together they
  are worse than either.

## Every result in one line (DEV, recognition, against shuffled / against random)

| config | rec_hi | rec_lo |
|---|---|---|
| none | loss / win | loss / win |
| a | win / win | win / win |
| b | loss / win | loss / win |
| c | loss / win | loss / win |
| d | win / loss | win / loss |
| all but a | tie / tie | tie / tie |
| all four (g2 final) | win / win | win / win |
| a, role | win / win | win / win |
| a, orig | win / win | win / win |
| a, nts | win / win | win / win |
| all four, role | tie / tie | win / tie |
| all four, orig | win / win | win / win |
| all four, nts | win / win | win / win |
| none + ln_fix | loss / win | loss / win |
| all four + ln_fix | win / win | win / win |
| none + ln_orn | loss / win | loss / win |
| none + known signs | loss / win | loss / win |
| none + amine signs | tie / win | loss / win |
| none + amine signs + ln_orn | win / win | win / win |
| none + all LN -1 + ln_orn | win / win | win / win |
| all four + ln_orn | win / win | win / win |
| all four + amine signs + ln_orn | tie / win | loss / tie |
| all four + all LN -1 + ln_orn | tie / win | tie / win |

## Limits

- 40 trials per regime per seed; the CIs are over seeds, not trials.
- 23 configs on the same 30 seeds: forking paths apply to this file as well. Only "none" and
  "all four" were fixed by someone else before the run.
- Whether these 30 seeds are fresh for g2: yes (g2 used 61000-61002). Lane 3 uses the same
  trial-seed formula, so these trial streams are not new to the project.
- g2's own three-seed numbers were not rerun.
- The reason a per-role rescale changes results (calibration against the rate ceiling) is
  inferred from the gains, not isolated by an experiment.
- The literature claim that lLN1/lLN2 LNs are GABAergic was not checked.

# Appendix: full tables (output of `analyse_g2rep.py`)

Config names: `bcd` = all but a, `abcd` = all four; `_role`, `_orig`, `_nts` = fairness variants
of (a); `+ln` = ln_fix; `+orn` = ln_orn only; `+known`, `+amine`, `+all` = LN sign rule.

Seeds: 61030-61059 (30 networks), 40 trials per regime per seed.

### Token matchers on the same trials (reference)

| method | rec_hi | rec_lo |
|---|---|---|
| match | 51.7% | 91.7% |
| jaccard | 55.8% | 95.0% |

### Recognition top-1, every config

win / loss / tie = the paired 95% CI is above / below / spans zero.

| config | regime | real | shuffled | random | real - shuffled (95% CI) | real - random (95% CI) |
|---|---|---|---|---|---|---|
| none | rec_hi | 27.6% | 37.2% | 16.1% | -9.6 pp (-12.1 to -7.0) loss | +11.5 pp (+8.9 to +14.0) win |
| none | rec_lo | 59.2% | 76.8% | 27.9% | -17.6 pp (-19.0 to -16.0) loss | +31.2 pp (+28.0 to +34.5) win |
| a | rec_hi | 33.2% | 27.0% | 15.8% | +6.2 pp (+4.1 to +8.2) win | +17.3 pp (+14.8 to +19.9) win |
| a | rec_lo | 72.0% | 63.7% | 29.4% | +8.2 pp (+5.3 to +11.1) win | +42.6 pp (+39.0 to +46.1) win |
| b | rec_hi | 33.7% | 37.5% | 20.7% | -3.8 pp (-6.5 to -1.2) loss | +13.0 pp (+10.4 to +15.4) win |
| b | rec_lo | 66.6% | 77.1% | 35.7% | -10.5 pp (-13.2 to -7.6) loss | +30.8 pp (+25.9 to +35.8) win |
| c | rec_hi | 32.7% | 36.8% | 16.2% | -4.1 pp (-6.6 to -1.6) loss | +16.4 pp (+14.0 to +18.7) win |
| c | rec_lo | 67.0% | 76.2% | 28.4% | -9.2 pp (-11.7 to -6.7) loss | +38.6 pp (+35.2 to +41.7) win |
| d | rec_hi | 21.6% | 16.3% | 28.2% | +5.3 pp (+2.7 to +7.7) win | -6.7 pp (-8.7 to -4.4) loss |
| d | rec_lo | 36.6% | 12.8% | 40.1% | +23.8 pp (+20.5 to +27.0) win | -3.5 pp (-7.2 to -0.1) loss |
| bcd | rec_hi | 33.6% | 35.1% | 31.7% | -1.5 pp (-4.6 to +1.5) tie | +1.9 pp (-0.4 to +4.0) tie |
| bcd | rec_lo | 70.1% | 72.7% | 68.4% | -2.6 pp (-5.7 to +0.7) tie | +1.7 pp (-1.6 to +4.8) tie |
| abcd | rec_hi | 40.0% | 31.7% | 24.8% | +8.3 pp (+4.2 to +12.5) win | +15.2 pp (+12.8 to +17.9) win |
| abcd | rec_lo | 79.0% | 36.7% | 46.9% | +42.3 pp (+39.0 to +45.5) win | +32.1 pp (+28.4 to +35.6) win |
| a_role | rec_hi | 40.2% | 28.9% | 16.3% | +11.2 pp (+9.4 to +13.3) win | +23.8 pp (+21.6 to +26.2) win |
| a_role | rec_lo | 81.3% | 56.3% | 29.0% | +25.0 pp (+21.8 to +28.2) win | +52.3 pp (+48.3 to +56.5) win |
| a_orig | rec_hi | 33.2% | 27.5% | 21.9% | +5.7 pp (+3.2 to +8.4) win | +11.2 pp (+8.7 to +13.8) win |
| a_orig | rec_lo | 72.0% | 59.7% | 36.2% | +12.3 pp (+8.9 to +15.6) win | +35.8 pp (+30.5 to +41.1) win |
| a_nts | rec_hi | 33.2% | 18.9% | 16.9% | +14.2 pp (+12.4 to +16.2) win | +16.2 pp (+13.5 to +19.0) win |
| a_nts | rec_lo | 72.0% | 45.3% | 30.4% | +26.7 pp (+23.4 to +30.0) win | +41.6 pp (+38.2 to +45.0) win |
| abcd_role | rec_hi | 21.6% | 22.7% | 19.2% | -1.1 pp (-3.8 to +1.8) tie | +2.4 pp (-0.3 to +5.1) tie |
| abcd_role | rec_lo | 36.2% | 20.2% | 34.9% | +15.9 pp (+12.1 to +19.7) win | +1.2 pp (-3.8 to +6.4) tie |
| abcd_orig | rec_hi | 40.0% | 24.9% | 24.9% | +15.1 pp (+11.7 to +18.4) win | +15.1 pp (+11.7 to +18.5) win |
| abcd_orig | rec_lo | 79.0% | 33.0% | 39.5% | +46.0 pp (+42.6 to +49.6) win | +39.5 pp (+35.3 to +43.7) win |
| abcd_nts | rec_hi | 40.0% | 26.0% | 21.9% | +14.0 pp (+10.8 to +17.3) win | +18.1 pp (+14.6 to +21.8) win |
| abcd_nts | rec_lo | 79.0% | 30.1% | 42.5% | +48.9 pp (+44.4 to +53.3) win | +36.5 pp (+32.3 to +40.9) win |
| none+ln | rec_hi | 32.3% | 36.9% | 15.4% | -4.6 pp (-6.9 to -2.4) loss | +16.9 pp (+14.6 to +19.3) win |
| none+ln | rec_lo | 67.3% | 76.4% | 27.1% | -9.2 pp (-11.7 to -6.5) loss | +40.2 pp (+36.6 to +43.8) win |
| abcd+ln | rec_hi | 36.2% | 28.7% | 24.0% | +7.5 pp (+4.0 to +10.7) win | +12.2 pp (+9.5 to +14.8) win |
| abcd+ln | rec_lo | 66.5% | 32.2% | 44.3% | +34.3 pp (+30.2 to +38.3) win | +22.2 pp (+17.8 to +26.8) win |
| none+orn | rec_hi | 32.2% | 37.2% | 16.7% | -4.9 pp (-7.2 to -2.7) loss | +15.5 pp (+12.8 to +18.0) win |
| none+orn | rec_lo | 67.6% | 76.1% | 28.2% | -8.5 pp (-10.9 to -6.0) loss | +39.4 pp (+35.2 to +43.4) win |
| none+known | rec_hi | 28.8% | 37.2% | 15.8% | -8.3 pp (-10.8 to -5.6) loss | +13.1 pp (+10.5 to +15.7) win |
| none+known | rec_lo | 61.4% | 76.9% | 27.7% | -15.5 pp (-17.4 to -13.5) loss | +33.8 pp (+30.2 to +37.2) win |
| none+amine | rec_hi | 34.6% | 36.1% | 16.4% | -1.5 pp (-4.5 to +1.5) tie | +18.2 pp (+15.7 to +20.8) win |
| none+amine | rec_lo | 67.1% | 75.2% | 25.8% | -8.1 pp (-11.0 to -5.2) loss | +41.2 pp (+37.0 to +45.5) win |
| none+amine+orn | rec_hi | 41.2% | 35.0% | 15.4% | +6.2 pp (+3.0 to +9.3) win | +25.8 pp (+22.8 to +28.7) win |
| none+amine+orn | rec_lo | 78.2% | 69.7% | 25.3% | +8.5 pp (+4.2 to +13.8) win | +52.8 pp (+48.7 to +56.8) win |
| none+all+orn | rec_hi | 41.3% | 35.8% | 16.2% | +5.6 pp (+2.6 to +8.5) win | +25.1 pp (+21.8 to +28.4) win |
| none+all+orn | rec_lo | 77.6% | 69.1% | 31.2% | +8.5 pp (+4.5 to +13.1) win | +46.4 pp (+42.9 to +50.1) win |
| abcd+orn | rec_hi | 37.8% | 28.2% | 25.4% | +9.5 pp (+6.2 to +12.8) win | +12.3 pp (+10.0 to +14.7) win |
| abcd+orn | rec_lo | 75.0% | 31.2% | 41.9% | +43.8 pp (+40.5 to +47.1) win | +33.1 pp (+31.0 to +35.2) win |
| abcd+amine+orn | rec_hi | 24.4% | 26.2% | 19.6% | -1.8 pp (-4.7 to +1.2) tie | +4.8 pp (+1.7 to +7.9) win |
| abcd+amine+orn | rec_lo | 39.4% | 44.9% | 42.8% | -5.5 pp (-10.0 to -1.0) loss | -3.3 pp (-6.9 to +0.3) tie |
| abcd+all+orn | rec_hi | 25.0% | 26.8% | 19.9% | -1.8 pp (-5.1 to +1.5) tie | +5.1 pp (+2.2 to +7.9) win |
| abcd+all+orn | rec_lo | 42.1% | 46.1% | 36.9% | -4.0 pp (-9.0 to +1.3) tie | +5.2 pp (+1.3 to +9.0) win |

### Change against the original model, within each wiring (paired by seed)

Shows whether a gap opens because real improves or because a control gets worse.

| config | regime | real | shuffled | random |
|---|---|---|---|---|
| a | rec_hi | +5.6 pp (+3.2 to +8.2) win | -10.2 pp (-12.2 to -7.9) loss | -0.3 pp (-2.8 to +2.2) tie |
| a | rec_lo | +12.8 pp (+10.4 to +15.2) win | -13.0 pp (-14.9 to -11.1) loss | +1.5 pp (-1.3 to +4.3) tie |
| b | rec_hi | +6.1 pp (+3.8 to +8.3) win | +0.3 pp (-0.2 to +0.9) tie | +4.6 pp (+3.1 to +6.1) win |
| b | rec_lo | +7.4 pp (+5.3 to +9.8) win | +0.3 pp (-0.3 to +0.9) tie | +7.8 pp (+4.3 to +11.4) win |
| c | rec_hi | +5.1 pp (+2.9 to +7.2) win | -0.4 pp (-1.1 to +0.3) tie | +0.2 pp (-0.2 to +0.6) tie |
| c | rec_lo | +7.8 pp (+5.9 to +10.3) win | -0.5 pp (-1.1 to +0.1) tie | +0.5 pp (-0.7 to +2.0) tie |
| d | rec_hi | -6.0 pp (-8.1 to -4.0) loss | -20.8 pp (-23.6 to -18.3) loss | +12.2 pp (+9.6 to +14.6) win |
| d | rec_lo | -22.6 pp (-25.1 to -19.9) loss | -64.0 pp (-67.7 to -60.1) loss | +12.2 pp (+8.4 to +15.7) win |
| bcd | rec_hi | +6.0 pp (+4.0 to +8.0) win | -2.1 pp (-3.9 to -0.1) loss | +15.6 pp (+12.8 to +18.3) win |
| bcd | rec_lo | +10.9 pp (+8.8 to +13.2) win | -4.1 pp (-6.7 to -1.6) loss | +40.5 pp (+36.3 to +44.9) win |
| abcd | rec_hi | +12.4 pp (+9.7 to +15.2) win | -5.5 pp (-9.4 to -1.6) loss | +8.7 pp (+5.7 to +11.6) win |
| abcd | rec_lo | +19.8 pp (+17.6 to +22.2) win | -40.1 pp (-43.9 to -36.1) loss | +19.0 pp (+15.9 to +22.2) win |
| a_role | rec_hi | +12.6 pp (+10.1 to +14.8) win | -8.3 pp (-10.6 to -6.1) loss | +0.2 pp (-1.1 to +1.7) tie |
| a_role | rec_lo | +22.2 pp (+19.9 to +24.7) win | -20.4 pp (-23.8 to -17.2) loss | +1.1 pp (-0.7 to +3.0) tie |
| a_orig | rec_hi | +5.6 pp (+3.2 to +8.2) win | -9.7 pp (-11.8 to -7.7) loss | +5.8 pp (+3.1 to +8.7) win |
| a_orig | rec_lo | +12.8 pp (+10.4 to +15.2) win | -17.0 pp (-19.9 to -14.1) loss | +8.3 pp (+4.3 to +12.2) win |
| a_nts | rec_hi | +5.6 pp (+3.2 to +8.2) win | -18.3 pp (-20.8 to -15.7) loss | +0.8 pp (-2.3 to +3.8) tie |
| a_nts | rec_lo | +12.8 pp (+10.4 to +15.2) win | -31.4 pp (-34.9 to -28.2) loss | +2.5 pp (-2.3 to +7.6) tie |
| abcd_role | rec_hi | -6.0 pp (-8.8 to -3.2) loss | -14.5 pp (-17.5 to -11.8) loss | +3.1 pp (+0.2 to +5.9) win |
| abcd_role | rec_lo | -23.0 pp (-26.8 to -19.5) loss | -56.5 pp (-59.7 to -53.2) loss | +7.0 pp (+2.4 to +11.8) win |
| abcd_orig | rec_hi | +12.4 pp (+9.7 to +15.2) win | -12.2 pp (-15.2 to -9.3) loss | +8.8 pp (+5.5 to +12.3) win |
| abcd_orig | rec_lo | +19.8 pp (+17.6 to +22.2) win | -43.8 pp (-47.0 to -40.5) loss | +11.6 pp (+7.5 to +15.7) win |
| abcd_nts | rec_hi | +12.4 pp (+9.7 to +15.2) win | -11.2 pp (-14.3 to -7.8) loss | +5.8 pp (+3.0 to +8.7) win |
| abcd_nts | rec_lo | +19.8 pp (+17.6 to +22.2) win | -46.7 pp (-51.2 to -42.2) loss | +14.6 pp (+10.1 to +19.1) win |
| none+ln | rec_hi | +4.7 pp (+2.5 to +6.9) win | -0.3 pp (-0.9 to +0.4) tie | -0.7 pp (-3.0 to +1.6) tie |
| none+ln | rec_lo | +8.1 pp (+6.1 to +10.4) win | -0.3 pp (-1.1 to +0.3) tie | -0.8 pp (-4.5 to +2.9) tie |
| abcd+ln | rec_hi | +8.6 pp (+6.2 to +11.1) win | -8.5 pp (-11.7 to -5.3) loss | +7.9 pp (+4.8 to +10.9) win |
| abcd+ln | rec_lo | +7.3 pp (+4.7 to +9.9) win | -44.6 pp (-48.4 to -40.7) loss | +16.4 pp (+12.2 to +20.4) win |
| none+orn | rec_hi | +4.7 pp (+2.5 to +6.7) win | -0.0 pp (-0.5 to +0.6) tie | +0.7 pp (-0.7 to +2.1) tie |
| none+orn | rec_lo | +8.4 pp (+6.4 to +10.8) win | -0.7 pp (-1.4 to +0.0) tie | +0.3 pp (-1.2 to +1.7) tie |
| none+known | rec_hi | +1.3 pp (+0.2 to +2.3) win | +0.0 pp (-0.4 to +0.4) tie | -0.3 pp (-2.5 to +1.8) tie |
| none+known | rec_lo | +2.3 pp (+1.2 to +3.4) win | +0.2 pp (-0.2 to +0.6) tie | -0.2 pp (-4.2 to +3.8) tie |
| none+amine | rec_hi | +7.0 pp (+4.8 to +9.2) win | -1.1 pp (-2.6 to +0.4) tie | +0.3 pp (-1.7 to +2.3) tie |
| none+amine | rec_lo | +7.9 pp (+5.6 to +10.6) win | -1.6 pp (-3.5 to +0.6) tie | -2.1 pp (-5.8 to +1.7) tie |
| none+amine+orn | rec_hi | +13.6 pp (+11.3 to +15.7) win | -2.2 pp (-4.1 to -0.3) loss | -0.7 pp (-2.9 to +1.5) tie |
| none+amine+orn | rec_lo | +19.0 pp (+16.7 to +21.5) win | -7.1 pp (-11.3 to -3.5) loss | -2.6 pp (-6.2 to +1.1) tie |
| none+all+orn | rec_hi | +13.8 pp (+10.9 to +16.3) win | -1.4 pp (-2.7 to -0.2) loss | +0.2 pp (-2.2 to +2.5) tie |
| none+all+orn | rec_lo | +18.4 pp (+15.9 to +21.0) win | -7.7 pp (-11.8 to -3.9) loss | +3.3 pp (-0.8 to +7.5) tie |
| abcd+orn | rec_hi | +10.2 pp (+7.4 to +13.1) win | -8.9 pp (-11.9 to -6.0) loss | +9.3 pp (+6.7 to +12.0) win |
| abcd+orn | rec_lo | +15.8 pp (+13.3 to +18.3) win | -45.6 pp (-49.4 to -41.8) loss | +14.0 pp (+11.1 to +17.1) win |
| abcd+amine+orn | rec_hi | -3.2 pp (-5.8 to -0.5) loss | -10.9 pp (-13.7 to -8.3) loss | +3.5 pp (+0.5 to +6.4) win |
| abcd+amine+orn | rec_lo | -19.8 pp (-23.2 to -16.5) loss | -31.8 pp (-36.4 to -27.3) loss | +14.8 pp (+11.7 to +17.8) win |
| abcd+all+orn | rec_hi | -2.6 pp (-5.4 to +0.4) tie | -10.3 pp (-13.4 to -7.1) loss | +3.8 pp (+0.9 to +6.8) win |
| abcd+all+orn | rec_lo | -17.1 pp (-20.7 to -13.8) loss | -30.7 pp (-35.7 to -25.9) loss | +9.0 pp (+5.0 to +12.9) win |

### Post hoc: real under its best configs against shuffled under ITS best configs

Same seeds and trials, so the differences are paired. This drops the same-calibration rule on purpose: it asks whether the controls only lose because the change hurts them.

| real config | shuffled config | regime | real | shuffled | real - shuffled (95% CI) |
|---|---|---|---|---|---|
| abcd | none | rec_hi | 40.0% | 37.2% | +2.8 pp (+0.6 to +5.1) win |
| abcd | none | rec_lo | 79.0% | 76.8% | +2.3 pp (-0.3 to +4.7) tie |
| abcd | b | rec_hi | 40.0% | 37.5% | +2.5 pp (+0.2 to +4.8) win |
| abcd | b | rec_lo | 79.0% | 77.1% | +1.9 pp (-0.8 to +4.5) tie |
| a_role | none | rec_hi | 40.2% | 37.2% | +3.0 pp (+1.0 to +4.9) win |
| a_role | none | rec_lo | 81.3% | 76.8% | +4.6 pp (+2.1 to +7.1) win |
| a_role | b | rec_hi | 40.2% | 37.5% | +2.7 pp (+0.4 to +4.8) win |
| a_role | b | rec_lo | 81.3% | 77.1% | +4.2 pp (+1.8 to +6.8) win |
| none+amine+orn | none | rec_hi | 41.2% | 37.2% | +4.0 pp (+1.5 to +6.5) win |
| none+amine+orn | none | rec_lo | 78.2% | 76.8% | +1.4 pp (-0.7 to +3.7) tie |
| none+amine+orn | b | rec_hi | 41.2% | 37.5% | +3.7 pp (+1.1 to +6.2) win |
| none+amine+orn | b | rec_lo | 78.2% | 77.1% | +1.1 pp (-1.2 to +3.5) tie |

### Self-test metrics, every config

tdr: target / mean decoy approach at equal loudness. tdr_hi: target at -70 dBm against decoys at -50 dBm. dec: mean decoy approach. inv: min/max of the target's approach over -90..-50 dBm (1 = loudness-invariant). For dec the last word says whether real's decoy approach is lower (better) or higher than the control's.

| config | metric | real | shuffled | random | real - shuffled (95% CI) | real - random (95% CI) |
|---|---|---|---|---|---|---|
| none | tdr | 4.87 | 2.41 | 4.12 | +2.46 (+2.23 to +2.69) win | +0.76 (+0.45 to +1.07) win |
| none | tdr_hi | 4.21 | 2.41 | 3.19 | +1.80 (+1.62 to +2.00) win | +1.02 (+0.77 to +1.28) win |
| none | dec | 0.22 | 0.42 | 0.25 | -0.20 (-0.22 to -0.19) lower | -0.03 (-0.05 to -0.02) lower |
| none | inv | 0.26 | 0.71 | 0.21 | -0.45 (-0.48 to -0.40) loss | +0.05 (+0.00 to +0.10) win |
| a | tdr | 7.76 | 4.41 | 4.74 | +3.35 (+2.94 to +3.79) win | +3.02 (+2.54 to +3.56) win |
| a | tdr_hi | 7.25 | 3.51 | 3.56 | +3.74 (+3.37 to +4.12) win | +3.69 (+3.25 to +4.17) win |
| a | dec | 0.14 | 0.24 | 0.22 | -0.10 (-0.12 to -0.09) lower | -0.08 (-0.10 to -0.07) lower |
| a | inv | 0.03 | 0.05 | 0.13 | -0.02 (-0.04 to -0.01) loss | -0.10 (-0.13 to -0.08) loss |
| b | tdr | 5.21 | 2.40 | 3.66 | +2.81 (+2.54 to +3.09) win | +1.56 (+1.20 to +1.91) win |
| b | tdr_hi | 5.18 | 2.40 | 2.94 | +2.77 (+2.50 to +3.05) win | +2.24 (+1.92 to +2.56) win |
| b | dec | 0.21 | 0.42 | 0.28 | -0.22 (-0.23 to -0.20) lower | -0.08 (-0.09 to -0.06) lower |
| b | inv | 0.99 | 1.00 | 0.38 | -0.01 (-0.02 to -0.00) loss | +0.60 (+0.57 to +0.63) win |
| c | tdr | 5.36 | 2.42 | 4.11 | +2.94 (+2.64 to +3.25) win | +1.25 (+0.88 to +1.62) win |
| c | tdr_hi | 5.35 | 2.42 | 3.20 | +2.94 (+2.64 to +3.25) win | +2.16 (+1.81 to +2.51) win |
| c | dec | 0.20 | 0.42 | 0.25 | -0.22 (-0.23 to -0.20) lower | -0.05 (-0.06 to -0.03) lower |
| c | inv | 0.92 | 0.96 | 0.21 | -0.04 (-0.05 to -0.03) loss | +0.71 (+0.68 to +0.73) win |
| d | tdr | 4.23 | 2.98 | 3.69 | +1.25 (+0.87 to +1.63) win | +0.54 (+0.03 to +1.04) win |
| d | tdr_hi | 3.78 | 2.58 | 3.63 | +1.20 (+0.75 to +1.62) win | +0.15 (-0.32 to +0.62) tie |
| d | dec | 0.27 | 0.39 | 0.33 | -0.12 (-0.17 to -0.07) lower | -0.05 (-0.10 to -0.01) lower |
| d | inv | 0.38 | 0.18 | 0.47 | +0.20 (+0.14 to +0.27) win | -0.09 (-0.15 to -0.03) loss |
| bcd | tdr | 3.67 | 1.96 | 4.44 | +1.71 (+1.53 to +1.88) win | -0.77 (-1.17 to -0.40) loss |
| bcd | tdr_hi | 3.62 | 1.96 | 4.27 | +1.66 (+1.49 to +1.83) win | -0.65 (-1.03 to -0.30) loss |
| bcd | dec | 0.29 | 0.53 | 0.25 | -0.24 (-0.26 to -0.21) lower | +0.04 (+0.02 to +0.06) higher |
| bcd | inv | 0.99 | 0.93 | 0.60 | +0.06 (+0.03 to +0.09) win | +0.39 (+0.35 to +0.42) win |
| abcd | tdr | 5.56 | 1.17 | 2.41 | +4.39 (+3.97 to +4.79) win | +3.15 (+2.69 to +3.60) win |
| abcd | tdr_hi | 5.58 | 1.18 | 2.12 | +4.40 (+3.98 to +4.80) win | +3.46 (+3.01 to +3.87) win |
| abcd | dec | 0.20 | 0.86 | 0.47 | -0.66 (-0.68 to -0.64) lower | -0.27 (-0.31 to -0.23) lower |
| abcd | inv | 0.54 | 0.82 | 0.62 | -0.28 (-0.32 to -0.24) loss | -0.08 (-0.14 to -0.03) loss |
| a_role | tdr | 4.69 | 2.16 | 4.09 | +2.53 (+2.37 to +2.69) win | +0.60 (+0.35 to +0.87) win |
| a_role | tdr_hi | 4.55 | 1.90 | 3.17 | +2.66 (+2.52 to +2.81) win | +1.38 (+1.18 to +1.60) win |
| a_role | dec | 0.22 | 0.47 | 0.25 | -0.25 (-0.26 to -0.24) lower | -0.03 (-0.05 to -0.02) lower |
| a_role | inv | 0.65 | 0.10 | 0.22 | +0.55 (+0.53 to +0.58) win | +0.43 (+0.40 to +0.47) win |
| a_orig | tdr | 7.76 | 2.59 | 3.20 | +5.18 (+4.78 to +5.62) win | +4.56 (+4.10 to +5.07) win |
| a_orig | tdr_hi | 7.25 | 2.27 | 2.69 | +4.98 (+4.61 to +5.37) win | +4.56 (+4.18 to +4.97) win |
| a_orig | dec | 0.14 | 0.40 | 0.33 | -0.26 (-0.28 to -0.24) lower | -0.19 (-0.21 to -0.17) lower |
| a_orig | inv | 0.03 | 0.21 | 0.37 | -0.17 (-0.19 to -0.16) loss | -0.34 (-0.39 to -0.29) loss |
| a_nts | tdr | 7.76 | 2.27 | 4.40 | +5.50 (+5.10 to +5.94) win | +3.36 (+2.96 to +3.81) win |
| a_nts | tdr_hi | 7.25 | 1.59 | 3.59 | +5.66 (+5.29 to +6.06) win | +3.66 (+3.25 to +4.11) win |
| a_nts | dec | 0.14 | 0.45 | 0.24 | -0.31 (-0.32 to -0.30) lower | -0.10 (-0.11 to -0.09) lower |
| a_nts | inv | 0.03 | 0.10 | 0.19 | -0.07 (-0.09 to -0.05) loss | -0.16 (-0.19 to -0.12) loss |
| abcd_role | tdr | 1.04 | 1.03 | 2.25 | +0.01 (-0.00 to +0.02) tie | -1.21 (-1.40 to -1.03) loss |
| abcd_role | tdr_hi | 1.04 | 1.03 | 1.92 | +0.01 (-0.00 to +0.01) tie | -0.88 (-1.03 to -0.75) loss |
| abcd_role | dec | 0.96 | 0.97 | 0.48 | -0.01 (-0.01 to +0.00) same | +0.48 (+0.44 to +0.52) higher |
| abcd_role | inv | 0.80 | 0.96 | 0.60 | -0.16 (-0.19 to -0.13) loss | +0.20 (+0.15 to +0.26) win |
| abcd_orig | tdr | 5.56 | 1.31 | 2.49 | +4.25 (+3.82 to +4.66) win | +3.07 (+2.55 to +3.59) win |
| abcd_orig | tdr_hi | 5.58 | 1.31 | 2.39 | +4.28 (+3.85 to +4.69) win | +3.19 (+2.68 to +3.71) win |
| abcd_orig | dec | 0.20 | 0.77 | 0.45 | -0.58 (-0.61 to -0.54) lower | -0.25 (-0.30 to -0.21) lower |
| abcd_orig | inv | 0.54 | 0.69 | 0.57 | -0.16 (-0.21 to -0.10) loss | -0.03 (-0.09 to +0.02) tie |
| abcd_nts | tdr | 5.56 | 1.01 | 2.72 | +4.54 (+4.12 to +4.95) win | +2.84 (+2.36 to +3.33) win |
| abcd_nts | tdr_hi | 5.58 | 1.02 | 2.39 | +4.57 (+4.15 to +4.97) win | +3.19 (+2.73 to +3.65) win |
| abcd_nts | dec | 0.20 | 0.99 | 0.41 | -0.79 (-0.81 to -0.77) lower | -0.21 (-0.27 to -0.17) lower |
| abcd_nts | inv | 0.54 | 0.99 | 0.60 | -0.45 (-0.48 to -0.42) loss | -0.06 (-0.12 to -0.01) loss |
| none+ln | tdr | 5.36 | 2.41 | 4.22 | +2.94 (+2.64 to +3.25) win | +1.14 (+0.76 to +1.51) win |
| none+ln | tdr_hi | 5.35 | 2.41 | 3.20 | +2.94 (+2.63 to +3.25) win | +2.14 (+1.78 to +2.50) win |
| none+ln | dec | 0.20 | 0.42 | 0.24 | -0.22 (-0.23 to -0.20) lower | -0.04 (-0.06 to -0.03) lower |
| none+ln | inv | 0.87 | 0.97 | 0.22 | -0.11 (-0.12 to -0.09) loss | +0.65 (+0.62 to +0.68) win |
| abcd+ln | tdr | 6.43 | 1.14 | 1.93 | +5.29 (+4.90 to +5.68) win | +4.50 (+4.12 to +4.87) win |
| abcd+ln | tdr_hi | 6.42 | 1.15 | 1.81 | +5.27 (+4.89 to +5.64) win | +4.61 (+4.25 to +4.96) win |
| abcd+ln | dec | 0.17 | 0.88 | 0.56 | -0.71 (-0.73 to -0.70) lower | -0.39 (-0.43 to -0.36) lower |
| abcd+ln | inv | 0.38 | 0.83 | 0.67 | -0.46 (-0.49 to -0.42) loss | -0.30 (-0.34 to -0.25) loss |
| none+orn | tdr | 5.34 | 2.40 | 4.12 | +2.93 (+2.63 to +3.25) win | +1.22 (+0.85 to +1.60) win |
| none+orn | tdr_hi | 5.33 | 2.40 | 3.16 | +2.93 (+2.62 to +3.24) win | +2.16 (+1.83 to +2.51) win |
| none+orn | dec | 0.20 | 0.42 | 0.25 | -0.22 (-0.23 to -0.21) lower | -0.05 (-0.06 to -0.03) lower |
| none+orn | inv | 0.81 | 0.95 | 0.21 | -0.14 (-0.16 to -0.12) loss | +0.59 (+0.56 to +0.62) win |
| none+known | tdr | 4.91 | 2.41 | 4.26 | +2.50 (+2.26 to +2.73) win | +0.65 (+0.31 to +0.98) win |
| none+known | tdr_hi | 4.33 | 2.41 | 3.22 | +1.92 (+1.72 to +2.14) win | +1.11 (+0.85 to +1.37) win |
| none+known | dec | 0.22 | 0.42 | 0.24 | -0.20 (-0.22 to -0.19) lower | -0.03 (-0.04 to -0.01) lower |
| none+known | inv | 0.27 | 0.74 | 0.21 | -0.46 (-0.51 to -0.42) loss | +0.07 (+0.03 to +0.11) win |
| none+amine | tdr | 5.13 | 2.52 | 4.09 | +2.61 (+2.32 to +2.88) win | +1.04 (+0.69 to +1.39) win |
| none+amine | tdr_hi | 5.04 | 2.47 | 3.20 | +2.57 (+2.30 to +2.84) win | +1.84 (+1.52 to +2.16) win |
| none+amine | dec | 0.21 | 0.41 | 0.25 | -0.20 (-0.22 to -0.18) lower | -0.05 (-0.06 to -0.03) lower |
| none+amine | inv | 0.96 | 0.91 | 0.17 | +0.04 (+0.02 to +0.06) win | +0.79 (+0.76 to +0.82) win |
| none+amine+orn | tdr | 5.19 | 2.24 | 4.11 | +2.95 (+2.67 to +3.26) win | +1.09 (+0.78 to +1.41) win |
| none+amine+orn | tdr_hi | 4.84 | 2.14 | 3.18 | +2.69 (+2.44 to +3.00) win | +1.66 (+1.39 to +1.93) win |
| none+amine+orn | dec | 0.20 | 0.46 | 0.25 | -0.26 (-0.30 to -0.23) lower | -0.05 (-0.07 to -0.04) lower |
| none+amine+orn | inv | 0.75 | 0.90 | 0.17 | -0.15 (-0.18 to -0.12) loss | +0.58 (+0.55 to +0.61) win |
| none+all+orn | tdr | 5.29 | 2.29 | 4.12 | +3.00 (+2.76 to +3.25) win | +1.17 (+0.88 to +1.47) win |
| none+all+orn | tdr_hi | 4.90 | 2.17 | 3.31 | +2.73 (+2.50 to +2.99) win | +1.59 (+1.32 to +1.87) win |
| none+all+orn | dec | 0.19 | 0.45 | 0.25 | -0.26 (-0.29 to -0.23) lower | -0.06 (-0.07 to -0.04) lower |
| none+all+orn | inv | 0.71 | 0.89 | 0.19 | -0.18 (-0.21 to -0.16) loss | +0.52 (+0.50 to +0.54) win |
| abcd+orn | tdr | 5.14 | 1.14 | 1.76 | +4.01 (+3.59 to +4.41) win | +3.38 (+2.94 to +3.80) win |
| abcd+orn | tdr_hi | 5.17 | 1.15 | 1.62 | +4.02 (+3.60 to +4.42) win | +3.55 (+3.13 to +3.94) win |
| abcd+orn | dec | 0.21 | 0.88 | 0.61 | -0.67 (-0.69 to -0.65) lower | -0.39 (-0.44 to -0.35) lower |
| abcd+orn | inv | 0.46 | 0.82 | 0.71 | -0.37 (-0.41 to -0.33) loss | -0.26 (-0.31 to -0.20) loss |
| abcd+amine+orn | tdr | 7.81 | 2.67 | 2.28 | +5.14 (+4.17 to +6.27) win | +5.53 (+4.65 to +6.57) win |
| abcd+amine+orn | tdr_hi | 7.66 | 2.58 | 2.04 | +5.08 (+4.14 to +6.18) win | +5.62 (+4.75 to +6.66) win |
| abcd+amine+orn | dec | 0.16 | 0.45 | 0.48 | -0.29 (-0.35 to -0.23) lower | -0.32 (-0.36 to -0.28) lower |
| abcd+amine+orn | inv | 0.45 | 0.52 | 0.61 | -0.08 (-0.14 to -0.01) loss | -0.16 (-0.22 to -0.11) loss |
| abcd+all+orn | tdr | 9.04 | 3.06 | 2.62 | +5.97 (+4.55 to +7.55) win | +6.42 (+5.04 to +8.08) win |
| abcd+all+orn | tdr_hi | 9.05 | 2.87 | 2.22 | +6.18 (+4.81 to +7.70) win | +6.83 (+5.55 to +8.39) win |
| abcd+all+orn | dec | 0.15 | 0.41 | 0.41 | -0.27 (-0.34 to -0.21) lower | -0.27 (-0.31 to -0.23) lower |
| abcd+all+orn | inv | 0.66 | 0.51 | 0.57 | +0.15 (+0.08 to +0.22) win | +0.08 (+0.03 to +0.13) win |

### KC sparsity reached by the calibration (target 10%)

cal: fraction of KCs active on the 40 calibration odors by the config's own criterion (r > 0, or pre > theta when the readout flag is on). r>0 and pre>theta: both criteria on 20 self-test decoys at -60 dBm. Mean over seeds [min, max].

| config | wiring | cal | r>0 on decoys | pre>theta on decoys |
|---|---|---|---|---|
| none | real | 10.00% [9.99, 10.00] | 10.64% [7.98, 13.37] | 0.06% [0.03, 0.10] |
| none | shuffled | 10.01% [9.97, 10.22] | 10.11% [8.30, 11.18] | 0.14% [0.00, 1.11] |
| none | random | 10.00% [9.97, 10.04] | 12.15% [10.62, 13.69] | 0.01% [0.00, 0.05] |
| a | real | 10.00% [9.96, 10.00] | 11.20% [8.85, 13.08] | 0.00% [0.00, 0.00] |
| a | shuffled | 10.00% [10.00, 10.00] | 11.06% [8.94, 13.32] | 0.00% [0.00, 0.00] |
| a | random | 10.00% [9.98, 10.04] | 11.82% [10.52, 13.19] | 0.03% [0.00, 0.08] |
| b | real | 10.00% [9.99, 10.00] | 9.63% [7.14, 12.19] | 0.40% [0.20, 0.60] |
| b | shuffled | 10.01% [9.88, 10.20] | 10.10% [8.30, 11.19] | 0.20% [0.02, 1.30] |
| b | random | 10.54% [10.18, 10.95] | 12.66% [11.25, 14.53] | 9.71% [8.47, 11.47] |
| c | real | 10.00% [9.99, 10.00] | 9.67% [7.11, 12.36] | 1.26% [0.67, 2.48] |
| c | shuffled | 10.00% [10.00, 10.00] | 10.07% [8.28, 11.18] | 1.13% [0.33, 3.25] |
| c | random | 9.99% [9.98, 10.00] | 12.09% [10.62, 13.10] | 0.01% [0.00, 0.05] |
| d | real | 13.25% [9.42, 15.64] | 55.70% [46.88, 58.87] | 14.35% [11.68, 18.08] |
| d | shuffled | 4.28% [0.53, 15.54] | 91.69% [91.40, 92.14] | 4.87% [0.49, 18.56] |
| d | random | 9.70% [7.12, 11.55] | 88.65% [86.39, 92.01] | 8.91% [6.80, 11.91] |
| bcd | real | 10.00% [10.00, 10.00] | 20.29% [16.84, 22.66] | 9.86% [8.26, 10.94] |
| bcd | shuffled | 9.83% [4.86, 10.00] | 37.99% [19.56, 91.82] | 9.52% [4.67, 10.90] |
| bcd | random | 10.00% [9.99, 10.00] | 15.64% [13.87, 17.25] | 11.84% [10.52, 13.15] |
| abcd | real | 10.00% [10.00, 10.00] | 46.21% [43.17, 48.57] | 10.00% [9.15, 10.97] |
| abcd | shuffled | 10.00% [10.00, 10.00] | 77.62% [74.01, 81.68] | 10.19% [9.74, 10.71] |
| abcd | random | 10.00% [10.00, 10.00] | 19.09% [17.67, 20.73] | 10.37% [9.41, 11.75] |
| a_role | real | 9.82% [9.37, 10.00] | 10.25% [8.59, 12.08] | 0.00% [0.00, 0.00] |
| a_role | shuffled | 10.00% [10.00, 10.00] | 10.26% [8.64, 11.93] | 0.00% [0.00, 0.00] |
| a_role | random | 10.00% [9.98, 10.06] | 12.02% [10.46, 13.14] | 0.08% [0.02, 0.13] |
| a_orig | real | 10.00% [9.96, 10.00] | 11.20% [8.85, 13.08] | 0.00% [0.00, 0.00] |
| a_orig | shuffled | 10.00% [10.00, 10.00] | 10.51% [8.56, 12.36] | 0.01% [0.00, 0.04] |
| a_orig | random | 10.00% [9.96, 10.04] | 11.36% [10.46, 12.48] | 0.17% [0.07, 0.29] |
| a_nts | real | 10.00% [9.96, 10.00] | 11.20% [8.85, 13.08] | 0.00% [0.00, 0.00] |
| a_nts | shuffled | 10.00% [10.00, 10.00] | 11.94% [9.99, 14.52] | 0.00% [0.00, 0.00] |
| a_nts | random | 9.99% [9.97, 10.02] | 11.15% [10.23, 12.10] | 0.06% [0.02, 0.11] |
| abcd_role | real | 10.00% [10.00, 10.00] | 50.08% [48.09, 51.48] | 9.81% [9.21, 10.41] |
| abcd_role | shuffled | 10.00% [10.00, 10.00] | 72.55% [69.21, 75.88] | 10.08% [9.83, 10.48] |
| abcd_role | random | 10.00% [10.00, 10.00] | 18.55% [17.08, 20.59] | 10.42% [9.51, 11.22] |
| abcd_orig | real | 10.00% [10.00, 10.00] | 46.21% [43.17, 48.57] | 10.00% [9.15, 10.97] |
| abcd_orig | shuffled | 10.00% [10.00, 10.00] | 77.02% [72.14, 84.33] | 10.36% [9.77, 10.99] |
| abcd_orig | random | 10.00% [10.00, 10.00] | 15.66% [14.00, 17.56] | 11.08% [10.12, 12.28] |
| abcd_nts | real | 10.00% [10.00, 10.00] | 46.21% [43.17, 48.57] | 10.00% [9.15, 10.97] |
| abcd_nts | shuffled | 10.00% [10.00, 10.00] | 69.08% [66.77, 72.82] | 10.01% [9.86, 10.17] |
| abcd_nts | random | 10.00% [10.00, 10.00] | 17.39% [15.49, 21.39] | 10.44% [9.49, 11.82] |
| none+ln | real | 10.00% [9.99, 10.01] | 9.67% [7.07, 12.37] | 1.09% [0.56, 2.35] |
| none+ln | shuffled | 10.04% [10.00, 10.28] | 10.11% [8.28, 11.16] | 1.35% [0.44, 3.58] |
| none+ln | random | 10.00% [9.97, 10.02] | 12.04% [10.74, 13.37] | 0.02% [0.00, 0.04] |
| abcd+ln | real | 10.00% [10.00, 10.00] | 46.07% [42.94, 48.56] | 10.20% [9.30, 11.07] |
| abcd+ln | shuffled | 10.00% [10.00, 10.00] | 78.15% [74.16, 82.15] | 10.17% [9.73, 10.80] |
| abcd+ln | random | 10.00% [10.00, 10.00] | 19.00% [17.09, 21.54] | 10.43% [9.70, 11.58] |
| none+orn | real | 10.01% [9.99, 10.04] | 9.69% [7.14, 12.38] | 0.73% [0.35, 1.32] |
| none+orn | shuffled | 10.04% [10.00, 10.27] | 10.10% [8.27, 11.23] | 0.78% [0.25, 2.75] |
| none+orn | random | 10.00% [9.97, 10.05] | 12.01% [10.44, 13.23] | 0.02% [0.00, 0.05] |
| none+known | real | 10.00% [9.99, 10.00] | 10.51% [7.92, 13.29] | 0.07% [0.03, 0.12] |
| none+known | shuffled | 10.01% [9.97, 10.19] | 10.11% [8.30, 11.18] | 0.15% [0.01, 1.15] |
| none+known | random | 9.99% [9.96, 10.03] | 12.09% [10.23, 13.62] | 0.01% [0.00, 0.03] |
| none+amine | real | 10.29% [10.18, 10.46] | 9.90% [7.29, 12.46] | 2.98% [1.74, 4.45] |
| none+amine | shuffled | 10.74% [10.00, 11.71] | 10.83% [8.58, 13.14] | 3.40% [1.37, 6.58] |
| none+amine | random | 9.99% [9.97, 10.01] | 12.11% [10.65, 14.24] | 0.01% [0.00, 0.04] |
| none+amine+orn | real | 10.11% [9.86, 10.33] | 9.05% [6.99, 12.05] | 0.82% [0.32, 1.81] |
| none+amine+orn | shuffled | 10.09% [9.32, 10.45] | 10.17% [8.58, 11.64] | 0.99% [0.04, 4.72] |
| none+amine+orn | random | 9.99% [9.96, 10.02] | 12.14% [10.71, 14.60] | 0.01% [0.00, 0.03] |
| none+all+orn | real | 9.80% [9.20, 10.25] | 8.94% [7.02, 11.31] | 1.11% [0.46, 2.01] |
| none+all+orn | shuffled | 10.17% [9.76, 10.58] | 10.27% [8.45, 11.93] | 1.31% [0.28, 5.25] |
| none+all+orn | random | 9.99% [9.97, 10.03] | 12.09% [10.43, 13.34] | 0.00% [0.00, 0.02] |
| abcd+orn | real | 10.00% [10.00, 10.00] | 46.25% [43.13, 48.60] | 10.05% [9.05, 11.10] |
| abcd+orn | shuffled | 10.00% [10.00, 10.00] | 77.76% [74.12, 81.62] | 10.18% [9.75, 10.64] |
| abcd+orn | random | 10.00% [10.00, 10.00] | 18.78% [17.24, 20.13] | 10.25% [9.60, 11.03] |
| abcd+amine+orn | real | 10.00% [10.00, 10.00] | 46.02% [42.14, 48.32] | 11.24% [9.37, 13.51] |
| abcd+amine+orn | shuffled | 10.00% [10.00, 10.00] | 89.14% [84.39, 91.37] | 10.69% [9.02, 11.60] |
| abcd+amine+orn | random | 10.00% [10.00, 10.00] | 19.70% [17.52, 21.34] | 10.22% [9.27, 11.45] |
| abcd+all+orn | real | 10.00% [10.00, 10.00] | 45.08% [41.38, 47.29] | 11.28% [9.14, 13.27] |
| abcd+all+orn | shuffled | 10.00% [10.00, 10.00] | 88.56% [83.55, 90.97] | 10.84% [9.22, 11.99] |
| abcd+all+orn | random | 10.00% [10.00, 10.00] | 20.67% [19.03, 22.45] | 10.15% [9.31, 11.28] |

### Calibrated gains (median over seeds)

| config | wiring | PN | LN | KC | APL | MBON | KC threshold | pn_ref | ORN gain | ORN feedback / drive |
|---|---|---|---|---|---|---|---|---|---|---|
| none | real | 0.00383 | 0.000331 | 0.00976 | 0.00764 | 0.0237 | 3.2 | 154 | - | - |
| none | shuffled | 0.00381 | 0.000493 | 0.0318 | 0.00234 | 0.0268 | 1.61 | 54.3 | - | - |
| none | random | 0.0275 | 0.0588 | 0.108 | 3.63e+06 | 0.0866 | 29.6 | 39.6 | - | - |
| a | real | 23 | 0.512 | 0.409 | 567 | 8.71 | 5.21 | 1.19e+03 | - | - |
| a | shuffled | 33.7 | 0.593 | 0.381 | 152 | 10.4 | 3.54 | 1.38e+03 | - | - |
| a | random | 17.1 | 8.55 | 12.9 | 5.43e+08 | 10 | 24.7 | 198 | - | - |
| b | real | 0.00383 | 0.000331 | 0.0101 | 0.00586 | 0.0224 | 3.62 | 154 | - | - |
| b | shuffled | 0.00381 | 0.000493 | 0.0337 | 0.00217 | 0.0253 | 1.72 | 54.3 | - | - |
| b | random | 0.0275 | 0.0588 | 0.00288 | 609 | 0.0894 | 0.0457 | 39.6 | - | - |
| c | real | 0.00159 | 0.000383 | 0.0325 | 0.00109 | 0.0276 | 1.52 | 19.1 | - | - |
| c | shuffled | 0.0017 | 0.000603 | 0.0578 | 0.000959 | 0.0234 | 0.709 | 13.1 | - | - |
| c | random | 0.0288 | 0.0585 | 0.104 | 3.69e+06 | 0.0866 | 28.9 | 42.1 | - | - |
| d | real | 0.00383 | 0.000331 | 0.00976 | 0.00111 | 0.00934 | 0 | 154 | - | - |
| d | shuffled | 0.00381 | 0.000493 | 0.0318 | 0.000873 | 0.013 | 0 | 54.3 | - | - |
| d | random | 0.0275 | 0.0588 | 0.108 | 86.1 | 0.0371 | 1.79 | 39.6 | - | - |
| bcd | real | 0.00159 | 0.000383 | 0.0374 | 0.000126 | 0.0107 | 1.01 | 20.8 | - | - |
| bcd | shuffled | 0.0017 | 0.000603 | 0.0633 | 0.000396 | 0.0166 | 0.486 | 13.5 | - | - |
| bcd | random | 0.0288 | 0.0585 | 0.00288 | 322 | 0.0911 | 0.0395 | 44.5 | - | - |
| abcd | real | 24.1 | 0.507 | 0.392 | 66.7 | 8.42 | 0.721 | 1.03e+03 | - | - |
| abcd | shuffled | 32 | 0.598 | 0.388 | 36.5 | 10.7 | 0.994 | 1.3e+03 | - | - |
| abcd | random | 15.8 | 8.86 | 10.4 | 6.27e+05 | 3.65 | 5.42 | 434 | - | - |
| a_role | real | 14.7 | 0.32 | 0.253 | 875 | 26 | 3.95 | 1.24e+03 | - | - |
| a_role | shuffled | 23.4 | 0.334 | 0.265 | 1.06e+03 | 33.9 | 4.53 | 1.39e+03 | - | - |
| a_role | random | 17.2 | 9.25 | 14.2 | 3.01e+08 | 10.6 | 25.3 | 190 | - | - |
| a_orig | real | 23 | 0.512 | 0.409 | 567 | 8.71 | 5.21 | 1.19e+03 | - | - |
| a_orig | shuffled | 19.5 | 0.794 | 0.94 | 501 | 9.9 | 6.31 | 1.04e+03 | - | - |
| a_orig | random | 5.82 | 3.29 | 5.75 | 1.45e+11 | 5.44 | 27.9 | 104 | - | - |
| a_nts | real | 23 | 0.512 | 0.409 | 567 | 8.71 | 5.21 | 1.19e+03 | - | - |
| a_nts | shuffled | 27.1 | 0.477 | 0.318 | 257 | 7.12 | 4.47 | 1.36e+03 | - | - |
| a_nts | random | 24 | 13.4 | 20.4 | 4.99e+08 | 13.7 | 33.5 | 154 | - | - |
| abcd_role | real | 8.58 | 0.322 | 0.264 | 41.4 | 51.8 | 1.21 | 1.01e+03 | - | - |
| abcd_role | shuffled | 19.6 | 0.334 | 0.267 | 45.7 | 36.2 | 1.12 | 1.31e+03 | - | - |
| abcd_role | random | 15.9 | 9.53 | 11.3 | 4.7e+05 | 3.71 | 5.49 | 445 | - | - |
| abcd_orig | real | 24.1 | 0.507 | 0.392 | 66.7 | 8.42 | 0.721 | 1.03e+03 | - | - |
| abcd_orig | shuffled | 17.7 | 0.878 | 1.04 | 30.1 | 13.3 | 1.05 | 950 | - | - |
| abcd_orig | random | 5.64 | 3.31 | 0.689 | 2.73e+07 | 4.18 | 0.283 | 159 | - | - |
| abcd_nts | real | 24.1 | 0.507 | 0.392 | 66.7 | 8.42 | 0.721 | 1.03e+03 | - | - |
| abcd_nts | shuffled | 22.4 | 0.478 | 0.321 | 27.1 | 9.26 | 1.35 | 1.31e+03 | - | - |
| abcd_nts | random | 21.8 | 13.9 | 17.7 | 4.89e+05 | 3.85 | 8.25 | 373 | - | - |
| none+ln | real | 0.00176 | 0.00039 | 0.0298 | 0.00114 | 0.026 | 1.99 | 27 | 0.0298 | -0.152 |
| none+ln | shuffled | 0.0018 | 0.000689 | 0.0648 | 0.000917 | 0.0236 | 0.688 | 11.4 | 0.0516 | -0.193 |
| none+ln | random | 0.0308 | 0.0771 | 0.0706 | 2.12e+06 | 0.0816 | 19.5 | 52.1 | 0.0105 | -0.0187 |
| abcd+ln | real | 21.8 | 0.51 | 0.433 | 76.6 | 9.37 | 0.672 | 962 | 0.576 | -0.118 |
| abcd+ln | shuffled | 32.2 | 0.622 | 0.404 | 37.7 | 10.7 | 1 | 1.27e+03 | 0.358 | -0.164 |
| abcd+ln | random | 21.4 | 9.24 | 7.14 | 1.42e+06 | 3.87 | 3.72 | 544 | 1.06 | -0.0519 |
| none+orn | real | 0.00175 | 0.000384 | 0.0274 | 0.00134 | 0.0292 | 2.14 | 31.5 | 0.0286 | -0.137 |
| none+orn | shuffled | 0.00189 | 0.000595 | 0.0561 | 0.001 | 0.0237 | 0.844 | 16.2 | 0.0557 | -0.179 |
| none+orn | random | 0.031 | 0.0749 | 0.0641 | 1.75e+06 | 0.0797 | 18.6 | 53.5 | 0.0101 | -0.011 |
| none+known | real | 0.00383 | 0.000337 | 0.00998 | 0.00743 | 0.0232 | 3.19 | 147 | - | - |
| none+known | shuffled | 0.00381 | 0.000575 | 0.033 | 0.00238 | 0.0265 | 1.61 | 51.4 | - | - |
| none+known | random | 0.0278 | 0.0613 | 0.113 | 1.15e+07 | 0.0922 | 31.8 | 38.8 | - | - |
| none+amine | real | 0.00383 | 0.0191 | 0.0447 | 0.000397 | 0.0211 | 0.933 | 8.69 | - | - |
| none+amine | shuffled | 0.00381 | 0.0196 | 0.0935 | 0.000461 | 0.0181 | 0.664 | 7.12 | - | - |
| none+amine | random | 0.0327 | 0.0748 | 0.155 | 1.61e+07 | 0.105 | 36.5 | 31.6 | - | - |
| none+amine+orn | real | 0.0171 | 0.0213 | 0.0403 | 0.00132 | 0.0301 | 2.17 | 29.3 | 0.0238 | -0.197 |
| none+amine+orn | shuffled | 0.027 | 0.0147 | 0.0667 | 0.00205 | 0.021 | 2.84 | 42.2 | 0.0292 | -0.199 |
| none+amine+orn | random | 0.0417 | 0.115 | 0.0954 | 3.22e+06 | 0.11 | 23.2 | 49.2 | 0.0117 | -0.0826 |
| none+all+orn | real | 0.021 | 0.0409 | 0.0457 | 0.000688 | 0.0318 | 1.79 | 20.9 | 0.0218 | -0.198 |
| none+all+orn | shuffled | 0.0293 | 0.0951 | 0.0814 | 0.00113 | 0.0175 | 2.69 | 33.3 | 0.0257 | -0.2 |
| none+all+orn | random | 0.0579 | 0.192 | 0.131 | 2.09e+06 | 0.146 | 28.1 | 40.2 | 0.0108 | -0.129 |
| abcd+orn | real | 24.5 | 0.504 | 0.377 | 64.8 | 8.24 | 0.718 | 1.05e+03 | 0.533 | -0.117 |
| abcd+orn | shuffled | 32.1 | 0.606 | 0.392 | 36.4 | 10.7 | 1 | 1.29e+03 | 0.367 | -0.161 |
| abcd+orn | random | 21.2 | 8.88 | 6.94 | 3.14e+05 | 3.64 | 3.62 | 547 | 1.07 | -0.0477 |
| abcd+amine+orn | real | 10.4 | 6.76 | 5.37 | 2.56 | 15.5 | 1.43 | 173 | 1.35 | -0.171 |
| abcd+amine+orn | shuffled | 31.5 | 4.99 | 8.36 | 1.67 | 8.19 | 2.23 | 271 | 2.55 | -0.191 |
| abcd+amine+orn | random | 23.9 | 10.3 | 10.8 | 6.73e+05 | 4.25 | 4.73 | 442 | 1.15 | -0.0954 |
| abcd+all+orn | real | 11.1 | 7.2 | 5.47 | 2.58 | 15.4 | 1.29 | 123 | 1.43 | -0.175 |
| abcd+all+orn | shuffled | 32.4 | 6.49 | 8.22 | 1.93 | 8.65 | 1.99 | 237 | 3.18 | -0.194 |
| abcd+all+orn | random | 25.9 | 12.1 | 14.6 | 3.82e+05 | 4.31 | 5.55 | 389 | 1.3 | -0.116 |

### What change (a) does to each matrix (median over control seeds)

Row sum = a neuron's total input synapses, which (a) divides by. CV = sd / mean over the neurons of that role that have any input.

| post role | quantity | real | shuffled | random |
|---|---|---|---|---|
| PN | row sum zero | 11 | 11 | 0 |
| PN | row sum median | 172 | 246 | 150 |
| PN | row sum cv | 1.71 | 1.1 | 0.48 |
| PN | row sum min | 5 | 5 | 24 |
| PN | row sum max | 8.16e+03 | 2.74e+03 | 659 |
| LN | row sum zero | 11 | 11 | 0 |
| LN | row sum median | 218 | 468 | 152 |
| LN | row sum cv | 1.4 | 1.09 | 0.478 |
| LN | row sum min | 5 | 5 | 27.5 |
| LN | row sum max | 7.05e+03 | 5.69e+03 | 520 |
| KC | row sum zero | 7 | 7 | 0 |
| KC | row sum median | 77 | 75 | 151 |
| KC | row sum cv | 0.428 | 0.418 | 0.482 |
| KC | row sum min | 5 | 5 | 11 |
| KC | row sum max | 157 | 178 | 870 |
| MBON | row sum zero | 0 | 0 | 0 |
| MBON | row sum median | 240 | 272 | 152 |
| MBON | row sum cv | 1.42 | 1.4 | 0.448 |
| MBON | row sum min | 14 | 7 | 47.5 |
| MBON | row sum max | 7.04e+03 | 7.48e+03 | 419 |
| ORN | row sum zero | 427 | 427 | 0 |
| ORN | row sum median | 18 | 22 | 150 |
| ORN | row sum cv | 1.24 | 0.812 | 0.487 |
| ORN | row sum min | 5 | 5 | 19.5 |
| ORN | row sum max | 273 | 152 | 824 |

| quantity | real | shuffled | random |
|---|---|---|---|
| PNs with any ORN input | 166 | 166 | 314 |
| PN: share of its ORN input from its top glomerulus | 0.979 | 0.41 | 0.654 |
| PN: effective number of glomeruli feeding it | 1.06 | 6.09 | 2.15 |
| PN: ORN synapses in, CV over PNs | 1.47 | 0.989 | 0.87 |
| PN: ORN share of all input after (a) | 0.318 | 0.354 | 0.246 |
| glomerulus -> all PNs gain, raw: max/min | 205 | 205 | 23.1 |
| glomerulus -> all PNs gain, raw: CV | 0.83 | 0.83 | 0.644 |
| glomerulus -> all PNs gain, after (a): max/min | 35.7 | 212 | 23.2 |
| glomerulus -> all PNs gain, after (a): CV | 0.72 | 0.782 | 0.626 |
| KC: PN share of input (raw) | 0.654 | 0.662 | 0.127 |
| KC: PN synapses in, CV over KCs | 0.458 | 0.435 | 1.13 |
| KC: APL synapses in, CV over KCs | 0.314 | 0.314 | 0.936 |
| ORN->KC pairs (direct shortcut) | 0 | 0 | 6.31e+03 |

Block totals: raw synapses, and after (a) the mean share of a post neuron's input that comes from the block.

| block | raw real | raw shuffled | raw random | share real | share shuffled | share random |
|---|---|---|---|---|---|---|
| ORN->ORN | 232 | 232 | 4.11e+04 | 0.0061 | 0.00671 | 0.224 |
| ORN->PN | 4.12e+04 | 4.12e+04 | 1.24e+04 | 0.158 | 0.177 | 0.225 |
| ORN->LN | 1.36e+04 | 1.36e+04 | 7.79e+03 | 0.0802 | 0.0671 | 0.221 |
| PN->ORN | 203 | 203 | 2.4e+04 | 0.00921 | 0.0104 | 0.127 |
| PN->PN | 1.85e+04 | 1.85e+04 | 7.1e+03 | 0.319 | 0.294 | 0.126 |
| PN->LN | 7.4e+04 | 7.4e+04 | 4.56e+03 | 0.336 | 0.332 | 0.129 |
| PN->KC | 1.41e+05 | 1.41e+05 | 5.53e+04 | 0.654 | 0.662 | 0.127 |
| PN->APL | 2e+03 | 2e+03 | 17 | 0.0339 | 0.0339 | 0.0935 |
| PN->MBON | 452 | 452 | 1.08e+03 | 0.0166 | 0.0158 | 0.137 |
| LN->ORN | 1.97e+04 | 1.97e+04 | 2.43e+04 | 0.985 | 0.983 | 0.124 |
| LN->PN | 9.6e+04 | 9.6e+04 | 7.16e+03 | 0.507 | 0.52 | 0.124 |
| LN->LN | 1.35e+05 | 1.35e+05 | 4.35e+03 | 0.584 | 0.602 | 0.123 |
| KC->KC | 5.33e+03 | 5.33e+03 | 2.11e+05 | 0.0302 | 0.0293 | 0.502 |
| KC->APL | 5.63e+04 | 5.63e+04 | 89.5 | 0.95 | 0.95 | 0.582 |
| KC->MBON | 5.52e+04 | 5.52e+04 | 3.95e+03 | 0.534 | 0.533 | 0.505 |
| APL->PN | 1.73e+03 | 1.73e+03 | 32.5 | 0.00628 | 0.00516 | 0.000604 |
| APL->KC | 4.51e+04 | 4.51e+04 | 312 | 0.316 | 0.309 | 0.000758 |
| APL->MBON | 865 | 865 | 0 | 0.0088 | 0.00814 | 0 |
| MBON->PN | 301 | 301 | 1.23e+03 | 0.00911 | 0.00623 | 0.022 |
| MBON->KC | 13 | 13 | 1e+04 | 5.57e-05 | 5.93e-05 | 0.0228 |
| MBON->APL | 964 | 964 | 0 | 0.0163 | 0.0163 | 0 |
| MBON->MBON | 4.51e+03 | 4.51e+03 | 144 | 0.441 | 0.441 | 0.0212 |

### Effective gain per role block (median over seeds)

Calibrated gain of the post role x mean block input per post neuron (raw synapses for `none` and `bcd`; input share for `a` and `abcd`). The divisive normalisation of KC input is not included.

| config | wiring | ORN->PN | LN->PN | PN->PN | ORN->LN | PN->LN | LN->LN | PN->KC | APL->KC | KC->APL | KC->MBON |
|---|---|---|---|---|---|---|---|---|---|---|---|
| none | real | 0.473 | 1.1 | 0.213 | 0.0222 | 0.121 | 0.221 | 0.531 | 0.17 | 430 | 27.3 |
| none | shuffled | 0.471 | 1.1 | 0.212 | 0.0331 | 0.181 | 0.328 | 1.73 | 0.554 | 132 | 30.8 |
| none | random | 1.01 | 0.575 | 0.588 | 2.18 | 1.29 | 1.26 | 2.27 | 0.0135 | 5.26e+08 | 6.97 |
| a | real | 3.65 | 11.7 | 7.35 | 0.0411 | 0.172 | 0.299 | 0.267 | 0.129 | 538 | 4.65 |
| a | shuffled | 5.9 | 17.5 | 9.86 | 0.0398 | 0.196 | 0.357 | 0.252 | 0.118 | 144 | 5.53 |
| a | random | 3.83 | 2.13 | 2.13 | 1.93 | 1.11 | 1.09 | 1.64 | 0.0101 | 3.61e+08 | 5.08 |
| bcd | real | 0.197 | 0.459 | 0.0885 | 0.0257 | 0.14 | 0.255 | 2.03 | 0.651 | 7.08 | 12.3 |
| bcd | shuffled | 0.21 | 0.49 | 0.0945 | 0.0405 | 0.221 | 0.402 | 3.44 | 1.1 | 22.3 | 19.1 |
| bcd | random | 1.07 | 0.598 | 0.616 | 2.17 | 1.29 | 1.25 | 0.0614 | 0.00035 | 3.87e+04 | 7.49 |
| abcd | real | 3.82 | 12.3 | 7.7 | 0.0407 | 0.17 | 0.296 | 0.257 | 0.124 | 63.4 | 4.49 |
| abcd | shuffled | 5.59 | 16.6 | 9.37 | 0.04 | 0.197 | 0.36 | 0.257 | 0.12 | 34.7 | 5.63 |
| abcd | random | 3.54 | 1.96 | 1.96 | 2.02 | 1.16 | 1.13 | 1.33 | 0.00818 | 4.03e+05 | 1.86 |

### How alike do 20 unrelated devices look? (mean pairwise cosine, mean over seeds)

glomeruli: the input drive itself. PN: PN rates. KC: the KC signal the config's readout uses. PN active: share of PNs with rate > 0.001.

| config | wiring | glomeruli | PN | KC | PN active | n seeds |
|---|---|---|---|---|---|---|
| none | real | 0.16 | 0.48 | 0.19 | 0.70 | 30 |
| none | shuffled | 0.16 | 0.87 | 0.43 | 0.87 | 30 |
| none | random | 0.16 | 0.33 | 0.24 | 0.40 | 30 |
| a | real | 0.16 | 0.86 | 0.15 | 0.68 | 30 |
| a | shuffled | 0.16 | 0.98 | 0.26 | 0.81 | 30 |
| a | random | 0.16 | 0.46 | 0.21 | 0.47 | 30 |
| bcd | real | 0.16 | 0.51 | 0.26 | 0.79 | 30 |
| bcd | shuffled | 0.16 | 0.82 | 0.54 | 0.84 | 30 |
| bcd | random | 0.16 | 0.34 | 0.26 | 0.47 | 30 |
| abcd | real | 0.16 | 0.89 | 0.25 | 0.75 | 30 |
| abcd | shuffled | 0.16 | 0.98 | 0.86 | 0.85 | 30 |
| abcd | random | 0.16 | 0.66 | 0.45 | 0.63 | 30 |
| abcd_nts | real | 0.16 | 0.89 | 0.25 | 0.75 | 30 |
| abcd_nts | shuffled | 0.16 | 1.00 | 0.99 | 0.87 | 30 |
| abcd_nts | random | 0.16 | 0.57 | 0.42 | 0.58 | 30 |
| abcd_orig | real | 0.16 | 0.89 | 0.25 | 0.75 | 30 |
| abcd_orig | shuffled | 0.16 | 0.96 | 0.79 | 0.77 | 30 |
| abcd_orig | random | 0.16 | 0.55 | 0.45 | 0.51 | 30 |
