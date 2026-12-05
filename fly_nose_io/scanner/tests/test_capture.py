"""Run the real capture CLI against native production scanner logic on a PTY."""

import json
import os
from pathlib import Path
import pty
import subprocess
import sys
import tempfile
import unittest
import tty


SCANNER = Path(__file__).resolve().parents[1]
TARGET = "00112233-4455-6677-8899-aabbccddeeff"
DECOY = "ff112233-4455-6677-8899-aabbccddeeff"


class CaptureTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.root = Path(cls.temp.name)
        for h in ("Arduino.h", "esp32-hal-bt.h", "esp_bt_main.h", "esp_gap_ble_api.h", "esp_timer.h"):
            (cls.root / h).write_text('#include "fake_sdk.h"\n')
        cls.scanner = cls.root / "scanner"
        subprocess.run(
            ["c++", "-Wall", "-Wextra", "-Werror", "-std=c++11", "-I", str(cls.root),
             "-I", str(SCANNER / "tests"), str(SCANNER / "tests/virtual_scanner.cpp"),
             "-o", str(cls.scanner)], check=True
        )

    def run_capture(self, case):
        path = self.root / (case + ".jsonl")
        master, slave = pty.openpty()
        tty.setraw(slave)
        try:
            dev = subprocess.Popen([self.scanner, case], stdin=master, stdout=master)
            os.close(master)
            try:
                result = subprocess.run(
                    [sys.executable, str(SCANNER / "capture.py"), "--port", os.ttyname(slave),
                     "--target", TARGET, "--decoy", DECOY, "--duration-ms", "200",
                     "--output", str(path)], capture_output=True, text=True, timeout=12
                )
            finally:
                dev.terminate()
                dev.wait(timeout=1)
        finally:
            os.close(slave)
        return path, result

    def test_reports_and_empty_window(self):
        path, result = self.run_capture("success")
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        self.assertEqual([r["timestamp_ms"] for r in rows], [0, 10, 10, 99, 100, 200])
        reports = [(r["session_id"], r["rssi_dbm"]) for r in rows if r["type"] == "packet"]
        self.assertEqual(reports, [(TARGET, -54), (TARGET, -52), (DECOY, -63)])
        readout = subprocess.run(
            [sys.executable, str(SCANNER / "calibrate.py"), str(path), "--target", TARGET,
             "--decoy", DECOY, "--window-ms", "100"],
            capture_output=True, text=True, check=True,
        )
        target, decoy = map(json.loads, readout.stdout.splitlines())
        self.assertEqual((target["reports_per_second"], target["rssi_median_dbm"]), (10, -53))
        self.assertEqual((decoy["reports"], decoy["empty_windows"], decoy["longest_empty_run_ms"]),
                         (1, 1, 100))

    def test_faults_preserve_partial_only(self):
        for case, reason in (("overflow", "fault"), ("gap", "gap"), ("stall", "timed out"),
                             ("disconnect", "capture incomplete")):
            with self.subTest(case=case):
                path, result = self.run_capture(case)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(reason, result.stderr)
                self.assertFalse(path.exists())
                self.assertTrue(path.with_suffix(".jsonl.partial").exists())


if __name__ == "__main__":
    unittest.main()
