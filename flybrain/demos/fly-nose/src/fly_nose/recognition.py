"""fly-nose-recognition: learn a phone from one noisy advert, pick it out of 10 noisy candidates.

The rules are fixed in results/recognition/PREREG.md (committed before the run); this module
only implements them.
"""

from __future__ import annotations

import argparse
import csv
import math
import sys
import time
from pathlib import Path

import numpy as np

from .encoder import Advert
from .model import FlyNose, load_variant

FIELDS = ("mfr", "svc", "name", "tx", "app")
P_DROP, P_CHANGE = 0.3, 0.2
K, N_SAME_MODEL, N_SAME_MFR, N_OTHER = 10, 3, 3, 3
NET_SEEDS = (0, 1, 2)
TRIAL_BASE = 20000
VARIANTS = ("connectome", "rewired", "random")
METHODS = (*VARIANTS, "match", "jaccard", "chance")
LEARN_RSSI = -60.0


def _value(rng, field: str) -> str:
    if field == "mfr":
        return "004c" if rng.random() < 0.5 else f"{rng.integers(1, 8):04x}"
    pool = {"svc": 40, "tx": 6, "app": 12}.get(field)
    return f"{rng.integers(pool):x}" if pool else f"{rng.integers(1 << 40):x}"


def device(rng, mfr: str | None = None, app: str | None = None) -> dict:
    d = {f: _value(rng, f) for f in FIELDS}
    if mfr:
        d["mfr"] = mfr
    if app:
        d["app"] = app
    return d


def noisy(rng, dev: dict) -> dict:
    while True:
        out = {}
        for f in FIELDS:
            u = rng.random()
            if u < P_DROP:
                continue
            out[f] = _value(rng, f) if rng.random() < P_CHANGE else dev[f]
        if out:
            return out


def tokens(adv: dict) -> tuple[str, ...]:
    return tuple(f"{f}:{v}" for f, v in adv.items())


def make_trial(seed: int) -> dict:
    rng = np.random.default_rng(seed)
    target = device(rng)
    decoys = (
        [device(rng, target["mfr"], target["app"]) for _ in range(N_SAME_MODEL)]
        + [device(rng, target["mfr"]) for _ in range(N_SAME_MFR)]
        + [device(rng) for _ in range(N_OTHER)]
    )
    learn = noisy(rng, target)
    cands = [(noisy(rng, target), float(rng.uniform(-85, -70)), "target")]
    kinds = ["same_model"] * N_SAME_MODEL + ["same_mfr"] * N_SAME_MFR + ["other"] * N_OTHER
    cands += [(noisy(rng, d), float(rng.uniform(-60, -50)), k) for d, k in zip(decoys, kinds)]
    order = rng.permutation(K)
    cands = [cands[i] for i in order]
    return dict(learn=learn, cands=cands, tie_rng_seed=[seed, 99])


def score_match(learn: dict, adv: dict) -> float:
    return float(sum(1 for f, v in adv.items() if learn.get(f) == v))


def score_jaccard(learn: dict, adv: dict) -> float:
    a, b = set(tokens(learn)), set(tokens(adv))
    return len(a & b) / len(a | b)


def pick(scores: np.ndarray, seed) -> int:
    rng = np.random.default_rng(seed)
    best = np.flatnonzero(scores == scores.max())
    return int(rng.choice(best))


def evaluate(trial: dict, method: str, nose: FlyNose | None) -> dict:
    cands = trial["cands"]
    t_idx = next(i for i, c in enumerate(cands) if c[2] == "target")
    margin = float("nan")
    if method in VARIANTS:
        nose.learn([Advert(tokens(trial["learn"]), LEARN_RSSI)])
        sm = nose.sniff_many([[Advert(tokens(a), r)] for a, r, _ in cands])
        scores = np.array([s.approach for s in sm])
        margin = float(scores[t_idx] - np.delete(scores, t_idx).max())
    elif method == "match":
        scores = np.array([score_match(trial["learn"], a) for a, _, _ in cands])
    elif method == "jaccard":
        scores = np.array([score_jaccard(trial["learn"], a) for a, _, _ in cands])
    else:
        scores = np.zeros(K)
    p = pick(scores, trial["tie_rng_seed"])
    rank = 1 + int((scores > scores[t_idx]).sum()) + 0.5 * int((scores == scores[t_idx]).sum() - 1)
    return dict(correct=int(p == t_idx), picked_kind=cands[p][2], rr=1.0 / rank, margin=margin)


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def mcnemar(a: np.ndarray, b: np.ndarray) -> float:
    """Exact two-sided McNemar p on discordant pairs."""
    n10, n01 = int(((a == 1) & (b == 0)).sum()), int(((a == 0) & (b == 1)).sum())
    n, k = n10 + n01, min(n10, n01)
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2**n
    return min(1.0, 2 * tail)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="fly-nose-recognition", description=__doc__)
    ap.add_argument("--trials", type=int, default=300, help="per network seed")
    ap.add_argument("--out", type=Path, default=Path(__file__).resolve().parents[2] / "results" / "recognition")
    a = ap.parse_args(argv)
    t0 = time.time()
    rows = []
    for ns in NET_SEEDS:
        trials = [make_trial(TRIAL_BASE + ns * a.trials + i) for i in range(a.trials)]
        for m in METHODS:
            nose = FlyNose(load_variant(m, ns), ns) if m in VARIANTS else None
            for i, tr in enumerate(trials):
                rows.append(dict(method=m, net_seed=ns, trial=TRIAL_BASE + ns * a.trials + i, **evaluate(tr, m, nose)))
            print(f"seed {ns} {m}: done, {time.time() - t0:.0f}s", flush=True)
    a.out.mkdir(parents=True, exist_ok=True)
    with open(a.out / "trials.csv", "w", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    by = {m: np.array([r["correct"] for r in rows if r["method"] == m]) for m in METHODS}
    rr = {m: np.mean([r["rr"] for r in rows if r["method"] == m]) for m in METHODS}
    L = ["# Recognition test results (rules: PREREG.md)", "",
         f"{len(by['connectome'])} trials per method (300 per network seed x 3), K = {K} candidates, "
         f"chance = {100 / K:.0f}%. Run took {time.time() - t0:.0f}s. Every trial in trials.csv.", "",
         "| method | trials | top-1 accuracy (95% CI) | mean reciprocal rank | picked a same-model decoy | mean margin (nose only) |",
         "|---|---|---|---|---|---|"]
    for m in METHODS:
        k, n = int(by[m].sum()), len(by[m])
        lo, hi = wilson(k, n)
        sm = np.mean([r["picked_kind"] == "same_model" for r in rows if r["method"] == m])
        mg = [r["margin"] for r in rows if r["method"] == m]
        L.append(f"| {m} | {n} | {100 * k / n:.1f}% ({100 * lo:.1f}-{100 * hi:.1f}) | {rr[m]:.3f} "
                 f"| {100 * sm:.1f}% | {np.nanmean(mg) if m in VARIANTS else float('nan'):+.3f} |")
    L += ["", "## Paired per-trial differences in top-1 accuracy", "",
          "| comparison | diff | 95% bootstrap CI | McNemar p |", "|---|---|---|---|"]
    rng = np.random.default_rng(0)
    for x, y in [("connectome", "rewired"), ("connectome", "random"), ("connectome", "match"),
                 ("connectome", "jaccard"), ("match", "jaccard")]:
        d = by[x] - by[y]
        boots = [d[rng.integers(0, len(d), len(d))].mean() for _ in range(5000)]
        lo, hi = np.percentile(boots, [2.5, 97.5])
        L.append(f"| {x} - {y} | {100 * d.mean():+.1f} pp | {100 * lo:+.1f} to {100 * hi:+.1f} | {mcnemar(by[x], by[y]):.3g} |")
    (a.out / "summary.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    sys.exit(main())
