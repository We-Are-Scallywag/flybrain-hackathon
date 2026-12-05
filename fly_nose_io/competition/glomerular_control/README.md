# Channel convergence vs fine ORN→PN pairing in the full recurrent circuit

Swapping which individual ORN feeds which PN, while keeping each glomerulus's ORN→PN edge pattern intact, left odor identity unchanged in the 4,337-cell, 16-step FlyNose circuit. Native wiring scored **92.81%** and the matched pairing swaps scored **92.67%**, a difference of **+0.14 pp (paired 95% interval −0.52 to +0.85)**. The whole interval sits inside the pre-registered ±2 pp equivalence margin. Rewiring that scrambles glomerular identity (role-block `rewired`, `random`) dropped accuracy to chance. Under these constraints, glomerular channel convergence carries the effect and fine partner identity adds nothing detectable. The caveat is coverage: the swaps changed only about 10% of the ORN→PN edges coming from assayed receptor classes (see below). DEV only, exploratory. [Frozen protocol](DEV_PROTOCOL.md) (commit `5fa2b9f`, before scoring) · [Raw predictions](dev/predictions.csv.gz) · [Summary](dev/summary.json) · [Control diagnostics](dev/controls.json)

| Arm | Correct / 3,600 | Accuracy | 95% interval |
|---|---:|---:|---:|
| Receptor-class means | 3,546 | 98.50% | 97.19–99.50 |
| **Native connectome** | **3,341** | **92.81%** | 90.02–95.35 |
| Pairing swap, exact counts (mean of 5) | 3,338.4 | 92.73% | 89.92–95.32 |
| Pairing swap (mean of 5) | 3,336.0 | 92.67% | 89.77–95.22 |
| Random wiring | 305 | 8.47% | 6.44–10.73 |
| Role-block rewired | 292 | 8.11% | 5.63–10.88 |

| Paired contrast (frozen) | Diff, pp | Paired 95% interval | Discordant rows | Per network seed 61087 / 88 / 89 |
|---|---:|---:|---:|---|
| **connectome − pairing (primary)** | **+0.14** | **[−0.52, +0.85]** | 83 | +0.20 / −0.05 / +0.27 |
| connectome − pairing_exact | +0.07 | [−0.41, +0.61] | 46 | +0.07 / +0.17 / −0.02 |
| pairing − rewired | +84.56 | [+80.54, +88.35] | 3,142 | |
| pairing − random | +84.19 | [+80.60, +87.56] | 3,117 | |
| connectome − rewired | +84.69 | [+80.67, +88.45] | 3,107 | |
| connectome − random | +84.33 | [+80.76, +87.74] | 3,088 | |
| class_mean − connectome | +5.69 | [+3.23, +8.39] | 253 | |
| class_mean − pairing | +5.83 | [+3.31, +8.54] | 304 | |

Each of the 10 individual randomizations gave a connectome-minus-swap difference between −0.17 and +0.61 pp, and every one of their intervals included zero. The widest, pairing r1, came to +0.61 [−0.08, +1.62] (`summary.json → per_randomization`). Receptor-class averaging still beats both native and swapped wiring by about 5.7 pp, as it did in `olfactory_reliability`.

## The control

Only the ORN→PN block changes; every other block of the pack is byte-identical. A double-edge swap `(a→b, w_a), (c→d, w_c) → (a→d, w_a), (c→b, w_c)` is allowed only when ORNs `a` and `c` carry the same glomerulus label. Checked on every one of the 30 built networks (`controls.invariants`):

- every ORN keeps its PN out-degree and its outgoing synapse-count multiset, and so its transmitter sign;
- every PN keeps its exact number of incoming edges from each presynaptic glomerulus, so the glomerulus→PN convergence table equals native;
- no duplicate edges and no self-edges, with signs and the diagonal unchanged.

**PN weight totals.** In `pairing`, weights travel with the ORN, so a PN's summed ORN input can change. Across the 15 networks, 76–92 PNs changed their total. The summed absolute change was 772–1,074 synapses out of 41,157, and the largest single-PN relative change was 1.3–2.9×. The `pairing_exact` family swaps only equal-count edges, so each PN also keeps its incoming count multiset per glomerulus and its total exactly (0 change in all 15). Both families gave the same answer.

**Eligibility and coverage.** In the native graph, 693 of 2,100 ORN→PN edges have at least one legal swap partner. For ORNs in the 23 assayed classes that figure is 252 of 908. With exact counts it falls to 373 of 2,100 and 130 of 908. The changed edges are native (PN, ORN) pairs that no longer exist after swapping, and in the actual networks they numbered:

| Family | All edges changed | Assayed-class edges changed | PNs with changed input |
|---|---:|---:|---:|
| pairing | 236–265 / 2,100 (11–13%) | 80–102 / 908 (9–11%) | 86–97 / 344 |
| pairing_exact | 173–201 / 2,100 | 57–74 / 908 (6–8%) | 66–81 / 344 |

Most glomeruli are nearly complete ORN×PN bipartite blocks: each ORN already contacts most of its glomerulus's PNs, so partners cannot be swapped without creating a duplicate edge. **Little rewiring is possible under these constraints.** The equivalence result therefore covers the edges that can be re-paired, roughly 10% of the driven input. It does not show that the other ~90% of individual pairings are irrelevant. Even for the swappable subset, the conclusion depends on the task: inputs are random complementary halves of each class, which the protocol inherits from `olfactory_reliability`. That design deliberately averages over individual ORNs.

## Matching

Every arm, on each network seed 61087–61089, uses the same 100 fresh episodes (618300–618399). All 39 jobs produced identical input digests (`dev/inputs.sha256`). Every arm runs the same unchanged calibration with `FlyNose(pack, network_seed)`; calibrated KC active fraction is 0.100 for every arm (`controls.json`). Episode generation, the 12-way complementary-mask design, noise, total drive 4, randomized ties, one-shot cosine classification and DEV-only chemistry (55 chemicals) are imported unchanged from `olfactory_reliability.experiment`. That module and every CONFIRM file were not touched; the reserved chemical pool and CONFIRM seeds are never loaded. The crossed paired bootstrap resamples network, episode and chemical clusters, using 2,500 draws from `default_rng(618399)`. Each family's row score averages its 5 randomizations on the same (network, episode, chemical) row. Only three architecture seeds are available, which limits network-level inference. No model, threshold, readout or swap parameter was tuned.

## Reproduce and verify

From the repository root, the run took 7.4 s on CPU. A second run with a different worker count matched all four output files byte for byte.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export PYTHONPATH=.:flybrain/demos/fly-nose/src:flybrain/packages/flybrain-data/src
PY=(uv run --no-project --python 3.12 --with 'numpy==2.5.5' --with 'scipy==1.18.1' --with 'pandas==3.1.2' --with 'pyarrow==26.0.1' python)
pkg=fly_nose_io.competition.glomerular_control
dir=fly_nose_io/competition/glomerular_control
"${PY[@]}" -m unittest -v "$pkg.test_controls"          # invariants, discrimination, stream disjointness
out=$(mktemp -d); "${PY[@]}" -m "$pkg.experiment" --workers 3 --out "$out"
diff -qr "$dir/dev" "$out"                               # byte-identical
"${PY[@]}" "$dir/audit.py"                               # model-free recount
(cd "$dir/dev" && sha256sum -c SHA256SUMS)
```

`audit.py` uses only csv and NumPy and does not import the experiment. From the raw predictions it checks completeness and pairing, that every chemical is DEV, that `correct` matches predicted versus true, and that each episode has 12 distinct odors. It then recomputes every arm accuracy, every contrast and every bootstrap interval, and confirms that all 30 swapped networks passed their invariants.
