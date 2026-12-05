"""Hill-climb lane 1 (DEV seeds only, docs/research/hill-climb/SEEDS.md).

(a) selftest metric: target/decoy approach ratio, matched loudness and decoys 10/20 dB louder.
(b) recognition map: accuracy and target-decoy margin over loudness gap x field noise.
Per DEV control seed s (61000..61000+N-1) build connectome/rewired/random with FlyNose(load_variant(v, s), s);
trial streams use 610000 + s (a) and 615000 + s (b), identical across variants for a seed.

Run: cd flybrain && OPENBLAS_NUM_THREADS=1 uv run python demos/fly-nose/results/hill-climb/lane1.py
Writes lane1_seeds.csv (one row per seed x variant x metric) next to this file.
"""

from __future__ import annotations

import csv
import multiprocessing as mp
import sys
import time
from pathlib import Path

import numpy as np

from fly_nose import recognition as rec
from fly_nose.encoder import Advert
from fly_nose.model import FlyNose, load_variant
from fly_nose.selftest import _device

N_SEEDS = 30
SEEDS = tuple(range(61000, 61000 + N_SEEDS))
assert all(61000 <= s <= 61099 for s in SEEDS)
VARIANTS = ("connectome", "rewired", "random")
GAPS = (0, 5, 10, 20)
NOISE = {"none": (0.0, 0.0), "mild": (0.1, 0.05), "full": (0.3, 0.2)}
N_REC = 25  # recognition trials per cell per seed
OUT = Path(__file__).resolve().parent


def kc_patterns(nose: FlyNose, batch: list[list[Advert]], chunk: int = 600) -> np.ndarray:
    cols = [nose._sniff_batch(batch[i:i + chunk])[0] for i in range(0, len(batch), chunk)]
    return np.concatenate(cols, axis=1)  # (n_kc, B) bool


def approach(nose: FlyNose, pattern: np.ndarray, kc: np.ndarray) -> np.ndarray:
    """Same weighted cosine as FlyNose._approach, for a given learned pattern."""
    w = nose.kc_weight[:, None]
    overlap = (w * (kc & pattern[:, None])).sum(0)
    norm = np.sqrt((w * kc).sum(0) * (nose.kc_weight * pattern).sum())
    return np.divide(overlap, norm, out=np.zeros_like(overlap, dtype=float), where=norm > 0)


def selftest_inputs(seed: int):
    rng = np.random.default_rng(610000 + seed)
    decoys = [_device(rng) for _ in range(40)]
    targets = [_device(rng, "mfr:004c") for _ in range(10)]
    return targets, decoys


def recog_inputs(seed: int):
    """Per cell: N_REC trials of (learn tokens, [(tokens, rssi, is_target)] x 10)."""
    rng = np.random.default_rng(615000 + seed)
    cells = {}
    for nz, (pd, pc) in NOISE.items():
        rec.P_DROP, rec.P_CHANGE = pd, pc
        for gap in GAPS:
            trials = []
            for _ in range(N_REC):
                t = rec.device(rng)
                dec = ([rec.device(rng, t["mfr"], t["app"]) for _ in range(3)]
                       + [rec.device(rng, t["mfr"]) for _ in range(3)] + [rec.device(rng) for _ in range(3)])
                base = float(rng.uniform(-80, -70))
                learn = rec.tokens(rec.noisy(rng, t))
                cands = [(rec.tokens(rec.noisy(rng, t)), base, True)]
                cands += [(rec.tokens(rec.noisy(rng, d)), base + gap + float(rng.uniform(-2, 2)), False) for d in dec]
                trials.append((learn, cands))
            cells[(nz, gap)] = trials
    return cells


def run_seed(task):
    seed, variant = task
    nose = FlyNose(load_variant(variant, seed), seed)
    out = []
    # (a) selftest metric
    targets, decoys = selftest_inputs(seed)
    batch = [[Advert(t, -60.0)] for t in targets] + [[Advert(t, -70.0)] for t in targets]
    batch += [[Advert(d, r)] for r in (-60.0, -50.0, -40.0) for d in decoys]
    kc = kc_patterns(nose, batch)
    tgt60, tgt70 = kc[:, :10], kc[:, 10:20]
    dec = {r: kc[:, 20 + 40 * i: 60 + 40 * i] for i, r in enumerate((-60.0, -50.0, -40.0))}
    ratios = {"td_matched": [], "td_louder10": [], "td_louder20": [], "decoy_appr": [], "conf_louder20": []}
    for i in range(10):
        p = tgt60[:, i]
        t60 = approach(nose, p, tgt60[:, i:i + 1])[0]
        t70 = approach(nose, p, tgt70[:, i:i + 1])[0]
        d = {r: approach(nose, p, dec[r]) for r in dec}
        ratios["td_matched"].append(t60 / max(d[-60.0].mean(), 1e-9))
        ratios["td_louder10"].append(t70 / max(d[-60.0].mean(), 1e-9))
        ratios["td_louder20"].append(t70 / max(d[-50.0].mean(), 1e-9))
        ratios["decoy_appr"].append(d[-60.0].mean())
        ratios["conf_louder20"].append(float((d[-50.0] >= t70).mean()))
    for k, v in ratios.items():
        out.append((seed, variant, k, float(np.mean(v))))
    # (b) recognition map
    cells = recog_inputs(seed)
    for (nz, gap), trials in cells.items():
        learn_kc = kc_patterns(nose, [[Advert(l, -60.0)] for l, _ in trials])
        cand_kc = kc_patterns(nose, [[Advert(tok, r)] for _, c in trials for tok, r, _ in c])
        acc, margin = [], []
        for j, (_, c) in enumerate(trials):
            s = approach(nose, learn_kc[:, j], cand_kc[:, 10 * j: 10 * j + 10])
            ti = next(k for k, x in enumerate(c) if x[2])
            # ties: count as 1/(number tied at max) if target among them
            top = np.flatnonzero(s == s.max())
            acc.append((ti in top) / len(top))
            margin.append(s[ti] - np.delete(s, ti).max())
        out.append((seed, variant, f"acc_{nz}_gap{gap}", float(np.mean(acc))))
        out.append((seed, variant, f"margin_{nz}_gap{gap}", float(np.mean(margin))))
    return out


def main() -> int:
    t0 = time.time()
    tasks = [(s, v) for s in SEEDS for v in VARIANTS]
    rows = []
    with mp.Pool(3) as pool:
        for i, r in enumerate(pool.imap_unordered(run_seed, tasks), 1):
            rows += r
            if i % 9 == 0:
                print(f"{i}/{len(tasks)} networks, {time.time() - t0:.0f}s", flush=True)
    with open(OUT / "lane1_seeds.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["control_seed", "variant", "metric", "value"])
        w.writerows(sorted(rows))
    # paired per-seed differences, bootstrap over seeds
    val = {(s, v, m): x for s, v, m, x in rows}
    metrics = sorted({m for _, _, m, _ in rows})
    rng = np.random.default_rng(0)
    print(f"\n{N_SEEDS} DEV control seeds; paired per-seed diffs, bootstrap 95% CI over seeds")
    print(f"{'metric':<22}{'real':>8}{'shuf':>8}{'rand':>8}   {'real-shuf (CI)':<26}{'real-rand (CI)':<26}both")
    for m in metrics:
        a = {v: np.array([val[(s, v, m)] for s in SEEDS]) for v in VARIANTS}
        cis = []
        for other in ("rewired", "random"):
            d = a["connectome"] - a[other]
            b = [d[rng.integers(0, len(d), len(d))].mean() for _ in range(5000)]
            cis.append((d.mean(), *np.percentile(b, [2.5, 97.5])))
        good = "decoy_appr" in m or "conf" in m  # lower is better there
        beats = all((hi < 0) if good else (lo > 0) for _, lo, hi in cis)
        print(f"{m:<22}{a['connectome'].mean():>8.3f}{a['rewired'].mean():>8.3f}{a['random'].mean():>8.3f}   "
              + "".join(f"{d:+.3f} ({lo:+.3f},{hi:+.3f})".ljust(26) for d, lo, hi in cis) + ("YES" if beats else ""))
    print(f"\n{time.time() - t0:.0f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
