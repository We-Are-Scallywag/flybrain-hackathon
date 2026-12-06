import math
import unittest
from unittest.mock import patch

from . import closed_loop as sim
from .sim import World


class ClosedLoopTrialsTest(unittest.TestCase):
    def test_contact_during_probe_and_scored_prefix(self):
        path = sim.Path(World(.4, -.4, 0), 10)
        path.move((.35, 0), "probe")
        self.assertEqual(path.arrival, "probe")
        self.assertAlmostEqual(path.distance, .2)
        self.assertAlmostEqual(path.probe_distance, path.distance)
        self.assertFalse(path.decoy_near)

    def test_caps_partial_probe_and_records_decoy_proximity(self):
        path = sim.Path(World(2, -.4, 0), .25)
        path.move((-.35, 0), "probe")
        self.assertTrue(path.decoy_near)
        self.assertTrue(path.done())
        self.assertIsNone(path.arrival)
        self.assertAlmostEqual(path.xy[0], -.25)
        self.assertAlmostEqual(path.distance, .25)

    def test_static_shadow_revisits_and_radio_independent_geometry(self):
        field = sim.Field(2001, sim.CASES[2])
        before = field.strengths(.34, -.19)
        field.strengths(-.27, .23)
        self.assertEqual(before, field.strengths(.34, -.19))
        null = sim.Field(2001, sim.CASES[3])
        a = null.strengths(.34, -.19)
        null.world = World(2.4, -1.1, math.pi)
        self.assertEqual(a, null.strengths(.34, -.19))

    def test_no_target_with_live_decoy_stops_every_controller(self):
        import random
        self.assertTrue(any(d is not None and t is None for t, d in
                            sim.Field(2007, sim.CASES[-1]).view(0, 0, random.Random(9))))
        for controller in sim.CONTROLLERS:
            r = sim.run(2007, sim.CASES[-1], controller)
            self.assertEqual((r["outcome"], r["travel_m"]), ("target_missing", 0.0))

    def test_masking_all_decoy_readings_leaves_target_policy_path_unchanged(self):
        view = sim.Field.view

        def mask(field, x, y, rng):
            return [(target, None) for target, decoy in view(field, x, y, rng)]

        for profile in sim.CASES:
            expected = sim.run(2024, profile, "target_policy")
            with patch.object(sim.Field, "view", mask):
                self.assertEqual(sim.run(2024, profile, "target_policy"), expected)

    def test_abstention_still_costs_distance_and_oracle_reaches_goal(self):
        with patch.object(sim.policy, "select_target_direction", return_value=None):
            trial = sim.run(2003, sim.CASES[0], "target_policy", budget=7)
        self.assertEqual(trial["outcome"], "budget_timeout")
        self.assertAlmostEqual(trial["travel_m"], 7)
        self.assertAlmostEqual(trial["probe_travel_m"], 7)
        self.assertEqual(trial["abstentions"], 2)
        for seed in range(8):
            result = sim.run(seed, sim.CASES[0], "oracle")
            self.assertEqual(result["outcome"], "arrival")
            self.assertLess(result["travel_m"], sim.BUDGET_M)
