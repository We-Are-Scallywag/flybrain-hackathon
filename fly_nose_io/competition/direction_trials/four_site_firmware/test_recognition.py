import json
from pathlib import Path
import re
from statistics import median
import unittest

from .recognition import DECOY, MISSING, TARGET, Recognition, _library


class RecognitionTests(unittest.TestCase):
    def test_six_embedded_mask_and_score_vectors(self):
        self.assertEqual(_library(TARGET, DECOY).recognition_reference_vectors(), 6)

    def test_stronger_decoy_zero_drive_and_isolated_teaching(self):
        with Recognition() as first, Recognition() as second:
            self.assertEqual(first.evaluate(None, -95), ("none", 0.0, 0.0))
            self.assertEqual(first.evaluate(-250, -85), ("none", 0.0, 0.0))
            self.assertEqual(first.evaluate(-120, -150), ("teaching", 0.0, 0.0))
            result = first.evaluate(-125, -81)
            self.assertEqual(result[0], "target")
            self.assertGreater(result[1], 0.94)
            self.assertLess(result[2], 0.01)
            self.assertEqual(second.evaluate(-125, -81), ("teaching", 0.0, 0.0))
            self.assertEqual(first.evaluate(MISSING, MISSING), ("none", 0.0, 0.0))
            self.assertEqual(first.evaluate(None, -81)[0:2], ("none", 0.0))
            self.assertEqual(first.evaluate(-250, -81)[0:2], ("none", 0.0))
            self.assertEqual(first.evaluate(-125, -81), result)
            for invalid in (True, 1.0, -255, 41):
                with self.assertRaises(ValueError):
                    first.evaluate(invalid, None)
        with self.assertRaises(RuntimeError):
            first.evaluate(None, None)

    def test_fourteen_recorded_biboard_windows(self):
        trace = (
            Path(__file__).resolve().parent.parent
            / "evidence/unknown-heading-sniff-events.jsonl"
        )
        rows = [
            json.loads(line).get("rx", "") for line in trace.read_text().splitlines()
        ]
        self.assertIn(f"FN ready target={TARGET} control={DECOY}", rows)
        packets = [[], []]
        checked = 0
        with Recognition() as responder:
            for row in rows:
                pkt = re.fullmatch(r"FN packet=(\d+),([01]),(-?\d+)", row)
                if pkt:
                    packets[int(pkt[2])].append(int(pkt[3]))
                win = re.fullmatch(
                    r"FN window=(\d+) counts=(\d+),(\d+) scores=([\d.]+),([\d.]+) selected=(\w+) us=\d+",
                    row,
                )
                if not win:
                    continue
                self.assertEqual([len(v) for v in packets], [int(win[2]), int(win[3])])
                got = responder.evaluate(
                    *(int(2 * median(v)) if v else None for v in packets)
                )
                self.assertEqual(got[0], win[6])
                for i in range(2):
                    self.assertAlmostEqual(
                        got[i + 1], float(win[i + 4]), delta=0.000051
                    )
                packets = [[], []]
                checked += 1
        self.assertEqual(checked, 14)


if __name__ == "__main__":
    unittest.main()
