"""Check saved predictions and panel isolation without executing any neural model."""

import argparse
import csv
import gzip
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARMS = {
    "connectome",
    "rewired",
    "random",
    "raw_orn",
    "class_mean",
    "direct_sparse_projection",
    "class_gaussian_projection",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def audit(panel):
    folder = HERE / panel
    with (HERE / "data/hallem_responses.csv").open() as stream:
        chemicals = [r["inchikey"] for r in csv.DictReader(stream)]
    ordered = sorted(
        set(chemicals), key=lambda key: hashlib.sha256(key.encode()).digest()
    )
    require(len(ordered) == 110, "chemical source coverage")
    expected = set(ordered[:55] if panel == "dev" else ordered[55:])
    seeds = range(61080, 61083) if panel == "dev" else range(63080, 63090)
    episodes = range(618000, 618100) if panel == "dev" else range(638000, 638100)
    truths = {}
    counts = Counter()
    unique = set()
    detected = defaultdict(set)
    per_seed = Counter()
    with gzip.open(folder / "predictions.csv.gz", "rt") as stream:
        for line in csv.DictReader(stream):
            ep, seed, q = (
                int(line[field]) for field in ("episode", "network_seed", "query")
            )
            method, truth, decision = (
                line["representation"],
                line["odor"],
                line["predicted"],
            )
            key = (method, seed, ep, q)
            require(
                key not in unique and ep in episodes and seed in seeds and 0 <= q < 12,
                "duplicate or unexpected query",
            )
            require(
                method in ARMS and truth in expected and decision in expected,
                "method or molecule outside panel",
            )
            require(
                truth == truths.setdefault((ep, q), truth),
                "misaligned true identities across arms or networks",
            )
            require(
                int(line["correct"]) == int(truth == decision),
                "incorrect score from saved prediction",
            )
            require(1 <= int(line["tied_at_max"]) <= 12, "invalid tie count")
            if method == "raw_orn":
                require(
                    int(line["tied_at_max"]) == 12,
                    "raw neuron overlap or inconsistent tie reporting",
                )
            unique.add(key)
            counts[method] += int(truth == decision)
            per_seed[(method, seed)] += int(truth == decision)
            detected[ep].add(decision)
    require(
        len(unique) == len(ARMS) * len(seeds) * len(episodes) * 12,
        "incomplete experiment",
    )
    for ep in episodes:
        gallery = {truths[(ep, q)] for q in range(12)}
        require(
            len(gallery) == 12 and detected[ep] <= gallery,
            "prediction outside episode gallery",
        )
    require(set(truths.values()) == expected, "omitted chemical")
    summary = json.loads((folder / "summary.json").read_text())
    require(set(summary) == ARMS, "summary missing arm")
    for name, rec in summary.items():
        require(
            rec["trials"] == len(unique) // len(ARMS)
            and rec["correct"] == counts[name],
            "total mismatch",
        )
        require(
            rec["by_network"] == {str(seed): per_seed[name, seed] for seed in seeds},
            "network total mismatch",
        )
    print(
        f"{panel}: {len(unique):,} rows, {len(truths):,} distinct queries, {len(set(truths.values()))} odors, {len(seeds)} networks, seven complete arms."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", choices=["dev", "confirm"])
    audit(parser.parse_args().panel)
