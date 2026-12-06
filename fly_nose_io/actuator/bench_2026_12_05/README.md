# Bittle X USB serial bench, December 5, 2026

The USB-connected robot identified itself as **Bittle X**, firmware string **B10_260527**. A person at the bench reported seeing the supported head turn and return, and the robot enter rest. The head-pan capture separately records joint 0 changing by 10° and returning. Those angles are firmware-reported values. Neither the physical angle nor the floor displacement was independently measured.

## Bench record

Each timestamp below is the host recorder's elapsed milliseconds within **one file**. Separate recordings have separate clocks. RX times indicate when the host recorded serial data; they do not measure motor onset or final physical movement.

| Attempt | Recorded result |
|---|---|
| Initial and repeated identity query | The first query at 3,018 ms received the model and firmware at 3,069 ms. A later read-only recording saw `Ready!` at 10,950 ms, sent its query at 20,009 ms, and received model, firmware and echo at 20,060 ms. An earlier separate query at 3,046 ms yielded no confirmed post-query identity. [Initial](identity/identity.jsonl) · [Ready/query excerpt](repeat/ready-identity-excerpt.jsonl) · [Inconclusive query excerpt](repeat/early-query-excerpt.jsonl) |
| Supported head movement | `j` returned all 16 joint values. Joint 0 read −28°, −18°, −28° at 11,229, 12,537 and 13,848 ms. The other 15 readbacks stayed the same. Human observation supplies the evidence that the head moved. [Initial joint snapshot](identity/joints-after-startup.json) · [Head-pan exchange](identity/head-pan-5bc9_gbg.jsonl) |
| Supported rest | A second sequence confirmed the changed joint state, then sent the rest command at 12,284.48 ms. The host recorded the `rest` reply at 12,292.96 ms and the trailing `d` at 13,020.19 ms. The bench observer reported rest. [Rest exchange](identity/supported-rest-aagxgcqz.jsonl) |
| Host driver detach | In the rest run, the recorder reported the host endpoint absent following unbind at 16,718 ms and a bind at 18,745 ms. In the gait run, the host sent the 500 ms forward-gait request at 19,058 ms, received `wkF` at 19,067 ms, and recorded unbind/endpoint absence at 19,228 ms, 170 ms after transmission. The bind at 21,259 ms was followed by `Undefined token!`, fragmentary bytes, and a subsequent acknowledged rest. The robot’s motion during host detachment is unknown. [Rest detach](link/rest.jsonl) · [Gait detach and recovery](link/gait.jsonl) |
| Two 1,000 ms gait requests | For the first run, the host sent the walk request at 14,868 ms, received an explicit 1,000 ms timed-mode reply at 15,133 ms, and logged `up` at 16,151 ms; an explicit rest request had already been sent at 15,875 ms. In the floor-labeled run, these three timestamps were 14,673, 14,842 and 15,854 ms; a further explicit `kup` followed at 16,036 ms. These records establish command handling and firmware output. They supply no independent ground-truth travel or stopping measurement. [Walk](link/walk-ewik6ej0.jsonl) · [Floor-labeled walk](link/floor-walk-jg27pc5z.jsonl) |
| Interrupted attempt | The only recorded TX was an identity query. RX included IMU data, `Behavior interrupted` and `up`. This run has no confirmed handshake, gait trial or recovery outcome. [Interrupted-before-test capture](link/interrupted-before-test.jsonl) |

No capture here runs BLE enrollment or Brian’s circuit in the robot control loop. The USB evidence leaves obstacle response, stopping time, link-loss stopping, robot-side watchdog enforcement, gait distance and physical navigation unverified. Preserve the distinction between loss of a Linux host endpoint and loss of robot power or radio.

## Provenance and offline audit

[Manifest](manifest.json) records source group, source filename, original SHA-256 and archived SHA-256. Nine bench files are byte-for-byte copies. The two additional read-only query files preserve only allowlisted serial lines in timestamped excerpts. The original file hashes and row counts cover what was omitted. The archived records were screened in decoded form; unrelated boot chatter, host-specific interface paths and terminal setup scripts are excluded. In the link recorder's `data` format, RX values are hex and TX is command text recorded before newline termination. Other files use explicit hex TX/RX bytes. [Checker](audit.py)

From the repository root, run `python3 fly_nose_io/actuator/bench_2026_12_05/audit.py`. It only reads archive files, checks all 11 hashes and verifies serial ordering, signed joint tables, paired command/reply events, detach intervals, ambiguity and interrupted-attempt evidence.
