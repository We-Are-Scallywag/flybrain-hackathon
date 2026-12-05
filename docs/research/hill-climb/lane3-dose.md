# Hill-climb lane 3, part 2: replication, five configs, noise dose-response (DEV only)

Dec 5 2026, 2:36-2:58 PM PT, orchestrator, run on epyc01-dev. DEV seeds only (SEEDS.md). No
CONFIRM seed touched, no claim. Scripts in `flybrain/demos/fly-nose/results/hill-climb/lane3/`:
`run_lane3.py` (unchanged), `run_dose.py`, `run_glommatch.py`, `analyse_lane3.py`. Raw rows:
`rows_rep_61020-61049.jsonl`, `rows_dose_61050-61079.jsonl`, `rows_matchers_61020-61049.jsonl`;
all tables: `summary_rep_dose.md`. Same protocol as lane3.md: 40 recognition trials per seed per
regime, 30 control seeds, paired per-seed differences, bootstrap 95% CI (5000 resamples).
Values are top-1 accuracy; differences in points.

## 1. Five configs on 30 fresh seeds (61020-61049)

| config | regime | real | shuffled | random | real - shuffled | real - random |
|---|---|---|---|---|---|---|
| base (original model) | test noise | 27.8 | 38.0 | 14.3 | -10.2 (-12.3, -8.0) | +13.5 (+10.4, +16.7) |
| base | low noise | 60.2 | 75.5 | 28.7 | -15.3 (-17.4, -13.2) | +31.4 (+28.0, +34.7) |
| split_apl | test noise | 32.1 | 38.1 | 19.3 | -6.0 (-7.9, -4.0) | +12.8 (+9.5, +16.1) |
| split_apl | low noise | 65.1 | 75.9 | 37.4 | -10.8 (-13.1, -8.5) | +27.7 (+24.2, +31.2) |
| orn_norm | test noise | 17.9 | 33.2 | 11.9 | -15.3 (-18.0, -12.8) | +6.0 (+3.4, +8.7) |
| orn_norm | low noise | 41.4 | 70.8 | 22.9 | -29.3 (-33.6, -25.3) | +18.5 (+13.3, +23.7) |
| orn_noise (6 dB, detect 0.7) | test noise | 24.9 | 26.2 | 15.9 | -1.2 (-4.0, +1.5) | +9.0 (+5.2, +12.6) |
| orn_noise | low noise | 56.9 | 52.5 | 28.9 | +4.4 (+0.2, +8.2) | +28.0 (+24.2, +31.9) |
| split_apl + orn_noise | test noise | 30.9 | 26.8 | 19.4 | +4.2 (+1.3, +6.9) | +11.5 (+8.3, +14.8) |
| split_apl + orn_noise | low noise | 64.2 | 51.7 | 34.8 | +12.4 (+9.2, +15.7) | +29.4 (+25.0, +33.2) |

Verdicts on DEV: base LOSS; split_apl alone LOSS; orn_norm LOSS (worse); orn_noise alone tie at
test noise, small win at low noise; both together WIN vs both controls in both regimes. Matches
lane3.md's 16 seeds and d8's audit on 61080-61099 (+5.0 / +14.9 vs shuffled).

Where the win comes from: real barely moves (27.8 -> 30.9, 60.2 -> 64.2). Shuffled falls
(38.0 -> 26.8, 75.5 -> 51.7). The best number in the table at test noise is still shuffled
wiring on the original model (38.0), above real with both fixes (30.9).

## 2. Dose-response on 30 other seeds (61050-61079), split_apl on throughout

Per-ORN loudness noise (detect fixed at 0.7):

| noise sd (dB) | test noise: real / shuffled / random | real - shuffled | low noise: real / shuffled / random | real - shuffled |
|---|---|---|---|---|
| 0 | 31.0 / 31.2 / 18.2 | -0.3 (-3.2, +2.5) | 66.6 / 61.3 / 31.8 | +5.2 (+2.5, +8.3) |
| 3 | 30.8 / 29.8 / 17.6 | +1.1 (-1.8, +4.1) | 67.2 / 57.9 / 32.5 | +9.3 (+6.2, +12.1) |
| 6 | 30.7 / 27.9 / 18.5 | +2.7 (+0.2, +5.6) | 66.2 / 53.2 / 33.4 | +13.1 (+9.7, +16.2) |
| 9 | 30.7 / 25.8 / 18.3 | +4.9 (+1.9, +7.8) | 65.3 / 46.1 / 32.9 | +19.3 (+15.6, +22.7) |
| 12 | 29.9 / 23.5 / 18.1 | +6.4 (+3.1, +9.8) | 65.3 / 41.5 / 33.8 | +23.8 (+20.3, +27.3) |

Per-ORN detection probability (loudness noise fixed at 6 dB):

| detect p | test noise: real / shuffled / random | real - shuffled | low noise: real / shuffled / random | real - shuffled |
|---|---|---|---|---|
| 1.0 | 31.9 / 34.8 / 19.2 | -2.9 (-6.2, +0.2) | 67.2 / 73.1 / 37.8 | -5.8 (-8.1, -3.7) |
| 0.85 | 31.3 / 30.8 / 18.2 | +0.5 (-2.3, +3.2) | 68.1 / 63.1 / 35.8 | +5.0 (+2.2, +7.7) |
| 0.7 | 30.7 / 27.9 / 18.5 | +2.7 (+0.2, +5.6) | 66.2 / 53.2 / 33.4 | +13.1 (+9.7, +16.2) |
| 0.55 | 29.7 / 24.1 / 17.2 | +5.7 (+2.7, +8.7) | 62.0 / 40.7 / 30.7 | +21.2 (+17.5, +24.8) |
| 0.4 | 29.0 / 21.0 / 16.6 | +8.0 (+5.0, +10.8) | 57.5 / 29.3 / 24.7 | +28.2 (+24.2, +32.2) |

Real minus random is +12 to +13 points (test) and +29 to +35 (low) at every level, CI clear of 0.

Reading: the advantage over shuffled grows steadily as each sensor cell gets noisier, on both
axes, and is absent or negative when every cell detects every token (p = 1.0: shuffled wins at
low noise). That is the dose-response the convergence mechanism predicts: real wiring pools
sister ORNs of one glomerulus onto the same PNs, so their independent errors average out; the
role shuffle mixes receptor types, so they do not. Real accuracy is nearly flat across the whole
sweep (robust to sensor noise); shuffled degrades. Missed detections matter more than loudness
jitter.

## 3. Plain matchers on the same trials (61020-61049, 6 dB, detect 0.7)

| method | test noise | low noise |
|---|---|---|
| glomerulus-average cosine on the same noisy per-ORN input (no circuit) | 53.9 | 91.6 |
| field match on the advert | 51.6 | 91.3 |
| token Jaccard on the advert | 58.7 | 94.9 |
| circuit, real wiring, both fixes | 30.9 | 64.2 |

Verdict: LOSS against simple matchers, by more than 20 points. Averaging ORNs per glomerulus and
comparing vectors does the same noise averaging without the rest of the circuit, and does it
better.

## What this would and would not support, if confirmed

Would support: "When every sensor cell hears its own noisy, lossy copy of an advert, the real
wiring keeps its recognition accuracy while role-shuffled wiring loses it, and real beats random
wiring throughout. The gap grows with sensor noise." This is the known ORN->PN convergence
effect, the same one Brett's lane confirmed on measured odour profiles, shown here on Bluetooth
adverts.

Would not support: that the fly circuit is a good phone recogniser (plain matchers win easily);
that real wiring improves on the original model's best variant in absolute terms (it does not);
that specific neuron-to-neuron pairings matter (the glomerulus-preserving shuffle is not run yet;
Brett's tied real); anything about steering. The per-ORN noise is a modelling choice made after
seeing losses; 6 dB and 30% missed packets are in the range of real Bluetooth reception but were
picked once, not measured. At 6 dB / 0.7 the test-noise margin is small (+2.7 to +5.0 across
three seed sets, lower CI +0.2 to +1.3).
