# Completion-refuter review: held-out odor identity claim

Reviewer: independent completion-refuter (Claude Opus 5.5). Reviewed at `b37b5bc`. I did not rerun inference and made no model choices. I only read the archived predictions.

## Verdict

**The registered numerical endpoint survives. The claim that "fly wiring preserves odor identity" survives only in a narrow form: the reconstructed ORN→PN wiring is glomerulus-convergent. No team claim may say more than that.** No blocker for reporting it at that scope. Reporting it as a connectome-specific advantage, a win over conventional methods, or evidence for BLE, chemical sensing, robot or embodied behavior would be blocked.

## What I checked and confirmed

- The frozen inputs are unchanged since registration `8ad1168`. `git diff 8ad1168 HEAD` is empty for `experiment.py`, `data/` and `flybrain/demos/fly-nose/src`. The four prereg SHA-256 prefixes match: pack `9596f0404a6b`, `model.py` `572d580d9900`, `controls.py` `1ffba4eefab4`, `hallem_responses.csv` `f6aa10c3405e`.
- `confirm/SHA256SUMS` verifies. `olfactory_audit/verify.py confirm` imports no experiment module. Its output matched `olfactory_audit/confirm.json` exactly and gives `both_control_lower_bounds_positive: true`.
- The confirmation artifacts entered git once, in `ba40ddf`, and the evaluator refuses to overwrite them. From git alone I cannot rule out an earlier run that was never committed.
- **Leakage:** none found. Masks, noise, tie order and query permutation come only from the episode seed. `classify` sees features, not labels. `FlyNose._run` handles each column (stimulus) separately, with no normalization across the batch, so references and queries do not interact. Identical inputs across all 30 jobs are enforced by the digest check.
- **Pairing and bootstrap:** rows pair on (network seed, episode, query). The crossed multiplicity bootstrap matches the prereg.
- **Split:** the 55/55 SHA-256 split by InChIKey is checked by the audit. Nothing is trained on odors. The model is calibrated on random odors, so holding out molecules guards against protocol selection, not against fitting.

## Strongest counterexamples and limits

1. **A stronger baseline beats the fly with no wiring at all.** Receptor-class means score 11,910/12,000 (99.25%) against the fly's 11,403 (95.03%). The paired difference is real minus class mean = −4.23 pp [−6.39, −2.37]. The class-mean Gaussian projection also beats the fly, −4.08 pp [−6.21, −2.27]. A single line of averaging per receptor class does better than the 4,337-cell simulation.
2. **The task leaves only one way to succeed, and the controls remove it.** Reference and query use disjoint ORN halves, so any map that does not pool by receptor class has an expected cross-view similarity of zero. Every arm without class information sits at chance (1/12 = 8.33%): raw ORN 8.17%, sparse projection 8.73%, rewired 8.48%, random 8.36%. The +86 pp margin is therefore all or nothing. It records whether the arm pools by glomerulus, not how good it is. I measured the share of each PN's ORN input that comes from its largest glomerulus, over PNs that receive any ORN input. It is 0.98 mean (median 1.00) for the connectome, 0.41 for the rewired control (seed 63080) and 0.66 for the random control. The random figure is inflated by PNs with very few inputs. The win is fully explained by glomerular convergence.
3. **The reasoning is partly circular.** The receptor-class labels that define the stimulus come from the pack's ORN `glomerulus` annotation. Anatomically, that annotation is defined by which glomerulus the ORN axon targets. "Real wiring pools by class" is close to true by construction. No control kept glomerular blocks while shuffling the finer wiring, so the result cannot say whether any wiring detail beyond class convergence matters. The README admits this, correctly.
4. **The real arm has n = 1 anatomy.** The ten "network seeds" change only calibration for the connectome (1,140–1,141 correct per seed). Bootstrapping over network seeds adds almost no variance to the real arm and does not cover variation between individual flies or reconstructions.
5. **Everything is constructed.** The inputs are measured empty-neuron receptor profiles from one study (Hallem & Carlson), passed through a synthetic view, noise and total-drive model. The responses come from a 16-step rate model, not a recording. Nothing here tests real PN reliability, BLE recognition, chemical sensing, robot navigation or embodied behavior. Those must not be inferred.

## What survives (exact wording I would accept)

> In one preregistered, single-run held-out simulation (55 unseen Hallem chemicals, 1,200 queries × 10 calibration seeds), PN rates from the reconstructed antennal-lobe wiring identified odors across disjoint receptor-neuron samples at 95.0%. Role-block rewired and random wiring controls scored near chance (8.5%, 8.4%; paired lower limits +82.9 and +84.1 pp). Simple receptor-class averaging was better than the fly circuit (99.25%; fly −4.23 pp [−6.39, −2.37]). The result shows that the reconstructed ORN→PN wiring converges by glomerulus. It does not isolate any advantage of finer wiring, and it does not bear on engineered methods, BLE, chemical sensing or robots.

The README's main table and caveats already follow this scope. Any summary or board text should copy it and not shorten it to "the connectome wins".
