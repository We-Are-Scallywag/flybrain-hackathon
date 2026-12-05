# CONFIRM: selftest tdr (rules: PREREG-selftest-tdr.md)

| metric | real | shuffled | random | real - shuffled (CI) | real - random (CI) | pass |
|---|---|---|---|---|---|---|
| tdr | 4.808 | 2.471 | 4.227 | +2.337 (+2.104, +2.586) | +0.581 (+0.300, +0.864) | PASS |
| tdr_hi | 4.153 | 2.468 | 3.194 | +1.685 (+1.520, +1.857) | +0.960 (+0.761, +1.155) | PASS |
| dec | 0.221 | 0.410 | 0.243 | -0.188 (-0.200, -0.177) | -0.022 (-0.034, -0.011) |  |

Primary = tdr. Disclosed contradiction: see PREREG (recognition top-1 favours shuffled).
