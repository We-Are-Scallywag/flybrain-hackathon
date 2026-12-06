# DEV phone recognition regime sweep

## C1 protocol, recorded before scoring

Hypothesis: real wiring recognizes a taught phone more accurately than both controls when signal strengths are similar. The preselected practical cell is 0 dB, 10% field drop, 10% conditional field change, and nine same-maker decoys. The full exploratory grid crosses +10, 0, −5, −10, −20 dB with 0/10/30% drop, 0/10/20% conditional change, and random / same maker / same maker and name prefix. Random makers may coincide naturally. Three fields are observed: maker, service UUID and whole name. A shared prefix does not create a fourth token. Teach at −60 dBm; decoys are at −65 dBm. Noise affects teaching and testing independently. Redraw dropout when all three fields are absent. Candidate order breaks score ties uniformly and identically for all variants.

Primary metric: realized top-1 accuracy among ten phones. Secondary: mean target approach minus maximum decoy approach. Report mean scores for real, shuffled and random, and both paired differences with percentile bootstrap 95% intervals. Network seeds 61081–61088 get 24 disjoint trial seeds apiece, 618100–618291 in order. A trial is one room reused across its 135 conditions, with shared random draws for the paired comparisons. The network and its 24 rooms are one independent bootstrap cluster. Use 5,000 joint cluster resamples (DEV bootstrap seed 618999). No model or calibration changes.

Report point-estimate wins, pointwise interval wins (both lower bounds strictly positive), and a simultaneous accuracy screen using the bootstrap 95th percentile of the maximum absolute centered error across all 270 accuracy comparisons. These are exploratory DEV results from eight clusters. If the practical cell clears both pointwise bounds, it is the candidate. Otherwise pick the cell with the largest smaller lower bound among dual pointwise accuracy wins and identify it as grid-selected. If no cell qualifies, report none. Margin never substitutes for top-1 accuracy.

## Outcome

The full factorial experiment produced **zero top-1 wins over both controls in 135 cells**, even by point estimate. Against shuffled alone, real won 2 cells, tied 12 and lost 121. The equally weighted grid accuracy was 50.43% / 63.61% / 49.53%, and mean margin was −0.0074 / +0.0917 / −0.0174 (real / shuffled / random). [All 135 cells and paired 95% intervals](../../flybrain/demos/fly-nose/results/regime-dev-grid.md)

At the preselected practical cell, real picked 120 of 192 targets, shuffled 127 and random 132 (62.50% / 66.15% / 68.75%). The paired differences were −3.65 pp [−7.81, +1.04] and −6.25 pp [−11.98, 0.00]. Similar received strengths are plausible in one room. The experiment fixed all nine decoys at −65 dBm and generated synthetic phone fields. The predicted accuracy advantage did not appear.

Margin exceeded both controls in five cells by point estimate. Only equal loudness, intact fields and randomly sampled decoys cleared both pointwise margin intervals. The mean margins were 0.4100 / 0.3850 / 0.3790; real gained +0.0250 [+0.0094, +0.0395] over shuffled and +0.0310 [+0.0028, +0.0562] over random. Every variant picked all 192 targets in this grid-selected, clean-input case. There is no top-1 candidate for confirmation.

The 24 model shards used a single numerical thread and the prescribed interpreter, with 82–85 second timeouts. The sandbox denied the requested niceness adjustment. macOS accepted utility thread priority for shards 2–24. Each shard checked ordinary `learn`/`sniff_many` scores and the selected winner on its first practical cell. A separate read of the gzip found 77,760 distinct outcomes, all 25,920 complete variant triplets, the specified 192 trial seeds and agreement with all ten point estimates/differences on every table row. Directly indexing the resampled blocks reproduced all 540 paired intervals and the simultaneous half-width of 14.0625 percentage points. [Raw outcomes](../../flybrain/demos/fly-nose/results/regime-dev-trials.csv.gz)

## Reproduce from the worktree root

To regenerate the table from the saved DEV trials, use the environment and `dev` function below, then run `dev report`. For a deliberate replay of the original seeds, use a fresh output filename and execute the whole block. Each model invocation writes one shard to the same gzip file.

```zsh
(
  set -e
  export PYTHONPATH="$PWD/flybrain/demos/fly-nose/src" PYTHONDONTWRITEBYTECODE=1
  export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1
  dev() {
    nice -n 10 /opt/homebrew/bin/timeout 82 \
      /Users/brianburkett/Projects/we-are-scallywag/scallywag-labs/flybrain-hackathon/flybrain/.venv/bin/python \
      -c 'import ctypes, runpy; assert ctypes.CDLL(None).pthread_set_qos_class_self_np(0x11, 0) == 0; runpy.run_module("fly_nose.regime_dev", run_name="__main__")' "$@"
  }
  raw="$PWD/flybrain/demos/fly-nose/results/regime-dev-replay.csv.gz"
  for n in {61081..61088}; do
    for v in connectome rewired random; do
      dev run "$n" "$v" --raw "$raw"
    done
  done
  dev report --raw "$raw"
)
```
