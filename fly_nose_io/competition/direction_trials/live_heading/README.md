# Four measured positions, one host-selected heading

A person places the battery-powered Bittle at four marked antenna positions while maintaining a common body orientation. The installed BiBoard takes stationary BLE measurements. The host chooses forward, left, back, right, or abstains using the enrolled target's median RSSI. It displays the estimate after the fourth dwell and measured return to center. There is no motor command in this workflow. Completing an actual step toward a phone or getting around an obstacle requires a separate movement and clearance experiment.

## Check the available evidence

From the checkout root, Python 3.11 or newer can replay the archived stationary hardware stream and run the offline checks without a Bluetooth adapter, key or Bleak.

```bash
pkg=fly_nose_io.competition.direction_trials.live_heading
python -m "$pkg.probe" reference
python -m unittest -v "$pkg.test_probe" "$pkg.test_workflow"
```

The archived battery-only run contains twelve distinct 1.5-second windows at one position. The initial teaching window is excluded, leaving eleven target observations. This protocol's planned final board window at 19.5 s is absent. The archive has neither four positions nor measured yaw and returns `abstain`. Eight offline tests passed. One drove the complete interactive entry point through four fresh fake BLE devices, including enrollment, sniff, stop, pose measurements and on-disk replay. Another interrupted a GATT read and observed the attempted and acknowledged simulated stop. No new on-air trial was performed during implementation. [Original recorded stream](../evidence/battery-only-sniff.jsonl) · [Shared target-only policy](../policy.py)

## Run one physical trial

1. Use the installed keyed wireless application, its private control key, the verified dog control address and two distinct current foreground iPhone service UUIDs. The operator owns the only control connection. Position both phones and keep them fixed throughout. Record their ground-truth locations separately if scoring whether a chosen step would move toward the target.
2. Choose a center and a common antenna height and yaw. Mark four antenna positions 0.35 m from this center along the original body axes. Use a fixed overhead camera, measured grid or jig to read the same tracked antenna point. X and Y are in metres in any one right-handed ground-plane frame. Z is antenna height in metres above the floor. Yaw is body heading in **degrees**, counterclockwise from the frame's +X axis. The center need not be (0,0), or yaw zero. Position tolerances are 35 mm horizontally, 20 mm vertically and 10° in yaw, chosen for this manual assay. Use a measuring setup precise enough to resolve those differences.
3. Run the command below with the actual variables set locally. The numbered output directory must be new. Pick the trial number **before** seeing results; four successive numbers counterbalance the acquisition order. Keep the journal for failed trials. Enter measured values as four space-separated numbers at each prompt. Use Ctrl-C if the dog moved during a dwell, a phone moved, the setup changed, or the position cannot be measured.
4. At each scheduled mark the operator manually repositions the supported dog, performs a supported fresh boot and waits for full rest. A reset can invoke the stock startup posture. Measure the settled pose, step away and keep the antenna position and orientation fixed until the host has requested and observed the stationary stop. Measure that pose again before lifting the dog. After all four marks, manually return to and measure the original center and orientation.

```bash
pkg=fly_nose_io.competition.direction_trials.live_heading
: "${DOG_ADDRESS:?set the verified dog control address}"
: "${CONTROL_KEY_FILE:?set the existing private key file}"
: "${TARGET:?set the target phone session UUID}"
: "${DECOY:?set the other enrolled phone session UUID}"
trial_dir="$HOME/fly-nose-captures/heading-001"
uv run --no-project --python 3.12 --with bleak==3.1.0 python -m "$pkg.probe" capture \
  --out "$trial_dir" --trial-no 1 --address "$DOG_ADDRESS" --key "$CONTROL_KEY_FILE" \
  --target "$TARGET" --decoy "$DECOY"
python -m "$pkg.probe" assess "$trial_dir/capture.jsonl"
```

After each supported boot the previous volatile enrollment is gone. The host checks the idle scanner state and fresh reported stock power status, reinstalls the same enrolled pair using the authenticated enrollment characteristic, then requests exactly one stationary scan. It uses GATT command 1 for sniff and 2 for stop. This uses the existing single-arm-per-boot scanner and 60-second session. Each position has at least three seconds of settling before the start request, then thirteen consecutive completed 1.5-second board windows. The first is a guard. Board window ends 3.0 through 19.5 s give the twelve fixed scoring slots, which remain in time order. Later teaching slots are treated as missing. A missing target packet window stays null. A missed telemetry snapshot, conflicting duplicates, stale/replayed boot state, changed roles, invalid pose or unacknowledged stop invalidates the trial. The live scan has a 32-second host timeout and bounded stop cleanup. The operator sees no intermediate radio scores in the console. [Installed stationary client](../../biboard/ble_control/client.py) · [Volatile enrollment](../../biboard/ble_enrollment/README.md) · [Probe geometry and qualification](../actuation.md)

The journal records UTC and per-run monotonic timestamps, the pose measurements, scanner state, enrolled counts, medians, circuit diagnostic scores, selector-pair fingerprint and stop reply. A BLE power snapshot describes the start only. The concrete Bluetooth address, key and UUIDs are omitted from the journal. The host snapshots are already-reduced 1.5-second values; individual packets cannot be recovered. Operator-entered before/after poses rely on continuous stationary placement between them. An independently recorded overhead video can substantiate that assumption.

## What a direction means

The existing target-only policy compares opposite positions, separately in the first six and last six scoring slots. Each half needs at least three usable values per side. An axis qualifies if the same side is at least 3 dB stronger in both halves. The larger minimum gain wins, with forward/back axis first in an exact cross-axis tie. An axis with insufficient evidence drops out; the other axis can still qualify. `abstain` is a valid result. Decoy values and the circuit's recognition scores are logged diagnostics and do not choose the direction. This policy uses enrolled BLE identity and time-split spatial measurements. Four sequential measurements across reboots can be affected by fading, obstruction or people moving during the trial. A heading estimate is relative to the original center and has no claim to an RF bearing, target arrival or obstacle clearance.
