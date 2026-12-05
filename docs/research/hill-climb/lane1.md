# Hill-climb lane 1: selftest metric and recognition map (DEV only)

Script: `flybrain/demos/fly-nose/results/hill-climb/lane1.py`; raw per-seed values:
`results/hill-climb/lane1_seeds.csv`. DEV control seeds 61000-61029 (calibration 71000-71029),
trial streams 610000+s and 615000+s. Same code, calibration and inputs for every variant.
CONFIRM (63000+) not touched. 30 seeds x 3 variants; paired per-seed differences, bootstrap 95% CI
over seeds (5000 resamples). Run took 886 s (Mac load average ~280 from other agents).

## H1. Real wiring separates target from decoys better (selftest metric)

Target/decoy approach ratio, 10 targets x 40 random decoys per seed.

| metric | real | shuffled | random | real - shuffled (CI) | real - random (CI) |
|---|---|---|---|---|---|
| T/D, matched loudness | 4.86 | 2.43 | 4.06 | +2.43 (+2.23, +2.64) | +0.80 (+0.61, +1.01) |
| T/D, decoys 10 dB louder | 4.26 | 2.43 | 3.12 | +1.83 (+1.66, +2.01) | +1.14 (+0.95, +1.34) |
| T/D, decoys 20 dB louder | 4.23 | 2.43 | 3.08 | +1.81 (+1.64, +1.98) | +1.16 (+0.95, +1.36) |
| mean decoy approach (lower = better) | 0.221 | 0.417 | 0.254 | -0.197 (-0.208, -0.185) | -0.034 (-0.046, -0.023) |

Verdict: real beats BOTH on this metric, clearly. BUT see H2. The ratio rises mainly because the
real wiring gives every non-target a lower score (decoy approach 0.22 vs 0.42 shuffled). It
does not say the target is ranked above the decoys more often, which is what a nose needs.

## H2. That separation turns into better picking (recognition accuracy, 10 candidates)

Top-1 accuracy (ties split), 25 trials per cell per seed, decoys `gap` dB louder than the target.
Noise: none; mild = 10% dropped / 5% changed fields; full = 30% / 20% (the recognition test's).

| noise | gap dB | real | shuffled | random | real - shuffled (CI) | real - random (CI) |
|---|---|---|---|---|---|---|
| none | 0 | 0.991 | 1.000 | 0.904 | -0.009 (-0.017, -0.003) | +0.087 (+0.056, +0.119) |
| none | 5 | 0.971 | 1.000 | 0.749 | -0.029 (-0.049, -0.015) | +0.221 (+0.169, +0.273) |
| none | 10 | 0.947 | 1.000 | 0.603 | -0.053 (-0.069, -0.039) | +0.344 (+0.295, +0.395) |
| none | 20 | 0.964 | 1.000 | 0.569 | -0.036 (-0.049, -0.023) | +0.395 (+0.340, +0.451) |
| mild | 0 | 0.719 | 0.789 | 0.709 | -0.071 (-0.096, -0.045) | +0.009 (-0.025, +0.043) |
| mild | 5 | 0.660 | 0.748 | 0.509 | -0.088 (-0.115, -0.061) | +0.151 (+0.108, +0.191) |
| mild | 10 | 0.660 | 0.747 | 0.433 | -0.087 (-0.120, -0.053) | +0.227 (+0.177, +0.275) |
| mild | 20 | 0.676 | 0.745 | 0.397 | -0.069 (-0.097, -0.041) | +0.279 (+0.228, +0.329) |
| full | 0 | 0.339 | 0.361 | 0.360 | -0.022 (-0.057, +0.014) | -0.021 (-0.053, +0.012) |
| full | 5 | 0.288 | 0.341 | 0.269 | -0.053 (-0.083, -0.023) | +0.019 (-0.015, +0.053) |
| full | 10 | 0.308 | 0.381 | 0.196 | -0.073 (-0.101, -0.044) | +0.112 (+0.061, +0.159) |
| full | 20 | 0.301 | 0.386 | 0.169 | -0.085 (-0.118, -0.053) | +0.132 (+0.091, +0.172) |

Verdict: LOSS. In no cell does real beat shuffled; shuffled is better in 11 of 12 (CI clear of 0),
and the last is a tie. Real beats random once decoys are louder, so loudness robustness is
where the real wiring beats random, not where it beats shuffled.

## H3. Target-decoy margin (target score minus best decoy score)

| noise | gap dB | real | shuffled | random | real - shuffled (CI) | real - random (CI) |
|---|---|---|---|---|---|---|
| none | 0 | 0.303 | 0.290 | 0.130 | +0.013 (-0.002, +0.028) | +0.172 (+0.154, +0.191) |
| none | 5 | 0.311 | 0.296 | 0.075 | +0.015 (+0.001, +0.030) | +0.235 (+0.212, +0.258) |
| none | 10 | 0.293 | 0.290 | 0.029 | +0.003 (-0.013, +0.019) | +0.264 (+0.241, +0.286) |
| none | 20 | 0.304 | 0.288 | 0.016 | +0.016 (+0.005, +0.027) | +0.288 (+0.266, +0.314) |
| mild / full | all | | | | real < shuffled in all 8 cells, CI clear of 0 | |

Verdict: no usable win. Clean inputs only, the mean margin edge over shuffled is tiny
(+0.003 to +0.016), and it is clear of 0 in just 2 of 4 gaps (5 and 20, not 0 or 10), which is
what noise across 12 cells looks like. In those same cells real picks the target LESS often than
shuffled (H2), so the mean margin is carried by a few large wins. Not a candidate.

## Lane 1 conclusion

Only one result clears both controls: the selftest target/decoy RATIO (H1), and the lower decoy
score behind it. It does not turn into better recognition: on every accuracy cell, shuffled
wiring is as good or better. I do not recommend a CONFIRM run on the ratio as a "real wiring
advantage", because the ratio rewards scoring every non-target low, not ranking the target
first. If a confirm is wanted anyway, the honest claim is narrow: "the real wiring gives
non-target adverts lower match scores than shuffled or random wiring (decoy approach 0.22 vs
0.42 / 0.25)". A PREREG draft for that is in the report to the orchestrator; nothing runs on
CONFIRM without their decision.

## CONFIRM result for H1 (prereg 2d00af9, run once, 429c259)

Seeds 63000-63029. tdr real 4.808 / shuffled 2.471 / random 4.227; real - shuffled +2.337
(+2.104, +2.586), real - random +0.581 (+0.300, +0.864): PASS. tdr_hi 4.153 / 2.468 / 3.194:
PASS. Independent recompute by orchestrator 8e matched. Contradiction stays attached: real wiring
does not pick the target more often (a675fbe; H2 above).

## Lane 1b (DEV seeds 61000-61029, stream 616000+s; `lane1b.py`, raw `lane1b_candidates.csv`)

Recognition-style trials, noise mild/full x gap 0/10 dB, 25 per cell per seed: 3000 target
views and 27000 decoy views per variant. (Seeds 61020-61029 overlap lane 3's replication pool; this
lane tunes nothing for lane 3.)

### H4. Why a higher ratio but no better ranking? Suspect: ORN count per glomerulus

| | real | shuffled | random |
|---|---|---|---|
| target score mean (sd) | 0.566 (0.298) | 0.690 (0.198) | 0.478 (0.191) |
| decoy score mean (sd) | 0.297 (0.217) | 0.495 (0.129) | 0.333 (0.169) |
| d' (gap / pooled sd) | 1.03 | 1.17 | 0.80 |
| target sd at a fixed number of shared fields (1-3) | 0.22-0.23 | 0.12 | 0.13-0.14 |
| corr(residual target score, ORNs in shared glomeruli) | +0.02 | -0.03 | +0.11 |

Per seed, d' real - shuffled -0.145 (-0.188, -0.104); real - random +0.221 (+0.169, +0.273).

Verdict: the real wiring opens the biggest mean gap between target and decoys (hence the ratio),
but its scores are about twice as spread out at the same amount of shared evidence, so the
target-vs-decoy overlap is larger than shuffled's (d' 1.03 vs 1.17). The ORN-count suspect is
NOT supported: once the number of shared fields is known, the number of ORNs in the shared
glomeruli explains nothing more (correlation +0.02). Which glomeruli carry the shared fields
matters more in the real wiring, but not through ORN count. Untested next suspect: sensitivity
to loudness (target views are at -80..-70 dBm, the learning advert at -60).

### H5. Present/absent detection with a threshold fixed on DEV

Threshold per variant chosen on 61000-61014 (max balanced accuracy), applied unchanged to
61015-61029; paired per seed over the 15 test seeds.

| | real | shuffled | random | real - shuffled (CI) | real - random (CI) |
|---|---|---|---|---|---|
| threshold | 0.390 | 0.630 | 0.450 | | |
| balanced accuracy | 0.706 | 0.739 | 0.657 | -0.033 (-0.042, -0.025) | +0.049 (+0.028, +0.069) |
| AUC | 0.760 | 0.795 | 0.714 | -0.036 (-0.046, -0.025) | +0.046 (+0.025, +0.067) |

Verdict: LOSS against shuffled. Detection does not favour the real wiring either; it beats
random only. No candidate from lane 1b.

### Refuter verdict on the tdr CONFIRM (via orchestrator 8e): HOLDS, narrowly

No process break (prereg before run, pool untouched, code unchanged, rule applied as written).
Weaknesses to carry: (1) real vs random is fragile: random fires more KCs (0.118 vs 0.109), and
after dividing decoy score by active fraction the CI includes 0; real vs shuffled survives every
normalisation. (2) tgt is exactly 1.0 in all 90 rows, so the ratio is just 1/decoy. (3) Beating
the role shuffle is close to true by construction when stimuli are defined per glomerulus.
(4) One real network; the CI covers stimuli and control draws only.
Honest wording: "real wiring gives unrelated adverts lower match scores than role-shuffled wiring
(robust) and slightly lower than random (not clearly beyond random's higher KC activity); it does
not show better recognition."
