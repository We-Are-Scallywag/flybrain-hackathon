import unittest

from .compare import SPLITS, REGIMES, conventional, synthetic_pairs


class RecognitionDesign(unittest.TestCase):
    def test_families_are_disjoint_and_balanced(self):
        families = set()
        for seed in (*SPLITS["dev"], *SPLITS["holdout"]):
            pairs = list(synthetic_pairs(seed))
            self.assertEqual(len(pairs), 16 * len(REGIMES))
            self.assertEqual(set(p.target_index for p in pairs), {0, 1})
            sessions = {p.session for p in pairs}
            self.assertEqual(len(sessions), 16)
            self.assertTrue(families.isdisjoint(sessions))
            families.update(sessions)

    def test_collision_is_identical_and_missing_uuid_is_equal_for_both_sides(self):
        for pair in synthetic_pairs(701):
            scores = conventional(pair, 50)
            if pair.regime == "shared_only":
                self.assertEqual(pair.candidates[0], pair.candidates[1])
                for values in scores.values():
                    self.assertEqual(values[0], values[1])
            if pair.regime == "session_omitted":
                self.assertEqual(scores["exact_uuid"], [0.0, 0.0])
            if pair.regime != "shared_only":
                values = scores["template_jaccard"]
                self.assertGreater(values[pair.target_index], values[1-pair.target_index])


if __name__ == "__main__":
    unittest.main()
