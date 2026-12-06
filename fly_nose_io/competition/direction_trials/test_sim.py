import math
import unittest
from unittest.mock import patch

from . import sim


class DirectionTrialsTest(unittest.TestCase):
    def test_distance_scoring_uses_true_target_and_returns_to_origin(self):
        world = sim.World(2, -1.5, math.pi / 2)
        self.assertAlmostEqual(world.gain_m(3), sim.STEP_M)
        self.assertAlmostEqual(world.gain_m(1), -sim.STEP_M)
        self.assertLess(world.gain_m(0), 0)
        self.assertEqual(world.gain_m(None), 0)

    def test_reference_views_and_missing_evidence(self):
        world = sim.World(2, -2, 0)
        views = sim.scans(world, 5, sim.CONDITIONS[0])
        self.assertEqual([len(v) for v in views], [sim.SAMPLES] * 4)
        self.assertGreater(views[0][0][0], views[2][0][0])
        self.assertLess(views[0][0][1], views[2][0][1])
        # A stronger decoy source must not define the scored direction.
        self.assertGreater(views[2][0][1], views[0][0][0])
        self.assertEqual(sim.select_direction(views), 0)
        for label, case in sim.negative_cases().items():
            with self.subTest(label=label):
                self.assertIsNone(sim.select_direction(case))

    def test_paired_worlds_and_abstentions(self):
        with patch.object(sim, "select_direction", return_value=None) as policy:
            a = list(sim.trials(17, 8, sim.CONDITIONS[0]))
            b = list(sim.trials(17, 8, sim.CONDITIONS[-1]))
        self.assertEqual(policy.call_count, 16)
        for call in policy.call_args_list:
            self.assertEqual(len(call.args), 1)
            self.assertEqual(len(call.args[0]), 4)
            self.assertEqual(call.kwargs, {})
        self.assertEqual(a, b)  # A silent policy leaves only condition-independent baselines.
        self.assertEqual(sim.summarize(a)["policy"],
                         {"n": 8, "abstained": 8, "closer": 0, "mean_target_distance_reduction_m": 0.0})

    def test_range_independent_field_is_blind_to_true_geometry(self):
        a = sim.World(1.1, -1.2, 0)
        b = sim.World(2.3, -1.7, math.pi)
        self.assertEqual(sim.scans(a, 42, sim.CONDITIONS[-1]),
                         sim.scans(b, 42, sim.CONDITIONS[-1]))

    def test_unknown_heading_and_repeatability(self):
        def run():
            return list(sim.trials(331, 64, sim.CONDITIONS[1]))
        records = run()
        self.assertEqual(records, run())
        headings = [row["world"]["heading_rad"] for row in records]
        self.assertEqual({int(h / (math.pi / 2)) for h in headings}, {0, 1, 2, 3})


if __name__ == "__main__":
    unittest.main()
