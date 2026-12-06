# On-site circuit inference probe

On December 5, 2026 the full 4,337-neuron **selected olfactory circuit** ran on the ARM CPU of the on-site RTX Spark N1X. This probe uses Brian's model and calibration from team revision ed6d4f4. The second representation changes how the same matrix is stored and multiplied. Both variants execute all 16 rate updates and the same learned-pattern readout.

| Representation | Weight storage | Median sniff | 95th percentile |
|---|---:|---:|---:|
| Dense float32 | 75,238,276 bytes | 13.159 ms | 13.764 ms |
| Compressed sparse row, float32 | 390,672 bytes | 0.679 ms | 0.686 ms |

One process retained both matrices and the dense source pack. Storage above is the matrix arrays only. Wall-clock timings cover one warm model.sniff call, including encoding, on this host with four BLAS threads. They exclude loading, calibration, scanning, window formation, controller logic, rendering and transport. Four interleaved passes measured 112 calls per representation over 28 synthetic inputs covering empty windows, target, decoy and mixtures at several signal strengths. Scheduling and processor frequency were uncontrolled. These data establish local CPU performance only.

In the tested fixtures, every active Kenyon-cell bit and every approach score agreed between representations. The greatest absolute difference in summed projection-neuron activity was 0.00001526. The probe preserves the 46,665 pairs from the pack. The pack represents 711,617 counted synapses. Its SHA-256 is recorded with the raw timings. The probe performs calibration using the dense implementation before swapping representations. Additional work is needed to establish a standalone embedded runtime and its peak memory.

## Reproduce

From this workspace, set TEAM_ROOT to the team checkout at ed6d4f4.

```sh
export PYTHONPATH="$TEAM_ROOT/flybrain/demos/fly-nose/src:$TEAM_ROOT/flybrain/packages/flybrain-data/src"
OPENBLAS_NUM_THREADS=4 uv run --no-project --python 3.12 --with numpy==2.5.5 --with scipy==1.18.1 --with pandas==3.1.2 --with pyarrow==26.0.1 python docs/research/fly-nose-device/probe.py
```

[Raw timings and numerical comparison](results.json) · [Probe](probe.py) · [Team circuit implementation](https://github.com/We-Are-Scallywag/flybrain-hackathon/blob/ed6d4f4/flybrain/demos/fly-nose/src/fly_nose/model.py) · [FlyWire v783 source](https://zenodo.org/records/10676866)

The [independent rerun of Brian’s three-seed benchmark](team-selftest.txt) used `OPENBLAS_NUM_THREADS=4 python -m fly_nose.selftest --seeds 0 1 2` with the same team imports and dense model. The target-to-mean-decoy similarity ratio averaged 4.66 with original fly connectivity, 2.38 with role-block rewiring and 3.98 with randomized sparse edges. All three had zero louder decoys matching or exceeding target score under the tested conditions. The rewired variant had better signal-strength invariance (0.67 versus 0.26 for the fly). The self-match included in the discrimination ratio is the teaching stimulus.
