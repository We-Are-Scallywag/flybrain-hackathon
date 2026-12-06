"""Offline archive integrity plus optional integration against the local QEMU installation."""

import io
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace

from fly_nose_io.competition.direction_trials.final_round import live


class DemoTest(unittest.TestCase):
    def test_all_32_archived_cases_keep_the_scorer_after_the_decisions(self):
        for condition in ("noisy", "clear", "flat", "silent"):
            for bearing in live.BEARINGS:
                with self.subTest(condition=condition, bearing=bearing):
                    out = io.StringIO()
                    with redirect_stdout(out):
                        live.run(
                            SimpleNamespace(
                                check=True, condition=condition, bearing=bearing
                            )
                        )
                    transcript = out.getvalue()
                    headings, score = transcript.split("Scorer reveal")
                    self.assertIn("ARCHIVED REPLAY", headings)
                    self.assertNotIn("Live ESP32 reply", headings)
                    self.assertNotIn("torso-to-target range", headings)
                    self.assertIn(f"target {bearing}°", score)
                    expected = (
                        0 if condition == "silent" else 1 if condition == "flat" else 2
                    )
                    self.assertEqual(headings.count("Archived ESP32 reply"), expected)
                    if condition == "flat":
                        self.assertIn("-1 = ABSTAIN", headings)
                    if condition == "silent":
                        self.assertIn("Zero direction queries", headings)

    def test_rejects_tampered_receipt_and_archive(self):
        trial, receipts = live.load_case("noisy", 180)
        matrix = live.matrix_from_windows(trial["rounds"][0]["raw_enrolled_windows"])
        rec = receipts[0]
        with self.assertRaisesRegex(ValueError, "uart_response_sha256"):
            live.checked_reply(matrix, 2, {**rec, "uart_response_sha256": "bad"}, rec)
        matrix[0][0] -= 1
        with self.assertRaisesRegex(ValueError, "input matrix"):
            live.checked_reply(matrix, 2, None, rec)
        with tempfile.TemporaryDirectory() as tmp:
            for name in live.PINS:
                shutil.copy(live.RESULTS / name, Path(tmp) / name)
            with (Path(tmp) / "trials.jsonl.gz").open("ab") as f:
                f.write(b"changed")
            with self.assertRaisesRegex(ValueError, "archive SHA-256"):
                live.load_case("clear", 180, Path(tmp))

    def test_missing_guest_exits_without_substituting_archived_answers(self):
        for args, message in [
            (("--qemu", "/no-such-qemu"), "QEMU executable missing"),
            (
                ("--qemu", sys.executable, "--build", "/no-such-build"),
                "ESP32 flash.bin missing",
            ),
        ]:
            res = subprocess.run(
                [sys.executable, live.HERE / "live.py", *args],
                capture_output=True,
                check=False,
                text=True,
            )
            self.assertEqual(res.returncode, 2)
            self.assertIn(message, res.stderr)
            self.assertNotIn("Scorer reveal", res.stdout)
            self.assertNotIn("Archived ESP32 reply", res.stdout)

    @unittest.skipUnless(
        (live.LOCAL / "qemu/bin/qemu-system-xtensa").is_file()
        and (live.LOCAL / "guest-final/flash.bin").is_file(),
        "local test QEMU/flash unavailable",
    )
    def test_actual_esp32_matches_both_archived_replies_and_pinned_trace(self):
        out = subprocess.check_output(
            [sys.executable, live.HERE / "live.py"], text=True
        )
        headings, score = out.split("Scorer reveal")
        self.assertIn("Live ESP32 reply 2 = BACK", headings)
        self.assertIn("Live ESP32 reply 0 = FORWARD", headings)
        self.assertEqual(headings.count("UART request/reply SHA-256 match"), 2)
        self.assertIn("55.0 → 25.1 → 12.6 cm", score)
        self.assertIn(live.PINS["trials.jsonl.gz"], score)


if __name__ == "__main__":
    unittest.main()
