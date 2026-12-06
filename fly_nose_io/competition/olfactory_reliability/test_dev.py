import csv
import hashlib
import unittest
from pathlib import Path

import numpy as np

from fly_nose.model import load_variant
from .experiment import HERE, K, classify, episode, input_index, projectors, source


class DevDesign(unittest.TestCase):
    def test_disjoint_odor_and_neuron_partitions_fixed_intensity_and_repeatability(
        self,
    ):
        classes, dev_ids, rates = source()
        pack = load_variant("connectome", 61080)
        groups, n = input_index(pack, classes)
        with (HERE / "data/hallem_responses.csv").open() as f:
            all_rows = list(csv.DictReader(f))
        self.assertEqual(len(all_rows), 110)
        self.assertEqual(len(classes), 23)
        self.assertEqual(n, 1134)
        self.assertEqual(
            dev_ids,
            sorted(
                [r["inchikey"] for r in all_rows],
                key=lambda k: hashlib.sha256(k.encode()).hexdigest(),
            )[:55],
        )
        one = episode(618000, rates, groups, n)
        two = episode(618000, rates, groups, n)
        for a, b in zip(one, two, strict=True):
            np.testing.assert_array_equal(a, b)
        x, odor, order, tie = one
        self.assertEqual(len(set(odor)), 12)
        self.assertEqual(set(order), set(range(K)))
        np.testing.assert_allclose(x.sum(axis=1), 4, atol=1e-6)
        self.assertTrue(np.all(x >= 0))
        self.assertEqual(np.max(x[:K] @ x[K:].T), 0)
        self.assertTrue(all(set(t) == set(range(K)) for t in tie))

    def test_ties_are_independent_of_gallery_index(self):
        order = np.arange(K)[::-1]
        tie = np.roll(np.tile(np.arange(K), (K, 1)), 3, axis=1)
        features = np.zeros((K * 2, 5))
        pred, correct, tied = classify(features, order, tie)
        np.testing.assert_array_equal(pred, tie[:, 0])
        np.testing.assert_array_equal(tied, K)
        self.assertEqual(correct.sum(), 1)

    def test_conventional_sparse_projection_matches_direct_fan_in_and_pn_width(self):
        p = load_variant("connectome", 61080)
        roles = np.array(p.metadata["role"])
        orn = np.flatnonzero(roles == "ORN")
        pn = np.flatnonzero(roles == "PN")
        rp, pooled = projectors(p, 61080, len(orn), 23)
        np.testing.assert_array_equal(
            (rp != 0).sum(axis=1), (p.counts[np.ix_(pn, orn)] != 0).sum(axis=1)
        )
        self.assertEqual(rp.shape, (344, 1134))
        self.assertEqual(pooled.shape, (344, 23))


if __name__ == "__main__":
    unittest.main()
