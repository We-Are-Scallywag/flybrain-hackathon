# Fly Nose DEV experiments

## Block controls and readout, declared before running

Network seeds 61083 and 61084 each get one independent selftest stream (618300 and 618400, respectively) and 32 independent noisy recognition trials (618301–618332 and 618401–618432). Calibration uses the stock 40 odors and seed offset. Run one seed per invocation. All wiring and readout variants share the exact stimuli within a seed.

1. Glomerular routing or PN→KC wiring may explain the reported matched-loudness discrimination. Primary measure is the original selftest mean of per-target approach ratios, using 10 targets and 40 unrelated decoys at −60 dBm. Also report mean decoy approach and mean fraction of active KCs as defined by the selftest.
2. The early olfactory pathway may explain poor loudness invariance. Measure the original mean per-target minimum/maximum approach across −90, −80, −70, −60 and −50 dBm. Shuffle ORN→PN, PN→KC, any LN connection, KC→MBON, or any APL connection one at a time. Also measure the residual role blocks as a group. A one-block intervention measures sufficiency on the real background. Compare with full rewired and global random controls.
3. Weighting active KCs by their MBON output might limit identity recognition. Compare the original weighted cosine with unweighted cosine on the very same binary KC masks. Primary readout endpoint is top-1 accuracy on the original 10-way noisy identity generator, with teaching and all candidates set to −60 dBm. Compare both readouts on the selftest measures as well. A target replay is identical to training in the selftest. The noisy recognition test generates a fresh advert.

If a single block closes at least half of the real-to-shuffled invariance gap in the same direction on both DEV networks, test one corresponding intervention, identically recalibrated on all three variants, against the original on fresh paired DEV seeds. The fix endpoint is real invariance. Report all other prespecified outcomes regardless of direction. These are exploratory comparisons.

The 61083 invocation was interrupted during startup with zero output rows. It is retired. Before obtaining any measurements, substitute 61086, selftest 618600 and recognition 618601–618632, for that panel. Use 61084 as originally declared. The sandbox rejects the requested niceness adjustment. The runs retain the nice prefix, inherited macOS utility QoS and one numerical thread. The explicit background QoS tried during startup starved the interpreter.

## LN follow-up, declared before running

LN-only shuffle raised weighted invariance from 0.234 to 0.682 on 61084 and from 0.230 to 0.595 on 61086, passing the trigger. Use new networks 61087 and 61088, selftest streams 618700 and 618800, and the following 32 seeds per network for recognition. Retain the same outcomes and readouts. Record stock real, full rewired and global random as paired references in each run.

1. Are inputs to LNs or outputs to PNs sufficient? Compare four separately shuffled role blocks, ORN→LN, PN→LN, LN→LN and LN→PN, each on the rest of the real graph. Primary endpoint is selftest weighted invariance. Report all outcomes even if no single block reproduces the broad LN effect.
2. Can unequal ORN counts per glomerulus distort LN recruitment? For every stimulus including calibration, scale each labeled ORN's drive by mean labeled ORN count per glomerulus divided by its glomerulus's count. This equalizes total supplied drive per active glomerulus and retains RSSI variation. The primary endpoint is change in real weighted invariance against its same-seed stock reference. Apply it to all three full variants.
3. Can LN-dependent PN output spuriously scale APL feedback? Apply the existing PN divisive gain to the PN→KC current only, preserving other KC inputs including APL inhibition at their original scale. Recalibrate all three variants. Primary endpoint is change in real weighted invariance against its same-seed stock reference. The two corrections are tested individually. The noisy top-1 endpoint remains at matched loudness for both.

## Reciprocal block test, declared before running

Use fresh networks 61089 and 61090, selftest streams 618900 and 619000, and the next 32 seeds per network for recognition. Restore the real ORN→PN block alone on a fully rewired background. Primary endpoint is recovery of the stock real-minus-shuffled target/decoy ratio. In a separate hybrid, restore all real LN blocks on a fully rewired background. Its primary endpoint is the decrease in weighted loudness invariance from fully shuffled toward real. For direct comparison on the same two seeds, also shuffle each of these two blocks separately on a real background. Measure the same five endpoints and both readouts for every hybrid and the full real, rewired and random references. This tests how much the original block effects depend on the surrounding network.

## Measurements

Each pair of numbers gives MBON-weighted cosine / plain binary-KC cosine. KC activity is the percentage of KCs active under the selftest sampling scheme. Ratio, decoy approach, active percentage and invariance are the means across two equal-sized seed panels. Top-1 is correct picks out of 64 paired noisy trials, at −60 dBm. Each raw JSON line contains all 10 per-target results and 32 trial outcomes for each readout. File names identify the network seed. Each seed draws its controls, calibration odors and test stimuli independently. All variants within a seed share the calibration odors and test stimuli.

### Single-block shuffles on real wiring, networks 61084 and 61086

| Wiring | Target/decoy | Decoy approach | KC active % | Invariance | Top-1 /64 |
|---|---:|---:|---:|---:|---:|
| Real | 5.305 / 5.650 | .201 / .188 | 10.67 | .232 / .237 | 26 / 23 |
| Fully rewired | 2.273 / 2.269 | .444 / .444 | 10.12 | .563 / .577 | 28 / 25 |
| Random | 3.864 / 3.721 | .264 / .271 | 13.17 | .139 / .220 | 33 / 35 |
| ORN→PN | 2.216 / 2.308 | .458 / .439 | 10.67 | .093 / .109 | 29 / 31 |
| PN→KC | 6.419 / 6.147 | .170 / .175 | 10.82 | .218 / .234 | 24 / 24 |
| Any LN | 5.667 / 6.091 | .189 / .176 | 9.77 | .639 / .629 | 21 / 24 |
| KC→MBON | 5.305 / 5.650 | .201 / .188 | 10.67 | .232 / .238 | 26 / 23 |
| Any APL | 5.305 / 5.650 | .201 / .188 | 10.67 | .232 / .237 | 26 / 23 |
| Remaining blocks | 5.262 / 5.577 | .204 / .191 | 11.15 | .212 / .216 | 23 / 24 |

ORN→PN shuffling raised the weighted decoy score from .201 to .458, erasing the real ratio advantage. PN→KC shuffling increased the ratio. Under full rewiring, zero per-KC MBON weights changed on either seed because synapse counts travel with their presynaptic end within the KC→MBON block. KC→MBON rewiring did change 11,958 / 11,999 count-matrix entries, so recurrent dynamics can change slightly. The single APL neuron admits zero double-edge swaps in its incident blocks. Its control changed zero entries and cannot determine APL's physiological contribution.

### LN sub-blocks and two calibration interventions, networks 61087 and 61088

| Wiring and model | Target/decoy | Decoy approach | KC active % | Invariance | Top-1 /64 |
|---|---:|---:|---:|---:|---:|
| Stock real | 4.408 / 4.532 | .239 / .230 | 11.34 | .312 / .305 | 23 / 22 |
| Stock rewired | 2.426 / 2.345 | .414 / .428 | 10.21 | .664 / .677 | 22 / 22 |
| Stock random | 4.023 / 3.902 | .252 / .258 | 11.90 | .185 / .221 | 26 / 26 |
| Equal ORN totals, real | 5.473 / 5.540 | .204 / .197 | 11.11 | .385 / .379 | 22 / 22 |
| Equal ORN totals, rewired | 2.679 / 2.609 | .375 / .385 | 10.10 | .653 / .665 | 23 / 24 |
| Equal ORN totals, random | 4.465 / 4.342 | .227 / .231 | 10.98 | .371 / .228 | 31 / 30 |
| Normalize PN current only, real | 4.497 / 4.634 | .235 / .226 | 11.13 | .542 / .533 | 22 / 19 |
| Normalize PN current only, rewired | 2.427 / 2.345 | .414 / .428 | 10.23 | .812 / .817 | 22 / 21 |
| Normalize PN current only, random | 3.661 / 3.456 | .277 / .291 | 12.82 | .356 / .396 | 23 / 26 |
| Shuffle ORN→LN | 4.374 / 4.499 | .241 / .231 | 11.33 | .314 / .308 | 21 / 22 |
| Shuffle PN→LN | 4.449 / 4.596 | .237 / .227 | 11.01 | .391 / .381 | 22 / 20 |
| Shuffle LN→LN | 4.498 / 4.654 | .234 / .224 | 10.78 | .430 / .420 | 21 / 20 |
| Shuffle LN→PN | 4.518 / 4.673 | .233 / .223 | 10.76 | .388 / .378 | 21 / 20 |

Both corrections improved mean real invariance. Fully rewired scored higher under each correction. Real weighted top-1 fell from 23/64 to 22/64 under each correction. ORN→LN shuffling alone barely changed mean invariance. LN recurrence and the PN/LN connections each shifted it. The only other occupied LN-related block is LN→ORN. The model clamps ORNs to the external drive on every step.

### Reciprocal block swaps, networks 61089 and 61090

| Wiring | Target/decoy | Decoy approach | KC active % | Invariance | Top-1 /64 |
|---|---:|---:|---:|---:|---:|
| Stock real | 5.613 / 6.050 | .190 / .177 | 10.24 | .255 / .260 | 23 / 22 |
| Stock rewired | 2.276 / 2.273 | .443 / .444 | 9.70 | .741 / .750 | 21 / 19 |
| Stock random | 4.016 / 4.222 | .252 / .239 | 12.00 | .205 / .197 | 28 / 29 |
| Shuffle ORN→PN in real | 2.189 / 2.267 | .464 / .446 | 10.01 | .142 / .156 | 23 / 24 |
| Shuffle LN in real | 6.040 / 6.629 | .178 / .165 | 9.39 | .766 / .750 | 22 / 24 |
| Restore real ORN→PN in shuffled | 7.035 / 7.215 | .158 / .154 | 9.44 | .670 / .668 | 20 / 21 |
| Restore real LN in shuffled | 2.210 / 2.211 | .456 / .456 | 10.42 | .101 / .111 | 19 / 19 |

Real ORN→PN connectivity was sufficient to recover the clean selftest ratio on a fully shuffled background. Restoring the real LN connections reduced the shuffled circuit's loudness invariance. The sizes of both effects depend on the surrounding wiring.

### Stock controls across all six DEV networks

| Network | Selftest seed | Recognition seeds | Weighted target/decoy real, rewired, random | Weighted correct /32 | Plain correct /32 |
|---|---:|---|---|---|---|
| 61084 | 618400 | 618401–618432 | 5.632, 2.109, 3.999 | 13, 13, 13 | 11, 10, 15 |
| 61086 | 618600 | 618601–618632 | 4.978, 2.436, 3.729 | 13, 15, 20 | 12, 15, 20 |
| 61087 | 618700 | 618701–618732 | 4.125, 2.390, 4.002 | 10, 10, 14 | 10, 11, 13 |
| 61088 | 618800 | 618801–618832 | 4.691, 2.462, 4.044 | 13, 12, 12 | 12, 11, 13 |
| 61089 | 618900 | 618901–618932 | 5.342, 2.190, 4.276 | 9, 6, 15 | 9, 4, 13 |
| 61090 | 619000 | 619001–619032 | 5.884, 2.363, 3.756 | 14, 15, 13 | 13, 15, 16 |

The best DEV candidate is the original matched-loudness target/decoy ratio. Real beat both controls on all six seeds. For 60 target identities the mean weighted ratio was 5.109 real, 2.325 rewired and 3.968 random. The replayed target itself scored 1.000 in every full variant on every target. The advantage therefore measures rejection of unrelated adverts. At −60 dBm the original noisy 10-way test yielded 72/192 real, 71/192 rewired and 87/192 random correct with MBON weighting. Plain cosine gave 67, 66 and 90 correct. This DEV study does not establish a held-out Rule 1 result.

### Reproduction

From the worktree root, the launcher sets the requested interpreter, worktree PYTHONPATH, single-thread limits, nice prefix and an 85-second timeout. Each invocation prints one raw JSON record per condition. The six result files are named `block-<network>.jsonl` in the same directory as the launcher.

```sh
sh docs/research/hill-climb/run-block-readout.sh 61084
sh docs/research/hill-climb/run-block-readout.sh 61086
sh docs/research/hill-climb/run-block-readout.sh 61087 --followup
sh docs/research/hill-climb/run-block-readout.sh 61088 --followup
sh docs/research/hill-climb/run-block-readout.sh 61089 --reciprocal
sh docs/research/hill-climb/run-block-readout.sh 61090 --reciprocal
```

For an additional DEV run, supply a fresh network seed from the worktree seed ledger. The selftest seed is 610000 + 100 × (network − 61000), with the next 32 seeds used for noisy recognition. The original steering simulation and pre-registered unequal-loudness recognition task were outside this experiment.
