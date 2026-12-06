# Control the replacement Bittle

Connect the dog’s BiBoard USB port to the Spark. In Fly Nose on both phones, keep advertising in the foreground using the enrolled 17 Pro Max target ending in 0BC3 and 16 Pro decoy ending in C351. The dog receives both advertisements and runs the circuit. The Spark sends the arm command and records USB output.

With the dog supported, feet clear and someone at its switch, run these commands from the competition checkout. Opening USB can reboot the board and run Petoi’s startup posture.

```bash
dog() { uv run --no-project --with pyserial==3.5 python -m fly_nose_io.competition.biboard.control "$@"; }
dog status
dog level
dog follow
```

- `status` reads the firmware identity and battery voltage.
- `level` verifies four seconds of fresh stationary posture data on the floor.
- `rest` requests the stock rest posture.
- `sniff` captures up to a minute of recognition windows without walking.
- `head` arms the target-recognition head cue.
- `follow` verifies the level pose, requests stand, then arms a continuous approach along the prepared lane. The dog ends the approach locally at the near-signal threshold, a stop condition, or a 15-second walking limit. An operator verifies physical arrival.
- `contact` arms the supervised final approach on a prealigned lane. Use a phone in its case against a yielding support at nose height. The operator stops the robot at first physical contact. This mode slows in the near zone, maintains signal and posture checks, and caps gait output at eight seconds.
- `trail` requests stand, then arms one forward pulse lasting at most 250 ms. The dog must face down a clear lane. Two qualifying windows must identify the target and measure it at least 4 dB stronger than the decoy. A target already at or above −55 dBm gives no forward pulse. Both phones must remain audible. The module also checks recent reports, power, pose and cancellation. See [firmware protocol](README-build.md).

The motor commands require the bench firmware with `?bench` support. Keep the dog level and the USB cable slack. During an armed run Ctrl-C requests rest. Keep the power switch accessible. Each invocation creates a timestamped local JSONL record. Supply `--log /path/to/new.jsonl` to choose its location.

Both walking modes use an operator-aligned lane. Turning toward an arbitrary phone and independent arrival detection require separate tests.
