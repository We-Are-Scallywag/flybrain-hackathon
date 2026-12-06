# Running the olfactory circuit inside a Bittle X

The BiBoard receives BLE advertisements, computes the selected 4,337-neuron FlyWire circuit and evaluates the target locally. USB arms a single 60-second sensing session and carries diagnostics. A separately armed continuous-walk mode permits up to 15 seconds of forward gait after target recognition. One reboot is required before another trial. Only the two compiled session selectors produce packet records. They identify advertised sessions and provide no origin authentication.

The tested replacement identifies itself as Bittle X, B10_250717. Its 4 MiB flash contains two 1,966,080-byte application slots. The strongest source match is Petoi commit `00266bdcf3d65ca61afdf34acfb690bb1e671749`, which encodes the same model, date, IMU task setup and configuration schema. We cannot identify the exact vendor compilation from a date string. This port keeps the calibration schema and module indexes. On boot it first opens the existing configuration read-only and halts on a different birthmark, version or module count. The stock BLE, classic Bluetooth and Micro:bit client are disabled to give the scanner sole use of the radio. The unused camera and quick demo are also disabled. USB commands and the existing battery-voltage checks are retained. [Petoi source at the matched revision](https://github.com/PetoiCamp/OpenCatEsp32-Quadruped-Robot/tree/00266bdcf3d65ca61afdf34acfb690bb1e671749)

## Build without connecting a device

Use Python 3.12+, Git, uv and unzip. The Espressif release archive is SDK 4.4.5. Espressif published the package as 2.0.12 with an internal `package.json` and version header still reporting 2.0.11. Pin the archive digest.

```bash
work=$(mktemp -d)
git clone --filter=blob:none --no-checkout https://github.com/PetoiCamp/OpenCatEsp32-Quadruped-Robot "$work/opencat"
curl -fLsS https://github.com/espressif/arduino-esp32/releases/download/2.0.12/esp32-2.0.12.zip -o "$work/esp32.zip"
echo "9a4f844ca67812c547a9635cdb0dd2c347cae7a3e855f95f9d490b2f8d340dbe  $work/esp32.zip" | sha256sum --check
unzip -q "$work/esp32.zip" -d "$work/core"
export FLYNOSE_ARDUINO_CORE="$work/core/esp32-2.0.12"
python fly_nose_io/competition/biboard/build.py "$work/opencat" "$work/firmware" \
  --target 707832c4-b2f2-4f2b-86c6-2a4950960bc3 \
  --second 99967528-0625-472c-8271-6963cb45c351
uv run --no-project --with platformio==6.1.18 pio run -d "$work/firmware"
```

The opt-in bench-isolation build's application image occupies 1,577,600 bytes, with 388,480 bytes left in the measured application slot. Static RAM was 51,600 bytes. The staged partition table matched the saved original table byte for byte. The linker retained the strong Arduino `btInUse` definition that preserves Bluetooth controller memory on startup. Reference application SHA-256 is `c8cc04335ad2be1d3db027e0fc349414f493727f2be8eb37d938504277482108`. The earlier 1 s build without bench isolation had digest `a68a84dd9ff908bdeadfa8ba75c6a1ca9ba274eac69b6fe5c41427946db0ceb7`. Build timestamps can change the image digest.

The first unified BiBoard image used the XIAO's 500 ms observation windows. On the real replacement Bittle its teaching window contained four target reports and ten decoy reports. Teaching took 431,254 µs. The session then expired before a second decision was accepted. That firmware had SHA-256 `33afff0c43640d7012c6edf79fbd0e257631086003e188eeade11cd546fe200b`. The 1 s experiment uses the same weights and scoring implementation with a different observation and decision deadline. The XIAO still uses 500 ms windows.

An IMU-corrected stationary qualification build has SHA-256 `03e99d82b6d96a671485dac3fbb781b29af3d4e557b207efbab49e8b385ad30c`. Its ICM42670 fusion source and header are byte-identical to Petoi commit `397dfa733734b0988d57dd7fadfabc30f0dad0d8`. In the July OpenCat wrapper, acceleration is converted into the output array without modifying the raw retained sample. The stock exception thresholds stay in place. [Vendor IMU patch](https://github.com/PetoiCamp/OpenCatEsp32-Quadruped-Robot/commit/397dfa733734b0988d57dd7fadfabc30f0dad0d8)

## Bench commands

The continuous-walk candidate includes the corrected ICM filter and uses 1,581,856 bytes in the application slot with 52,216 bytes of static RAM. Its SHA-256 is `f4a55fc3d217ae3e847b6e8a419968f8176876ef1e4f75e4581707d3b1ea910a`. The partition table matches the stock backup. The preceding stationary-only qualification on this unit yielded 572 fresh ICM samples in four seconds, zero exception flags and zero drops. Pitch ranged from −4.91° to +0.96°, roll from +1.61° to +6.03°. A fresh level test is required on the actual run.

The powered 1 s floor test accepted the follow command and took 990,897 µs to score its second window. The next paired result needed 966,829 µs of compute and arrived 1,023 ms after its window closed. The firmware stopped before issuing any gait frame.

The default BiBoard build now uses 1.5 s observations and strict floating-point `-O2` for the circuit. The compiled hard movement ceiling remains 15 s and live radio freshness remains 750 ms. The 1,584,192-byte application has SHA-256 `f6fd0aab86af4b7910bd268d2578d4e9e27a71f9301045aa9b5524efcb0f3ba1`. Static RAM is 54,264 bytes. The raw capture queue has 256 slots and USB serial output uses a 4 KiB hardware UART transmit buffer initialized before serial startup. In the previous 1,972-report capture, sliding-window maxima were 68 reports in 1.5 s and 125 in 3 s. The larger queue absorbs data received while the previous window is computing. If the queue overflows, the scanner still refuses motion.

An opt-in contact approach adds a separate `?contact` command to this profile. Its application image is 1,586,144 bytes, SHA-256 `fd66d4b065a4f30ceb6aba8b4a58eefc5f6aeceef5c873cae46980e3e5eb04a0`. Both 15 s follow and 8 s contact entry points remain in that image. In the earlier 1.5 s powered floor trial the 15 s follow mode issued 533 forward gait frames in 5.322 s, then the near-signal rule requested rest. Brett saw the dog walk toward the target and stop short. Physical touch in the later contact experiment requires a separate operator observation.

Commands below use USB at 115200 and end with a newline. After arming, read passively. An incoming command can cancel the trial.

| Command | Required state | Onboard behavior |
|---|---|---|
| `?bench` | Idle module, empty queue, no configuration error | Suspends optional voice, touch, Grove and random action inputs in RAM for the current boot. USB input, battery and IMU monitoring remain active. This command sends no motion command. In a restrained trial an unsolicited stock touch action interrupted the dog immediately after its stand acknowledgment. Require the `optional_inputs=off` acknowledgment before positioning for the next trial. |
| `?level` | Bench isolation active, at full USB rest or under voltage | Reports 4 s of fresh ICM samples from a stationary test. Each row combines one fusion update, scaled accelerometry and the corresponding stock exception flag. The diagnostic does not command movement. |
| `?sniff` | Stock reports low battery or a USB full rest immediately preceded this command | Runs recognition and reports changes in walking eligibility. The sensor-only branch skips the stock motion loop and writes no servo commands. Any incoming byte cancels inference. The board stays in that isolated mode until reboot. |
| `?nose` | Prior USB `d` fully acknowledged, feet clear, charged pack, clear queue and no IMU exception | Sends a bounded joint-0 head cue relative to its starting angle. Loss of its target lease returns the head. Stock commands and exceptions override the cue. |
| `?trail` | Prior USB `kup` fully acknowledged, charged pack, clear queue, no IMU exception, supervised and aligned lane | Waits for the measured paired target condition. Plays at most a 250 ms prefix of Petoi's `wkF` keyframes, then selects stock rest. Each leg write rechecks the local deadline and signal gate. The firmware never queues an indefinite walking skill. |
| `?contact` | Same operator-supervised full rest, fresh level pass, explicit stand and clear prealigned lane as follow. An operator must be ready to send USB rest or cut power at first contact. | Requires two consecutive confirmed paired windows and matching live reports. Plays sequential Petoi walk frames spaced at least 15 ms apart. Strong target signal slows the cadence to at most one frame per 35 ms and caps each joint change at 2°. Speed stays slow for the rest of this trial. Live dropout, evidence for the decoy, IMU, undervoltage or manual stop ends the approach. The maximum duration is 8 s. No contact detector is fitted. |
| `?follow` | The 4 s stationary check passed within the past minute, bench isolation is active, and a fresh USB stand is acknowledged | Uses Petoi's repeating 116-frame `wkF` table after paired recognition. It commands joint targets every 10 ms with a 4° maximum increment per joint. It rechecks signal eligibility, its 15 s maximum gait lease and recent valid IMU data before each joint write. Near-target indication, missing or stale evidence, decoy dominance and an operator command terminate further gait frames and request stock rest. The robot starts prealigned to the phone on a supervised clear lane. |

The level check tests every captured sample for finite readings, pitch and roll within 15°, accelerometer norm between 7.5 and 12.5 m/s², and zero stock exception flags. At least 40 samples, zero queue drops and no 250 ms gap are required. During walking the controller checks that a valid attitude update has occurred within the preceding 250 ms.

The current paired gate requires two consecutive 1.5 s windows. Each needs at least two reports from each handset, target similarity at least 0.5 and above the decoy, target median RSSI at least 4 dB stronger than the decoy, and target median below −55 dBm. The older of the latest two handset reports expires after 750 ms. These are experimental proximity thresholds. The gate has no estimate of bearing, target coordinates, obstacle clearance or actual arrival. Servo stopping, displacement and physical link-loss response require independent observation.

The sensor-only diagnostic `FN shadow eligible=1` means the paired signal would allow a gait request in the powered, expressly armed mode. It never requests one. The `motor_writes=0` field identifies the code path. It is not a measurement of physical motor current. The 250 ms and 15 s deadlines bound the issuing of gait frames. Mechanical settling time requires an independent observation.

To run the stock-loop integration checks from this directory:

```bash
c++ -std=c++17 -Wall -Wextra -Werror -I. -Itests/shim tests/robot_hooks_test.cpp -o "$work/robot-hooks-test"
"$work/robot-hooks-test"
```

To check the staged 1.5 s queue, from this directory after the compile above:

```bash
c++ -std=c++17 -DFLYNOSE_DOG_WINDOW_MS=1500 -I"$work/firmware/src" \
  -I"$work/firmware/src/competition/edge/src" tests/staged_fifo.cpp -o "$work/queue-test"
"$work/queue-test"
```
