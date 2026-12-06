"""Where do different odors start to look alike? Mean pairwise cosine between the responses to
20 unrelated devices, at the PN layer and at the KC layer, per config and wiring (DEV only).

Usage (from flybrain/): uv run python demos/fly-nose/results/hill-climb/g2rep/diag_sim.py CONFIG SEED [SEED ...]
"""

from __future__ import annotations

import json
import sys

import numpy as np
from run_g2rep import N_DEC, VARIANTS, make_nose, trial_base

from fly_nose.encoder import Advert
from fly_nose.selftest import _device


def mean_cos(x: np.ndarray) -> float:
    """Mean cosine over pairs of columns of x (n_units, n_odors); all-zero columns count as 0."""
    x = x.astype(np.float64)
    norm = np.linalg.norm(x, axis=0)
    u = np.divide(x, norm, out=np.zeros_like(x), where=norm > 0)
    c = u.T @ u
    iu = np.triu_indices(c.shape[0], 1)
    return float(c[iu].mean())


def main() -> None:
    cfg = sys.argv[1]
    for seed in map(int, sys.argv[2:]):
        rng = np.random.default_rng(trial_base(seed))
        decoys = [_device(rng) for _ in range(N_DEC)]  # the self-test's decoys
        for v in VARIANTS:
            nose = make_nose(cfg, v, seed)
            drive = nose._drive([[Advert(x, -60.0)] for x in decoys])
            r, pre = nose._run(drive)
            kc, pn = nose.idx["KC"], nose.idx["PN"]
            sig = nose._kc_signal(pre) if nose.g2["readout"] else (r[kc] > 0)
            g = np.stack([drive[nose.orn_glom == i].mean(0) for i in range(len(nose.glomeruli))])
            row = dict(
                config=cfg,
                seed=seed,
                variant=v,
                glom_cos=mean_cos(g),  # the input itself: glomerulus drive
                pn_cos=mean_cos(r[pn]),
                kc_cos=mean_cos(sig),
                pn_active=float((r[pn] > 1e-3).mean()),
                pn_total_cv=float(r[pn].sum(0).std() / r[pn].sum(0).mean()),
            )
            print(json.dumps(row), flush=True)


if __name__ == "__main__":
    main()
