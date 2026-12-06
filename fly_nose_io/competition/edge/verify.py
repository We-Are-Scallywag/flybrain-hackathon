"""Compile production C++ core on this host, replay Python fixture bits, exercise raw BLE windows."""

import argparse
import base64
import ctypes as c
import hashlib
import json
import platform
import statistics
import subprocess
import tempfile
import time
from pathlib import Path
from uuid import UUID

from model_export import FIXTURE_PAIR, GOLDENS, HERE, PACK, channels, generate, payload


def run(directory):
    generate(directory, FIXTURE_PAIR)
    library = directory / "edge.so"
    flags = [
        "g++",
        "-O2",
        "-std=c++11",
        "-ffp-contract=off",
        "-fPIC",
        "-shared",
        str(HERE / "native.cpp"),
        "-I",
        str(directory),
        "-o",
        str(library),
    ]
    subprocess.run(flags, check=True)
    api = c.CDLL(str(library))
    byte_ptr = c.POINTER(c.c_uint8)
    api.edge_infer.argtypes = [
        c.c_bool,
        c.c_double,
        byte_ptr,
        c.c_bool,
        byte_ptr,
        c.POINTER(c.c_double),
    ]
    api.edge_report.argtypes = [c.c_uint32, byte_ptr, c.c_uint, c.c_int]
    api.edge_close.argtypes = [
        c.c_uint32,
        c.POINTER(c.c_uint),
        c.POINTER(c.c_double),
        c.POINTER(c.c_bool),
    ]
    api.edge_cells.restype = c.c_uint
    data = payload()
    vectors = json.loads(GOLDENS.read_text())
    assert vectors["pack_sha256"] == data["pack_sha256"] == PACK
    api.edge_selftest.restype = c.c_bool
    assert api.edge_selftest(), "on-boot reference check in the native build"
    n = api.edge_cells()
    assert n == 2597
    bits = (c.c_uint8 * ((n + 7) // 8))()
    mismatch = 0
    max_error = 0.0
    windows = 0
    times = []

    def compare(samples, glom, teach, expected, score):
        nonlocal mismatch, max_error, windows
        result = c.c_double()
        median = statistics.median(samples) if samples else 0
        picked = (c.c_uint8 * 3)(*glom)
        before = time.perf_counter_ns()
        api.edge_infer(bool(samples), median, picked, teach, bits, c.byref(result))
        times.append((time.perf_counter_ns() - before) / 1e6)
        reference = base64.b64decode(expected, validate=True)
        assert len(reference) == len(bits)
        mismatch += sum(
            (a ^ b).bit_count() for a, b in zip(bits, reference, strict=True)
        )
        max_error = max(max_error, abs(result.value - score))
        windows += 1

    for name, s in zip(("target", "decoy"), FIXTURE_PAIR, strict=True):
        assert channels(s) == data["channels"][name]
    for i, w in enumerate(data["windows"]):
        compare(
            w["rssi"],
            data["channels"].get(w["session"], [0, 1, 2]),
            i == 0,
            w["kcBits"],
            w["score"],
        )
    for pair in vectors["pairs"]:
        for role in ("target", "decoy"):
            assert channels(pair[role]) == pair["channels"][role]
        for i, w in enumerate(pair["windows"]):
            compare(
                w["rssi"],
                pair["channels"].get(w["slot"], [0, 1, 2]),
                i == 0,
                w["kcBits"],
                w["score"],
            )
    assert mismatch == 0 and max_error <= 1e-5

    def packet(ms, uid, dbm, kind=7):
        data = bytes([17, kind]) + UUID(uid).bytes[::-1]
        return api.edge_report(
            ms, (c.c_uint8 * len(data)).from_buffer_copy(data), len(data), dbm
        )

    def close(ms):
        counts = (c.c_uint * 2)()
        scores = (c.c_double * 2)()
        forward = c.c_bool()
        selected = api.edge_close(ms, counts, scores, c.byref(forward))
        return (selected, list(counts), list(scores), forward.value)

    target, decoy = FIXTURE_PAIR
    api.edge_reset()
    assert packet(1, "00000000-0000-4000-8000-000000000099", -28) == -1
    assert packet(2, target, -30, kind=255) == -1
    assert packet(3, target, 127) == -1
    assert packet(4, target, -112) == 0 and packet(5, decoy, -40) == 1
    assert close(499)[0] == -1
    assert close(500) == (0, [1, 1], [0.0, 0.0], False)
    assert packet(501, target, -68) == 0 and packet(1000, decoy, -55) == 1
    assert close(1000) == (1, [1, 0], [0.0, 0.0], False)
    assert packet(1200, target, -77) == 0
    selected, counts, scores, forward = close(1500)
    assert selected == 2 and counts == [1, 1] and scores[0] > scores[1] and forward
    assert packet(1505, decoy, -55) == 1
    assert close(2000)[3] is False
    assert close(2500) == (0, [0, 0], [0.0, 0.0], False)
    assert packet(2501, target, -112) == 0 and packet(2502, decoy, -40) == 1
    assert not close(3000)[3]
    assert close(4000)[0] == -2
    api.edge_reset()
    assert all(packet(10, target, -60) == 0 for _ in range(128))
    assert packet(11, target, -60) == -2
    return {
        "pack_sha256": PACK,
        "host": platform.machine(),
        "compiler": subprocess.check_output(
            ["g++", "--version"], text=True
        ).splitlines()[0],
        "fixture_sha256": hashlib.sha256(GOLDENS.read_bytes()).hexdigest(),
        "windows": windows,
        "kenyon_bits": n * windows,
        "bit_mismatches": mismatch,
        "max_abs_score_error": max_error,
        "host_ms": {
            "n": len(times),
            "median": statistics.median(times),
            "min": min(times),
            "max": max(times),
        },
        "raw_window_case": "weak start, target teach, target vs stronger decoy, decoy-only, empty, weak after teach, deadline and overflow",
        "selection_scores": scores,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        result = run(Path(tmp))
    report = json.dumps(result, indent=2) + "\n"
    if args.out:
        args.out.write_text(report)
    print(report, end="")
