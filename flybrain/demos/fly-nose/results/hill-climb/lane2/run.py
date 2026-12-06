"""Lane 2 DEV run: one-block-shuffled hybrids vs full real. DEV seeds only (SEEDS.md).

usage: python run.py SEED [SEED ...] --trials N  -> appends one JSON line per (seed, variant) to raw.jsonl
Network/control seeds must be 61000-61099; recognition trial seeds 610000 + (seed-61000)*100 + i.
"""
import argparse
import json
import time
from pathlib import Path

import numpy as np

from fly_nose import hybrids, recognition, selftest
from fly_nose.model import FlyNose

selftest.load_variant = hybrids.load_any  # same selftest code, hybrid-aware loader
VARIANTS = ("connectome", "rewired", "random", *hybrids.HYBRIDS)
OUT = Path(__file__).with_name("raw.jsonl")

ap = argparse.ArgumentParser()
ap.add_argument("seeds", type=int, nargs="+")
ap.add_argument("--trials", type=int, default=100)
ap.add_argument("--variants", nargs="+", default=list(VARIANTS))
a = ap.parse_args()
for s in a.seeds:
    assert 61000 <= s <= 61099, "DEV control seeds only"
    assert a.trials <= 100
    trial_seeds = [610000 + (s - 61000) * 100 + i for i in range(a.trials)]
    assert all(610000 <= t <= 619999 for t in trial_seeds)
    trials = [recognition.make_trial(t) for t in trial_seeds]
    for v in a.variants:
        t0 = time.time()
        st = selftest.evaluate(v, s)
        nose = FlyNose(hybrids.load_any(v, s), s)
        # method "connectome" just tells recognition.evaluate to score with the given nose
        rec = [recognition.evaluate(tr, "connectome", nose) for tr in trials]
        row = dict(seed=s, variant=v, **st, top1=float(np.mean([r["correct"] for r in rec])),
                   rr=float(np.mean([r["rr"] for r in rec])), n_trials=len(rec),
                   sec=time.time() - t0)
        with open(OUT, "a") as f:
            f.write(json.dumps(row) + "\n")
        print(s, v, f"tdr={row['tdr']:.2f} tdr_hi={row['tdr_hi']:.2f} dec={row['dec']:.3f} "
              f"top1={row['top1']:.2f} {row['sec']:.0f}s", flush=True)
