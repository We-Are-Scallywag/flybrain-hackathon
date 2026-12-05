# Fly Nose: simulated results (75 unseen rooms, tuned on practice rooms only, 95% CIs)

1. No win over a plain filtered-signal baseline: fly circuit 18.2% vs baseline 25.3% success (difference -7.1 pts, CI -17.3 to +2.7); the first version was the same, 19.1% vs 25.3% (-6.2 pts, CI -13.3 to +0.4).
2. No wiring effect: the real fly connectome scores the same as shuffled wiring, 18.2% vs 18.7% (-0.4 pts, CI -8.0 to +7.1), and random wiring, 17.8%.
3. The real effect is one-shot learning: learning the target once at 1 m adds +12.9 pts over no learning (CI +6.7 to +20.0).
4. Why: once the phone's ID is known, the circuit's output mostly follows signal strength, so 149 of 225 runs took the same path as the baseline.
5. Details: results/pop/summary.md (commit 038af2c) and results/summary.md (first version, commit 1708b30); every trial is in trials.csv.
