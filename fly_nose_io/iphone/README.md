# Fly Nose iPhone advertiser and circuit scanner

The phone's service UUID is shown on the main screen. Tap **Start** and, when **Advertising** appears, read the UUID or use **Share UUID → Copy**. The display, share sheet, advertised service and scanner enrollment all use the same 128-bit value. The scanner accepts lowercase, hyphenated UUID text.

**Pause** stops advertising. Opening **Circuit scanner** also pauses. Return to the advertiser and tap **Resume** to publish the same service again. **End session** stops advertising and returns to **Start**. Each phone publishes one primary Bluetooth LE service with read-only protocol version 1. The advertisement requests only that service UUID. Bluetooth recovery requires an explicit Resume.

## A fixed UUID per phone

The app creates the UUID once, on first launch, and saves it in `UserDefaults` (key `serviceUUID`). This is the only value it stores. Every Start and Resume reuses it: after Pause, End session, lock, a force-quit, relaunch, a restart of the phone and an install over the top of the same bundle identifier. Deleting the app deletes the UUID, and a build with a different bundle identifier is a different app with its own UUID. Builds 1 and 2 stored nothing, so the first launch of this build over either of them creates the UUID once.

**Refresh UUID** creates a new one, only after a confirmation. It breaks the enrollment of every receiver that uses the old UUID. If the phone was advertising, it restarts on the new UUID.

## Lock and background

The app keeps the screen awake during startup, advertising and scanning, then restores the previous idle-timer setting on pause, end or scanner stop. The phone therefore does not lock by itself. The app declares the `bluetooth-peripheral` and `bluetooth-central` background modes. A manual lock or a switch to another app no longer pauses the session, as it did in build 2.

Foreground is still required for the robot's receiver. In the background iOS takes the service UUID out of the ordinary advertisement and puts it in Apple's overflow area. Only an iPhone that scans for that exact UUID still finds it. A Linux receiver or the XIAO does not see it. iOS also advertises less often in the background. When the app returns to the foreground it stops and restarts advertising without a tap. The status shows **Restarting advertising.** until CoreBluetooth confirms the start without an error, and only then **Advertising**. See Apple's [background processing guide](https://developer.apple.com/library/archive/documentation/NetworkingInternetWeb/Conceptual/CoreBluetooth_concepts/CoreBluetoothBackgroundProcessingForIOSApps/PerformingTasksWhileYourAppIsInTheBackground.html).

If iOS ends the app in the background, open it and tap **Start**. The UUID is unchanged.

## Build and sign

On a Mac with Xcode 16 or later, open `FlyNose.xcodeproj` and choose the **FlyNose** scheme. The deployment target is iOS 16. Use an Xcode version that supports the installed iOS on both phones. An unsigned device build can be checked from this directory with:

```sh
xcodebuild -project FlyNose.xcodeproj -scheme FlyNose -configuration Debug \
  -destination 'generic/platform=iOS' CODE_SIGNING_ALLOWED=NO build
```

For an authorized device run, select the FlyNose target, open **Signing & Capabilities**, choose your development team and enable automatic signing. When installing over an earlier signed Fly Nose, retain that signing team and its exact bundle identifier. This revision uses version 1.0, build 3. Installing it over build 1 or 2 creates the saved UUID on first launch and requires one new enrollment. Later installs over the top and relaunches keep it. Connect and trust each phone, enable Developer Mode if prompted, select it as the run destination and run from Xcode.

## Two-phone bench check

1. Use the iPhone 17 Pro Max as target and the iPhone 16 Pro as decoy. Open Fly Nose on both, enable Bluetooth, tap **Start** and allow Bluetooth access. Keep both screens unlocked with the apps in the foreground. Wait for **Advertising** on each and verify the two UUIDs differ.
2. On the scanner host, enroll the first UUID as `--target` and the second as `--decoy` using the scanner capture tool. Transcribe directly or copy the text without switching either app away. Check the scanner receives packets for **both** IDs before proceeding.
3. Lock the target only. Wait for in-flight reports to drain and verify that a Linux or XIAO receiver stops getting target packets while decoy packets continue. Unlock, wait for **Advertising** without tapping anything and look for fresh primary reports under the original enrollment. Repeat with a switch to another app. With the **Circuit scanner** screen and with a manual **Pause**, verify the receiver stays quiet until **Resume**.
4. Pause or end during startup, then resume or start immediately. Verify only the current session advertises. Test Bluetooth off/on and permission denial/restoration. Verify the displayed UUID is unchanged if iOS restarted the process after a Settings change. Verify turning the radio back on alone produces no packets. Record whether the device's normal auto-lock behavior returns when paused.
5. End the target session. Verify the UUID stays on screen and the next **Start** advertises the same one. Force-quit and relaunch and verify the same UUID again. Tap **Refresh UUID**, confirm, and check that only the new UUID is on air. Record the new ID before starting a new receiver trial.

## Circuit scanner (opt-in)

**Circuit scanner** on the main screen opens a second, optional mode for a second phone. It listens for one or two enrolled sessions and runs the fly circuit on-device. Opening this screen pauses advertising on this phone. Returning to the advertiser and tapping Resume republishes its UUID. The scanner creates no Bluetooth central until **Start**. Leaving the screen, **Stop** or losing Bluetooth ends the session and discards the taught pattern. Lock and background do not end it. In the background iOS ignores the duplicates option and reports each phone rarely, so most windows read *Empty* until the app is open again. Film with the scanner in the foreground.

- **Circuit.** The weights, calibration and Python golden fixtures come from [`fly-nose-phone.html`](../../docs/research/fly-nose-phone/fly-nose-phone.html), the same file as the browser replay. Xcode copies it into the bundle by file reference (group **Circuit (shared, read-only)**), so this directory holds no copy of the weights. [`Circuit.swift`](FlyNose/Circuit.swift) ports [`engine.js`](../../docs/research/fly-nose-phone/engine.js) and keeps its Float32 storage and Double accumulation. When the screen opens, the app replays the six embedded fixtures and compares every Kenyon-cell bit and score with Python. It also compares the export’s declared pack SHA-256 with the pinned identifier and checks the token-to-glomerulus map. If any of these checks fail, **Start** stays disabled.
- **Enrollment.** Paste the target UUID and, optionally, a decoy UUID. One transmitter is enough. Each session is fed to the circuit as the token `uuid:<lowercase UUID>`. It maps to three of 53 glomeruli by SHA-256, as `fly_nose.encoder.token_glomeruli` does. A UUID only selects broadcasts. It authenticates nothing, and anyone can advertise it.
- **Packets.** The scan asks CoreBluetooth only for the enrolled service UUIDs, with duplicates allowed in the foreground. A report counts only if its primary advertised service list names exactly one enrolled session and its RSSI is not 127 (unavailable). Other reports are dropped unrecorded. The app keeps only a slot label and an RSSI for the open window. It keeps no peripheral object, address or name. It writes nothing to disk, logs nothing and has no network code.
- **Windows.** The windows are fixed at 500 ms on the monotonic clock, starting when scanning starts. A packet is stamped when its callback runs. When a window closes, each enrolled session is fed to the circuit separately, from the median RSSI of its reports. When the main queue stalls, the scanner processes the buffered reports and jumps to the latest completed window. Only that latest reading can trigger a haptic. The first target window with one or more active Kenyon cells teaches the pattern. Its in-sample similarity is 1.000. A received target packet can activate zero cells. The scanner then shows *Unknown* and keeps listening on the same enrollment. Later windows show the weighted KC overlap with that pattern, plus the report count, median RSSI and active KC count.
- **Unknown and empty.** *Unknown* means no comparison is possible: no window has closed, the session ended, or the target is not taught yet. A decoy heard before teaching is also unknown. *Empty* means a full window closed with zero accepted reports. The circuit still runs on that empty input, which gives no KC activity and a score of 0, like the replay's "Missing packets" fixture. A partly filled window at Stop is discarded, never reported as empty.
- **Feedback.** A disc's fill and size track similarity, clamped to [0, 1]. An optional haptic, off by default, fires at most every 2 s when the target's computed similarity is at least 0.5. That level is a display cue, not a detection threshold. Nothing drives a motor.
- **Pair preview.** Before Start, the app runs the circuit offline on the enrolled pair at the export's fixed levels: teach at −68 dBm, test target and decoy at −77 dBm. It flags pairs that separate poorly. This matters in practice. In a Python survey of 200 random UUID pairs, 35 shared at least one glomerulus. The equal-RSSI decoy matched or beat the held-out target in 22 pairs. The held-out target scored 0 in some pairs. Keep the first assigned pair for the trial even if the preview warns. Record every attempted pair, including failures. The preview uses no radio data.

### Two-phone filming

1. Install the same build on both phones. On phone A, tap **Start** and wait for **Advertising**. On phone B, open **Circuit scanner** and wait for the reference-check line. Enter A's UUID as the target. **Share UUID → Copy** on A leaves Fly Nose in the foreground. With Universal Clipboard (both phones on the same Apple ID with Handoff on) you can paste it on B. Otherwise type it. If sharing opens another app on A, return to Fly Nose and wait for **Advertising** before continuing. Check the pair preview.
2. Tap **Start** on B. Hold A near B until the scanner shows that it has taught the target. Then move A away, cover it or tap **Pause** on A, and film the actual similarity or *Empty* indication. If you move A away, bring it back without restarting advertising. After a pause, tap **Resume** to continue with the same enrollment. **End session** keeps the UUID too, so the next Start needs no new enrollment. The live response depends on the RSSI B actually receives. Distance and similarity need not vary monotonically.
3. Optional decoy: a third phone, or any LightBlue virtual device with its own 128-bit service UUID, enrolled as decoy. Report both scores, including ties, false accepts and misses.
4. Before filming, check that **Empty** appears within about a second of stopping A. After **Refresh UUID** on A, re-enroll and start a fresh scanner session.

### Xcode steps for the scanner

The project expects the repository layout: `docs/research/fly-nose-phone/fly-nose-phone.html` two levels above this directory. In Xcode the file appears in red if it is missing, and the build fails at the copy step rather than shipping without weights. Build and sign as above. The existing `NSBluetoothAlwaysUsageDescription` now also covers scanning. `Info.plist` adds the two Bluetooth background modes and Xcode merges it into the generated plist. No entitlements or packages are added. The Debug build is unoptimized. The screen shows each window's inference time on that phone. If Debug is too slow for 500 ms windows, run the Release configuration: **Product → Scheme → Edit Scheme → Run → Build Configuration → Release**.

The pure Swift (circuit, enrollment, windows, responder, preview) also builds outside the app. On a Mac, from this directory:

```sh
swiftc -O -swift-version 5 -parse-as-library FlyNose/Circuit.swift FlyNose/Observation.swift \
  tests/CircuitCheck.swift tests/ObservationCheck.swift -o "$TMPDIR/circuit-check"
"$TMPDIR/circuit-check" ../../docs/research/fly-nose-phone/fly-nose-phone.html tests/live_vectors.json
```

It runs the embedded reference check, then compares six random real-format UUID pairs (36 windows) with Python bit for bit. It also checks enrollment parsing, packet selection, window arithmetic, reading kinds and the pair preview.

### Scanner verification on Linux

See the [Linux Swift verification record](tests/SWIFT.md) for the portable core and its replay fixtures. The following project and fixture checks also ran on AArch64 Linux on 2026-12-05.

- `python3 tests/check_project.py`: parsed `project.pbxproj` (32 objects) and resolved every object reference. It checked that the seven Swift files on disk match the Sources phase and the app group. It checked that the single resource resolves to the shared page and its payload, that `tests/` stays out of the target and that there are no background modes. It also checked that no Swift source uses networking, logging, `UserDefaults`, file writes or state restoration, and checked bracket balance. This was a text check, not a compile.
- `tests/make_vectors.py`: generated `tests/live_vectors.json` from the team model (pack `9596f040…`, 53 glomeruli). It ran six seeded random version-4 UUID pairs through teach, held-out, equal and stronger decoy, empty and return windows. The `--survey` run produced the 200-pair figures above.
- `node tests/check_live.mjs`: used the unmodified shared `engine.js` and payload, a line-for-line JavaScript mirror of the Swift token map and enrollment parser, and the responder semantics. It matched Python on all 36 windows: every KC bit, scores within 10⁻⁵, the token maps and the reading kinds. Four deliberate mutations each made it fail: glomerulus count off by one, uppercase token, teaching disabled and duplicate glomeruli allowed.

An iOS build and a phone run are still needed for Apple-framework type checking, the in-app reference check, CoreBluetooth delivery and duplicate rate, real RSSI, device inference time, haptics and layout.

## Advertiser verification limits

Swift 6.2.3 on ARM64 Linux compiled and ran the production session state machine in Swift 5 mode. All 16 combinations of interruption phase, prior idle-timer setting, and pause/end passed. The checks exercise stale callbacks after Resume, refusal to activate in the background, retained versus retired UUIDs, ending while paused, fresh process state and restoration of the prior idle-timer setting. The Swift frontend parsed all seven application sources and the static Xcode project check passed. [Production state machine](FlyNose/AdvertisingSession.swift) · [Executable checks](tests/AdvertisingSessionCheck.swift)

The Linux records, in the paragraph above and in the scanner section, describe build 2. That build kept the UUID in memory only, retired it at End session, paused on background entry and declared no background modes.

Build 3 changed the state machine and its checks: the UUID is given at construction and survives pause and end, `replaceID` is refused under a live radio, and `restart` returns a pending or confirmed start to starting for the foreground return. The 16 combinations passed with Swift on macOS on 2026-12-05, not on Linux. `tests/check_project.py` now checks that `Info.plist` declares exactly the two Bluetooth background modes and that only `Advertiser.swift` uses `UserDefaults`; it passed. Build 3 compiled and signed for a generic iOS device with Xcode on the same day. It was not run on a phone.

Only a signed install and an observing receiver can establish iOS callback timing, radio silence during pause, the same UUID on air after Resume, End session, relaunch and foreground return, what a receiver sees while the phone is locked, and actual display auto-lock behavior. For the portable test alone, run from this directory:

```sh
swiftc -O -swift-version 5 -parse-as-library FlyNose/AdvertisingSession.swift \
  tests/AdvertisingSessionCheck.swift -o /tmp/fly-nose-advertiser-check
/tmp/fly-nose-advertiser-check
```

CoreBluetooth starts advertising asynchronously and schedules advertisements on a best-effort basis. Scanner reception is the on-air check. [Apple peripheral programming guide](https://developer.apple.com/library/archive/documentation/NetworkingInternetWeb/Conceptual/CoreBluetooth_concepts/PerformingCommonPeripheralRoleTasks/PerformingCommonPeripheralRoleTasks.html)
