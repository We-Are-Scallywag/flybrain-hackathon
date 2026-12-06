import unittest

from .policy import select_direction, select_target_direction


def probes(targets, decoys):
    return [[(t, d)] * 8 for t, d in zip(targets, decoys)]


class TestEnrolledTarget(unittest.TestCase):
    def test_each_heading_with_closer_decoy(self):
        for heading in range(4):
            levels = [-74] * 4
            levels[heading] = -64
            for decoys in [[-30] * 4, [-15, -20, -25, -30], [None] * 4]:
                self.assertEqual(select_target_direction(probes(levels, decoys)), heading)

    def test_decoy_alone_and_flat_target(self):
        for t in [None, -60, float("nan"), 127]:
            self.assertIsNone(select_target_direction(probes([t] * 4, [-20,-55,-80,-45])))

    def test_transient_improvement(self):
        windows = probes([-70] * 4, [-65] * 4)
        windows[0][:4] = [(-48, -65)] * 4
        self.assertIsNone(select_target_direction(windows))

    def test_paired_policy_rejects_an_unpaired_field(self):
        self.assertIsNone(select_direction(probes([-40,-60,-72,-80], [None]*4)))

