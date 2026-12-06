"""Apply the prespecified development-only window threshold to each method."""
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path


def grouped(path):
    groups = defaultdict(list)
    with path.open() as stream:
        for row in csv.DictReader(stream):
            key = row["method"] + ("/" + row["network_seed"] if row["network_seed"] else "")
            groups[key].append((row["regime"], float(row["target_score"]), float(row["decoy_score"])))
    return groups


def stats(pairs, threshold):
    # Exactly one positive and one negative per synthetic pair.
    true_pos = sum(pos >= threshold for _, pos, _ in pairs)
    false_pos = sum(neg >= threshold for _, _, neg in pairs)
    true_neg = len(pairs) - false_pos
    return dict(tp=true_pos, fp=false_pos, tn=true_neg, fn=len(pairs)-true_pos,
                balanced_accuracy=(true_pos+true_neg)/(2*len(pairs)))


def fit(dev):
    thresholds = {}
    for method, pairs in dev.items():
        identified = [p for p in pairs if p[0] != "shared_only"]
        candidates = {1.001, *(s for _, pos, neg in identified for s in (pos, neg))}
        def key(t):
            counts = stats(identified, t)
            return counts["balanced_accuracy"], -counts["fp"], t
        thresholds[method] = max(candidates, key=key)
    return thresholds


def evaluate(holdout, thresholds):
    return {
        method: {
            regime: stats([p for p in pairs if p[0] == regime], thresholds[method])
            for regime in sorted({p[0] for p in pairs})
        }
        for method, pairs in holdout.items()
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("operation", choices=["fit", "evaluate"])
    ap.add_argument("directory", type=Path)
    args = ap.parse_args()
    root = args.directory
    if args.operation == "fit":
        report = fit(grouped(root/"dev.csv"))
        out = root/"thresholds.json"
    else:
        report = evaluate(grouped(root/"holdout.csv"), json.loads((root/"thresholds.json").read_text()))
        out = root/"holdout_thresholds.json"
    out.write_text(json.dumps(report,indent=2,sort_keys=True) + "\n")
