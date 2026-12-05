import gzip
import json
import math
import os
import unittest
from pathlib import Path
from unittest.mock import patch

from fly_nose_io.replay import windows
from fly_nose_io.simulation.room import DECOY, TARGET

RESULTS = Path(__file__).parent / "results"


class VenueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads((RESULTS / "summary.json").read_text())
        with gzip.open(RESULTS / "traces.jsonl.gz", "rt") as stream:
            cls.traces = {(r["scene"], r["method"]): r for r in map(json.loads, stream)}

    def test_cutoff_clearance_from_source_wall(self):
        for method in ("fly", "probe"):
            trace = self.traces["wall", method]
            ticks = trace["safety_ticks"]
            for t, x, y, z, yaw, distance, identifier, motion, reason in ticks:
                self.assertAlmostEqual(distance, 4.945 - x, places=12)
                self.assertEqual(identifier, "DC8E173A-7C70-4F85-BF78-CFCF1F6666B1")
            self.assertEqual(ticks[-1][0], 2162)
            self.assertGreater(min(t[5] for t in ticks[:-1]), 0.16)
            self.assertLessEqual(ticks[-1][5], 0.16)
            self.assertEqual(ticks[-2][-2], "forward")
            self.assertEqual(ticks[-1][-2:], ["stop", "obstacle"])
            tail = trace["standing_tail"]
            self.assertGreater(min(t[5] for t in tail), 0.14)
            self.assertLess(min(t[5] for t in tail), ticks[-1][5])

    def test_no_phantom_and_arrival_independent_of_rssi(self):
        for method in ("fly", "probe"):
            ticks = self.traces["clear", method]["safety_ticks"]
            self.assertGreater(min(t[5] for t in ticks), 0.16)
            goal = self.report["scenes"]["clear"][1]
            self.assertGreater(min(math.dist(t[1:3], goal) for t in ticks[:-1]), 0.07)
            self.assertLessEqual(math.dist(ticks[-1][1:3], goal), 0.07)
            self.assertEqual(ticks[-1][0], 9050)

    def test_eligible_packet_streams_and_selector(self):
        for row in self.traces.values():
            raw = row["radio"]
            target = [r["rssi_dbm"] for r in raw if r.get("session_id") == TARGET]
            decoy = [r["rssi_dbm"] for r in raw if r.get("session_id") == DECOY]
            self.assertTrue(all(d > t for t, d in zip(target, decoy, strict=True)))
            replay = list(windows(raw, TARGET, [TARGET, DECOY]))
            self.assertEqual(len(replay), len(row["decisions"]))
            for obs, entry in zip(replay, row["decisions"], strict=True):
                self.assertGreater(obs["packet_count"], 0)
                for field in (
                    "median_rssi_dbm",
                    "packet_count",
                    "target_id",
                    "last_packet_age_ms",
                ):
                    self.assertEqual(obs[field], entry["observation"][field])
                self.assertNotIn("source_xy", entry["observation"])

    @unittest.skipUnless(
        os.getenv("BITTLE_MODEL_DIR"), "requires upstream MuJoCo model"
    )
    def test_remove_only_wall_and_change_radio(self):
        from . import run

        root = Path(os.environ["BITTLE_MODEL_DIR"])
        base = run.load_source(root)
        solids = run.load_solids()
        baseline = self.traces["wall", "probe"]
        original = run.strength
        with patch.object(
            run, "strength", side_effect=lambda a, s, r: original(a, s, r) + 17
        ):
            shifted, trace = run.trial(root, base, solids, "wall", run.Probe(0))
        self.assertEqual((shifted["cause"], shifted["end_ms"]), ("obstacle", 2162))
        self.assertEqual(trace["safety_ticks"], baseline["safety_ticks"])
        self.assertNotEqual(trace["radio"], baseline["radio"])
        remaining = [s for s in solids if s.identifier != run.WALL]
        self.assertEqual(len(remaining), len(solids) - 1)
        removed, trace = run.trial(root, base, remaining, "wall", run.Probe(0))
        self.assertNotEqual(removed["cause"], "obstacle")
        original_tick = baseline["safety_ticks"][-1]
        new_tick = trace["safety_ticks"][2162 // 2]
        self.assertEqual(original_tick[:5], new_tick[:5])
        self.assertGreater(new_tick[5], 0.16)


if __name__ == "__main__":
    unittest.main()
