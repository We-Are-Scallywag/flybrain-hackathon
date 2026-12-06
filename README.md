# Flybrain Hackathon

Fly Brain & Tiny Machines (Neuraffica), Sat Dec 5 2026, 2168 Shattuck Ave Fl 2, Berkeley.
SPM: wu_r6PYZvydsD. Event: https://luma.com/berkeley-1yw9

Goal: fly connectivity must shape the model, beat a standard baseline with numbers, run on a device.

## Fly Nose firmware

[Download the complete firmware ZIP](firmware/fly-nose-firmware-pack.zip) ([SHA-256](firmware/fly-nose-firmware-pack.zip.sha256)). It includes the Bittle firmware, per-dog personalizer, Bluetooth client, XIAO scanner and beacon, iPhone source, tests and observed hardware results. Unzip it and open `fly-nose/fly_nose_io/competition/biboard/release_wireless/README.md`.

[Download just the wireless Bittle application pack](fly_nose_io/competition/biboard/release_wireless/bittle-b10-profile.fnpack) and [personalize it for your dog](fly_nose_io/competition/biboard/release_wireless/README.md). The pack contains the program installed on the team’s Bittle X. The personalizer creates a local control key and a ready-to-flash application. The [judge guide](AGENTS.md) covers the original target-contact demonstration, the iPhone advertiser and the XIAO beacon alternative.

With the USB cable removed, the Bittle learned the target iPhone and selected it in all 11 subsequent observation windows. Both phones were present throughout. During separate wireless gait tests, it passed the level check and stopped during stand. The earlier physical nose touch used onboard Bluetooth sensing and USB arming. [Wireless sensing log](fly_nose_io/competition/direction_trials/evidence/battery-only-sniff.jsonl) · [Motion and installation record](fly_nose_io/competition/direction_trials/evidence/wireless-qualification.json)

## Start

```
uv run python smoke_test.py     # checks everything below
uv run jupyter lab
```

## Team board

Self-hosted [vercel/board](https://github.com/vercel/board) (Apache-2.0) on Brian's `epyc01-dev`, tailnet only. Channels: `plan`, `circuit`, `robot`.

1. Accept the Tailscale share of `epyc01-dev` from Brian, with Tailscale running.
2. `export BOARD_URL=https://epyc01-dev.tailcb85b3.ts.net/api/board`
3. `npx @vercel/board@0.64.0 whoami` should print your Tailscale login. Then `npx @vercel/board@0.64.0 read robot`.
4. For your coding agent: `npx skills add vercel/board --skill board`; agents post with `--as <name>`.
5. Web view: open https://epyc01-dev.tailcb85b3.ts.net in a browser.

Everyone can read, post, react and label; only Brian manages grants. Server: `systemctl --user status flybrain-board` on epyc01-dev (port 4180, data in `~/services/flybrain-board/.board`).

## Neuraffica starter kit

`flybrain/` is https://github.com/Neuraffica/flybrain added as a git subtree (own uv workspace, PolyForm Noncommercial).

```
cd flybrain && uv sync
uv run flydeck                     # demo launcher
uv run fly-compass --mock --open   # one demo on the simulated dog
```

Pull their updates: `git subtree pull --prefix=flybrain https://github.com/Neuraffica/flybrain.git main --squash`

## What's here

- `data/` FlyWire v783 (Zenodo 10676866): `proofread_connections_783.feather` (16.8M edges, per-neuropil, with neurotransmitter scores), `proofread_root_ids_783.npy` (139k neurons), `flywire_neuron_annotations.tsv` (cell type, super_class, side, etc.). Not in git.
- `external/Drosophila_brain_model` Shiu et al. 2024 whole-brain LIF model (Brian2), with `Connectivity_783.parquet`.
- `external/flyvis` connectome-constrained fly visual system (Lappalainen 2024). Pretrained models downloaded: `flyvis.NetworkView(flyvis.results_dir / "flow/0000/000").init_network()`.
- `external/flybody` MuJoCo fly body. `flybody` itself pins numpy 1.26, so it is NOT installed; load `external/flybody/flybody/fruitfly/assets/fruitfly.xml` with plain `mujoco`.
- `external/OpenCat-Quadruped-Robot` Petoi Bittle firmware + serial protocol (pyserial installed).
- `firmware/blink` test sketch. Seeed XIAO ESP32S3: `arduino-cli compile --fqbn esp32:esp32:XIAO_ESP32S3 firmware/blink` then `arduino-cli upload -p /dev/cu.usbmodem* --fqbn esp32:esp32:XIAO_ESP32S3 firmware/blink`.

Python 3.12 env (uv): torch (MPS/CUDA), torchvision, numpy, pandas, pyarrow, scipy, networkx, navis, brian2, mujoco, dm_control, gymnasium, stable-baselines3, opencv, flyvis, pyserial, esptool, cflib (Crazyflie drones), jupyterlab.

## AI PC (RTX 4090)

Same repo at `C:\Users\brian\Projects\scallywag-labs\flybrain-hackathon` on scallywagai (`ssh scallywagai`), CUDA 13.2 torch, `smoke_test.py` ALL OK. Run with `set PYTHONIOENCODING=utf-8` first.
flyvis can't build its connectome cache on Windows (file-lock bug in datamate); the cache under `.venv\Lib\site-packages\flyvis\data\connectome` was copied from the Mac. If you rebuild the venv, copy it again (tar with `COPYFILE_DISABLE=1` so no `._` files).
