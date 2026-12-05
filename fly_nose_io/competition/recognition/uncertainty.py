"""Family-cluster bootstrap for the two prespecified effect-size summaries."""
import csv
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent


def effect(path, left, right):
    by_pair = defaultdict(lambda: defaultdict(list))
    with path.open() as stream:
        for row in csv.DictReader(stream):
            if row["regime"] == "shared_only" or row["method"] not in (left, right):
                continue
            score = {"correct": 1.0, "wrong": 0.0, "tie": 0.5}[row["outcome"]]
            by_pair[row["data_seed"], row["family"]][row["method"]].append(score)
    paired = np.array([[np.mean(scores[left]), np.mean(scores[right])] for scores in by_pair.values()])
    if not np.isfinite(paired).all():
        raise ValueError("unpaired family")
    difference = paired[:, 0] - paired[:, 1]
    rng = np.random.default_rng(5401)
    samples = rng.choice(difference, (10000, len(difference)), replace=True).mean(axis=1)
    return {"families": len(paired), "method": left, "comparator": right,
            "method_accuracy": paired[:, 0].mean(), "comparator_accuracy": paired[:, 1].mean(),
            "difference": difference.mean(), "paired_bootstrap_95": np.percentile(samples, [2.5, 97.5]).tolist()}


if __name__ == "__main__":
    root = HERE / "results"
    values = [effect(root/"holdout.csv", "connectome", "template_jaccard"),
              effect(root/"iteration2.csv", "connectome/normalized", "connectome/raw")]
    (root/"paired_uncertainty.json").write_text(json.dumps(values, indent=2)+"\n")
