import math
import unittest

from fly_nose_io.simulation.openplan import obstacles


def sample_plan():
    return {"statistics":{"units":"metres"}, "levels":[{"index":0}],
            "walls":[{"id":"w","start":{"x":1,"y":-1},"end":{"x":4,"y":-5},
                      "level":0,"thickness":0.16}],
            "openings":[{"kind":"door","position":0.5,"width":1,"wallID":"w"},
                        {"kind":"window","position":0.8,"width":0.5,"wallID":"w"}],
            "furniture":[{"center":{"x":10,"y":-3},"angle":math.pi/4,
                          "width":2,"depth":0.2,"level":0}]}


class OpenPlanTests(unittest.TestCase):
    def test_door_gap_and_window_on_diagonal(self):
        closed = obstacles(sample_plan())
        opened = obstacles(sample_plan(), doors_open=True)
        self.assertAlmostEqual(closed[0].clearance(2.5, 3), 0)
        self.assertAlmostEqual(min(b.clearance(2.5, 3) for b in opened), .5)
        self.assertAlmostEqual(min(b.clearance(3.4, 4.2) for b in opened), 0)
        self.assertAlmostEqual(closed[0].clearance(2.5-.8, 3+.6), .92)

    def test_rotated_furniture_matches_dxf(self):
        box = obstacles(sample_plan())[-1]
        self.assertEqual(box.clearance(10.5, 2.5), 0)
        self.assertAlmostEqual(box.clearance(10.5, 3.5), math.sqrt(.5)-.1)

    def test_invalid_opening_reference(self):
        plan = sample_plan()
        plan["openings"][0]["wallID"] = "missing"
        with self.assertRaises(ValueError):
            obstacles(plan)
