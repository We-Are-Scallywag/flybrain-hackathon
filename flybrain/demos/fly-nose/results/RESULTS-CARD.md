# Fly Nose: the fly connectome did not help steering or recognition (simulated, 95% CIs)

1. Steering (75 unseen rooms, tuned on practice rooms only): fly circuit 18.2% success vs plain filtered-signal baseline 25.3% (-7.1 pts, CI -17.3 to +2.7); real wiring = shuffled wiring, 18.2% vs 18.7% (-0.4 pts, CI -8.0 to +7.1).
2. Recognition (pre-registered; learn a phone from one noisy advert, pick it from 10): real wiring 27.0% vs shuffled 36.7% vs plain field-overlap matcher 59.2%; real is worse than shuffled (-9.7 pts, CI -12.9 to -6.4).
3. Most search runs fail for every controller: in 147 of 225 paired runs both the fly circuit and the baseline ran out the 180 s limit.
4. Not measured: the value of one-shot learning. Our "no learning" control learned an unrelated odor, so its signal was nearly flat and it mostly walked straight into walls (54 wall hits a run vs 15); the +12.9 pts against it is not a fair learning test.
5. Details: results/pop/summary.md (038af2c), results/summary.md (first version, 1708b30), results/recognition/ (rules e906698, result a675fbe); every trial is in the trials.csv files.
