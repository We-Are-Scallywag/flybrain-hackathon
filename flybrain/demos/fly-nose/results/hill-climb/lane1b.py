"""Hill-climb lane 1b (DEV only): why a higher target/decoy ratio but no better ranking, and does a
present/absent detection task favour real wiring?

Per DEV control seed s in 61000..61029 and variant, recognition-style trials (stream 616000+s):
learn one noisy advert, then score one fresh noisy advert of the target and 9 decoys
(3 same-model, 3 same-manufacturer, 3 unrelated), decoys `gap` dB louder.
Cells: noise mild (10%/5%) and full (30%/20%) x gap 0 and 10 dB; 25 trials per cell per seed.

Spread (H4): per variant, the std of target scores and of decoy scores across noisy views,
the within-trial rank error rate, and the correlation between a target view's score and the
number of ORNs in the glomeruli of the fields it shares with the learning advert
(ORN count per glomerulus is the suspect).
Detection (H5): present/absent from one score. Threshold per variant chosen on DEV seeds
61000-61014 (max balanced accuracy over all candidates), applied unchanged to 61015-61029.
Reported: balanced accuracy and AUC on 61015-61029, paired per seed, bootstrap 95% CI.

Run: cd flybrain && OPENBLAS_NUM_THREADS=1 uv run python demos/fly-nose/results/hill-climb/lane1b.py
"""

from __future__ import annotations

import csv
import multiprocessing as mp
import sys
import time
from pathlib import Path

import numpy as np

from fly_nose import recognition as rec
from fly_nose.encoder import Advert, token_glomeruli
from fly_nose.model import FlyNose, load_variant

SEEDS = tuple(range(61000, 61030))
TUNE, TEST = SEEDS[:15], SEEDS[15:]
assert all(61000 <= s <= 61099 for s in SEEDS)
VARIANTS = ("connectome", "rewired", "random")
CELLS = [("mild", 0.1, 0.05, 0), ("mild", 0.1, 0.05, 10), ("full", 0.3, 0.2, 0), ("full", 0.3, 0.2, 10)]
N = 25
OUT = Path(__file__).resolve().parent

from lane1 import approach, kc_patterns  # noqa: E402  (same directory)


def trials(seed: int):
    rng = np.random.default_rng(616000 + seed)
    out = []
    for nz, pd, pc, gap in CELLS:
        rec.P_DROP, rec.P_CHANGE = pd, pc
        for _ in range(N):
            t = rec.device(rng)
            dec = ([rec.device(rng, t["mfr"], t["app"]) for _ in range(3)]
                   + [rec.device(rng, t["mfr"]) for _ in range(3)] + [rec.device(rng) for _ in range(3)])
            base = float(rng.uniform(-80, -70))
            learn = rec.noisy(rng, t)
            cands = [(rec.noisy(rng, t), base, True)]
            cands += [(rec.noisy(rng, d), base + gap + float(rng.uniform(-2, 2)), False) for d in dec]
            out.append((f"{nz}_gap{gap}", learn, cands))
    return out


def run(task):
    seed, variant = task
    nose = FlyNose(load_variant(variant, seed), seed)
    n_glom = len(nose.glomeruli)
    orns = np.bincount(nose.orn_glom[nose.orn_glom >= 0], minlength=n_glom)
    tr = trials(seed)
    lk = kc_patterns(nose, [[Advert(rec.tokens(l), -60.0)] for _, l, _ in tr])
    ck = kc_patterns(nose, [[Advert(rec.tokens(a), r)] for _, _, c in tr for a, r, _ in c])
    rows = []
    for j, (cell, learn, c) in enumerate(tr):
        s = approach(nose, lk[:, j], ck[:, 10 * j: 10 * j + 10])
        for k, (adv, r, is_t) in enumerate(c):
            shared = [f"{f}:{v}" for f, v in adv.items() if learn.get(f) == v]
            g = {x for tok in shared for x in token_glomeruli(tok, n_glom)}
            rows.append(dict(seed=seed, variant=variant, cell=cell, trial=j, is_target=int(is_t),
                             score=float(s[k]), rank=1 + int((s > s[k]).sum()),
                             n_shared=len(shared), shared_orns=int(orns[list(g)].sum()) if g else 0))
    return rows


def boot(d, rng):
    b = [d[rng.integers(0, len(d), len(d))].mean() for _ in range(5000)]
    return d.mean(), *np.percentile(b, [2.5, 97.5])


def auc(pos, neg):
    allv = np.concatenate([pos, neg])
    order = allv.argsort()
    ranks = np.empty(len(allv))
    ranks[order] = np.arange(1, len(allv) + 1)
    for v in np.unique(allv):  # average ties
        m = allv == v
        ranks[m] = ranks[m].mean()
    return (ranks[: len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))


def bal_acc(pos, neg, thr):
    return 0.5 * ((pos >= thr).mean() + (neg < thr).mean())


def main() -> int:
    t0 = time.time()
    with mp.Pool(3) as pool:
        rows = [r for rs in pool.imap_unordered(run, [(s, v) for s in SEEDS for v in VARIANTS]) for r in rs]
    with open(OUT / "lane1b_candidates.csv", "w", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    import pandas as pd

    d = pd.DataFrame(rows)
    rng = np.random.default_rng(0)
    print("## H4 spread (all 30 DEV seeds, all cells)")
    for v in VARIANTS:
        x = d[d.variant == v]
        t, n = x[x.is_target == 1], x[x.is_target == 0]
        r_t = np.corrcoef(t.score, t.shared_orns)[0, 1]
        r_tn = np.corrcoef(t.score, t.n_shared)[0, 1]
        print(f"{v:<11} target mean {t.score.mean():.3f} sd {t.score.std():.3f} | decoy mean {n.score.mean():.3f} "
              f"sd {n.score.std():.3f} | target top-1 {(t['rank'] == 1).mean():.3f} | "
              f"corr(target score, shared ORNs) {r_t:+.3f}, corr(target score, n shared fields) {r_tn:+.3f}")
    print("\n## H5 detection: threshold tuned per variant on 61000-61014, scored on 61015-61029")
    per = {}
    for v in VARIANTS:
        x = d[d.variant == v]
        tune = x[x.seed.isin(TUNE)]
        pos, neg = tune[tune.is_target == 1].score.values, tune[tune.is_target == 0].score.values
        cands = np.unique(np.concatenate([pos, neg]))
        thr = cands[np.argmax([bal_acc(pos, neg, c) for c in cands])]
        per[v] = {}
        for s in TEST:
            y = x[x.seed == s]
            p, q = y[y.is_target == 1].score.values, y[y.is_target == 0].score.values
            per[v][s] = (bal_acc(p, q, thr), auc(p, q))
        ba = np.mean([per[v][s][0] for s in TEST])
        au = np.mean([per[v][s][1] for s in TEST])
        print(f"{v:<11} threshold {thr:.3f}  balanced acc {ba:.3f}  AUC {au:.3f}")
    for k, name in ((0, "balanced acc"), (1, "AUC")):
        for other in ("rewired", "random"):
            diff = np.array([per["connectome"][s][k] - per[other][s][k] for s in TEST])
            m, lo, hi = boot(diff, rng)
            print(f"{name}: real - {other}: {m:+.3f} ({lo:+.3f}, {hi:+.3f})")
    print(f"\n{time.time() - t0:.0f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
