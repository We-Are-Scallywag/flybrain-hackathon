# Hill-climb seed pools (committed before any hill-climb run, Dec 5 2026, 2:17 PM PT)

Brian's order 2:15 PM PT: hunt for a real wiring advantage under fixed guardrails.

`fly_nose.model.FlyNose(load_variant(variant, seed), seed)` uses one `seed` for the control
wiring (`make_control`), and calibration uses `default_rng(10_000 + seed)`. Trial streams
(adverts, noise, rooms) use their own seeds. Both pools below avoid every seed used so far.

Already used (do not use): selftest 0-2; search sim 100+ and 5000+ (fields), network seeds 0-2;
recognition trials 20000-20299 (network seeds 0-2); video draw rng 20261205;
calibration 10000-10002.

| pool | network/control seeds | trial seeds | calibration (10000+seed) |
|---|---|---|---|
| DEV (explore and tune freely) | 61000-61099 | 610000-619999 | 71000-71099 |
| CONFIRM (untouched until a PREREG is committed) | 63000-63099 | 630000-639999 | 73000-73099 |

Rules:
- Nothing runs on CONFIRM until a PREREG (task, metric, seeds, variants, pass rule) is committed.
  Each candidate gets ONE CONFIRM run.
- A claim needs real wiring to beat BOTH shuffled ("rewired") and random, with a paired 95% CI
  clear of zero, on CONFIRM. A second agent recomputes from the raw trial file, then
  completion-refuter.
- Real, shuffled and random always share the same code, calibration routine and inputs. Model bug
  fixes apply to all variants and are listed.
- Every DEV hypothesis, win or lose, goes in docs/research/hill-climb-log.md.
