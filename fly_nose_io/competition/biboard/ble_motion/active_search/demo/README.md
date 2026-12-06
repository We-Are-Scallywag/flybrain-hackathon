# Start Fly Nose for a live demonstration

Leave Fly Nose open and advertising on both enrolled handsets. The compiled defaults end in 0BC3 on the 17 Pro Max and C351 on the 16 Pro. Power up the dog before presenting. For a walking trial, put it on the clear floor with turning room and an operator at the switch. A fresh boot gives the scanner one session. Stop a trial with Ctrl-C or the attended switch.

From the repository root, run the following with the dog's Bluetooth address and its private operator key. With the dog standing on the floor this authorizes the stand, sensing and bounded search sequence.

```bash
uv run --no-project --with bleak python -m fly_nose_io.competition.biboard.ble_motion.active_search.client \
  --demo --address "$DOG_ADDRESS" --key "$KEY_FILE" --attended-clear-open-floor
```

The default starts searching as soon as the standing dog qualifies. For a presenter cue, add `--on-cue`. Start the command before introducing the dog. When the terminal says “Standing”, press Enter within four seconds to release the search. A missed cue sends STOP. Pressing Enter authorizes a search, and the dog starts its movement probe only when its enrolled phone measurements qualify. Expect a stationary sampling dwell before the first step. The ground-truth finish still requires an observer.

The client connects on the first matching dog advertisement. The dog requests a 15–20 ms Bluetooth connection interval. Signed opcode 15 starts the FlyWire scanner during the four-second posture check. Sensing continues through stand. Signed opcode 14 still starts the actual search. A standing dog can wait or abstain if target or decoy reports are missing. Identification, heading selection and physical travel are separate measurements.

During the powered soft rise and ready phase only, acceleration magnitude can depart from the stationary 7.5–12.5 m/s² range. The dynamic range is 0.5–2 g. This is an engineering choice. Tilt, sensor freshness, finite values and stock exceptions are checked throughout. A gait requires a clean IMU reading, and walking uses the original range. The full-motion tests include both floor excursions and the supported low excursion.

Petoi defines 7.0 V low and 6.8 V no-battery for the 7.4 V supply in its pinned B10 source. At 6.8–7.0 V, the new handler pauses before the next servo write and takes up to two more ADC readings, each after 1 ms. Both must be at least 7.0 V to proceed. A repeat low, a reading below 6.8 V, an ADC rail or a stock low-battery flag stops the run. The lowest original reading is retained in the trip record. [Petoi configuration](https://github.com/PetoiCamp/OpenCatEsp32-Quadruped-Robot/blob/00266bdcf3d65ca61afdf34acfb690bb1e671749/src/OpenCat.h)

Provision the published application with `--profile demo` in both [wireless pack scripts](../../../release_wireless/README.md). To rebuild it, use the [search build procedure](../README.md) with staging module `fly_nose_io.competition.biboard.ble_motion.active_search.demo.stage` and run `../verify.py --demo "$STAGE"` with Python. [Hardware trials](../../../../direction_trials/evidence/demo-start.json)

In the first untethered floor run, the Bittle reached READY 7.46 s into the connected command sequence. It heard 233 target reports and zero decoy reports across 11 completed windows. It selected the 17 in all ten scored windows and timed out waiting for the paired evidence required to walk. The final search counter was zero and STOP returned idle. [Floor trial telemetry](../../../../direction_trials/evidence/demo-floor.json)

On the next untethered attempt, the Bittle heard 109 reports from the 17 and 90 from the 16. It selected the 17 in four of four scored windows, entered the stationary sampling step and returned to idle on a radio fault. The operator saw the dog stand and take no forward steps. The fault record does not distinguish packet freshness, signal strength or insufficient dwell samples. [Paired floor trial](../../../../direction_trials/evidence/demo-floor-paired.json)

## Petoi commands and the Fly Nose Bluetooth interface

Petoi’s case-sensitive OpenCat serial commands include `kup` for a normal stand, `kwkF` for forward walking, `kwkL` and `kwkR` for walking left and right, and `d` for rest followed by servo release. On the B10 source revision used here, `?` returns the model and firmware version, and `j` prints stored joint angles. The `p` command toggles pause. [Petoi serial protocol](https://docs.petoi.com/apis/serial-protocol) · [Petoi Python API](https://docs.petoi.com/apis/python-api) · [Pinned OpenCat command handlers](https://github.com/PetoiCamp/OpenCatEsp32-Quadruped-Robot/blob/00266bdcf3d65ca61afdf34acfb690bb1e671749/src/reaction.h)

The Fly Nose Bluetooth service accepts signed binary commands. Opcode 13 requests the soft stand, 14 authorizes a search, and 2 requests STOP. During a search, the receiver samples at rest before choosing a move. A forward probe uses Petoi’s `wkF` table and calls its calibrated joint-write routine. A turn uses `vtL` with a mirrored leg mapping for right. The stand and forward tables in the staged demo source matched the pinned Petoi arrays byte for byte (one posture frame and 116 gait frames respectively). A search acknowledgment establishes authorization; the gait counter and an independent observer establish what happened next. [Petoi gait arrays](https://github.com/PetoiCamp/OpenCatEsp32-Quadruped-Robot/blob/00266bdcf3d65ca61afdf34acfb690bb1e671749/src/InstinctBittleESP.h) · [Fly Nose gait implementation](../gait.inc)

## Full-cycle walking profile

Use the `demo-walk` image for the full-cycle gait. Install it using the [personalization guide](../../../release_wireless/README.md). Use the same locally generated key when issuing commands. Keep Fly Nose advertising in the foreground on both phones, or use the [XIAO beacon alternative](../../../judge_beacon/README.md). Start the 17 some distance across a clear room. The receiver stops at its near threshold after two consecutive target windows at or above −55 dBm. Reflections and phone orientation can change where this happens.

1. Start with the dog supported, legs free, and the switch attended. Use a fresh boot for each test. Set `DOG_ADDRESS` to the dog's Bluetooth control address and `KEY` to the path of your local operator key.
2. Run the supported command from the repository root. The ESP32 teaches the target pattern, scores both enrolled sessions, and requires two consecutive target wins plus fresh reports from both beacons. The stronger beacon can be the decoy.
3. Read `final_search.completed_forward_frames` and observe the legs. Each count means the firmware completed eight calibrated joint writes. One full Petoi forward cycle takes 116 frames within a single forward segment.
4. After the client reports idle, restart the dog. Place it on a clear level floor with turning room, cables out and the operator at the switch. Repeat the command with `--attended-clear-open-floor` in place of `--supported-bench`. Watch the feet and report where the dog stops relative to the phones.

```bash
uv run --no-project --with bleak python \
  -m fly_nose_io.competition.biboard.ble_motion.active_search.client \
  --demo --supported-bench --address "$DOG_ADDRESS" --key "$KEY"
```

The first forward probe follows the dog's initial heading. After each probe, the controller compares two stationary target-signal samples with the previous dwell. A consistent gain requests another forward walk, a consistent loss requests an exploratory turn, and overlapping evidence ends the trial. Each probe is limited to 1.5 seconds. A STOP command, loss of radio freshness or loss of the operator heartbeat can end movement sooner. The ESP32 checks tilt, power and ownership before joint writes. Firmware command counts measure output to the servos. Use the observer or footage to score travel, turns and arrival.

To reproduce the native verification, stage the open-source Petoi revision with the `active_search.demo.walk_stage` module. Then run `python fly_nose_io/competition/biboard/ble_motion/active_search/demo/verify_walk.py STAGED_DIRECTORY`. The verification uses synthetic radio input, the real circuit weights and Petoi gait tables, and intercepted servo writes. [Decoy-only hardware test](../../../../direction_trials/evidence/demo-walk-decoy-only.json) · [Near-target hardware test](../../../../direction_trials/evidence/demo-walk-near.json)

With the 17 across the room, the supported dog scored the 17 twice, issued one forward move and counted two completed gait frames. Its rail estimate fell to 6.651 V under servo load. It tripped the 7.0 V power cutoff and acknowledged idle. The receiver had a fresh heartbeat and no IMU or local interlock flags. A complete physical gait cycle and floor travel with this firmware await a powered trial. [Supported hardware trace](../../../../direction_trials/evidence/demo-walk-far.json)

### Optional staggered gait entry

The `demo-slew` candidate addresses the transition that produced the supported 6.651 V trip. Its entry moves one joint by up to 2° per update and waits at least 4 ms between entry writes. It selects the stock walking frame closest to the current pose, then plays the cyclic gait. The forward probe, including entry, expires after two seconds. Count initial joint writes in `entry_joint_writes` and completed dynamic frames in `completed_forward_frames`.

The installed robot ran `demo-walk`. The staggered entry has been built and tested on the host with the real Petoi table. Its effect on servo voltage and floor travel requires a physical trial with a charged pack. The 7.0 V cutoff applies to both profiles. [Native verification](../../../../direction_trials/evidence/demo-slew-native.json)
