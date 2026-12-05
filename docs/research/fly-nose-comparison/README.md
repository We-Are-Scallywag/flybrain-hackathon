# Does the circuit help the robot reach the phone?

The existing circuit, a conventional RSSI probe-and-turn controller and a packet-presence ablation each reached the goal in **2 of 16** paired captured-room cases. All three reached it only from the two directly aligned headings. This diagnostic found a change in behavior from the circuit on 14 cases, with zero extra arrivals.

## What ran

The [runner](compare.py) uses team [revision ed6d4f4](https://github.com/We-Are-Scallywag/flybrain-hackathon/tree/ed6d4f4efc10c5132e850a9c0f7ecdfcfa6de340). [Results for all 48 runs](results.json) contain arrivals, travel distance, closest approach, emitted command counts, interventions and a hash of each timestamped command and receiver decision sequence.

- Two starts in metres, (0, 7) and (1, 6), each exactly 1 m from the target at (1, 7). The decoy is at (0, 5). Each start uses eight equally spaced headings from 0° to 315°. This fixed panel was chosen before running the comparison. Angles are counterclockwise from +x in the capture's DXF frame. The possible routes overlap. These are deterministic cases, so a 2/16 result is a case count, with no estimate of field success probability.
- A rectangular arena from (−1.39, 3.61) to (5.02, 9.60) uses captured walls and furniture, closed doors, point kinematics and 0.12 m obstacle clearance. The simulated judge stops at 0.07 m from the target, using simulator coordinates. Each run is capped at 15 simulated seconds. The speed during a lease is 0.6 m/s and in-place turn speed is π rad/s.
- All policies use the same enrollment, observation schema and local stop logic. Each first 500 ms observation is used to teach or initialize, with no action. Later actions are limited to 250 ms within each 500 ms window. Policies receive observations only. Their own trajectories determine subsequent RSSI. No trial uses a measured radio trace. The distance-only field emits five target and five decoy packets per window and has no independent fading or dropouts. It cannot supply a different reading merely because a stationary antenna rotates.
- The conventional baseline takes another forward probe unless the previous forward probe yielded a lower target-window median RSSI, in which case it turns left once and probes again. It receives no position or beacon bearing. The presence-only ablation replaces the circuit's similarity with 1 for a present target and 0 for a missing target, keeping teaching timing, Brian's surge/cast state machine, command duration and motion supervision. The connectome policy is unchanged, calibrated with seed 0. Each circuit trial starts with a fresh teaching pattern. Each control was specified before running the panel.
- The two directly aligned runs arrived at 4.05 simulated seconds after 0.93 m, identically across all policies. In one opposed start, (0, 7) at 180°, the circuit requested four forward actions, 13 left turns and 12 right turns. Its closest distance was the initial 1 m. Turning in place cannot sample a new point in this synthetic field. The enrolled-UUID filter also removes decoys before the circuit sees a sample. This task cannot demonstrate learned identity discrimination.

## Reproduce

Use the pinned team checkout as the data and import root. Set `COMPARISON` to this directory's absolute path if it is outside that checkout.

```sh
export COMPARISON="$PWD/docs/research/fly-nose-comparison"
export TEAM_ROOT=/absolute/path/to/flybrain-hackathon
export PYTHONPATH="$TEAM_ROOT:$TEAM_ROOT/flybrain/demos/fly-nose/src:$TEAM_ROOT/flybrain/packages/flybrain-data/src"
export OPENBLAS_NUM_THREADS=4
uv run --no-project --python 3.12 --with numpy==2.5.5 --with pandas==3.1.2 --with pyarrow==26.0.1 \
  python "$COMPARISON/compare.py" "$TEAM_ROOT/fly_nose_io/rooms/50x10kh6/openplan3d-project.zip" /tmp/fly-nose-comparison.json
diff "$COMPARISON/results.json" /tmp/fly-nose-comparison.json
```
