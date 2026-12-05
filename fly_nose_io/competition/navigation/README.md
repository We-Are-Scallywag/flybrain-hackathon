# Active search in the captured room

A receiver can learn a direction by walking a short distance, turning, then sampling somewhere else. On 48 held-out simulated fields, fitting an emitter position to those samples reached the target **32 times**. A conventional one-step RSSI probe reached it **5 times**. Adding a fly-similarity gate to the fit gave the same 32 arrivals. A separate transfer experiment found that the fit failed in every trial when exposed to stronger synthetic fading.

## What ran

All radio and motion constants are synthetic. The geometry is the team's OpenPlan3D scan, SHA-256 `39470a19fb278872989d1e1610e43b60c34d971011261e48b7e6f074c78b2db7`. The generator samples two reachable poses 0.9–1.8 m apart along a straight clear lane in the captured arena and draws initial heading uniformly. The scorer stops a point robot inside a 0.07 m radius, at the first 0.12 m clearance violation, or after 45 s. The motion model uses 0.56–0.64 m/s per trial, π rad/s turning and 50 ms integration. The fitter estimates relative displacement at a nominal 0.6 m/s with observed heading. It receives no world position, target bearing, field parameters or obstacle map.

Each method gets the same target-specific, half-second median RSSI interface as the existing room adapter. Every 100 ms each enrolled source may generate a packet. The base generator adds log-distance path loss, smooth spatial shadow, independent Gaussian jitter (1.2 dB), packet loss (8%) and short whole-window outages. The exponent, transmit power, phases, packet noise and reception schedule are drawn per field. Competing trajectories share the same time-indexed random draws but produce different readings as their positions diverge. Every policy uses the same virtual receiver, 250 ms maximum lease, independent clearance stop and target-presence interlock. A fresh good sample permits a simulated re-arm after loss. This policy has no physical watchdog verification.

The spatial fit assumes a nominal exponent 2. For each candidate position in a grid around the robot's *initial local origin*, it computes the reference transmit power implied by every distinct sampled location, then minimizes variance across those estimates. Two non-collinear motion probes supply the first samples. The robot keeps moving toward the updated fit using bounded commands. The method receives the same signal and motion budget as the reactive comparator and adds a stronger physical prior. This implementation was independently written; the modelling idea comes from unknown-power localization from moving-receiver RSS. The cited emitter localization work did not validate BLE in this venue. [Gorji and Anderson](https://doi.org/10.1016/j.sigpro.2012.11.020)

## Development and held-out trials

[Preregistration](PROTOCOL.md) was committed at `c678cbd`. Twelve independent development fields selected the zero dB margin for the RSSI probe, one forward lease per survey leg and a 0.20 minimum fly similarity for retaining an observation in the gated fitter. The short fit achieved 10/12 development arrivals; the longer fit achieved 7/12. Equal scores used the prespecified tie-break. [Selection and implementation freeze](selected.json) at `7369e43` preceded held-out scoring.

| Policy | Target arrivals / 48 | Obstacle | Timeout | Mean capped time (s) | Median path (m) |
|---|---:|---:|---:|---:|---:|
| Median RSSI, turn after a falling probe | 5 | 16 | 27 | 42.70 | 8.82 |
| Team fly similarity + surge/cast | 2 | 46 | 0 | 43.33 | 2.02 |
| Non-collinear survey + RSS fit | 32 | 3 | 13 | 30.70 | 3.26 |
| Same fit, gated by fly similarity | 32 | 3 | 13 | 30.70 | 3.26 |

Failures receive the full 45 s cap for mean time. Obstacles end trials early, so a short traveled path can reflect a failure. The spatial fit vs one-step probe had 29 paired wins, two losses and 17 ties; +56.25 percentage points in arrival frequency (paired field bootstrap 95% interval +39.6 to +70.8, exact two-sided sign test p=4.63×10⁻⁷). The stock fly and one-step probe tied 45/48. The simple probe won the remaining three. These intervals quantify sampling variation under this generator only. Historical 2/16 results use a different time budget, field law and pose panel.

The gate and the ungated fit had identical arrival outcomes in all 48 cases. The target UUID filter had already eliminated decoys at the observation boundary. **No neural navigation advantage was demonstrated.** The [two-source experiment](dual/README.md) separately feeds each selector both candidate streams before filtering.

## Transfer stress test

[Second protocol](STRESS-PROTOCOL.md) at `c03cf6d`, implementation freeze `c234dba`. Each of 48 fresh seeds (2000–2047) ran twice under the original and stressed field conditions. The latter adds short-wavelength ripple, a time-varying shadow up to 7 dB and a periodic two-second radio outage. All points, nominal propagation, geometry and original packet randomness are shared within a pair. These perturbation magnitudes were chosen for sensitivity testing and have no venue calibration.

| Policy | Original-family arrivals / 48 | Stressed arrivals / 48 |
|---|---:|---:|
| One-step RSSI probe | 2 | 7 |
| Stock fly | 1 | 2 |
| RSS fit | 44 | 0 |
| Fly-gated fit | 44 | 0 |
| Model-free local gradient | 5 | 6 |

The fit's 48 stressed runs ended in 43 timeouts and five obstacle stops. Across the same cases, it lost 44 original-family successes and gained none, a −91.7 percentage-point shift (paired bootstrap 95% interval −97.9 to −83.3). The gradient comparator estimates a local linear slope from displaced samples and steers uphill. It still reached only six stressed targets. The sharp reversal is a reason to measure the venue radio field before drawing any hardware conclusions.

## Reproduce and audit

From the team repository root. The original fly model calibration and readout are reused. Cached activity is input-specific; teaching state remains trial-specific. The unit tests compare cached masks and approach scores against direct model calls after multiple enrollments.

```sh
export PYTHONPATH="$PWD:$PWD/flybrain/demos/fly-nose/src:$PWD/flybrain/packages/flybrain-data/src"
export OPENBLAS_NUM_THREADS=4
uv run --no-project --python 3.12 --with numpy==2.5.5 --with pandas==3.1.2 --with pyarrow==26.0.1 \
  python -m unittest fly_nose_io.competition.navigation.test_navigation
uv run --no-project --python 3.12 --with numpy==2.5.5 --with pandas==3.1.2 --with pyarrow==26.0.1 \
  python -m fly_nose_io.competition.navigation.experiment heldout --out /tmp/heldout-rerun
uv run --no-project --python 3.12 --with numpy==2.5.5 --with pandas==3.1.2 --with pyarrow==26.0.1 \
  python -m fly_nose_io.competition.navigation.transfer --out /tmp/transfer-rerun
```

The development run took 6.91 s, the held-out run 6.55 s, and the transfer run 10.79 s on the on-site ARM host with four BLAS threads. Exact timings vary. A second full 192-trial held-out run reproduced both summary JSON and gzip-compressed traces byte for byte. [Development outcomes](results/dev.json) · [Held-out outcomes and paired analysis](results/heldout.json) · [Transfer outcomes](results/transfer.json)

Each corresponding `*-traces.jsonl.gz` contains one JSON object per trial including all enrolled packet rows, every decision-window observation, requested command, receiver result, sampled pose, and final pose. All simulated time values are milliseconds; coordinates are metres in DXF frame (x = plan.x, y = −plan.y). A row in `windows` contains [observation, requested command or null, accepted motion, receiver reason, [x, y]]. The last 50 ms simulation step for arrival and obstacle detection can precede a window boundary; final coordinates are saved separately. Case seeds and model configurations are in the summary JSON.
