# Provision the wireless Bittle X application

This pack contains the program used for the team's battery-only two-phone test, with the entire 32-byte operator key and both ESP32 application integrity fields removed. It is a compressed container. It cannot boot or accept commands until personalized. The personalizer generates a fresh 256-bit key on your computer and reconstructs the application segment checksum and appended SHA-256. Python 3 is the only packaging dependency. No USB or Bluetooth device is accessed.

For the original wireless profile, run the commands below from the repository root. For the current Bluetooth walking demo, start at [Provision the Bluetooth walking demo](#provision-the-bluetooth-walking-demo).

```bash
dir=fly_nose_io/competition/biboard/release_wireless
profile=v1
private="$HOME/fly-nose-judge-private"
python3 "$dir/personalize.py" --profile "$profile" "$private"
(cd "$HOME/fly-nose-judge-private" && sha256sum -c SHA256SUMS)
uv run --no-project --with esptool==4.7.0 esptool.py --chip esp32 image_info "$HOME/fly-nose-judge-private/firmware.bin"
```

The resulting application is **1,608,576 bytes**. Both it and `control.key` contain your private operator credential. Keep both local. Use this key with the [BLE client](../ble_control/README.md). [Mutable session enrollment](../ble_enrollment/README.md) · [Motion admission and trial protocol](../ble_motion/README.md)

For the supported-rig V2 profile, use a fresh directory and add `--profile v2` to **both** `personalize.py` and `check_stock.py`. Its application is 1,610,560 bytes. A supported Bittle reached stand over Bluetooth. During a separate supported turn, the onboard rail estimate fell below 7.0 V and the robot returned to idle. Six-second walking and direction finding on the floor have not been demonstrated with this profile. [V2 controls](../ble_motion/v2/README.md) · [Measured trial](../../direction_trials/evidence/v2-supported.json)

The experimental onboard search profile uses `--profile active-search` with both scripts. Its application is 1,613,056 bytes. On the replacement Bittle the image passed USB flash verification, booted idle and answered an authenticated Bluetooth search-status check. The check ended at rest with zero moves issued. Physical selection of a heading and arrival from that heading are still unverified. [Installation record](../../direction_trials/evidence/active-search-install.json) · [Search behavior and trials](../ble_motion/active_search/README.md)

Use `--profile stand-trace` on both scripts to provision the instrumented 1,613,568-byte search application. The recorder captures a short IMU history at the first stand event after boot. [Recorder and supported test procedure](../ble_motion/active_search/stand_trace/README.md) · [Floor result](../../direction_trials/evidence/stand-trace-floor.json)

Use `--profile demo` with both scripts for the 1,613,760-byte presentation build. It prepares phone sensing during leveling, handles acceleration during the soft stand and remeasures borderline servo voltage. [Run the demo](../ble_motion/active_search/demo/README.md)

### Provision the Bluetooth walking demo

Choose `demo-walk` for the 1,614,656-byte onboard search application with Petoi’s forward walking gait. Choose `demo` to reproduce the earlier run in which the dog stood and selected the target. The commands below use a fresh private directory so you can keep the credentials for an earlier installation.

```bash
dir=fly_nose_io/competition/biboard/release_wireless
profile=demo-walk
private="$HOME/fly-nose-walk-private"
python3 "$dir/personalize.py" --profile "$profile" "$private"
(cd "$private" && sha256sum -c SHA256SUMS)
uv run --no-project --with esptool==4.7.0 esptool.py --chip esp32 image_info "$private/firmware.bin"
```

Verify that esptool reports a valid checksum and validation hash. The distributed `bittle-b10-demo-walk.fnpack` has SHA-256 `b14676212141c08b1aa9736225c87e74f2332a87dffd8d9558e3e2963d9a5bef`. The personalizer checks this digest before writing an application. Complete the matching-device checks below to install the application. To rebuild from source, use `fly_nose_io.competition.biboard.ble_motion.active_search.demo.walk_stage` as the staging module in the [search build instructions](../ble_motion/active_search/README.md).

**Optional simulator-tested gait entry.** The `demo-slew` candidate chooses a forward-gait frame close to the current commanded posture, then approaches it one joint at a time. Its servo timing has been tested in the native receiver simulator. Real servo current, battery voltage under load and physical walking with this specific build remain unmeasured. The installed competition profile is `demo-walk`.

To inspect the candidate offline, run `python3 "$dir/personalize.py" --profile demo-slew "$HOME/fly-nose-slew-private"` and the esptool `image_info` command above on that directory’s application. The application is 1,615,280 bytes. The distributed `bittle-b10-demo-slew.fnpack` has SHA-256 `611acbf00cb5354173dac87f3c19a4b8aad6182657e8e4bb2e2e727ba2eb4da1`. To stage its source, use `fly_nose_io.competition.biboard.ble_motion.active_search.demo.slew_stage`. [Candidate verification](../../direction_trials/evidence/demo-slew-native.json)

Install only on a separately verified matching Bittle X BiBoard V1, calibrated B10_250717, with the exact active app0 layout and stock security settings documented in the [installation guide](../JUDGE-INSTALL.md). Complete steps 1 and 2 of that guide first, including the physical identity, hardware profile, eFuse review, individual double backup and comparison. For step 3 use the following guard in the same shell. It checks both saved dumps, stock partition and active-slot records, the rollback slot, the personalized application and its local key together. Keep the operator at the switch with the dog supported during reset. After the guard passes, the two commands below write and verify only app0.

```bash
# For the original v1 example, set profile=v1 and private="$HOME/fly-nose-judge-private".
# For the walking demo, keep the profile and private directory from the preceding step.
python3 "$dir/check_stock.py" --profile "$profile" "$backup" "$private"
esp write_flash 0x10000 "$private/firmware.bin"
esp verify_flash 0x10000 "$private/firmware.bin"
```

Power-cycle the supported dog after successful verification. Keep the original backup for the same-unit rollback procedure in the installation guide.

For a walking trial, use the target and decoy UUIDs shown on the two foreground advertisers. A judge’s XIAO running the [service beacon](../judge_beacon/README.md) can substitute for either advertiser. The compiled defaults are target `707832c4-b2f2-4f2b-86c6-2a4950960bc3` and decoy `99967528-0625-472c-8271-6963cb45c351`. For other UUIDs, use the [enrollment command](../ble_enrollment/README.md) before the first scan on each new boot. Follow the [floor setup and Bluetooth run instructions](../ble_motion/active_search/demo/README.md), setting `KEY_FILE="$private/control.key"` and `DOG_ADDRESS` to your dog's verified control address. Record what the paws and body do alongside the receiver’s reported phase.

**Original v1 provenance.** The source profile for the first wireless two-phone test is team commit `50ddd2ccbaf5adf42370f0b511b33d7a4edfcc16` with both the motion stage and enrollment overlay. The on-device verification record contains its application hash. Packaging removed the unique key from its only matching segment location; no device flash dump went into the pack. The ELF build identifier continues to identify the original linked program. Each generated application has its own appended digest. [Installation and physical evidence](../../direction_trials/evidence/wireless-qualification.json) · [Firmware and model attribution](../artifacts/NOTICE.md)

The team exercised recognition on the battery-powered dog. Physical motion in this BLE commissioning profile remains subject to its recorded interlocks. Personalized copies have been checked offline; installation on another dog remains unverified.
