# fly-nose results

**Corrections (2026-12-05, after an outside review; numbers unchanged).** The column "failed, ended nearer decoy" (was "wrong-target") counts failed runs that ended at the decoy or spent their last 30 s closer to the decoy than to the target; it does not mean the dog locked onto the decoy, and policies given the target id get it too. nose_nolearn is a no-signal control (its learned odor is unrelated, so its signal is nearly flat and it hits walls 54 times a run), not a fair measure of one-shot learning. Only 2 of 225 connectome runs share the filtered baseline's exact path; 147 more just both time out.

**Nose signal: pop code** (see policies.py). Baselines are rerun unchanged.

Held-out: 1050 trials on 75 fields (new seeds, plus the unseen two_walls layout); tuning: 1512 trials on 18 train fields. Run took 465s. Every trial is in trials.csv (split column). 180 s limit; success = within 0.5 m.
**What is being compared.** Primary rows (nose_connectome/rewired/random/nolearn, rssi_filtered) get exactly Interface v1: the target's median RSSI per window, identity given by the session id. Target selection is therefore already solved for them, and any nose-vs-rssi_filtered difference is steering-signal quality under noise and missing windows, not identity. The *_blind rows and rssi_naive get no identity (all devices heard) and are the only place identity is tested.

Failures count as 180 s in 'median time (all)'. Wilson CIs treat trials as independent; trials of the same field are not (see the paired table, which resamples fields).

## Held-out, per policy (nose rows pool 3 net seeds)

| group | trials | success (95% CI) | median time s (all) | median time s (successes) | median distance m | failed, ended nearer decoy | collisions/trial |
|---|---|---|---|---|---|---|---|
| nose_connectome | 225 | 18.2% (13.7-23.8) | 180.0 | 109.5 | 17.64 | 41.8% | 15.0 |
| nose_rewired | 225 | 18.7% (14.1-24.3) | 180.0 | 110.2 | 18.63 | 42.7% | 13.7 |
| nose_random | 225 | 17.8% (13.3-23.3) | 180.0 | 111.5 | 19.09 | 38.7% | 12.3 |
| nose_nolearn | 225 | 5.3% (3.1-9.1) | 180.0 | 55.2 | 10.78 | 56.9% | 53.6 |
| rssi_filtered | 75 | 25.3% (16.9-36.2) | 180.0 | 92.0 | 19.88 | 37.3% | 8.7 |
| rssi_naive | 75 | 10.7% (5.5-19.7) | 180.0 | 115.8 | 21.05 | 69.3% | 7.6 |

## Held-out, per policy and seed

| group | trials | success (95% CI) | median time s (all) | median time s (successes) | median distance m | failed, ended nearer decoy | collisions/trial |
|---|---|---|---|---|---|---|---|
| nose_connectome s0 | 75 | 17.3% (10.4-27.4) | 180.0 | 109.5 | 15.25 | 40.0% | 18.4 |
| nose_connectome s1 | 75 | 20.0% (12.5-30.4) | 180.0 | 100.0 | 18.44 | 40.0% | 12.8 |
| nose_connectome s2 | 75 | 17.3% (10.4-27.4) | 180.0 | 120.5 | 18.39 | 45.3% | 13.7 |
| nose_rewired s0 | 75 | 28.0% (19.1-39.0) | 180.0 | 118.5 | 19.68 | 32.0% | 9.6 |
| nose_rewired s1 | 75 | 13.3% (7.4-22.8) | 180.0 | 89.0 | 17.28 | 48.0% | 18.5 |
| nose_rewired s2 | 75 | 14.7% (8.4-24.4) | 180.0 | 109.5 | 19.03 | 48.0% | 13.0 |
| nose_random s0 | 75 | 17.3% (10.4-27.4) | 180.0 | 117.5 | 17.67 | 38.7% | 17.7 |
| nose_random s1 | 75 | 16.0% (9.4-25.9) | 180.0 | 84.2 | 19.82 | 41.3% | 9.4 |
| nose_random s2 | 75 | 20.0% (12.5-30.4) | 180.0 | 113.5 | 19.76 | 36.0% | 9.9 |
| nose_nolearn s0 | 75 | 2.7% (0.7-9.2) | 180.0 | 29.5 | 8.74 | 62.7% | 64.2 |
| nose_nolearn s1 | 75 | 5.3% (2.1-12.9) | 180.0 | 81.5 | 9.71 | 50.7% | 63.1 |
| nose_nolearn s2 | 75 | 8.0% (3.7-16.4) | 180.0 | 90.0 | 14.82 | 57.3% | 33.6 |
| rssi_filtered s0 | 75 | 25.3% (16.9-36.2) | 180.0 | 92.0 | 19.88 | 37.3% | 8.7 |
| rssi_naive s0 | 75 | 10.7% (5.5-19.7) | 180.0 | 115.8 | 21.05 | 69.3% | 7.6 |

## Venue (RoomPlan scan of the hackathon room), held-out only, own rows

| group | trials | success (95% CI) | median time s (all) | median time s (successes) | median distance m | failed, ended nearer decoy | collisions/trial |
|---|---|---|---|---|---|---|---|
| nose_connectome | 45 | 13.3% (6.3-26.2) | 180.0 | 128.5 | 18.83 | 33.3% | 13.8 |
| nose_rewired | 45 | 15.6% (7.7-28.8) | 180.0 | 147.5 | 18.47 | 35.6% | 15.8 |
| nose_random | 45 | 8.9% (3.5-20.7) | 180.0 | 115.0 | 19.25 | 26.7% | 13.5 |
| nose_nolearn | 45 | 4.4% (1.2-14.8) | 180.0 | 146.8 | 13.86 | 53.3% | 45.6 |
| rssi_filtered | 15 | 6.7% (1.2-29.8) | 180.0 | 137.5 | 20.67 | 40.0% | 11.6 |
| rssi_naive | 15 | 6.7% (1.2-29.8) | 180.0 | 166.0 | 20.71 | 60.0% | 10.3 |

## Held-out, per layout

| group | trials | success (95% CI) | median time s (all) | median time s (successes) | median distance m | failed, ended nearer decoy | collisions/trial |
|---|---|---|---|---|---|---|---|
| open / nose_connectome | 45 | 40.0% (27.0-54.5) | 180.0 | 100.2 | 16.31 | 26.7% | 13.6 |
| partial / nose_connectome | 45 | 31.1% (19.5-45.7) | 180.0 | 97.8 | 15.06 | 31.1% | 14.8 |
| office / nose_connectome | 45 | 4.4% (1.2-14.8) | 180.0 | 70.2 | 19.40 | 60.0% | 12.8 |
| two_walls / nose_connectome | 45 | 2.2% (0.4-11.6) | 180.0 | 151.5 | 17.18 | 57.8% | 19.9 |
| venue / nose_connectome | 45 | 13.3% (6.3-26.2) | 180.0 | 128.5 | 18.83 | 33.3% | 13.8 |
| open / nose_rewired | 45 | 48.9% (35.0-63.0) | 180.0 | 95.5 | 16.93 | 20.0% | 6.1 |
| partial / nose_rewired | 45 | 17.8% (9.3-31.3) | 180.0 | 101.5 | 19.18 | 37.8% | 12.1 |
| office / nose_rewired | 45 | 8.9% (3.5-20.7) | 180.0 | 138.2 | 19.26 | 53.3% | 12.6 |
| two_walls / nose_rewired | 45 | 2.2% (0.4-11.6) | 180.0 | 172.5 | 18.00 | 66.7% | 22.0 |
| venue / nose_rewired | 45 | 15.6% (7.7-28.8) | 180.0 | 147.5 | 18.47 | 35.6% | 15.8 |
| open / nose_random | 45 | 57.8% (43.3-71.0) | 144.0 | 81.8 | 15.41 | 8.9% | 5.4 |
| partial / nose_random | 45 | 11.1% (4.8-23.5) | 180.0 | 122.5 | 19.66 | 46.7% | 10.0 |
| office / nose_random | 45 | 4.4% (1.2-14.8) | 180.0 | 140.8 | 20.23 | 53.3% | 9.8 |
| two_walls / nose_random | 45 | 6.7% (2.3-17.9) | 180.0 | 171.0 | 18.13 | 57.8% | 22.9 |
| venue / nose_random | 45 | 8.9% (3.5-20.7) | 180.0 | 115.0 | 19.25 | 26.7% | 13.5 |
| open / nose_nolearn | 45 | 13.3% (6.3-26.2) | 180.0 | 55.2 | 10.50 | 48.9% | 51.9 |
| partial / nose_nolearn | 45 | 6.7% (2.3-17.9) | 180.0 | 36.0 | 7.71 | 60.0% | 64.0 |
| office / nose_nolearn | 45 | 2.2% (0.4-11.6) | 180.0 | 109.0 | 11.90 | 46.7% | 53.7 |
| two_walls / nose_nolearn | 45 | 0.0% (0.0-7.9) | 180.0 | nan | 9.96 | 75.6% | 53.0 |
| venue / nose_nolearn | 45 | 4.4% (1.2-14.8) | 180.0 | 146.8 | 13.86 | 53.3% | 45.6 |
| open / rssi_filtered | 15 | 80.0% (54.8-93.0) | 99.5 | 88.5 | 12.57 | 6.7% | 2.9 |
| partial / rssi_filtered | 15 | 40.0% (19.8-64.3) | 180.0 | 86.0 | 18.86 | 26.7% | 8.3 |
| office / rssi_filtered | 15 | 0.0% (-0.0-20.4) | 180.0 | nan | 20.92 | 53.3% | 8.9 |
| two_walls / rssi_filtered | 15 | 0.0% (-0.0-20.4) | 180.0 | nan | 20.01 | 60.0% | 11.7 |
| venue / rssi_filtered | 15 | 6.7% (1.2-29.8) | 180.0 | 137.5 | 20.67 | 40.0% | 11.6 |
| open / rssi_naive | 15 | 40.0% (19.8-64.3) | 180.0 | 91.5 | 20.24 | 46.7% | 4.1 |
| partial / rssi_naive | 15 | 6.7% (1.2-29.8) | 180.0 | 131.0 | 22.09 | 80.0% | 5.3 |
| office / rssi_naive | 15 | 0.0% (-0.0-20.4) | 180.0 | nan | 21.75 | 73.3% | 6.8 |
| two_walls / rssi_naive | 15 | 0.0% (-0.0-20.4) | 180.0 | nan | 20.44 | 86.7% | 11.4 |
| venue / rssi_naive | 15 | 6.7% (1.2-29.8) | 180.0 | 166.0 | 20.71 | 60.0% | 10.3 |

## Paired difference in success rate (per-field, cluster bootstrap 95% CI over fields)

| comparison | fields | diff | 95% CI |
|---|---|---|---|
| nose_connectome - nose_rewired | 75 | -0.4 pp | -8.0 to +7.1 |
| nose_connectome - nose_random | 75 | +0.4 pp | -7.1 to +7.6 |
| nose_connectome - nose_nolearn | 75 | +12.9 pp | +6.7 to +20.0 |
| nose_connectome - rssi_filtered | 75 | -7.1 pp | -17.3 to +2.7 |
| nose_connectome - rssi_naive | 75 | +7.6 pp | -0.4 to +15.6 |
| rssi_filtered - rssi_naive | 75 | +14.7 pp | +6.6 to +24.0 |
| nose_rewired - nose_random | 75 | +0.9 pp | -4.9 to +6.7 |
| nose_connectome_blind - nose_rewired_blind | 0 | not run | |
| nose_connectome_blind - rssi_naive | 0 | not run | |
| nose_connectome - nose_connectome_blind | 0 | not run | |

Same comparisons on the venue fields only:

| comparison | fields | diff | 95% CI |
|---|---|---|---|
| nose_connectome - nose_rewired | 15 | -2.2 pp | -17.8 to +13.3 |
| nose_connectome - nose_random | 15 | +4.4 pp | -4.4 to +15.6 |
| nose_connectome - rssi_filtered | 15 | +6.7 pp | -8.9 to +22.2 |
| rssi_filtered - rssi_naive | 15 | +0.0 pp | -20.0 to +20.0 |

## Train split (tuning grid, selected settings only)

| group | trials | success (95% CI) | median time s (all) | median time s (successes) | median distance m | failed, ended nearer decoy | collisions/trial |
|---|---|---|---|---|---|---|---|
| nose_connectome | 54 | 27.8% (17.6-40.9) | 180.0 | 137.5 | 17.41 | 35.2% | 18.5 |
| nose_rewired | 54 | 33.3% (22.2-46.6) | 180.0 | 125.2 | 17.97 | 37.0% | 14.3 |
| nose_random | 54 | 38.9% (27.0-52.2) | 180.0 | 109.5 | 18.59 | 40.7% | 9.7 |
| nose_nolearn | 54 | 11.1% (5.2-22.2) | 180.0 | 49.8 | 8.98 | 64.8% | 51.1 |
| rssi_filtered | 18 | 44.4% (24.6-66.3) | 180.0 | 138.0 | 19.58 | 33.3% | 7.9 |
| rssi_naive | 18 | 33.3% (16.3-56.3) | 180.0 | 153.2 | 20.59 | 61.1% | 7.2 |
