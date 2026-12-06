import unittest

import numpy as np
from fly_nose.model import load_variant

from fly_nose_io.competition.olfactory_reliability.experiment import DEV, CONFIRM

from .controls import diff, eligibility, invariants, pairing_swap
from .experiment import PANEL, build, jobs


class PairingControl(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.native = load_variant("connectome", 61087)

    def test_invariants_hold_and_edges_move(self):
        for exact in (False, True):
            ctrl = pairing_swap(self.native, 1, exact_count=exact)
            invariants(self.native, ctrl, exact_count=exact)
            d = diff(self.native, ctrl)
            self.assertGreater(d["edges_changed"], 0)
            if exact:
                self.assertEqual(d["pn_input_weight_abs_change_total"], 0)

    def test_invariant_check_discriminates(self):
        # Moving one ORN->PN edge to a PN of another glomerulus breaks the per-glomerulus degree.
        role = np.asarray(self.native.metadata["role"])
        orn, pn = np.flatnonzero(role == "ORN"), np.flatnonzero(role == "PN")
        counts = self.native.counts.copy()
        sub = counts[np.ix_(pn, orn)]
        r, c = np.nonzero(sub)
        free = np.flatnonzero(sub[:, c[0]] == 0)[0]
        counts[pn[free], orn[c[0]]] = counts[pn[r[0]], orn[c[0]]]
        counts[pn[r[0]], orn[c[0]]] = 0
        with self.assertRaises(AssertionError):
            invariants(self.native, self.native.replace_counts(counts))

    def test_deterministic_and_seed_dependent(self):
        a = pairing_swap(self.native, 5).counts
        np.testing.assert_array_equal(a, pairing_swap(self.native, 5).counts)
        self.assertFalse(np.array_equal(a, pairing_swap(self.native, 6).counts))

    def test_eligibility_bounds_changes(self):
        e = eligibility(self.native)
        d = diff(self.native, pairing_swap(self.native, 1))
        self.assertLessEqual(d["edges_changed"], e["eligible"])

    def test_fresh_streams_disjoint_from_registered_panels(self):
        self.assertTrue(set(PANEL.seeds).isdisjoint(DEV.seeds + CONFIRM.seeds))
        self.assertTrue(set(PANEL.episodes).isdisjoint(set(DEV.episodes) | set(CONFIRM.episodes)))
        self.assertEqual(PANEL.pool, "dev")
        self.assertEqual(len(jobs()), 39)
        _, ctrl, exact = build("pairing_r0", 61087)
        self.assertFalse(exact)


if __name__ == "__main__":
    unittest.main()
