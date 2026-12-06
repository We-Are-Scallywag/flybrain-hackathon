# Compare two marked receiver positions in a clear lane

This is an offline decision on a saved dog serial trace. One fixed transmitter and one fixed decoy must broadcast their enrolled UUIDs. Mark two receiver positions A and B on the same line, with B forward of A. Hold the receiver still at each mark for at least four complete observation windows. Independently record the positions, times, transmitter location, and obstacles. A head turn with the receiver at one location cannot supply the two positions.

For each station use the end timestamp of its first fully settled window as printed by the dog. The program reads the original plain device lines or the observer's JSONL with device lines under `rx`. It checks the enrolled pair in the boot record and reconciles every closed window against its raw role-tagged packets.

```sh
python -m fly_nose_io.competition.biboard.bench.shadow "$TRACE" \
  --target "$TARGET" --decoy "$DECOY" \
  --a-first-end-ms "$A_END" --b-first-end-ms "$B_END" \
  --clear-lane --advanced-receiver
```

All eight settled windows must confidently select the target with at least two reports per role. The target median must be below −55 dBm and exceed the decoy median by at least 4 dB. The rule rejects a compute deadline miss or a stale pair. At the earliest possible decision time both latest reports from each phone must be less than 750 ms old, and their raw medians must still satisfy the cutoff and strength margin. For the revised one-second firmware the parser includes packets received during inference, which requires the next window's complete raw log as well. Actual host delivery latency is unavailable in plain serial output. It proposes a single 250 ms forward action only when the weakest median at B exceeds the strongest at A by at least 3 dB. These are bench heuristics. Their physical ability to predict progress needs counterbalanced trials with independently measured displacement. The output has no connection to a motor or serial port.

Run `python -m unittest fly_nose_io.competition.biboard.bench.test_shadow` for the synthetic two-position example, dropouts, stale reports, confidence margins, near cutoff, decoy and tie selections, and a block on unmarked movement or an uncleared lane. The separately armed on-robot paired test in the firmware uses simultaneous phones; this offline two-position comparison adds a spatial measurement.
