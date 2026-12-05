"""Lane 4 summary: mean AUC per variant + paired bootstrap CIs (connectome - control) over seeds.
Usage: python analyze.py trials*.jsonl"""

import json
import sys

import numpy as np

rows = [json.loads(l) for f in sys.argv[1:] for l in open(f) if l.strip()]
rows.sort(key=lambda r: r["seed"])
rng = np.random.default_rng(0)
conds = list(rows[0]["connectome"])
n = len(rows)


def ci(d):
    b = rng.choice(d, size=(10000, len(d))).mean(1)
    return f"{d.mean():+.3f} [{np.percentile(b, 2.5):+.3f}, {np.percentile(b, 97.5):+.3f}]"


print(f"n seeds = {n} ({rows[0]['seed']}..{rows[-1]['seed']})")
print("| cond | real | shuffled | random | Jaccard | real-shuffled (95% CI) | real-random (95% CI) |")
print("|---|---|---|---|---|---|---|")
for c in conds:
    g = {v: np.array([r[v][c] for r in rows]) for v in ("connectome", "rewired", "random", "jaccard")}
    print(
        f"| {c} | {g['connectome'].mean():.3f} | {g['rewired'].mean():.3f} | {g['random'].mean():.3f} "
        f"| {g['jaccard'].mean():.3f} | {ci(g['connectome'] - g['rewired'])} | {ci(g['connectome'] - g['random'])} |"
    )
