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
| hypotheses logged | 27 |
| DEV losses or ties (real does not beat both) | 17 |
| untestable with the control used | 2 |
| DEV wins, not confirmed | 5 (lane 3 x2, replication, g1, g2; one mechanism family) |
| DEV wins on a metric that does not mean better picking | 2 (lane 1 H1, lane 2 H1) |
| CONFIRM runs | 1 (narrow ratio: PASS, see below) |
| still running | dose-response, five-config comparison, g2 replication, lane 3 audit |

## CONFIRM runs

| # | prereg | claim tested | seeds | result | checks |
|---|---|---|---|---|---|
| C1 | `flybrain/demos/fly-nose/results/hill-climb/PREREG-selftest-tdr.md` (2d00af9); result 429c259 | real wiring gives a higher selftest target/decoy ratio than shuffled and random | 63000-63029 | PASS. tdr real 4.81 / shuffled 2.47 / random 4.23; real-shuffled +2.34 (+2.10, +2.59), real-random +0.58 (+0.30, +0.86). tdr_hi +1.69 (+1.52, +1.86), +0.96 (+0.76, +1.16) | second agent recomputed from raw rows: match. completion-refuter: HOLDS, narrowly |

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

Model issues the outside audits raised, all variants, not yet settled: `pre[ORN] = drive` drops
all 2,104 LN->ORN synapses; serotonin, dopamine and ACh local neurons are signed +1 in
`build.py`; `pn_ref` is set before APL->PN inhibition (162 vs 57).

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
