# Held-out room replay

[Play the 24-second 3D shot](heldout-3d.mp4). Seed 1000 is the first case in frozen held-out order in which the conventional signal probe failed and the active spatial fit reached the goal. We chose the case by this rule before rendering. The 48 trials supply the comparative evidence.

At t = 0 the virtual dog starts 1.15 m from the target, facing about 38° away from its bearing. The 250 ms displacement probes provide readings at distinct positions. The simple probe times out at 45 s. Both the active spatial fit and the fly-gated fit arrive at 15.10 s after 1.798 m of simulated travel. The fly gate gives the exact same command and pose history here. Success occurs on entry into a 7 cm radius. Screen-space contact with the illustrated phone has no scoring role. This replay uses the original 48-field family. The following 75-field comparison in the master uses a fresh panel in the team’s steering simulator. [Frozen evaluation](../../../fly_nose_io/competition/navigation/PROTOCOL.md) · [All outcomes and paired contrasts](../../../fly_nose_io/competition/navigation/results/heldout.json)

## Visual and data provenance

The capture provides wall footprints, furniture positions and sizes. The renderer extrudes the same closed-door footprints used by the navigation trial, keeps the captured furniture heights, and cuts walls to 45 cm so the observer can see over them. The floor pattern, room colors and phone shapes are illustrations. The ground-truth map and moving camera are for the viewer. The trial policy received the enrolled signal windows, heading and local stop/obstacle inputs. It integrated its own requested moves to estimate displacement. The included room-level body is a rigid V1 mesh in its standing pose. An independent, separately labeled 3D insert in the full film demonstrates gait dynamics.

The renderer uses the 30 logged 500 ms observation poses and the final pose. Between recorded samples it uses the accepted action type, original lease length, source speed and angular rate from the simulator. The interpolation is checked against every subsequent 500 ms pose and the final 15.10 s stop to within 0.0000001 metres/radians. The camera starts wide, reveals the robot at real scale and follows the reconstructed poses. Motion is slightly slowed for readability; the printed virtual clock remains synchronized with the data. All 576 encoded H.264 frames decode.

The [results](../../../fly_nose_io/competition/navigation/results/heldout.json) SHA-256 is `dfbe3e82558ec04555a7269649c15d263a924bbf4b56672c40bad63546782543`. The [trace archive](../../../fly_nose_io/competition/navigation/results/heldout-traces.jsonl.gz) SHA-256 is `d6c70087556e6aabd1470f04e20ce8de6c0ba98fbb3e519f9890fef6234374aa`. Model notices cover the PetoiCamp meshes, Graves Reid conversion and Marc Hesse’s assembly. [Geometry attribution](../../../fly_nose_io/models/bittle_x/SOURCES.md) · [Original room capture](../../../fly_nose_io/rooms/50x10kh6/README.md)

## Rebuild

From this directory, using a checkout of the pinned Bittle model:

```sh
git clone https://github.com/MarcHesse/bittle-mujoco /tmp/fly-nose-bittle
git -C /tmp/fly-nose-bittle checkout --detach e00a6ab1495c421c0ed522cdf4eb1d3fc436c249
MUJOCO_GL=egl uv run --no-project --python 3.12 --with mujoco==3.3.7 --with pillow \
  python render_hero.py /tmp/fly-nose-bittle
```

The 48-case paired comparison gave 32/48 arrivals for both spatial-fit variants, 5/48 for the baseline and 2/48 for the stock fly. The fitted method gained 29 seeds and lost two relative to the simple signal probe. The bounded study measures arrivals in the simulated room with a log-distance mean field and stochastic disturbances. The fitted method assumes a related propagation law.
