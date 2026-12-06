# Provision the wireless Bittle X application

This pack contains the program used for the team's battery-only two-phone test, with the entire 32-byte operator key and both ESP32 application integrity fields removed. It is a compressed container. It cannot boot or accept commands until personalized. The personalizer generates a fresh 256-bit key on your computer and reconstructs the application segment checksum and appended SHA-256. Python 3 is the only packaging dependency. No USB or Bluetooth device is accessed.

From the repository root, use a new directory on private storage.

```bash
dir=fly_nose_io/competition/biboard/release_wireless
python3 "$dir/personalize.py" "$HOME/fly-nose-judge-private"
(cd "$HOME/fly-nose-judge-private" && sha256sum -c SHA256SUMS)
uv run --no-project --with esptool==4.7.0 esptool.py --chip esp32 image_info "$HOME/fly-nose-judge-private/firmware.bin"
```

The resulting application is **1,608,576 bytes**. Both it and `control.key` contain your private operator credential. Keep both local. Use this key with the [BLE client](../ble_control/README.md). [Mutable session enrollment](../ble_enrollment/README.md) · [Motion admission and trial protocol](../ble_motion/README.md)

For the supported-rig V2 profile, use a fresh directory and add `--profile v2` to **both** `personalize.py` and `check_stock.py`. Its application is 1,610,560 bytes. A supported Bittle reached stand over Bluetooth. During a separate supported turn, the onboard rail estimate fell below 7.0 V and the robot returned to idle. Six-second walking and direction finding on the floor have not been demonstrated with this profile. [V2 controls](../ble_motion/v2/README.md) · [Measured trial](../../direction_trials/evidence/v2-supported.json)

The experimental onboard search profile uses `--profile active-search` with both scripts. Its application is 1,613,056 bytes. On the replacement Bittle the image passed USB flash verification, booted idle and answered an authenticated Bluetooth search-status check. The check ended at rest with zero moves issued. Physical selection of a heading and arrival from that heading are still unverified. [Installation record](../../direction_trials/evidence/active-search-install.json) · [Search behavior and trials](../ble_motion/active_search/README.md)

Use `--profile stand-trace` on both scripts to provision the instrumented 1,613,568-byte search application. The recorder captures a short IMU history at the first stand event after boot. [Recorder and supported test procedure](../ble_motion/active_search/stand_trace/README.md) · [Floor result](../../direction_trials/evidence/stand-trace-floor.json)

Use `--profile demo` with both scripts for the 1,613,760-byte presentation build. It prepares phone sensing during leveling, handles acceleration during the soft stand and remeasures borderline servo voltage. [Run the demo](../ble_motion/active_search/demo/README.md)

Install only on a separately verified matching Bittle X BiBoard V1, calibrated B10_250717, with the exact active app0 layout and stock security settings documented in the [installation guide](../JUDGE-INSTALL.md). Complete steps 1 and 2 of that guide first, including the physical identity, hardware profile, eFuse review, individual double backup and comparison. For step 3 use the following guard in the same shell. It checks both saved dumps, stock partition and active-slot records, the rollback slot, the personalized application and its local key together. Keep the operator at the switch with the dog supported during reset. After the guard passes, the two commands below write and verify only app0.

```bash
private="$HOME/fly-nose-judge-private"
python3 "$dir/check_stock.py" "$backup" "$private"
esp write_flash 0x10000 "$private/firmware.bin"
esp verify_flash 0x10000 "$private/firmware.bin"
```

Power-cycle the supported dog after successful verification. Keep the original backup for the same-unit rollback procedure in the installation guide.

**Provenance.** The deployed source profile is team commit `50ddd2ccbaf5adf42370f0b511b33d7a4edfcc16` with both the motion stage and enrollment overlay. The on-device verification record contains its application hash. Packaging removed the unique key from its only matching segment location; no device flash dump went into the pack. The ELF build identifier continues to identify the original linked program. Each generated application has its own appended digest. [Installation and physical evidence](../../direction_trials/evidence/wireless-qualification.json) · [Firmware and model attribution](../artifacts/NOTICE.md)

The team exercised recognition on the battery-powered dog. Physical motion in this BLE commissioning profile remains subject to its recorded interlocks. Personalized copies have been checked offline; installation on another dog remains unverified.
