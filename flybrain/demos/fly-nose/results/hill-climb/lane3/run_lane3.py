"""Hill-climb lane 3 (DEV only): model fixes (a) split APL from PN normalisation, (b) ORN encodings.

DEV seeds only: control seeds 61000-61099, trial seeds 610000-619999 (docs/research/hill-climb/SEEDS.md).
Usage: OPENBLAS_NUM_THREADS=2 uv run python run_lane3.py CONFIG SEED [SEED ...] -> jsonl rows on stdout.
"""

from __future__ import annotations

import json
import sys

import numpy as np

from fly_nose import recognition as R
from fly_nose.encoder import Advert
from fly_nose.model import FlyNose, load_variant
from fly_nose.selftest import _device

CONFIGS = {
    "base": {},
    "split_apl": {"split_apl": True},
    "orn_norm": {"encoding": "orn_norm"},
    "orn_noise": {"encoding": "orn_noise", "rssi_sd_db": 6.0, "p_detect": 0.7},
    "split+orn_noise": {"split_apl": True, "encoding": "orn_noise", "rssi_sd_db": 6.0, "p_detect": 0.7},
}
VARIANTS = ("connectome", "rewired", "random")
N_TGT, N_DEC, N_REC = 5, 20, 40


def trial_base(seed: int) -> int:
    assert 61000 <= seed <= 61099
    return 610000 + (seed - 61000) * 100  # 100 trial seeds per control seed, all in 610000-619999


def selftest(nose: FlyNose, seed: int) -> dict:
    rng = np.random.default_rng(trial_base(seed))
    decoys = [_device(rng) for _ in range(N_DEC)]
    tdr, tdr_hi, dec = [], [], []
    for _ in range(N_TGT):
        t = _device(rng, "mfr:004c")
        nose.learn([Advert(t, -60.0)])
        ts = nose.sniff([Advert(t, -60.0)]).approach
        tl = nose.sniff([Advert(t, -70.0)]).approach
        d = np.mean([s.approach for s in nose.sniff_many([[Advert(x, -60.0)] for x in decoys])])
        dh = np.mean([s.approach for s in nose.sniff_many([[Advert(x, -50.0)] for x in decoys])])
        tdr.append(ts / d if d > 0 else 10.0)
        tdr_hi.append(tl / dh if dh > 0 else 10.0)
        dec.append(d)
    return dict(tdr=float(np.mean(tdr)), tdr_hi=float(np.mean(tdr_hi)), dec=float(np.mean(dec)))


def recog(nose: FlyNose, seed: int, p_drop: float, p_change: float, off: int) -> float:
    R.P_DROP, R.P_CHANGE = p_drop, p_change
    base = trial_base(seed) + off
    acc = [R.evaluate(R.make_trial(base + i), "connectome", nose)["correct"] for i in range(N_REC)]
    return float(np.mean(acc))


def main() -> None:
    cfg = sys.argv[1]
    for seed in map(int, sys.argv[2:]):
        for v in VARIANTS:
            lane3 = dict(CONFIGS[cfg], noise_seed=trial_base(seed) + 99)
            nose = FlyNose(load_variant(v, seed), seed, lane3=lane3)
            row = dict(config=cfg, seed=seed, variant=v, **selftest(nose, seed))
            row["rec_hi"] = recog(nose, seed, 0.3, 0.2, 0)  # recognition.py's regime
            row["rec_lo"] = recog(nose, seed, 0.1, 0.05, 50)  # lower-noise regime
            print(json.dumps(row), flush=True)


if __name__ == "__main__":
    main()
