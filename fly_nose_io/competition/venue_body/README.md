# Bittle on the scanned OpenPlan floor

A stationary virtual source sat 24 cm ahead on a clear patch of the captured floor. The unmodified FlyWire olfactory controller and a conventional RSSI probe both moved the articulated Bittle into a 7 cm arrival region at **9.050 simulated seconds**. A second source sat behind a captured wall. Both controllers approached it and the independent geometry sensor canceled an active forward lease at **2.162 simulated seconds**.

![The articulated Bittle enters the clear target region and stops in front of the scanned wall](venue-cutoffs.png)

The images use the recorded terminal joint poses of the fly runs. The gold ring marks the arrival region, and the gold dimension alongside the right robot spans the torso-to-wall distance. The teal box is the wall from the scan. Rendered floor tiles come from the simulator. [Frozen protocol](PROTOCOL.md) · [Four trial summaries and all 59 solid definitions](results/summary.json) · [Raw trial records](results/traces.jsonl.gz).

| Scenario, map coordinates in metres | Fly controller | RSSI probe | Independent observation |
|---|---|---|---|
| Start (0, 7), target (0.24, 7), decoy (−0.16, 6.95) | Arrival at 9.050 s | Arrival at 9.050 s | Closest obstacle during approach was 0.872 m away. Torso entered the goal at 0.06987 m from the source. |
| Start (4.75, 7), target (5.20, 7), decoy (4.59, 6.95) | Obstacle at 2.162 s | Obstacle at 2.162 s | Wall clearance fell from 0.195 m to 0.15997 m. Target and decoy still advertised at cutoff, with last packet RSSI of −64 and −40 dBm. |

In both wall runs the receiver commanded standing on the first 2 ms tick where torso clearance crossed 0.16 m. During the following second the torso moved a further 10.39 mm from its cutoff pose at maximum and approached to 149.86 mm clearance. The engine recorded zero contact points between the robot and the captured solids, including the standing tail. These distances use the torso centre. The hardware sensor, foot clearance, brake timing and approach to an actual wall are unmeasured.

## What was integrated

The original metric ZIP supplies 28 walls and 31 oriented furniture footprints. The importer maps x = plan.x and y = −plan.y. Z runs upward from the scanned floor. Each oriented footprint becomes a static collidable MuJoCo box with its reported height. Closed doors and windows follow the importer's convention. Furniture extends to floor level even for chairs and tables whose legs a full scan might distinguish. The obstacle case faces wall `DC8E173A-7C70-4F85-BF78-CFCF1F6666B1`, a 5.99 m long, 3.4265 m tall wall with no openings. Its centre is x = 5.020 m and its near face is x = 4.945 m. The two starts use chosen placements on this map. The scan supplies no surveyed robot or phone coordinates. [Room archive and conversion](../../rooms/50x10kh6/README.md) · [Shared importer](../../simulation/openplan.py).

Both robot starts face map +x. A rigid transform relates the settled MuJoCo torso origin and yaw to the map start. The engine integrates free-body dynamics and eight leg actuators on a flat floor at 2 ms. The simulated sensor evaluates the distance to each captured solid intersecting the current torso height. Upstream gait and collision parameters remain unchanged. The obstacle sensor is omnidirectional and exact within these boxes. It uses the map as a ranging oracle, with a chosen torso-centred threshold of 0.16 m. Actual range sensors have different fields of view and errors. [Pinned V1 dynamics, gait inventory and rights](../embodied/README.md).

The source and the louder decoy emit synthetic packets as a function of simulated torso position. The wall has no RF attenuation in this fixture. Both sessions are enrolled and the reducer **preselects the target UUID**. Each policy receives one reduced window every 500 ms with target RSSI, heading and safety state. Coordinates and geometry stay outside both policies. The fly policy uses the 4,337-neuron selected olfactory circuit, seed 0. The conventional probe turns left when a forward sample loses RSSI. Both use powered standing, resumed gait phase and 250 ms motion leases. These two separately chosen starting situations demonstrate integration and give identical task outcomes for the two controllers.

## Verification and reproduction

Changing both synthetic emitters by +17 dB changed the packets while preserving every recorded safety tick in the wall run. Removing only the captured wall from the MuJoCo scene and range model produced the same body pose at 2.162 s with **1.32645 m** to the next solid. The robot continued through that tick. Tests also independently recompute all wall clearances against the original wall face, replay the two enrolled streams and check arrival from position. All four tests passed.

Use the Python 3.12 environment and pinned external model checkout from the [embodied experiment](../embodied/README.md). From the repository root run the following Bash commands. The still renderer also requires working EGL.

```bash
export BITTLE_MODEL_DIR=/tmp/flynose-research-mujoco
export OPENBLAS_NUM_THREADS=3
export PYTHONPATH="$PWD/flybrain/demos/fly-nose/src:$PWD/flybrain/packages/flybrain-data/src"
deps=(uv run --no-project --python 3.12 --with mujoco==3.3.7 --with numpy==2.5.5 --with scipy==1.18.1 --with pandas==3.1.2 --with pyarrow==26.0.1 --with pillow)
"${deps[@]}" python -m fly_nose_io.competition.venue_body.run "$BITTLE_MODEL_DIR" --out /tmp/venue-body-repeat
"${deps[@]}" python -m unittest -v fly_nose_io.competition.venue_body.test_venue
MUJOCO_GL=egl "${deps[@]}" python -m fly_nose_io.competition.venue_body.render_still "$BITTLE_MODEL_DIR"
```

Each compressed JSONL row holds one trial. `safety_ticks` rows contain time in milliseconds, map x, y, torso height, yaw in radians, horizontal clearance, nearest solid ID, accepted motion and receiver reason. `qpos` stores timestamp and all native MuJoCo generalized coordinates every 20 ms and at the exact cutoff. `standing_tail` stores time, map pose, clearance and nearest solid every 2 ms after cutoff. `radio` and `decisions` retain all packets, reduced windows, policy requests and actuator snapshots. Reported host wall seconds include the trial and standing tail, after model loading and settling. [Runner](run.py) · [Tests](test_venue.py) · [Still renderer](render_still.py).
