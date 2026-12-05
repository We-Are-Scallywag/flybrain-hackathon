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
