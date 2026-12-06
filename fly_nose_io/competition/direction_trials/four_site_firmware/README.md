# Choosing the enrolled phone’s direction from an unknown starting heading

The simulated Bittle walked to four sampling positions, returned to centre, and asked an emulated ESP32 which direction to take. With the target initially 55 cm away, the guest chose the correct first quadrant in **8/8 open-floor layouts**, including left, right and behind. Adding the tested spatial ripple, packet noise and losses gave the same first choice in all eight paired layouts. After two chosen steps the torso was closer in all eight, with a median final target distance of **15.7 cm** and a range of **7.5–25.5 cm**. Four finished within 15 cm in each radio condition. A full pair of surveys took a median of 481 simulated seconds. [Outcomes](results/summary.json) · [Measured trajectories and two-role signal windows](results/trials.jsonl.gz) · [ESP32 UART receipts](results/guest-receipts.jsonl)

| Condition | Trials | First quadrant correct | Remaining behaviour |
|---|---:|---:|---|
| Clear field | 8 | 8 | All approached after surveying |
| Spatial ripple, packet noise and dropouts | 8 | 8 | Same eight geometries and chosen paths |
| Flat target strength, decoy still active | 8 | — | All surveyed, then abstained |
| Silent target, decoy still active | 8 | — | All stayed in stand, zero walking ticks |

## What runs where

MuJoCo 3.3.7 integrates the free body and eight actuators at 2 ms using the pinned open-source Bittle X V1 model. Its legs follow Petoi’s forward, reverse and left pivot tables, with the stock left/right joint mirror for right pivot. The simulated navigator reads body position and yaw, steers the robot to the sampling marks, and checks antenna position and orientation during each dwell. Each trial has one initial placement. Subsequent positions result from the leg controls and floor contacts. The first survey radius is 31 cm, the second 20 cm. The commanded approach steps are 32 cm and 20 cm. This implementation assumes a flat clear floor and external pose tracking. The gait amplitude, slew rate and pose controller are simulation settings. A real tracker and gait calibration are required to execute these surveys on the Bittle. [Robot model and attribution](https://github.com/MarcHesse/bittle-mujoco/tree/e00a6ab1495c421c0ed522cdf4eb1d3fc436c249) · [Petoi gait tables](https://github.com/PetoiCamp/OpenCatEsp32-Quadruped-Robot/blob/00266bdcf3d65ca61afdf34acfb690bb1e671749/src/InstinctBittleESP.h)

The virtual phones emit separately enrolled synthetic packets at 10 Hz. The decoy transmits 7 dB louder at the reference distance. The host runs the deployed FlyWire C++ recognition model and UUID channel mappings, closes a window every 1.5 s, and delivers its decision after 900 simulated ms. The dog waits for two consecutive target classifications and fresh packets from both roles before moving. Each survey matrix contains twelve completed, circuit-gated target medians per site. The ESP32 LX6 guest receives only those 48 half-dBm values. It compares opposite sides in two disjoint time blocks, returns a cardinal direction if both margins exceed or equal 3 dB, and abstains otherwise. Its reply determines the simulator’s next motor action. The source coordinates are available to the radio generator and scorer. [Guest code](choose.h) · [Emulator and supported peripherals](../xtensa_emulator/README.md) · [Native recognition wrapper](recognition.cpp)

Both radio conditions use the same eight starting layouts. These are development scenarios. The first choice is scored against the nearest quadrant in the centre-pose frame. Final range is torso-to-emitter distance after settling. Survey travel counts toward distance and time. During development, abrupt gait switches tilted the model beyond 30°, and excessive switching at a steering threshold caused a waypoint timeout. The scored navigator blends gait amplitudes, transitions through stand, and preserves its choice of forward or reverse during each waypoint approach. The stock, short-probe firmware was assessed separately; its 30 MuJoCo runs produced zero arrivals. This simulation did not measure battery sag, phone RF performance, contact, or heading selection on the physical dog. [Short-probe comparison](../firmware_room/README.md)

## Reproduce

Run from the repository root on a machine with Python 3.12, a C++ compiler, Git, uv, and the QEMU binary and ESP32 guest from the [emulator build instructions](../xtensa_emulator/README.md). Preserve its absolute `qemu` and `work` paths. The model and gait inputs below are public.

```sh
bench=$(mktemp -d)
git clone -q https://github.com/MarcHesse/bittle-mujoco "$bench/bittle"
git -C "$bench/bittle" checkout -q e00a6ab1495c421c0ed522cdf4eb1d3fc436c249
curl -fsSL https://raw.githubusercontent.com/PetoiCamp/OpenCatEsp32-Quadruped-Robot/00266bdcf3d65ca61afdf34acfb690bb1e671749/src/InstinctBittleESP.h -o "$bench/InstinctBittleESP.h"
em=fly_nose_io/competition/direction_trials/xtensa_emulator
pkg=fly_nose_io.competition.direction_trials.four_site_firmware
bridge="python $em/bridge.py --build $work/build --qemu $qemu --audit $bench/uart.jsonl"
uv run --no-project --python 3.12 --with mujoco==3.3.7 --with numpy python -m "$pkg.body" "$bench/bittle" "$bench/InstinctBittleESP.h" "$bench/trials.jsonl" --decision-command "$bridge"
python -m unittest "$pkg.test_choose" "$pkg.test_recognition"
python -m "$pkg.audit"
```

The audit recomputes final distances and first quadrants from coordinates, then matches the matrix hash and decision from every survey to the archived UART receipts. The parity test compares the device’s fixed-point implementation with the original direction policy on 260 matrices. Three recognition tests cover the embedded fixtures and previously logged physical decisions.
