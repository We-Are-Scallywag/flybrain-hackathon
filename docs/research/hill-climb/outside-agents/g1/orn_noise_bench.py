"""Per-ORN independent noise recognition benchmark (tests ORN->PN glomerular convergence).

Unmodified FlyNose and calibration for connectome, rewired, and random; all variants receive
the exact same per-ORN noisy drive: max(0, drive + N(0, sigma)) on both learn and test sniffs.
"""

from __future__ import annotations

import argparse
import sys
import time

import numpy as np

from .encoder import Advert
from .model import FlyNose, load_variant
from .recognition import pick

VARIANTS = ("connectome", "rewired", "random")
K = 10


def _dev(rng: np.random.Generator, mfr: str | None = None) -> tuple[str, ...]:
    return (
        mfr or f"mfr:{rng.integers(1 << 16):04x}",
        f"uuid:{rng.integers(1 << 62):x}",
        f"name:{rng.integers(1 << 40):x}",
    )


def _eval_batch(
    nose: FlyNose,
    learn_drives: np.ndarray,
    cand_drives: np.ndarray,
    t_idxs: np.ndarray,
    tie_seeds: list,
) -> tuple[np.ndarray, np.ndarray]:
    n = learn_drives.shape[1]
    r_l, _ = nose._run(learn_drives.astype(np.float32))
    pats = r_l[nose.idx["KC"]] > 0
    kc_c = np.zeros((len(nose.idx["KC"]), cand_drives.shape[1]), dtype=bool)
    for i in range(0, cand_drives.shape[1], 200):
        r_c, _ = nose._run(cand_drives[:, i : i + 200].astype(np.float32))
        kc_c[:, i : i + 200] = r_c[nose.idx["KC"]] > 0
    w = nose.kc_weight[:, None]
    corr = np.zeros(n, dtype=int)
    margins = np.zeros(n, dtype=float)
    for t in range(n):
        pat = pats[:, t]
        c_kc = kc_c[:, t * K : (t + 1) * K]
        ov = (w * (c_kc & pat[:, None])).sum(0)
        nm = np.sqrt((w * c_kc).sum(0) * (nose.kc_weight * pat).sum())
        sc = np.divide(ov, nm, out=np.zeros_like(ov), where=nm > 0)
        p = pick(sc, tie_seeds[t])
        ti = t_idxs[t]
        corr[t] = int(p == ti)
        margins[t] = float(sc[ti] - np.delete(sc, ti).max())
    return corr, margins


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="fly-nose-orn-noise", description=__doc__)
    ap.add_argument("--seeds", type=int, nargs="+", default=[61000, 61001, 61002])
    ap.add_argument("--trials", type=int, default=100)
    ap.add_argument("--sigma", type=float, default=1.0)
    ap.add_argument("--target-rssi", type=float, default=-60.0)
    ap.add_argument("--decoy-rssi", type=float, default=-60.0)
    ap.add_argument("--trial-base", type=int, default=619000)
    ap.add_argument("--noise-base", type=int, default=619500)
    a = ap.parse_args(argv)
    t0 = time.time()
    res_c: dict[str, list[np.ndarray]] = {v: [] for v in VARIANTS}
    res_m: dict[str, list[np.ndarray]] = {v: [] for v in VARIANTS}

    for si, ns in enumerate(a.seeds):
        base = a.trial_base + si * a.trials
        trials = []
        for i in range(a.trials):
            rng = np.random.default_rng(base + i)
            tgt = _dev(rng, "mfr:004c")
            decs = [_dev(rng, "mfr:004c") for _ in range(3)] + [_dev(rng) for _ in range(6)]
            cands = [(tgt, a.target_rssi)] + [(d, a.decoy_rssi) for d in decs]
            order = rng.permutation(K)
            cands = [cands[j] for j in order]
            ti = int(np.flatnonzero(order == 0)[0])
            trials.append((tgt, cands, ti, [base + i, 99]))

        nrng = np.random.default_rng(a.noise_base + si)
        zl = zc = None

        for v in VARIANTS:
            nose = FlyNose(load_variant(v, ns), ns)
            if zl is None:
                n_orn = len(nose.idx["ORN"])
                zl = nrng.normal(0.0, a.sigma, (n_orn, a.trials)).astype(np.float32)
                zc = nrng.normal(0.0, a.sigma, (n_orn, a.trials * K)).astype(np.float32)
            ld = nose._drive([[Advert(tr[0], -60.0)] for tr in trials])
            cd = nose._drive([[Advert(c, r)] for tr in trials for c, r in tr[1]])
            ti = np.array([tr[2] for tr in trials])
            ts = [tr[3] for tr in trials]
            c, m = _eval_batch(nose, np.maximum(0.0, ld + zl), np.maximum(0.0, cd + zc), ti, ts)
            res_c[v].append(c)
            res_m[v].append(m)
            print(f"seed {ns} {v:<10}: top1={100 * c.mean():5.1f}% margin={m.mean():+.3f} ({time.time() - t0:.1f}s)", flush=True)

    brng = np.random.default_rng(0)
    ca = {v: np.concatenate(res_c[v]) for v in VARIANTS}
    print(f"\nPooled ({len(ca['connectome'])} trials, sigma={a.sigma}, tgt={a.target_rssi}, dec={a.decoy_rssi} dBm):")
    for v in VARIANTS:
        print(f"  {v:<11}: {100 * ca[v].mean():5.1f}% (margin {np.concatenate(res_m[v]).mean():+.3f})")
    for other in ("rewired", "random"):
        d = ca["connectome"] - ca[other]
        bs = [d[brng.integers(0, len(d), len(d))].mean() for _ in range(5000)]
        lo, hi = np.percentile(bs, [2.5, 97.5])
        print(f"  connectome - {other:<7}: {100 * d.mean():+5.1f} pp (95% CI {100 * lo:+.1f} to {100 * hi:+.1f})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
