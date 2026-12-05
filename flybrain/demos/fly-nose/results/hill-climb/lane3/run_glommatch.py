"""Hill-climb lane 3 baseline (DEV only): a plain matcher on the SAME noisy per-ORN input.

No circuit: take the per-ORN noisy drive (orn_drive_lane3, "orn_noise"), average the ORNs of each
glomerulus, then pick the candidate whose glomerulus vector is closest (cosine) to the learned one.
Also scores the token matchers (match, jaccard), which read the advert fields directly and so see
no sensor noise. Same trials as run_lane3.py / run_dose.py.
Usage: uv run python run_glommatch.py SD_DB P_DETECT SEED [SEED ...] -> jsonl rows on stdout.
"""

from __future__ import annotations

import json
import sys

import numpy as np

from fly_nose import recognition as R
from fly_nose.encoder import Advert, orn_drive_lane3
from fly_nose.model import FlyNose, load_variant

from run_lane3 import N_REC, trial_base


def glom_vec(nose: FlyNose, adv: Advert, rng, sd: float, p: float) -> np.ndarray:
    n_g = len(nose.glomeruli)
    d = orn_drive_lane3([adv], nose.orn_glom, n_g, "orn_noise", rng, rssi_sd_db=sd, p_detect=p)
    ok = nose.orn_glom >= 0
    tot = np.bincount(nose.orn_glom[ok], weights=d[ok], minlength=n_g)
    return tot / np.maximum(np.bincount(nose.orn_glom[ok], minlength=n_g), 1)


def cos(a: np.ndarray, b: np.ndarray) -> float:
    n = np.linalg.norm(a) * np.linalg.norm(b)
    return float(a @ b / n) if n > 0 else 0.0


def recog(nose: FlyNose, seed: int, rng, sd: float, p: float, p_drop: float, p_change: float, off: int) -> dict:
    R.P_DROP, R.P_CHANGE = p_drop, p_change
    out = {"glom_cos": [], "match": [], "jaccard": []}
    for i in range(N_REC):
        tr = R.make_trial(trial_base(seed) + off + i)
        t_idx = next(k for k, c in enumerate(tr["cands"]) if c[2] == "target")
        learn = glom_vec(nose, Advert(R.tokens(tr["learn"]), R.LEARN_RSSI), rng, sd, p)
        scores = np.array([cos(learn, glom_vec(nose, Advert(R.tokens(a), r), rng, sd, p)) for a, r, _ in tr["cands"]])
        out["glom_cos"].append(int(R.pick(scores, tr["tie_rng_seed"]) == t_idx))
        for m in ("match", "jaccard"):
            out[m].append(R.evaluate(tr, m, None)["correct"])
    return {k: float(np.mean(v)) for k, v in out.items()}


def main() -> None:
    sd, p = float(sys.argv[1]), float(sys.argv[2])
    for seed in map(int, sys.argv[3:]):
        nose = FlyNose(load_variant("connectome", seed), seed)  # only for the ORN -> glomerulus labels
        rng = np.random.default_rng(trial_base(seed) + 99)
        hi = recog(nose, seed, rng, sd, p, 0.3, 0.2, 0)
        lo = recog(nose, seed, rng, sd, p, 0.1, 0.05, 50)
        for m in hi:
            print(json.dumps(dict(sd=sd, p=p, seed=seed, method=m, rec_hi=hi[m], rec_lo=lo[m])), flush=True)


if __name__ == "__main__":
    main()
