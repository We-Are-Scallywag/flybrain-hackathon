"""Paired per-seed differences (variant - connectome) with bootstrap 95% CIs, from raw.jsonl."""
import json
from pathlib import Path

import numpy as np

rows = [json.loads(x) for x in Path(__file__).with_name("raw.jsonl").read_text().splitlines()]
by = {(r["seed"], r["variant"]): r for r in rows}
seeds = sorted({r["seed"] for r in rows if (r["seed"], "connectome") in by})
variants = list(dict.fromkeys(r["variant"] for r in rows if r["variant"] != "connectome"))
METRICS = (("tdr", "T/D same loudness"), ("tdr_hi", "T/D decoys 10-20 dB louder"),
           ("dec", "decoy approach"), ("top1", "recognition top-1"))
rng = np.random.default_rng(1)


def ci(d):
    b = [d[rng.integers(0, len(d), len(d))].mean() for _ in range(5000)]
    return np.percentile(b, [2.5, 97.5])


print("| variant (block shuffled) | n seeds | " + " | ".join(f"{lab}: diff vs real [95% CI]" for _, lab in METRICS) + " |")
print("|---|---|" + "---|" * len(METRICS))
real = {m: np.mean([by[(s, "connectome")][m] for s in seeds]) for m, _ in METRICS}
print("| connectome (mean level) | %d | " % len(seeds) + " | ".join(f"{real[m]:.3f}" for m, _ in METRICS) + " |")
for v in variants:
    ss = [s for s in seeds if (s, v) in by]
    cells = []
    for m, _ in METRICS:
        d = np.array([by[(s, v)][m] - by[(s, "connectome")][m] for s in ss])
        lo, hi = ci(d)
        flag = " *" if lo > 0 or hi < 0 else ""
        cells.append(f"{d.mean():+.3f} [{lo:+.3f}, {hi:+.3f}]{flag}")
    print(f"| {v} | {len(ss)} | " + " | ".join(cells) + " |")
print("\n* = CI excludes zero. Negative T/D / top-1 diff = the shuffle HURT (real block helps); "
      "positive decoy diff = shuffle raised decoy approach.")
