"""Tables for the g2 audit, from g2audit_trials.csv and g2audit_diag.jsonl (no model runs).

Run: cd flybrain && uv run python demos/fly-nose/results/hill-climb/g2audit/analyse.py
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
BASE = ("connectome", "rewired", "random", "glom_shuffle")


def paired(diff: np.ndarray) -> str:
    rng = np.random.default_rng(0)
    b = [diff[rng.integers(0, len(diff), len(diff))].mean() for _ in range(5000)]
    lo, hi = np.percentile(b, [2.5, 97.5])
    return f"{100 * diff.mean():+.1f} ({100 * lo:+.1f},{100 * hi:+.1f})"


def main() -> None:
    d = pd.read_csv(HERE / "g2audit_trials.csv")
    print(f"{d.seed.nunique()} seeds, {len(d)} trial rows\n")
    print("## Recognition, top-1 (per seed means; paired per seed, bootstrap 95%, pp)\n")
    print("| config | scope | real | shuffled | random | glom_shuffle | real-shuf | real-rand | real-glom | glom-shuf |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for cfg in ("none", "none+recal", "a", "a+recal", "abcd", "abcd+recal"):
        for scope in ("rec_hi", "rec_lo", "pooled"):
            x = d[(d.config == cfg) & d.variant.isin(BASE)]
            x = x if scope == "pooled" else x[x.regime == scope]
            acc = x.groupby(["variant", "seed"]).correct.mean().unstack(0)
            cells = " | ".join(f"{acc[v].mean():.3f}" for v in BASE)
            diffs = " | ".join(paired((acc[a] - acc[b]).values) for a, b in (
                ("connectome", "rewired"), ("connectome", "random"), ("connectome", "glom_shuffle"), ("glom_shuffle", "rewired")))
            print(f"| {cfg} | {scope} | {cells} | {diffs} |")
    hyb = sorted(set(d.variant) - set(BASE))
    if hyb:
        print("\n## Hybrids, pooled top-1 (pp vs real and vs glom_shuffle)\n")
        print("| config | variant | pooled | minus real | minus glom_shuffle |")
        print("|---|---|---|---|---|")
        for cfg in ("a", "abcd"):
            acc = d[d.config == cfg].groupby(["variant", "seed"]).correct.mean().unstack(0)
            for v in (*BASE, *hyb):
                print(f"| {cfg} | {v} | {acc[v].mean():.3f} | {paired((acc[v] - acc['connectome']).values)} | "
                      f"{paired((acc[v] - acc['glom_shuffle']).values)} |")
    rows = [json.loads(line) for line in open(HERE / "g2audit_diag.jsonl")]
    flat = []
    for r in rows:
        cal = r.pop("cal")
        g = cal.get("gain", {})
        flat.append({**r, "cal_kc_frac": cal.get("kc_active_fraction"), "pn_ref": cal.get("pn_ref"),
                     "theta_kc": cal.get("theta_kc"), **{f"gain_{k}": v for k, v in g.items()}})
    q = pd.DataFrame(flat)
    q = q[q.variant.isin(BASE)]
    cols = ["cal_kc_frac", "test_kc_frac", "test_kc_none", "test_pn_ratio", "test_at_cap", "test_pn_sat",
            "test_cos", "test_pn_cos", "pn_ref", "theta_kc", "gain_PN", "gain_LN", "gain_KC", "gain_APL", "gain_MBON"]
    print("\n## Calibration and test-time state (mean over seeds)\n")
    print("| config | variant | " + " | ".join(cols) + " |")
    print("|---|---|" + "---|" * len(cols))
    for cfg in ("none", "none+recal", "a", "a+recal", "abcd", "abcd+recal"):
        for v in BASE:
            m = q[(q.config == cfg) & (q.variant == v)][cols].mean()
            print(f"| {cfg} | {v} | " + " | ".join("" if np.isnan(m[c]) else f"{m[c]:.3g}" for c in cols) + " |")
    print("\ntest_kc_frac: fraction of KCs active per candidate advert; test_kc_none: adverts with no "
          "active KC; test_pn_ratio: total PN rate / pn_ref; test_at_cap: adverts whose normalisation "
          "scale is at its cap; test_cos / test_pn_cos: mean cosine between the 10 candidates of a trial "
          "in the KC code / the PN rates (1 = all candidates look the same).")


if __name__ == "__main__":
    main()
