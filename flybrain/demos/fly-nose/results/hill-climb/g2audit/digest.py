"""g2 audit, part 1: sha256 of a model's outputs, to compare source trees (DEV seed only).

Hashes gains, thresholds, pn_ref and, for the 80 recognition trials of one DEV seed, every approach
score and KC pattern. Run the same command with PYTHONPATH pointing at another tree's
flybrain/demos/fly-nose/src to compare. Keywords that are null are not passed at all, so the
command also runs against a model.py that does not know them.

Usage: uv run python digest.py SEED VARIANT '<lane3 json or null>' '<g2 json or null>' ['<ln_sign>']
"""

from __future__ import annotations

import hashlib
import json
import sys

import numpy as np

from fly_nose import recognition as R
from fly_nose.encoder import Advert
from fly_nose.model import FlyNose, load_variant

REGIMES = ((0.3, 0.2, 0), (0.1, 0.05, 50))


def main() -> None:
    seed, variant = int(sys.argv[1]), sys.argv[2]
    lane3, g2 = json.loads(sys.argv[3]), json.loads(sys.argv[4])
    ln_sign = sys.argv[5] if len(sys.argv) > 5 else None
    assert 61000 <= seed <= 61099
    base = 610000 + (seed - 61000) * 100
    kw = {}
    if lane3 is not None:
        kw["lane3"] = dict(lane3, noise_seed=base + 99)
    if g2 is not None:
        kw["g2"] = g2
    pack = load_variant(variant, seed, ln_sign=ln_sign) if ln_sign else load_variant(variant, seed)
    nose = FlyNose(pack, seed, **kw)
    h = hashlib.sha256()
    h.update(nose.gain.tobytes())
    h.update(nose.theta.tobytes())
    h.update(np.float64(nose.pn_ref).tobytes())
    for p_drop, p_change, off in REGIMES:
        R.P_DROP, R.P_CHANGE = p_drop, p_change
        for i in range(40):
            t = R.make_trial(base + off + i)
            nose.learn([Advert(R.tokens(t["learn"]), R.LEARN_RSSI)])
            sm = nose.sniff_many([[Advert(R.tokens(a), r)] for a, r, _ in t["cands"]])
            h.update(np.array([s.approach for s in sm], dtype=np.float64).tobytes())
            h.update(np.stack([s.kc_active for s in sm]).astype(np.uint8).tobytes())
    print(h.hexdigest()[:16])


if __name__ == "__main__":
    main()
