Waiting for the diagnostic script to finish inspecting calibration and layer dynamics across the three variants on DEV seed 61000.
Waiting for the single-glomerulus and calibration inspection on connectome to complete.
Waiting for the pack audit script to finish printing the per-glomerulus breakdown.
Waiting for the seed 61000 baseline and control-pack caching run to complete.
Waiting for the 8-configuration ablation suite on DEV seed 61000 to finish; early output already shows `fix_divnorm` jumping connectome invariance from 0.21 to 0.98.
Waiting for the remaining ablation configs (`H4b`, `H6a`, `H6b`) in task-46 to complete.
Waiting for DEV seed 61001 baseline to finish (machine load dropped, cached in 8.9s).
Waiting for the 3-seed DEV validation (300 trials per config) across H0, H1+H4a, H6a, H6b, and H6c to complete.
Waiting for the 3-seed DEV verification (300 recognition trials + 30 selftest targets) on the updated `model.py` to complete.
### (a) Ranked Audit Findings

1. **579× glomerular gain skew vs. `rewired`/`random` equalization** ([encoder.py](file:///Users/brianburkett/Projects/we-are-scallywag/scallywag-labs/flybrain-x-g2/flybrain/demos/fly-nose/src/fly_nose/encoder.py#L51-L59), [controls.py](file:///Users/brianburkett/Projects/we-are-scallywag/scallywag-labs/flybrain-x-g2/flybrain/packages/flybrain-data/src/flybrain_data/controls.py#L73-L145), [model.py](file:///Users/brianburkett/Projects/we-are-scallywag/scallywag-labs/flybrain-x-g2/flybrain/demos/fly-nose/src/fly_nose/model.py#L31-L40)): Raw `ORN->PN` synapse sums span 205× (`DA3` 21 vs `DP1m` 4,305; ORNs 5–66), causing 579× single-glomerulus `PN_sum` range in connectome vs 176× in `rewired`. `rewired` preserves role-block degrees/pre-weights/signs and exact `kc_weight` (`|KC->MBON|`) but smears `ORN->PN` across all PNs; `random` adds direct `ORN->KC` shortcuts and gives 1-edge `APL` gain `2.4e7`.
2. **Zombie KC readout masks APL/recurrent dynamics** ([model.py](file:///Users/brianburkett/Projects/we-are-scallywag/scallywag-labs/flybrain-x-g2/flybrain/demos/fly-nose/src/fly_nose/model.py#L21-L22), [model.py](file:///Users/brianburkett/Projects/we-are-scallywag/scallywag-labs/flybrain-x-g2/flybrain/demos/fly-nose/src/fly_nose/model.py#L93), [model.py](file:///Users/brianburkett/Projects/we-are-scallywag/scallywag-labs/flybrain-x-g2/flybrain/demos/fly-nose/src/fly_nose/model.py#L177)): With `LEAK=0.5`, any KC spiking at step 1 (pre-APL) decays geometrically (`0.5^14≈6e-5>0`). On seed 61000 connectome, `r[KC]>0` is `10.0%` (median `5e-5`), while steady-state `pre[KC]>theta` is `0.047%`.
3. **Divisive norm scales `APL->KC` & stale `pn_ref` clips quiet odors** ([model.py](file:///Users/brianburkett/Projects/we-are-scallywag/scallywag-labs/flybrain-x-g2/flybrain/demos/fly-nose/src/fly_nose/model.py#L88-L90), [model.py](file:///Users/brianburkett/Projects/we-are-scallywag/scallywag-labs/flybrain-x-g2/flybrain/demos/fly-nose/src/fly_nose/model.py#L126-L144)): `inp[KC]*=min(pn_ref/total,20)` scales `APL->KC` (45k syn) alongside `PN->KC`. `PN` is calibrated before `LN` turns on; `pn_ref` is frozen before `APL` turns on (`162.0` vs `57.1` after `APL->PN` 1,732 GABA syn, vs `47.4` `rewired`), clipping connectome at `NORM_MAX=20` on quiet odors (`inv=0.21`). `MBON` (`MBON->APL` 964 syn) is calibrated after `_set_theta`.
4. **Mis-signed inhibitory LNs & pack notes** ([build.py](file:///Users/brianburkett/Projects/we-are-scallywag/scallywag-labs/flybrain-x-g2/flybrain/demos/fly-nose/src/fly_nose/build.py#L30-L31), [build.py](file:///Users/brianburkett/Projects/we-are-scallywag/scallywag-labs/flybrain-x-g2/flybrain/demos/fly-nose/src/fly_nose/build.py#L45-L50), [build.py](file:///Users/brianburkett/Projects/we-are-scallywag/scallywag-labs/flybrain-x-g2/flybrain/demos/fly-nose/src/fly_nose/build.py#L107), [flybrain_data/build.py](file:///Users/brianburkett/Projects/we-are-scallywag/scallywag-labs/flybrain-x-g2/flybrain/packages/flybrain-data/src/flybrain_data/build.py#L147-L148)): APL is `-1` (GABA), but 20 `serotonin` (`lLN1`/`lLN2` GABAergic types) + 4 `dopamine` ALLNs get `+1` (35k `LN->PN`, 53k `LN->LN` syn), making LN feedback net excitatory; 4 ORNs are `-1` (GABA). Threshold `>=5` keeps 86.2% `ORN->PN` (not 94–96%), 44.4% `ORN->LN`, 3.0% `KC->KC`. Right-only drops contralateral ORN inputs; `VM6l/m/v` ORNs lack matching `VM6` PN labels (unused by model).

### (b) DEV Experiments (All Applied Identically to Real / Shuffled / Random)

Metrics (pre-stated): Selftest `T/D`, `inv` (trial seeds `610000+`), noisy quieter-target `recog` top-1 (`611000+`, 100/seed), matched-loudness `match` top-1 (`612000+`, 100/seed). Format: `real / rewired / random`.

| Exp (DEV net seeds) | `T/D` | `inv` | `recog` top-1 | `match` top-1 |
|---|---|---|---|---|
| **H0** Baseline (`61000-02`, n=300) | 4.91 / 2.34 / 6.01 | .29 / .73 / .46 | 29.0 / 36.7 / 32.0% | 36.7 / 37.7 / 35.3% |
| **H0** (`61000`, n=100) | 4.18 / 2.13 / 4.38 | .21 / .77 / .14 | 26 / 40 / 23% | 36 / 40 / 51% |
| **H1** DivNorm `PN->KC` only + cap + `pn_ref` (`61000`) | 5.02 / 2.22 / 3.83 | .98 / 1.00 / .40 | 33 / 41 / 31% | 35 / 40 / 55% |
| **H2a** `pre>theta` readout only (`61000`) | 3.26 / 3.24 / 4.63 | .27 / .23 / .32 | 19 / 13 / 28% | 29 / 32 / 35% |
| **H3a** H1 + cal order + `pre>theta` (`61000`) | 3.01 / 2.11 / 3.84 | .92 / .78 / .43 | 33 / 34 / 37% | 31 / 41 / 54% |
| **H3b** H1 + cal order + continuous `max(pre-θ,0)` (`61000`) | 3.45 / 2.10 / 6.10 | .99 / .89 / .59 | 32 / 34 / 47% | 34 / 41 / 48% |
| **H4a** Encoder ORN-count norm only (`61000`) | 5.81 / 2.52 / 6.98 | .35 / .77 / .45 | 37 / 31 / 23% | 35 / 31 / 36% |
| **H4b** H3a + ORN-count norm (`61000`) | 3.11 / 2.41 / 4.64 | .90 / .80 / .51 | 35 / 31 / 34% | 37 / 32 / 49% |
| **H6a** H3a + fractional-input `W[i,:]/=‖W[i,:]‖₁` (`61000`) | 4.47 / 1.30 / 1.88 | .55 / .73 / .73 | 40 / 26 / 27% | 40 / 29 / 26% |
| **H6b** H3b + fractional-input (`61000`) | 6.17 / 1.17 / 1.44 | .53 / .84 / .84 | 41 / 27 / 27% | 39 / 38 / 26% |
| **Final `model.py` (=H6b)** (`61000-02`, n=300) | **5.99 / 1.16 / 2.28** | .51 / .87 / .63 | **42.7 / 28.7 / 27.3%** | — |

### (c) Best Candidate for Real-Wiring Advantage

- **Task & Metric:** Pre-registered noisy quieter-target recognition top-1 accuracy (10 candidates, target −85..−70 dBm, 9 decoys −60..−50 dBm) and selftest `T/D` under fixed [model.py](file:///Users/brianburkett/Projects/we-are-scallywag/scallywag-labs/flybrain-x-g2/flybrain/demos/fly-nose/src/fly_nose/model.py) (H6b).
- **DEV 3-seed result (300 trials):** `connectome` **42.7%** (MRR 0.593) vs `rewired` **28.7%** (+14.0 pp, 95% CI +7.3 to +20.7, McNemar `p=3.89e-5`) and `random` **27.3%** (+15.3 pp, 95% CI +8.7 to +22.3, `p=1.64e-5`). Selftest `T/D`: **5.99** vs **1.16** (+4.83, CI +4.28..+5.43) and **2.28** (+3.71, CI +3.03..+4.43).
- **Reproduce on DEV seeds:**
```bash
PYTHONPATH=flybrain/demos/fly-nose/src:flybrain/packages/flybrain-data/src nice -n 10 \
/Users/brianburkett/Projects/we-are-scallywag/scallywag-labs/flybrain-hackathon/flybrain/.venv/bin/python -c '
import numpy as np; from fly_nose.model import FlyNose, load_variant; from fly_nose.recognition import make_trial, evaluate
for v in ("connectome","rewired","random"):
  c=[evaluate(make_trial(611000+i),v,n)["correct"] for s in (61000,61001,61002) for n in [FlyNose(load_variant(v,s),s)] for i in range((s-61000)*100,(s-61000+1)*100)]
  print(v, f"{100*np.mean(c):.1f}% ({sum(c)}/{len(c)})")'
```

### (d) `git diff` Summary

1 file changed: [model.py](file:///Users/brianburkett/Projects/we-are-scallywag/scallywag-labs/flybrain-x-g2/flybrain/demos/fly-nose/src/fly_nose/model.py) (+54/−23 lines):
- Added per-postsynaptic-neuron L1 fractional-input scaling (`W /= |W|.sum(1)`).
- Split KC input so divisive normalization scales only `PN->KC` (not `APL->KC`), raised `NORM_MAX` to `1e4`.
- Fixed calibration order (3× joint `PN`/`LN`, `MBON` + `pn_ref` refresh before final `_set_theta`).
- Replaced zombie `r[KC]>0` with steady-state `max(pre[KC]-theta, 0)` weighted cosine.
