# Probe motion supervisor

`supervisor.h` accepts one authorized physical primitive at a time. Its output is a finite motion **intent**. A caller can use it for native integration tests without a serial port, a robot model or an estimate of how far each leg step travels.

| Permitted operation | Required starting measurements | Active intent and terminal condition |
|---|---|---|
| `face(direction)` | Known optical position and yaw, independently qualified compass yaw, all-clear guard | Turn toward a cardinal heading relative to the original trial frame. Rest when both heading readings are within 10°. Halt if the pivot moves over 3.5 cm or cumulative observed turn travel exceeds 200°. |
| `probe_out(direction)` | Within 3.5 cm of original center and aligned with the chosen axis | Move forward toward the fixed 35 cm mark. Rest inside its 3.5 cm tolerance. |
| `probe_return(direction)` | Within 3.5 cm of that mark and aligned with its outward axis | Reverse toward the original center. Rest inside its 3.5 cm tolerance. |

Heading zero points along the original forward axis. Left is positive. Supply calibrated x/y **in metres** and both yaw readings **in radians** in this frame, using the same tracked point throughout. Left/right probes require a separate authorized turn to their axis first. Restore and verify the common antenna orientation for each sensing dwell. `face` can turn in place at a sensing mark. A final heading choice produces a turn only; it does not authorize a walk or imply arrival. [Physical procedure](../actuation.md)

## Calling contract

1. The local supervisor owns clock, pose validity, safety state and each permit. The policy supplies only its cardinal choice. An abstention issues no permit. An operator or supervisory gate issues a nonzero increasing sequence, operation, direction, issuance time and authorization. Each `start(now_ms, permit, feedback)` consumes its sequence, even on denial. Conflicting requests halt the active operation. A new sequence represents a new authorization.
2. Supply separately timestamped calibrated optical pose, compass yaw and combined guard. Default-constructed feedback is unknown. Guard may be clear only with current independent clearance, valid power/posture, live required signal and command link, and operator stop released. The producer must combine individual guard facts at their **oldest** acquisition time. All stamps refer to the receiver’s monotonic millisecond clock. A delayed transport must preserve acquisition ages.
3. Call `tick(now_ms, feedback)` with updated inputs. A movement intent is valid on the half-open interval from the call until `valid_until_ms`. This **absolute deadline** cannot be extended by repeatedly reading the same samples. Any local executor would have to check it before every physical output and stop independently on expiry, even if the host goes silent. A fresh sample arriving after uncovered time causes a latched halt. Unknown, stale, future, inconsistent, nonfinite or regressing inputs also halt live motion. `cancel()` returns immediate rest. Recovery requires a fresh permit.
4. Once either terminal state is reached, later feedback returns rest. `reached` means the measurements entered the tolerance on this tick. Check physical settling, measured heading and final antenna position before collecting a dwell. Keep the same supervisor instance within a session. Isolation of old commands across receiver reboot, authenticated authorization, absolute trial origin, total trial budget, tether winding across multiple operations and externally measured stop distance belong to the integrating supervisor.

The 100 ms feed/intent bound, five-second operation ceiling, 200° turn-travel ceiling and geometric tolerances are engineering choices for this software exercise. They require calibration. A slow real gait may time out before reaching a mark. This supervisor has no means to measure yaw, track position, detect obstacles or enforce a motor cutoff. The installed forward-only Fly Nose hook needs new, separately approved receive-side gait integration plus the physical checks linked above.

## Native check

From this directory:

```sh
b=$(mktemp -d)
c++ -std=c++11 -Wall -Wextra -Werror -pedantic -fsanitize=undefined verify.cpp -o "$b/verify"
"$b/verify"
```

I ran this command on the host. All 1,152 cases passed for the product of four directions, three operations, two validity flags, three clearance states and eight independent freshness masks. Boundary checks also passed for start and goal geometry, replayed and conflicting permits, cancellation, exact lease expiry, stale or disagreeing yaw, wraparound, excessive turn travel and a stalled pose through all 5,000 ms of the attempt. All positions and headings in the executable are labeled synthetic test inputs. They are neither radio-derived poses nor measurements of robot travel.
