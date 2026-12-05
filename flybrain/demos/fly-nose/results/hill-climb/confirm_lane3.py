"""CONFIRM run for the lane 3 candidate. Refuses to run without --go (orchestrator's call, after
its PREREG is committed). Needs the lane 3 model code (branch hill-climb-lane3).

Fixed: lane3 = {split_apl: True, encoding: "orn_noise", rssi_sd_db: 6.0, p_detect: 0.7,
noise_seed: trial_base + 99}. Variants connectome / rewired / random / glom_shuffle (the role
shuffle except ORN->PN, which keeps which glomerulus feeds which PN; model._glom_shuffle; reported
with its own paired diffs connectome-glom_shuffle and glom_shuffle-rewired). CONFIRM control seeds
63030-63089 (60; tdr used 63000-63029). trial_base = 630000 + (seed - 63000) * 100, so trial seeds
633000-638999. Per seed, the same protocol as lane3/run_lane3.py: the selftest block (5 targets
x 20 decoys from default_rng(trial_base)), then rec_hi = 40 trials at offsets 0-39 with P_DROP 0.3
/ P_CHANGE 0.2, then rec_lo = 40 trials at offsets 50-89 with 0.1 / 0.05. Same order of calls
for every variant, so the ORN-noise draws are common random numbers (checked: rng_state column).
Also run on the same seeds and trials, reported only: the unfixed model (lane3 = None) for the
three variants, and the match / jaccard scorers.

Run: cd flybrain && OPENBLAS_NUM_THREADS=1 uv run python demos/fly-nose/results/hill-climb/confirm_lane3.py --go
Writes confirm_lane3_trials.csv (one row per seed x variant x config x regime x trial) and
confirm_lane3_selftest.csv next to this file, and prints descriptive paired CIs (the pass rule
lives in the PREREG, not here).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import multiprocessing as mp
import sys
from pathlib import Path

import numpy as np

from fly_nose import recognition as R
from fly_nose.encoder import Advert
from fly_nose.model import FlyNose, load_variant
from fly_nose.selftest import _device

SEEDS = tuple(range(63030, 63090))
VARIANTS = ("connectome", "rewired", "random", "glom_shuffle")
PAIRS = (("connectome", "rewired"), ("connectome", "random"), ("connectome", "glom_shuffle"),
         ("glom_shuffle", "rewired"))
FIXED = {"split_apl": True, "encoding": "orn_noise", "rssi_sd_db": 6.0, "p_detect": 0.7}
CONFIGS = {"split+orn_noise": FIXED, "unfixed": None}
REGIMES = (("rec_hi", 0.3, 0.2, 0), ("rec_lo", 0.1, 0.05, 50))
N_TGT, N_DEC, N_REC = 5, 20, 40
OUT = Path(__file__).resolve().parent


def trial_base(seed: int) -> int:
    assert 63030 <= seed <= 63089
    return 630000 + (seed - 63000) * 100


def selftest(nose: FlyNose, seed: int) -> dict:
    """Same block as lane3/run_lane3.py selftest(), on the CONFIRM trial base."""
    rng = np.random.default_rng(trial_base(seed))
    decoys = [_device(rng) for _ in range(N_DEC)]
    tdr, tdr_hi, dec = [], [], []
    for _ in range(N_TGT):
        t = _device(rng, "mfr:004c")
        nose.learn([Advert(t, -60.0)])
        ts = nose.sniff([Advert(t, -60.0)]).approach
        tl = nose.sniff([Advert(t, -70.0)]).approach
        d = np.mean([s.approach for s in nose.sniff_many([[Advert(x, -60.0)] for x in decoys])])
        dh = np.mean([s.approach for s in nose.sniff_many([[Advert(x, -50.0)] for x in decoys])])
        tdr.append(ts / d if d > 0 else 10.0)
        tdr_hi.append(tl / dh if dh > 0 else 10.0)
        dec.append(d)
    return dict(tdr=float(np.mean(tdr)), tdr_hi=float(np.mean(tdr_hi)), dec=float(np.mean(dec)))


def run(task):
    cfg, seed, v = task
    rows, st = [], {}
    if v in ("match", "jaccard"):
        nose, method, state = None, v, ""
    else:
        lane3 = None if CONFIGS[cfg] is None else dict(CONFIGS[cfg], noise_seed=trial_base(seed) + 99)
        nose, method = FlyNose(load_variant(v, seed), seed, lane3=lane3), "connectome"
        st = dict(config=cfg, seed=seed, variant=v, **selftest(nose, seed))
    for reg, pd, pc, off in REGIMES:
        R.P_DROP, R.P_CHANGE = pd, pc
        for i in range(N_REC):
            ts = trial_base(seed) + off + i
            rows.append(dict(seed=seed, variant=v, config=cfg, regime=reg, trial_seed=ts,
                             correct=R.evaluate(R.make_trial(ts), method, nose)["correct"]))
    if nose is not None:
        state = hashlib.md5(str(nose._noise_rng.bit_generator.state).encode()).hexdigest()[:12]
    for r in rows:
        r["rng_state"] = state
    return rows, st


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--go", action="store_true", help="the orchestrator approved the one CONFIRM run")
    if not ap.parse_args(argv).go:
        print("refusing: CONFIRM runs once, only with --go after the PREREG is committed and approved")
        return 2
    tasks = [(c, s, v) for c in CONFIGS for s in SEEDS for v in VARIANTS]
    tasks += [("scorer", s, m) for s in SEEDS for m in ("match", "jaccard")]
    rows, st = [], []
    with mp.Pool(3) as pool:
        for r, s in pool.imap_unordered(run, tasks):
            rows += r
            if s:
                st.append(s)
    with open(OUT / "confirm_lane3_trials.csv", "w", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(sorted(rows, key=lambda r: (r["config"], r["seed"], r["variant"], r["trial_seed"])))
    with open(OUT / "confirm_lane3_selftest.csv", "w", newline="") as f:
        w = csv.DictWriter(f, list(st[0]))
        w.writeheader()
        w.writerows(sorted(st, key=lambda r: (r["config"], r["seed"], r["variant"])))

    import pandas as pd

    d = pd.DataFrame(rows)
    nz = d[d.rng_state != ""].groupby(["config", "seed"]).rng_state.nunique()
    print("noise RNG end state identical across variants for every (config, seed):", bool((nz == 1).all()))
    for cfg in CONFIGS:
        for reg, *_ in REGIMES:
            acc = d[(d.config == cfg) & (d.regime == reg)].groupby(["variant", "seed"]).correct.mean().unstack(0)
            line = f"{cfg:<16}{reg}: " + " ".join(f"{v} {acc[v].mean():.3f}" for v in VARIANTS)
            for a, o in PAIRS:
                diff = (acc[a] - acc[o]).values
                rng = np.random.default_rng(0)
                b = [diff[rng.integers(0, len(diff), len(diff))].mean() for _ in range(5000)]
                lo, hi = np.percentile(b, [2.5, 97.5])
                line += f" | {a}-{o} {100 * diff.mean():+.1f} pp ({100 * lo:+.1f}, {100 * hi:+.1f})"
            print(line)
    for reg, *_ in REGIMES:
        x = d[(d.config == "scorer") & (d.regime == reg)]
        print(f"scorers {reg}: match {x[x.variant == 'match'].correct.mean():.3f} "
              f"jaccard {x[x.variant == 'jaccard'].correct.mean():.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
