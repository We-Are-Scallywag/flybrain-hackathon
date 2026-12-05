"""Lane 1, DEV only (61080-61099): which part of the real wiring costs points against glom_shuffle
under the lane 3 candidate (split_apl + orn_noise 6 dB / detect 0.7)?

Hybrids are built the way hill-climb lane 2 built them (branch hill-climb-lane2, fly_nose/hybrids.py):
copy whole (pre role -> post role) blocks between packs made with the same control seed, so a
shuffled block is exactly the block the full role shuffle ("rewired") has.
  shuf_<g>   : real wiring, group g taken from rewired.
  shuf_rest  : real ORN->PN, everything else from rewired (= glom_shuffle without its
               within-glomerulus ORN->PN swap).
  real_<g>   : glom_shuffle, group g put back to real.
Groups: ln (an LN at either end), pn_kc, kc_kc, kc_mbon, other (what is left). Blocks with the
APL at one end and no LN are in no group: the APL is one neuron, so the degree-preserving shuffle
leaves those blocks as they are (checked: 0 cells differ between real and rewired). Same protocol, trials and noise seed as
replicate.py, so rows for connectome / rewired / glom_shuffle must equal replicate_trials.csv.

Run: cd flybrain && OPENBLAS_NUM_THREADS=1 uv run python demos/fly-nose/results/hill-climb/lane1-audit/hybrids.py [--workers N]
"""

from __future__ import annotations

import argparse
import csv
import functools
import multiprocessing as mp
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lane3"))
import run_lane3 as L  # noqa: E402

from fly_nose import recognition as R  # noqa: E402
from fly_nose.build import ROLES  # noqa: E402
from fly_nose.model import FlyNose, load_variant  # noqa: E402

SEEDS = tuple(range(61080, 61100))
CFG = "split+orn_noise"
REGIMES = (("rec_hi", 0.3, 0.2, 0), ("rec_lo", 0.1, 0.05, 50))
OUT = Path(__file__).resolve().parent


def group_of(pre: str, post: str) -> str:
    if (pre, post) == ("ORN", "PN"):
        return "orn_pn"
    if "LN" in (pre, post):
        return "ln"
    if "APL" in (pre, post):
        return "apl"
    return {("PN", "KC"): "pn_kc", ("KC", "KC"): "kc_kc", ("KC", "MBON"): "kc_mbon"}.get((pre, post), "other")


GROUPS = ("ln", "pn_kc", "kc_kc", "kc_mbon", "other")  # apl left out: one neuron, the shuffle cannot change it
BASE = ("connectome", "rewired", "glom_shuffle")
VARIANTS = (*BASE, "shuf_rest", *(f"shuf_{g}" for g in GROUPS), *(f"real_{g}" for g in GROUPS))


@functools.lru_cache(maxsize=4)
def _pack(variant: str, seed: int):
    return load_variant(variant, seed)


def load_hybrid(variant: str, seed: int):
    if variant in BASE:
        return _pack(variant, seed)
    real, rew, glom = _pack("connectome", 0), _pack("rewired", seed), _pack("glom_shuffle", seed)
    role = np.array(real.metadata["role"])
    idx = {r: np.flatnonzero(role == r) for r in ROLES}
    kind, g = variant.split("_", 1)
    base, donor = (real, rew) if kind == "shuf" else (glom, real)
    counts = base.counts.copy()
    for pre in ROLES:
        for post in ROLES:
            gg = group_of(pre, post)
            if gg == g or (g == "rest" and gg != "orn_pn"):
                sl = np.ix_(idx[post], idx[pre])  # counts are [post, pre]
                counts[sl] = donor.counts[sl]
    return real.replace_counts(counts, variant=variant, by_neuropil=None, control_seed=seed)


def run(task):
    seed, v = task
    nose = FlyNose(load_hybrid(v, seed), seed, lane3=dict(L.CONFIGS[CFG], noise_seed=L.trial_base(seed) + 99))
    L.selftest(nose, seed)
    rows = []
    for reg, pd, pc, off in REGIMES:
        R.P_DROP, R.P_CHANGE = pd, pc
        for i in range(L.N_REC):
            ts = L.trial_base(seed) + off + i
            rows.append(dict(config=CFG, seed=seed, variant=v, regime=reg, trial_seed=ts,
                             correct=R.evaluate(R.make_trial(ts), "connectome", nose)["correct"]))
    return rows


def paired(diff: np.ndarray) -> str:
    rng = np.random.default_rng(0)
    b = [diff[rng.integers(0, len(diff), len(diff))].mean() for _ in range(5000)]
    lo, hi = np.percentile(b, [2.5, 97.5])
    return f"{100 * diff.mean():+.1f} ({100 * lo:+.1f},{100 * hi:+.1f})"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=3)
    args = ap.parse_args(argv)
    real = _pack("connectome", 0)
    role = np.array(real.metadata["role"])
    edges = dict.fromkeys(("orn_pn", "apl", *GROUPS), 0)
    syn = dict(edges)
    for pre in ROLES:
        for post in ROLES:
            blk = real.counts[np.ix_(np.flatnonzero(role == post), np.flatnonzero(role == pre))]
            edges[group_of(pre, post)] += int(np.count_nonzero(blk))
            syn[group_of(pre, post)] += int(blk.sum())
    print("real edges / synapses per group:", {g: (edges[g], syn[g]) for g in edges})
    with mp.Pool(args.workers) as pool:
        rows = [r for rs in pool.imap_unordered(run, [(s, v) for s in SEEDS for v in VARIANTS]) for r in rs]
    with open(OUT / "hybrids_trials.csv", "w", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(sorted(rows, key=lambda r: (r["seed"], r["variant"], r["trial_seed"])))
    import pandas as pd

    d = pd.DataFrame(rows)
    pooled = d.groupby(["variant", "seed"]).correct.mean().unstack(0)  # per seed top-1 over 80 trials
    by = {reg: d[d.regime == reg].groupby(["variant", "seed"]).correct.mean().unstack(0) for reg, *_ in REGIMES}
    print("| variant | pooled | rec_hi | rec_lo | minus real (pooled, pp) | minus glom_shuffle (pooled, pp) |")
    print("|---|---|---|---|---|---|")
    for v in VARIANTS:
        print(f"| {v} | {pooled[v].mean():.3f} | {by['rec_hi'][v].mean():.3f} | {by['rec_lo'][v].mean():.3f} | "
              f"{paired((pooled[v] - pooled['connectome']).values)} | {paired((pooled[v] - pooled['glom_shuffle']).values)} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
