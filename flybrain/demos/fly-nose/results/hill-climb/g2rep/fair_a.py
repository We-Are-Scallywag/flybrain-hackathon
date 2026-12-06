"""What per-neuron input scaling (g2's change a) does to the real matrix and to the controls.

Matrix statistics only, no model run. DEV control seeds only (61000-61099).
Usage (from flybrain/): uv run python demos/fly-nose/results/hill-climb/g2rep/fair_a.py SEED [SEED ...]
One jsonl row per (seed, variant) on stdout.
"""

from __future__ import annotations

import json
import sys

import numpy as np

from fly_nose.build import ROLES
from fly_nose.model import load_variant

VARIANTS = ("connectome", "rewired", "random")


def dist(x: np.ndarray) -> dict:
    pos = x[x > 0]
    if pos.size == 0:
        return dict(n=int(x.size), zero=int(x.size))
    return dict(
        n=int(x.size),
        zero=int((x == 0).sum()),
        mean=float(pos.mean()),
        median=float(np.median(pos)),
        cv=float(pos.std() / pos.mean()),
        min=float(pos.min()),
        max=float(pos.max()),
    )


def stats(variant: str, seed: int) -> dict:
    pack = load_variant(variant, seed)
    role = np.array(pack.metadata["role"])
    glom = np.array(pack.metadata["glomerulus"])
    A = np.abs(pack.W).astype(np.float64)
    tot = A.sum(1, keepdims=True)
    N = np.divide(A, tot, out=np.zeros_like(A), where=tot > 0)  # after change (a)
    idx = {r: np.flatnonzero(role == r) for r in ROLES}
    out: dict = dict(seed=seed, variant=variant)
    out["row_sum"] = {r: dist(tot[idx[r], 0]) for r in ROLES}
    # block totals: raw synapses, and after (a) as the mean share of a post neuron's input
    blocks = {}
    for pre in ROLES:
        for post in ROLES:
            b = A[np.ix_(idx[post], idx[pre])]
            if b.any():
                n = N[np.ix_(idx[post], idx[pre])]
                has_in = (tot[idx[post], 0] > 0).sum()
                blocks[f"{pre}->{post}"] = dict(
                    raw=float(b.sum()), share=float(n.sum() / max(has_in, 1))
                )
    out["blocks"] = blocks
    # per-glomerulus output of the ORNs onto PNs (the channel gain the encoder sees)
    orn, pn = idx["ORN"], idx["PN"]
    gl = sorted({g for g in glom[orn] if g})
    raw_g, norm_g = [], []
    for g in gl:
        cols = orn[glom[orn] == g]
        raw_g.append(A[np.ix_(pn, cols)].sum())
        norm_g.append(N[np.ix_(pn, cols)].sum())
    raw_g, norm_g = np.array(raw_g), np.array(norm_g)
    out["glom_gain_raw"] = dist(raw_g)
    out["glom_gain_norm"] = dist(norm_g)
    # per PN: how much of its ORN input comes from one glomerulus, and ORN share of all input
    onehot = np.stack([(glom[orn] == g) for g in gl]).astype(np.float64)  # (n_glom, n_orn)
    by_g = A[np.ix_(pn, orn)] @ onehot.T  # (n_pn, n_glom)
    orn_in = by_g.sum(1)
    has = orn_in > 0
    out["pn_with_orn_input"] = int(has.sum())
    out["pn_purity_mean"] = float((by_g[has].max(1) / orn_in[has]).mean())
    out["pn_orn_in"] = dist(orn_in)
    out["pn_orn_share_norm"] = float(N[np.ix_(pn, orn)].sum(1)[has].mean())
    # PN drive for a unit odor on one glomerulus: total over PNs, raw and after (a)
    out["pn_n_glom_eff"] = float(
        ((by_g[has].sum(1) ** 2) / np.maximum((by_g[has] ** 2).sum(1), 1e-12)).mean()
    )
    # KC rows: PN share of input, number of PN partners
    kc = idx["KC"]
    kc_tot = tot[kc, 0]
    ok = kc_tot > 0
    out["kc_pn_share"] = float((A[np.ix_(kc, pn)].sum(1)[ok] / kc_tot[ok]).mean())
    out["kc_pn_in"] = dist(A[np.ix_(kc, pn)].sum(1))
    out["kc_apl_in"] = dist(A[np.ix_(kc, idx["APL"])].sum(1))
    out["kc_orn_in_pairs"] = int(np.count_nonzero(A[np.ix_(kc, orn)]))
    return out


def main() -> None:
    for seed in map(int, sys.argv[1:]):
        assert 61000 <= seed <= 61099
        for v in VARIANTS:
            print(json.dumps(stats(v, seed)), flush=True)


if __name__ == "__main__":
    main()
