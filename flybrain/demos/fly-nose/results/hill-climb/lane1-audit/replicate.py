"""Lane 1 audit of lane 3 (DEV seeds 61080-61099 only): replicate run_lane3's protocol per seed,
log per-trial correctness and the ORN-noise RNG state after each nose's whole run (identical
across variants = common random numbers), plus match/jaccard on the same trials.

Run: cd flybrain && OPENBLAS_NUM_THREADS=1 uv run python demos/fly-nose/results/hill-climb/lane1-audit/replicate.py
"""

from __future__ import annotations

import csv
import hashlib
import multiprocessing as mp
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lane3"))
import run_lane3 as L  # noqa: E402

from fly_nose import recognition as R  # noqa: E402
from fly_nose.model import FlyNose, load_variant  # noqa: E402

SEEDS = tuple(range(61080, 61100))
CONFIGS = ("base", "split+orn_noise")
# glom_shuffle: role shuffle except ORN->PN, which keeps which glomerulus feeds which PN
VARIANTS = ("connectome", "rewired", "random", "glom_shuffle")
REGIMES = (("rec_hi", 0.3, 0.2, 0), ("rec_lo", 0.1, 0.05, 50))
OUT = Path(__file__).resolve().parent


def run(task):
    cfg, seed, v = task
    rows = []
    if v in ("match", "jaccard"):
        for reg, pd, pc, off in REGIMES:
            R.P_DROP, R.P_CHANGE = pd, pc
            for i in range(L.N_REC):
                ts = L.trial_base(seed) + off + i
                rows.append(dict(config=cfg, seed=seed, variant=v, regime=reg, trial_seed=ts,
                                 correct=R.evaluate(R.make_trial(ts), v, None)["correct"], rng_state=""))
        return rows
    nose = FlyNose(load_variant(v, seed), seed, lane3=dict(L.CONFIGS[cfg], noise_seed=L.trial_base(seed) + 99))
    L.selftest(nose, seed)
    for reg, pd, pc, off in REGIMES:
        R.P_DROP, R.P_CHANGE = pd, pc
        for i in range(L.N_REC):
            ts = L.trial_base(seed) + off + i
            rows.append(dict(config=cfg, seed=seed, variant=v, regime=reg, trial_seed=ts,
                             correct=R.evaluate(R.make_trial(ts), "connectome", nose)["correct"], rng_state=""))
    st = hashlib.md5(str(nose._noise_rng.bit_generator.state).encode()).hexdigest()[:12]
    for r in rows:
        r["rng_state"] = st
    return rows


def main() -> int:
    tasks = [(c, s, v) for c in CONFIGS for s in SEEDS for v in VARIANTS]
    tasks += [("base", s, m) for s in SEEDS for m in ("match", "jaccard")]
    with mp.Pool(3) as pool:
        rows = [r for rs in pool.imap_unordered(run, tasks) for r in rs]
    with open(OUT / "replicate_trials.csv", "w", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(sorted(rows, key=lambda r: (r["config"], r["seed"], r["variant"], r["trial_seed"])))
    import pandas as pd

    d = pd.DataFrame(rows)
    rng = np.random.default_rng(0)
    nz = d[d.rng_state != ""].groupby(["config", "seed"]).rng_state.nunique()
    print("noise RNG end state identical across variants for every (config, seed):", bool((nz == 1).all()))
    for cfg in CONFIGS:
        for reg in ("rec_hi", "rec_lo"):
            x = d[(d.config == cfg) & (d.regime == reg)]
            acc = x.groupby(["variant", "seed"]).correct.mean().unstack(0)
            line = f"{cfg:<16}{reg}: " + " ".join(f"{v} {acc[v].mean():.3f}" for v in VARIANTS)
            for a, o in (("connectome", "rewired"), ("connectome", "random"), ("connectome", "glom_shuffle"), ("glom_shuffle", "rewired")):
                diff = (acc[a] - acc[o]).values
                b = [diff[rng.integers(0, len(diff), len(diff))].mean() for _ in range(5000)]
                line += f" | {a}-{o} {100 * diff.mean():+.1f} ({100 * np.percentile(b, 2.5):+.1f},{100 * np.percentile(b, 97.5):+.1f})"
            print(line)
    for reg in ("rec_hi", "rec_lo"):
        x = d[(d.config == "base") & (d.regime == reg)]
        print(f"baselines {reg}: match {x[x.variant == 'match'].correct.mean():.3f} jaccard {x[x.variant == 'jaccard'].correct.mean():.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
