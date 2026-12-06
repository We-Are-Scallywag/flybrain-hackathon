"""Recount archived predictions independently. Imports no experiment or model module."""

import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent / "olfactory_reliability"
ARMS = (
    "connectome",
    "rewired",
    "random",
    "raw_orn",
    "class_mean",
    "direct_sparse_projection",
    "class_gaussian_projection",
)
SHA = "4d2df2945a947cac3537c0a83ef46419881792c4d428ac29e52a0465319369a7"


def audit(panel):
    dev = panel == "dev"
    n = 3 if dev else 10
    seed0, ep0 = (61080, 618000) if dev else (63080, 638000)
    inputs = STUDY / panel
    raw = inputs / "predictions.csv.gz"
    digest = hashlib.sha256(raw.read_bytes()).hexdigest()
    if not dev:
        assert digest == SHA
    with (STUDY / "data/hallem_responses.csv").open() as f:
        ordered = sorted(
            csv.DictReader(f),
            key=lambda r: hashlib.sha256(r["inchikey"].encode()).digest(),
        )
    assert len(ordered) == len({r["inchikey"] for r in ordered}) == 110
    assert all(
        r["pool"] == ("dev" if i < 55 else "reserved") for i, r in enumerate(ordered)
    )
    molecules = sorted(r["inchikey"] for r in (ordered[:55] if dev else ordered[55:]))
    index = {chem: i for i, chem in enumerate(molecules)}
    shape = (n, 100, 12, len(ARMS))
    correct = np.full(shape, -1, dtype=np.int16)
    guesses = np.full(shape, -1, dtype=np.int16)
    labels = np.full((100, 12), -1, dtype=np.int16)
    with gzip.open(raw, "rt") as f:
        for row in csv.DictReader(f):
            m = ARMS.index(row["representation"])
            s, e, q = (
                int(row["network_seed"]) - seed0,
                int(row["episode"]) - ep0,
                int(row["query"]),
            )
            assert 0 <= s < n and 0 <= e < 100 and 0 <= q < 12
            truth, guess = index[row["odor"]], index[row["predicted"]]
            assert labels[e, q] in (-1, truth) and correct[s, e, q, m] == -1
            labels[e, q] = truth
            guesses[s, e, q, m] = guess
            correct[s, e, q, m] = truth == guess
            assert correct[s, e, q, m] == int(row["correct"])
            assert 1 <= int(row["tied_at_max"]) <= 12
    assert np.all(correct >= 0) and np.unique(labels).size == 55
    for e in range(100):
        assert np.unique(labels[e]).size == 12
        assert np.isin(guesses[:, e, :, :], labels[e]).all()
    digests = [
        line.split() for line in (inputs / "inputs.sha256").read_text().splitlines()
    ]
    assert len({x[0] for x in digests}) == 100
    assert [x[1] for x in digests] == [f"episode-{e}" for e in range(ep0, ep0 + 100)]
    # Paired pigeonhole bootstrap. Explicit repeats of sampled networks and episodes;
    # only the molecular weights need multiplicities because episodes observe 12/55 odors.
    rng = np.random.default_rng(ep0 + 99)
    boot = np.empty((2500, len(ARMS)))
    for i in range(2500):
        s = rng.choice(n, n, replace=True)
        e = rng.choice(100, 100, replace=True)
        chemical = rng.choice(55, 55, replace=True)
        weights = np.bincount(chemical, minlength=55)[labels[e]]
        totals = correct[s].sum(axis=0)[e]
        boot[i] = (
            np.sum(totals * weights[:, :, None], axis=(0, 1))
            * 100
            / (n * weights.sum())
        )
    scores = correct.mean(axis=(0, 1, 2)) * 100
    margins = scores[0] - scores
    ci = np.percentile(boot, [2.5, 97.5], axis=0)
    paired_ci = np.percentile(boot[:, [0]] - boot, [2.5, 97.5], axis=0)
    results = {}
    for i, arm in enumerate(ARMS):
        results[arm] = {
            "correct": int(correct[:, :, :, i].sum()),
            "trials": int(n * 100 * 12),
            "accuracy_pc": float(scores[i]),
            "ci95_pc": ci[:, i].tolist(),
            "real_minus_pp": float(margins[i]),
            "paired_ci95_pp": paired_ci[:, i].tolist(),
            "by_network": {
                str(seed0 + j): int(v)
                for j, v in enumerate(correct[:, :, :, i].sum(axis=(1, 2)))
            },
        }
    # Only now inspect the team's summaries. They contributed no numbers to the reconstruction.
    published = json.loads((inputs / "summary.json").read_text())
    for name, stats in results.items():
        for k, v in stats.items():
            if k == "by_network":
                assert v == published[name][k]
            else:
                np.testing.assert_allclose(v, published[name][k], rtol=0, atol=1e-10)
    return {
        "panel": panel,
        "raw_sha256": digest,
        "unique_queries": 1200,
        "molecular_identities": len(molecules),
        "joint_draws": len(boot),
        "network_seeds": n,
        "representations": results,
        "both_control_lower_bounds_positive": min(paired_ci[0, 1:3]) > 0,
    }


if __name__ == "__main__":
    arg = argparse.ArgumentParser()
    arg.add_argument("panel", choices=["dev", "confirm"])
    args = arg.parse_args()
    result = audit(args.panel)
    result["both_control_lower_bounds_positive"] = bool(
        result["both_control_lower_bounds_positive"]
    )
    print(json.dumps(result, indent=2, allow_nan=False))
