# Enrolled BLE trial on the on-site Linux receiver

The RTX Spark's built-in Bluetooth adapter can receive the two foreground phone advertisers without a dog or XIAO. This command keeps only enrolled UUIDs, host-monotonic timestamps and RSSI. One receiver can hear both phones simultaneously. This path measures the laptop radio and its driver. A separate two-phone configuration runs [live inference on one iPhone](../../../fly_nose_io/iphone/README.md) while the other advertises.

## Bench

1. Choose fresh target and decoy 128-bit UUIDs before viewing model scores. Record each foreground phone app, iOS version, antenna height, phone orientation, measured separation from the receiver, which sources were deliberately on, and start/stop times. Keep failed enrollments. The Apple advertiser retires its UUID when stopped or backgrounded. Assign a new session and teaching window if restarting it.
2. Keep the target stationary. Collect first target only, then target and decoy, then decoy only in a single supervised take if possible. For calibration use independent captures at fixed positions. Mark the positions with a tape measure, repeat a lateral sweep to characterize spatial variation, then revisit a position after a pause to distinguish temporal variation. Keep one set of positions for validation.
3. Run the following from the team checkout. Use a new output path for each attempt. A stopped or invalid capture leaves only an exclusive partial file. Complete captures end on a monotonic tick. The on-site controller is hci0. The optional sudo flag gives a short-lived isolated system-Python helper permission to open a Linux HCI socket with the LE event filter. All discovery, parsing, model execution and file I/O run as the calling account. No persistent adapter, kernel or permission changes are required.

```sh
uv run --no-project --with dbus-fast==5.2.0 python -m fly_nose_io.competition.linux_ble.capture \
  --adapter 0 --sudo-filter --target "$TARGET_UUID" --decoy "$DECOY_UUID" \
  --duration-ms 60000 --output trial-01.jsonl
python fly_nose_io/scanner/calibrate.py trial-01.jsonl --target "$TARGET_UUID" --decoy "$DECOY_UUID"
export PYTHONPATH="$PWD:$PWD/flybrain/demos/fly-nose/src:$PWD/flybrain/packages/flybrain-data/src"
OPENBLAS_NUM_THREADS=4 uv run --no-project --python 3.12 --with numpy==2.5.5 --with scipy --with pandas==3.1.2 --with pyarrow==26.0.1 \
  python -m fly_nose_io.competition.linux_ble.discriminate trial-01.jsonl --target "$TARGET_UUID" --decoy "$DECOY_UUID" --source physical-linux > trial-01.scores.json
```

A valid radio callback provides the original advertising payload, independently of BlueZ's cached GATT service list. The decoder accepts complete 128-bit service-list entries in complete legacy or extended reports. It ignores scan responses, fragments, unavailable RSSI, ambiguous enrollments and malformed events. The XIAO firmware scans legacy reports only. HCI report counts include controller filtering and scheduling. They cannot estimate transmitted packet count. Timestamping occurs when Python receives the HCI event. Each window's packet count, median and age are available from the shared replay reducer.

The optional circuit readout teaches on the first matching target window with at least one active Kenyon cell. Earlier windows remain unscored. If the full file has no usable target, teaching time is null and the report has no scored windows. Each later window feeds both enrolled sources separately to the same calibrated model. A fixed diagnostic threshold of 0.5 is used for the fly selector. The conventional controls use highest observed RSSI or exact session UUID. All methods abstain on empty input, and equal scores are reported as ties. These are receiver-side choices relative to the session labels. A stationary receiver cannot measure homing or arrival.

## Evidence

- **Physical receiver negative control.** Discovery started on the RTX Spark N1X laptop radio. A 2.5-second capture with an unused selector recorded five empty half-second windows. This tested opening, scanning, timing and clean shutdown. It contains no observation of a particular physical phone. [Capture](evidence/physical-receiver-unused-selector.jsonl)
- **On-site listen with unconfirmed transmitters.** A 60-second physical receiver run with the two proposed session selectors produced 598 timing records and zero enrolled reports. Foreground advertising on either handset was unconfirmed. This gives no phone packet rate, dropout rate, RSSI or discrimination result. [Raw capture](evidence/physical-receiver-unconfirmed-advertisers.jsonl)
- **Positive reports on an emulated radio link.** Three Bumble 0.0.236 virtual peripherals advertised on a local software link to Linux VHCI. BlueZ drove the virtual controller with the production capture command. The first three-second run delivered 30 target and 30 decoy reports. In the saved eight-second run the virtual target stopped and the decoy continued. After the teaching window the fly selected the target five times and abstained ten times. Exact selection matched. Strongest RSSI tied five times and selected the decoy ten times. There was no simulated motion, physical RF transmission or iPhone in this test. [Raw event records](evidence/vhci-target-retired.jsonl) · [Circuit comparison](evidence/vhci-discrimination.json)
- **Reproduce the parser checks.** Run `python -m unittest fly_nose_io.competition.linux_ble.test_capture`. To replay the supplied positive file, use the discrimination command with target `97d2829f-b139-4319-a070-533b7772a921`, decoy `d2acc310-b4fd-488a-b536-ee361e1daab4` and source `virtual-hci`.

To regenerate the virtual traffic on a Linux system with VHCI enabled, install Bumble 0.0.236 in a local virtual environment. Launch [vhci_fixture.py](vhci_fixture.py) as an ordinary user with an inherited read/write descriptor for /dev/vhci. If direct access is restricted, this command opens the virtual device, drops privilege, and starts the fixture. Substitute the absolute environment Python and fixture paths. The three advertisers communicate only on that software link.

```sh
sudo -n /usr/bin/python3 -I -S -c 'import os,sys; fd=os.open("/dev/vhci",os.O_RDWR); os.set_inheritable(fd,True); os.setgroups([]); os.setgid(int(os.environ["SUDO_GID"])); os.setuid(int(os.environ["SUDO_UID"])); os.execv(sys.argv[1],[sys.argv[1],"-I",sys.argv[2],str(fd)])' /absolute/path/to/venv/bin/python "$PWD/fly_nose_io/competition/linux_ble/vhci_fixture.py"
```

In another terminal find the newly added hci index in /sys/class/bluetooth. Verify the adapter address is 02:AB:BB:CC:DD:01 with `busctl get-property org.bluez /org/bluez/hciN org.bluez.Adapter1 Address`. Run the normal capture with that index and the virtual UUIDs. Press Enter in the fixture terminal during the capture to retire the virtual target. Press Enter again after capture ends to detach the virtual adapter. Counts and timestamps depend on host scheduling.

The implementation follows the [BlueZ discovery API](https://bluez.readthedocs.io/en/latest/adapter-api/), [Linux Bluetooth HCI event layouts](https://github.com/torvalds/linux/blob/master/include/net/bluetooth/hci.h) and [Bumble's Apache-2.0 virtual controller interface](https://google.github.io/bumble/transports/vhci.html). No upstream source files are bundled. The scanner performs no GATT connections and opens no network listeners.
