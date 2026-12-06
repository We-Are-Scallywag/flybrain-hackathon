# Walk past a decoy and stop at an enrolled odor

The model dog walks an aisle in the captured room. Its virtual nose delivers an anonymous receptor-neuron sample when its torso comes within 2.5 cm of a station. After one labeled example per odor, the projection-neuron population can recognize the enrolled target and cancel the forward lease. We independently scored the torso’s final resting position after one second of powered standing. The predeclared target radius was 5 cm.

## Held-out two-station result

The registered comparison ran **1,920 independent MuJoCo trajectories** from the same initial stance. Forty new masked odor galleries and station placements were each tested in both target orders and across six wiring/calibration seeds. Every method received the same data and had 480 trials. The 55 eligible chemical identities had been held out from development and used previously in the separate neural-recognition study. These embodied episodes, network seeds and decisions were fresh. The score is a target-recognition stop followed by a resting torso position within 5 cm of the actual enrolled station.

| Method | Correct target stops / 480 | Wrong decoy stops | Timed out | Median active walking time |
|---|---:|---:|---:|---:|
| Receptor-class means | 480 (100%) | 0 | 0 | 4.37 s |
| Reconstructed fly circuit | 468 (97.50%) | 0 | 12 | 6.40 s |
| Random fly circuit | 37 (7.71%) | 39 | 404 | 9.50 s |
| Role-block rewired fly circuit | 25 (5.21%) | 25 | 430 | 9.50 s |

The real circuit’s paired advantage was **92.29 percentage points** over role-block rewiring (95% interval 83.54 to 98.75) and **89.79 points** over the random wiring (82.50 to 95.83). Receptor-class means led the fly by 2.50 points (0.00 to 7.50). The intervals resample six network seeds and 40 episode clusters, keeping the swapped placements paired. The receptor-class baseline repeats its deterministic predictions across network seeds. The real circuit also shares its anatomical wiring across calibration seeds. One lane and one family of artificial sampling failures bound this conclusion. [Committed confirmation protocol](CONFIRM_PREREG.md) · [Full outcome counts and timing](confirm/summary.json)

All 24 healthy no-emission controls walked past both regions and stopped at the 9.50 s timeout. All 24 sensor-offline controls stayed at the origin with zero accepted forward commands. Nominal active walking time ranged from 2.18 to 9.50 s across the four arms. After cutoff, one extra simulated second of powered standing preceded position scoring. No contact with a scanned wall or furniture item occurred in any of the 1,968 trajectories. The 12 CPU workers finished in 48.79 host seconds. Every trajectory had its own initialized MuJoCo data and independently executed dynamics. The raw archive is split by network seed and method. Each row includes the simulated torso trajectory, anonymous neural input digests and output scores, bounded actuator requests, native terminal pose and standing endpoint. [World definitions](confirm/worlds.json) · [SHA-256 manifest](confirm/SHA256SUMS)

The preregistered numerical criterion was positive paired lower limits against both wiring controls. The implementation’s audit recounted all results from native floating-base pose and source coordinates. An independent agent’s audit and team adjudication are coordinated by the project lead.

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

Eight standard-library checks across the DEV and confirmation panels independently reconstruct map coordinates from native final poses, rescore every geometric stop, check sniff first-entry times and anonymous drive digests, verify every exposed command and both forms of silence, and check the classifier interface. The four compressed JSONL files in `results/` each hold 48 nominal and two negative traces. `worlds.json` stores hidden station assignments and gallery identities for the scorer. The simulator outputs all near-field sensor ticks, scores, actuator requests, cutoff and final native and map poses. Full selected shapes use the 16 MuJoCo generalized coordinates in native order. Each `qpos_trace` row is `[time_ms, map_x_m, map_y_m, torso_z_m, map_yaw_rad, ...native_qpos]`. Both first-episode orders and their negative trials include all poses every 20 ms through standing. A renderer can load the original V1 scene with the 59 static solids and set `data.qpos[:] = row[5:]` before `mj_forward`. The first record is target first and the second target second for every method.
