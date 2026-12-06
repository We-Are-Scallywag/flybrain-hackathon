# Fly Nose final-round demo

**Start with the film.** Play `fly-nose-final-round.mp4` full screen. For a judge-selected example, open `index.html` in a browser, choose a bearing and radio condition, then press **Play**. Both files work offline once downloaded. The website replays captured data. The command below executes the actual decision code on the virtual ESP32.

## Live on the Spark

From the public repository root, run:

```bash
python fly_nose_io/competition/direction_trials/final_round/live.py
```

The default case uses the eight-direction study's recorded noisy behind-target survey. Let the guest print its first decision before revealing the starting geometry. Expect **BACK** on the first survey and **FORWARD** on the second. The simulated torso started 55.0 cm from the iPhone 17 and finished 12.6 cm away. The competing iPhone 16 finished 85.9 cm away. The guest receives only the 48 enrolled-target measurements per survey. The live replay checks replies against the archived UART receipts.

Invite the judge to choose a direction or remove the signal gradient.

```bash
python fly_nose_io/competition/direction_trials/final_round/live.py --bearing=-90
python fly_nose_io/competition/direction_trials/final_round/live.py --condition flat
```

Expect **RIGHT** for the first choice in the right-hand case. Expect **ABSTAIN** for equal target strength at all four positions. The silent case makes no guest direction query because no target passed the recognition gate. On another machine, follow the [Xtensa emulator setup](../xtensa_emulator/README.md) and supply `--qemu` and `--build`. On a laptop without QEMU, `--check` explicitly selects archived verification.

## What to say

“The dog starts facing away from its target. Two phones are broadcasting, and the decoy transmits more strongly. The fly circuit identifies the enrolled target. The dog walks to four sampling positions; the virtual ESP32 compares how target strength changes across the floor. Watch the first decision: back. On the second survey, it chooses forward. The physics engine scores the finish from the body’s actual pose.”

If asked what the fly wiring contributes: “The fly antennal-lobe circuit supplies recognition. In our separate simulated receptor-dropout test it scored 94.2% versus 86.4% for one trained network; receptor-type averaging scored 98.6%. Spatial comparisons select the heading.” [Benchmark and independent audit](../../learned_nose/independent/AUDIT.md)

If asked what ran on a real dog: “The physical Bittle’s ESP32 heard both phones, selected the 17 in six of six scored decisions, and walked until its nose touched the target. We set the initial heading, armed it over USB, and the operator lifted it at contact. Unknown-heading walking is the simulation you saw.” [Operator observation](../../biboard/evidence/usb-replacement-sniff/floor-contact02-operator.json) · [Physical trial replay](../../biboard/evidence/usb-replacement-sniff/floor-contact02-summary.json)

## How far the simulation result goes

The external-pose survey picked the correct first quadrant in all eight clear layouts and the same eight with ripple, noise and dropouts. Four of eight finished within 15 cm in each condition. The behind-target trial took 491 simulated seconds and 13.78 m of survey and approach travel. Its animated path is time-compressed. The separate inertial-only survey picked eight of eight first directions at its matched simulated calibration. A gyro-bias test gave a wrong turn. The short wireless gait with the deployed safeguards earned zero arrivals in 30 physics trials. The physical dog is optional for this presentation. [Pose-guided survey](../four_site_firmware/README.md) · [IMU-only comparison](../imu_survey/README.md) · [Short-gait trials](../firmware_room/README.md)
