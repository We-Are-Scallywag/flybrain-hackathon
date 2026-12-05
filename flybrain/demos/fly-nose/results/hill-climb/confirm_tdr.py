"""CONFIRM run for PREREG-selftest-tdr.md. Refuses to run without --go (orchestrator's call).

Run: cd flybrain && OPENBLAS_NUM_THREADS=1 uv run python demos/fly-nose/results/hill-climb/confirm_tdr.py --go
Writes confirm_tdr_seeds.csv and confirm_tdr_summary.md next to this file.
"""

from __future__ import annotations

import argparse
import csv
import multiprocessing as mp
import sys
from pathlib import Path

import numpy as np

from fly_nose.selftest import evaluate

SEEDS = tuple(range(63000, 63030))
VARIANTS = ("connectome", "rewired", "random")
OUT = Path(__file__).resolve().parent


def _run(task):
    v, s = task
    return v, s, evaluate(v, s)


def ci(d: np.ndarray) -> tuple[float, float, float]:
    rng = np.random.default_rng(0)
    b = [d[rng.integers(0, len(d), len(d))].mean() for _ in range(5000)]
    lo, hi = np.percentile(b, [2.5, 97.5])
    return float(d.mean()), float(lo), float(hi)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--go", action="store_true", help="the orchestrator approved the one CONFIRM run")
    if not ap.parse_args(argv).go:
        print("refusing: CONFIRM runs once, only with --go after the orchestrator approves")
        return 2
    with mp.Pool(3) as pool:
        res = pool.map(_run, [(v, s) for v in VARIANTS for s in SEEDS])
    keys = list(res[0][2])
    with open(OUT / "confirm_tdr_seeds.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["variant", "seed", *keys])
        for v, s, r in res:
            w.writerow([v, s, *(r[k] for k in keys)])
    val = {(v, s): r for v, s, r in res}
    L = ["# CONFIRM: selftest tdr (rules: PREREG-selftest-tdr.md)", "",
         "| metric | real | shuffled | random | real - shuffled (CI) | real - random (CI) | pass |",
         "|---|---|---|---|---|---|---|"]
    for m in ("tdr", "tdr_hi", "dec"):
        a = {v: np.array([val[(v, s)][m] for s in SEEDS]) for v in VARIANTS}
        c1, c2 = ci(a["connectome"] - a["rewired"]), ci(a["connectome"] - a["random"])
        ok = c1[1] > 0 and c2[1] > 0 if m != "dec" else None
        L.append(f"| {m} | {a['connectome'].mean():.3f} | {a['rewired'].mean():.3f} | {a['random'].mean():.3f} "
                 f"| {c1[0]:+.3f} ({c1[1]:+.3f}, {c1[2]:+.3f}) | {c2[0]:+.3f} ({c2[1]:+.3f}, {c2[2]:+.3f}) "
                 f"| {'' if ok is None else ('PASS' if ok else 'FAIL')} |")
    L += ["", "Primary = tdr. Disclosed contradiction: see PREREG (recognition top-1 favours shuffled)."]
    (OUT / "confirm_tdr_summary.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    sys.exit(main())
