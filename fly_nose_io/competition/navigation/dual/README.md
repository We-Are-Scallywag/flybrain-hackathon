# Can one-shot fly recognition change which phone the simulated robot reaches?

In 48 new two-source fields, the fly selector reached the taught target **27 times**; choosing the strongest radio source reached it **5 times**. Exact UUID matching reached it 28 times, and a degree-preserving rewired fly model reached it 27 times. This supports a causal role for an identity-sensitive source selector versus following the loudest packet. It does not show a unique navigation benefit from fly topology.

The [protocol](PROTOCOL.md) was committed at `c4c1307` before scoring; the executable selectors and field implementation froze at `e92c362`. Six smoke fields used seeds 3000–3005. Held-out seeds 4000–4047 use new IDs, a random target role, start, heading, two stationary candidate positions, propagation and noise. One synthetic target exemplar at −65 dBm is shown before the trial. Four selectors receive the same information: UUIDs of the two enrolled sessions and independently computed per-source RSSI medians. Each chooses an ID or abstains, and the same short-survey spatial fitter receives that source's median. The fly selector takes the highest learned similarity above the prespecified 0.50 gate. Raw scores come from the full selected 4,337-neuron FlyWire pack with its calibrated readout. We batch all half-integer dBm levels for each enrolled session and cache the resulting scores. The precomputed values use the actual model. Only the two enrolled sources are logged.

The comparator uses the same calibrated routine with role-block degree-preserving rewiring, seed zero. The conventional exact-ID comparator remembers the exemplar UUID, which is a perfect selector whenever it appears. Information about which candidate is the physical target remains with the scorer and trusted safety supervisor. The supervisor vetoes movement whenever packets from the enrolled target are absent, irrespective of source choice. An incorrect choice can still drive the body toward the decoy when both advertise. This common interlock reduces the opportunity to travel toward a decoy in target-absent windows. The learned selector is evaluated upstream from this interlock; it never receives the ground-truth identity for ranking. Both candidates are initially in direct-clearance lanes and are separated by at least 1.2 m. Geometric arrival at *either* source ends the trial. A trial can also end at first obstacle or 45 s timeout.

| Selector driving the shared fitter | Taught phone / 48 | Decoy / 48 | Timeout | Obstacle | Wrong-source choices / nonempty choices |
|---|---:|---:|---:|---:|---:|
| Exact taught UUID | 28 | 0 | 14 | 6 | 0 / 2,500 |
| Strongest RSSI | 5 | 26 | 9 | 8 | 2,021 / 2,702 |
| FlyWire | 27 | 0 | 16 | 5 | 77 / 2,383 |
| Rewired fly | 27 | 0 | 15 | 6 | 18 / 2,595 |

On 24 equal-reference-power fields, fly vs strongest RSSI target arrivals were 14 vs 5. On 24 fields where the decoy had an 8 dB reference-power advantage they were 13 vs 0. Fly vs strongest gave 23 paired target-arrival wins, one loss, 24 ties; +45.8 percentage points (paired field bootstrap 95% interval +31.25 to +60.42, exact sign p=2.98×10⁻⁶). Fly vs rewired was one win and one loss; vs exact UUID it had one loss and no wins. Five of fly’s 77 incorrect choices happened with target packets absent, where no motion was allowed. The other 72 led to accepted motion. All 18 incorrect rewired choices occurred with the target absent. Counts are aggregated windows along each method’s own trajectory; uncertainty is computed on the 48 paired field seeds, not on these correlated windows. All claims are restricted to this synthetic simulator.

## Reproduce

From the team root, run the Python reproducer in a virtual environment. The dense Python calibration is followed by a CSR representation of the same weights, and no rate updates or edges are omitted. Backend numerical checks are in the adjacent [device probe](../../../../docs/research/fly-nose-device/README.md).

```sh
export PYTHONPATH="$PWD:$PWD/flybrain/demos/fly-nose/src:$PWD/flybrain/packages/flybrain-data/src"
OPENBLAS_NUM_THREADS=4 uv run --no-project --python 3.12 --with numpy==2.5.5 --with scipy==1.18.1 --with pandas==3.1.2 --with pyarrow==26.0.1 \
  python -m fly_nose_io.competition.navigation.dual.tournament heldout --out /tmp/dual-rerun
```

The six-field smoke run took 19.54 wall seconds. The 48-field run took 27.21 s on the local ARM CPU with four BLAS threads. [Full held-out results](results/heldout.json) · [Original packet and action logs](results/heldout-traces.jsonl.gz) · [Six smoke fields](results/dev.json)

One decision record is [time_ms, x_m, y_m, heading_rad, {visible UUID: median RSSI}, chosen UUID or null, requested action or null, accepted motion, receiver reason]. The true UUID labels, target and decoy coordinates live in the corresponding case summary. Each trace also includes every packet and the independent end pose. Labels and map coordinates may be displayed during replay only on a viewer/scorer overlay.


## Independent audit

A second complete 192-trial tournament reproduced the summary JSON and compressed packet/decision file byte for byte. A different routine then regenerated the medians from original packet rows, applied each selector, and integrated all accepted motions on the 50 ms clock, checking expiry, safety, terminal pose, traveled distance and adjudication. All 10,719 decision windows and 192 end poses agreed. The 9,859 accepted motion requests each had a currently visible selected source and at least one true-target packet in the current 500 ms window; their durations were 1–250 ms. An absent packet can only be detected once a window closes. These checks concern the simulated receiver, its assumed heading and 50 ms safety clock, not an onboard watchdog.

Both candidates exceeded the neural gate in 203 of 2,515 simultaneous fly windows and 518 of 2,517 simultaneous rewired windows. The fly selected the decoy 72 times in simultaneous windows; the rewired selector always ranked the target first when both appeared. Neither neural policy encountered an equal score within 10⁻⁶ on these simultaneous windows. The strongest-RSSI baseline had 21 exact ties and 1,913 incorrect choices in simultaneous windows. Any tie breaks by lexical UUID. The precomputed rankings use the single taught exemplar and observed per-ID medians; the audit recomputed these decisions without using the robot position or which candidate was closer. Scores from the original dense model, sampled on target and decoy for every seed and both wirings, differed from the independently recomputed sparse readout by at most 1.87×10⁻⁹.

The privileged target-presence bit is still available to the common safety receiver. When a selector asks for the decoy while target packets are absent, that bit prevents motion. The device replay therefore should not be described as fully blind end-to-end identity selection. Geometry only determines trial setup and termination, and each selector uses the same ports and movement limits. Each controller's source decisions can be reconstructed without the safety bit. Flying these policies on a real robot would require new evidence for packet freshness, heading, gait response, stop and re-arm.

With the same environment as above, run `python -m fly_nose_io.competition.navigation.dual.audit`. [Audit counts](results/audit.json) · [Independent checker](audit.py)
