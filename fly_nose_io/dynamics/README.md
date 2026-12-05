# Body movement after a simulated stop

The bounded actuator can switch the leg command to a powered standing pose in one control tick. The MuJoCo body continues moving as the legs change pose and the feet settle. That distinction matters when the bench operator measures clearance.

## Reproduce

Use Python 3.12, uv, and a separate checkout of the pinned Bittle X model. The model supplies its XML, meshes, OpenCat gait frames and gait-to-joint conversion. The script imports them directly. The model's code is Apache-2.0 and its gait data and meshes have separate MIT notices. [Model, files and licenses](https://github.com/MarcHesse/bittle-mujoco/tree/e00a6ab1495c421c0ed522cdf4eb1d3fc436c249)

```sh
git clone https://github.com/MarcHesse/bittle-mujoco.git /tmp/flynose-bittle-model
git -C /tmp/flynose-bittle-model checkout --detach e00a6ab1495c421c0ed522cdf4eb1d3fc436c249
uv run --no-project --python 3.12 --with mujoco==3.3.7 \
  python -m fly_nose_io.dynamics.lease /tmp/flynose-bittle-model
```

Each case starts at the stand keyframe and settles for one simulated second. The mock receiver accepts a single forward lease of 500 ms in each walking case. It runs on the 2 ms physics clock while the host sends no further motion commands. An accepted forward state selects successive upstream `wkF` gait frames at 20 ms intervals. A stopped state selects the powered `balance` standing posture immediately. The injected obstacle event sets the local obstacle input to true at 250 ms while leaving target signal valid. The standing reference runs the same pose and physics for one second with zero movement requests.

## Observed output

Headless MuJoCo 3.3.7, local ARM CPU. All distances are millimetres in the horizontal plane of the simulated free body. Path sums absolute stepwise displacement and includes movement back toward the starting point. Excursion is the largest straight-line distance from the position at cutoff seen over the next second.

| Case | Forward interval (ms) | Path before cutoff (mm) | Path during next second (mm) | Max excursion during next second (mm) |
| --- | ---: | ---: | ---: | ---: |
| Standing reference | 0 | 0.000 | 0.001 | 0.001 |
| Lease expired | 500 | 27.476 | 19.235 | 5.801 |
| Obstacle override | 250 | 14.795 | 25.344 | 19.601 |

Each case checks the receiver state at every step and checks the reason at the cutoff. The two gait phases gave different amounts of post-cutoff movement. The fixture starts each gait at frame zero with an immediate change of position targets. It models one floor, one motor model, and a powered standing transition. The obstacle event is a synthetic sensor input. This experiment supplies neither a measured robot-side watchdog nor a bound on foot movement, hardware stop time or physical stopping distance. The team's Bittle still needs the supported stop and link-loss tests in the [actuator bench procedure](../actuator/README.md).
