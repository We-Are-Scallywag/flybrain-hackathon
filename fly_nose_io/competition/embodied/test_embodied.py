"""Audit the delivered closed-loop trial recordings using the shared reducer."""

import gzip
import json
import math
import os
import unittest
from pathlib import Path

from fly_nose_io.replay import windows
from fly_nose_io.simulation.room import DECOY, TARGET

ROOT = Path(__file__).parent / "results"


class EmbodiedEvidence(unittest.TestCase):
    def test_observations_and_safety_match_recorded_packets(self):
        for base in (ROOT, ROOT / "phase"):
            report = json.loads((base / "measurements.json").read_text())
            with gzip.open(base / "traces.jsonl.gz", "rt") as stream:
                records = list(map(json.loads, stream))
            self.assertEqual(len(records), 8)
            for row in records:
                result = report["scenarios"][row["case"]][row["method"]]
                expected = list(windows(row["radio"], TARGET, [TARGET, DECOY]))
                self.assertEqual(len(expected), len(row["windows"]))
                for obs, decision in zip(expected, row["windows"], strict=True):
                    for field in (
                        "timestamp_ms",
                        "median_rssi_dbm",
                        "packet_count",
                        "last_packet_age_ms",
                    ):
                        self.assertEqual(obs[field], decision["observation"][field])
                    req = decision["request"]
                    if req:
                        self.assertLessEqual(req["duration_ms"], 250)
                self.assertEqual(result["command_at_cutoff"], "stop")
                self.assertEqual(len(row["pose_20ms"]), len(row["qpos_20ms"]))
                self.assertEqual(row["qpos_20ms"][-1][0], result["trial_end_ms"])
                if row["case"] == "obstacle":
                    self.assertEqual(result["outcome"], "obstacle")
                    self.assertEqual(result["command_before_cutoff"], "forward")
                    self.assertGreater(result["after_1s_path_mm"], 1.0)
                    self.assertTrue(
                        row["windows"][-1]["observation"]["packet_count"] > 0
                    )
                if row["case"] == "loss":
                    self.assertEqual(
                        (result["outcome"], result["trial_end_ms"]),
                        ("signal_loss", 2000),
                    )
                    self.assertIsNone(
                        row["windows"][-1]["observation"]["median_rssi_dbm"]
                    )
                    self.assertTrue(
                        any(
                            p.get("session_id") == DECOY and p["timestamp_ms"] > 1500
                            for p in row["radio"]
                        )
                    )

    def test_arrival_matches_simulated_body_position(self):
        for base in (ROOT, ROOT / "phase"):
            with gzip.open(base / "traces.jsonl.gz", "rt") as stream:
                for row in map(json.loads, stream):
                    if row["case"] not in ("aligned", "lateral"):
                        continue
                    target = (0.24, 0) if row["case"] == "aligned" else (0, 0.24)
                    poses = row["pose_20ms"]
                    distances = [math.dist(pose[1:3], target) for pose in poses]
                    arrived = base == ROOT / "phase" and row["case"] == "aligned"
                    if arrived:
                        self.assertEqual(poses[-1][0], 9050)
                        self.assertGreater(min(distances[:-1]), 0.07)
                        self.assertLessEqual(distances[-1], 0.07)
                    else:
                        self.assertEqual(poses[-1][0], 12000)
                        self.assertGreater(min(distances), 0.07)

    @unittest.skipUnless(
        os.getenv("BITTLE_MODEL_DIR"), "requires pinned external V1 model"
    )
    def test_unsupported_right_reaches_standing_override(self):
        from .run import load_source, loop

        source = load_source(Path(os.environ["BITTLE_MODEL_DIR"]))
        result, trace = loop(
            source, "aligned", lambda obs: {"action": "right", "duration_ms": 250}
        )
        self.assertEqual(result["outcome"], "unsupported_right")
        self.assertEqual(result["trial_end_ms"], 500)
        self.assertEqual(result["command_at_cutoff"], "stop")
        self.assertFalse(trace["windows"][-1]["receiver"]["armed"])

    def test_probe_changes_responses_and_gait_calibration_is_directional(self):
        with gzip.open(ROOT / "traces.jsonl.gz", "rt") as stream:
            actions = {
                (r["case"], r["method"]): [w["request"] for w in r["windows"]]
                for r in map(json.loads, stream)
            }
        self.assertNotEqual(actions["aligned", "probe"], actions["lateral", "probe"])
        report = json.loads((ROOT / "measurements.json").read_text())
        self.assertNotIn("right", report["available_actions"])
        for row in report["primitives"]:
            if row["command"] == "forward" and row["on_ms"] == 5000:
                self.assertGreater(row["dx_m"], 0)
                self.assertLess(row["forward_speed_m_s"], 0.6)
            if row["command"] == "left" and row["on_ms"] == 250:
                self.assertGreater(row["yaw_deg"], 0)
                self.assertLess(row["yaw_deg"], 45)


if __name__ == "__main__":
    unittest.main()
