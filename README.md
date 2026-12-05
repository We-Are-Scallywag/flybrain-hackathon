# Flybrain Hackathon

Fly Brain & Tiny Machines (Neuraffica), Sat Dec 5 2026, 2168 Shattuck Ave Fl 2, Berkeley.
SPM: wu_r6PYZvydsD. Event: https://luma.com/berkeley-1yw9

Goal: fly connectivity must shape the model, beat a standard baseline with numbers, run on a device.

## Start

```
uv run python smoke_test.py     # checks everything below
uv run jupyter lab
```

## What's here

- `data/` FlyWire v783 (Zenodo 10676866): `proofread_connections_783.feather` (16.8M edges, per-neuropil, with neurotransmitter scores), `proofread_root_ids_783.npy` (139k neurons), `flywire_neuron_annotations.tsv` (cell type, super_class, side, etc.). Not in git.
- `external/Drosophila_brain_model` Shiu et al. 2024 whole-brain LIF model (Brian2), with `Connectivity_783.parquet`.
- `external/flyvis` connectome-constrained fly visual system (Lappalainen 2024). Pretrained models downloaded: `flyvis.NetworkView(flyvis.results_dir / "flow/0000/000").init_network()`.
- `external/flybody` MuJoCo fly body. `flybody` itself pins numpy 1.26, so it is NOT installed; load `external/flybody/flybody/fruitfly/assets/fruitfly.xml` with plain `mujoco`.
- `external/OpenCat-Quadruped-Robot` Petoi Bittle firmware + serial protocol (pyserial installed).
- `firmware/blink` test sketch. Seeed XIAO ESP32S3: `arduino-cli compile --fqbn esp32:esp32:XIAO_ESP32S3 firmware/blink` then `arduino-cli upload -p /dev/cu.usbmodem* --fqbn esp32:esp32:XIAO_ESP32S3 firmware/blink`.

Python 3.12 env (uv): torch (MPS/CUDA), torchvision, numpy, pandas, pyarrow, scipy, networkx, navis, brian2, mujoco, dm_control, gymnasium, stable-baselines3, opencv, flyvis, pyserial, esptool, cflib (Crazyflie drones), jupyterlab.
