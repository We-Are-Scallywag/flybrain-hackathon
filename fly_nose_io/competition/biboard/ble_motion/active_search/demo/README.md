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
