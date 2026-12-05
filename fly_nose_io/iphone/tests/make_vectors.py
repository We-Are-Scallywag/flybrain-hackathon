"""Python golden vectors for real-format session UUIDs, from the team model itself.

The phone page's embedded fixtures use two synthetic tokens. These vectors cover random
version-4 UUIDs in the "uuid:<lowercase>" token form the app sends to the circuit, so the
Swift port (tests/CircuitCheck.swift) and the JavaScript check (tests/check_live.mjs) can be
compared with Python for sessions the export never saw. Run from the repository root with
the PYTHONPATH from docs/research/fly-nose-phone/README.md.
"""
import base64
import hashlib
import json
import random
import sys
import uuid
from pathlib import Path

import numpy as np
from fly_nose.build import pack_file
from fly_nose.encoder import Advert, token_glomeruli
from fly_nose.model import FlyNose, load_variant

OUT = Path(__file__).resolve().parent / "live_vectors.json"
WINDOWS = [
    ("Teach target", "target", [-69, -67, -68]),
    ("Held-out target", "target", [-78, -77, -76]),
    ("Decoy at equal RSSI", "decoy", [-78, -77, -76]),
    ("Stronger decoy", "decoy", [-54, -55, -56]),
    ("Empty window", None, []),
    ("Returning target", "target", [-60, -61, -59, -58]),
]


def session(rng):
    return str(uuid.UUID(int=rng.getrandbits(128), version=4))


def run_pair(model, target, decoy):
    tokens = {"target": f"uuid:{target}", "decoy": f"uuid:{decoy}"}
    model.pattern = None
    rows = []
    for i, (name, slot, rssi) in enumerate(WINDOWS):
        adverts = [Advert((tokens[slot],), float(np.median(rssi)))] if slot else []
        if i == 0:
            model.learn(adverts)
        smell = model.sniff(adverts)
        rows.append({"name": name, "slot": slot, "rssi": rssi, "score": smell.approach,
                     "activeKCs": int(smell.kc_active.sum()),
                     "kcBits": base64.b64encode(np.packbits(smell.kc_active, bitorder="little").tobytes()).decode()})
    return rows


def main():
    pack_hash = hashlib.sha256(pack_file().read_bytes()).hexdigest()
    model = FlyNose(load_variant("connectome"), seed=0)
    n_glom = len(model.glomeruli)
    rng = random.Random(20261205)
    pairs = []
    for _ in range(6):
        target, decoy = session(rng), session(rng)
        pairs.append({"target": target, "decoy": decoy,
                      "channels": {"target": list(token_glomeruli(f"uuid:{target}", n_glom)),
                                   "decoy": list(token_glomeruli(f"uuid:{decoy}", n_glom))},
                      "windows": run_pair(model, target, decoy)})
    OUT.write_text(json.dumps({"pack_sha256": pack_hash, "glomeruli": n_glom, "pairs": pairs}, indent=1) + "\n")

    # Separation survey over many random pairs (printed, not stored).
    if "--survey" in sys.argv:
        scores, shared = [], 0
        for _ in range(200):
            target, decoy = session(rng), session(rng)
            t, d = (set(token_glomeruli(f"uuid:{x}", n_glom)) for x in (target, decoy))
            shared += bool(t & d)
            rows = run_pair(model, target, decoy)
            scores.append((rows[1]["score"], rows[2]["score"]))
        held, dec = np.array(scores).T
        print(f"pairs=200 sharing>=1 glomerulus={shared}")
        print("held-out target  min/median/max", held.min(), np.median(held), held.max())
        print("equal-RSSI decoy min/median/max", dec.min(), np.median(dec), dec.max())
        print("pairs where decoy >= held-out target:", int((dec >= held).sum()))
        print("pairs where decoy >= 0.5:", int((dec >= 0.5).sum()))


if __name__ == "__main__":
    main()
