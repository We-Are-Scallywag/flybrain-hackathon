"""Hill-climb g2 replication (DEV only): outside agent g2's four model changes, ablated, plus
fairness variants of the input scaling and the LN sign / LN->ORN fix.

DEV seeds only: control seeds 61000-61099, trial seeds 610000-619999
(docs/research/hill-climb/SEEDS.md). Same structure as lane3/run_lane3.py.

Usage (from flybrain/):
  uv run python demos/fly-nose/results/hill-climb/g2rep/run_g2rep.py CONFIG SEED [SEED ...]
  uv run python .../run_g2rep.py ref SEED [SEED ...]        token matchers on the same trials
  uv run python .../run_g2rep.py digest CONFIG|plain SEED   sha256 of the model's outputs
jsonl rows on stdout.
"""

from __future__ import annotations

import hashlib
import json
import sys

import numpy as np

from fly_nose import recognition as R
from fly_nose.encoder import Advert
from fly_nose.model import FlyNose, load_variant
from fly_nose.selftest import RSSI_SWEEP, _device

A, B, C, D = (
    {"frac_in": True},
    {"split_norm": True},
    {"calib_order": True},
    {"readout": True},
)
BCD = {**B, **C, **D}
ABCD = {**A, **BCD}
ORN = {"ln_orn": True}
# name -> (g2 flags for FlyNose, ln_sign rule for load_variant)
CONFIGS: dict[str, tuple[dict | None, str | None]] = {
    # g2's changes, one at a time and together
    "none": (None, None),
    "a": (A, None),
    "b": (B, None),
    "c": (C, None),
    "d": (D, None),
    "bcd": (BCD, None),
    "abcd": (ABCD, None),  # g2's final model.py
    # fairness variants of (a)
    "a_role": ({"frac_in": "role"}, None),
    "a_orig": ({"frac_in": "orig"}, None),
    "a_nts": ({"frac_in": "nts"}, None),
    "abcd_role": ({**BCD, "frac_in": "role"}, None),
    "abcd_orig": ({**BCD, "frac_in": "orig"}, None),
    "abcd_nts": ({**BCD, "frac_in": "nts"}, None),
    # LN fix: sign rule "known" + LN->ORN input
    "none+ln": (ORN, "known"),
    "abcd+ln": ({**ABCD, **ORN}, "known"),
    # its two parts apart, and wider sign rules
    "none+orn": (ORN, None),
    "none+known": (None, "known"),
    "none+amine": (None, "amine"),
    "none+amine+orn": (ORN, "amine"),
    "none+all+orn": (ORN, "all"),
    "abcd+orn": ({**ABCD, **ORN}, None),
    "abcd+amine+orn": ({**ABCD, **ORN}, "amine"),
    "abcd+all+orn": ({**ABCD, **ORN}, "all"),
}
VARIANTS = ("connectome", "rewired", "random")
N_TGT, N_DEC, N_REC = 5, 20, 40
REGIMES = {"hi": (0.3, 0.2, 0), "lo": (0.1, 0.05, 50)}  # P_DROP, P_CHANGE, trial offset


def trial_base(seed: int) -> int:
    assert 61000 <= seed <= 61099
    return 610000 + (seed - 61000) * 100  # 100 trial seeds per control seed, all in 610000-619999


def make_nose(cfg: str, variant: str, seed: int) -> FlyNose:
    if cfg == "plain":  # no keyword at all: runs against an unmodified model.py too
        return FlyNose(load_variant(variant, seed), seed)
    g2, ln_sign = CONFIGS[cfg]
    return FlyNose(load_variant(variant, seed, ln_sign=ln_sign), seed, g2=g2)


def selftest(nose: FlyNose, seed: int) -> dict:
    rng = np.random.default_rng(trial_base(seed))
    decoys = [_device(rng) for _ in range(N_DEC)]
    tdr, tdr_hi, dec, inv = [], [], [], []
    for _ in range(N_TGT):
        t = _device(rng, "mfr:004c")
        nose.learn([Advert(t, -60.0)])
        ts = nose.sniff([Advert(t, -60.0)]).approach
        tl = nose.sniff([Advert(t, -70.0)]).approach
        d = np.mean([s.approach for s in nose.sniff_many([[Advert(x, -60.0)] for x in decoys])])
        dh = np.mean([s.approach for s in nose.sniff_many([[Advert(x, -50.0)] for x in decoys])])
        sw = [s.approach for s in nose.sniff_many([[Advert(t, r)] for r in RSSI_SWEEP])]
        tdr.append(ts / d if d > 0 else 10.0)
        tdr_hi.append(tl / dh if dh > 0 else 10.0)
        dec.append(d)
        inv.append(min(sw) / max(sw) if max(sw) > 0 else 0.0)  # as selftest.evaluate
    # KC sparsity on the 20 decoys at -60 dBm, by both definitions
    kc = nose.idx["KC"]
    r, pre = nose._run(nose._drive([[Advert(x, -60.0)] for x in decoys]))
    return dict(
        tdr=float(np.mean(tdr)),
        tdr_hi=float(np.mean(tdr_hi)),
        dec=float(np.mean(dec)),
        inv=float(np.mean(inv)),
        stim_frac_r=float((r[kc] > 0).mean()),
        stim_frac_pre=float((pre[kc] > nose.theta[kc, None]).mean()),
    )


def trials(seed: int, regime: str) -> list[dict]:
    R.P_DROP, R.P_CHANGE, off = REGIMES[regime]
    return [R.make_trial(trial_base(seed) + off + i) for i in range(N_REC)]


def recog(nose: FlyNose | None, seed: int, regime: str, method: str = "connectome") -> dict:
    ev = [R.evaluate(t, method, nose) for t in trials(seed, regime)]
    return {
        f"rec_{regime}": float(np.mean([e["correct"] for e in ev])),
        f"mrr_{regime}": float(np.mean([e["rr"] for e in ev])),
        f"bits_{regime}": "".join(str(e["correct"]) for e in ev),  # per trial, in seed order
    }


def digest(cfg: str, seed: int) -> None:
    """sha256 over calibration and every approach score of the 80 recognition trials."""
    for v in VARIANTS:
        nose = make_nose(cfg, v, seed)
        h = hashlib.sha256()
        h.update(nose.gain.tobytes())
        h.update(nose.theta.tobytes())
        h.update(np.float64(nose.pn_ref).tobytes())
        for regime in REGIMES:
            for t in trials(seed, regime):
                nose.learn([Advert(R.tokens(t["learn"]), R.LEARN_RSSI)])
                sm = nose.sniff_many([[Advert(R.tokens(a), r)] for a, r, _ in t["cands"]])
                h.update(np.array([s.approach for s in sm], dtype=np.float64).tobytes())
                h.update(np.stack([s.kc_active for s in sm]).astype(np.uint8).tobytes())
        print(json.dumps(dict(config=cfg, seed=seed, variant=v, sha256=h.hexdigest())), flush=True)


def main() -> None:
    cfg = sys.argv[1]
    if cfg == "digest":
        digest(sys.argv[2], int(sys.argv[3]))
        return
    for seed in map(int, sys.argv[2:]):
        if cfg == "ref":
            for m in ("match", "jaccard"):
                row = dict(config="ref", seed=seed, variant=m)
                for regime in REGIMES:
                    row.update(recog(None, seed, regime, m))
                print(json.dumps(row), flush=True)
            continue
        for v in VARIANTS:
            nose = make_nose(cfg, v, seed)
            row = dict(config=cfg, seed=seed, variant=v, **selftest(nose, seed))
            for regime in REGIMES:
                row.update(recog(nose, seed, regime))
            row["cal"] = nose.calibration
            print(json.dumps(row), flush=True)


if __name__ == "__main__":
    main()
