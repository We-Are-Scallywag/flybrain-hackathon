# Install the demonstrated application on a matching stock Bittle X

Already using the competition dog? Start with the [judge runbook](../../../AGENTS.md). To install on your own dog, first confirm its profile below. The packaged application is the one verified in flash and used in the [reported contact trial](evidence/usb-replacement-sniff/floor-contact02-summary.json). It uses an onboard BLE receiver and the 4,337-cell model. A USB host arms and logs the run. [Operator observation](evidence/usb-replacement-sniff/floor-contact02-operator.json)

## Identify and back up the judge's dog

Use a Linux host with Bash, Python 3, Git, uv, a USB data cable and space for two independent 4 MiB backups. Clone the judging branch as described in the [runbook](../../../AGENTS.md) and run the commands from the repository root in one Bash shell. Select the actual dog's serial port from the before/after USB inventory. Opening it can reset the ESP32 and move servos. Support the dog with feet clear, keep a person at its switch and close other serial programs.

1. Confirm the stock robot is a calibrated, four-legged Bittle X with BiBoard V1, ICM42670 at 0x69, and firmware identity `B10_250717`. The USB bridge descriptor alone cannot establish this. Check its normal startup console for the IMU and saved calibration. Use the following identity and voltage check with the dog's actual port.

```bash
set -euo pipefail
ls -l /dev/serial/by-id/
read -r -p 'Exact serial path of the supported dog: ' DOG_PORT
test -c "$DOG_PORT"
DOGDIR=fly_nose_io/competition/biboard
image="$DOGDIR/artifacts/bittle-x-b10_250717-contact.bin"
(cd "$DOGDIR/artifacts" && sha256sum -c SHA256SUMS)
uv run --no-project --with pyserial==3.5 python -m fly_nose_io.competition.biboard.control status --port "$DOG_PORT"
```

2. Use the pinned reader to check chip type, flash size and security settings. The demonstrated unit reported ESP32-U4WDH rev 3.1, 4 MiB flash, `FLASH_CRYPT_CNT=0`, both `ABS_DONE` flags false and unrestricted UART download. A different result needs a board-specific port. Leave the backup private on persistent storage. It contains this unit's calibration and settings.

```bash
umask 077
backup=$(mktemp -d "$HOME/bittle-stock-backup.XXXXXXXX")
echo "Keep this backup: $backup"
esp() { uv run --no-project --with esptool==4.7.0 esptool.py --chip esp32 --port "$DOG_PORT" --baud 921600 --after no_reset "$@"; }
esp flash_id | tee "$backup/flash-id.txt"
uv run --no-project --with esptool==4.7.0 espefuse.py --chip esp32 --port "$DOG_PORT" summary > "$backup/efuses.txt"
cat "$backup/efuses.txt"
esp read_flash 0 0x400000 "$backup/first.bin"
esp read_flash 0 0x400000 "$backup/second.bin"
cmp "$backup/first.bin" "$backup/second.bin"
(cd "$backup" && sha256sum first.bin second.bin > SHA256SUMS)
```

3. Check the partition table, both OTA selection records, the active app header and the packaged artifact. This check accepts the exact OTA metadata and layout observed in our stock dog. That layout selects app0 at 0x10000 with a length of 0x1e0000. The other app begins at 0x1f0000. Even a healthy but differently configured unit needs a separate review. The script also extracts the complete original app slot for rollback.

```bash
python3 - "$backup" "$image" <<'PY'
from pathlib import Path
import hashlib, sys
folder, image = map(Path, sys.argv[1:])
original = (folder / "first.bin").read_bytes()
app = image.read_bytes()
def require(condition, message):
    if not condition:
        sys.exit("STOP: " + message)
require(len(original) == 0x400000, "stock dump size")
require(hashlib.sha256(original[0x8000:0x8c00]).hexdigest() ==
        "0a8b5720e7b77ff11f1462458c3a509dee79224e5279898f26d6a2e3ae0517b7", "partition table differs")
require(original[0xe000:0xe020].hex() ==
        "01000000ffffffffffffffffffffffffffffffffffffffffffffffff9a984347", "first OTA selection differs")
require(original[0xf000:0xf020].hex() ==
        "00000000ffffffffffffffffffffffffffffffffffffffffffffffffffffffff", "second OTA selection differs")
slot = original[0x10000:0x1f0000]
require(slot[:4] == bytes.fromhex("e905022f"), "stock app0 image profile differs")
require(b"FN contact start" not in slot and b"FN bench accepted" not in slot, "custom image already installed")
require(len(app) == 1586144 and len(app) <= len(slot), "app size")
require(hashlib.sha256(app).hexdigest() ==
        "fd66d4b065a4f30ceb6aba8b4a58eefc5f6aeceef5c873cae46980e3e5eb04a0", "app digest")
with (folder / "stock-app0.bin").open("xb") as handle:
    handle.write(slot)
print("Confirmed original app0 and matching application. Retain this dog's complete backup.")
PY
```

## Install and verify

Continue only after the identity, physical setup, eFuse check and offline guards above pass. This operation replaces the currently selected application. Its range is inside app0, preserving the bootloader, partition table, OTA metadata, NVS calibration and other partitions. Use the application-only command below. Generic PlatformIO upload also writes system regions. On verification success, power-cycle the supported dog.

```bash
esp write_flash 0x10000 "$image"
esp verify_flash 0x10000 "$image"
```

Look for `verify OK (digest matched)`. On reboot check the stored identity, calibration and normal IMU discovery. Run `status`, then `sniff` with the two enrolled advertisers. Use the [judge runbook](../../../AGENTS.md) for transmitter setup, floor preflight and operator stop. [Host controls](CONTROL.md)

**Rollback on this same unit.** Reconfirm the serial path and support, verify both saved backup hashes and compare the saved slot to the complete dump before restoring. The full-slot install writes only app0. We verified installation and acquired matching original dumps. Physical rollback was not exercised.

```bash
(cd "$backup" && sha256sum -c SHA256SUMS)
dd if="$backup/first.bin" bs=65536 skip=1 count=30 status=none | cmp - "$backup/stock-app0.bin"
esp write_flash 0x10000 "$backup/stock-app0.bin"
esp verify_flash 0x10000 "$backup/stock-app0.bin"
```

## Rebuild or change the phones

The included binary listens for target `707832c4-b2f2-4f2b-86c6-2a4950960bc3` and decoy `99967528-0625-472c-8271-6963cb45c351`. The archived physical trial used those service UUIDs. The XIAO judging beacon can transmit either selector. To use two different UUIDs, rebuild from source and bench-test that image separately. The guide's artifact hash applies only to the included image.

For a clean source build install Python 3.12+, Git, uv, curl and unzip. The [build recipe](README-build.md#build-without-connecting-a-device) pins PlatformIO 6.1.18, the Espressif Arduino 2.0.12 archive by digest, both Petoi source revisions and the export. Project source used for the packaged image is commit `707b3fbf0bb46633a660321fa8855c594beec41d`. Compiler timestamps can change the digest of a rebuild. [Application provenance and licenses](artifacts/NOTICE.md)
