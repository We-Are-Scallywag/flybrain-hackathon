"""Hill-climb lane 3 dose-response (DEV only): recognition advantage vs per-ORN noise level.

Same model, trials and seeds rule as run_lane3.py; only the per-ORN noise level changes.
Usage: OPENBLAS_NUM_THREADS=1 uv run python run_dose.py SD_DB P_DETECT SEED [SEED ...] -> jsonl rows.
"""

from __future__ import annotations

import json
import sys

from fly_nose.model import FlyNose, load_variant

from run_lane3 import VARIANTS, recog, selftest, trial_base


def main() -> None:
    sd, p = float(sys.argv[1]), float(sys.argv[2])
    cfg = {"split_apl": True, "encoding": "orn_noise", "rssi_sd_db": sd, "p_detect": p}
    for seed in map(int, sys.argv[3:]):
        for v in VARIANTS:
            nose = FlyNose(load_variant(v, seed), seed, lane3=dict(cfg, noise_seed=trial_base(seed) + 99))
            row = dict(config=f"split+orn_noise sd={sd} p={p}", sd=sd, p=p, seed=seed, variant=v, **selftest(nose, seed))
            row["rec_hi"] = recog(nose, seed, 0.3, 0.2, 0)
            row["rec_lo"] = recog(nose, seed, 0.1, 0.05, 50)
            print(json.dumps(row), flush=True)


if __name__ == "__main__":
    main()
