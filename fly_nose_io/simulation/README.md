# Synthetic room simulation

Run from the repository root with Python 3.10 or later.

```sh
python -m fly_nose_io.simulation.room
python -m unittest fly_nose_io.simulation.test_room
```

All parameters and trial data are synthetic. Each run begins at the same pose, facing east. Every 100 ms each active source emits one packet with a strength determined by its distance from the robot. The shared replay reducer selects the enrolled target and closes 500 ms windows. A controller receives only the resulting observation, including the simulated heading and local obstacle/stop inputs. Its requested movement passes through the shared mock actuator. The simulator integrates the accepted motion up to its deadline, then uses the new position for subsequent packets. There is no randomness or seed.

To plug in a controller, call `run_trial(room, controller, controller_name=..., controller_version=...)` in `fly_nose_io.simulation.room`. The callable takes an observation dict and returns an action/duration dict or `None` for silence. The runner supplies sequence numbers and tries to arm on the first request. Each returned trial includes raw scanner rows, observations, requested actions and actuator responses, sampled poses, and outcome fields. The command-line demo prints summaries.

The four fixtures exercise straight-line arrival, a wall, target loss with an enrolled decoy still present, and a silent host after a 175 ms lease. Arrival time is the first 50 ms sample inside the goal radius. An obstacle is sensed by geometric clearance independently of packet strength. A missing target window disarms the actuator. The wrong-target count measures nonempty windows attributed to the wrong session or reported during decoy-only input.

The point motion and smooth distance field omit gait dynamics, radio noise, multipath and sensor latency. The forward probes test plumbing. Their results provide no evidence of search performance, real-world safety or connectome behavior.

## Use a room captured on an iPhone

For one room, use [OpenPlan3D by Laan Labs](https://apps.apple.com/us/app/openplan3d/id6759076170). Its [capture guide](https://openplan3d.com/capture) describes on-device LiDAR scanning, free floor-plan export and the wall editor. Walk the perimeter and look at the 2D plan before leaving. Check a known distance and mark obstacles at the dog's height that the scan missed. Export SVG and mark the robot start and facing direction, stationary target, and decoy on a copy or screenshot.

Use the marked plan to enter metres in the floor-plan JSON. For the first run, choose a rectangular part of the room and axis-aligned furniture footprints. Mark approximations and keep the source scan separate from the derived map. This is manual transcription from the SVG or dimensioned image. The provided example is illustrative. Preserve the same geometry, start conditions and safety limits when testing different policies.

The floor plan provides geometry. BLE strengths, report loss and orientation effects require separate measurements to characterize this room. A useful next experiment is to leave the target fixed, sample at marked positions with the same receiver and antenna orientation throughout, and reserve positions for checking the field model. Label the receiver model in every run. Laptop or phone observations describe that receiver. The map, source positions and true distances belong to the simulator and trial scoring. The controller receives only the observation interface.
