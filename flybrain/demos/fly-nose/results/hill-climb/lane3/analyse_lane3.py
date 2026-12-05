"""Paired per-seed differences (real - shuffled, real - random), bootstrap 95% CI. Usage: analyse_lane3.py rows.jsonl..."""

import json
import sys
from collections import defaultdict

import numpy as np

rows = [json.loads(line) for f in sys.argv[1:] for line in open(f) if line.strip()]
by = defaultdict(dict)
for r in rows:
    by[(r["config"], r["seed"])][r["variant"]] = r
rng = np.random.default_rng(0)
for cfg in dict.fromkeys(r["config"] for r in rows):
    seeds = sorted(s for (c, s), v in by.items() if c == cfg and len(v) == 3)
    print(f"\n### {cfg} ({len(seeds)} seeds)\n")
    print("| metric | real | shuffled | random | real-shuffled (95% CI) | real-random (95% CI) |")
    print("|---|---|---|---|---|---|")
    for m in ("tdr", "tdr_hi", "dec", "rec_hi", "rec_lo"):
        x = {v: np.array([by[(cfg, s)][v][m] for s in seeds]) for v in ("connectome", "rewired", "random")}
        cells = []
        for ctl in ("rewired", "random"):
            d = x["connectome"] - x[ctl]
            b = [d[rng.integers(0, len(d), len(d))].mean() for _ in range(5000)]
            lo, hi = np.percentile(b, [2.5, 97.5])
            cells.append(f"{d.mean():+.3f} ({lo:+.3f} to {hi:+.3f})")
        print(f"| {m} | {x['connectome'].mean():.3f} | {x['rewired'].mean():.3f} | {x['random'].mean():.3f} | {cells[0]} | {cells[1]} |")
