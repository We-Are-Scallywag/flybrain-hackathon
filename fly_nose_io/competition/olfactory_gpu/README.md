# How much odor identity does one fly projection preserve?

On the local NVIDIA RTX Spark N1X, the native sensory-neuron projection identified **56.05%** of noisy odor presentations with a saturating readout. Shuffling individual connections within the same anatomical glomerular channels yielded **55.78%**. Averaging positive observations within each receptor class reached **75.59%**. This supports a contribution from coarse channel organization on this development task. It gives little evidence that the individual synapses improve recognition here. [Design frozen before execution](DEV.md) · [All 144 results](dev/all_cells.csv) · [Underlying predictions](dev/predictions.npz)

![Accuracy for every combination of sampling fraction, individual noise and shared noise](dev/sensitivity.png)

| Representation | Linear, % | Saturating, % | Native minus representation, saturating (percentage points, exploratory 95% interval) |
|---|---:|---:|---:|
| Native ORN→PN | 52.63 | 56.05 | 0 |
| Degree-preserving shuffle | 33.97 | 37.68 | +18.37 [+15.52, +21.15] |
| Glomerulus-preserving shuffle | 52.29 | 55.78 | +0.27 [−0.52, +1.07] |
| Random projection of the same signed weights | 44.09 | 43.72 | +12.33 [+9.18, +15.49] |
| Mean of all ORNs in each measured class | 66.59 | 73.75 | −17.70 [−20.89, −14.57] |
| Mean of positive observations in each class | 70.91 | 75.59 | −19.54 [−22.70, −16.46] |

Each entry weights the 12 environmental conditions equally. Retained ORN fraction, independent additive noise and multiplicative noise shared by a receptor class all vary. Each decision chooses the cosine-nearest of 12 labeled noisy gallery examples for a fresh query. Every arm gets the same gallery, query, mask and noise for that episode. Adding the fixed saturating readout helps in some environments and hurts in others. For example, with every ORN retained, additive SD 0.20 and shared log SD 0.10, native accuracy fell from 94.7% to 66.5%. [Cell-level results](dev/all_cells.csv)

## What the comparison measures

The assay uses **one feed-forward layer** from the team’s FlyWire subgraph. It extracts 2,100 observed directed connections from 1,134 ORNs to 344 PNs, with presynaptic signs and counted synapses as weights. Each output row divides by its incoming absolute weight sum and rectifies at zero. Three connections have negative presynaptic signs. The measured odor table supplies drives for 543 individual ORNs across 23 receptor classes. The other ORNs remain silent. In the direct native projection, 178 of the 344 PN rows have no direct ORN edge above the source pack’s threshold. The full circuit contains additional paths. The earlier 16-step recurrent experiment addresses a different question using disjoint receptor samples. [Team pack](../../../flybrain/demos/fly-nose/src/fly_nose/packs/olfactory.npz) · [Full-circuit experiment](../olfactory_reliability/DEV_PROTOCOL.md)

The degree shuffle preserves each ORN's and PN's edge count and each ORN’s outgoing signed weight multiset. The anatomical shuffle also keeps each edge inside its original pair of glomerular labels. Empty anatomical labels form a separate group. With those constraints, only 364–371 of 2,100 edges change postsynaptic endpoint across the three seeds; the global shuffle changes 2,078–2,079. This limits the specificity of the comparison. The random control uniformly redraws unique ordered pairs within each presynaptic sign class, keeping the signed weight values. The ordinary pooling methods use anatomical class labels, and positive-only pooling treats a zero observation as silent when taking a class average. All six methods use the same two fixed readouts with zero fitted parameters. [Control diagnostics](dev/run.json) · [Implementation](run.py)

Hallem and Carlson measured adult fly receptors in the empty-neuron assay. We use the reliability worker’s exact 55 DEV chemicals, an additional receptor-specific spontaneous-rate offset on top of DoOR’s tabulated responses, rectification and per-odor peak scaling. Real receptor measurements provide the mean signal. Sampling masks and repeated responses are generated, so biological trial variability and actual PN activity remain unmeasured. The compressed readout draws inspiration from measured saturation and population-dependent gain control; its coefficients are fixed engineering choices. BLE signals, physical hardware actions and navigation do not enter the assay. [Signed data, attribution and CC BY-SA 4.0 terms](../olfactory_reliability/data/LICENSE.md) · [Hallem and Carlson](https://doi.org/10.1016/j.cell.2006.01.050) · [Bhandawat et al.](https://doi.org/10.1038/nn1976) · [Olsen et al.](https://doi.org/10.1016/j.neuron.2010.04.009)

## Compute and verification

The GPU evaluated 28,800 noisy gallery/query views, 518,400 top-1 decisions and 6,220,800 gallery similarities. These are work counts. There are 100 independent episode seeds and 1,200 queries per environmental setting. The architecture-independent arms repeat across the three wiring seeds. The machine reported an NVIDIA RTX Spark N1X with 6,144 GPU cores and driver 620.73.04. PyTorch 2.15.0+cu132 used CUDA 13.2, float32 multiplication with TF32 disabled, and batches of eight episodes. Summed CUDA event intervals took **454.35 ms**; the synchronized scoring loop took **0.518 s**. Device event intervals include launch gaps. CPU control construction, source loading, offline parity and output serialization are outside the scoring timer. PyTorch peak tensor allocation was **53.18 MiB**, peak reserved allocator memory **60.00 MiB**. These figures exclude driver/context allocations. [GPU measurements](dev/run.json)

An independent float64 NumPy calculation checked one preselected hard episode, both readouts and all six arms at the first wiring seed. All 144 query predictions agreed; the maximum absolute discrepancy across 1,728 cosine scores was 2.21 × 10⁻⁷. A second GPU run produced byte-identical predictions and all-cell CSV. The CPU audit recounted all 144 cells, checked indexing and confirmed that unseeded arms repeat identically. Its exploratory uncertainty intervals resample episode, odor and wiring-seed clusters, keeping all 12 conditions paired. Three architecture seeds limit uncertainty estimates. The grid was fixed before execution; the pooled intervals were added after seeing DEV. The study uses no confirmatory pool or reserved odor as input. [CPU recount](audit.py) · [Grouped intervals](dev/audit.json)

The input and prediction-array hashes are in the run record. The NPZ stores a uint8 gallery index per query at axes `condition × network seed × method × readout × episode × query`. The archive also includes chemical IDs for the DEV pool, the gallery, shuffled query-to-gallery answers, grid, methods, seeds and readout names. Reconstruct a predicted chemical using `dev_odor_keys[gallery_odor_indices[episode, predicted_gallery_index]]`. Raw prediction archive SHA-256 is `a98a23f852b25291d57502cc390d88225f143fec05aefe0c0a7dce8e2828f256`.

## Reproduce

Run from the repository root on a CUDA host with NumPy and PyTorch. The recorded run used the locally installed interpreter below. The runner checks immediately available GPU memory and caps the chunk size. For the CPU recount, NumPy alone suffices.

```sh
gpu_python=/home/bbopen/Projects/infodesk-analyst-index/.venv/bin/python
out=$(mktemp -d)
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 "$gpu_python" fly_nose_io/competition/olfactory_gpu/run.py --out "$out"
python fly_nose_io/competition/olfactory_gpu/audit.py "$out"
cmp "$out/predictions.npz" fly_nose_io/competition/olfactory_gpu/dev/predictions.npz
cmp "$out/all_cells.csv" fly_nose_io/competition/olfactory_gpu/dev/all_cells.csv
```

To redraw the published heatmap, run `MPLBACKEND=Agg python fly_nose_io/competition/olfactory_gpu/plot.py` with Matplotlib installed.
