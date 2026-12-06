"""Lane 1 audit of the g2 replication (DEV only, control seeds 61080-61099).

For configs none / a (per-neuron fractional input scaling) / abcd (g2's four changes) and wirings
connectome / rewired / random / glom_shuffle, per seed:
  - recognition on the usual trials (rec_hi offsets 0-39, rec_lo 50-89), one row per trial;
  - diagnostics: the calibration result, and the same quantities measured at TEST time on the
    800 candidate adverts of those trials (KC active fraction, stimuli with no active KC, PN total
    against pn_ref, how often the normalisation scale sits at its cap, PN saturation, how alike
    the 10 candidates of a trial look in the KC code);
  - "+recal": the same nose after pn_ref and the KC threshold are set again on test-like stimuli
    (the 100 candidate adverts of trial offsets 90-99, which no test uses), then recognition
    again. Same routine for every wiring. This asks whether a control's failure is a calibration
    that does not carry over to the test stimuli.
With --hybrids also the one-block hybrids of lane1-audit/hybrids.py under a and abcd (no recal).

Run: cd flybrain && OPENBLAS_NUM_THREADS=1 uv run python demos/fly-nose/results/hill-climb/g2audit/g2audit.py [--workers N] [--hybrids] [--seeds 61080 61081]
Writes g2audit_trials.csv and g2audit_diag.jsonl next to this file (suffix _smoke with --seeds).
"""

from __future__ import annotations

import argparse
import csv
import json
import multiprocessing as mp
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lane1-audit"))
import hybrids as H  # noqa: E402

from fly_nose import model as M  # noqa: E402
from fly_nose import recognition as R  # noqa: E402
from fly_nose.encoder import Advert  # noqa: E402
from fly_nose.model import FlyNose  # noqa: E402

SEEDS = tuple(range(61080, 61100))
A = {"frac_in": True}
ABCD = {"frac_in": True, "split_norm": True, "calib_order": True, "readout": True}
CONFIGS = {"none": None, "a": A, "abcd": ABCD}
VARIANTS = ("connectome", "rewired", "random", "glom_shuffle")
HYBRIDS = ("shuf_rest", "shuf_ln", "shuf_pn_kc", "shuf_other", "real_ln", "real_pn_kc")
REGIMES = (("rec_hi", 0.3, 0.2, 0), ("rec_lo", 0.1, 0.05, 50))
N_REC = 40


def trial_base(seed: int) -> int:
    assert 61000 <= seed <= 61099
    return 610000 + (seed - 61000) * 100


def cand_batch(tr: dict) -> list[list[Advert]]:
    return [[Advert(R.tokens(a), r)] for a, r, _ in tr["cands"]]


def recognise(nose: FlyNose, seed: int, cfg: str, v: str) -> list[dict]:
    rows = []
    for reg, pd, pc, off in REGIMES:
        R.P_DROP, R.P_CHANGE = pd, pc
        for i in range(N_REC):
            ts = trial_base(seed) + off + i
            rows.append(dict(config=cfg, seed=seed, variant=v, regime=reg, trial_seed=ts,
                             correct=R.evaluate(R.make_trial(ts), "connectome", nose)["correct"]))
    return rows


def test_diag(nose: FlyNose, seed: int) -> dict:
    kc, pn = nose.idx["KC"], nose.idx["PN"]
    cap = M.NORM_MAX_SPLIT if nose.g2["split_norm"] else M.NORM_MAX
    out: dict[str, list] = {k: [] for k in ("kc_frac", "kc_none", "pn_ratio", "at_cap", "pn_sat", "cos", "pn_cos")}
    for _, pd, pc, off in REGIMES:
        R.P_DROP, R.P_CHANGE = pd, pc
        for i in range(N_REC):
            batch = cand_batch(R.make_trial(trial_base(seed) + off + i))
            r, pre = nose._run(nose._drive(batch))
            act = nose._kc_active(r, pre)
            sig = (nose._kc_signal(pre) if nose.g2["readout"] else act).astype(np.float64)
            total = r[pn].sum(0)
            out["kc_frac"] += act.mean(0).tolist()
            out["kc_none"] += (act.sum(0) == 0).tolist()
            out["pn_ratio"] += (total / nose.pn_ref).tolist()
            out["at_cap"] += (nose.pn_ref / np.maximum(total, 1e-6) >= cap).tolist()
            out["pn_sat"] += (r[pn] >= M.RATE_MAX - 1e-6).mean(0).tolist()
            for key, x in (("cos", sig), ("pn_cos", r[pn].astype(np.float64))):
                nrm = np.linalg.norm(x, axis=0)
                c = (x.T @ x) / np.maximum(np.outer(nrm, nrm), 1e-12)
                out[key].append(float(c[np.triu_indices(len(batch), 1)].mean()))
    return {f"test_{k}": float(np.mean(v)) for k, v in out.items()}


def recal(nose: FlyNose, seed: int) -> None:
    """pn_ref and KC threshold again, on test-like stimuli no test uses (trial offsets 90-99)."""
    R.P_DROP, R.P_CHANGE = 0.3, 0.2
    batch = [b for k in range(90, 100) for b in cand_batch(R.make_trial(trial_base(seed) + k))]
    drive = nose._drive(batch)
    for _ in range(2):  # pn_ref moves the KC input, the threshold follows; twice to settle
        r, _ = nose._run(drive)
        nose.pn_ref = float(r[nose.idx["PN"]].sum(0).mean())
        nose._set_theta(drive)


def run(task):
    cfg, seed, v = task
    pack = H.load_hybrid(v, seed) if v in HYBRIDS else M.load_variant(v, seed)
    nose = FlyNose(pack, seed, g2=CONFIGS[cfg])
    rows = recognise(nose, seed, cfg, v)
    diag = [dict(config=cfg, seed=seed, variant=v, cal=nose.calibration, **test_diag(nose, seed))]
    if v not in HYBRIDS:
        recal(nose, seed)
        rows += recognise(nose, seed, cfg + "+recal", v)
        diag.append(dict(config=cfg + "+recal", seed=seed, variant=v,
                         cal=dict(pn_ref=nose.pn_ref, theta_kc=float(nose.theta[nose.idx["KC"][0]])),
                         **test_diag(nose, seed)))
    return rows, diag


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--hybrids", action="store_true")
    ap.add_argument("--seeds", type=int, nargs="*")
    args = ap.parse_args(argv)
    seeds = tuple(args.seeds) if args.seeds else SEEDS
    tag = "_smoke" if args.seeds else ""
    tasks = [(c, s, v) for c in CONFIGS for s in seeds for v in VARIANTS]
    if args.hybrids:
        tasks += [(c, s, v) for c in ("a", "abcd") for s in seeds for v in HYBRIDS]
    rows, diag = [], []
    with mp.Pool(args.workers) as pool:
        for r, d in pool.imap_unordered(run, tasks):
            rows += r
            diag += d
    with open(HERE / f"g2audit_trials{tag}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(sorted(rows, key=lambda r: (r["config"], r["seed"], r["variant"], r["trial_seed"])))
    with open(HERE / f"g2audit_diag{tag}.jsonl", "w") as f:
        for d in sorted(diag, key=lambda r: (r["config"], r["seed"], r["variant"])):
            f.write(json.dumps(d) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
