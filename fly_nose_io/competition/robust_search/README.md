# Which part of the adverse radio field breaks homing?

The short-distance fit reached the target on 44 of the original 48 mild fields. Adding a spatial signal ripple by itself reduced arrivals to **1/48**. The periodic time-varying shadow alone gave 10/48 and the additional packet outages alone gave 42/48. A time/space-correlated signal model and an active scouting policy each retained strong mild-field performance on 48 fresh paired seeds. Neither reliably restored performance under the combined stress.

## What the original traces show

We fed the old controller all observations from its archived mild and adverse-radio runs, verified every issued action matched, and checked that the receiver accepted every nonstop request in those windows. With actual logged positions we then measured the fit's source-location error and the residual signal fluctuation at the true source. Truth was available only to the auditor. The archived records sample RSSI over the previous 500 ms, including any motion inside that window; their last pose is the window endpoint. This timing approximation is common to both field conditions. [Replay audit and per-seed metrics](audit.json) · [Audit source](audit.py)

| Median across the 48 old seeds | Mild | Combined stress |
|---|---:|---:|
| Final fitted-source position error | 0.081 m | 1.072 m |
| Maximum nominal vs actual odometry error in each run | 0.046 m | 0.016 m |
| RSSI residual SD at true source, using actual positions | 1.09 dB | 3.22 dB |
| RSSI residual SD at best-fitting grid point, using nominal odometry | 0.91 dB | 2.60 dB |

The stressed fit often accepted a wrong emitter location with a smaller residual than the true source. The factorial diagnostic preserved all base noise samples, geometry and motion limits. We exposed the original policy to all eight combinations of new nuisance terms on these same seeds. Empty and full combinations reproduced every summary field in all 96 archived endpoint records. This isolates total effects in this synthetic generator, including how altered measurements change each subsequent path.

| Synthetic addition | Arrivals out of 48 |
|---|---:|
| None | 44 |
| Extra two-second outages only | 42 |
| Temporal only | 10 |
| Temporal and outages | 12 |
| Spatial only | 1 |
| Spatial and outages | 5 |
| Spatial and temporal | 1 |
| Spatial, temporal and outages | 0 |

The spatial stress contains two nonparallel sinusoidal ripples. It can represent local peaks unrelated to distance. Its amplitudes, spatial periods and indoor prevalence remain unmeasured. [Factorial protocol](ATTRIBUTION.md) · [Results](results/components.json) · [Complete traces](results/components-traces.jsonl.gz)

## Fresh engineering comparison

We added a candidate-emitter fit using generalized least squares, with separate spatial and temporal residual covariance and unknown common transmit power. The second candidate occasionally scouts a nearby waypoint using disagreement across plausible emitter positions, exploration of new ground and travel cost. The search model is aperiodic and receives no simulator phase, spatial frequencies, layout, coordinates or seed. It fits a 61×61 grid in a relative dead-reckoned frame from the same enrolled session's RSSI windows. Covariance is an engineering assumption; timing and memory on an embedded device have not been measured. We reuse the original one-lease fitted-source, local-gradient, and probe policies as comparators. These are conventional search algorithms. The brain receives no attribution from this experiment.

Both new policies selected a two-lease (nominally 0.30 m) forward survey on each of two perpendicular directions during development. Design and reserved seeds are in commit 7dcb567; both methods, lengths and development results were frozen in 26a1e99 before opening 6100–6147. The 48 held-out seeds per field share all starting conditions and noise schedules across methods. The trial arena samples clear direct routes in captured geometry. Every method has a 45 s deadline, a 7 cm arrival radius and an independent obstacle stop. [Frozen protocol](PROTOCOL.md) · [Development scores](results/dev.json) · [Held-out cases, failures and paired contrasts](results/heldout.json)

| Policy | Mild arrivals / 48 | Stress arrivals / 48 | Stress obstacles | Stress timeouts | Stress mean closest approach |
|---|---:|---:|---:|---:|---:|
| Legacy fitted source | 38 | 1 | 4 | 43 | 0.93 m |
| Local gradient | 6 | 3 | 10 | 35 | 0.69 m |
| One-step RSSI probe | 7 | 6 | 14 | 28 | 0.71 m |
| Correlated fit | 39 | 2 | 5 | 41 | 1.06 m |
| Correlated fit with scouting | 39 | 4 | 6 | 38 | 0.90 m |

On stressed seeds, the scout gained four arrivals missed by the old fit and lost one that fit reached. The paired difference was +6.25 points, with a bootstrap 95% interval −2.08 to +14.58 points. It still finished fewer cases than the simple probe. Results support measuring the venue's actual spatial RSSI variation before claiming a robust controller. Collect repeated traversals and stationary dwell measurements at marked receiver positions using the same enrolled phone and receiver, record orientation, and reserve independent positions for physical validation. An extra safety intervention cannot by itself recover a missing source location. [Held-out raw packets, delivered windows, actions and sampled positions](results/heldout-traces.jsonl.gz)

## Reproduce

From the repository root, with the dependencies used by the existing navigation models:

```sh
export PYTHONPATH="$PWD/flybrain/demos/fly-nose/src:$PWD/flybrain/packages/flybrain-data/src"
export OPENBLAS_NUM_THREADS=1
uv run --no-project --python 3.12 --with numpy==2.5.5 --with pandas==3.1.2 --with pyarrow==26.0.1 \
  python -m unittest -v fly_nose_io.competition.robust_search.test_search
```

In that environment run `python -m fly_nose_io.competition.robust_search.audit`, `python -m fly_nose_io.competition.robust_search.run dev`, `python -m fly_nose_io.competition.robust_search.run heldout`, and `python -m fly_nose_io.competition.robust_search.ablate`. The scored run reads the frozen survey lengths from [selected.json](selected.json). The tests check recursive whitening against a separate full dense generalized least-squares solve, invariance to a constant transmit-power shift, and missing-window action/odometry behavior.
