"""Export a calibrated fixed circuit, two enrolled input maps and Python golden vectors."""
import base64
import hashlib
import json
from pathlib import Path

import numpy as np
from fly_nose.build import pack_file
from fly_nose.encoder import Advert, token_glomeruli
from fly_nose.model import FlyNose, LEAK, NORM_MAX, RATE_MAX, STEPS, load_variant

HERE = Path(__file__).resolve().parent
EXPECTED_PACK = "9596f0404a6b78f2d0e4b749bf3c67ecfaa30af256e995c9d850637cc53fdf23"
SESSIONS = {k: f"uuid:00000000-0000-4000-8000-00000000000{i}" for i, k in enumerate(("target", "decoy"), 1)}
WINDOWS = [
    ("Teach target", "target", [-69, -67, -68]),
    ("Held-out target", "target", [-78, -77, -76]),
    ("Decoy at equal RSSI", "decoy", [-78, -77, -76]),
    ("Stronger decoy", "decoy", [-54, -55, -56]),
    ("Missing packets", None, []),
    ("Returning target", "target", [-60, -61, -59]),
]


def blob(values, dtype):
    return base64.b64encode(np.asarray(values, dtype=dtype).tobytes()).decode("ascii")


def main():
    pack_hash = hashlib.sha256(pack_file().read_bytes()).hexdigest()
    if pack_hash != EXPECTED_PACK:
        raise ValueError(f"pack changed: {pack_hash}")
    model = FlyNose(load_variant("connectome"), seed=0)
    weights = model.pack.W
    post, pre = np.nonzero(weights)
    n = model.pack.n_neurons
    offsets = np.r_[0, np.cumsum(np.bincount(post, minlength=n))]
    data = {
        "n": n, "edges": len(post), "pack_sha256": pack_hash,
        "offset": blob(offsets, "<u4"), "pre": blob(pre, "<u2"),
        "weight": blob(weights[post, pre], "<f4"),
        "gain": blob(model.gain, "<f4"), "theta": blob(model.theta, "<f4"),
        "kcWeight": blob(model.kc_weight, "<f4"),
        "ornGlom": blob(model.orn_glom, "<i2"),
        "idx": {k: list(map(int, model.idx[k])) for k in ["KC", "PN", "ORN"]},
        "pnRef": model.pn_ref, "steps": STEPS, "leak": LEAK,
        "maxRate": RATE_MAX, "maxNorm": NORM_MAX,
        "channels": {k: token_glomeruli(token, len(model.glomeruli)) for k, token in SESSIONS.items()},
        "windows": [],
    }
    for i, (name, session, rssi) in enumerate(WINDOWS):
        adverts = [Advert((SESSIONS[session],), float(np.median(rssi)))] if session else []
        if i == 0:
            model.learn(adverts)
        smell = model.sniff(adverts)
        data["windows"].append({"name": name, "session": session, "rssi": rssi,
                                "score": smell.approach,
                                "kcBits": blob(np.packbits(smell.kc_active, bitorder="little"), "u1")})
    html = (HERE / "page.html.in").read_text()
    html = html.replace("__PAYLOAD__", json.dumps(data, separators=(",", ":"), allow_nan=False))
    html = html.replace("__ENGINE__", (HERE / "engine.js").read_text())
    (HERE / "fly-nose-phone.html").write_text(html)


if __name__ == "__main__":
    main()
