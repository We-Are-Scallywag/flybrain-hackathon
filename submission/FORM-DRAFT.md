# Fly Nose: draft answers for the submission form

DRAFT ONLY. Nothing has been typed into or submitted to the live form.

Form: "Fly Brain & Tiny Machines — Submission" (Neuraffica BioCompute hackathon, Berkeley).
https://docs.google.com/forms/d/e/1FAIpQLScthdiByerBH4vGhpZvsFuWlICsIuOzUNQYHP1QGn4wndHvCg/viewform
One response per team, due 4:00 PM PT Saturday, December 5. No word or character limits are set
on any field. The only rules the form enforces: the video field must be a YouTube link, and the
wiring question asks for 2–3 sentences.

Lines in [BRACKETS] still need a person to fill or confirm them before pasting.

---

## Section 1: Your team and video

### Team name (required)

[CONFIRM] We Are Scallywag

### Project title (required)

Fly Nose

### YouTube video link (required; the form only accepts youtube.com or youtu.be links)

[YOUTUBE LINK: check it plays in a private window]

### Code link
*Optional. A repository or a notebook.*

https://github.com/We-Are-Scallywag/flybrain-hackathon

[CHECK: this repo is PRIVATE right now, so judges can't open it. Make it public or add the
judges before submitting. Note: the `flybrain/` folder is the organizers' starter kit under
PolyForm Noncommercial.]

### Pull request number in the starter kit repo
*Optional. Only if you opened a pull request with your demo to github.com/Neuraffica/flybrain.*

[LEAVE BLANK: we have not opened a PR to Neuraffica/flybrain. Our PRs (#1, #2) are in our own repo.]

### Team members (required)
*Full names, separated by commas.*

Brian Burkett, Brett Bonner

---

## Section 2: Your project

### Which device does it run on? (required; checkboxes, plus "Other")

Tick: **Bittle X robot dog** and **XIAO ESP32-S3**.

[CHECK: be honest here. As of now the dog runs only in simulation (a MuJoCo model of the Bittle
and our 2D room sim), and the circuit runs on a laptop. The XIAO scanner firmware builds, and a
Z3 proof covers the XIAO version of the circuit step, but the circuit has not run on the XIAO.
If nothing physical runs by 4:00, tick the two boxes anyway (that is the target hardware) and keep
the plain note in "Anything else".]

### What does the fly wiring do in your model?
*2–3 sentences. Say which shuffled or random copy of the wiring you compared it with.*

We cut a 4,337-neuron slice of the fruit fly's smell circuit out of the FlyWire connectome (smell
sensors, then the antennal lobe, then the mushroom body, its learning center) and treat each
phone's Bluetooth signal as a smell. The mushroom body learns the target phone from one look, and
its output drives a "surge forward when it gets stronger, cast side to side when it fades" walk,
the way a fly follows a scent. We compared it with the same circuit with its connections shuffled
inside each cell group, and with random wiring; the real wiring did not beat the shuffled copy.

### Baseline and numbers
*Your measure, your model's result and a standard baseline's result, on the same task.*

Short version: the fly wiring did not help. A simple baseline won both tests. The part that
worked was one-shot learning.

1. Search (simulated). Measure: share of runs that reach the phone (within 0.5 m, 180 s limit) in
   75 rooms the model never saw while being tuned (18 practice rooms used for tuning).
   - Simple baseline (smoothed signal strength): 25.3%
   - Fly circuit, real wiring: 18.2% (7.1 points worse, 95% CI -17.3 to +2.7)
   - Same circuit, shuffled wiring: 18.7% (real minus shuffled: -0.4 points, 95% CI -8.0 to +7.1)
   - Same circuit, random wiring: 17.8%
   - Fly circuit with no learning step: 5.3%

2. Recognition (rules written down and committed before the run). Measure: after one noisy look
   at a phone's Bluetooth advert, pick it out of 10 candidates (chance is 10%), 900 trials.
   - Simple field-overlap matcher: 59.2%
   - Fly circuit, real wiring: 27.0%
   - Shuffled wiring: 36.7% (real is 9.7 points worse, 95% CI -12.9 to -6.4)

3. What worked: learning the target once at 1 m adds 12.9 points of search success over no
   learning (95% CI +6.7 to +20.0).

Why the wiring didn't matter for steering: once the robot knows which phone it is after, the
circuit's output mostly follows signal strength, so 149 of 225 runs took the same path as the
baseline.

All runs above are simulated. Every trial is in a CSV in the repo.

[ROBOT/PHONE RESULT IF ANY: e.g. "Live test with two iPhones: ..."]

---

## Section 3: Last things

### May we share your video publicly? (required; Yes / Ask us first / No)

[CHOOSE: Yes / Ask us first / No]

### Anything else we should know?
*Optional.*

What is real and what is simulated: the robot runs and the radio signals in all the numbers above
are simulated (a MuJoCo model of the Bittle and our own room simulator, including a 3D scan of
this hackathon room). A live test with two iPhones, one as the target and one as a decoy, is in
progress. [ROBOT/PHONE RESULT IF ANY]

How we kept it honest: we tuned only on practice rooms and scored on 75 rooms the model never saw,
and we wrote down the recognition test's rules and committed them before running it. We report the
result where the simple baseline wins.

The device code is checked by proofs, not only tests: the surge/cast steering controller is checked
in TLA+ (TLC model check, no errors, 116 states) and proved in Lean (5 theorems, e.g. it always
stops when the signal is lost and its side-to-side casts are bounded). A Z3 proof shows the XIAO's
integer version of the circuit step cannot overflow.

Team: Brian Burkett built the circuit and the evaluation; Brett Bonner (GitHub bbopen) built the
sensing and robot side (phone advertising, XIAO scanner, safe robot commands, the scanned-room
simulation; PRs #1 and #2 in our repo).

---

## Numbers check

| Number used | Where it appears in the draft | Source file |
|---|---|---|
| 4,337 neurons | Wiring answer | PLAN.md (Status, Step 1); also fly_nose_io/README.md |
| 75 held-out rooms | Baseline and numbers; Anything else | flybrain/demos/fly-nose/results/pop/summary.md (paired table, "fields 75"); RESULTS-CARD.md item 1 |
| 18 practice rooms | Baseline and numbers | results/pop/summary.md ("tuning: 1512 trials on 18 train fields") |
| 0.5 m success radius, 180 s limit | Baseline and numbers | results/pop/summary.md (header line) |
| 25.3% baseline (rssi_filtered) | Baseline and numbers | results/pop/summary.md; RESULTS-CARD.md item 1 |
| 18.2% fly circuit | Baseline and numbers | results/pop/summary.md; RESULTS-CARD.md item 1 |
| -7.1 pts, CI -17.3 to +2.7 | Baseline and numbers | results/pop/summary.md (paired: nose_connectome - rssi_filtered); RESULTS-CARD.md item 1 |
| 18.7% shuffled | Baseline and numbers | results/pop/summary.md (nose_rewired); RESULTS-CARD.md item 1 |
| -0.4 pts, CI -8.0 to +7.1 | Baseline and numbers | results/pop/summary.md (paired: nose_connectome - nose_rewired); RESULTS-CARD.md item 1 |
| 17.8% random wiring | Baseline and numbers | results/pop/summary.md (nose_random) |
| 5.3% no learning | Baseline and numbers | results/pop/summary.md (nose_nolearn) |
| +12.9 pts, CI +6.7 to +20.0 | Baseline and numbers | results/pop/summary.md (paired: nose_connectome - nose_nolearn); RESULTS-CARD.md item 3 |
| learning "once at 1 m" | Baseline and numbers | RESULTS-CARD.md item 3 |
| 149 of 225 runs | Baseline and numbers | RESULTS-CARD.md item 4 |
| 10 candidates, chance 10% | Baseline and numbers | results/recognition/PREREG.md (K = 10); results/recognition/summary.md |
| 900 trials | Baseline and numbers | results/recognition/PREREG.md; results/recognition/summary.md |
| 59.2% field-overlap matcher (jaccard) | Baseline and numbers | results/recognition/summary.md; RESULTS-CARD.md item 2 |
| 27.0% real wiring | Baseline and numbers | results/recognition/summary.md; RESULTS-CARD.md item 2 |
| 36.7% shuffled wiring | Baseline and numbers | results/recognition/summary.md; RESULTS-CARD.md item 2 |
| -9.7 pts, CI -12.9 to -6.4 | Baseline and numbers | results/recognition/summary.md (connectome - rewired); RESULTS-CARD.md item 2 |
| 116 states, no errors (TLC) | Anything else | PLAN.md (Status, "Controller verified") |
| 5 theorems (Lean) | Anything else | formal/lean/SurgeCast.lean (stop_on_timeout, cmd_matches, ticks_bounded, cast_bounded, up_means_surge) |
| Z3 no-overflow proof | Anything else | formal/z3/overflow.py; commit 6ca3edb |
| PRs #1 and #2 | Code link; Anything else | `gh pr list --state all` (#1 fly-nose-io merged; #2 sim competition / two-phone demo, draft) |
