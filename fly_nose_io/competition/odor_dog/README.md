# Walk past a decoy and stop at an enrolled odor

The model dog walks an aisle in the captured room. Its virtual nose delivers an anonymous receptor-neuron sample when its torso comes within 2.5 cm of a station. After one labeled example per odor, the projection-neuron population can recognize the enrolled target and cancel the forward lease. We independently scored the torso’s final resting position after one second of powered standing. The predeclared target radius was 5 cm.

## Development result

| Method | Correct target stops / 48 | Wrong decoy stops | Passed target and timed out |
|---|---:|---:|---:|
| Receptor-class means | 48 | 0 | 0 |
| Reconstructed fly circuit | 46 | 0 | 2 |
| Role-block rewired fly circuit | 3 | 3 | 42 |
| Random fly circuit | 3 | 1 | 44 |

These 48 placements used 24 fresh odor/mask/placement episodes in both target orders and one circuit/calibration seed. Each arm received the same 12-way training gallery, enrollment and hidden test samples. Real minus either wiring control was 89.58 percentage points (paired 95% episode-bootstrap interval 77.08 to 100.00). Real minus receptor-class means was −4.17 (−12.50 to 0.00). The comparison tests source recognition during a fixed forward walk. The outcome has no free-space search, BLE bearing or physical chemical measurement.

All 192 paired nominal trials and eight negative trials ran with a separately reset free MuJoCo body. The eight actuators used a 2 ms physics step. Waypoints describe stationary sensing zones, and the physics engine integrates each movement from actuator controls. Actual applied forward leases expire after 250 ms. The no-emission controls walked through both zones and reached the 9.50 s timeout in all four trials. When the nose’s health heartbeat failed at startup every arm stopped before sending a forward command. No robot contacted any of the 59 scanned room boxes. The minimum sampled torso clearance across the 200 trials was 0.871 m. The simulated leg/torso dynamics and sensor are unvalidated for a physical robot. Four simultaneous CPU workers took 14.44 seconds including source/model setup and compressed output.

In the first prospectively retained world, the enrolled profile was ethyl decanoate and the decoy profile was methanol. Placing the target first made the reconstructed circuit halt at 2.30 s. Swapping only the contents made it walk past methanol at 2.30 s and stop at ethyl decanoate at 6.56 s. The class-mean comparator made both stops correctly. Both wiring controls overran both placements.

## Inputs and simulation

The 4,337-cell FlyNose olfactory subcircuit includes antennal lobe and downstream cells. We use 16 simulation steps and read all 344 projection neurons. The same model and cosine reader run on the two published rewiring controls. The conventional algorithm averages individual neurons within their known receptor classes and applies the same one-shot cosine reader. The model, receptor-class comparator and input-generation code are shared with the [chemical recognition study](../olfactory_reliability/README.md). Chemical profiles come from Hallem and Carlson’s measured empty-neuron responses in DoOR. The new test samples perturb and subsample those profiles. [Primary experiment](https://doi.org/10.1016/j.cell.2006.01.050) · [Source and license](../olfactory_reliability/data/LICENSE.md)

The project’s pinned Bittle V1 proxy and `wkF` gait use MuJoCo 3.3.7. The room follows the [captured floor package](../../rooms/50x10kh6/README.md) and the [collision import](../venue_body/README.md). Both stations and the start are chosen test placements on that floor. The virtual nose has exact, short-range proximity detection. The source emits once upon entry. Empty space while the instrument is healthy permits travel. A separate simulated clearance guard can abort at 16 cm. The trial times out at 9.5 s, and powered standing then runs for one second. Source coordinates and true test-sample identities remain inside the virtual environment and scorer. The recognizer receives drives, template slots and common randomized tie order. [Frozen protocol](PROTOCOL.md) · [Articulated system, source checkout and asset terms](../embodied/README.md)

## Reproduce or render

Run from the repository root with the pinned MJCF checkout described in the articulated system documentation.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export PYTHONPATH=.:flybrain/demos/fly-nose/src:flybrain/packages/flybrain-data/src
deps=(uv run --no-project --python 3.12 --with mujoco==3.3.7 --with numpy==2.5.5 --with scipy==1.18.1 --with pandas==3.1.2 --with pyarrow==26.0.1 --with pillow)
"${deps[@]}" python -m fly_nose_io.competition.odor_dog.run /tmp/flynose-research-mujoco --out /tmp/odor-dog-reproduction
python -m unittest -v fly_nose_io.competition.odor_dog.test_rollouts
```

Four standard-library tests independently reconstruct map coordinates from native final poses, rescore every geometric stop, check sniff first-entry times and anonymous drive digests, verify every exposed command and both forms of silence, and check the classifier interface. The four compressed JSONL files in `results/` each hold 48 nominal and two negative traces. `worlds.json` stores hidden station assignments and gallery identities for the scorer. The simulator outputs all near-field sensor ticks, scores, actuator requests, cutoff and final native and map poses. Full selected shapes use the 16 MuJoCo generalized coordinates in native order. Each `qpos_trace` row is `[time_ms, map_x_m, map_y_m, torso_z_m, map_yaw_rad, ...native_qpos]`. Both first-episode orders and their negative trials include all poses every 20 ms through standing. A renderer can load the original V1 scene with the 59 static solids and set `data.qpos[:] = row[5:]` before `mj_forward`. The first record is target first and the second target second for every method.
