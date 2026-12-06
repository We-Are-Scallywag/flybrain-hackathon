# Run Brian's circuit with scanner observations

From the team repository root, point Python at the team's demo and data packages. The command below loads the packed circuit already in the checkout. It runs entirely on the host and sends actions only to a virtual actuator.

```sh
export PYTHONPATH="$PWD/flybrain/demos/fly-nose/src:$PWD/flybrain/packages/flybrain-data/src"
export OPENBLAS_NUM_THREADS=4
uv run --no-project --python 3.12 --with numpy==2.5.5 --with scipy --with pandas==3.1.2 --with pyarrow==26.0.1 \
  python -m fly_nose_io.integration.circuit fly_nose_io/evidence/emulated_ble.jsonl \
  --target 97d2829f-b139-4319-a070-533b7772a921 --decoy d2acc310-b4fd-488a-b536-ee361e1daab4
uv run --no-project --python 3.12 --with numpy==2.5.5 --with scipy --with pandas==3.1.2 --with pyarrow==26.0.1 \
  python -m unittest -v fly_nose_io.integration.test_circuit
```

For separate checkouts, use the team checkout's absolute paths in `PYTHONPATH` and run from the sensing checkout root. Tested with team revision `f48da07647f346b0840a497fda75551dd36aeb61`, using the existing `olfactory.npz` (SHA-256 `9596f0404a6b78f2d0e4b749bf3c67ecfaa30af256e995c9d850637cc53fdf23`). [Source revision](https://github.com/We-Are-Scallywag/flybrain-hackathon/tree/f48da07647f346b0840a497fda75551dd36aeb61/flybrain/demos/fly-nose)

## Input and teaching

Each present 500 ms window supplies one `Advert(("uuid:<enrolled session>",), median_rssi_dbm)`. Each missing window supplies an empty list. The first present window teaches the target and issues no action. Later windows go through the team's `sniff` and `controller.next`. Each model tick corresponds to one window. Movement requests use a proposed 250 ms mock lease. The supervisor reads obstacle and stop inputs independently. Heading is retained in the observation. The circuit's current encoder accepts tokens and RSSI only.

Filtering by the known UUID has already solved target selection. The teaching window is also the source of the first reported similarity; its score is an in-sample check. Neither that score nor decoy rejection establishes learned identification, navigation performance or an advantage from the connectome. A new phone advertising session requires a new enrollment and a new policy instance.

## Observed integration checks

The committed Bumble trace yielded target packet counts of 8, 0 and 0. Approach was 1.0, 0.0 and 0.0. The model requested forward in both empty windows. Independent signal-loss handling kept the mock actuator stopped. Raw BLE windows have unknown obstacle and stop status, so replay leaves the actuator disarmed throughout.

Two tests passed. Together they used both the synthetic JSONL fixture and the virtual BLE capture, then exercised the same circuit policy in two closed-loop rooms. The mock accepted a bounded forward action in each room. An independent obstacle or a missing-target window stopped subsequent motion. These checks use synthetic geometry and a virtual receiver clock. Actual gait response, local watchdog timing and edge inference remain bench tests.
