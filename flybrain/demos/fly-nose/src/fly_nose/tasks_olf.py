"""Hill-climb lane 4: olfactory tasks the circuit is built for (DEV seeds only).

Three tasks, one pre-declared metric each (ROC AUC of `approach`, target-present vs absent):
  T1 fine discrimination: target vs decoys sharing k of 5 fields (k = 1..4; primary k = 3).
  T2 mixture: target + a louder decoy in one window vs two non-targets (primary decoy +10 dB).
  T3 background: crowd of 8 unrelated devices, score = approach(crowd+X) - approach(crowd),
     X = target vs X = another new device (primary crowd 8).
Baseline for each: Jaccard overlap of the window's token set with the target's token set
(same differencing in T3). Same inputs for every variant: trial rng depends on the trial seed only.
"""

from __future__ import annotations

import argparse
import json
import sys
import time

import numpy as np

from .encoder import Advert
from .model import FlyNose, load_variant

VARIANTS = ("connectome", "rewired", "random")
FIELDS = ("mfr", "model", "uuid", "name", "svc")
N_TARGETS = 8
N_PER = 12  # presentations per class per target per condition
K_SHARED = (1, 2, 3, 4)
MIX_DB = (0.0, 10.0, 20.0)
CROWD_N = (4, 8)


def _tok(rng, f):
    return f"{f}:{rng.integers(1 << 40):x}"


def _device(rng):
    return tuple(_tok(rng, f) for f in FIELDS)


def _drop_one(rng, dev):
    """A partial advert: one field missing (adverts rarely carry every field)."""
    i = int(rng.integers(len(dev)))
    return dev[:i] + dev[i + 1 :]


def _share(rng, target, k):
    keep = set(rng.choice(len(FIELDS), size=k, replace=False).tolist())
    return tuple(t if i in keep else _tok(rng, FIELDS[i]) for i, t in enumerate(target))


def _jacc(window, target):
    w = {t for a in window for t in a.tokens}
    s = set(target)
    return len(w & s) / len(w | s) if w | s else 0.0


def auc(pos, neg) -> float:
    pos, neg = np.asarray(pos, float), np.asarray(neg, float)
    gt = (pos[:, None] > neg[None, :]).mean()
    eq = (pos[:, None] == neg[None, :]).mean()
    return float(gt + 0.5 * eq)


def make_trials(trial_seed: int) -> list[dict]:
    """All windows, independent of the variant. Each item: target, condition, pos/neg windows."""
    rng = np.random.default_rng(trial_seed)
    out = []
    jit = lambda: float(-60 + rng.normal(0, 3))
    for _ in range(N_TARGETS):
        target = _device(rng)
        item = {"target": target, "conds": {}}
        for k in K_SHARED:
            pos = [[Advert(_drop_one(rng, target), jit())] for _ in range(N_PER)]
            neg = [[Advert(_drop_one(rng, _share(rng, target, k)), jit())] for _ in range(N_PER)]
            item["conds"][f"T1_k{k}"] = (pos, neg, None)
        for db in MIX_DB:
            pos, neg = [], []
            for _ in range(N_PER):
                dec = Advert(_drop_one(rng, _device(rng)), jit() + db)
                pos.append([Advert(_drop_one(rng, target), jit()), dec])
                dec2 = Advert(_drop_one(rng, _device(rng)), jit() + db)
                neg.append([Advert(_drop_one(rng, _device(rng)), jit()), dec2])
            item["conds"][f"T2_db{int(db)}"] = (pos, neg, None)
        for n in CROWD_N:
            pos, neg, base_p, base_n = [], [], [], []
            for _ in range(N_PER):
                for lst, blst, is_t in ((pos, base_p, True), (neg, base_n, False)):
                    crowd = [
                        Advert(_drop_one(rng, _device(rng)), float(rng.uniform(-85, -55)))
                        for _ in range(n)
                    ]
                    x = target if is_t else _device(rng)
                    blst.append(crowd)
                    lst.append(crowd + [Advert(_drop_one(rng, x), jit())])
            item["conds"][f"T3_n{n}"] = (pos, neg, (base_p, base_n))
        out.append(item)
    return out


def score(nose: FlyNose | None, trials: list[dict]) -> dict[str, float]:
    """Mean AUC over targets per condition. nose=None -> Jaccard baseline."""
    res: dict[str, list[float]] = {}
    for item in trials:
        tgt = item["target"]
        if nose is not None:
            nose.learn([Advert(tgt, -60.0)])
        for cond, (pos, neg, base) in item["conds"].items():
            windows = pos + neg + (base[0] + base[1] if base else [])
            if nose is None:
                s = np.array([_jacc(w, tgt) for w in windows])
            else:
                s = np.array([x.approach for x in nose.sniff_many(windows)])
            m = len(pos)
            sp, sn = s[:m], s[m : 2 * m]
            if base:
                sp, sn = sp - s[2 * m : 3 * m], sn - s[3 * m : 4 * m]
            res.setdefault(cond, []).append(auc(sp, sn))
    return {k: float(np.mean(v)) for k, v in res.items()}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, nargs="+", default=list(range(61000, 61020)))
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    for s in a.seeds:
        assert 61000 <= s <= 61099, "DEV control seeds only"
    with open(a.out, "a") as fh:
        for s in a.seeds:
            trial_seed = 610000 + (s - 61000) * 100 + 40  # DEV trial pool, distinct per seed
            assert 610000 <= trial_seed <= 619999
            trials = make_trials(trial_seed)
            row = {"seed": s, "trial_seed": trial_seed, "jaccard": score(None, trials)}
            for v in VARIANTS:
                t0 = time.time()
                row[v] = score(FlyNose(load_variant(v, s), s), trials)
                row[f"t_{v}"] = round(time.time() - t0, 1)
            fh.write(json.dumps(row) + "\n")
            fh.flush()
            print(json.dumps(row), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
