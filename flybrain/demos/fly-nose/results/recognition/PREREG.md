# Recognition test: pre-registration (written and committed before any real run)

Question: after ONE noisy look at a phone's Bluetooth advert, can the fly circuit pick that phone
out of a crowd of noisy adverts better than shuffled/random wiring and a plain matcher?

Code: `src/fly_nose/recognition.py`, run once as `uv run fly-nose-recognition`. Output: `trials.csv`
(one row per trial x method) and `summary.md` in this folder. No setting below changes after the
run. A crash-only smoke run (`--trials 2`, written to a scratch folder) is allowed before the real run.

## Devices and noise
- A device is 5 fields: manufacturer, service UUID, local name, tx-power level, appearance (model).
  Each field is a token, e.g. `svc:1a2b`. Values come from pools: manufacturer 1 of 8 (Apple
  `mfr:004c` 50% of the time), service 1 of 40, name random, tx 1 of 6, appearance 1 of 12.
- Every advert seen (the one learning advert and every candidate) is noisy, independently per
  field: dropped with p = 0.3, else replaced by a fresh random value with p = 0.2 (rotating
  fields), else kept. At least one field is always kept (redraw if all dropped).
- Loudness: target candidate at uniform -85..-70 dBm; every decoy at uniform -60..-50 dBm
  (decoys are louder). The learning advert is at -60 dBm.

## Trial
- One target device; learn from ONE noisy advert of it.
- K = 10 candidates: one fresh noisy advert of the target and 9 decoys, each one fresh noisy
  advert of its own device: 3 same-model decoys (share the target's manufacturer AND appearance),
  3 same-manufacturer decoys (share manufacturer only), 3 unrelated devices.
- Each method scores the 10 candidates and picks the highest; ties broken uniformly at random
  (fixed RNG per trial, same for every method).

## Methods (same inputs: the learning advert and the 10 candidate adverts, tokens + RSSI)
- `connectome`, `rewired`, `random`: FlyNose for that variant, `learn([advert])`, score =
  `approach` (MBON-weighted Kenyon-cell cosine). Network seeds 0, 1, 2 (each seed sees its own
  trials); the nose model and calibration are unchanged from the committed code.
- `match`: nearest neighbour on the raw fields, score = number of fields present in both with the
  same value (Hamming-style match count). Ignores RSSI.
- `jaccard`: |tokens in both| / |tokens in either|. Ignores RSSI.
- `chance`: uniform random pick (reported for scale only).

## Seeds and counts
- Trial seeds 20000 + i (the selftest used 0..2 and its own streams; the search sim used
  100+ and 5000+). 300 trials per network seed, 3 network seeds = 900 trials per method.
  Baselines are scored on exactly the same 900 trials.

## Metrics
- Primary: top-1 accuracy (picked the target) with Wilson 95% CI.
- Secondary: mean reciprocal rank of the target; for nose variants only, the margin = target
  score minus best decoy score (methods' scores are not on one scale, so no cross-method margin).

## Comparisons (paired, per trial)
- connectome - rewired, connectome - random, connectome - match, connectome - jaccard,
  match - jaccard: difference in top-1 accuracy with a 95% bootstrap CI over trials
  (5000 resamples) and an exact McNemar test on the discordant pairs.
- Primary claims, decided by the CI excluding 0: (1) connectome beats rewired;
  (2) connectome beats the better of match / jaccard (chosen by the result, so reported with
  both). Everything else is descriptive.
