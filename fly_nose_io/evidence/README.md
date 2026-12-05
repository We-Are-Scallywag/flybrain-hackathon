# What can we exercise before the phones and robot arrive?

The virtual BLE setup runs the production enrollment parser against advertisements from three software peripherals. A separate Bittle X dynamics model runs on the on-site computer. Both let us investigate software failures now. The calibration, stop distance and independent arrival measurements still require the team's devices.

## Reproduce the virtual BLE capture

Run from the repository root with `uv` and a C++11 compiler on Linux. The script pins Google Bumble 0.0.236 and compiles the same enrollment header included by the scanner firmware. All four controllers share a private, in-process Bumble LocalLink. Three send a complete 128-bit service list. Two services are enrolled. The receiver uses passive legacy scanning with duplicate filtering disabled. Once the target stops, the other two keep transmitting. The script checks each delivered payload against its known sender's selector and only writes enrolled packet records. Use a fresh output path on each run. [Bumble source and Apache-2.0 license](https://github.com/google/bumble/tree/a679beb4f36681c6f1b6d72b7e825c6f57f9ef83)

```bash
uv run --script fly_nose_io/evidence/emulate_ble.py --raw /tmp/virtual-fly-nose.jsonl
python3 -m fly_nose_io.replay fly_nose_io/evidence/emulated_ble.jsonl \
  --target 97d2829f-b139-4319-a070-533b7772a921 \
  --also-enrolled d2acc310-b4fd-488a-b536-ee361e1daab4
```

The committed capture produced the following evidence on December 5, 2026.

| Phase | Target reports | Enrolled decoy reports | Unenrolled reports rejected |
|---|---:|---:|---:|
| All three virtual advertisers active | 8 | 8 | 8 |
| Target advertising stopped | 0 | 25 | 24 |

The replay returned 8 target reports in the first 500 ms window and zero in each of the next two. Median RSSI was −50, null, null. Timing uses the host event loop, and counts can vary on rerun. Bumble implements the virtual reports with a fixed −50 dBm RSSI. Packet counts here describe HCI reports, including repeats. They cannot establish advertising interval or unique on-air transmissions. This path exercises AD encoding, HCI delivery, the production C++ selector and the Python reducer. Apple's scheduler, Espressif's controller, the antenna, RF propagation, and the firmware callback/queue executing on the MCU require separate tests. [Bumble controller](https://github.com/google/bumble/blob/a679beb4f36681c6f1b6d72b7e825c6f57f9ef83/bumble/controller.py)

## Dynamics and embedded emulators

**Bittle X dynamics.** A third-party MuJoCo model includes OpenCat walking frames and meshes. Its author weighed another Bittle X V1 with a BiBoard V0_1 and compared its standing shoulder and knee heights with the model. Friction, servo behavior, arm payload and contact geometry need measurement on the team robot. The model repository licenses its code under Apache-2.0 and carries MIT notices for gait data and meshes. MuJoCo itself uses Apache-2.0. The experiment below uses the upstream checkout directly. [Pinned model, licenses and validation notes](https://github.com/MarcHesse/bittle-mujoco/tree/e00a6ab1495c421c0ed522cdf4eb1d3fc436c249) · [MuJoCo](https://github.com/google-deepmind/mujoco)

```bash
git clone https://github.com/MarcHesse/bittle-mujoco.git
cd bittle-mujoco
git checkout --detach e00a6ab1495c421c0ed522cdf4eb1d3fc436c249
uv run --no-project --python 3.12 --with mujoco==3.3.7 python diagnose_contact.py --selfcheck
uv run --no-project --python 3.12 --with mujoco==3.3.7 python diagnose_contact.py --gait wkF
```

Headless run on the local ARM CPU, Python 3.12.16 and MuJoCo 3.3.7. The standing force-balance ratio was 1.0000. The deliberately slippery surface increased total simulated trot slip from 280.3 to 1190.9 mm. Repeated two-cycle trot outputs matched. For 10 simulated walking cycles over 23.2 s, the diagnostic reported 849.8 mm travel, 107.9 mm lateral drift and 9.7° yaw change. This was an upstream open-loop gait replay. Set a real duration cap only after measuring the team's unit on the trial floor. [Upstream diagnostics](https://github.com/MarcHesse/bittle-mujoco/blob/e00a6ab1495c421c0ed522cdf4eb1d3fc436c249/diagnose_contact.py)

**ESP32-S3.** Espressif QEMU supports booting Xtensa firmware and UART. Its peripheral matrix marks S3 Bluetooth unsupported. Wokwi lists the exact XIAO S3 board, UART, GPIO and watchdog simulation, and also marks Bluetooth unsupported. Neither CLI was on this host's PATH. BlueZ `bluetoothctl` and `btmon` were present, `btvirt` was absent and `/dev/vhci` was root-only. The Bumble run required no privileged device access. QEMU's tree includes GPLv2 code. Wokwi is a hosted product with its own terms. No code or firmware was uploaded to it. [Espressif peripheral matrix](https://github.com/espressif/esp-toolchain-docs/blob/main/qemu/README.md) · [QEMU license](https://github.com/espressif/qemu/blob/esp-develop/COPYING) · [Wokwi features](https://docs.wokwi.com/guides/esp32#simulation-features) · [Wokwi terms](https://wokwi.com/legal/terms)

## Prior work and transfer limits

- **BLE homing.** Ray et al. (2026) logged 13 trials in one furnished corridor, starting 8–10 m from one stationary ESP32 beacon. Their differential-drive robot used a gyroscope for turns and ultrasound for obstacles. All 13 runs entered their RSSI-defined arrival state. The authors measured final distance in four later runs, obtaining 29, 30, 45 and 120 cm. The reusable ideas are median/EMA trend over time and a separate obstacle-recovery state. Calibrate on the iPhones and independently mark the dog's position. The paper uses CC BY-NC-ND 4.0. It offers logs on request. We used the method description and incorporated no figures, code or logs. [Paper, sections 6.2 and 6.2.9](https://link.springer.com/article/10.1007/s44430-026-00041-5)
- **FlyGym.** The plume tutorial replays a simulated 2D, wind-driven concentration field in MuJoCo. A hand-designed stochastic controller changes its forward, turn and stop probabilities with recent odor encounters and heading relative to wind. The reusable experiment is seed-controlled comparison under intermittent encounters. A missing radio report supplies neither odor concentration nor upwind direction. The matching Apache-2.0 example is in FlyGym v1.2.1. That tag specifies Python 3.10–3.12 and MuJoCo 3.2.7, with PhiFlow for plume generation. v2.1.1 has a different tree. We inspected the controller and tests. All quantitative plume claims belong to the upstream simulation. [Tutorial](https://flygym.readthedocs.io/latest/tutorials/advanced_olfaction.html) · [Versioned example](https://github.com/NeLy-EPFL/flygym/tree/v1.2.1/flygym/examples/olfaction) · [Dependencies](https://github.com/NeLy-EPFL/flygym/blob/v1.2.1/pyproject.toml)
- **Fly circuitry.** Matheson et al. measured wind-direction-dependent neural responses to odor in flies and reported behavioral effects. Their 2024 addendum says the observed effects may arise from hΔK neurons in the labeled population, qualifying the original attribution to hΔC. Use the distinction between detecting an odor and orienting relative to wind when documenting Brian's input mapping. A single BLE receiver provides signal history and a session selector. It supplies no independent wind cue. Both publications are CC BY 4.0. This lane imports no biological data or circuit weights. [2022 paper](https://doi.org/10.1038/s41467-022-32247-7) · [2024 addendum](https://doi.org/10.1038/s41467-024-46225-8)
- **Team starter kit.** At `7430231`, the Python Bittle link provides protocol encoders, a mock, serial/BLE transports and per-firmware notes. We ran its 26 protocol parser/encoding tests on Python 3.12.16. All passed. Its Flydeck app offers selectable simulated and physical demos on Apple Silicon macOS. The upstream compass team exercised IMU yaw and turns on B10_250330. Their pursuit firmware steered a camera-equipped head on B10_251121 using a visual bearing. Their escape module used range sensors on an upstream unit. These suggest testing heading sign and reading an independent obstacle sensor. They supply no evidence for a watchdog on the team's BiBoard or a BLE bearing. The kit requires Python ≥3.11 for its Bittle package and uses PolyForm Noncommercial 1.0.0 with a required notice. We imported no kit code into the BLE harness. [Bittle link](https://github.com/Neuraffica/flybrain/tree/743023129360bc857d0ee621aa7d58b4ea898de0/packages/flybrain-edge) · [Compass](https://github.com/Neuraffica/flybrain/tree/743023129360bc857d0ee621aa7d58b4ea898de0/demos/fly-compass) · [Pursuit](https://github.com/Neuraffica/flybrain/tree/743023129360bc857d0ee621aa7d58b4ea898de0/demos/fly-pursuit) · [On-robot modules](https://github.com/Neuraffica/flybrain/tree/743023129360bc857d0ee621aa7d58b4ea898de0/firmware/bittle) · [License](https://github.com/Neuraffica/flybrain/blob/743023129360bc857d0ee621aa7d58b4ea898de0/LICENSE.md)
- **NVIDIA HIL.** The 2023 Carter demonstration put simulated sensors and dynamics on an x86 Ubuntu workstation, with a real AGX Orin or Orin NX over Ethernet running parts of the robot stack under JetPack 5.1.1. Reuse the interface boundary by sending identical records from a synthetic source or real scanner into the controller. Running this package entirely in software is software-in-the-loop. NVIDIA's demo repository has an MIT license and Isaac Sim has separate terms. We used the architecture only. [NVIDIA demonstration](https://developer.nvidia.com/blog/design-your-robot-on-hardware-in-the-loop-with-nvidia-jetson/) · [Demo license](https://github.com/NVIDIA-AI-IOT/isaac_demo/blob/26695ae7a8c873ea5d23a0bdccb63f02714b736e/LICENSE) · [Isaac Sim licenses](https://docs.isaacsim.omniverse.nvidia.com/6.2.0/common/legal.html)

## Compute and coordination checks

Observed December 5, 2026 with `uname -srmo`, `/etc/os-release`, `free -h`, `nvidia-smi --query-gpu=name,driver_version,memory.total,compute_cap --format=csv`, `nvcc --version` and the remote `/etc/dgx-release`. The SSH alias resolved to the supplied tailnet peer. All remote commands were read-only.

| Host | OS and kernel | GPU / driver / compute capability | OS-visible RAM | CUDA compiler / system Python |
|---|---|---|---:|---|
| Local RTX Spark N1X, ProArt P16 H7607BA | Omarchy 4.5.0 aarch64, 7.3.6-2-omarchy | NVIDIA RTX Spark N1X / 620.73.04 / 12.1 | 120 GiB | 13.4.92 / 3.14.10 |
| Private DGX Spark | DGX OS 7.2.3, Ubuntu 24.04.5 aarch64, 7.0.0-1025-nvidia | GB10 / 580.178.04 / 12.1 | 121 GiB | 13.0.88 / 3.12.3 |

Both drivers reported dedicated GPU memory as N/A. Docker was in PATH on both hosts. Neither system Python exposed an Isaac Sim module. Isaac Sim 6.2 documents aarch64 support for DGX Spark with DGX OS 7 and lists tested driver 580.159.03. Our remote hardware and OS match those rows. Simulator startup with the installed driver remains untested. The local N1X/Omarchy combination is outside that ARM support matrix. The headless MuJoCo CPU results above were obtained locally and need no DGX service. [Versioned Isaac Sim requirements](https://docs.isaacsim.omniverse.nvidia.com/6.2.0/installation/requirements.html)

The signed-in browser opened the private project plan. The local SSH client received `Permission denied (publickey)` from GitHub. Vercel CLI 68.6.0 reported `Logged out`, and no board URL or project link appeared in this checkout. Brian's Vercel Board URL or an authorized session remains the dependency for board coordination. [Team plan](https://github.com/We-Are-Scallywag/flybrain-hackathon/blob/main/PLAN.md)
