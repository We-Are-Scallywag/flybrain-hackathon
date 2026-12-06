# An odor cue changes where the simulated Bittle walks

In 32 paired development trials, the reconstructed fly circuit chose the intended route 29 times and the articulated Bittle finished inside the intended goal 26 times. Rewiring the circuit or placing its edges at random produced 14 correct endpoints each. Simple receptor-class averaging reached 27. Each method got the same virtual odors and motor conditions. [7.52-second side-by-side video](odor-route.mp4) · [Final frame](odor-route.png) · [Numerical results](results/summary.json)

![The first two real-wiring simulations chose different paths after sampling a virtual odor at the same point.](odor-route.png)

The video shows the first two registered episodes, 618700 and 618701, at twice simulated speed. Both used the same target-to-route mapping and initial gait phases. The sensed target in the left panel selected forward then left. The competing odor in the right panel selected left then forward. Both programs contain exactly 24 forward and 24 left gait leases. White traces follow the actual torso; colored rings mark the fixed goal circles. The robot's legs determine where the body finishes.

## What the controller knows

The simulator starts a free Bittle V1 model at the decision point on clear floor in the captured room. A virtual contact sensor supplies a single anonymous 1,134-receptor vector there. The controller has one labeled example of each of 12 gallery odors, an enrolled target slot, and the instructed route to choose on a match. It uses the same terminal projection-neuron representation and cosine rule as the chemical recognition study. It receives no map coordinates or query identity. Odor responses originate from measured Hallem–Carlson receptor profiles. Individual receptor masks, noise, odor presentation and robot motion are simulated. The match-to-route mapping switches across trials. This tests cue-guided action selection after one-shot odor learning. It does not simulate a plume or evolving odor gradients. [Frozen protocol](PROTOCOL.md) · [Chemical profiles and license](../olfactory_reliability/data/LICENSE.md) · [Recognizer](../odor_dog/recognition.py)

## Outcomes

Each sensitivity denominator is 16 target-present episodes. Each specificity denominator is 16 episodes presenting a competing gallery odor. Both count actual correct geometric endpoints. “Off goal” includes every trial whose torso missed both circles after its one-second standing period.

| Controller | Correct route choices / 32 | Correct final goals / 32 | Target present / 16 | Target absent / 16 | Match calls | Issued A / B | Actual A / B / off goal |
|---|---:|---:|---:|---:|---:|---:|---:|
| Reconstructed fly wiring | 29 | 26 | 12 | 14 | 13 | 19 / 13 | 19 / 10 / 3 |
| Degree-preserving role-block rewiring | 16 | 14 | 1 | 13 | 2 | 18 / 14 | 18 / 12 / 2 |
| Random wiring | 16 | 14 | 1 | 13 | 2 | 16 / 16 | 16 / 13 / 3 |
| Receptor-class means | 30 | 27 | 13 | 14 | 14 | 18 / 14 | 18 / 11 / 3 |
| Always route A | 16 | 16 | 8 | 8 | 16 under mapping | 32 / 0 | 32 / 0 / 0 |
| Always report “other” | 16 | 14 | 0 | 14 | 0 | 16 / 16 | 16 / 14 / 2 |

The fly circuit missed three of the 16 target cues and falsely matched none of the 16 competing cues. Rewired and random controllers each missed 15 targets and falsely matched one competitor. Averaging receptor classes missed two targets and falsely matched none. Both fixed policies chose the correct route exactly half the time. Trial-level motor misses explain why “always other” reached the correct goal fewer than 16 times. This small DEV panel uses one model/control seed and the same 55 development chemicals as previous studies. It supplies no independent held-out efficacy claim.

## Motor and geometry checks

A motor-only calibration at the settled map position (0.0, 7.0) m fixed the endpoints before odor scoring. Route A finished at (0.196477, 7.010561) m and B at (0.186150, 7.119382) m. Two 3.5 cm-radius circles centered there are 10.93 cm apart. An episode starts each gait at frame offset 0 or 20 ms. With both offsets at 20 ms, route B finished at (0.2205, 7.0968) m, about 4.1 cm from the B center and outside its circle. The miss remains in every affected score. These goals are virtual floor regions, not distinct architectural corridors.

Each of the 192 rollouts advanced independent 2 ms MuJoCo steps for 13 simulated seconds after a one-second settling period. A shared MockActuator controlled 250 ms gait leases, torso clearance was checked against 59 scanned solids every 20 ms, and the receiver ended in stop. Minimum clearance across trials was 0.8556 m; no robot-to-scanned-solid contacts were recorded. Integrated planar torso travel was 0.775–0.830 m per rollout, including gait oscillations. Both scored endpoints and trajectories come from the articulated free body. These are operating limits and observations in the model. [Scanned-room assumptions](../venue_body/PROTOCOL.md) · [Upstream model, gait conversion and version lock](../embodied/run.py)

## Replay and verification

The per-trial archive contains gallery InChIKeys, target/competing slots, anonymous-input hashes, inferred scores, tie orders, accepted lease sequence, final native pose, safety metrics and independent geometric outcome. Eight joint-position trajectories cover every realized route/phase combination. Each rollout was stepped fresh before identical trajectories were stored once. Path rows are [time ms, map x m, map y m, torso z m, yaw rad, native MuJoCo generalized coordinates…]. The verifier reconstructs final map coordinates from native pose and settling yaw, checks all goal decisions and recomputes every sensory route from its scores. [Trial records](results/trials.json.gz) · [Trajectories](results/trajectories.json.gz) · [Verification](test_results.py)

From the repository root, use the pinned V1 MJCF checkout and its original gaits.

```sh
export PYTHONPATH=.:flybrain/demos/fly-nose/src:flybrain/packages/flybrain-data/src
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
deps=(uv run --no-project --python 3.12 --with mujoco==3.3.7 --with numpy==2.5.5 --with scipy==1.18.1 --with pillow)
"${deps[@]}" python -m fly_nose_io.competition.odor_route.run /tmp/flynose-research-mujoco --out /tmp/odor-route-repeat
python -m unittest -v fly_nose_io.competition.odor_route.test_results
MUJOCO_GL=egl "${deps[@]}" python -m fly_nose_io.competition.odor_route.film /tmp/flynose-research-mujoco
```
