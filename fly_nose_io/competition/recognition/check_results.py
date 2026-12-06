"""Audit reported scores, denominators, rank direction, forced ambiguity and model pairing."""
from collections import Counter
import csv
from pathlib import Path
import unittest

from .compare import EPS, REGIMES, SPLITS, VARIANTS, NETWORK_SEEDS, synthetic_pairs
from .normalize import FRESH_SEEDS

ROOT = Path(__file__).resolve().parent / "results"


class Results(unittest.TestCase):
    def test_pairing_and_outcomes(self):
        all_sessions = set()
        for split, seeds in (("dev", SPLITS["dev"]), ("holdout", SPLITS["holdout"]),
                              ("iteration2", FRESH_SEEDS)):
            expected = {(p.seed, p.family, p.regime): p for seed in seeds for p in synthetic_pairs(seed)}
            sessions = {p.session for p in expected.values()}
            self.assertFalse(all_sessions & sessions)
            all_sessions.update(sessions)
            rows_seen = set()
            tot = Counter()
            with (ROOT / f"{split}.csv").open() as stream:
                for row in csv.DictReader(stream):
                    key = int(row["data_seed"]), int(row["family"]), row["regime"]
                    pair = expected[key]
                    method = row["method"].split("/")[0]
                    identity = (*key, row["method"], row["network_seed"])
                    self.assertNotIn(identity, rows_seen)
                    rows_seen.add(identity)
                    self.assertAlmostEqual(float(row["target_rssi"]), pair.candidates[pair.target_index].rssi_dbm)
                    self.assertAlmostEqual(float(row["decoy_rssi"]), pair.candidates[1-pair.target_index].rssi_dbm)
                    delta = float(row["target_score"]) - float(row["decoy_score"])
                    result = "tie" if abs(delta)<=EPS else "correct" if delta>0 else "wrong"
                    self.assertEqual(row["outcome"], result)
                    if pair.regime == "shared_only":
                        self.assertEqual(result, "tie")
                    if method in VARIANTS:
                        self.assertIn(int(row["network_seed"]), NETWORK_SEEDS)
                    tot[key] += 1
            modes = 2 if split == "iteration2" else 1
            self.assertEqual(set(tot.keys()), set(expected.keys()))
            self.assertEqual(set(tot.values()), {(3 + len(NETWORK_SEEDS)*len(VARIANTS))*modes})
            self.assertEqual(len(expected), len(seeds)*16*len(REGIMES))


if __name__ == "__main__":
    unittest.main()
