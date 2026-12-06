# Hill-climb log: every hypothesis tried, win or lose

Started Dec 5 2026, 2:15 PM PT, on Brian's order: hunt for a real-wiring advantage under fixed
guardrails (`hill-climb/SEEDS.md`). All of it is simulation. DEV = exploratory, no claim.
CONFIRM = one pre-registered run on untouched seeds. "Real" = connectome wiring, "shuffled" =
`rewired` (role-block degree-preserving shuffle), "random" = random wiring. A win needs real to
beat BOTH with a paired 95% CI clear of zero.

Before the hill-climb (pre-registered or held-out, on the original model): steering in 75
held-out rooms real 18.2 / shuffled 18.7 / random 17.8 / filtered-signal baseline 25.3 (038af2c);
recognition real 27.0% / shuffled 36.7% / random 16.3% / token-overlap matcher 59.2% (a675fbe).
The connectome did not help steering or recognition.

## Tally (updated as results land)

| | count |
|---|---|
| hypotheses logged | 40 |
| DEV losses or ties (real does not beat both) | 24 |
| audit checks (not a real-vs-control hypothesis) | 1 (g2 audit: shuffled is fairly calibrated) |
| untestable with the control used | 2 |
| DEV wins | 9 (lane 3 x2, replication, dose-response, g1: one mechanism, confirmed as C2; g2 and its replication x3: not confirmed) |
| DEV wins on a metric that does not mean better picking | 2 (lane 1 H1, lane 2 H1) |
| CONFIRM runs | 2 (C1 narrow ratio: PASS; C2 recognition under per-ORN noise: PASS; both narrow, see below) |
| still running | nothing; the g2 audit is in (below), no refuter pass on it yet |

## CONFIRM runs

| # | prereg | claim tested | seeds | result | checks |
|---|---|---|---|---|---|
| C1 | `flybrain/demos/fly-nose/results/hill-climb/PREREG-selftest-tdr.md` (2d00af9); result 429c259 | real wiring gives a higher selftest target/decoy ratio than shuffled and random | 63000-63029 | PASS. tdr real 4.81 / shuffled 2.47 / random 4.23; real-shuffled +2.34 (+2.10, +2.59), real-random +0.58 (+0.30, +0.86). tdr_hi +1.69 (+1.52, +1.86), +0.96 (+0.76, +1.16) | second agent recomputed from raw rows: match. completion-refuter: HOLDS, narrowly |

| C2 | `flybrain/demos/fly-nose/results/hill-climb/PREREG-lane3.md` (b1927a1, branch `hill-climb-confirm-lane3`); result 834e39c | with `split_apl` + per-ORN noise (6 dB, detect 0.7), real beats shuffled and random on pooled top-1 recognition | 63030-63069 (40; 63070+ excluded, partly used by the sim-competition lane) | PRIMARY PASS. Real 47.7 / shuffled 40.2 / random 25.5; real-shuffled +7.6 (+6.0, +9.1), real-random +22.2 (+20.0, +24.5). Per regime: +2.5 (+0.6, +4.4) test noise, +12.6 (+9.9, +15.3) low noise. Trend detect 0.4 vs 1.0: +23.1 (+21.4, +24.8). Predicted loss: real - glom_shuffle -4.4 (-5.6, -3.1) | second agent recomputed from raw rows: match. completion-refuter: the PASS holds; the orchestrator's summary sentence was too generous and is replaced by the wording below |

C2, the only wording that holds (refuter's): "In one simulated fly connectome, with two model
changes and each sensor cell missing 30% of advert tokens independently, real wiring beat
role-shuffled wiring (+7.6 points) and random wiring (+22.2). Shuffled wiring got worse; real did
not improve. With no missed detections real loses (-5.2). The effect is glomerular pooling, which
the noise model was built to exercise; a shuffle that keeps only that feature beats real by 4.4
points; shuffled wiring on the original model (59%) and plain matchers (72-76%) beat it."

What C2 does not show, kept with the result:
- Real did not get better: 45.0% (original model) to 47.7%. Shuffled fell from 59.1% to 40.2%.
- "Per-sensor noise" alone is not enough: with 6 dB loudness jitter and no missed detections real
  loses to shuffled by 5.2 (-6.7, -3.6). The loudness axis of the dose-response is DEV only.
- Largely true by construction: every ORN of a glomerulus gets the same signal plus independent
  noise, and real ORN->PN purity is 0.97 vs 0.31 after the role shuffle.
- The rest of the real wiring did worse than its own shuffle (glom_shuffle 52.1% vs real 47.7%).
- One real network; the 40 seeds vary calibration, trials, noise and the control draws.
- Forking paths the PREREG did not list: `orn_norm` also lost; the pooled metric replaced "both
  regimes" after DEV showed a thin test-noise margin (each regime passed anyway).
- Random wiring is a weak null (degenerate calibration). Simulation only.
- Brian's decision (Dec 5, about 3:35 PM PT, relayed by comms): C2 is left out of the video and
  form; repo notes only, with the wording above. Same for C1.
- Everything for C2 is on main: prereg, runner, raw rows and printed output in
  `flybrain/demos/fly-nose/results/hill-climb/` (`PREREG-lane3.md`, `confirm_lane3.py`,
  `confirm_lane3_trials.csv`, `confirm_lane3_selftest.csv`, `confirm_lane3_output.txt`); DEV
  write-ups in `hill-climb/lane3.md`, `lane3-dose.md`, `lane1-audit.md`. The model changes are
  flag-gated (`FlyNose(..., lane3=...)`); the default model is unchanged (checked after the merge:
  `selftest.evaluate` on seed 63000 reproduces the C1 rows exactly).
- Reproducing C2: it ran on epyc01-dev (x86_64, Python 3.13.18, numpy 2.5.4, scipy 1.18.1). This
  Mac's environment (arm64, numpy 2.4.6, scipy 1.17.1) gives different bit-level outputs for the
  same command (found by lane 1), so a rerun elsewhere will match statistically, not row for
  row. C1 ran on the Mac. DEV runs on the two boxes are likewise not bit-comparable.

What C1 does and does not show (refuter's weaknesses, kept with the result):
- The target score is exactly 1.0 in all 90 rows, so the ratio is just 1 / decoy score. The only
  supported statement: real wiring gives unrelated adverts lower match scores.
- Real vs shuffled is robust. Real vs random is fragile: random wiring fires more Kenyon cells
  (0.118 vs 0.109), and after dividing the decoy score by the active fraction the CI includes 0.
- Beating the role-block shuffle is close to true by construction: smells are defined per
  glomerulus and the shuffle mixes glomeruli. No within-glomerulus shuffle was run.
- There is one real network; the 30 seeds vary stimuli, calibration and control draws only.
- It does not show better recognition: on the same model, shuffled picks the target more often.

## DEV hypotheses

### Lane 1 (d8; `hill-climb/lane1.md`, 33af0b6 and 2523d9e; DEV 61000-61029)

| # | hypothesis | DEV verdict |
|---|---|---|
| 1.H1 | real separates target from decoys better (selftest ratio) | WIN on the ratio (+2.43 / +0.80), went to CONFIRM as C1. Not a picking metric |
| 1.H2 | that turns into better picking (top-1, 12 loudness x noise cells) | LOSS. Shuffled >= real in all 12 cells (11 clear of 0) |
| 1.H3 | bigger target-decoy margin | no usable win (tiny, 2 of 4 clean cells; loses with noise) |
| 1.H4 | ratio-without-ranking is caused by 5-66 ORNs per glomerulus | NOT supported (r +0.02). Real scores are about twice as spread; d' real 1.03 / shuffled 1.17 / random 0.80 |
| 1.H5 | present/absent detection with a fixed threshold | LOSS to shuffled (balanced accuracy 0.706 vs 0.739); beats random only |

### Lane 2 (branch `hill-climb-lane2` 8f1f632; `hill-climb/lane2.md` there; DEV, 5-10 seeds)

| # | hypothesis | DEV verdict |
|---|---|---|
| 2.H1 | the real ORN->PN block carries the ratio effect | SUPPORTED: shuffling it alone reproduces the whole drop. Recognition unchanged (+1.2 pts, CI spans 0) |
| 2.H2 | real PN->KC block carries it | REJECTED (shuffling it slightly improves ratio and top-1) |
| 2.H3 | real LN block carries it | REJECTED (shuffling it improves both) |
| 2.H4 | real KC->MBON block carries it | UNTESTABLE with a degree-preserving swap (identical to real) |
| 2.H5 | real APL wiring carries it | UNTESTABLE (one APL neuron) |
| 2.H6 | APL feedback helps | LOSS: removing APL raises top-1 by 5.8 pts |

### Lane 3 (branch `hill-climb-lane3` 1ae231d; `hill-climb/lane3.md` there; DEV, 16 seeds)

Model changes, flag-gated, same for every variant. Recognition top-1, real - shuffled / real - random.

| # | hypothesis | test noise | low noise | DEV verdict |
|---|---|---|---|---|
| 3.a | APL inhibition should not be scaled by PN normalisation (`split_apl`) | -5.5 / +17.5 | -10.5 / +32.0 | LOSS (gap to shuffled shrinks, still negative) |
| 3.b1 | divide drive by ORN count (`orn_norm`) | -17.3 / +6.1 | -26.7 / +25.9 | LOSS, worse than the original |
| 3.b2 | each ORN hears its own noisy copy (`orn_noise`, 6 dB, detect 0.7) | +0.5 / +17.0 | +8.6 / +32.8 | WIN at low noise, tie with shuffled at test noise |
| 3.ab | both (`split_apl` + `orn_noise`) | +4.2 (+0.2, +8.3) / +17.3 | +14.7 / +35.2 | WIN vs both in both regimes |
| 3.rep | 3.ab holds on 30 fresh DEV seeds (61020-61049; orchestrator, epyc01-dev) | +4.2 (+1.3, +6.9) / +11.5 (+8.3, +14.7) | +12.4 (+9.2, +15.6) / +29.4 (+24.9, +33.4) | WIN, replicated. Absolute: 30.9 / 26.8 / 19.4 and 64.2 / 51.7 / 34.8 |

More lane 3 DEV work (branch `hill-climb-lane3` 9aa006d, `hill-climb/lane3-dose.md`; branch
`lane1-audit`, `hill-climb/lane1-audit.md`):

| # | hypothesis | DEV verdict |
|---|---|---|
| 3.dose | the lead over shuffled grows with per-ORN noise (30 seeds per point, 61050-61079) | WIN. Low noise, real - shuffled: detect 1.0 -5.8, 0.85 +5.0, 0.7 +13.1, 0.55 +21.2, 0.4 +28.2; loudness sd 0 / 3 / 6 / 9 / 12 dB +5.2 / +9.3 / +13.1 / +19.3 / +23.8. Real flat, shuffled falls |
| 3.audit | the win is a leak or a noise-draw artefact (lane 1 audit, 61080-61099) | NOT supported: no variant-specific path, common random numbers hold, default model bit-identical; replicates (+5.0 / +14.9) |
| 3.match | the circuit beats a plain matcher on the same noisy input | LOSS. Glomerulus-average cosine 53.9 / 91.6, Jaccard 58.7 / 94.9, circuit 30.9 / 64.2 |
| 3.glom | real beats a glomerulus-preserving shuffle (role shuffle except ORN->PN swapped within glomerulus; 20 seeds) | LOSS. Real 31.2 / 63.9 vs 35.2 / 69.0: -4.0 (-6.4, -1.6) and -5.1 (-7.5, -2.3) |
| 3.cost | some real block other than ORN->PN helps under the candidate config (hybrids, 20 seeds, 61080-61099; lane1-audit 00ae598) | LOSS. Real's 4.6-point deficit to glom_shuffle sits in the LN blocks (shuffle them in real: +3.4 (+1.7, +4.9); restore them in glom_shuffle: -3.3) and PN->KC (+2.9 / -1.4). KC->KC and KC->MBON: nothing. The within-glomerulus ORN->PN swap changes nothing (+0.1). Points at the model's LN handling (signs, LN->ORN dropped), not necessarily at the fly |

Caveats on lane 3: the per-ORN noise is a modelling choice made after seeing losses; the win
over the role shuffle is the textbook mechanism (sister ORNs of one glomerulus pool onto the same
PN and average their noise; the shuffle mixes receptor types), so it is a demonstration of a
known property more than a discovery; a plain matcher on the same noisy input still beats the
circuit (first seed: glomerulus-average cosine 60% / 92.5%, vs circuit 31% / 64%; full run pending).

### Lane 4 (branch `hill-climb-lane4` 578ab11; `hill-climb/lane4.md` there; DEV, 17 seeds)

| # | hypothesis (pre-declared primary) | DEV verdict |
|---|---|---|
| 4.H1 | fine discrimination of similar devices (AUC, 3 of 5 shared fields) | LOSS to both (0.859 vs 0.925 / 0.963) |
| 4.H2 | target inside a mixture with a louder decoy (+10 dB) | LOSS to both (0.856 vs 0.889 / 0.986) |
| 4.H3 | target against a crowd background (8 devices) | LOSS to both (0.729 vs 0.935 / 0.779) |

Token-overlap (Jaccard) beats every circuit variant on every lane 4 condition.

### Outside agents (launched by comms; DEV only; their files are untracked in ../flybrain-x-*)

| # | agent | hypothesis | DEV verdict |
|---|---|---|---|
| c1 | Codex, regime grid, seeds 61081-61088 | some loudness x noise x similarity regime favours real on the original model | LOSS: real beats both in 0 of 135 cells; vs shuffled 2 wins, 12 ties, 121 losses. Mean top-1 50.4 / 63.6 / 49.5 |
| c2.1 | Codex, block-wise, seeds 61084-61091 | ORN->PN carries the ratio (reciprocal swap) | SUPPORTED (shuffling it: 5.61 -> 2.19; real ORN->PN into shuffled: 2.28 -> 7.04). Agrees with 2.H1 |
| c2.2 | same | real LN wiring carries the loudness-invariance loss | SUPPORTED: invariance .255 real / .741 shuffled; shuffling only LN raises real to .766. Suspect: LN signs and LN->ORN are wrong in the model |
| c2.3 | same | a plain KC cosine readout helps | LOSS |
| g1 | Gemini, seeds 61000-61002 | per-ORN Gaussian noise on the unmodified model gives real a win | WIN at heavy noise (sigma 1.0: 43.0 / 12.7 / 19.7), LOSS to random at mild noise (sigma 0.5 test-only: 73.5 / 66.5 / 86.5). sigma 1.0 is noise as large as the whole signal range |
| g2 | Gemini, seeds 61000-61002 | model fixes alone (fractional input scaling, split normalisation, calibration order, readout) flip the original recognition task | WIN on 3 seeds, 42.7 / 28.7 / 27.3. Forking-path risk (about 10 variants tuned on seed 61000). Replication on 30 fresh seeds with ablations is running (branch `hill-climb-g2rep`) |

### g2 replication (helper; branch `hill-climb-g2rep` fa13f23, `hill-climb/g2rep.md` there; DEV 61030-61059, 30 seeds)

g2's four changes, flag-gated (default bit-identical to main): (a) per-neuron fractional input
scaling, (b) normalisation on PN->KC only + higher cap, (c) calibration order, (d) readout.
Top-1 at test noise / low noise.

| # | config | real | shuffled | random | real - shuffled | DEV verdict |
|---|---|---|---|---|---|---|
| g2.0 | none (original) | 27.6 / 59.2 | 37.2 / 76.8 | 16.1 / 27.9 | -9.6 / -17.6 | LOSS (reference) |
| g2.a | (a) only | 33.2 / 72.0 | 27.0 / 63.7 | 15.8 / 29.4 | +6.2 (+4.1, +8.2) / +8.2 (+5.3, +11.1) | WIN vs both |
| g2.bcd | all but (a) | 33.6 / 70.1 | 35.1 / 72.7 | 31.7 / 68.4 | -1.5 / -2.6 (CIs span 0) | TIE |
| g2.all | all four (g2's final) | 40.0 / 79.0 | 31.7 / 36.7 | 24.8 / 46.9 | +8.3 (+4.2, +12.5) / +42.3 (+39.0, +45.5) | WIN vs both; g2's claim replicates |
| g2.ln | original + LN fix | 32.3 / 67.3 | 36.9 / 76.4 | 15.4 / 27.1 | -4.6 / -9.2 | LOSS (gap halves) |
| g2.all+ln | all four + LN fix | 36.2 / 66.5 | 28.7 / 32.2 | 24.0 / 44.3 | +7.5 / +34.3 | WIN, but real is lower than without the LN fix |

Unlike lane 3, real improves in absolute terms here (27.6 -> 40.0, 59.2 -> 79.0). But most of
the gap is still the shuffled control collapsing (76.8 -> 36.7 at low noise; its KC code stops
separating devices, mean decoy approach 0.86). Best against best, post hoc: real with all four vs
shuffled on the original model +2.8 (+0.6, +5.1) at test noise, a tie at low noise. Fairness of
(a): the win survives dividing the controls by the real row sums and normalising before
shuffling, so it is not a control-handling trick; but a constant per-role rescale does as much,
and results track weight scale, so it is not a principled fix either. Token matchers on the same
trials: 51.7 / 91.7 and 55.8 / 95.0, above every circuit config. Loudness invariance is a loss
in all configs. Audited by lane 1 afterwards (next section); not pre-registered; the clean CONFIRM pool is
nearly used up (7 untouched control seeds left).

LN claims checked in code: both true. 69 of 213 LNs are signed +1 and `pre[ORN] = drive`
discards 19,687 LN->ORN synapses. The annotation file supports an inhibitory sign for only 2 of
them, so the LN fix flips 2 and lets network input reach ORNs; the lLN1/lLN2 GABA claim is from
the literature and not verified here.

Model issues the outside audits raised, all variants, not yet settled: `pre[ORN] = drive` drops
all 2,104 LN->ORN synapses; serotonin, dopamine and ACh local neurons are signed +1 in
`build.py`; `pn_ref` is set before APL->PN inhibition (162 vs 57).

### g2 audit (lane 1; branch `hill-climb-g2rep-main` f522b31, `hill-climb/g2audit.md`; DEV 61080-61099, 20 seeds, run once on epyc01-dev)

Second-agent audit of the g2 replication, with the glomerulus-preserving shuffle added as a
control. Top-1 pooled over both noise regimes, paired per seed, bootstrap 95%, pp.

| id | question | result | verdict |
|---|---|---|---|
| g2.A1 | Is the shuffled control's collapse under all four changes a calibration failure? | No. At test time shuffled hits the same targets as real (KC active 0.110 vs 0.108, PN level 1.02 vs 1.01 of reference, nothing at a cap); recalibrating on test-like adverts moves nothing (shuffled 0.338 -> 0.335, real - shuffled +23.5 -> +23.7) | Shuffled is fairly calibrated; its collapse is the wiring (no glomerular convergence). Brian's gate for a new confirm seed block is met |
| g2.A2 | Does real beat the glomerulus-preserving shuffle under the g2 changes? | All four: real 0.573 vs glom_shuffle 0.576, -0.3 (-2.8, +2.2); low noise +3.9 (+0.4, +7.6), high noise -4.5 (-7.4, -1.5). (a) only: -9.4 (-10.8, -7.9) | TIE under all four, LOSS under (a). Same convergence story as lane 3 |

g2's result replicates a third time on these seeds (all four: real - shuffled +23.5 (+19.9,
+26.9)). But a network that keeps only which glomerulus feeds which PN and shuffles the rest does
as well as the real wiring. So a confirm of "real beats shuffled" under the g2 model would be
expected to pass and would not show that the rest of the fly's wiring helps. Whether to spend a
new sealed seed block on it is Brian's call; none has been opened.

Limits: the random control is not sensibly calibrated in any config (APL gain 5.8e7 under all
four), so real - random is weaker evidence. The LN fix configs were hash-checked only; the
fairness variants of (a) were not rerun. Side lead, not a result: in the original model it is
real that is off at test time (PN level 0.57 of reference); after recalibration real -
glom_shuffle goes from -6.0 to -0.4. No refuter has checked this audit yet.

Merged to main with the default model unchanged: `fly_nose.selftest.evaluate(v, 63000)` for
connectome / rewired / random is repr-equal to `confirm_tdr_seeds.csv` on every column, and the
49 fly-nose tests pass (run on the Mac, Dec 5 2026 about 4:50 PM PT).

### Brett's lane (bbopen/sim-competition; prereg 8ad1168, audit 927532d; not ours, listed for context)

12-way one-shot recognition of measured Hallem-Carlson odour profiles with sampling noise: real
95.0% / role shuffle 8.5% / random 8.4% / plain averaging by receptor class 99.3%. A
glomerulus-preserving shuffle ties real. Same mechanism as lane 3: keeping receptor channels
together matters, specific neuron pairings do not, and informed pooling still wins.

Brett’s private branch carries the following additional trials. The shared mechanism is the grouping of receptor channels. The odor assay uses one labeled example per candidate at inference, with synthetic repeat presentations of published receptor profiles. These entries extend the separate Brett-lane section above.

| Experiment | Development and follow-up | Evidence |
|---|---|---|
| Cross-presentation odor identification | DEV real 91.72%, role-shuffled 8.42%, random 8.67%, receptor means 99.08%. On 55 held-out molecular identities, real 95.03%, shuffled 8.48%, random 8.36%, means 99.25%. Independent raw recount and refuter cleared the registered comparison. | [Reference data and all seven arms](../../fly_nose_io/competition/olfactory_reliability/README.md) · [Refuter](../../fly_nose_io/competition/olfactory_audit/REFUTER.md) |
| One-layer GPU sensitivity to channel structure | 518,400 DEV decisions over 144 grid cells. At the prespecified saturating readout native exceeded the channel-preserving shuffle by 0.27 pp, paired interval −0.52 to +1.07. Positive-observation pooling led at 75.59%. | [Grid and GPU checks](../../fly_nose_io/competition/olfactory_gpu/README.md) |
| Within-glomerulus swaps in the full recurrent circuit | Native 92.81%, channel-preserving partner swaps 92.67%, count-preserving swaps 92.73%, receptor means 98.50% on fresh DEV draws. Native minus partner swap +0.14 pp, interval −0.52 to +0.85; the swap altered 9–11% of assayed ORN-to-PN edges. | [Degree constraints, changed-edge coverage and predictions](../../fly_nose_io/competition/glomerular_control/README.md) |
| Trained conventional neural network | Across 20 novel DEV chemicals, fixed-budget 256-episode MLP 78.78%, native fly 87.83%, receptor means 95.75%. The MLP used 35 different training chemicals. | [Training curves, seeds and controls](../../fly_nose_io/competition/learned_nose/README.md) |
| Embodied odor-stop choice | DEV correct stops per 48 walks were 46 real, 3 shuffled, 3 random and 48 class mean. New held-out episodes gave 468, 25, 37 and 480 correct stops per 480. Native succeeded in both placements for 39 of 40 independent episodes. The gait followed a fixed lane; the readout decided when to stop. Every walking outcome matched the sensory decision. | [Frozen physical-simulation protocol](../../fly_nose_io/competition/odor_dog/CONFIRM_PREREG.md) · [Independent pose audit](../../fly_nose_io/competition/odor_dog/audit/AUDIT.md) |

The confirmation against one fixed-budget MLP scored 94.19% native, 86.40% trained MLP and 98.58% receptor means, paired native-minus-MLP +7.79 pp [4.02, 12.17]. A separate between-study recorded panel yielded 13/34 native versus 12/34 role-shuffled; the large synthetic-sampling effect did not carry over clearly. The two preprocessing sensitivity arms and the 32-episode development route-choice experiment are also recorded. [ANN audit](../../fly_nose_io/competition/learned_nose/independent/AUDIT.md) · [Recorded panels](../../fly_nose_io/competition/cross_study/README.md) · [Baseline offsets](../../fly_nose_io/competition/baseline_sensitivity/README.md) · [Route choice](../../fly_nose_io/competition/odor_route/README.md)

The design sources include mammalian olfaction, visual cortex and trained artificial networks. [Primary literature and what was reused](hill-climb/odor-topology-sources.md)

## Literature check (comms' two literature agents; mostly from abstracts or recall)

- Supports the lane 3 mechanism: ORN->PN convergence averages independent receptor noise
  (Bhandawat et al. 2007; Jeanne & Wilson 2015).
- Predicts our nulls: real PN->KC wiring is no better than random for general discrimination
  (Zheng et al. 2022, PMC9413950; Caron et al. 2013); similarity search is unchanged by
  degree-preserving rewiring (Senge 2026, arXiv 2610.09114).
- Not tried: Olsen 2010 global divisive normalisation; DoOR measured odour profiles on our task;
  the kit's fly-pursuit circuit fed a bearing derived from signal strength.
