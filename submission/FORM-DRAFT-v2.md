# Fly Nose: form answers, v2 (3:55 PM PT, Dec 5)

DRAFT ONLY. Nothing has been typed into or submitted to the live form. Replaces FORM-DRAFT.md,
whose numbers are from before the odour result.

Form: https://docs.google.com/forms/d/e/1FAIpQLScthdiByerBH4vGhpZvsFuWlICsIuOzUNQYHP1QGn4wndHvCg/viewform
One response per team. Lines in [BRACKETS] need a person.

Numbers below are from Brett's lane (board posts #50, #54, #63, #72, #76, #80; evidence on branch
bbopen/sim-competition). Comms did not recompute them.

---

## Section 1

**Team name:** We Are Scallywag

**Project title:** Scallywags' Hound In Training (Fly Nose)   [or just "Fly Nose": Brian/Brett pick]

**YouTube video link:** [LINK: check it plays in a private window]

**Code link:** https://github.com/We-Are-Scallywag/flybrain-hackathon
[The repo is PRIVATE. Make it public, add the judges, or leave this blank. Brian has not decided.]

**Pull request number in the starter kit repo:** leave blank

**Team members:** Brian Burkett, Brett Bonner

## Section 2

**Which device does it run on?** Tick **Bittle X robot dog** and **XIAO ESP32-S3**.
Both now ran the circuit on real hardware (see below).

**What does the fly wiring do in your model? (2–3 sentences)**

We took a 4,337-neuron slice of the fruit fly's smell circuit from the FlyWire connectome and used
it, untrained, to recognise a signal after one example. The real wiring already groups sensor
cells of the same receptor type onto the same relay cells, so it keeps recognising when individual
sensor cells drop out. We compared it with the same circuit shuffled within cell groups and with
random wiring, which both fell to chance, and with a small trained neural network.

**Baseline and numbers**

All odour results are simulated presentations built from measured receptor response profiles
(Hallem & Carlson), on 55 chemicals held out from development, with the test rules committed
before the run.

1. One-shot odour recognition, 12 choices (chance 8.3%): fly wiring 95.0%, shuffled wiring 8.5%,
   random wiring 8.4%. Real minus shuffled +86.5 points (95% CI 82.9 to 89.7).
2. Against a trained network on the same kind of queries: fly wiring 94.2%, a small ReLU network
   trained from scratch on 256 episodes 86.4% (+7.8 points, 95% CI 4.0 to 12.2).
3. Standard baseline that wins: plain averaging of sensor cells by known receptor type scores
   98.6% (99.3% on test 1). The fly wiring's advantage is that it comes with that grouping built
   in; a shuffle that keeps the grouping ties the real wiring.
4. Simulated robot dog (MuJoCo Bittle in a scan of the venue) stopping at the right odour station:
   fly wiring correct in 468 of 480 runs, shuffled 25, random 37, receptor-type averaging 480.
5. Real hardware, Bluetooth in place of smell. The circuit ran on the Bittle's own ESP32 with two
   real iPhones advertising: taught once, it chose the target phone in 51 of 56 one-second windows
   and never the decoy, including 29 windows where the decoy was louder (strongest-signal picks the
   target 18 of 56; an exact ID match 56 of 56). In a floor test the dog then walked 5.3 seconds
   toward the target phone in a clear, pre-aligned lane.
6. Earlier negative results, kept on the record: on simulated Bluetooth search in 75 held-out rooms
   the fly circuit reached the phone in 18.2% of runs against 25.3% for a smoothed-signal baseline,
   and real wiring did not beat shuffled (18.7%).

## Section 3

**May we share your video publicly?** [CHOOSE: Yes / Ask us first / No]

**Anything else we should know?**

What is real and what is simulated: odour recognition and the odour-station robot runs are
simulated. The phone tests are real radio on real hardware (XIAO ESP32-S3 and the Bittle's own
ESP32 running the packed circuit). The floor walk was a clear, pre-aligned lane: the dog does not
work out direction, and it did not touch the phone. On independently recorded odour profiles from
two separate studies the wiring showed no benefit (13 of 34 against 12 for shuffled).

How we kept it honest: practice seeds and held-out seeds were fixed in advance, each confirm test
was written down and committed before it was run once, a second agent recounted every result, and
an adversarial reviewer tried to refute each claim. About 20 losing hypotheses are logged in
docs/research/hill-climb-log.md.

Team: Brett Bonner built the sensing, robot and odour experiments; Brian Burkett built the circuit
model, the evaluation and the phone app.
