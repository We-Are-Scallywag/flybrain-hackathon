# Hill-climb lane 3: model fixes from the outside review (DEV only)

Dec 5 2026, 2:15-2:35 PM PT. Branch `hill-climb-lane3`. DEV seeds only (SEEDS.md): control seeds
61000-61019, trial seeds 610000 + (seed-61000)*100 + 0..99, ORN-noise seed trial_base+99.
No CONFIRM seeds, no PREREG, no claims. Everything below is exploratory DEV evidence.

## Model changes (all flag-gated, all variants share them; default `lane3=None` = old model)

`FlyNose(pack, seed, lane3={...})`:

1. `split_apl: True` (review issue a). Before: the PN divisive normalisation multiplied the whole
   KC input, so APL->KC inhibition (and any other KC input) was scaled too. After: only the PN->KC
   part (`W[KC, PN] @ r[PN]`) is scaled; APL->KC inhibition is left alone. Calibration unchanged.
2. `encoding: "orn_norm"` (review issue b, normalising version). Each ORN gets its glomerulus's
   concentration divided by that glomerulus's ORN count (5-66), so every glomerulus sends the same
   total drive.
3. `encoding: "orn_noise"` (review issue b, principled version). Each ORN samples its own noisy
   copy of each advert: RSSI + N(0, 6 dB) per ORN, and each token is detected by each ORN
   independently with p = 0.7. Real ORN->PN convergence can then average the noise. The noise is
   also on during calibration (same routine for every variant). Seeded per control seed; caveat:
   the number of calibration runs differs slightly between variants (theta bisection), so the
   noise draws are not identical across variants, only identically distributed.

Code: `flybrain/demos/fly-nose/src/fly_nose/model.py`, `encoder.py` (`orn_drive_lane3`).
Scripts: `flybrain/demos/fly-nose/results/hill-climb/lane3/run_lane3.py`, `analyse_lane3.py`.

## Evaluation

Per control seed and variant (connectome / rewired = shuffled / random), same code and inputs:
- selftest: 5 targets x 20 decoys. `tdr` target/decoy approach ratio at matched loudness (-60 dBm);
  `tdr_hi` target at -70 vs decoys at -50 dBm (20 dB louder); `dec` mean decoy approach.
- recognition top-1 (recognition.py's `make_trial` / `evaluate`, K = 10): `rec_hi` = the
  recognition test's noise regime (P_DROP 0.3, P_CHANGE 0.2), 40 trials; `rec_lo` = lower noise
  (P_DROP 0.1, P_CHANGE 0.05), 40 other trials.
Paired per-seed differences, bootstrap 95% CI (5000 resamples).

## Hypotheses and results

16 control seeds (61000-61003, 61005-61008, 61010-61013, 61015-61018; runs stopped at 2:30 PM PT
for the deadline). Full tables: `flybrain/demos/fly-nose/results/hill-climb/lane3/summary.md`,
raw rows `rows.jsonl`. Real minus shuffled / real minus random, bootstrap 95% CI:

| config | hypothesis | rec_hi (test noise) | rec_lo (low noise) | verdict on DEV |
|---|---|---|---|---|
| base | reference | -10.5 (-14.1,-6.9) / +17.0 (+12.8,+21.4) | -14.7 (-17.8,-11.9) / +33.1 (+26.6,+38.8) | loses to shuffled |
| split_apl | (a) APL inhibition not scaled by PN norm helps real wiring | -5.5 (-9.2,-1.7) / +17.5 | -10.5 (-13.6,-7.5) / +32.0 | LOSS: gap to shuffled shrinks, still negative |
| orn_norm | (b) dividing by ORN count | -17.3 (-22.2,-12.7) / +6.1 | -26.7 (-30.9,-22.3) / +25.9 | LOSS: worse than base |
| orn_noise | (b) per-ORN noise, convergence averages it | +0.5 (-3.4,+4.2) / +17.0 | +8.6 (+3.8,+13.4) / +32.8 | WIN at low noise vs both; tie at test noise |
| split+orn_noise | (a)+(b) together | +4.2 (+0.2,+8.3) / +17.3 (+11.2,+23.1) | +14.7 (+9.8,+19.1) / +35.2 (+29.7,+40.3) | WIN vs both in both regimes (DEV) |

(values in percentage points of top-1 accuracy; 40 trials per seed per regime.)

Selftest: real beats both controls on target/decoy ratio at matched loudness and with decoys
20 dB louder in every config, including base (e.g. split+orn_noise tdr_hi real 4.21 vs shuffled
1.81 vs random 2.47). Decoy approach is lower for real than shuffled everywhere; vs random it is
lower or tied.

Reading: under orn_noise the shuffled control drops from ~78% to ~51% on low-noise recognition
while real stays at 60-66%: shuffling ORN->PN destroys same-glomerulus convergence, so the
per-ORN noise is no longer averaged. That is the mechanism the review pointed at. Caveats: DEV
only, 16 seeds, 40 trials per regime; the noise level (6 dB, p_detect 0.7) was picked once, not
swept; noise draws are identically distributed but not identical across variants; the
token-overlap matcher (59.2% in the old test) was not re-run here. Candidate for a PREREG:
split+orn_noise, recognition top-1, both regimes.
