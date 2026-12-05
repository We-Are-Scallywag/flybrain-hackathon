# Independent audit: held-out odor-stop confirmation (CONFIRM_PREREG.md e798810)

Scope: the 1,968 archived trajectories in `../confirm` (raw manifest SHA-256 `76414d9d…f3dd2bd`, checked). Nothing was rerun. `audit_confirm.py` imports no project code. It reads only the raw JSONL, `worlds.json` and `SHA256SUMS`. Command: `python -I audit_confirm.py ../confirm audit_report.json`. Its output is in `audit_report.json`.

## Verdict

**The registered numerical criterion holds and reproduces exactly. The headline claim is narrower than "embodied" suggests.**

## What reproduces

- All 26 file hashes match the manifest. Counts are 1,920 nominal and 48 negative trajectories.
- Map pose was rebuilt from native `final_qpos`, the settled registration and the map start. It matches the stored pose to <1e-9 m in every record. The cutoff pose matches too.
- Cause was rebuilt from the actual command stream: sequential `seq`, exactly one stop command, issued at cutoff and only after a logged `request: stop` event. Outcome was then rebuilt from the post-standing pose and `worlds.json` centres. It agrees with the stored label in 1,920/1,920 records.
- Successes: real 468/480, class means 480/480, random 37/480, rewired 25/480. No off-station stops and no obstacle aborts. Zero solid contacts.
- Registered crossed bootstrap (`default_rng(639339)`, nets then episodes, placements averaged): real−rewired +92.29 pp [83.54, 98.75], real−random +89.79 pp [82.50, 95.83], real−class-mean −2.50 pp [−7.50, 0.00]. These are identical to `summary.json`. An episode-only bootstrap gives the same picture.
- Pairing: each (episode, station, placement) received the same drive digest in every arm, and that digest equals the hidden slot's `query_sha256_by_slot`. Every event's torso was within 2.5 cm of the station it sniffed.
- Silent and health controls: in all 4 arms × 6 seeds, no-emission walked through both stations (38 forward leases, no recognizer call) and timed out. Offline produced 0 forward leases and a `health_loss` cutoff.

## Leak search (none found)

- No exact score ties in any of 3,287 sniffs, so the tie order never decided a choice. Tie permutations are drawn independently of truth (`episode()`).
- The recognizer sees only the drive vector, a truth-independent tie order and the enrolled target slot. The enrolled slot is the task cue ("find this odor"). Every logged `request` equals `selected_slot == target_slot`, and `selected_slot` is the argmax of the logged scores.
- Source coordinates and station index affect only which anonymous vector the environment emits.

## Limits the result must carry

1. **Physics adds no information.** The embodied outcome equals the static classification outcome in 1,920/1,920 trials (stop iff the target-station sniff picks the target and an earlier decoy sniff does not). Gait and stop geometry are deterministic. The minimum correct-stop margin to the 5 cm radius is 1.66 cm in every arm, so the 5 cm criterion never binds. "1,920 independent MuJoCo trajectories" is accurate as compute. It adds no sample variance and is not evidence of navigation.
2. **Restricted choice, not spatial navigation.** The body walks an open-loop forward gait down one lane past two fixed checkpoints. The only decision is stop or continue at each checkpoint. There is no steering, search, plume or heading choice.
3. **Honest sample units.** Real-circuit decisions are identical across all six network/calibration seeds (78/80 in each). All 12 failures are one episode, 639319, missed in both placements under every seed. Real versus class means is effectively 39/40 vs 40/40 episodes. The class-means files are byte-identical across seeds (one distinct file). The six seeds add variation only to the controls.
4. **Controls are at chance.** A 12-way argmax gives about 8% success by chance ((1/12 + 11/144)/2). Rewired (5.2%) and random (7.7%) sit at that floor. The advantage over them shows those wirings destroy odor identity. It does not show the real circuit adds anything beyond receptor-class pooling, which matched or beat it.
5. **Benchmark dependency.** The 55 chemicals, the gallery/test construction and the recognizer are those of the earlier held-out neural-recognition benchmark. Given point 1, this result restates that benchmark's one-shot 12-way accuracy through a deterministic actuator. It is not independent corroboration.

## Defensible wording for adoption (film or otherwise)

"In a simulated single-lane assay, a reconstructed fly olfactory circuit stopped the model dog at the enrolled odor's station in 468/480 trials. Rewired and random circuits stopped there 25/480 and 37/480 times. Plain receptor-class averaging stopped correctly in 480/480 trials. The movement is scripted. The decision reduces to the same one-shot odor match as the earlier neural benchmark."

Do not claim navigation, tracking, superiority to pooling, statistical independence of the 1,920 physics runs, or physical-robot behaviour.
