# Recognition test results (rules: PREREG.md)

900 trials per method (300 per network seed x 3), K = 10 candidates, chance = 10%. Run took 96s. Every trial in trials.csv.

| method | trials | top-1 accuracy (95% CI) | mean reciprocal rank | picked a same-model decoy | mean margin (nose only) |
|---|---|---|---|---|---|
| connectome | 900 | 27.0% (24.2-30.0) | 0.450 | 35.1% | -0.173 |
| rewired | 900 | 36.7% (33.6-39.9) | 0.536 | 31.8% | -0.058 |
| random | 900 | 16.3% (14.1-18.9) | 0.344 | 43.4% | -0.201 |
| match | 900 | 54.3% (51.1-57.6) | 0.635 | 27.1% | +nan |
| jaccard | 900 | 59.2% (56.0-62.4) | 0.709 | 23.6% | +nan |
| chance | 900 | 10.0% (8.2-12.1) | 0.182 | 31.6% | +nan |

## Paired per-trial differences in top-1 accuracy

| comparison | diff | 95% bootstrap CI | McNemar p |
|---|---|---|---|
| connectome - rewired | -9.7 pp | -12.9 to -6.4 | 3.28e-09 |
| connectome - random | +10.7 pp | +7.3 to +14.1 | 8.54e-10 |
| connectome - match | -27.3 pp | -30.7 to -23.9 | 4.4e-48 |
| connectome - jaccard | -32.2 pp | -35.8 to -28.7 | 2e-61 |
| match - jaccard | -4.9 pp | -7.2 to -2.6 | 4.61e-05 |
