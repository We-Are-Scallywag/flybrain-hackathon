1. **ORN→PN wiring carries the clearest DEV advantage: rejection of unrelated adverts at matched loudness.** Across six networks, the mean target/decoy ratio was **5.109 real / 2.325 shuffled / 3.968 random**. Real won on every seed. On reciprocal-test seeds 61089–61090, shuffling only ORN→PN dropped real from 5.613 to 2.189. Restoring real ORN→PN raised shuffled from 2.276 to 7.035. [hill-climb-log.md:71](/Users/brianburkett/Projects/we-are-scallywag/scallywag-labs/flybrain-x-c2/docs/research/hill-climb-log.md:71)

2. **LN wiring carries much of the loudness-invariance loss.** On those same seeds, invariance was .255/.741/.205 in real/shuffled/random order. Shuffling LN connections raised real to .766. Restoring real LN connections lowered shuffled to .101. [hill-climb-log.md:75](/Users/brianburkett/Projects/we-are-scallywag/scallywag-labs/flybrain-x-c2/docs/research/hill-climb-log.md:75)

3. **Plain KC cosine failed to improve noisy recognition.** Across 192 matched-loudness ten-way picks, weighted cosine scored **72/71/87** correct and plain cosine **67/66/90**. Full rewiring preserved every KC’s summed MBON output weight. The single APL neuron admitted zero swaps, so its functional contribution is unresolved. [hill-climb-log.md:45](/Users/brianburkett/Projects/we-are-scallywag/scallywag-labs/flybrain-x-c2/docs/research/hill-climb-log.md:45) [hill-climb-log.md:92](/Users/brianburkett/Projects/we-are-scallywag/scallywag-labs/flybrain-x-c2/docs/research/hill-climb-log.md:92)

**Block experiment, seeds 61084 and 61086.** Top-1 shows weighted/plain correct out of 64. [hill-climb-log.md:33](/Users/brianburkett/Projects/we-are-scallywag/scallywag-labs/flybrain-x-c2/docs/research/hill-climb-log.md:33)

| Wiring | Target/decoy | Decoy | KC active | Invariance | Top-1 |
|---|---:|---:|---:|---:|---:|
| Real | 5.305 | .201 | 10.67% | .232 | 26/23 |
| Shuffled | 2.273 | .444 | 10.12% | .563 | 28/25 |
| Random | 3.864 | .264 | 13.17% | .139 | 33/35 |
| Shuffle ORN→PN | 2.216 | .458 | 10.67% | .093 | 29/31 |
| Shuffle PN→KC | 6.419 | .170 | 10.82% | .218 | 24/24 |
| Shuffle LN | 5.667 | .189 | 9.77% | .639 | 21/24 |
| Shuffle KC→MBON | 5.305 | .201 | 10.67% | .232 | 26/23 |
| Shuffle APL | 5.305 | .201 | 10.67% | .232 | 26/23 |
| Shuffle remaining blocks | 5.262 | .204 | 11.15% | .212 | 23/24 |

**Mechanism tests, seeds 61087–61088.** Stock invariance was .312/.664/.185. Equalizing ORN drive per glomerulus gave .385/.653/.371. Normalizing PN→KC current alone gave .542/.812/.356. Both fixes reduced real weighted picks from 23 to 22/64. Separate ORN→LN, PN→LN, LN→LN and LN→PN shuffles gave real-background invariance of .314, .391, .430 and .388. [hill-climb-log.md:51](/Users/brianburkett/Projects/we-are-scallywag/scallywag-labs/flybrain-x-c2/docs/research/hill-climb-log.md:51)

**Best candidate:** teach and replay one three-field advert at −60 dBm. Divide its weighted approach by mean approach to 40 unrelated adverts, then average over targets. Every replay scored 1.000. This supports decoy rejection on DEV; Rule 1 awaits confirmation. Fresh DEV reproduction: `sh docs/research/hill-climb/run-block-readout.sh 61091`. [Per-run seeds and commands](/Users/brianburkett/Projects/we-are-scallywag/scallywag-labs/flybrain-x-c2/docs/research/hill-climb-log.md:83)

**Diff:** [model.py:93](/Users/brianburkett/Projects/we-are-scallywag/scallywag-labs/flybrain-x-c2/flybrain/demos/fly-nose/src/fly_nose/model.py:93) +11/−2 adds opt-in PN-only normalization. Added evaluator, launcher, log and six raw files. Seed 61083 produced zero rows and was retired. The sandbox rejected `nice`; completed runs used one numerical thread and took under 63 seconds each.