# Removing the extra offset from the receptor input

DoOR's values already include each receptor’s spontaneous rate. For example, Or2a responding to 2-heptanone has a value of 39 in Hallem and Carlson’s Table S1. DoOR records 47, including the spontaneous rate of 8. The frozen Fly Nose code added that 8 again before rectification and per-odor scaling. The same transform was used for every model. All 2,530 tabulated cells (including 775 negative odor-evoked responses) agree with the original table after this subtraction. [Primary supplementary Table S1](https://ars.els-cdn.com/content/image/1-s2.0-S0092867406003631-mmc1.pdf) · [Reconciliation](../cross_study/primary_reconciliation.json) · [DoOR methods](https://doi.org/10.1038/srep21841)

| Frozen DEV input convention | Native FlyWire | Role shuffle | Random wiring | Receptor mean |
|---|---:|---:|---:|---:|
| DoOR + a second spontaneous offset (original experiment) | 91.72% | 8.42% | 8.67% | 99.08% |
| DoOR as distributed | 96.69% | 8.14% | 7.75% | 99.67% |
| Positive component of the published odor-evoked response | 98.72% | 8.94% | 7.47% | 99.83% |

Removing the extra offset increased native and receptor-mean accuracy on these 55 development chemicals. The same controls received the same 3,600 query/network rows in each comparison. These measurements quantify sensitivity on the existing development panel. The registered confirmation analyses retain their original input convention. [Frozen sensitivity protocol](PROTOCOL.md) · [Original DEV](../olfactory_reliability/dev/summary.json) · [As distributed](as_distributed/summary.json) · [Positive odor-evoked change](positive_evoked/summary.json)

Run each transform from the repository root in the environment described by the [original evaluator](../olfactory_reliability/README.md). Choose new output directories.

```bash
python -m fly_nose_io.competition.baseline_sensitivity.run as_distributed --out /tmp/odor-distributed
python -m fly_nose_io.competition.baseline_sensitivity.run positive_evoked --out /tmp/odor-evoked
```
