# Independent refuter audit: learned_nose CONFIRM (FlyNose vs. 256-step ANN)

Scope: archived outputs in `../confirm/` (committed in `cba66a6`), prereg `39eb212`, lock `1125054`. No training, no FlyNose simulation, no rerun of `confirm.py`, no method selection. The only computation beyond reading files is CPU regeneration of the deterministic test-episode generator to check input hashes and probe the task design. Scripts: `reconstruct.py` (numpy, raw rows only) and `leakage_probe.py`. Their outputs are `reconstruct.json`, `per_chemical.json` and `leakage_probe.json`.

## Verdict for Board and film

**The CONFIRMED label is arithmetically and procedurally sound. Its meaning is narrower than "the connectome beats a learned network".** The task gives a large advantage, by construction, to any representation that already pools ORNs by glomerulus. The connectome does that, the controls do not, and the generator defines glomeruli from the same connectome annotation. This is not label leakage. It is an inductive-bias confound, and the headline has to name it.

Safe headline: *"On 55 held-out chemicals, the fly's antennal-lobe wiring, with no training, identified odors at 94.2%. A small network trained from scratch on 256 episodes reached 86.4% (+7.8 pp, 95% CI +4.0 to +12.2). Scrambling the wiring dropped it to chance. Simply averaging each receptor type beat both (98.6%)."*

Do not say: that the connectome beats deep learning, ANNs, or "AI"; that this is a test on chemicals unknown to the team; or that the rewired/random gap shows anything beyond "the wiring pools ORNs by receptor type".

## What I checked

| Check | Result |
|---|---|
| `SHA256SUMS` in `confirm/` | all 6 OK |
| Lock: committed file hashes at `1125054` equal `CONFIRM_LOCK.json`, lock sha `dd03edfb…5a53` equals `STARTED`/`run.json` | yes |
| Only `CONFIRM_LOCK.json` changed between prereg and lock | yes |
| Top-1 recomputed from the `odor == predicted` strings (not the `correct` column), all 7 arms | equal to summary: 7912 / 7258 / 725 / 738 / 8281 / 731 / 1106 of 8,400 |
| Pairing: every arm on identical (seed, episode, query, truth) | yes, 8,400 keys |
| Prereg crossed bootstrap (seed × episode × chemical, 2,500, `SeedSequence([639500,2500])`) re-implemented from raw rows | all 8 contrast CIs equal the summary to 0.0 |
| Primary CI with another bootstrap seed | +3.90 to +11.87 |
| Primary CI with episode × chemical clustering only | +4.22 to +11.62 |
| Primary CI with chemical clustering only | +4.91 to +10.98 |
| Per chemical (primary contrast) | FlyNose better on 42/55, ANN better on 9, tied on 4; sign test p ≈ 3e-6; median +5.4 pp |
| Dropping the 3 chemicals with the largest FlyNose gains | +5.75 pp (not driven by outliers) |
| Per seed | +6.7 to +10.6 pp, all positive |
| Test episodes regenerated from `E.source(CONFIRM)` | 100/100 hashes equal `test_inputs.sha256`, so the reserved pool really was used (this also answers the rehearsal's coincidental 8,281) |
| FlyNose calibration data | random synthetic `cal:` adverts seeded by `10000+seed`. No Hallem or test data. |
| CPU/GPU parity (archived) | 0 top-1 and 0 truth-rank mismatches of 25,200; 2 lower-rank float32 near-ties; max cosine diff 1.1e-6. Primary rows use GPU choices, which are numerically identical at top-1. |

## Leakage and confound findings

1. **No label leakage found.** Choices come from cosine nearest reference. The runner asserts invariance to relabelling. Every ANN weight is frozen before `E.source(CONFIRM)` is called. Training inputs are byte-identical to DEV. Test hashes are disjoint from training. No fitted readout exists.
2. **Glomerular group identity is built into both the task and the winning architecture. This is the major caveat.** `E.input_index` takes the ORN→glomerulus map from the connectome pack's `metadata["glomerulus"]`. The generator then gives the reference and the query of every odor **disjoint ORN halves within each glomerulus**. In all 100 episodes, zero reference/query pairs share an active ORN, so raw-ORN cosine is exactly 0 and identity can be recovered only by pooling within glomeruli. In the connectome, 86.6% of ORN→PN synapses are same-glomerulus. In degree-rewired wiring it is 1.8–2.1%, and in random wiring 0.7–1.5%. So:
   - `connectome − rewired/random` (+85 pp) is close to guaranteed by construction. It shows that the wiring pools ORNs by glomerulus. It does not show any finer property of the connectome.
   - `connectome − ANN` is a contest between a model that is handed the pooling map and a model that must learn it, through 1,134 inputs (591 of them always zero), from 256 episodes over 35 chemicals. `class_mean`, which is the pooling map with nothing else, beats FlyNose by +4.4 pp. Everything after pooling in FlyNose therefore costs accuracy on this task.
3. **Chemically near-identical views.** No identical rows within the reserved pool (max within-pool cosine 0.989). No test chemical has cosine ≥ 0.99 to a training chemical (max 0.986). Two test chemicals are stereoisomers of training chemicals (same InChIKey skeleton): `ZCHHRLHTBGRGOT-PLNGDYQASA` ↔ `…-SNAWJCMRSA` (receptor cosine 0.944), and `GLZPCOQZEFWAFX-YFHOEESVSA` ↔ `…-JXMROGBWSA` (0.963). "The ANN never saw these chemicals" is literally true, but it saw their E/Z or geometric twins. This can only help the ANN, so it works against the headline. On the first pair the ANN beat FlyNose by +11.7 pp, the second-largest ANN gain of the 55. Disclose it. It does not threaten the verdict.
4. **Data selection.** The 55/55 DEV/reserved pools and the 35/20 hash split are fixed by rule and predate this study. The 256-step checkpoint was declared in the DEV protocol before scoring. In DEV the ANN peaked at 1,024 steps (80.9%) and fell at 4,096 (75.1%), never reaching FlyNose (87.8%), so the 256-step freeze did not cherry-pick a weak ANN within the explored budgets. The ANN is untuned (one lr, one width, no bias, no augmentation). Tuned or larger models were not tested and stay out of scope, as the prereg says.
5. **Known pool.** FlyNose's accuracy on this pool was already known (95.03% in `olfactory_reliability`). Only the ANN contrast and the draws are new. `CONFIRM.md` discloses this correctly.
6. **Minor.** The permuted control is slightly above chance (+4.5 pp, disclosed). Random wiring has about 1/3 of the connectome's ORN→PN synapses (13k vs. 41k) because only total synapses are matched. That does not change point 2. `class_mean` is computed once per episode and copied across 7 seeds, which is correct because it has no seed, so seed resampling adds nothing for that arm.

## What reaches the headline, and what cannot

- **Can:** the CONFIRMED label under the preregistered rule; 94.19% vs. 86.40%, +7.79 pp [+4.02, +12.17]; the robustness above; untrained wiring vs. a small network trained from scratch at a fixed budget; "receptor-type averaging beats both".
- **Must accompany it:** the task requires pooling ORNs by glomerulus, the connectome encodes that pooling, and the ANN has to learn it.
- **Cannot:** any claim about architectures, tuned networks, larger budgets, or "AI"; any claim that connectome topology beyond glomerular convergence matters (the controls cannot separate the two); calling the chemicals unseen by the team; calling them unrelated to training (two stereoisomer twins).

Overall: **CONFIRMED stands. Headline scope: narrow, with the glomerular-pooling confound stated.**
