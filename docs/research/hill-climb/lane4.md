# Lane 4: tasks the olfactory circuit is built for (DEV only)

Written before any run, 2:22 PM PT Dec 5 2026. Module: `flybrain/demos/fly-nose/src/fly_nose/tasks_olf.py`.
Seeds: control/network 61000-61099 (DEV; as many as runtime allows), trial seed 610000+(seed-61000)*100+40 (DEV).
Variants connectome / rewired / random: same code, calibration and windows (windows depend on the trial seed only).
Devices have 5 fields (mfr, model, uuid, name, svc); every presented advert drops one random field; RSSI -60 +/- 3 dB.
Learn = full target advert at -60 dBm. Score = `approach`.

Pre-declared metric per task (mean over 8 targets per seed of ROC AUC, 12 present vs 12 absent windows):
- H1 fine discrimination. Present = target; absent = decoy sharing k of 5 fields. PRIMARY k=3. (k=1,2,4 reported as the similarity sweep, not as separate claims.)
- H2 mixture. Present = target + unrelated decoy at +d dB; absent = non-target + decoy at +d dB. PRIMARY d=+10. (0, +20 reported as the sweep.)
- H3 background. Crowd of n unrelated devices at -85..-55 dBm. Score = approach(crowd + X) - approach(crowd). X = target vs X = new non-target. PRIMARY n=8. (n=4 reported.)

Baseline for each: Jaccard of window token set vs target token set (same differencing in H3).
Test: paired per-seed differences connectome-rewired and connectome-random, bootstrap 95% CI (10k resamples) over seeds. "Win" = both CIs above zero on the PRIMARY condition. DEV only, not a claim.

## Results

Run 2:17-2:30 PM PT. Stopped at the deadline with 17 of 20 seeds (61005, 61010, 61015 unfinished; cut by clock, not by result). Raw rows: `flybrain/demos/fly-nose/results/hill-climb/lane4/trials*.jsonl`; table from `analyze.py` (summary.md there). AUC mean over seeds; diffs paired per seed, bootstrap 95% CI.

| cond | real | shuffled | random | Jaccard | real-shuffled (95% CI) | real-random (95% CI) |
|---|---|---|---|---|---|---|
| T1_k1 | 0.951 | 0.983 | 0.999 | 1.000 | -0.031 [-0.037, -0.025] | -0.048 [-0.054, -0.041] |
| T1_k2 | 0.921 | 0.969 | 0.992 | 1.000 | -0.048 [-0.058, -0.038] | -0.070 [-0.083, -0.058] |
| **T1_k3** | 0.859 | 0.925 | 0.963 | 1.000 | -0.066 [-0.079, -0.054] | -0.104 [-0.120, -0.088] |
| T1_k4 | 0.740 | 0.810 | 0.836 | 0.898 | -0.070 [-0.085, -0.059] | -0.097 [-0.110, -0.084] |
| T2_db0 | 0.888 | 0.923 | 0.985 | 1.000 | -0.035 [-0.044, -0.026] | -0.097 [-0.107, -0.087] |
| **T2_db10** | 0.856 | 0.889 | 0.986 | 1.000 | -0.033 [-0.051, -0.014] | -0.130 [-0.142, -0.117] |
| T2_db20 | 0.854 | 0.896 | 0.988 | 1.000 | -0.042 [-0.059, -0.027] | -0.133 [-0.148, -0.119] |
| T3_n4 | 0.837 | 0.952 | 0.869 | 1.000 | -0.115 [-0.135, -0.096] | -0.033 [-0.058, -0.007] |
| **T3_n8** | 0.729 | 0.935 | 0.779 | 1.000 | -0.206 [-0.229, -0.182] | -0.050 [-0.074, -0.027] |

- H1 (k=3 primary): LOSS. Real is worst at every similarity level.
- H2 (+10 dB primary): LOSS. Real worst at every loudness ratio.
- H3 (n=8 primary): LOSS. Real worst at both crowd sizes.
- Jaccard token overlap beats every circuit variant on every condition.
- Note: the selftest's same-maker ratio favoured real (2.48 vs 2.16/2.18), but a ratio of mean approach is not a rank metric; on AUC, real wiring separates similar smells worse.
