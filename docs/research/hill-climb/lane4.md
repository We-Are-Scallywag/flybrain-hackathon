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
