"""Check a candidate circuit.h on both enrolled UUIDs at every supported half-dBm.

Run with the fly_nose and flybrain_data source directories on PYTHONPATH.
Only the native CPU is used. All compiled products go into a temporary directory.
"""

import argparse
import base64
import ctypes as c
import json
import statistics
import subprocess
import tempfile
import time
from pathlib import Path

import numpy as np
from fly_nose.encoder import Advert
from fly_nose.model import FlyNose, load_variant
from model_export import FIXTURE_PAIR, GOLDENS, HERE, channels, generate, payload

BYTE = c.POINTER(c.c_uint8)
WIDTH = (2597 + 7) // 8


def kernel(tmp, header):
    generate(tmp, FIXTURE_PAIR)
    (tmp / "candidate.h").write_bytes(header.read_bytes())
    cpp = tmp / "probe.cpp"
    cpp.write_text("""
#include "candidate.h"
static fly::Circuit circuit;
extern "C" void infer(bool present, double median, const uint8_t *channels, uint8_t *bits) {
    fly::Mask active;
    circuit.infer(present, median, channels, active);
    std::memcpy(bits, active.bits, fly::maskBytes);
}
extern "C" double similarity(const uint8_t *a, const uint8_t *b) {
    fly::Mask x, y;
    std::memcpy(x.bits, a, fly::maskBytes);
    std::memcpy(y.bits, b, fly::maskBytes);
    return fly::score(x, y);
}
""")
    so = tmp / "candidate.so"
    subprocess.run(
        [
            "c++",
            "-O2",
            "-std=c++11",
            "-ffp-contract=off",
            "-shared",
            "-fPIC",
            cpp,
            "-o",
            so,
        ],
        check=True,
    )
    api = c.CDLL(str(so))
    api.infer.argtypes = [c.c_bool, c.c_double, BYTE, BYTE]
    api.infer.restype = None
    api.similarity.argtypes = [BYTE, BYTE]
    api.similarity.restype = c.c_double
    return api


def infer(api, db, glom):
    bits = np.zeros(WIDTH, dtype=np.uint8)
    api.infer(
        db is not None,
        0.0 if db is None else db,
        (c.c_uint8 * 3)(*glom),
        bits.ctypes.data_as(BYTE),
    )
    return bits


def fixtures(api):
    pack = payload()
    groups = [(pack["windows"], pack["channels"], "session")]
    groups += [
        (g["windows"], g["channels"], "slot")
        for g in json.loads(GOLDENS.read_text())["pairs"]
    ]
    comparisons = 0
    for group, mapping, role_key in groups:
        for i, w in enumerate(group):
            db = statistics.median(w["rssi"]) if w["rssi"] else None
            bits = infer(api, db, mapping.get(w[role_key], [0, 1, 2]))
            if i == 0:
                reference = bits.copy()
            assert bits.tobytes() == base64.b64decode(w["kcBits"])
            score = api.similarity(
                bits.ctypes.data_as(BYTE), reference.ctypes.data_as(BYTE)
            )
            assert abs(score - w["score"]) <= 1e-5
            comparisons += 2597
    return comparisons


def validate(api, ids):
    model = FlyNose(load_variant(), seed=0)
    assert np.array_equal(model.idx["ORN"], np.arange(1134))
    query = [(i, db) for i in range(2) for db in [*np.arange(-127.0, 20.5, 0.5), None]]
    adverts = [
        [] if db is None else [Advert(("uuid:" + ids[i],), db)] for i, db in query
    ]
    masks = np.array(
        [
            sample.kc_active
            for k in range(0, len(adverts), 16)
            for sample in model.sniff_many(adverts[k : k + 16])
        ]
    )
    actual = []
    times = []
    mapping = [channels(session) for session in ids]
    for i, db in query:
        start = time.perf_counter_ns()
        actual.append(infer(api, db, mapping[i]))
        if db is not None and -100 < db < -50:
            times.append((time.perf_counter_ns() - start) / 1000)
    packed = np.asarray(actual)
    np.testing.assert_array_equal(packed, np.packbits(masks, axis=1, bitorder="little"))
    # Output depends only on the masks. This covers each possible pair of levels,
    # including saturated, missing, zero-activity and equivalent-template cases.
    indices = np.unique(packed, axis=0, return_index=True)[1]
    ptrs = [packed[k].ctypes.data_as(BYTE) for k in indices]
    err = 0.0
    for ptr, k in zip(ptrs, indices, strict=True):
        model.pattern = masks[k]
        ref = model._approach(masks[indices].T)
        pair = [api.similarity(p, ptr) for p in ptrs]
        err = max(err, float(np.abs(pair - ref.astype(np.float64)).max()))
    assert err <= 1e-5
    return {
        "sessions": ids,
        "domain_cases": len(query),
        "domain_bits_matched": int(masks.size),
        "unique_patterns": len(indices),
        "distinct_pairwise_scores_checked": len(indices) ** 2,
        "max_pairwise_score_error": err,
        "fixture_bits_matched": fixtures(api),
        "host_non_saturated_median_us": statistics.median(times),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--header", type=Path, default=HERE / "src/circuit.h")
    parser.add_argument("--target", required=True)
    parser.add_argument("--decoy", required=True)
    args = parser.parse_args()
    if args.target == args.decoy:
        parser.error("select distinct UUIDs")
    with tempfile.TemporaryDirectory() as tmp:
        print(
            json.dumps(
                validate(kernel(Path(tmp), args.header), [args.target, args.decoy]),
                indent=2,
            )
        )
