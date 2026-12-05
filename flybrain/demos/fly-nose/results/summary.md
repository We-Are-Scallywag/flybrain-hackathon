# fly-nose results

**Corrections (2026-12-05, after an outside review; numbers unchanged).** The column "failed, ended nearer decoy" (was "wrong-target") counts failed runs that ended at the decoy or spent their last 30 s closer to the decoy than to the target; it does not mean the dog locked onto the decoy, and policies given the target id get it too. nose_nolearn is a no-signal control (its learned odor is unrelated, so its signal is nearly flat and it hits walls 39 times a run), not a fair measure of one-shot learning. Only 11 of 225 connectome runs share the filtered baseline's exact path; 157 more just both time out.

Held-out: 1350 trials on 75 fields (new seeds, plus the unseen two_walls layout); tuning: 1944 trials on 18 train fields. Run took 859s. Every trial is in trials.csv (split column). 180 s limit; success = within 0.5 m.
**What is being compared.** Primary rows (nose_connectome/rewired/random/nolearn, rssi_filtered) get exactly Interface v1: the target's median RSSI per window, identity given by the session id. Target selection is therefore already solved for them, and any nose-vs-rssi_filtered difference is steering-signal quality under noise and missing windows, not identity. The *_blind rows and rssi_naive get no identity (all devices heard) and are the only place identity is tested.

Failures count as 180 s in 'median time (all)'. Wilson CIs treat trials as independent; trials of the same field are not (see the paired table, which resamples fields).

## Held-out, per policy (nose rows pool 3 net seeds)

| group | trials | success (95% CI) | median time s (all) | median time s (successes) | median distance m | failed, ended nearer decoy | collisions/trial |
|---|---|---|---|---|---|---|---|
| nose_connectome | 225 | 19.1% (14.5-24.8) | 180.0 | 117.0 | 19.59 | 44.4% | 8.2 |
| nose_rewired | 225 | 20.4% (15.7-26.2) | 180.0 | 117.5 | 19.35 | 36.9% | 7.8 |
| nose_random | 225 | 13.8% (9.9-18.9) | 180.0 | 71.5 | 19.00 | 44.0% | 10.8 |
| nose_nolearn | 225 | 8.0% (5.1-12.3) | 180.0 | 109.8 | 15.16 | 48.9% | 39.3 |
| rssi_filtered | 75 | 25.3% (16.9-36.2) | 180.0 | 92.0 | 19.88 | 37.3% | 8.7 |
| rssi_naive | 75 | 10.7% (5.5-19.7) | 180.0 | 115.8 | 21.05 | 69.3% | 7.6 |
| nose_connectome_blind | 150 | 20.0% (14.4-27.1) | 180.0 | 101.5 | 20.08 | 42.7% | 8.7 |
| nose_rewired_blind | 150 | 23.3% (17.3-30.7) | 180.0 | 99.5 | 19.99 | 34.0% | 9.0 |

## Held-out, per policy and seed

| group | trials | success (95% CI) | median time s (all) | median time s (successes) | median distance m | failed, ended nearer decoy | collisions/trial |
|---|---|---|---|---|---|---|---|
| nose_connectome s0 | 75 | 18.7% (11.5-28.9) | 180.0 | 104.8 | 20.24 | 46.7% | 8.3 |
| nose_connectome s1 | 75 | 17.3% (10.4-27.4) | 180.0 | 118.5 | 18.88 | 45.3% | 7.9 |
| nose_connectome s2 | 75 | 21.3% (13.6-31.9) | 180.0 | 127.0 | 20.02 | 41.3% | 8.2 |
| nose_rewired s0 | 75 | 22.7% (14.7-33.3) | 180.0 | 123.5 | 18.73 | 38.7% | 7.4 |
| nose_rewired s1 | 75 | 17.3% (10.4-27.4) | 180.0 | 122.0 | 19.00 | 40.0% | 7.9 |
| nose_rewired s2 | 75 | 21.3% (13.6-31.9) | 180.0 | 107.0 | 20.41 | 32.0% | 8.1 |
| nose_random s0 | 75 | 14.7% (8.4-24.4) | 180.0 | 64.5 | 20.29 | 48.0% | 8.1 |
| nose_random s1 | 75 | 16.0% (9.4-25.9) | 180.0 | 84.0 | 18.12 | 40.0% | 16.1 |
| nose_random s2 | 75 | 10.7% (5.5-19.7) | 180.0 | 116.8 | 18.40 | 44.0% | 8.1 |
| nose_nolearn s0 | 75 | 6.7% (2.9-14.7) | 180.0 | 127.0 | 13.73 | 52.0% | 47.2 |
| nose_nolearn s1 | 75 | 9.3% (4.6-18.0) | 180.0 | 95.0 | 15.74 | 50.7% | 32.7 |
| nose_nolearn s2 | 75 | 8.0% (3.7-16.4) | 180.0 | 86.0 | 16.29 | 44.0% | 38.1 |
| rssi_filtered s0 | 75 | 25.3% (16.9-36.2) | 180.0 | 92.0 | 19.88 | 37.3% | 8.7 |
| rssi_naive s0 | 75 | 10.7% (5.5-19.7) | 180.0 | 115.8 | 21.05 | 69.3% | 7.6 |
| nose_connectome_blind s0 | 75 | 20.0% (12.5-30.4) | 180.0 | 97.0 | 20.09 | 40.0% | 9.1 |
| nose_connectome_blind s1 | 75 | 20.0% (12.5-30.4) | 180.0 | 107.0 | 20.06 | 45.3% | 8.4 |
| nose_rewired_blind s0 | 75 | 25.3% (16.9-36.2) | 180.0 | 97.0 | 19.88 | 33.3% | 8.8 |
| nose_rewired_blind s1 | 75 | 21.3% (13.6-31.9) | 180.0 | 108.2 | 20.35 | 34.7% | 9.2 |

## Venue (RoomPlan scan of the hackathon room), held-out only, own rows

| group | trials | success (95% CI) | median time s (all) | median time s (successes) | median distance m | failed, ended nearer decoy | collisions/trial |
|---|---|---|---|---|---|---|---|
| nose_connectome | 45 | 2.2% (0.4-11.6) | 180.0 | 78.0 | 19.65 | 31.1% | 10.0 |
| nose_rewired | 45 | 15.6% (7.7-28.8) | 180.0 | 136.0 | 18.49 | 26.7% | 11.0 |
| nose_random | 45 | 11.1% (4.8-23.5) | 180.0 | 112.0 | 18.59 | 35.6% | 11.7 |
| nose_nolearn | 45 | 6.7% (2.3-17.9) | 180.0 | 138.0 | 16.76 | 40.0% | 35.4 |
| rssi_filtered | 15 | 6.7% (1.2-29.8) | 180.0 | 137.5 | 20.67 | 40.0% | 11.6 |
| rssi_naive | 15 | 6.7% (1.2-29.8) | 180.0 | 166.0 | 20.71 | 60.0% | 10.3 |
| nose_connectome_blind | 30 | 3.3% (0.6-16.7) | 180.0 | 136.5 | 20.14 | 40.0% | 11.1 |
| nose_rewired_blind | 30 | 20.0% (9.5-37.3) | 180.0 | 164.5 | 20.11 | 16.7% | 10.1 |

## Held-out, per layout

| group | trials | success (95% CI) | median time s (all) | median time s (successes) | median distance m | failed, ended nearer decoy | collisions/trial |
|---|---|---|---|---|---|---|---|
| open / nose_connectome | 45 | 62.2% (47.6-74.9) | 132.5 | 82.0 | 15.58 | 24.4% | 5.1 |
| partial / nose_connectome | 45 | 24.4% (14.2-38.7) | 180.0 | 163.5 | 19.81 | 48.9% | 8.1 |
| office / nose_connectome | 45 | 6.7% (2.3-17.9) | 180.0 | 169.5 | 21.17 | 60.0% | 4.8 |
| two_walls / nose_connectome | 45 | 0.0% (0.0-7.9) | 180.0 | nan | 19.27 | 57.8% | 12.8 |
| venue / nose_connectome | 45 | 2.2% (0.4-11.6) | 180.0 | 78.0 | 19.65 | 31.1% | 10.0 |
| open / nose_rewired | 45 | 51.1% (37.0-65.0) | 165.5 | 84.0 | 18.98 | 13.3% | 3.1 |
| partial / nose_rewired | 45 | 28.9% (17.7-43.4) | 180.0 | 144.0 | 19.12 | 37.8% | 7.1 |
| office / nose_rewired | 45 | 4.4% (1.2-14.8) | 180.0 | 160.8 | 20.11 | 46.7% | 6.5 |
| two_walls / nose_rewired | 45 | 2.2% (0.4-11.6) | 180.0 | 163.0 | 19.01 | 60.0% | 11.4 |
| venue / nose_rewired | 45 | 15.6% (7.7-28.8) | 180.0 | 136.0 | 18.49 | 26.7% | 11.0 |
| open / nose_random | 45 | 40.0% (27.0-54.5) | 180.0 | 56.8 | 19.83 | 26.7% | 3.0 |
| partial / nose_random | 45 | 17.8% (9.3-31.3) | 180.0 | 123.0 | 19.18 | 33.3% | 9.0 |
| office / nose_random | 45 | 0.0% (0.0-7.9) | 180.0 | nan | 19.97 | 60.0% | 8.3 |
| two_walls / nose_random | 45 | 0.0% (0.0-7.9) | 180.0 | nan | 18.28 | 64.4% | 21.9 |
| venue / nose_random | 45 | 11.1% (4.8-23.5) | 180.0 | 112.0 | 18.59 | 35.6% | 11.7 |
| open / nose_nolearn | 45 | 20.0% (10.9-33.8) | 180.0 | 65.5 | 10.50 | 48.9% | 51.4 |
| partial / nose_nolearn | 45 | 13.3% (6.3-26.2) | 180.0 | 116.5 | 13.53 | 44.4% | 39.9 |
| office / nose_nolearn | 45 | 0.0% (0.0-7.9) | 180.0 | nan | 17.55 | 51.1% | 32.1 |
| two_walls / nose_nolearn | 45 | 0.0% (0.0-7.9) | 180.0 | nan | 16.41 | 60.0% | 37.8 |
| venue / nose_nolearn | 45 | 6.7% (2.3-17.9) | 180.0 | 138.0 | 16.76 | 40.0% | 35.4 |
| open / rssi_filtered | 15 | 80.0% (54.8-93.0) | 99.5 | 88.5 | 12.57 | 6.7% | 2.9 |
| partial / rssi_filtered | 15 | 40.0% (19.8-64.3) | 180.0 | 86.0 | 18.86 | 26.7% | 8.3 |
| office / rssi_filtered | 15 | 0.0% (-0.0-20.4) | 180.0 | nan | 20.92 | 53.3% | 8.9 |
| two_walls / rssi_filtered | 15 | 0.0% (-0.0-20.4) | 180.0 | nan | 20.01 | 60.0% | 11.7 |
| open / rssi_naive | 15 | 40.0% (19.8-64.3) | 180.0 | 91.5 | 20.24 | 46.7% | 4.1 |
| venue / rssi_filtered | 15 | 6.7% (1.2-29.8) | 180.0 | 137.5 | 20.67 | 40.0% | 11.6 |
| partial / rssi_naive | 15 | 6.7% (1.2-29.8) | 180.0 | 131.0 | 22.09 | 80.0% | 5.3 |
| office / rssi_naive | 15 | 0.0% (-0.0-20.4) | 180.0 | nan | 21.75 | 73.3% | 6.8 |
| two_walls / rssi_naive | 15 | 0.0% (-0.0-20.4) | 180.0 | nan | 20.44 | 86.7% | 11.4 |
| venue / rssi_naive | 15 | 6.7% (1.2-29.8) | 180.0 | 166.0 | 20.71 | 60.0% | 10.3 |
| open / nose_connectome_blind | 30 | 63.3% (45.5-78.1) | 112.8 | 80.0 | 14.63 | 20.0% | 4.6 |
| partial / nose_connectome_blind | 30 | 23.3% (11.8-40.9) | 180.0 | 145.5 | 19.82 | 40.0% | 8.9 |
| office / nose_connectome_blind | 30 | 10.0% (3.5-25.6) | 180.0 | 131.5 | 21.38 | 46.7% | 6.5 |
| two_walls / nose_connectome_blind | 30 | 0.0% (-0.0-11.4) | 180.0 | nan | 19.92 | 66.7% | 12.5 |
| venue / nose_connectome_blind | 30 | 3.3% (0.6-16.7) | 180.0 | 136.5 | 20.14 | 40.0% | 11.1 |
| open / nose_rewired_blind | 30 | 66.7% (48.8-80.8) | 108.2 | 81.2 | 13.92 | 20.0% | 3.3 |
| partial / nose_rewired_blind | 30 | 26.7% (14.2-44.4) | 180.0 | 133.8 | 19.55 | 30.0% | 9.4 |
| office / nose_rewired_blind | 30 | 0.0% (-0.0-11.4) | 180.0 | nan | 20.68 | 53.3% | 9.3 |
| two_walls / nose_rewired_blind | 30 | 3.3% (0.6-16.7) | 180.0 | 167.5 | 20.43 | 50.0% | 13.0 |
| venue / nose_rewired_blind | 30 | 20.0% (9.5-37.3) | 180.0 | 164.5 | 20.11 | 16.7% | 10.1 |

## Paired difference in success rate (per-field, cluster bootstrap 95% CI over fields)

| comparison | fields | diff | 95% CI |
|---|---|---|---|
| nose_connectome - nose_rewired | 75 | -1.3 pp | -8.5 to +6.2 |
| nose_connectome - nose_random | 75 | +5.3 pp | -0.4 to +12.0 |
| nose_connectome - nose_nolearn | 75 | +11.1 pp | +4.0 to +19.1 |
| nose_connectome - rssi_filtered | 75 | -6.2 pp | -13.3 to +0.4 |
| nose_connectome - rssi_naive | 75 | +8.4 pp | +0.4 to +16.4 |
| rssi_filtered - rssi_naive | 75 | +14.7 pp | +6.6 to +24.0 |
| nose_rewired - nose_random | 75 | +6.7 pp | +0.4 to +12.9 |
| nose_connectome_blind - nose_rewired_blind | 75 | -3.3 pp | -10.7 to +3.3 |
| nose_connectome_blind - rssi_naive | 75 | +9.3 pp | +0.7 to +17.3 |
| nose_connectome - nose_connectome_blind | 75 | -0.9 pp | -6.9 to +5.3 |

Same comparisons on the venue fields only:

| comparison | fields | diff | 95% CI |
|---|---|---|---|
| nose_connectome - nose_rewired | 15 | -13.3 pp | -26.7 to -2.2 |
| nose_connectome - nose_random | 15 | -8.9 pp | -17.8 to +0.0 |
| nose_connectome - rssi_filtered | 15 | -4.4 pp | -20.0 to +6.7 |
| rssi_filtered - rssi_naive | 15 | +0.0 pp | -20.0 to +20.0 |

## Train split (tuning grid, selected settings only)

| group | trials | success (95% CI) | median time s (all) | median time s (successes) | median distance m | failed, ended nearer decoy | collisions/trial |
|---|---|---|---|---|---|---|---|
| nose_connectome | 54 | 40.7% (28.7-54.0) | 180.0 | 126.2 | 20.08 | 29.6% | 5.7 |
| nose_rewired | 54 | 33.3% (22.2-46.6) | 180.0 | 122.2 | 18.44 | 38.9% | 7.5 |
| nose_random | 54 | 29.6% (19.1-42.8) | 180.0 | 110.5 | 17.74 | 50.0% | 11.7 |
| nose_nolearn | 54 | 14.8% (7.7-26.6) | 180.0 | 96.0 | 13.24 | 44.4% | 44.8 |
| rssi_filtered | 18 | 44.4% (24.6-66.3) | 180.0 | 138.0 | 19.58 | 33.3% | 7.9 |
| rssi_naive | 18 | 33.3% (16.3-56.3) | 180.0 | 153.2 | 20.59 | 61.1% | 7.2 |
| nose_connectome_blind | 36 | 44.4% (29.5-60.4) | 180.0 | 112.5 | 20.60 | 30.6% | 5.4 |
| nose_rewired_blind | 36 | 38.9% (24.8-55.1) | 180.0 | 132.8 | 18.96 | 25.0% | 7.8 |
