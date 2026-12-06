"""Recount the odor perturbation experiment from raw decisions; no model imports."""
import argparse
import csv
import gzip
import hashlib
import json
import itertools
import math
from collections import Counter
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
FRACTIONS = (0.0, .025, .05, .1, .2, .3, .5, .75, 1.0)
METHODS = ("connectome", "rewired", "random", "class_mean", "mlp")


def check(condition, message):
    if not condition:
        raise ValueError(message)


def read_split():
    archived = json.loads((HERE.parent / "learned_nose/dev/run.json").read_text())["split"]
    with (HERE.parent / "olfactory_reliability/data/hallem_responses.csv").open() as source:
        development = [r["inchikey"] for r in csv.DictReader(source) if r["pool"] == "dev"]
    ordered = sorted(development, key=lambda key: hashlib.sha256(
        f"learned_nose/split/v1:{key}".encode()).digest())
    train, novel = set(ordered[:35]), set(ordered[35:])
    check(len(train) == 35 and len(novel) == 20 and train.isdisjoint(novel),
          "incomplete or overlapping training split")
    check(train == set(archived["train"]) and novel == set(archived["novel"]),
          "the regenerated split disagrees with the archived ANN study")
    return novel


def geometry(odors):
    with (HERE.parent / "olfactory_reliability/data/hallem_responses.csv").open() as source:
        reader = csv.DictReader(source)
        channels = reader.fieldnames[3:]
        rates = {r["inchikey"]: [max(0.0, float(r[g])) for g in channels]
                 for r in reader if r["inchikey"] in odors}
    pairs = list(itertools.permutations(rates, 2))
    angles = {}
    for f in FRACTIONS:
        per_pair = []
        for a, b in pairs:
            av = [x / max(rates[a]) for x in rates[a]]
            bv = [x / max(rates[b]) for x in rates[b]]
            blend = [(1-f)*u + f*v for u, v in zip(av, bv)]
            cos = math.fsum(u*v for u, v in zip(av, blend)) / (math.hypot(*av) * math.hypot(*blend))
            per_pair.append(math.degrees(math.acos(max(-1, min(1, cos)))))
        angles[f] = math.fsum(per_pair) / len(per_pair)
    return pairs, angles


def audit(directory):
    odors = read_split()
    pairs, angles = geometry(odors)
    pair_index = {ab: i for i, ab in enumerate(pairs)}
    cells = np.zeros((len(METHODS), len(pairs), 4, len(FRACTIONS)), dtype=np.int8)
    endpoints = {}
    outcomes = Counter()
    seen = set()
    with gzip.open(directory / "predictions.csv.gz", "rt", newline="") as stream:
        for row in csv.DictReader(stream):
            method, base, donor = (row[k] for k in ("method", "base", "donor"))
            fraction = float(row["fraction"])
            rep, truth, choice = (int(row[k]) for k in ("rep", "truth", "choice"))
            check(method in METHODS and fraction in FRACTIONS, "unexpected arm or fraction")
            check(base in odors and donor in odors and base != donor, "invalid chemical pair")
            check(0 <= rep < 4 and truth in (0, 1) and choice in (0, 1), "invalid trial labels")
            margin = float(row["margin"])
            check(math.isfinite(margin), "non-finite score margin")
            check(margin == 0 or (margin > 0) == (choice == truth), "margin disagrees with choice")
            if choice != truth:
                cells[METHODS.index(method), pair_index[base, donor], rep, FRACTIONS.index(fraction)] += 1
            if fraction == 1 and truth == 1:
                endpoints[method, base, donor, rep] = (choice, margin)
            key = (method, base, donor, rep, fraction, truth)
            check(key not in seen, f"duplicate decision {key}")
            seen.add(key)
            outcomes[method, fraction, truth, choice] += 1
    n = 20 * 19 * 4
    check(len(seen) == len(METHODS) * len(FRACTIONS) * n * 2,
          "trial grid incomplete")
    with (directory / "summary.csv").open() as stream:
        summary = list(csv.DictReader(stream))
    check(len(summary) == len(METHODS) * len(FRACTIONS), "wrong number of summaries")
    # A bootstrap cluster is a complete replicate (both decisions) in one ordered
    # pair. Reuse its multiplicity across arms/fractions. The fixed 20 source
    # odors and the one reconstructed anatomy have no sampling weights.
    rng = np.random.default_rng(830099)
    weights = rng.multinomial(4, [.25]*4, size=(2000, len(pairs)))
    totals = np.einsum("dpr,mprf->dmf", weights, cells, optimize=True)
    intervals = np.percentile(100 * totals / (n * 2), [2.5, 97.5], axis=0)
    recounted = {}
    for s in summary:
        method, fraction = s["method"], float(s["fraction"])
        key = method, fraction
        check(method in METHODS and fraction in FRACTIONS and key not in recounted,
              "unknown or duplicate summary")
        tn, fp, fn, tp = (outcomes[method, fraction, t, c] for t, c in ((0,0),(0,1),(1,0),(1,1)))
        check(tn + fp == n and fn + tp == n, "unbalanced trials")
        er, fa, miss = 100 * (fp + fn) / (2*n), 100 * fp / n, 100 * fn / n
        for field, measured in (("error_pct", er), ("false_alarm_pct", fa), ("miss_pct", miss)):
            check(abs(float(s[field]) - measured) < .00051, f"{key} {field} differs from raw decisions")
        check(abs(float(s["angle_deg"]) - angles[fraction]) < 1e-6, "profile angle mismatch")
        interval = intervals[:, METHODS.index(method), FRACTIONS.index(fraction)]
        check(np.allclose(interval, [float(s["lo_pct"]), float(s["hi_pct"])], rtol=0, atol=.00051),
              f"{key} Monte Carlo interval mismatch")
        recounted[key] = er
    audit_generalization(directory, odors, endpoints)
    return recounted


def audit_generalization(directory, odors, endpoints):
    n = len(odors) * (len(odors) - 1) * 4
    with (directory / "generalization.csv").open() as stream:
        rows = list(csv.DictReader(stream))
        check(len(rows) == len(METHODS) * len(FRACTIONS), "unexpected generalization summary length")
        summaries = {(r["method"], float(r["fraction"])): float(r["recognized_original_pct"])
                     for r in rows}
    check(set(summaries) == set(itertools.product(METHODS, FRACTIONS)),
          "incomplete generalization summary")
    for method in METHODS:
        seen = set()
        chose_original = Counter()
        with gzip.open(directory / f"generalization-{method}.csv.gz", "rt", newline="") as stream:
            for r in csv.DictReader(stream):
                a, b = r["base"], r["donor"]
                rep, f = int(r["rep"]), float(r["fraction"])
                key = a, b, rep, f
                check(a in odors and b in odors and a != b and rep in range(4) and
                      f in FRACTIONS and key not in seen, "unexpected or duplicate generalization trial")
                seen.add(key)
                choice, margin = int(r["chose_donor"]), float(r["donor_minus_base_cosine"])
                check(choice in (0,1) and math.isfinite(margin), "invalid generalization outcome")
                check(margin == 0 or choice == int(margin > 0), "donor choice disagrees with signed margin")
                if f == 1:
                    primary_choice, primary_margin = endpoints[method, a, b, rep]
                    check(choice == primary_choice and abs(margin - primary_margin) <= 2e-9,
                          "fully perturbed query must match the primary donor endpoint")
                chose_original[f] += 1 - choice
        check(len(seen) == n * len(FRACTIONS), "incomplete generalization arm")
        for f in FRACTIONS:
            check(abs(summaries[method,f] - 100 * chose_original[f] / n) < .00051,
                  f"generalization {method}/{f} differs from raw decisions")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", nargs="?", type=Path, default=HERE)
    results = audit(parser.parse_args().directory)
    print("All 136,800 decisions and 45 confusion summaries accounted for; 20 DEV chemicals outside ANN training.")
    print("Recounted all 68,400 fixed-reference decisions; all 7,600 shared endpoints agree.")
    for method in METHODS:
        print(f"{method}: identical-profile error {results[method, 0]:.3f}%; full-profile error {results[method, 1]:.3f}%")
