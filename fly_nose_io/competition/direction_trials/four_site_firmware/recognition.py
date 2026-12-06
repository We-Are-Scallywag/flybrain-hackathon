"""Per-trial FlyWire responder, compiled from the measured two-phone BiBoard profile."""

import ctypes as c
from functools import lru_cache
from pathlib import Path
import subprocess
import tempfile
import weakref

from ...edge.model_export import generate

HERE = Path(__file__).resolve().parent
# The deployed 'FN ready' pair in evidence/unknown-heading-sniff-events.jsonl.
TARGET = "707832c4-b2f2-4f2b-86c6-2a4950960bc3"
DECOY = "99967528-0625-472c-8271-6963cb45c351"
MISSING = -32768
SELECTIONS = ("none", "teaching", "target", "decoy", "tie")


@lru_cache(maxsize=8)
def _library(target, decoy):
    # Compiled text is shared. Every Recognition gets its own Responder and taught KC mask.
    with tempfile.TemporaryDirectory(prefix="fly-recognition-") as tmp:
        path = Path(tmp)
        generate(path, (target, decoy))
        output = path / "recognition.so"
        subprocess.run(
            [
                "c++",
                "-std=c++11",
                "-O2",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-fno-fast-math",
                "-ffp-contract=off",
                "-fPIC",
                "-shared",
                "-I",
                str(path),
                "-I",
                str(HERE.parents[1] / "edge/src"),
                str(HERE / "recognition.cpp"),
                "-o",
                str(output),
            ],
            check=True,
        )
        lib = c.CDLL(str(output))
    lib.recognition_open.restype = c.c_void_p
    lib.recognition_close.argtypes = [c.c_void_p]
    lib.recognition_close.restype = None
    lib.recognition_reference_vectors.restype = c.c_int
    lib.recognition_evaluate.argtypes = [
        c.c_void_p,
        c.c_int,
        c.c_int,
        c.POINTER(c.c_double),
    ]
    lib.recognition_evaluate.restype = c.c_int
    if lib.recognition_reference_vectors() != 6:
        raise RuntimeError("deployed six-vector circuit self-test failed")
    return lib


def _half_dbm(value):
    if value is None or (type(value) is int and value == MISSING):
        return MISSING
    if type(value) is not int or not -254 <= value <= 40:
        raise ValueError("expected a measured integer half-dBm value, None or -32768")
    return value


class Recognition:
    """One teaching session. evaluate returns (decision, target score, decoy score).

    A half-dBm integer of -123 means -61.5 dBm. None and -32768 represent a
    missing enrolled role. The surrogate packets encode exactly the medians,
    never packet counts, inter-arrival times or spatial information.
    """

    def __init__(self, target_id=TARGET, decoy_id=DECOY):
        self._lib = _library(target_id, decoy_id)
        self._ctx = self._lib.recognition_open()
        if not self._ctx:
            raise MemoryError("could not allocate circuit responder")
        self._cleanup = weakref.finalize(self, self._lib.recognition_close, self._ctx)

    def evaluate(self, target_half_dbm, decoy_half_dbm):
        if not self._cleanup.alive:
            raise RuntimeError("recognition session is closed")
        scores = (c.c_double * 2)()
        code = self._lib.recognition_evaluate(
            self._ctx, _half_dbm(target_half_dbm), _half_dbm(decoy_half_dbm), scores
        )
        if not 0 <= code < len(SELECTIONS):
            raise RuntimeError("invalid native recognition reply")
        return SELECTIONS[code], scores[0], scores[1]

    def close(self):
        self._cleanup()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
