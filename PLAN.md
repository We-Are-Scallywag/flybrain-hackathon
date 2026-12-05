## Team assignments (Dec 5)

This section updates the draft below where it differs. The owners work independently against the shared interface.

**Brian — circuit and evaluation:** Extract a tractable FlyWire olfactory circuit; document dataset, neurons, weights, input/output mapping and fitted parameters. Build a rewired control and a filtered RSSI search baseline. Evaluate held-out simulated fields and report every trial. Test one-shot learning rather than assume it. Use the on-site RTX Spark N1X (128 GB) for experiments; benchmark a XIAO export.

**BB Open — sensing and robot:** Advertise distinct opt-in session UUIDs on both iPhones; measure packet rate, RSSI variation and loss. Build XIAO logs and verify Bittle UART, voltage, stop behavior and watchdog before supervised movement. Supply actual logs and a scripted actuator to Brian. Start with a stationary target in one clear room.

**Shared interface:** Timestamp, target session ID, median RSSI or null, packet count, window duration, last packet age, heading and validity, and obstacle/stop status. Actions are forward, left, right or stop with bounded duration and sequence number; validate local timeout and stop overrides. No packets means missing data, not weak RSSI. Service UUIDs identify a target but are not authentication.

**Integration:** Exchange synthetic fixtures first, then replay recorded logs, then perform supervised matched trials. Compare controllers with equal observations, obstacle information and tuning budgets; record success, time, distance, wrong-target locks and interventions. Verify physical arrival independently. Add a decoy and nearby-office demo only once sensing and obstacle handling work. RF is an analogy to smell: it does not leave a trail or supply bearing from one RSSI sample.

**Compute and delivery:** DGX Spark at home is available over the tailnet for extra compute; internet exposure is not needed. Both owners record a backup video by 3:30 and submit by 4:00. Brian supplies model provenance and results; BB Open records hardware. References: https://flygym.readthedocs.io/latest/tutorials/advanced_olfaction.html and https://link.springer.com/article/10.1007/s44430-026-00041-5

# Plan: Fly Nose

The robot dog finds a person's phone by "smelling" its Bluetooth signal, using the fruit fly's real smell circuit.

Draft for discussion. Edit freely, or leave comments in a PR.

Tracking: SPM epic [wu_GbW73aHoF0](https://pm.wearescallywag.com/workunits/wu_GbW73aHoF0), sprint [wu_iene7KLwCa](https://pm.wearescallywag.com/workunits/wu_iene7KLwCa), under project [wu_r6PYZvydsD](https://pm.wearescallywag.com/workunits/wu_r6PYZvydsD).

## Status (2:12 PM PT)

- **Results (all simulated, 95% CIs, details in `flybrain/demos/fly-nose/results/RESULTS-CARD.md`):** the fly connectome did not help steering or recognition.
  - Steering, 75 held-out rooms (`038af2c`): fly circuit 18.2%, shuffled 18.7%, random 17.8%, filtered-RSSI baseline 25.3% (fly − baseline −7.1 pts, CI −17.3 to +2.7). First version (`1708b30`) the same.
  - Recognition, pre-registered (`e906698`), run once (`a675fbe`), 900 trials: real wiring 27.0%, shuffled 36.7%, random 16.3%, token-overlap matcher 59.2%. Real wiring is worse than shuffled (−9.7 pts, CI −12.9 to −6.4).
- **Dropped after an outside review** (`docs/reviews/gemini-4-neon-review.md`, fixes `937f273`, `8ce289a`): the +12.9-pt one-shot learning gain (its "no learning" control was broken), the "same path as baseline" count (mostly shared timeouts), and the "wrong phone" label (now "failed, ended nearer decoy"). The selftest's 4.66 vs 2.38 ratio did not carry over to the fair recognition test.
- **Video:** Brett's narrated cut is the master. Ours: table cards in `video/work/`, Unreal clips of the randomly drawn room venue-5014 in `video/out5014/` (`849136b`). Earlier clips built from placeholder paths were removed (`3982ca4`).
- **Phones:** PR #2 Fly Nose app built and installed on the iPhone 16 Pro (advertising, seen on air) and Brett's 17 Pro Max. Signed locally with Brian's team; not pushed to the PR branch.
- **Pending:** a real dog/phone run (the judges want it on a device), the form (Brett submits; draft in `submission/FORM-DRAFT.md`), the repo's visibility (Brian), YouTube upload.

## Status (12:10 PM PT, superseded)

- **Step 1 done** (`f48da07`). `flybrain/demos/fly-nose`: right-side olfactory pack from FlyWire v783, 4,337 neurons (ORN 1134, PN 344, LN 213, KC 2597, APL 1, MBON 48), synapse threshold 5. Build with `cd flybrain && uv run fly-nose-build`.
- **Selftest** (`uv run fly-nose-selftest`, synthetic adverts, 3 seeds, mean): target/decoy discrimination connectome **4.66**, rewired 2.38, random 3.98. KC sparseness 10.7%. Weak spot: concentration invariance 0.26 (loses the target near -90 dBm). Same-manufacturer decoys are hard for every variant, which Brett's per-phone session UUIDs address.
- **Controller verified**: `formal/tla/SurgeCast.tla` (TLC, no errors, 116 states: stops on timeout, bounded casts, rising signal surges, lost signal ends stopped) and `formal/lean/SurgeCast.lean` (same rules proved for every TIMEOUT and CAST_MAX). Code in `fly_nose/controller.py` matches both; tests cover it.
- **Next (Brian lane)**: filtered-RSSI baseline, held-out simulated fields with every trial reported, Z3 overflow proof for the XIAO export ([wu_c-rD0l_GxC](https://pm.wearescallywag.com/workunits/wu_c-rD0l_GxC)).

## The idea

- Each Bluetooth device (or Wi-Fi network) the robot hears is one **odor**. Its signal strength is the **concentration**.
- Signal strength indoors is noisy and patchy, much like an odor plume. Flies solve exactly this problem.
- Signals go through the fly's real wiring from FlyWire:
  smell sensors (ORNs) → first relay station (antennal lobe: PNs, LNs) → learning center (mushroom body: KCs, MBONs) and innate center (lateral horn) → turn and walk commands.
- The mushroom body learns the target in **one shot**: show it Brett's phone once, and every other device is a different smell.
- The dog moves the way a fly tracks a scent: **surge** forward when the smell gets stronger, **cast** side to side when it loses it.
- Demo: one of us takes a phone and goes to stand in a nearby office. The dog sniffs us out. The other phone, held by someone else, is the decoy.
- Get it working in one room first (the trials and numbers come from there), then do the office search as the video showpiece.
- Through walls and doorways the strongest signal can point straight at a wall. A "turn toward strongest" baseline walks into it; the fly's casting may not. That is where we expect the fly circuit to win, and also the main risk.

## How it meets the rules

| Rule | How |
|---|---|
| 1. The brain has to matter | Same model on real fly wiring vs shuffled wiring vs random wiring. Real wiring must beat both. |
| 2. Beat a baseline | Baseline: "turn toward the strongest signal". Scored the same way. |
| 3. Run it on a device | Final setup: circuit runs on the XIAO, wired to the dog. The laptop is only for development and logs. |

Judges score: creative thinking, hardware + software integration, how well the brain drives the device.

**Scoring:** success rate, time to reach the target, path length, how often it locks onto the wrong device.

## Steps (times PT)

| # | When | What | Done when | SPM |
|---|---|---|---|---|
| 1 | 11:10 AM–12:30 PM | Cut the smell circuit out of FlyWire (local `data/`). Build shuffled and random copies. Runs on the laptop. | Circuit + 2 controls load and step in a notebook | [wu_54FcgvTbWF](https://pm.wearescallywag.com/workunits/wu_54FcgvTbWF) |
| 2 | 11:10 AM–12:30 PM | XIAO scans Bluetooth (and Wi-Fi) signal strength, streams to the laptop. Spare XIAO as a fixed beacon. Log noise at 1, 2, 4 m. Second XIAO for left/right antennae if we get one. | Live signal log + noise numbers | [wu_NaMyfmGgby](https://pm.wearescallywag.com/workunits/wu_NaMyfmGgby) |
| 3 | 12:00–1:30 PM | Simulator: a room with a noisy signal, target + decoy. About 50 runs each: fly, shuffled, random, baseline. | Results table | [wu_-uG4l6qc_f](https://pm.wearescallywag.com/workunits/wu_-uG4l6qc_f) |
| 4 | 1:30–3:00 PM | Real robot. Laptop in the loop first, then circuit on the XIAO wired to the dog. Teach the target once. 5+ real trials each for fly and baseline. | Logged real trials | [wu_0ZofLCfFBd](https://pm.wearescallywag.com/workunits/wu_0ZofLCfFBd) |
| 5 | 3:00–4:00 PM | Final table. Backup video by 3:30. Submit by 4:00. | Form submitted | [wu_R0lGQqcnO6](https://pm.wearescallywag.com/workunits/wu_R0lGQqcnO6) |
| 6 | Stretch | Circuit fully on the XIAO in C, latency and memory measured. Or as an OpenCat module on the dog (needs organizer OK to flash). | Numbers measured on device | [wu_Fd1V5CkaoI](https://pm.wearescallywag.com/workunits/wu_Fd1V5CkaoI) |

Two lanes: **A** = steps 1 and 3 (circuit, simulator). **B** = steps 2 and 4 (sensing, robot). Owners: TBD.

## Gear

| Device | Role |
|---|---|
| Petoi Bittle X | The dog. BiBoard V1 (classic ESP32, BLE, Wi-Fi, IMU). Takes text commands (`kwkF`, `kwkL`, `d` …) over USB, BLE or UART. Battery about 1 hour. The kit already runs a 348-neuron fly circuit on it as a firmware module (fly-escape). |
| Seeed XIAO ESP32-S3 | The nose. BLE 5 + Wi-Fi signal strength, fast enough for a few thousand neurons. Wired to the dog over UART. |
| iPhone 16 Pro + iPhone 17 Pro Max | Target (carried by the person the dog hunts) and decoy. Also video for the submission. |
| Second Bittle X | Spare dog (battery is about 1 hour), and an easy fixed beacon for testing: an idle dog advertises BLE on its own (verify). |
| MacBook Pro M1 Max, 64 GB | Simulator, controls, Flydeck, flashing the XIAO. |
| RTX Spark laptop / RTX 4090 AI PC | Probably not needed; the circuit is small. |

## Gotchas

- **iPhones rotate their Bluetooth address** every few minutes and advertise irregularly. Run nRF Connect or LightBlue as a fixed advertiser, screen on. Use a spare XIAO beacon for repeatable trials.
- **iPhone hotspot** (the Wi-Fi smell) only stays visible while its settings screen is open.
- **iPhone beacon must stay in the foreground.** A backgrounded advertiser has its name stripped by iOS.
- **Pick a close office**: door open, clear path, under about 10 m. The dog walks maybe 10–20 cm/s.
- **Signal noise** indoors is about 5–10 dB at one spot. Measure it in the first hour; it decides how hard the task is.
- **Don't flash the dog's firmware** without an organizer's OK. Wiring the XIAO to the dog avoids flashing it.
- **Close the Petoi phone app**: the robot takes one connection at a time.
- **Only track our own devices.** Not other attendees' phones.
- **Test in the simulator first**, and give the dog room before it walks.

## Deadlines (PT)

- 11:10 AM hacking starts
- 3:30 PM backup video recorded
- **4:00 PM submit**: one Google Form per team, YouTube video up to 3 min (unlisted OK, check it plays in a private window)
- 5:00 PM finalist pitches · 6:30 PM winners

## Open questions

- Who owns lane A and lane B?
- Can we get a second XIAO for left/right antennae?
- Bluetooth only, or Bluetooth + Wi-Fi as a two-smell blend?
- Final device setup: XIAO wired to the dog, or the circuit as a module on the dog's own board?
