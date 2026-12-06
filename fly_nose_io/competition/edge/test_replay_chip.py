"""Host C++ firmware-core fixture vs actual Python model. All radio samples are synthetic."""

import copy
import ctypes as c
from pathlib import Path
import statistics
import subprocess
import tempfile
import unittest
from uuid import UUID

from . import replay_chip
from .model_export import FIXTURE_PAIR, HERE, generate


def fixture(directory):
    generate(directory, FIXTURE_PAIR)
    so = directory / "edge.so"
    subprocess.run(
        [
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
            str(so),
        ],
        check=True,
    )
    core = c.CDLL(str(so))
    core.edge_report.argtypes = [c.c_uint32, c.POINTER(c.c_uint8), c.c_uint, c.c_int]
    core.edge_close.argtypes = [c.c_uint32, c.POINTER(c.c_uint), c.POINTER(c.c_double), c.POINTER(c.c_bool)]
    core.edge_reset()
    samples = [
        ([], []),
        ([-112], [-40]),
        ([-67, -68], []),
        ([-78, -77], [-51]),
        ([], [-55]),
        ([], []),
        ([-60], []),
        ([-112], [-40]),
    ]
    device = []
    for i, window in enumerate(samples):
        end = 500 * (i + 1)
        for role, levels in enumerate(window):
            ad = bytes([17, 7]) + UUID(FIXTURE_PAIR[role]).bytes[::-1]
            for j, rssi in enumerate(levels):
                ms = end - 500 + 10 * j + role
                if core.edge_report(ms, (c.c_uint8 * len(ad)).from_buffer_copy(ad), len(ad), rssi) != role:
                    raise AssertionError("host firmware parser rejected synthetic enrolled report")
                device.append(dict(type="packet", ms=ms, role=role, rssi_dbm=rssi))
        counts, scores, led = (c.c_uint * 2)(), (c.c_double * 2)(), c.c_bool()
        idx = core.edge_close(end, counts, scores, c.byref(led))
        if not 0 <= idx <= 4:
            raise AssertionError("host firmware did not close window")
        # Native FFI exposes counts, selections, scores and LED. Encode these in the
        # firmware's text precision. Time/heap here are explicitly artificial.
        device.append(
            dict(
                type="diagnostic",
                end_ms=end,
                counts=list(counts),
                medians_dbm=[statistics.median(v) if v else None for v in window],
                scores=[float(f"{s:.4f}") for s in scores],
                selected=["none", "teaching", "target", "decoy", "tie"][idx],
                intent="forward" if led.value else "stop",
                compute_us=100,
                heap_min=32000,
                usb_drops=0,
            )
        )
    return device


def wrap(device):
    start = {"type": "capture_start", "host_monotonic_ns": 0, "baud": 115200}
    return (
        [start]
        + [{"host_monotonic_ns": i + 1, "device": r} for i, r in enumerate(device)]
        + [{"type": "capture_end", "host_monotonic_ns": len(device) + 1, "status": "finished"}]
    )


class ChipReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as directory:
            cls.device = fixture(Path(directory))
        cls.model = replay_chip.reference()

    def check(self, rows):
        return replay_chip.replay(rows, *FIXTURE_PAIR, make_model=lambda: self.model)

    def test_actual_python_against_native_responder(self):
        result = self.check(wrap(self.device))
        self.assertEqual(result["status"], "match")
        self.assertEqual(result["checked_scores"], 16)
        self.assertEqual(result["teaching_end_ms"], 1500)
        self.assertEqual(result["selection_counts"], {"none": 5, "target": 2, "teaching": 1})
        self.assertEqual(result["mismatches"], [])
        self.assertEqual(result["windows"][2]["median_dbm"], [-67.5, None])
        self.assertEqual(result["windows"][3]["median_dbm"], [-77.5, -51])
        self.assertLessEqual(result["max_observed_absolute_error"], replay_chip.SCORE_ERROR)

    def test_wrong_numerical_score_and_wrong_decision_detected(self):
        device = copy.deepcopy(self.device)
        d = next(r for r in device if r.get("end_ms") == 2000)
        d.update(scores=[0.76, 0.10], selected="decoy", intent="stop")
        result = self.check(wrap(device))
        self.assertEqual(result["status"], "mismatch")
        self.assertEqual(result["mismatches"][0]["discrepancies"], ["scores", "selected", "intent"])

    def test_late_start_requires_witnessed_teaching(self):
        late = [r for r in self.device if r.get("end_ms", r.get("ms")) >= 1000]
        result = self.check(wrap(late))
        self.assertEqual(result["status"], "interval_only")
        self.assertEqual(result["first_checked_end_ms"], 1500)
        self.assertEqual(result["mismatches"], [])
        with self.assertRaisesRegex(ValueError, "teaching"):
            self.check(wrap([r for r in self.device if r.get("end_ms", r.get("ms")) > 1500]))

    def test_gap_drop_and_host_loss_cut_comparison(self):
        for variant in ("missing_diag", "drop", "raw_loss"):
            with self.subTest(variant=variant):
                device = copy.deepcopy(self.device)
                if variant == "missing_diag":
                    device = [r for r in device if r.get("end_ms") != 2500]
                elif variant == "drop":
                    for r in device:
                        if r.get("end_ms", 0) >= 2500:
                            r["usb_drops"] = 1
                else:
                    device = [r for r in device if r.get("ms") != 2001]
                result = self.check(wrap(device))
                self.assertEqual((result["status"], result["last_checked_end_ms"]), ("interval_only", 2000))
                self.assertEqual(result["mismatches"], [])

    def test_trailing_partial_window_and_line(self):
        rows = wrap(self.device + [{"type": "packet", "ms": 4001, "role": 0, "rssi_dbm": -67}])
        rows.insert(
            -1, {"type": "host_notice", "host_monotonic_ns": len(rows) - 1, "reason": "partial_final_line"}
        )
        result = self.check(rows)
        self.assertEqual(result["status"], "match")
        self.assertEqual(result["last_checked_end_ms"], 4000)
        self.assertTrue(result["last_partial_host_line"])
        self.assertEqual(
            result["raw_without_diagnostic"],
            [{"position": "after_last", "end_ms": 4500, "retained_counts": [1, 0]}],
        )

    def test_fail_closed_on_fault_reset_incomplete_teaching_or_splice(self):
        fault = {"type": "fault", "intent": "stop", "reason": "missed_window"}
        for rows in [
            wrap(self.device + [fault]),
            wrap(self.device + self.device),
            wrap([r for r in self.device if r.get("ms") != 1000]),
            wrap(self.device)[:-1],
            wrap(self.device) + wrap(self.device),
        ]:
            with self.subTest(rows=len(rows)), self.assertRaises(ValueError):
                self.check(rows)
        with self.assertRaises(ValueError):
            replay_chip.replay(wrap(self.device), FIXTURE_PAIR[0], FIXTURE_PAIR[0])

    def test_threshold_and_ties_use_full_precision(self):
        choose = replay_chip.select
        self.assertEqual(choose([0.49999, 0], [True, False]), "none")
        self.assertEqual(choose([0.5, 0.49999], [True, True]), "target")
        self.assertEqual(choose([0.50001, 0.50002], [True, True]), "decoy")
        self.assertEqual(choose([0.7, 0.7], [True, True]), "tie")
        self.assertEqual(choose([0.8, 0.6], [False, True]), "decoy")
