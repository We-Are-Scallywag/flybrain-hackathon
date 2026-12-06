# Active-search firmware on a free-body MuJoCo Bittle

The short forward probe did not establish a direction in this clear-room model. Across 30 runs, the torso never entered the independently scored 8 cm target radius. The complete simulated receiver stopped on acceleration during its first probe. Even with ideal IMU inputs to isolate mechanics and sensing, the 320 ms gait plus restore provided too little separation to resolve a radio gradient. [Per-trial coordinates, phase changes, measurements and outcomes](results.jsonl)

| Experiment | Measured in simulation |
|---|---|
| Normal stationary target, starting yaw 0°, 90° or 180°, different decoy locations | Each reached the first forward request, issued two joint writes, and stopped with a 14.500 m/s² acceleration reading. Center displacement was under 0.1 mm. |
| Change simulated IMU sampling phase | All three additional phase offsets tripped the same guard after one or two writes. |
| Limit the slew to 1° per write in a separate experimental build | Six writes and about +0.05 mm body-forward before the measured magnitude fell to 6.390 m/s². |
| Isolate the source gait with ideal IMU and a fixed RF pair | Over 320 ms, `wkF` moved +3.604 mm along the initial nose axis and turned +4.169°. Left and mirrored-right turn requests changed yaw by +2.770° and −2.784°. The turn controls explicitly select the mechanical primitive. |
| Active policy with ideal IMU, normal field and starting yaw 24° | One probe and restore improved target range by 11.79 mm. Both post-probe half medians gained 1 dB. The policy stopped at ambiguous. A flat field produced exactly the same trajectory. |
| Ideal IMU, eight random headings and decoy positions with noisy RF | All eight stopped after the initial probe with ambiguous evidence. Range improved in two and worsened in six. |
| Target silence and heartbeat silence, with ideal IMU | The receiver independently reported radio loss and heartbeat expiry, respectively. Inverting target and decoy signal strengths from the outset produced zero gait writes. |

## What executes

The host compiles the staged ESP32 application's motion gate, search plan, one-joint write loop, installed-profile OpenCat `wkF`, `vtL`, `up` tables, paired-report gating, actual FlyWire-derived circuit and enrolled window reducer. The native HAL supplies synthetic radio report roles, a clock, battery ADC 3090, simulated healthy stock interlocks and a write sink. It runs the rest, four-second level qualification and soft-stand preparation on a supported fixture model, then starts the free-body room from the settled upstream `stand` keyframe. Preparation is outside the physics experiment. It assumes successful setup. The production GATT authentication transport, Bluetooth controller, real robot correlation and ESP32 instruction execution are outside this harness. [Firmware profile](../../biboard/ble_motion/active_search/README.md) · [Independent Xtensa checks](../xtensa_emulator/)

Each run initializes its body orientation once. From there MuJoCo advances the free body, all articulated joints and contact forces every 2 ms. Each firmware write updates the corresponding OpenCat joint target using the pinned stock joint limits. The upstream eight-column map converts the resulting OpenCat degrees into actuator radians, including the calibrated knee offset. The receiver sees RSSI and pitch/roll/specific force, without phone coordinates, chassis position or a desired bearing. The scorer alone compares room coordinates. At terminal state the firmware releases PWM, the simulator disables its actuators, and recording continues for 250 ms to measure settling. [Pinned Bittle model and licenses](https://github.com/MarcHesse/bittle-mujoco/tree/e00a6ab1495c421c0ed522cdf4eb1d3fc436c249) · [OpenCat source pin](../../biboard/build.py)

The primary sensor condition reads the model's torso accelerometer and orientation at 8 ms intervals. The pinned B10 driver configures the ICM at 200 Hz and computes accelerometer axes from offset-corrected sensor registers. Its software averages orientation. The modeled instantaneous specific force and true pitch/roll do not reproduce sensor bandwidth, mounting, bus timing, fusion, rail sag or servo torque on the team unit. The attained 14.500 m/s² is a simulator result. The separate ideal-IMU conditions preserve real rigid-body dynamics, use fixed-level receiver inputs, and expose the mechanical and RF limits independently.

The default RF field sets −70 dBm at 1 m, exponent 2.5, integer dBm, 25 reports/s per enrolled role. It puts the target 0.55 m from the origin and the decoy 1.7 m away. The closer sensitivity case sets −66 dBm at 0.18 m. Noisy cases add a seeded world-fixed sinusoidal bias per role (1.5 dB amplitude) and 1 dB independent standard deviation per packet. The actual circuit evaluates the 1.5 s windows. Its simulated publication delay is 1 s, with one 350 ms sensitivity run. [Previously observed paired compute timing](../../biboard/README-build.md)

A first run against the earlier short eligibility lease opened the search at 5,502 ms and stopped at 6,500 ms with zero gait writes. Its first 1,100 ms sensing dwell outlasted the available classification. The reported 30-run set uses the revised search-specific deadline anchored to the captured window. The first complete run now reaches a forward write at 6,602 ms and stops on simulated IMU at 6,608 ms. The raw radio age and ambiguous-evidence checks stay active.

I reran all 30 cases with the additional two-half interquartile-separation requirement. The complete JSONL was byte-identical (SHA-256 `43b4a506967d55735ac83566aa063e45fa9f9f98356bb0004250a00321fee28b`). The final staged search plan SHA-256 was `85879c7241f5e7a49f190c65d910423592f2283d86a356deb89e2e024663133e`; the staged servo-write implementation was `c3d437e415844e1db187a2fbe75ed43327edce0e991c22fd051434021b132b14`.

## Reproduce

Stage the active-search profile using its documented build command and a new private key. Use the Bittle X model revision `e00a6ab1495c421c0ed522cdf4eb1d3fc436c249`. From the repository root:

```sh
uv run --no-project --python 3.12 --with mujoco==3.3.7 \
  python -m fly_nose_io.competition.direction_trials.firmware_room.run "$MODEL_DIR" "$STAGE" \
  --trace-case isolate-room --trace /tmp/firmware-room-ticks.jsonl > /tmp/firmware-room-results.jsonl
python -m fly_nose_io.competition.direction_trials.firmware_room.check /tmp/firmware-room-results.jsonl
```

The optional trace records individual joint targets, enrolled inputs and phase transitions for parity checks. The `gentler-probe` case adjusts the slew limit in a private copy of the source. The three `authority-*` cases force only the first primitive. All other cases run the unmodified search policy and never choose a primitive from ground truth. An 8 cm torso-to-beacon distance defines the benchmark goal. A completed lease, a turn, a high RSSI, or an approach by chance does not count as arrival.
