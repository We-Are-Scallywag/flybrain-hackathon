"""Recount from native MuJoCo poses and check the cue, mapping, receiver and gallery."""

import gzip
import json
import math
import unittest
from collections import Counter
from pathlib import Path

D = Path(__file__).resolve().parent / "results"


class RouteEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.trials = json.loads(gzip.decompress((D / "trials.json.gz").read_bytes()))
        cls.paths = json.loads(
            gzip.decompress((D / "trajectories.json.gz").read_bytes())
        )
        cls.report = json.loads((D / "summary.json").read_text())

    def test_goal_from_native_poses_and_sensor_scores(self):
        for method, rows in self.trials.items():
            correct = 0
            for row in rows:
                path = self.paths[row["trajectory"]]
                self.assertEqual(row["qpos"], path[-1][5:])
                self.assertEqual([p[0] for p in path], list(range(0, 13001, 20)))
                x, y, _, w, a, b, c = path[0][5:12]
                yaw = math.atan2(2 * (w * c + a * b), 1 - 2 * (b * b + c * c))
                dx = row["qpos"][0] - x
                dy = row["qpos"][1] - y
                final = (
                    dx * math.cos(yaw) + dy * math.sin(yaw),
                    7 - dx * math.sin(yaw) + dy * math.cos(yaw),
                )
                goals = {"A": (0.196477, 7.010561), "B": (0.186150, 7.119382)}
                reached = next(
                    (k for k, v in goals.items() if math.dist(v, final) <= 0.035),
                    "neither",
                )
                self.assertEqual(reached, row["actual_goal"])
                match_route = row["match_route"]
                opposite = "A" if match_route == "B" else "B"
                desired = (
                    match_route
                    if row["query_truth"] == row["target_slot"]
                    else opposite
                )
                self.assertEqual(desired, row["desired_goal"])
                correct += desired == reached
                if row["response"]:
                    response = row["response"]
                    best = max(
                        row["tie_order"], key=lambda j, s=response["scores"]: s[j]
                    )
                    self.assertEqual(
                        row["issued_route"],
                        match_route if best == row["target_slot"] else opposite,
                    )
            self.assertEqual(self.report[method]["correct"], correct)

    def test_joint_inputs_and_fixed_budgets(self):
        reference = self.trials["connectome"]
        for rows in self.trials.values():
            self.assertEqual(len(rows), 32)
            self.assertEqual(
                set(
                    Counter(
                        (r["target_present"], r["match_route"]) for r in rows
                    ).values()
                ),
                {8},
            )
            for x, y in zip(reference, rows, strict=True):
                for k in (
                    "episode",
                    "target_slot",
                    "gallery_hash",
                    "drive_hash",
                    "tie_order",
                    "gait_offsets_ms",
                    "desired_goal",
                ):
                    self.assertEqual(x[k], y[k])
                self.assertEqual(Counter(y["commands"]), {"forward": 24, "left": 24})
                self.assertGreater(y["clearance_m"], 0.16)
                self.assertEqual(y["scan_contacts"], 0)
                self.assertEqual(y["receiver_at_end"], "stop")


if __name__ == "__main__":
    unittest.main()
