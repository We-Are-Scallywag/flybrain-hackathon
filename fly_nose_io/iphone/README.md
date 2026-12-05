# Fly Nose iPhone advertiser

Tap **Start** to generate a session UUID. When **Advertising** appears, read the UUID or use **Share UUID → Copy**. The display, share sheet, advertised service and scanner enrollment all use the same 128-bit value. The scanner accepts lowercase, hyphenated UUID text.

Each phone publishes one primary Bluetooth LE service with a read-only protocol version of 1. The app requests only the service UUID in its advertisement. It keeps the UUID in memory, has no networking or logging code, and requests no background modes. Stop, lock or switch away to end the session. A share destination that backgrounds Fly Nose also ends it. Returning to the app requires a new Start and new enrollment.

## Build and sign

On a Mac with Xcode 16 or later, open `FlyNose.xcodeproj` and choose the **FlyNose** scheme. The deployment target is iOS 16. Use an Xcode version that supports the installed iOS on both phones. An unsigned device build can be checked from this directory with:

```sh
xcodebuild -project FlyNose.xcodeproj -scheme FlyNose -configuration Debug \
  -destination 'generic/platform=iOS' CODE_SIGNING_ALLOWED=NO build
```

For an authorized device run, select the FlyNose target, open **Signing & Capabilities**, choose your development team and enable automatic signing. Use a bundle identifier available to that team. Connect and trust each phone, enable Developer Mode if prompted, select it as the run destination and run from Xcode.

## Two-phone bench check

1. Use the iPhone 17 Pro Max as target and the iPhone 16 Pro as decoy. Open Fly Nose on both, enable Bluetooth, tap **Start** and allow Bluetooth access. Keep both screens unlocked with the apps in the foreground. Wait for **Advertising** on each and verify the two UUIDs differ.
2. On the scanner host, enroll the first UUID as `--target` and the second as `--decoy` using the scanner capture tool. Transcribe directly or copy the text without switching either app away. Check the scanner receives packets for **both** IDs before proceeding.
3. Note the trial time and background the target only. Check the target's packets cease after in-flight reports drain while the decoy continues. Reopen the target and verify it stays stopped. Start again, verify the UUID changes, and start a fresh capture with the new target UUID. Repeat with lock and with **Stop** on the decoy.
4. Stop during startup, then immediately start again. Check only the current UUID appears in a fresh capture. Turn off Bluetooth in Settings, return and try Start. Check the off message and that enabling Bluetooth alone does not start a session. Deny access in Settings and try Start again. Restore access and verify a manual Start succeeds.

## Verification limits

On Linux the project plist, scheme, target references, source membership and UUID text format were checked. The lifecycle review covered pending service publication, pending advertising, stale manager callbacks, background entry, permission denial and loss of radio power. Xcode, the iOS SDK and physical radios were unavailable. Compilation, signing, permission UI, actual advertising payloads, stop timing and simultaneous scanner reception on the two phones still require the Mac and bench checks above.

CoreBluetooth starts advertising asynchronously and schedules advertisements on a best-effort basis. Scanner reception is the on-air check. [Apple peripheral programming guide](https://developer.apple.com/library/archive/documentation/NetworkingInternetWeb/Conceptual/CoreBluetooth_concepts/PerformingCommonPeripheralRoleTasks/PerformingCommonPeripheralRoleTasks.html)
