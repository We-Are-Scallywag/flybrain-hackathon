# Contact-aware search on a fresh 75-field panel

The contact-aware controller reached **23/75 targets with 373 simulated contacts**. Brian’s frozen filtered-RSSI controller reached **20/75 with 703 contacts**. The new controller met both preregistered descriptive criteria on this panel. The arrival difference was +4.0 percentage points (paired 95% bootstrap interval −5.3 to +13.3; exact two-sided p = 0.607). The data support a reduction in simulated contact events. Arrival superiority remains uncertain. [Preregistration](PROTOCOL.md) · [Trial rows](results/heldout.csv) · [Paired differences](results/summary.json)

| Outcome on the same 75 fields | Filtered RSSI | Previous spatial | Contact-aware spatial |
| --- | ---: | ---: | ---: |
| Target arrivals | 20 | 25 | 23 |
| Timeouts | 55 | 50 | 52 |
| Collision events | 703 | 1,724 | 373 |
| Mean collision events per field | 9.37 | 22.99 | 4.97 |
| Wrong-target flag on failure | 30 | 26 | 28 |
| Decoy radius touched at any time | 7 | 11 | 14 |
| Mean path length | 18.31 m | 14.70 m | 16.04 m |

Compared with filtered RSSI, the new controller incurred **47% fewer contacts**, an average change of −4.40 per field (95% interval −5.65 to −3.21). It had fewer contacts in 51 fields, tied in 8, and had more in 16. For arrival it won 9, tied 60, and lost 6. It touched a decoy in 7 more trials (+9.3 percentage points, 95% interval +1.3 to +18.7). Wrong-target failure flags changed by −2.7 points (−14.7 to +9.3). Reaching the decoy radius at any time and finishing a failed trial closer to the decoy measure different things. No algorithm in this experiment selects among candidate identities.

Compared with previous spatial search, the recovery change reduced contacts by 78% (−18.01 per field, 95% interval −21.28 to −14.93). It reached two fewer targets (−2.7 points, −12.0 to +6.7; exact p = 0.791). Previous spatial performed best in the scanned venue. No method reached a target behind the staggered two-wall obstacle. [All per-field differences, including collisions and both decoy metrics](results/field_deltas.csv)

| Layout (15 fresh seeds each) | Filtered arrivals / contacts | Previous spatial | Contact-aware spatial |
| --- | ---: | ---: | ---: |
| Open | 9 / 73 | 12 / 139 | 12 / 31 |
| Partial | 7 / 142 | 6 / 368 | 7 / 84 |
| Office | 3 / 90 | 2 / 339 | 2 / 73 |
| Two walls | 0 / 250 | 0 / 508 | 0 / 102 |
| Scanned venue | 1 / 148 | 5 / 370 | 2 / 83 |

## Method and selection

The recovery wraps the existing spatial policy. A contact turns the simulated robot back along its incoming path for a nominal 0.35 m retreat, then directs it laterally toward the less visited side. Both legs use only existing forward and in-place turn commands. A local ring around each encountered obstacle can trigger another escape when a planned forward action approaches it. The policy used a remembered contact to intervene 172 times on the 75 held-out fields. The local map is dead-reckoned from noisy heading and commanded travel. The receiver supplies target-filtered RSSI and the plant reports contact. The code receives neither world coordinates nor the layout, emitter positions or an obstacle-range sensor. The mechanism cannot prevent a first contact; the simulation counts contact events, with no measurement of collision force or physical stopping performance. [Supervisor](recovery.py) · [Frozen spatial estimator](../matched_search/policy.py) · [Unchanged simulator](../../../flybrain/demos/fly-nose/src/fly_nose/sim.py)

The protocol was committed at `b26035c` and the implementation, six-setting training panel, and choice at `f54bb16` before scoring the new fields (91000–91014 × five layouts). The settings all met the filtered contact budget on the **18 training fields**. None beat its eight arrivals. Training chose a 0.35 m keep-out radius and 1.2 m lateral leg, with 6 arrivals and 84 contacts. Previous spatial had 7 and 299; filtered RSSI had 8 and 142. All spatial planning settings were carried over unchanged from the previous experiment. This final iteration was motivated by observing the previous held-out contact excess. The new seed block was untouched during tuning, but the simulator family and three training layouts were already familiar. Conclusions apply to this simulated panel and mechanism. [Six training configurations](results/selected.json) · [144 training runs](results/train.csv) · [Prior experiment](../matched_search/README.md)

## Verification and reproduction

Four contract tests cover unchanged pre-contact behavior, RSSI-independent escape, direction-aware contact memory, and the stale-signal/invalid-heading stop. The independent CSV audit checked all 225 target distances against the 0.5 m arrival radius, all timeouts against 180 seconds, all 75 rows of paired deltas, the joint criterion, and all 36 frozen control trajectories on training against the prior study’s action hashes. Eight worker processes completed training in 1.70 s and held-out scoring in 1.70 s on the host. A five-worker repeat took 2.46 s and reproduced the held-out CSV, paired field deltas and statistical summary byte-for-byte. [Tests](test_recovery.py) · [Audit](audit.py)

Run from the repository root with the same Python 3.12 environment as the [preceding benchmark](../matched_search/README.md).

```sh
export PYTHONPATH="$PWD:$PWD/flybrain/demos/fly-nose/src:$PWD/flybrain/packages/flybrain-data/src"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
runpy() { uv run --no-project --python 3.12 --with numpy==2.5.5 --with scipy==1.18.1 --with pandas==3.1.2 --with pyarrow==26.0.1 python "$@"; }
outdir=$(mktemp -d)
runpy -m unittest -v fly_nose_io.competition.contact_search.test_recovery
runpy -m fly_nose_io.competition.contact_search.run train --workers 8 --output "$outdir"
runpy -m fly_nose_io.competition.contact_search.run heldout --workers 8 --output "$outdir"
cmp "$outdir/heldout.csv" fly_nose_io/competition/contact_search/results/heldout.csv
python fly_nose_io/competition/contact_search/audit.py
```
